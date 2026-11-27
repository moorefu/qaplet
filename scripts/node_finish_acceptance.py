#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare public natural finish traces and actual OS results with fixed Node."""
import argparse
import json
import os
import shutil
from pathlib import Path

from node_buffer_acceptance import FLAGS, identity, run

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    'hooks.mjs': ('before:1:0\ntick\nmicrotask\nimmediate\nbefore:2:-1\nexit:-1:-1\n', -1, False),
    'unsettled.mjs': ('before:0:undefined\nexit:13:13\n', 13, True),
    'unsettled-zero.mjs': ('exit:13:13\n', 0, True),
    'unsettled-custom.mjs': ('before:-1:-1\nexit:-1:-1\n', -1, False),
    'settled-after-before-exit.mjs': ('before:0:undefined\nsettled\nexit:0:undefined\n', 0, False),
    'natural-signed.cjs': ('exit:0:undefined\nsigned:-2147483648\n', -2147483648, False),
}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--oracle', type=Path, required=True)
    parser.add_argument('--loader', type=Path)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {'artifact': identity(args.artifact), 'oracle': identity(args.oracle),
              'oracle_lock': identity(ROOT / 'toolchains/node-oracle.lock.json'),
              'runner': identity(Path(__file__)), 'oracle_flags': FLAGS, 'cases': []}
    product = [*([args.loader] if args.loader else []), args.artifact, 'run', '--compat=node']
    for name, (expected, signed, warning) in CASES.items():
        original = ROOT / 'tests/fixtures/node-finish' / name
        os_code = signed & (0xffffffff if os.name == 'nt' else 0xff)
        case = {'id': '20-' + Path(name).stem, 'source': identity(original), 'expected_trace': expected,
                'application_code': signed, 'expected_os_code': os_code}
        passed = True
        for provider, command in (('product', product), ('oracle', [args.oracle, *FLAGS])):
            directory = output / name / provider
            directory.mkdir(parents=True)
            fixture = directory / name
            shutil.copyfile(original, fixture)
            result = run([*command, fixture], directory, 'command', timeout=15)
            trace = fixture.with_name(fixture.name + '.trace')
            recorded = trace.read_text(encoding='utf-8') if trace.exists() else None
            stderr = Path(result['stderr']['path']).read_bytes()
            field = b'UNSETTLED_ENTRY' if provider == 'product' else b'Detected unsettled top-level await'
            expected_warning = warning or (provider == 'product' and name == 'unsettled-custom.mjs')
            if expected_warning:
                passed &= field in stderr
            else:
                passed &= not stderr
            passed &= (not result['timed_out'] and result['exit_code'] == os_code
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
