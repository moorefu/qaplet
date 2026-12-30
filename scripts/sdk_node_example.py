#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay the relocated, package-external Node-mode C example and supplied CLI."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import tempfile
from types import SimpleNamespace
from zipfile import BadZipFile, ZipFile

from build_ape import BuildError, identity
from evidence import read_json
from foundation import ROOT, host_facts
from node_oracle import supervised
from startup import select_loader
from workflow_support import guard_evidence_outputs, workspace, write_json

HOST = 'qaplet-node-example.com'
ENTRY = 'sdk/modules/application-node.mjs'
DATA = b'input\0\xc3\xa9\xff\n'
MARKER = b'Host after destroy\n'
EVENT = bytes([0, 255, 17])
MATRIX = 'sdk/compat/matrix.json'


def selected_inputs(package, host, loader):
    members = {row['file']: row for row in package['members']}
    return {'host': host, 'loader': loader, 'cli': members['qaplet.com'],
            'fixture': members[ENTRY], 'matrix': members[MATRIX]}


def verify_bytes(path, expected):
    actual = identity(path)
    if any(actual[key] != expected[key] for key in ('sha256', 'size_bytes')):
        raise ValueError('Supplied bytes differ: ' + str(path))
    return actual


def runtime_environment(work):
    required = {'SYSTEMROOT', 'WINDIR', 'SYSTEMDRIVE'} if os.name == 'nt' else set()
    environment = {name: value for name, value in os.environ.items() if name.upper() in required}
    return dict(environment, PATH='', LANG='C.UTF-8', TZ='UTC',
                TMPDIR=str(work), TEMP=str(work), TMP=str(work))


