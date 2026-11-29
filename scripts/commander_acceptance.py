#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise the original Commander file CLI against fixed Node and a supplied APE."""

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

from foundation import host_facts
import node_oracle
from workflow_support import guard_evidence_outputs, identity, now, write_json

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'examples/commander-transform.mjs'
IMPORTS = ROOT / 'tests/fixtures/node-oracle/commander-original-imports.mjs'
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


def selected_cases():
    transform = '40-commander-transform'
    help_version = '40-commander-help-version'
    parse = '40-commander-parse-errors'
    files = '40-commander-file-errors'
    args = ('--source', SOURCE, '--output', DESTINATION)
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
        Case('denied-destination', files, args, 2, file_error=('EPERM' if os.name == 'nt' else 'EACCES', DESTINATION),
             stdio='regular-files', destination=RETAINED_BYTES, denied=True),
        Case('original-imports', '40-commander-original-imports', (), 0),
    )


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
    providers = {key: actual.pop(key) for key in ('commandIsEmitter', 'childSpawn', 'childClass', 'fs', 'path', 'util')}
    if providers != dict(commandIsEmitter=True, childSpawn='function', childClass='function',
                         fs='function', path='function', util='active'):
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


def execute(case, side, command, packages, raw, temp_root, environment):
    with TemporaryDirectory(prefix='qaplet-commander-', dir=temp_root) as temporary:
        cwd = Path(temporary)
        shutil.copytree(packages, cwd / 'node_modules')
        fixture = IMPORTS if case.name == 'original-imports' else APP
        local = cwd / fixture.name
        shutil.copyfile(fixture, local)
        source, output = cwd / SOURCE, cwd / DESTINATION
        source.write_bytes(SOURCE_BYTES)
        log = raw / case.name / side
        log.mkdir(parents=True)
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
            if output_bytes is not None:
                (log / DESTINATION).write_bytes(output_bytes)
            output_absent = sorted(path.name for path in cwd.iterdir()) == sorted(
                [fixture.name, SOURCE, 'node_modules'] + ([DESTINATION] if output_bytes is not None else []))
            preserved = source.read_bytes() == SOURCE_BYTES and local.read_bytes() == fixture.read_bytes()
        finally:
            if case.denied:
                output.chmod(stat.S_IREAD | stat.S_IWRITE)
        stdout = Path(result['stdout_log']).read_bytes().decode('utf-8')
        stderr = Path(result['stderr_log']).read_bytes().decode('utf-8')
        checks = dict(exit_code=result['exit_code'] == case.exit_code, supervisor=result['supervisor_reason'] is None,
                      fixture_and_input_preserved=preserved, expected_directory_contents=output_absent,
                      destination=case.destination == output_bytes,
                      stdout=all(part in stdout for part in case.stdout) if case.stdout else not stdout,
                      stderr=all(part in stderr for part in case.stderr) if case.stderr else not stderr)
        fields = None
        if case.file_error:
            match = re.fullmatch(r'qaplet-transform: ([A-Z0-9_]+) \(([a-z]+)\) (.+)\n', stderr)
            fields = (match[1], match[2], json.loads(match[3])) if match else None
            code, path = case.file_error
            checks['stderr'] = fields == (code, 'open', path)
        imports = None
        if fixture == IMPORTS:
            try:
                imports = import_observation(stdout, side)
            except (ValueError, KeyError) as error:
                imports = {'error': str(error)}
            checks['stdout'] = 'error' not in imports
        return dict(command=result, fixture=identity(fixture), checks=checks, imports=imports, error_fields=fields,
                    permission_rejected_by_host=denied_errno,
                    destination=identity(log / DESTINATION) if output_bytes is not None else None,
                    stdout=stdout, stderr=stderr)


def run(args, raw, report):
    oracle_lock = node_oracle.load(node_oracle.LOCK)
    acquisition = node_oracle.load(args.oracle_acquisition)
    if (acquisition['status'] != 'pass' or acquisition['lock']['sha256'] != identity(node_oracle.LOCK)['sha256']
            or acquisition['signature']['verification'] != 'verified'):
        raise ValueError('A passing acquisition receipt for the signed Oracle lock is required')
    report.update(oracle={}, acquisition=identity(args.oracle_acquisition), flags=oracle_lock['flags'],
                  fixtures=[identity(Path(__file__)), identity(APP), identity(IMPORTS)],
                  product_inputs=identity(args.product_inputs), product=identity(args.cli))
    if args.loader:
        report['loader'] = identity(args.loader)
    if not args.overlay:
        package = node_oracle.load(args.product_inputs)
        product = next(row for row in package['artifacts'] if row['name'] == 'qaplet')
        if package['status'] != 'pass' or package['controlled_probe'] or product['sha256'] != report['product']['sha256']:
            raise ValueError('CLI differs from the passing Ubuntu SDK build receipt')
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
    for case in selected_cases():
        record = dict(case_id=case.case_id, variant=case.name, status='fail')
        report['cases'].append(record)
        left = record['oracle'] = execute(case, 'oracle', oracle_command, packages, raw, args.temp_root, environment)
        right = record['product'] = execute(case, 'product', product_command, packages, raw, args.temp_root, product_environment)
        # Compare stdout bytes for the successful interaction and structured fields for file errors.
        # The exit/route/option checks cover Commander diagnostics without requiring an entire message.
        outputs_match = left['error_fields'] == right['error_fields']
        if case.name != 'original-imports':
            outputs_match &= left['stdout'] == right['stdout']
        record['outputs_match'] = outputs_match
        if outputs_match and all(left['checks'].values()) and all(right['checks'].values()):
            record['status'] = 'match'
    report['status'] = 'pass' if all(c['status'] == 'match' for c in report['cases']) else 'mismatch'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('cli', 'product-inputs', 'oracle-cache', 'oracle-acquisition', 'npm-cache', 'report'):
        parser.add_argument('--' + flag, type=lambda value: Path(value).resolve(), required=True)
    for flag in ('loader', 'temp-root'):
        parser.add_argument('--' + flag, type=lambda value: Path(value).resolve())
    parser.add_argument('--target', choices=('linux-x64', 'win-x64', 'linux-arm64', 'darwin-x64', 'darwin-arm64'), required=True)
    parser.add_argument('--overlay', action='store_true', help='Label exploratory APE relink, never SDK acceptance')
    args = parser.parse_args()
    raw = args.report.with_name(args.report.stem + '-raw')
    guard_evidence_outputs([args.report, raw], [], roots=[args.npm_cache, args.oracle_cache],
                           files=[args.cli, args.loader, args.product_inputs, args.oracle_acquisition, APP, IMPORTS, NPM_LOCK])
    if args.report.exists() or raw.exists():
        raise SystemExit('Refusing to overwrite retained original evidence')
    raw.mkdir(parents=True)
    report = dict(schema='qaplet.commander-acceptance.v1', status='fail', started_at=now(), host=host_facts(),
                  scope='exploratory-overlay' if args.overlay else 'public-cli-differential', target=args.target, cases=[])
    try:
        run(args, raw, report)
    except (OSError, ValueError, KeyError, StopIteration, subprocess.SubprocessError) as error:
        report['error'] = str(error)
    report['finished_at'] = now()
    write_json(args.report, report)
    print(report['status'] + ': ' + str(args.report))
    return 0 if report['status'] == 'pass' else 1


if __name__ == '__main__':
    sys.exit(main())
