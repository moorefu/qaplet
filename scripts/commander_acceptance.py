#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise the original Commander file CLI against fixed Node and a supplied APE."""

import argparse
from contextlib import nullcontext
from dataclasses import dataclass, replace
import errno
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

from foundation import host_facts
from input_lock import consume_identity
import node_oracle
from workflow_support import guard_evidence_outputs, identity, now, parse_evidence_json, write_json

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'examples/commander-transform.mjs'
IMPORTS = ROOT / 'tests/fixtures/node-oracle/commander-original-imports.mjs'
FILE_ERRORS = ROOT / 'tests/fixtures/node-commander/file-error-fields.mjs'
NPM_LOCK = ROOT / 'toolchains/npm-m3.lock.json'
DESTINATION = 'converted café.txt'
SOURCE = 'source café.txt'
SOURCE_BYTES = 'héllo, Straße!\n中文 🌎\n'.encode()
RESULT_BYTES = 'HÉLLO, STRASSE!\n中文 🌎\n'.encode()
RETAINED_BYTES = b'existing destination\n'


@dataclass(frozen=True)
class Case:
    name: str
    case_id: str
    arguments: tuple[str, ...]
    exit_code: int
    stdout: tuple[str, ...] = ()
    stderr: tuple[str, ...] = ()
    stdio: str = 'pipes'
    destination: bytes | None = None
    denied: bool = False
    file_error: tuple[str, str] | None = None


def selected_cases(target=None):
    transform = '40-commander-transform'
    help_version = '40-commander-help-version'
    parse = '40-commander-parse-errors'
    files = '40-commander-file-errors'
    args = ('--source', SOURCE, '--output', DESTINATION)
    windows = target == 'win-x64' if target else os.name == 'nt'
    return (
        Case('transform-pipes', transform, args, 0, ('converted\n',), destination=RESULT_BYTES),
        Case('transform-files', transform, ('-s', SOURCE, '-o', DESTINATION), 0, ('converted\n',),
             stdio='regular-files', destination=RESULT_BYTES),
        Case('help', help_version, ('--help',), 0, ('Usage: qaplet-transform', '--source', '--output')),
        Case('version', help_version, ('--version',), 0, ('1.0.0\n',), stdio='regular-files'),
        Case('unknown', parse, (*args, '--bogus'), 1, stderr=("unknown option '--bogus'",)),
        Case('missing-required', parse, ('--source', SOURCE), 1, stderr=('--output', 'required option'), stdio='regular-files'),
        Case('missing-value', parse, ('--source',), 1, stderr=('--source', 'argument missing')),
        Case('missing-file', files, ('--source', 'missing.txt', '--output', DESTINATION), 2,
             file_error=('ENOENT', 'missing.txt')),
        Case('invalid-path', files, ('--source', SOURCE, '--output', 'node_modules'), 2,
             file_error=('EISDIR', 'node_modules')),
        Case('missing-parent', files, ('--source', SOURCE, '--output', f'missing/{DESTINATION}'), 2,
             file_error=('ENOENT', f'missing/{DESTINATION}')),
        Case('denied-destination', files, args, 2, file_error=('EPERM' if windows else 'EACCES', DESTINATION),
             stdio='regular-files', destination=RETAINED_BYTES, denied=True),
        Case('original-imports', '40-commander-original-imports', (), 0),
    )


def file_field_cases(target=None):
    cases = []
    for case in selected_cases(target):
        if case.file_error:
            operation = 'read' if case.name == 'missing-file' else 'write'
            cases.append(replace(case, arguments=(operation, case.file_error[1]), exit_code=0))
    nested = f'{SOURCE}/child'
    cases.append(Case('nested-regular-file', '40-commander-file-errors', ('read', nested), 0,
                      file_error=('ENOTDIR', nested)))
    return cases


def expected_file_fields(case, side, cwd, observed_path, *, windows):
    code, operand = case.file_error
    path, path_spelling = operand, 'argument'
    if windows:
        root = PureWindowsPath(cwd)
        if not root.is_absolute() or not re.fullmatch(r'[A-Za-z]:', root.drive):
            raise ValueError('The Windows fixture directory must have a measured drive')
        path = str(root / operand)
        path_spelling = 'drive-absolute'
        # Older Qaplet builds reported this exact path without the drive prefix.
        rooted = path[len(root.drive):]
        if side == 'product' and observed_path == rooted:
            path, path_spelling = rooted, 'drive-rooted'
        if observed_path != path:
            path_spelling = None
        if side == 'oracle' and case.name == 'nested-regular-file':
            code = 'ENOENT'
        errno = {'ENOENT': -4058, 'EISDIR': -4068, 'EPERM': -4048, 'ENOTDIR': -4052}[code]
    else:
        errno = {'ENOENT': -2, 'EISDIR': -21, 'EACCES': -13, 'ENOTDIR': -20}[code]
    return (dict(errorClass='Error', name='Error', present=['code', 'errno', 'syscall', 'path'],
                 fields=dict(code=code, errno=errno, syscall='open', path=path)), path_spelling)