def host_observation(mode, cwd, stdout, stderr, matrix):
    trace = [json.loads(line) for line in (cwd / 'host.jsonl').read_bytes().splitlines()]
    normal = mode in ('stdout', 'stderr')
    active = normal or mode == 'stop'
    stages = [row['stage'] for row in trace]
    expected_stages = [] if active else ['refused']
    if mode == 'unsafe':
        expected_stages.append('rollback-input-survived')
    expected_stages.append('create')
    if active:
        expected_stages += ['open', 'entry', 'event-accepted']
        expected_stages += ['event-delivered', 'application', 'execution-result'] if normal else ['application']
    expected_stages += ['close', 'quiesce', 'retired', 'destroy', 'host-survived']
    if stages != expected_stages:
        raise ValueError('Unexpected public lifecycle order: ' + repr(stages))
    stages = {row['stage']: {key: value for key, value in row.items() if key != 'stage'} for row in trace}
    for name in ('create', 'close', 'destroy'):
        if stages[name] != {'code': 0}:
            raise ValueError('Host did not complete ' + name)
    if stages['quiesce'] != {'code': 0, 'reason': 6} or stages['retired'] != dict.fromkeys(
            ('operations', 'operation_data_bytes', 'io_endpoints', 'helpers', 'stream_objects', 'stream_bytes'), 0):
        raise ValueError('Host did not establish native retirement')
    closed = read_json(cwd / 'instance-closed.json')
    if (closed['matrix_sha256'], closed['lifecycle'], closed['native_state'], closed['native_handles']) != (
            matrix['matrix_sha256'], 4, 2, 0) or any(
            row['attached'] or row['physical_operation'] or row['helper_retained'] for row in closed['stdio']):
        raise ValueError('Closed capability query reports retained routes')
    if active:
        instance = read_json(cwd / 'instance-open.json')
        attached = [False, False, True] if mode == 'stderr' else [True, True, False]
        routes = [2 if enabled else 1 for enabled in attached]
        if (stages['open'] != {'routes': routes, 'operations': 2, 'event_slots': 1, 'path_bytes': 32768} or
                read_json(cwd / 'static.json') != matrix or instance['matrix_sha256'] != matrix['matrix_sha256'] or
                instance['mode'] != 'node' or instance['lifecycle'] != 0 or
                [(row['stream'], row['configured'], row['attached']) for row in instance['stdio']] != [
                    (index, 'attach' if enabled else 'ignore', enabled) for index, enabled in enumerate(attached)] or
                any(row['kind'] != 2 or not row['route_supported'] for row in instance['stdio'] if row['attached'])):
            raise ValueError('Node capabilities, routes or effective limits differ')
        if (stages['entry'] != {'code': 0, 'phase': 2} or
                stages['event-accepted'] != {'next_code': 21, 'diagnostic_code': 21}):
            raise ValueError('Node entry or bounded accepted Event differs')
        if normal and (stages['event-delivered'] != {'bytes': list(EVENT)} or
                       stages['execution-result'] != {'code': 0, 'type': 0} or
                       stages['application'] != {'drive_code': 0, 'reason': 6, 'exit_code': 17,
                                                 'root_settled': 1, 'lifecycle': 0, 'first_cause': 0, 'cleanup_reason': 0}):
            raise ValueError('Node copied Event or independent application result differs')
        if mode == 'stop' and (stages['application']['first_cause'], stages['application']['drive_code'],
                               stages['application']['reason'], stages['application']['root_settled'],
                               stages['application']['lifecycle'], stages['application']['cleanup_reason']) != (23, 23, 3, 0, 2, 0):
            raise ValueError('Stop did not preserve its first cause before delivery')
    else:
        refusal = stages['refused']
        expected = {'unsafe': 6, 'abi': 2, 'unset': 1}[mode]
        if refusal['code'] != expected or refusal['runtime_returned'] or refusal['cleanup_reason']:
            raise ValueError('Factory refusal returned the wrong error or retained a handle')
        if mode == 'unsafe' and (refusal['primary'] != expected or
                                 refusal['domain'] not in (0, 1, 2) or
                                 bool(refusal['native_error']) != bool(refusal['domain']) or refusal['rollback'] != 1 or
                                 refusal['native_state'] != 2):
            raise ValueError('Unsafe native route refusal lacks OS and rollback evidence')
    expected = {
        'stdout': (b'JS:' + DATA + EVENT + MARKER, MARKER),
        'stderr': (MARKER, b'JS:' + EVENT + MARKER),
        'unsafe': (b'', b''),
    }.get(mode, (MARKER, MARKER))
    if (stdout, stderr) != expected:
        raise ValueError('Attached, ignored or surviving Host route bytes differ')
    return trace


