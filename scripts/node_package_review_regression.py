#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Public package-selection review regressions, identical CLI/Oracle drivers."""
import argparse
from contextlib import nullcontext
import json
import os
import platform
from tempfile import TemporaryDirectory
from pathlib import Path
from node_package_acceptance import completed, package_arguments, package_oracle, run
from workflow_support import identity

ROOT = Path(__file__).resolve().parents[1]
CASE_DRIVERS = {'esm-selection': 'entry.mjs', 'relative-dot': 'entry.cjs',
                'bare-fallback': 'sub/entry.cjs', 'encoded-subpath': 'entry.mjs',
                'colon-imports': 'entry.mjs', 'legacy-subpath-url': 'entry.mjs',
                'package-target-url': 'entry.mjs', 'relative-backslash-posix': 'entry.cjs',
                'directory-index-cjs': 'entry.cjs', 'directory-index-esm': 'entry.mjs',
                'exact-target-url': 'entry.mjs', 'imports-subpath-url': 'entry.cjs',
                'directory-request': 'entry.cjs', 'lookup-backslash-posix': 'entry.cjs'}
POSIX_CASES = {'relative-backslash-posix', 'lookup-backslash-posix'}

def inputs_for(case):
    if case == 'directory-request':
        return {'package.json': b'{}', 'library.js': b'module.exports = "sibling";',
                'library/index.js': b'module.exports = "directory";',
                'library/part': None}
    if case == 'lookup-backslash-posix':
        return {'package.json': b'{}',
                'lookup\\path/node_modules/ordinary-lookup/index.js': b'module.exports = 42;'}
    if case == 'directory-index-esm':
        return {'package.json': b'{}',
                'node_modules/index-fixture/package.json': b'{"type":"module"}',
                'node_modules/index-fixture/index': b'export default 11;',
                'node_modules/index-fixture/index.js': b'export default 42;',
                'node_modules/main-fixture/package.json': b'{"type":"module","main":"./index"}',
                'node_modules/main-fixture/index': b'export default 43;',
                'node_modules/main-fixture/index.js': b'export default 13;'}
    if case == 'directory-index-cjs':
        return {'package.json': b'{}',
                'node_modules/index-fixture/package.json': b'{}',
                'node_modules/index-fixture/index': b'module.exports = 11;',
                'node_modules/index-fixture/index.js': b'module.exports = 42;',
                'node_modules/index-fixture/index.json': b'12',
                'node_modules/main-fixture/package.json': b'{"main":"./index"}',
                'node_modules/main-fixture/index': b'module.exports = 43;',
                'node_modules/main-fixture/index.js': b'module.exports = 13;',
                'node_modules/json-fixture/package.json': b'{}',
                'node_modules/json-fixture/index': b'module.exports = 14;',
                'node_modules/json-fixture/index.json': b'44'}
    if case == 'exact-target-url':
        return {'package.json': b'{}',
                'node_modules/exact-fixture/package.json': b'{"exports":{".":"./answer.mjs?mode=*#literal*",'
                    b'"./same":"./answer.mjs?mode=*#literal*","./pattern/*":"./answer.mjs?mode=*#pattern*"}}',
                'node_modules/exact-fixture/answer.mjs': b'export const url = import.meta.url;'}
    if case == 'imports-subpath-url':
        return {'package.json': b'{"imports":{"#suffix":"imports-fixture/answer.cjs?mode=check#step",'
                    b'"#encoded":"imports-fixture/a%20b.cjs","#extensionless":"imports-fixture/a%20b"}}',
                'node_modules/imports-fixture/package.json': b'{}',
                'node_modules/imports-fixture/answer.cjs': b'module.exports = {value: 42};',
                'node_modules/imports-fixture/a b.cjs': b'module.exports = 43;',
                'node_modules/imports-fixture/a b.js': b'module.exports = 44;'}
    if case == 'esm-selection':
        return {'package.json': b'{}', 'node_modules/one/package.json': b'{"type":"module","main":"a"}',
                'node_modules/one/a.js': b'export const value=42;'}
    if case == 'relative-dot':
        return {'package.json': b'{}', 'value.cjs': b'module.exports=42;', 'extension.js': b'module.exports=42;',
                'directory/index.js': b'module.exports=42;', '..hidden.cjs': b'module.exports=43;',
                'node_modules/legacy/package.json': b'{"main":"missing/../a"}',
                'node_modules/legacy/a.js': b'module.exports=42;',
                'node_modules/sub/package.json': b'{}', 'node_modules/sub/value.cjs': b'module.exports=42;'}
    if case == 'relative-backslash-posix':
        return {'package.json': b'{}', '.\\value.cjs': b'module.exports=43;', '..\\value.cjs': b'module.exports=42;'}
    if case == 'bare-fallback':
        return {'sub/node_modules/single.js': b'module.exports=7;',
                'sub/node_modules/nomatch': None, 'node_modules/nomatch/index.js': b'module.exports=42;',
                'sub/node_modules/blocked/package.json': b'{"exports":{"./other":"./a.cjs"}}',
                'sub/node_modules/blocked.js': b'module.exports=1;', 'node_modules/blocked/index.js': b'module.exports=1;',
                'sub/node_modules/broken-config/package.json': b'{',
                'node_modules/broken-config/index.js': b'module.exports=1;',
                'sub/node_modules/missing-target/package.json': b'{"exports":"./absent.cjs"}',
                'node_modules/missing-target/index.js': b'module.exports=1;',
                'sub/node_modules/invalid-main/package.json': b'{"main":"./absent.cjs"}',
                'node_modules/invalid-main/index.js': b'module.exports=1;'}
    if case == 'legacy-subpath-url':
        return {'package.json': b'{}', 'node_modules/legacy-url/package.json': b'{}',
                'node_modules/legacy-url/a b.mjs': b'export const url = import.meta.url;'}
    if case == 'package-target-url':
        return {'package.json': b'{}',
                'node_modules/target-url/package.json': b'{"exports":{".":"./entry.mjs?token=%2F#%5c",'
                    b'"./variant":"./entry.mjs?token=%2f#%5c","./bad":"./a%5Cb.mjs","./check":"./check.mjs"},'
                    b'"imports":{"#suffix":"./entry.mjs?token=%2F#%5c","#bad":"./a%2Fb.mjs"}}',
                'node_modules/target-url/check.mjs': b'export const importHere = name => import(name);',
                'node_modules/target-url/entry.mjs': b'export const url = import.meta.url;'}
    return {'package.json': b'{"imports":{"#codec:v1":"./node_modules-not-a-package.mjs"}}',
            'node_modules-not-a-package.mjs': b'export default 42;',
            'node_modules/encoded/package.json': b'{"exports":{"./a%20b":"./answer.mjs","./a:b":"./answer.mjs","./files/*":"./*.mjs"}}',
            'node_modules/encoded/answer.mjs': b'export default 42;',
            'node_modules/encoded/a b.mjs': b'export default 43;'}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    package_arguments(parser)
    parser.add_argument('--case', choices=CASE_DRIVERS, action='append')
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = dict(scope=__doc__, runner=identity(__file__), host=platform.platform(),
                  artifact=identity(args.artifact), cases=[], not_run=[])
    oracle = package_oracle(args, output, report)
    if oracle is None:
        return 1
    for case in args.case or CASE_DRIVERS:
        native_posix = case in POSIX_CASES
        if native_posix and os.name == 'nt':
            report['not_run'].append(dict(id=case, optional=True, reason='POSIX literal backslash path components'))
            continue
        entry = Path(CASE_DRIVERS[case])
        driver = ROOT / 'tests/fixtures/node-package' / (case + entry.suffix)
        for kind, command in [('product', [*([args.loader] if args.loader else []), args.artifact, 'run', '--compat=node']),
                              ('oracle', oracle)]:
            label = case + '-' + kind
            inputs, empty_directories = [], []
            retained = []
            fixture_root = TemporaryDirectory(prefix='qaplet-package-posix-', dir='/tmp') if native_posix else nullcontext(output / label)
            with fixture_root as fixture:
                fixture = Path(fixture)
                for name, content in {**inputs_for(case), entry: driver.read_bytes()}.items():
                    path = fixture / name
                    if content is None:
                        path.mkdir(parents=True)
                        empty_directories.append(str(path))
                    else:
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(content)
                        inputs.append(identity(path))
                        if native_posix:
                            kept = output / f'{label}-{len(inputs)}.bin'
                            kept.write_bytes(path.read_bytes())
                            retained.append(dict(original=str(path), copy=identity(kept)))
                row = run([*command, fixture / entry], output, label, cwd=fixture)
            stderr = Path(row['stderr']['path']).read_bytes()
            passed = completed(row) and not row['stdout']['size_bytes']
            deprecation = case in ('esm-selection', 'directory-index-esm')
            passed = passed and (stderr.count(b'DEP0151') == 1 if deprecation else not stderr)
            report['cases'].append(dict(id=case, kind=kind, driver=identity(driver), inputs=inputs, empty_directories=empty_directories,
                                       retained_native_inputs=retained, native_fixture_removed=not fixture.exists() if native_posix else None,
                                       command=row, status='pass' if passed else 'fail'))
    report['status'] = ('pass' if all(row['status'] == 'pass' for row in report['cases']) else 'fail') if report['cases'] else 'partial'
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(report['status'])
    return 0 if report['status'] == 'pass' else 1

if __name__ == '__main__':
    raise SystemExit(main())
