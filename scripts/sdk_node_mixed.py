#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build the Node mixed-resource Host against a sealed SDK, then replay its bytes."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import tempfile
from types import SimpleNamespace
from zipfile import ZipFile

from build_ape import audit, identity, run
from foundation import host_facts
from node_oracle import supervised
from sdk_link import link_portable
from workflow_support import write_json


ROOT = Path(__file__).resolve().parents[1]
HOST = 'qaplet-node-mixed'
SOURCE = ROOT / 'tests/native/sdk_node_mixed.c'
FIXTURE = ROOT / 'tests/fixtures/modules/node-mixed-sdk.mjs'
MEMBERS = ('sdk/include/qaplet.h', 'sdk/lib/libqaplet.a', 'sdk/lib/.aarch64/libqaplet.a')
DATA = b'file stream\0bytes\n'
TIMEOUT = 30
OUTPUT_LIMIT = 65536
CASES = ('saturation', 'stop-before-claim', 'stop-after-claim', 'strong-exit', 'core-failure', 'pending-close',
         'shared-operation-limit', 'shared-data-limit')


def require_identity(path, expected):
    observed = identity(path)
    if any(observed[key] != expected[key] for key in ('sha256', 'size_bytes')):
        raise ValueError(f'Unexpected bytes: {path}')
    return observed


def compile_host(supply, archive, directory, report, *, name=HOST, source_path=SOURCE, fixture_path=FIXTURE):
    if platform.system() != 'Linux' or platform.freedesktop_os_release().get('ID') != 'ubuntu':
        raise ValueError('The external Host must be built on Ubuntu')
    tree = Path(supply['native_toolchain']['tree'])
    helpers = supply['portable_helpers']
    members = {member['file']: member for member in supply['package']['members']}
    options = SimpleNamespace(timeout=30, compile_timeout=180)
    with tempfile.TemporaryDirectory(prefix='qaplet-node-mixed-') as external, ZipFile(archive) as sealed:
        work = Path(external).resolve()
        if ROOT in work.parents:
            raise ValueError('Build the Host outside the source tree')
        report['external_inputs'] = []
        for member in MEMBERS:
            path = work / member
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(sealed.read(member))
            report['external_inputs'].append({'member': member, **require_identity(path, members[member])})
        source = work / source_path.name
        shutil.copyfile(source_path, source)
        report['host_source'] = require_identity(source, identity(source_path))
        temporary = work / 'tmp'
        temporary.mkdir()
        env = dict(os.environ, TMPDIR=str(temporary), SOURCE_DATE_EPOCH='0', LC_ALL='C', TZ='UTC',
                   BUILDLOG=str(directory / 'build-commands.log'))
        run(report, directory, name + '-compile',
            [tree / 'bin/cosmocc', '-Os', '-Wall', '-Wextra', '-Wno-missing-field-initializers', '-I' + str(work / 'sdk/include'),
             '-c', source, '-o', work / 'host.o'], options.compile_timeout, work, env)
        binary = work / (name + '.com')
        link_portable(options, report, directory, tree, helpers, name, [work / 'host.o', work / MEMBERS[1]], binary, work, env)
        for arch, suffix in (('x86_64', '.com.dbg.map'), ('aarch64', '.aarch64.elf.map')):
            paths = list(temporary.glob('*' + suffix))
            if len(paths) != 1:
                raise ValueError(f'Expected a single {arch} link map')
            shutil.move(paths[0], work / (name + '.' + arch + '.map'))
        checked = audit(options, report, directory, tree, name, work)
        delivered = directory / binary.name
        shutil.copyfile(binary, delivered)
        delivered.chmod(0o755)
        report['host_artifact'] = {**checked, **require_identity(delivered, checked)}
    report['external_directory_removed'] = not work.exists()
    shutil.copyfile(fixture_path, directory / fixture_path.name)
    report['fixture'] = require_identity(directory / fixture_path.name, identity(fixture_path))


def case_argv(launcher, host, fixture, case, seed, output):
    return [*map(str, launcher), str(host), f'path={fixture}', f'path={host}', str(launcher[0]) if launcher else '-',
            case, f'path={seed}', f'path={output}']


