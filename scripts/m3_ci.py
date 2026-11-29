#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Supply and run the staged M3 Actions acceptance lanes."""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
from types import SimpleNamespace

from build_ape import BuildError
from foundation import command, host_facts
from input_lock import component, consume_identity
from m3_native_matrix import SUITES, TARGETS, catalog
from node_oracle import LOCK as ORACLE_LOCK, obtain
from sdk import check_package
from sdk_node_mixed import require_identity
from startup import check_ci_commit, ci_facts, measured_host, select_loader
from workflow_support import identity, read_json, write_json


ROOT = Path(__file__).resolve().parents[1]
ORACLE_SUITES = tuple(SUITES)
ARM_LOADER = 'ape-aarch64.elf'
PRODUCER = 'sdk/build.json'
ARCHIVE = 'sdk/artifacts/qaplet-sdk.zip'
CLI = 'sdk/artifacts/qaplet.com'
LOADER_MANIFEST = 'loaders/helpers.json'
BOOTSTRAP = 'startup/build-info.json'
LINEAGE = 'lineage.json'


def require(condition, text):
    if not condition:
        raise ValueError(text)


def supplier(supply, commit):
    require(re.fullmatch('[0-9a-f]{40}', commit), 'A full tested commit is required')
    report = read_json(supply / PRODUCER)
    require((report['report_kind'], report['scope'], report['status'], report['host']['os']) ==
            ('qaplet-sdk', 'build', 'pass', 'Linux'), 'A passing Ubuntu SDK producer is required')
    recipe = report['sdk_recipe']
    require(recipe['git_commit'] == commit and recipe['working_tree_dirty'] is False,
            'The supplied product must be built from the exact clean checkout')
    ci = ci_facts()
    check_ci_commit(report, {'ci': ci})
    if report['ci'] is not None:
        require(report['ci']['run_id'] == ci['run_id'], 'The Ubuntu supply came from a different workflow run')
    consume_identity(report, {})
    return report


def official_arm_loader():
    locked = component('cosmocc')
    return next(item for item in locked['files'] if item['path'] == 'bin/' + ARM_LOADER)


def seal(args):
    supply = args.supply.resolve()
    target = supply / LINEAGE
    require(not target.exists(), 'Use a fresh Ubuntu supply directory')
    sdk = supplier(supply, args.commit)
    check_package(sdk, supply / 'sdk/artifacts')
    cli, = [row for row in sdk['artifacts'] if row['name'] == 'qaplet']
    require(cli['audit']['status'] == 'pass', 'Missing audited product CLI')
    require_identity(supply / CLI, cli)
    require_identity(supply / ARCHIVE, sdk['package'])
    bootstrap = read_json(supply / BOOTSTRAP)
    require(bootstrap['report_kind'] == 'ape-build' and bootstrap['status'] == 'pass' and
            bootstrap['host']['os'] == 'Linux', 'A passing Ubuntu bootstrap producer is required')
    check_ci_commit(bootstrap, sdk)
    helpers = read_json(supply / LOADER_MANIFEST)
    require(helpers['report_kind'] == 'ape-loaders' and helpers['status'] == 'pass' and
            helpers['host']['os'] == 'Linux', 'A passing Ubuntu native loader bundle is required')
    check_ci_commit(helpers, sdk)
    for helper in helpers['helpers']:
        require_identity(supply / 'loaders' / helper['file'], helper)
    official = Path(sdk['native_toolchain']['original_tree']) / 'bin' / ARM_LOADER
    require_identity(official, official_arm_loader())
    output = supply / 'official-arm64' / ARM_LOADER
    output.parent.mkdir(exist_ok=False)
    shutil.copyfile(official, output)
    provider = Path(sdk['native_toolchain']['original_tree']).parent / 'archive.zip'
    record = {
        'schema': 'qaplet-m3-ci-supply.v1', 'status': 'pass', 'source': args.commit,
        'recipe': sdk['sdk_recipe']['sha256'], 'sdk': sdk['sdk']['sha256'],
        'workspace': str(ROOT),
        'supplier': identity(supply / PRODUCER), 'archive': identity(supply / ARCHIVE),
        'primary_artifacts': [identity(supply / CLI)],
        'provider_zip': require_identity(provider, sdk['toolchain']['archive']),
        'input_lock': identity(ROOT / 'toolchains/qaplet.lock.json'),
        'bootstrap': identity(supply / BOOTSTRAP), 'loaders': identity(supply / LOADER_MANIFEST),
        'official_arm_loader': identity(output), 'replay': {},
    }
    write_json(target, record)
    print(f'Sealed CI supply for {args.commit}')
    return 0


