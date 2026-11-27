#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare public natural finish traces and actual OS results with fixed Node."""
import argparse
import json
import os
import platform
import shutil
from pathlib import Path

from foundation import host_facts
from node_buffer_acceptance import FLAGS, identity
from node_oracle import oracle_binary
from node_package_acceptance import run

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    'hooks.mjs': ('before:1:0\ntick\nmicrotask\nimmediate\nbefore:2:-1\nexit:-1:-1\n', -1, False),
    'unsettled.mjs': ('before:0:undefined\nexit:13:13\n', 13, True),
    'unsettled-zero.mjs': ('exit:13:13\n', 0, True),
    'unsettled-throw.mjs': ('13', 0, True),
    'unsettled-tagged.mjs': ('13', 0, True),
    'settled-tagged.mjs': ('0', 0, False),
    'unsettled-custom.mjs': ('before:-1:-1\nexit:-1:-1\n', -1, False),
    'settled-after-before-exit.mjs': ('before:0:undefined\nsettled\nexit:0:undefined\n', 0, False),
    'natural-signed.cjs': ('exit:0:undefined\nsigned:-2147483648\n', -2147483648, False),
    'exit-throw-unset.cjs': ('exit:0:undefined\n', 1, False),
    'exit-throw-zero.cjs': ('exit:0:0\n', 0, False),
    'exit-throw-seven.cjs': ('exit:7:7\n', 7, False),
    'exit-throw-cleared.cjs': ('exit:7:7\n', 1, False),
}
EXIT_ERRORS = {name: b'natural-exit-hook-failure' for name in CASES if name.startswith('exit-throw-')}
EXIT_ERRORS['unsettled-throw.mjs'] = b'final hook'
TAGGED_EXITS = ('unsettled-tagged.mjs', 'settled-tagged.mjs')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--oracle', type=Path, required=True)
    parser.add_argument('--loader', type=Path)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    args.artifact = args.artifact.resolve(strict=True)
    args.oracle = args.oracle.resolve(strict=True)
    args.loader = args.loader.resolve(strict=True) if args.loader else None
    lock_file = ROOT / 'toolchains/node-oracle.lock.json'
    lock = json.loads(lock_file.read_text(encoding='utf-8'))
    host = host_facts()
    system = {'Linux': 'linux', 'Darwin': 'darwin', 'Windows': 'win'}[host['os']]
    arch = {'x86_64': 'x64', 'aarch64': 'arm64'}[host['execution_arch']]
    target = system + '-' + arch
    _, archive, executable = oracle_binary(args.oracle.parents[2], target, lock)
    oracle = identity(args.oracle)
    if oracle['sha256'] != executable['sha256'] or FLAGS != lock['flags']:
        raise ValueError('Oracle executable/profile differs from the fixed original archive')
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {'artifact': identity(args.artifact), 'oracle': oracle, 'oracle_lock': identity(lock_file),
              'oracle_archive': archive, 'oracle_flags': FLAGS, 'target': target, 'host': platform.platform(),
              'runner': identity(Path(__file__)), 'cases': []}
    product = [*([args.loader] if args.loader else []), args.artifact, 'run', '--compat=node']
    matrix = json.loads((ROOT / 'compat/matrix.json').read_text(encoding='utf-8'))
    diagnostic_difference = next(entry for entry in matrix['entries']
                                 if entry['id'] == '20-node-process-unsettled-custom-diagnostic')
    for name, (expected, signed, warning) in CASES.items():
        original = ROOT / 'tests/fixtures/node-finish' / name
        os_code = signed & (0xffffffff if os.name == 'nt' else 0xff)
        case = {'id': '20-' + Path(name).stem, 'source': identity(original), 'expected_trace': expected,
                'application_code': signed, 'expected_os_code': os_code}
        different_diagnostic = target in diagnostic_difference['platforms'] and case['id'] in diagnostic_difference['cases']
        if different_diagnostic:
            case['known_difference'] = diagnostic_difference['difference']
        passed = True
        for provider, command in (('product', product), ('oracle', [args.oracle, *FLAGS])):
            directory = output / name / provider
            directory.mkdir(parents=True)
            fixture = directory / name
            shutil.copyfile(original, fixture)
            result = run([*command, fixture], directory, 'command', cwd=directory)
            if name == 'unsettled-throw.mjs' or name in TAGGED_EXITS:
                trace = directory / 'events.log'
            else:
                trace = fixture.with_name(fixture.name + '.trace')
            recorded = trace.read_text(encoding='utf-8') if trace.exists() else None
            stderr = Path(result['stderr']['path']).read_bytes()
            field = b'UNSETTLED_ENTRY' if provider == 'product' else b'Detected unsettled top-level await'
            expected_fields = []
            if warning or (provider == 'product' and different_diagnostic):
                expected_fields.append(field)
            if name in EXIT_ERRORS:
                expected_fields.append(EXIT_ERRORS[name])
                if provider == 'product':
                    expected_fields.append(b'code=7 ')
            if name in TAGGED_EXITS:
                expected_fields.append(b'code=6 UNSUPPORTED' if provider == 'product' else b'ERR_UNKNOWN_BUILTIN_MODULE')
            passed &= all(field in stderr for field in expected_fields) if expected_fields else not stderr
            passed &= (result['reaped'] and not result['supervisor_reason'] and result['exit_code'] == os_code
                       and not result['stdout']['size_bytes'] and recorded == expected)
            case[provider] = {**result, 'fixture': identity(fixture), 'trace': recorded,
                              'trace_file': identity(trace) if trace.exists() else None}
        passed &= case['oracle']['exit_code'] == case['product']['exit_code']
        case['status'] = 'pass' if passed else 'fail'
        report['cases'].append(case)
    report['status'] = 'pass' if all(case['status'] == 'pass' for case in report['cases']) else 'fail'
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(report['status'])
    return report['status'] != 'pass'

if __name__ == '__main__':
    raise SystemExit(main())