def replay(directory, host, fixture, loader, case):
    work = directory / case
    work.mkdir()
    seed = work / 'input.bin'
    target = work / 'output.bin'
    seed.write_bytes(DATA)
    argv = case_argv([loader] if loader else [], host, fixture, case, seed, target)
    command = supervised(argv, work, TIMEOUT, os.environ.copy(), OUTPUT_LIMIT, stdio='regular-files')
    stdout = Path(command['stdout_log']).read_bytes()
    stderr = Path(command['stderr_log']).read_bytes()
    trace = work / 'owner.log'
    observations = trace.read_bytes().splitlines() if trace.is_file() else []
    cleanup = command['supervisor_cleanup']
    passed = (command['exit_code'] == 0 and not command['supervisor_reason'] and not stderr and
              cleanup['complete'] and cleanup['retained_processes_before_cleanup'] == 0 and
              observations[-1:] == [f'mixed Node SDK {case}: pass'.encode()])
    if case == 'saturation':
        passed = passed and stdout == b'stdio\n' and target.is_file() and target.read_bytes() == DATA
    elif case in ('shared-operation-limit', 'shared-data-limit'):
        passed = passed and stdout == b'OK'
    return dict(case=case, status='pass' if passed else 'fail', command=command, input=identity(seed),
                output=identity(target) if target.is_file() else None, native_cleanup_complete=passed,
                owner_trace=identity(trace) if trace.is_file() else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--supplier', type=Path, required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--replay', type=Path, help='Ubuntu Host receipt for same-byte replay')
    parser.add_argument('--loader', type=Path, help='Native ELF APE loader, when applicable')
    parser.add_argument('--case', choices=CASES, action='append', help='Run only these cases')
    args = parser.parse_args()
    directory = args.output_dir.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    supply = json.loads(args.supplier.read_bytes())
    if (supply.get('status'), supply.get('host', {}).get('os'), supply['sdk_recipe']['working_tree_dirty']) != ('pass', 'Linux', False):
        raise ValueError('Expected a successful frozen Ubuntu SDK supplier')

    report = dict(scope='node-mixed-sdk', host=host_facts(), status='fail', supplier=identity(args.supplier),
                  archive=require_identity(args.archive, supply['package']), sdk=supply['sdk'],
                  sdk_recipe={key: supply['sdk_recipe'][key] for key in ('git_commit', 'sha256')},
                  commands=[], cases=[], controlled_system_fixture=False)
    try:
        if args.replay:
            producer = json.loads(args.replay.read_bytes())
            if (producer['status'], producer['host']['os'], producer['scope'], producer['archive']['sha256']) != (
                    'pass', 'Linux', report['scope'], report['archive']['sha256']):
                raise ValueError('Replay requires a passing Ubuntu Host for this SDK')
            checked = producer['host_artifact']
            if checked['audit']['status'] != 'pass':
                raise ValueError('Replay requires an audited Ubuntu Host')
            report['host_artifact'] = require_identity(args.replay.parent / (HOST + '.com'), checked)
            report['fixture'] = require_identity(args.replay.parent / FIXTURE.name, producer['fixture'])
            report['consumer_receipt'] = identity(args.replay)
        else:
            compile_host(supply, args.archive.resolve(), directory, report)
        loader = args.loader.resolve(strict=True) if args.loader else None
        report['loader'] = identity(loader) if loader else None
        host = Path(report['host_artifact']['path'])
        fixture = Path(report['fixture']['path'])
        for name in args.case or CASES:
            report['cases'].append(replay(directory, host, fixture, loader, name))
        require_identity(host, report['host_artifact'])
        require_identity(fixture, report['fixture'])
        if loader:
            require_identity(loader, report['loader'])
        report['status'] = 'pass' if all(case['status'] == 'pass' for case in report['cases']) else 'fail'
    finally:
        write_json(directory / 'report.json', report)
    print(report['status'], directory / 'report.json')
    return report['status'] != 'pass'


if __name__ == '__main__':
    raise SystemExit(main())