def native_supply(args, report, output):
    supply = args.supply.resolve()
    sdk = supplier(supply, args.commit)
    lineage = read_json(supply / LINEAGE)
    require((lineage['schema'], lineage['status'], lineage['source'], lineage['recipe'], lineage['sdk']) ==
            ('qaplet-m3-ci-supply.v1', 'pass', args.commit, sdk['sdk_recipe']['sha256'], sdk['sdk']['sha256']),
            'The selected CI supply does not bind this SDK and tested commit')
    require_identity(ROOT / 'toolchains/qaplet.lock.json', lineage['input_lock'])
    for name, expected in ((PRODUCER, lineage['supplier']), (ARCHIVE, lineage['archive']),
                           (CLI, lineage['primary_artifacts'][0]), (BOOTSTRAP, lineage['bootstrap']),
                           (LOADER_MANIFEST, lineage['loaders']),
                           ('official-arm64/' + ARM_LOADER, lineage['official_arm_loader'])):
        require_identity(supply / name, expected)
    require_identity(supply / ARCHIVE, sdk['package'])
    cli, = [row for row in sdk['artifacts'] if row['name'] == 'qaplet']
    require(cli['audit']['status'] == 'pass', 'Missing audited product CLI')
    require_identity(supply / CLI, cli)
    system, arch = TARGETS[args.target]
    options = SimpleNamespace(expected_os=system, expected_arch=arch, runner_label=args.runner,
                              timeout=30, loader_dir=supply / 'loaders', loader_manifest=None)
    measured_host(options, report, output)
    loader = select_loader(options, report)
    if system == 'Linux' and arch == 'aarch64' and report['host']['page_size'] != 65536:
        path = supply / 'official-arm64' / ARM_LOADER
        report['loader'] = {**require_identity(path, official_arm_loader()), 'os': system, 'arch': arch,
                            'origin': 'unchanged official Nightly loader'}
        path.chmod(path.stat().st_mode | 0o111)
        loader = [str(path)]
    report.update(lineage=identity(supply / LINEAGE), source=args.commit, recipe=lineage['recipe'], sdk=lineage['sdk'])
    return supply, lineage, loader