def package_inputs(args, raw, report):
    materialized = raw / 'package-inputs'
    receipt = raw / 'npm-materialize.json'
    command = [sys.executable, str(ROOT / 'scripts/npm_inputs.py'), 'materialize',
               '--cache', str(args.npm_cache), '--output', str(materialized), '--report', str(receipt)]
    completed = subprocess.run(command, capture_output=True, timeout=60, check=False)
    (raw / 'npm-materialize.stdout.log').write_bytes(completed.stdout)
    (raw / 'npm-materialize.stderr.log').write_bytes(completed.stderr)
    report['npm'] = dict(argv=command, receipt=identity(receipt), exit_code=completed.returncode, lock=identity(NPM_LOCK))
    if completed.returncode:
        raise ValueError('Original offline npm materialization failed')
    return materialized / 'node_modules'


def import_observation(stdout, side):
    actual = json.loads(stdout)
    if not isinstance(actual, dict):
        raise ValueError('Expected an object from the original package import fixture')
    providers = {key: actual.pop(key) for key in ('commandIsEmitter', 'childSpawn', 'childClass', 'fs', 'path', 'util')}
    if (providers['commandIsEmitter'] is not True or
            providers != dict(commandIsEmitter=True, childSpawn='function', childClass='function',
                              fs='function', path='function', util='active')):
        raise ValueError('Original package and builtin imports did not expose their API')
    if side == 'oracle':
        expected = dict(release='node', runtimeVersion='v24.21.0', node='24.21.0')
    else:
        matrix = node_oracle.load(ROOT / 'compat/matrix.json')['identity']
        expected = dict(release='qaplet', runtimeVersion='v' + matrix['version'],
                        qaplet=matrix['version'], quickjs=matrix['engine_commit'])
    if actual != expected:
        raise ValueError(f'Unexpected {side} runtime identity: {actual}')
    return providers | actual


def evaluate_output(case, side, command, fixture, stdout, stderr, output_bytes, preserved, contents, *, target=None):
    exit_code = command['exit_code']
    checks = dict(exit_code=type(exit_code) is int and exit_code == case.exit_code,
                  supervisor=command['supervisor_reason'] is None,
                  fixture_and_input_preserved=preserved, expected_directory_contents=contents,
                  destination=case.destination == output_bytes,
                  stdout=all(part in stdout for part in case.stdout) if case.stdout else not stdout,
                  stderr=all(part in stderr for part in case.stderr) if case.stderr else not stderr)
    fields = expected_fields = path_spelling = None
    if fixture == FILE_ERRORS:
        windows = target == 'win-x64' if target else os.name == 'nt'
        try:
            fields = parse_evidence_json(stdout)
        except ValueError:
            pass
        observed_path = None
        if isinstance(fields, dict) and isinstance(fields.get('fields'), dict):
            observed_path = fields['fields'].get('path')
        expected_fields, path_spelling = expected_file_fields(case, side, command['cwd'], observed_path, windows=windows)
        checks['stdout'] = (fields == expected_fields and
                            (not windows or type(fields['fields']['errno']) is int))
    elif case.file_error:
        match = re.fullmatch(r'qaplet-transform: ([A-Z0-9_]+) \(([a-z]+)\) (.+)\n', stderr)
        if match:
            try:
                fields = (match[1], match[2], json.loads(match[3]))
            except ValueError:
                pass
        code, path = case.file_error
        checks['stderr'] = fields == (code, 'open', path)
    imports = None
    if fixture == IMPORTS:
        try:
            imports = import_observation(stdout, side)
        except (TypeError, ValueError, KeyError) as error:
            imports = {'error': str(error)}
        checks['stdout'] = 'error' not in imports
    return dict(checks=checks, imports=imports, error_fields=fields,
                expected_file_fields=expected_fields, path_spelling=path_spelling, stdout=stdout, stderr=stderr)


