#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay the real Clack wizard with sealed inputs and native terminal evidence."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys

from foundation import ROOT
from input_lock import consume_scoped_identity
from node_clack_terminal import CASES, SDK_CASES, environment
from node_oracle import LOCK, TARGETS, configured_oracle, load, measured_host, require_native_host
from sdk_node_clack import CONSUMER_SOURCE, locked_loader, matches, pinned_toolchain
from workflow_support import identity, write_json

FIXTURES = ('cli.mjs', 'entry.mjs', 'sdk.mjs', 'wizard.mjs')
SDK_COMMON = ('success', 'decline', 'escape', 'raw-ctrl-c', 'eof', 'save-error')
DIFFERENTIAL_FIELDS = ('exit_code', 'checks')
CLACK_DRIVERS = ('node_clack.py', 'node_clack_terminal.py', 'node_clack_console.py')


def driver_names(target):
    return CLACK_DRIVERS if target == 'win-x64' else (*CLACK_DRIVERS, 'node_tty_pty.py', 'node_tty_evidence.py')


def inventory(path):
    return {file.relative_to(path).as_posix(): identity(file)['sha256'] for file in sorted(path.rglob('*')) if file.is_file()}


def stage(args, work, report):
    app = work / 'app'
    evidence = work / 'npm-inputs.json'
    replay = work / 'npm-inputs-replayed.json'
    command = [sys.executable, str(ROOT / 'scripts/npm_inputs.py')]
    subprocess.run([*command, 'materialize', '--cache', str(args.npm_cache), '--output', str(app),
                    '--report', str(evidence)], check=True)
    subprocess.run([*command, 'verify', '--cache', str(args.npm_cache), '--materialized', str(app),
                    '--report', str(replay)], check=True)
    report.update(npm_inputs=identity(evidence), npm_replay=identity(replay), fixtures=[])
    for name in FIXTURES:
        shutil.copyfile(ROOT / 'tests/fixtures/node-clack' / name, app / name)
        report['fixtures'].append(identity(app / name))
    return app


def replay(work, case, command, sdk=False):
    path = work / 'report.json'
    runner = [sys.executable, str(ROOT / 'scripts/node_clack_terminal.py'), '--report', str(path), '--case', case]
    if sdk:
        runner.append('--sdk')
    process = subprocess.run([*runner, '--', *map(str, command)], capture_output=True, timeout=72)
    work.mkdir(parents=True, exist_ok=True)
    stdout, stderr = work / 'runner-stdout.bin', work / 'runner-stderr.bin'
    stdout.write_bytes(process.stdout)
    stderr.write_bytes(process.stderr)
    record = {'status': 'fail', 'runner_exit': process.returncode, 'runner_stdout': identity(stdout),
              'runner_stderr': identity(stderr)}
    if path.is_file():
        body = load(path)
        record.update(status=body['status'], report=identity(path), exit_code=body['exit_code'], checks=body['checks'])
        if body['config'] is not None:
            record['config_sha256'] = body['config']['sha256']
        filesystem = body['evidence'].get('filesystem_error')
        if filesystem:
            record['filesystem_error'] = filesystem
    job = path.with_suffix('.job.json')
    if job.is_file():
        record['console_job'] = identity(job)
    if process.returncode != 0:
        record['status'] = 'fail'
    return record


def compare_filesystem_errors(oracle, product):
    def normalized(record):
        observed = record['filesystem_error']
        error = observed['error']
        return {'name': error['name'], 'isError': error['isError'], 'fields': {**error['fields'], 'path':
                {'present': error['fields']['path']['present'], 'value': observed['normalized_path']}}}

    try:
        before, after = normalized(oracle), normalized(product)
    except KeyError:
        return ['filesystem_error'], []
    if before != after or before['fields']['path']['value'] is None:
        return ['filesystem_error'], []
    allowed = [{'field': 'path', 'reason': 'Each process owns a distinct case root and staging PID',
                **{name: record['filesystem_error']['error']['fields']['path']['value']
                   for name, record in (('oracle', oracle), ('cli', product))}}]
    return [], allowed