def run_cases(report, directory, relocated, host, loader, timeout, inputs):
    fixture, cli = relocated / ENTRY, relocated / 'qaplet.com'
    matrix_file = relocated / MATRIX
    paths = {'host': host, 'cli': cli, 'fixture': fixture, 'matrix': matrix_file}
    if loader:
        paths['loader'] = Path(loader[0])
    report['relocated'] = {name: verify_bytes(path, inputs[name]) for name, path in paths.items()}
    if os.name == 'posix':
        mode = cli.lstat()
        if not stat.S_ISREG(mode.st_mode) or mode.st_nlink != 1:
            raise ValueError('Relocated CLI must be a private package file')
        # ZIP extraction leaves the portable image non-executable.
        cli.chmod(mode.st_mode | 0o111)
    matrix = {**read_json(matrix_file), 'matrix_sha256': inputs['matrix']['sha256']}
    report['relocated']['cwd_distinct_from_artifact_and_source'] = True

    def execute(name, executable, argv, *, mode=None, stdio='regular-files', input_bytes=b'', exit_code=0):
        cwd = relocated / 'application data' / name
        cwd.mkdir(parents=True)
        environment = runtime_environment(cwd)
        if any(shutil.which(program, path=environment['PATH']) for program in ('node', 'npm')):
            raise ValueError('Node or npm is visible to product PATH lookup')
        command = supervised(list(map(str, [*loader, executable, *argv])), directory / name,
            timeout, environment, 2 * 1024 * 1024, stdio=stdio, cwd=cwd, stdin_bytes=input_bytes)
        command['runtime_environment'] = environment
        report['commands'].append(command)
        observed = {'case_id': name, 'required': True, 'status': 'fail', 'commands': [command],
                    'platform_scope': report['host']['os'], 'local_files': []}
        report['cases'].append(observed)
        target = directory / (name + '-files')
        target.mkdir()
        for path in sorted(cwd.iterdir()):
            if path.is_file():
                saved = target / path.name
                shutil.copyfile(path, saved)
                observed['local_files'].append(verify_bytes(saved, identity(path)))
        try:
            if (command['exit_code'] != exit_code or command['supervisor_reason'] or
                    not command['supervisor_cleanup']['complete'] or command['supervisor_cleanup']['retained_processes_before_cleanup']):
                raise ValueError('Process exit or supervisor cleanup differs')
            stdout = Path(command['stdout_log']).read_bytes()
            stderr = Path(command['stderr_log']).read_bytes()
            if mode:
                observed['trace'] = host_observation(mode, target, stdout, stderr, matrix)
                observed['native_cleanup_complete'] = True
            elif name == 'cli-capabilities':
                if json.loads(stdout) != matrix or stderr:
                    raise ValueError('Relocated CLI capability identity differs')
            elif stdout or not stderr.startswith(b'qaplet: code=14 '):
                raise ValueError('Missing file did not report a module-resolution error')
        except (KeyError, OSError, ValueError) as error:
            observed['reason'] = str(error)
        else:
            observed['status'] = 'pass'

    for mode in ('stdout', 'stderr', 'stop', 'abi', 'unset', 'unsafe'):
        execute('host-' + mode, host, [fixture, mode], mode=mode,
                stdio='pipes' if mode == 'unsafe' else 'regular-files', input_bytes=DATA)
    execute('cli-capabilities', cli, ['capabilities', '--json'])
    invalid = relocated / 'missing import.mjs'
    invalid.write_bytes(b"import './absent dependency.mjs';\n")
    shutil.copyfile(invalid, directory / invalid.name)
    report['missing_import_fixture'] = verify_bytes(directory / invalid.name, identity(invalid))
    for path, case in ((relocated / 'absent entry.mjs', 'missing-entry'), (invalid, 'missing-import')):
        execute('cli-' + case, cli, ['run', '--compat=node', path], exit_code=1)
    report['relocated_after'] = {name: verify_bytes(path, inputs[name]) for name, path in paths.items()}


def replay_scope(producer):
    """An archive can exercise its own sealed example, never certify a clean checkout."""
    identity = producer['sdk_recipe']
    if os.path.lexists(ROOT / '.git'):
        if identity['working_tree_dirty'] is not False:
            raise ValueError('A clean Ubuntu SDK build is required')
        return 'relocated-node-sdk', Path(workspace(ROOT)['main_checkout'])
    from sdk import recipe
    if (os.getenv('GITHUB_ACTIONS') or os.getenv('CI') or producer.get('ci')
            or producer['scope'] != 'build' or (identity['working_tree_dirty'] is not None and identity['working_tree_dirty'] is not False)
            or (identity['working_tree_dirty'] is None) != (identity['git_commit'] is None)
            or recipe() != identity['files']):
        raise ValueError('Local source archive and SDK recipe differ')
    return 'local-archive-node-sdk', ROOT