def execute(case, side, command, packages, raw, temp_root, environment, fixture, retain):
    log = raw / case.name / side
    log.mkdir(parents=True)
    workspace = nullcontext(log) if retain else TemporaryDirectory(prefix='qaplet-commander-', dir=temp_root)
    with workspace as temporary:
        cwd = Path(temporary)
        shutil.copytree(packages, cwd / 'node_modules')
        if retain:
            shutil.copyfile(packages.parent / 'npm-inputs.json', cwd / 'npm-inputs.json')
        fixture = fixture or (IMPORTS if case.name == 'original-imports' else APP)
        local = cwd / fixture.name
        shutil.copyfile(fixture, local)
        source, output = cwd / SOURCE, cwd / DESTINATION
        source.write_bytes(SOURCE_BYTES)
        denied_errno = None
        if case.denied:
            output.write_bytes(RETAINED_BYTES)
            output.chmod(stat.S_IREAD)
            try:
                with output.open('r+b'):
                    pass
            except PermissionError as error:
                denied_errno = error.errno
            if denied_errno is None:
                output.chmod(stat.S_IREAD | stat.S_IWRITE)
                raise ValueError('Host did not deny opening the read-only destination for write')
        try:
            result = node_oracle.supervised([*command, str(local), *(['--'] if side == 'product' else []),
                                             *case.arguments], log, 30, environment, 1024 * 1024,
                                            case.stdio, cwd=cwd)
            output_bytes = output.read_bytes() if output.is_file() else None
            if output_bytes is not None and not retain:
                (log / DESTINATION).write_bytes(output_bytes)
            expected = {fixture.name, SOURCE, 'node_modules'}
            if retain:
                expected.add('npm-inputs.json')
            if output_bytes is not None:
                expected.add(DESTINATION)
            contents = {path.name for path in cwd.iterdir()} == expected
            preserved = source.read_bytes() == SOURCE_BYTES and local.read_bytes() == fixture.read_bytes()
        finally:
            if case.denied:
                output.chmod(stat.S_IREAD | stat.S_IWRITE)
        observation = dict(command=result, fixture=identity(fixture), permission_rejected_by_host=denied_errno,
                           destination=identity(log / DESTINATION) if output_bytes is not None else None)
        try:
            stdout = Path(result['stdout_log']).read_bytes().decode('utf-8')
            stderr = Path(result['stderr_log']).read_bytes().decode('utf-8')
        except UnicodeDecodeError as error:
            return observation | {'error': str(error)}
        return observation | evaluate_output(case, side, result, fixture, stdout, stderr, output_bytes, preserved, contents)


def matching_outputs(case, left, right):
    # File diagnostics compare the measured fields. Commander parsing diagnostics
    # have their own token and exit-code checks on both sides.
    return (left['error_fields'] == right['error_fields'] and
            (case.name == 'original-imports' or left['stdout'] == right['stdout']))


def windows_file_field_differences(left, right):
    # Paths are in different workspaces and must already be checked on each side.
    differences = ['path'] if left['path_spelling'] != right['path_spelling'] else []
    differences.extend(field for field in ('code', 'errno')
                       if left['error_fields']['fields'][field] != right['error_fields']['fields'][field])
    return differences