def compare(executor, work, case, oracle, product):
    left = executor.submit(replay, work / 'oracle', case, oracle)
    right = executor.submit(replay, work / 'cli', case, product)
    oracle_result, product_result = left.result(), right.result()
    differences = [field for field in (*DIFFERENTIAL_FIELDS, 'config_sha256')
                   if oracle_result.get(field) != product_result.get(field)]
    allowed = []
    if case == 'save-error':
        extra, allowed = compare_filesystem_errors(oracle_result, product_result)
        differences.extend(extra)
    passed = oracle_result['status'] == product_result['status'] == 'pass' and not differences
    return {'oracle': oracle_result, 'cli': product_result, 'differences': differences, 'allowed_differences': allowed,
            'status': 'pass' if passed else 'fail'}


def verified_product(args, report, host):
    build = args.supply / ('sdk/build.json' if args.ci_supply else 'sdk-build.json')
    artifacts = build.parent / 'artifacts'
    producer = load(build)
    consume_scoped_identity(producer, report, args.controlled_probe)
    if producer['status'] != 'pass':
        raise ValueError('Need a successful frozen SDK producer with matching validation scope')
    path = artifacts / 'qaplet.com'
    artifact = next(item for item in producer['artifacts'] if item['name'] == 'qaplet')
    package = artifacts / 'qaplet-sdk.zip'
    if not matches(path, artifact) or not matches(package, producer['package']):
        raise ValueError('Supplied CLI or SDK differs from the pinned artifact')
    report.update(sdk_report=identity(build), cli=identity(path), sdk_zip=identity(package),
                  source_commit=producer['sdk_recipe']['git_commit'], sdk_recipe=producer['sdk_recipe']['sha256'])
    loader = []
    if os.name != 'nt':
        if args.ci_supply and args.ci_loader:
            loader = [args.ci_loader]
        elif args.ci_supply:
            arch = host['execution_arch']
            linux = host['os'] == 'Linux'
            official_arm = linux and arch == 'aarch64' and host['page_size'] != 65536
            directory = 'official-arm64' if official_arm else 'loaders'
            extension = 'elf' if linux else 'macho'
            loader = [args.supply / directory / f'ape-{arch}.{extension}']
        elif args.controlled_probe and args.loader:
            loader = [args.loader]
        elif args.toolchain_cache is None or (host['os'], host['execution_arch']) != ('Linux', 'x86_64'):
            if args.controlled_probe:
                raise ValueError('Supply --loader for this host and --loader-manifest on Darwin')
            raise ValueError('Linux replay requires --toolchain-cache')
        else:
            tree, _, lock = pinned_toolchain(producer, args.toolchain_cache, controlled_probe=args.controlled_probe)
            loader = [locked_loader(tree, lock)]
        report['loader'] = identity(loader[0])
    if args.controlled_probe:
        from sdk_node_endurance import verify_application_loader
        verify_application_loader(report, producer, loader[0] if loader else args.loader, args.loader_manifest)
    return loader, path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('work', 'npm-cache', 'oracle-cache', 'oracle-acquisition', 'supply'):
        parser.add_argument('--' + name, required=True, type=lambda path: Path(path).resolve())
    parser.add_argument('--consumer', type=lambda path: Path(path).resolve(), help='Optional qaplet-clack.com Ubuntu output')
    parser.add_argument('--toolchain-cache', type=Path, help='Physical pinned compiler cache for the Linux loader')
    parser.add_argument('--case', choices=CASES, action='append', help='Run only selected differential cases')
    parser.add_argument('--ci-supply', action='store_true', help='use sealed Ubuntu CI CLI and native loader')
    parser.add_argument('--controlled-probe', action='store_true')
    parser.add_argument('--loader', type=lambda p: Path(p).resolve())
    parser.add_argument('--loader-manifest', type=lambda p: Path(p).resolve())
    parser.add_argument('--ci-loader', type=lambda p: Path(p).resolve(),
                        help='loader selected and verified by the parent CI lane')
    args = parser.parse_args()
    if args.ci_loader and not args.ci_supply:
        parser.error('--ci-loader requires CI supply mode')
    if (args.loader or args.loader_manifest) and not args.controlled_probe:
        parser.error('Explicit native loaders require a controlled probe')
    if args.loader and args.toolchain_cache:
        parser.error('Select one loader source')
    if args.ci_supply and (args.consumer or args.case or args.toolchain_cache or args.controlled_probe):
        parser.error('CI mode runs every applicable CLI case with its own sealed supply')
    work = args.work
    work.mkdir(parents=True, exist_ok=False)
    host = measured_host()
    applicable = tuple(case for case in CASES if os.name != 'nt' or case != 'sigterm')
    cases = tuple(case for case in dict.fromkeys(args.case or applicable) if case in applicable)
    report = {'status': 'fail', 'host': host,
              'scope': 'ci-cli-only' if args.ci_supply else 'development',
              'differential': {case: {'status': 'not_run'} for case in CASES},
              'sdk': {case: {'status': 'not_run'} for case in (*SDK_COMMON, *SDK_CASES)}, 'oracle': {},
              'drivers': [],
              'other_hosts': 'not_run', 'normalization': ['Console screen rows joined at hard wraps',
              'compare filesystem error path after checking its own case root and application staging PID suffix',
              'compare exit status, individual public assertions and exact configuration digest']}
    if args.controlled_probe:
        report.update(controlled_probe=True, scope='controlled-development')
    try:
        if os.name == 'nt':
            report['differential']['sigterm']['reason'] = 'native Windows Console SIGINT only'
        if not cases and not args.consumer:
            report['status'] = 'not_run'
            return 1
        target = next((name for name, pair in TARGETS.items() if pair == (host['os'], host['execution_arch'])), None)
        if target is None:
            raise ValueError('No supported native Clack terminal matches this OS and architecture')
        require_native_host(host, target)
        report['drivers'] = [identity(ROOT / 'scripts' / name) for name in driver_names(target)]
        lock = load(LOCK)
        acquisition = load(args.oracle_acquisition)
        if acquisition['status'] != 'pass' or acquisition['lock']['sha256'] != identity(LOCK)['sha256']:
            raise ValueError('Oracle acquisition receipt does not match the original fixed lock')
        report['oracle'].update(lock=identity(LOCK), flags=lock['flags'], profile=lock['profile'], target=target,
                                acquisition=identity(args.oracle_acquisition), signature=acquisition['signature'])
        try:
            oracle = configured_oracle(args.oracle_cache, target, lock, work / 'oracle-profile', environment(), report['oracle'], host=host)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            report['status'] = 'blocked'
            raise
        loader, product = verified_product(args, report, host)
        if args.consumer:
            path = args.consumer.parent / 'consumer.json'
            producer = load(path)
            consume_scoped_identity(producer, report, args.controlled_probe)
            if (producer['status'] != 'pass'
                    or producer['sdk_zip']['sha256'] != report['sdk_zip']['sha256'] or
                    producer['source'] != report['source_commit'] or not matches(CONSUMER_SOURCE, producer['consumer_source']) or
                    not matches(args.consumer, producer['consumer'])):
                raise ValueError('Consumer does not match the supplied SDK ZIP and current C source')
            report['consumer'] = {'producer': identity(path), 'binary': identity(args.consumer),
                                  'source': identity(CONSUMER_SOURCE)}
        app = stage(args, work, report)
        before = inventory(app)
        report['application_inputs'] = before
        with ThreadPoolExecutor(max_workers=2) as executor:
            for case in cases:
                report['differential'][case] = compare(executor, work / case, case, [oracle, *lock['flags'], app / 'cli.mjs'],
                                                       [*loader, product, 'run', '--compat=node', app / 'cli.mjs', '--'])
        if args.consumer:
            for case in (*SDK_COMMON, *SDK_CASES):
                report['sdk'][case] = replay(work / 'sdk' / case, case, [*loader, args.consumer, app / 'sdk.mjs', case], sdk=True)
        report['application_inputs_unchanged'] = inventory(app) == before
        outcomes = [report['differential'][case] for case in cases]
        if args.consumer:
            outcomes.extend(report['sdk'].values())
        if report['application_inputs_unchanged'] and outcomes and all(item['status'] == 'pass' for item in outcomes):
            report['status'] = 'pass' if set(cases) == set(applicable) and (args.consumer or args.ci_supply) else 'partial'
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        report['error'] = str(error)
    finally:
        write_json(work / 'clack.json', report)
    return report['status'] != 'pass'


if __name__ == '__main__':
    raise SystemExit(main())
