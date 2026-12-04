#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare unchanged assertion-only module files through public CLI entry points."""
import argparse
import json
import os
from pathlib import Path
from node_buffer_acceptance import FLAGS, NODE_ENVIRONMENT_VARIABLES, identity, run

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--oracle', type=Path, required=True)
    parser.add_argument('--loader', type=Path)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--case', action='append')
    parser.add_argument('--controlled-candidate', action='store_true')
    parser.add_argument('--deferred-formats', action='store_true', help='B20 known unsupported ESM formats; product contract only')
    parser.add_argument('--product-only', action='store_true',help='Separate controlled intrinsic-hardening profile; no Oracle parity claim')
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    if args.deferred_formats:
        args.product_only=True
        args.case=['deferred-esm/deferred-'+ext+'.mjs' for ext in ('node','wasm','ts','mts','cts')]
        args.case.append('deferred-esm/deferred-attributes.mjs')
    report = {'scope': 'node-format-known-unsupported-product-contract' if args.deferred_formats else 'node-format-controlled-intrinsic-hardening' if args.product_only else 'node-format-controlled-candidate-public-files' if args.controlled_candidate else 'node-format-public-files', 'controlled_probe': args.controlled_candidate or (args.product_only and not args.deferred_formats), 'runner': identity(Path(__file__)),
              'artifact': identity(args.artifact), 'oracle': identity(args.oracle),
              'oracle_flags': FLAGS, 'cleared_environment_variables': list(NODE_ENVIRONMENT_VARIABLES), 'cases': []}
    for name in args.case or (['captured-url-service.mjs'] if args.product_only else ['extension-module/.cjs','extension-module/.json','extension-module/.mjs','extension-module/.hidden','extension-commonjs/esm-main','extension-typeless/esm-main','extension-commonjs/esm-main.xyz','extension-typeless/esm-main.xyz','package-bom.mjs','extension-module/entry.mjs','extension-module/entry.cjs','extension-commonjs/entry.cjs','extension-typeless/entry.cjs','extension-commonjs/main.xyz','extension-typeless/main.xyz','extension-module/main.xyz','body-boundary.cjs','plain.js','lexical.js','identity.mjs','type-module/entry.js','type-commonjs/entry.js','source-utf8.mjs','source-utf8.cjs','bom-shebang.mjs','bom-shebang.cjs','bom-shebang.js','runtime-once.cjs','dynamic.cjs','handled-evaluation.mjs','unhandled-evaluation.mjs','resolution-errors.mjs','unknown-extension-attributes.mjs','long-query.mjs','body-boundary-observer.cjs','metadata-own-fields.cjs','source-nul.mjs','source-nul.cjs','format-warnings.cjs','format-warning-order.cjs','warning-plain/a.js','warning-common/bad.cjs']):
        fixture = ROOT / 'tests/fixtures/node-format' / name
        product = run([*([args.loader] if args.loader else []), args.artifact,
                       'run', '--compat=node', fixture], args.output_dir, name.replace('/','-') + '-product')
        oracle = ({'status':'not_run','reason':'B20 recognized unprovided format contract; no Oracle parity claim' if args.deferred_formats else 'Controlled owned-loader URL hardening; fixed Node public href-prototype failure is retained separately, not parity'} if args.product_only else run([args.oracle, *FLAGS, fixture], args.output_dir, name.replace('/','-') + '-oracle'))
        rejected = name in ('extension-commonjs/esm-main.xyz','extension-typeless/esm-main.xyz','extension-module/.cjs','extension-module/main.xyz','body-boundary.cjs','bom-shebang.cjs','bom-shebang.js','unhandled-evaluation.mjs','warning-common/bad.cjs')
        default_warning=name in ('warning-plain/a.js','warning-common/bad.cjs')
        def diagnostic(item):
            text=Path(item['stderr']['path']).read_bytes()
            return (b'Warning:' in text and ((b'MODULE_TYPELESS_PACKAGE_JSON' in text)==(name=='warning-plain/a.js'))) if default_warning else (bool(text) if rejected else not text)
        passed = all(not item['timed_out'] and not item['stdout']['size_bytes'] and
                     (item['exit_code'] != 0 if rejected else item['exit_code'] == 0) and diagnostic(item)
                     for item in ([product] if args.product_only else [product, oracle]))
        report['cases'].append({'fixture': identity(fixture), 'product': product,
                                'oracle': oracle, 'expected': 'reject' if rejected else 'pass',
                                'status': 'pass' if passed else 'fail'})
    report['status'] = 'pass' if all(c['status'] == 'pass' for c in report['cases']) else 'fail'
    (args.output_dir / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(report['status'])
    return 0 if report['status'] == 'pass' else 1

if __name__ == '__main__':
    raise SystemExit(main())