def replay_cases(originals, report, raw, target, oracle_command, product_command, lock):
    from m3_native_matrix import (check_command, check_invocation, require, same_actual_leaf,
                                  verify_suite_capture_uniqueness)
    import npm_inputs

    require(report['schema'] == 'qaplet.commander-acceptance.v1' and report['scope'] == 'public-cli-differential'
            and report['retained_case_workspaces'] is True and report['target'] == target
            and report['product_path'] == 'empty', 'Retained Commander CLI execution required')
    expected = selected_cases(target)
    rows = report['cases']
    require([(row['case_id'], row['variant']) for row in rows] == [(case.case_id, case.name) for case in expected],
            'The fixed Commander CLI cases are incomplete or reordered')
    lock_sha256 = identity(NPM_LOCK)['sha256']
    path_type = PureWindowsPath if target == 'win-x64' else PurePosixPath
    commands = [report['oracle']['probe']]
    for case, row in zip(expected, rows):
        catalog_fixture = IMPORTS if case.name == 'original-imports' else APP
        fixture = originals.product_checkout / catalog_fixture.relative_to(ROOT)
        case_files = {fixture.name: identity(fixture),
                      SOURCE: {'size_bytes': len(SOURCE_BYTES), 'sha256': npm_inputs.digest(SOURCE_BYTES)}}
        if case.destination is not None:
            case_files[DESTINATION] = {'size_bytes': len(case.destination), 'sha256': npm_inputs.digest(case.destination)}
        sides = {}
        for side, launcher in (('oracle', oracle_command), ('product', product_command)):
            observed = row[side]
            require('command' in observed, f'{case.name}/{side} did not execute: {observed.get("error")}')
            command = observed['command']
            commands.append(command)
            cwd = path_type(command['cwd'])
            directory = raw / case.name / side
            require(same_actual_leaf(originals.path(str(cwd)), directory), f'{case.name}/{side} workspace differs')
            require(same_actual_leaf(originals.file(observed['fixture']), fixture), f'{case.name}/{side} fixture differs')
            suffix = ['--'] if side == 'product' else []
            require(command['argv'] == [*launcher, str(cwd / fixture.name), *suffix, *case.arguments],
                    f'{case.name}/{side} used a different application or arguments')
            require(type(command['pid']) is int and command['pid'] > 0, f'{case.name}/{side} has no native PID')
            check_invocation(originals, command, {'stdio': case.stdio}, target, str(cwd))
            check_command(originals, command, passed=True)
            npm_inputs.verify_materialized(directory, lock, lock_sha256, case_files=case_files)
            output = directory / DESTINATION
            if case.destination is None:
                require(observed['destination'] is None, f'{case.name}/{side} recorded an unexpected destination')
            else:
                require(same_actual_leaf(originals.file(observed['destination']), output),
                        f'{case.name}/{side} used a different destination')
            denied = errno.EACCES if case.denied else None
            require(observed['permission_rejected_by_host'] == denied, f'{case.name}/{side} did not prove host write denial')
            stdout, stderr = (originals.file(command['logs'][stream]).read_bytes().decode('utf-8')
                              for stream in ('stdout', 'stderr'))
            result = sides[side] = evaluate_output(case, side, command, catalog_fixture, stdout, stderr,
                                                   output.read_bytes() if output.is_file() else None, True, True)
            saved = {field: observed[field] for field in result if field in observed}
            # Text diagnostics use tuples in memory and arrays in the JSON receipt.
            require(json.dumps(result, sort_keys=True) == json.dumps(saved, sort_keys=True),
                    f'{case.name}/{side} saved observations differ from the retained originals')
            require(all(result['checks'].values()), f'{case.name}/{side} did not meet the fixed output and cleanup checks')
        require(matching_outputs(case, sides['oracle'], sides['product']) and row['outputs_match'] is True
                and row['status'] == 'match', f'{case.name} differs from signed Node')
    verify_suite_capture_uniqueness(originals, commands)
    return [case.name for case in expected]