def main():
    from sdk import check_package
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-report', type=Path, required=True)
    parser.add_argument('--artifact-dir', type=Path, required=True)
    parser.add_argument('--host-report', type=Path, required=True)
    parser.add_argument('--host-artifact', type=Path, required=True)
    parser.add_argument('--loader-dir', type=Path)
    parser.add_argument('--loader-manifest', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--temp-root', type=Path)
    args = parser.parse_args()
    directory = args.output.resolve()
    guard_evidence_outputs([directory], [args.build_report, args.host_report, args.loader_manifest],
        [args.artifact_dir, *([args.loader_dir] if args.loader_dir else [])], [args.host_artifact])
    directory.mkdir(parents=True)
    report = {'scope': 'relocated-node-sdk', 'host': host_facts(), 'status': 'fail', 'commands': [], 'cases': [],
              'consumer_source': identity(Path(__file__)), 'package_reader_source': identity(ROOT / 'scripts/sdk.py')}
    try:
        if platform.system() not in ('Linux', 'Windows'):
            raise BuildError('Relocated Node SDK replay requires Linux or Windows supervision', 'blocked')
        producer, built = read_json(args.build_report), read_json(args.host_report)
        report['scope'], checkout = replay_scope(producer)
        if (producer['status'], producer['host']['os'], built['status'], built['host']['os'],
                built['scope']) != ('pass', 'Linux', 'pass', 'Linux', 'node-example-consume'):
            raise ValueError('A clean Ubuntu SDK and successful Ubuntu package-only example are required')
        report['supplier'] = verify_bytes(args.build_report, built['producer_report'])
        report['host_supplier'] = identity(args.host_report)
        report['source'] = producer['sdk_recipe']['git_commit']
        report['recipe'] = producer['sdk_recipe']['sha256']
        report['sdk'] = producer['sdk']['sha256']
        host = next(item for item in built['artifacts'] if item['name'] == 'qaplet-node-example')
        if host['audit']['status'] != 'pass' or built['package'] != producer['package']:
            raise ValueError('External Host audit or sealed SDK identity differs')
        report['original_host'] = verify_bytes(args.host_artifact, host)
        check_package(producer, args.artifact_dir)
        archive = args.artifact_dir / producer['package']['file']
        report['archive'] = verify_bytes(archive, producer['package'])
        options = SimpleNamespace(loader_dir=args.loader_dir, loader_manifest=args.loader_manifest,
                                  build_report=args.build_report, controlled_probe=False)
        loader = select_loader(options, report)
        inputs = selected_inputs(producer['package'], host, report['loader'] if loader else None)
        with tempfile.TemporaryDirectory(prefix='qaplet SDK relocated ', dir=args.temp_root) as external:
            work = Path(external).resolve()
            if any(work.is_relative_to(base) for base in (ROOT, checkout, args.artifact_dir.resolve())):
                raise ValueError('Execution directory must be outside source and distribution directories')
            report['execution_directory'] = str(work)
            with ZipFile(archive) as sealed:
                sealed.extractall(work)
            check_package(producer, work, check_archive=False)
            local_host = work / HOST
            shutil.copyfile(args.host_artifact, local_host)
            verify_bytes(local_host, host)
            if loader:
                original = Path(loader[0])
                local_loader = work / original.name
                verify_bytes(original, inputs['loader'])
                shutil.copyfile(original, local_loader)
                local_loader.chmod(0o755)
                verify_bytes(local_loader, inputs['loader'])
                loader = [local_loader]
            local_host.chmod(0o755)
            run_cases(report, directory, work, local_host, loader, 30, inputs)
            check_package(producer, work, check_archive=False)
        report['execution_directory_removed'] = not work.exists()
        if loader:
            verify_bytes(original, inputs['loader'])
        verify_bytes(archive, report['archive'])
        verify_bytes(args.host_artifact, report['original_host'])
        if report['execution_directory_removed'] and all(case['status'] == 'pass' for case in report['cases']):
            report['status'] = 'pass'
    except BuildError as error:
        report.update(reason=str(error), status=error.status)
    except (BadZipFile, OSError, ValueError, KeyError, StopIteration) as error:
        report.update(reason=str(error), error_type=type(error).__name__)
    finally:
        write_json(directory / 'report.json', report)
    return 0 if report['status'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