def run(args):
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {'schema': 'qaplet-m3-ci-lane.v1', 'status': 'fail', 'scope': args.lane,
              'formal_m3': False, 'target': args.target, 'host': host_facts(), 'ci': ci_facts(),
              'commands': [], 'invocations': []}
    try:
        supply, lineage, loader = native_supply(args, report, output)
        launch = ['--loader', *loader] if loader else []
        manifest = ['--loader-manifest', supply / LOADER_MANIFEST]
        oracle_launch = launch
        if report['host']['os'] == 'Darwin':
            launch = oracle_launch = [*launch, *manifest]
        elif args.target == 'linux-arm64' and report['host']['page_size'] == 65536:
            oracle_launch = [*launch, *manifest]
        loader_dir = Path(loader[0]).parent if loader else supply / 'loaders'
        common = ['--expected-os', report['host']['os'], '--expected-arch', report['host']['execution_arch'],
                  '--runner-label', args.runner, '--loader-dir', loader_dir]
        child = {'startup': ['startup.py', 'run', *common, '--build-report', supply / BOOTSTRAP,
                             '--artifact-dir', supply / 'startup/artifacts', '--report', output / 'startup.json'],
                 'legacy': ['sdk_legacy.py', 'run', *common, '--build-report', supply / PRODUCER,
                            '--artifact', supply / 'sdk/artifacts/qaplet-host.com', '--report', output / 'legacy.json'],
                 'oracle': ['m3_native_matrix.py', 'oracle', '--target', args.target,
                            '--handoff', supply / LINEAGE, '--cli', supply / CLI, *oracle_launch,
                            '--cache', args.oracle_cache, '--acquisition', args.oracle_receipt,
                            '--output-dir', output / 'oracle',
                            *(arg for suite in ORACLE_SUITES for arg in ('--suite', suite))]}
        if args.lane in child:
            if args.lane == 'oracle':
                acquired = read_json(args.oracle_receipt)
                require(acquired['status'] == 'pass' and acquired['signature']['verification'] == 'verified' and
                        acquired['targets'][args.target]['status'] == 'verified', 'Signed Oracle input is required')
            argv = child[args.lane]
            report['exit_code'] = invoke([sys.executable, ROOT / 'scripts' / argv[0], *argv[1:]], report)
            result = output / ('oracle/index.json' if args.lane == 'oracle' else args.lane + '.json')
            if args.lane == 'oracle' or report['exit_code'] == 0:
                receipt = read_json(result)
                report['result'] = identity(result)
                if args.lane == 'oracle':
                    require(set(receipt['suite_statuses']) == set(ORACLE_SUITES) == set(receipt['suites']),
                            'Oracle suite results incomplete')
                    verify_oracle_lane(args, output, supply, lineage, acquired, result, report)
                    require(receipt['suite_statuses'] == dict.fromkeys(ORACLE_SUITES, 'pass'),
                            'At least one complete Oracle suite retained a nonpassing case')
                else:
                    require(receipt['status'] == 'pass', 'Missing successful underlying lane receipt')
                    if loader:
                        require(all(receipt['loader'][key] == report['loader'][key] for key in ('path', 'sha256', 'size_bytes')),
                                'Underlying route used a different native loader')
                require(report['exit_code'] == 0, 'The child route did not complete successfully')
                report['status'] = 'pass'
        else:
            modes = {'lifecycle': (1000, True, 1200), 'mixed': (100, True, 1200),
                     'full-mixed': (10000, False, 3600), 'soak': (3600, False, 4500)}
            count, per_target, timeout = modes[args.lane]
            mode = 'mixed' if args.lane == 'full-mixed' else args.lane
            require(per_target or args.target in ('linux-x64', 'win-x64'), 'Full endurance runs on the x64 pair')
            args_endurance = supply / 'endurance/report.json'
            original = Path(lineage['supplier']['path']).parent.parent.as_posix()
            script = str(ROOT / 'scripts/sdk_node_endurance.py')
            role = ['--platform'] if per_target else []
            result = output / 'run'
            result_path = result / 'report.json'
            execute = [sys.executable, script, 'run', '--producer', args_endurance, *launch, '--output-dir', result,
                       '--mode', mode, '--count', str(count), '--timeout', str(timeout), *role]
            replay = [sys.executable, script, 'verify-run', '--run', result_path, '--report', output / 'verified.json',
                      '--expect-source', args.commit, '--expect-handoff', report['lineage']['sha256'],
                      '--path-map', original + '=' + supply.as_posix()]
            for argv in (execute, replay):
                report['exit_code'] = invoke(argv, report)
                if report['exit_code']:
                    break
            if report['exit_code'] == 0:
                verified = output / 'verified.json'
                require(read_json(verified)['status'] == 'pass', 'Missing successful workload replay receipt')
                report.update(result=identity(verified), status='pass')
    except (BuildError, KeyError, OSError, ValueError) as error:
        report['reason'] = str(error)
    write_json(output / 'lane.json', report)
    print(f'{args.target}: {args.lane}: {report["status"]}')
    return int(report['status'] != 'pass')


def invoke(argv, report):
    argv = list(map(str, argv))
    status = subprocess.run(argv, check=False).returncode
    report['invocations'].append({'argv': argv, 'exit_code': status})
    return status


