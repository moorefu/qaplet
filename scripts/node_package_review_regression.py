#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Public package-selection review regressions, identical CLI/Oracle drivers."""
import argparse
import json
import platform
from pathlib import Path
from node_package_acceptance import run
from node_buffer_acceptance import identity, FLAGS

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--oracle', type=Path, required=True)
    parser.add_argument('--loader', type=Path)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--case', choices=['esm-selection', 'relative-dot'], action='append')
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = dict(scope=__doc__, runner=identity(__file__), host=platform.platform(),
                  artifact=identity(args.artifact), oracle=identity(args.oracle), flags=FLAGS, cases=[])
    for case in args.case or ['esm-selection', 'relative-dot']:
        driver = ROOT / 'tests/fixtures/node-package' / (case + ('.cjs' if case == 'relative-dot' else '.mjs'))
        for kind, command in [('product', [*([args.loader] if args.loader else []), args.artifact, 'run', '--compat=node']),
                              ('oracle', [args.oracle, *FLAGS])]:
            fixture = output / (case + '-' + kind)
            (fixture / 'node_modules/one').mkdir(parents=True)
            extension = '.cjs' if case == 'relative-dot' else '.mjs'
            initial = {'package.json': b'{}', 'node_modules/one/package.json': b'{"type":"module","main":"a"}',
                       'node_modules/one/a.js': b'export const value=42;', 'entry' + extension: driver.read_bytes()}
            if case == 'relative-dot':
                initial = {'package.json': b'{}', 'value.cjs': b'module.exports=42;', 'extension.js': b'module.exports=42;',
                           'directory/index.js': b'module.exports=42;',
                           'node_modules/legacy/package.json': b'{"main":"missing/../a"}',
                           'node_modules/legacy/a.js': b'module.exports=42;',
                           'node_modules/sub/package.json': b'{}',
                           'node_modules/sub/value.cjs': b'module.exports=42;',
                           'entry.cjs': driver.read_bytes()}
            for name, content in initial.items():
                (fixture / name).parent.mkdir(parents=True, exist_ok=True)
                (fixture / name).write_bytes(content)
            inputs = [identity(fixture / name) for name in initial]
            row = run([*command, fixture / ('entry' + extension)], output, case + '-' + kind)
            stderr = Path(row['stderr']['path']).read_bytes()
            passed = row['reaped'] and not row['timed_out'] and row['exit_code'] == 0 and not row['stdout']['size_bytes']
            passed = passed and (stderr.count(b'DEP0151') == 1 if case == 'esm-selection' else not stderr)
            report['cases'].append(dict(id=case, kind=kind, driver=identity(driver), inputs=inputs,
                                       command=row, status='pass' if passed else 'fail'))
    report['status'] = 'pass' if all(row['status'] == 'pass' for row in report['cases']) else 'fail'
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(report['status'])
    return 0 if report['status'] == 'pass' else 1

if __name__ == '__main__':
    raise SystemExit(main())