def run(args, raw, report):
    oracle_lock = node_oracle.load(node_oracle.LOCK)
    acquisition = node_oracle.load(args.oracle_acquisition)
    if (acquisition['status'] != 'pass' or acquisition['lock']['sha256'] != identity(node_oracle.LOCK)['sha256']
            or acquisition['signature']['verification'] != 'verified'):
        raise ValueError('A passing acquisition receipt for the signed Oracle lock is required')
    fixture_paths = (FILE_ERRORS,) if args.file_error_fields else (APP, IMPORTS)
    report.update(oracle={}, acquisition=identity(args.oracle_acquisition), flags=oracle_lock['flags'],
                  fixtures=[identity(path) for path in (Path(__file__), *fixture_paths)],
                  product_inputs=identity(args.product_inputs), product=identity(args.cli))
    if args.loader:
        report['loader'] = identity(args.loader)
    if not args.overlay:
        package = node_oracle.load(args.product_inputs)
        product = next(row for row in package['artifacts'] if row['name'] == 'qaplet')
        if (package['status'] != 'pass' or package['controlled_probe'] is not args.controlled_probe
                or product['sha256'] != report['product']['sha256']):
            raise ValueError('CLI differs from the passing Ubuntu SDK build receipt')
        if args.controlled_probe:
            from sdk_node_endurance import verify_application_loader
            consume_identity(package, report, 'probe')
            report['host'] = node_oracle.measured_host()
            node_oracle.require_native_host(report['host'], args.target)
            verify_application_loader(report, package, args.loader, args.loader_manifest)
        report['sdk'] = {key: package['sdk'][key] for key in ('sha256', 'recipe_id')}
    environment = {k: v for k, v in os.environ.items()
                   if k not in ('NODE_OPTIONS', 'NODE_PATH', 'NODE_EXTRA_CA_CERTS', 'NODE_ICU_DATA')}
    product_environment = {key: value for key, value in environment.items() if key.upper() != 'PATH'}
    product_environment['PATH'] = ''
    report['product_path'] = 'empty'
    oracle = node_oracle.configured_oracle(args.oracle_cache, args.target, oracle_lock,
                                           raw / 'oracle-profile', environment, report['oracle'])
    packages = package_inputs(args, raw, report)
    product_command = [str(p) for p in (args.loader, args.cli) if p] + ['run', '--compat=node']
    oracle_command = [str(oracle), *oracle_lock['flags']]
    cases = file_field_cases() if args.file_error_fields else selected_cases()
    fixture = FILE_ERRORS if args.file_error_fields else None
    report['retained_case_workspaces'] = args.retain_case_workspaces
    for case in cases:
        record = dict(case_id=case.case_id, variant=case.name, status='fail')
        report['cases'].append(record)
        for side, command, env in (('oracle', oracle_command, environment), ('product', product_command, product_environment)):
            try:
                record[side] = execute(case, side, command, packages, raw, args.temp_root, env, fixture,
                                       args.retain_case_workspaces)
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                record[side] = {'error': str(error)}
        left, right = record['oracle'], record['product']
        if 'checks' not in left or 'checks' not in right:
            continue
        checks_pass = all(left['checks'].values()) and all(right['checks'].values())
        if args.file_error_fields:
            record['operand'] = case.file_error[1]
            if not checks_pass:
                continue
            if os.name == 'nt':
                differences = windows_file_field_differences(left, right)
                if differences:
                    record.update(status='documented_difference', differing_fields=differences)
                else:
                    record['status'] = 'match'
            elif left['error_fields'] == right['error_fields']:
                record['status'] = 'match'
            continue
        outputs_match = matching_outputs(case, left, right)
        record['outputs_match'] = outputs_match
        if outputs_match and checks_pass:
            record['status'] = 'match'
    statuses = {case['status'] for case in report['cases']}
    if statuses == {'match'}:
        report['status'] = 'pass'
    elif statuses in ({'documented_difference'}, {'match', 'documented_difference'}):
        report['status'] = 'documented_differences'
    else:
        report['status'] = 'mismatch'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('cli', 'product-inputs', 'oracle-cache', 'oracle-acquisition', 'npm-cache', 'report'):
        parser.add_argument('--' + flag, type=lambda value: Path(value).resolve(), required=True)
    for flag in ('loader', 'loader-manifest', 'temp-root'):
        parser.add_argument('--' + flag, type=lambda value: Path(value).resolve())
    parser.add_argument('--target', choices=('linux-x64', 'win-x64', 'linux-arm64', 'darwin-x64', 'darwin-arm64'), required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--overlay', action='store_true', help='Label exploratory APE relink, never SDK acceptance')
    mode.add_argument('--controlled-probe', action='store_true', help='Only accept a matching controlled SDK')
    parser.add_argument('--file-error-fields', action='store_true', help='Record filesystem rejection fields in separate cases')
    parser.add_argument('--retain-case-workspaces', action='store_true', help='Keep both executed case directories for raw replay')
    args = parser.parse_args()
    if args.loader_manifest and not args.controlled_probe:
        parser.error('--loader-manifest requires --controlled-probe')
    raw = args.report.with_name(args.report.stem + '-raw')
    guard_evidence_outputs([args.report, raw], [], roots=[args.npm_cache, args.oracle_cache],
                           files=[args.cli, args.loader, args.loader_manifest, args.product_inputs, args.oracle_acquisition, APP, IMPORTS,
                                  FILE_ERRORS, NPM_LOCK])
    if args.report.exists() or raw.exists():
        raise SystemExit('Refusing to overwrite retained original evidence')
    raw.mkdir(parents=True)
    scope = ('exploratory-overlay' if args.overlay else
             'public-file-error-differential' if args.file_error_fields else 'public-cli-differential')
    report = dict(schema='qaplet.commander-acceptance.v1', status='fail', started_at=now(), host=host_facts(),
                  scope=scope, target=args.target, cases=[])
    if args.controlled_probe:
        report.update(controlled_probe=True, scope='controlled-' + scope)
    try:
        run(args, raw, report)
    except (OSError, ValueError, KeyError, StopIteration, subprocess.SubprocessError) as error:
        report['error'] = str(error)
    report['finished_at'] = now()
    write_json(args.report, report)
    print(report['status'] + ': ' + str(args.report))
    return 0 if report['status'] in ('pass', 'documented_differences') else 1


if __name__ == '__main__':
    sys.exit(main())