def verify_oracle_lane(args, output, supply, lineage, acquired, index, report):
    selection = output / 'selection.json'
    verified = output / 'matrix.json'
    write_json(selection, {'schema': 'qaplet-m3-native-selection.v1', 'handoff': identity(supply / LINEAGE),
                           'oracle_acquisition': identity(args.oracle_receipt),
                           'native': {args.target: {'oracle': identity(index)}}})
    acquired_root = PurePosixPath(acquired['lock']['path']).parent.parent
    roots = {lineage['workspace'], str(acquired_root)}
    maps = [arg for source in sorted(roots) for arg in ('--path-map', source + '=' + ROOT.as_posix())]
    status = invoke([sys.executable, ROOT / 'scripts/m3_native_matrix.py', 'evaluate', '--selection', selection,
                     '--report', verified, *maps], report)
    result = read_json(verified)
    report['raw_replay'] = identity(verified)
    require(status == 1 and result['status'] == 'incomplete' and result['scope'] == 'ci-partial' and 'error' not in result,
            'Missing valid partial native matrix replay')
    row, = [row for row in result['native'] if row['target'] == args.target]
    expected = {case_id for case_id, case in catalog()['cases'].items()
                if args.target in case['applicable'] and case['route'] and case['route']['suite'] in ORACLE_SUITES}
    require(not row.get('oracle_error') and not row['oracle']['errors'] and not row['cases']['nonpassing'] and
            expected and set(row['cases']['pass']) == expected,
            'Native Oracle original replay did not reproduce all selected public contracts')
    suites = row['oracle']['replayed_suites']
    require(set(suites) == set(ORACLE_SUITES) and all(cases and set(cases.values()) == {'pass'} for cases in suites.values()),
            'Native Oracle original replay did not reproduce every suite case')


def oracle_inputs(args):
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    cache = args.cache.resolve()
    cache.mkdir(parents=True, exist_ok=True)
    lock = read_json(ORACLE_LOCK)
    key = lock['release_key']
    match = re.fullmatch(r'https://github\.com/nodejs/release-keys/blob/main/keys/[0-9A-F]{40}\.asc', key['source'])
    require(match, 'Expected an official Node release-key source')
    url = key['source'].replace('https://github.com/', 'https://raw.githubusercontent.com/').replace('/blob/main/', '/main/')
    armor = cache / key['source'].rsplit('/', 1)[-1]
    obtain(url, armor, args.fetch)
    raw = armor.read_bytes()
    git_blob = hashlib.sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest()
    require(hashlib.sha256(raw).hexdigest() == key['sha256'] and git_blob == key['git_blob'],
            'Node release key differs from the pinned original')
    keyring = output / 'release-key.gpg'
    record, _, _ = command(['gpg', '--batch', '--dearmor', '--output', str(keyring), str(armor)], output, 'dearmor', 30)
    require(record['exit_code'] == 0 and keyring.is_file(), 'Node release-key conversion failed')
    write_json(output / 'release-key.json', {'source': key['source'], 'url': url, 'git_blob': git_blob,
                                             'key': identity(armor), 'keyring': identity(keyring), 'command': record})
    argv = [sys.executable, str(ROOT / 'scripts/node_oracle.py'), 'acquire', '--cache', str(cache),
            '--keyring', str(keyring), '--report', str(output / 'acquisition.json')]
    for target in TARGETS:
        argv.extend(('--target', target))
    if args.fetch:
        argv.append('--fetch')
    return subprocess.run(argv, check=False).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='operation', required=True)
    sealer = commands.add_parser('seal')
    runner = commands.add_parser('run')
    acquisition = commands.add_parser('oracle-inputs')
    acquisition.add_argument('--cache', type=Path, required=True)
    acquisition.add_argument('--output', type=Path, required=True)
    acquisition.add_argument('--fetch', action='store_true')
    for operation in (sealer, runner):
        operation.add_argument('--supply', type=Path, required=True)
        operation.add_argument('--commit', required=True)
    runner.add_argument('--target', choices=TARGETS, required=True)
    runner.add_argument('--runner', required=True)
    runner.add_argument('--lane', choices=('startup', 'legacy', 'oracle', 'lifecycle', 'mixed', 'full-mixed', 'soak'), required=True)
    runner.add_argument('--output', type=Path, required=True)
    runner.add_argument('--oracle-cache', type=Path)
    runner.add_argument('--oracle-receipt', type=Path)
    args = parser.parse_args()
    if args.operation == 'run' and args.lane == 'oracle' and not (args.oracle_cache and args.oracle_receipt):
        parser.error('Oracle acceptance requires the fixed acquisition and archive cache')
    try:
        return {'seal': seal, 'run': run, 'oracle-inputs': oracle_inputs}[args.operation](args)
    except (BuildError, KeyError, OSError, ValueError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    sys.exit(main())
