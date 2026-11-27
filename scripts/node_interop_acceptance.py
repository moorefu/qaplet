#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run development-only interop comparisons or the separate Qaplet Core probe."""
import argparse
import json
import re
from pathlib import Path
from node_buffer_acceptance import FLAGS, NODE_ENVIRONMENT_VARIABLES, identity, run

ROOT = Path(__file__).resolve().parents[1]
FIXED_SUITE = 'tests/fixtures/node-oracle/interop-suite.json'

def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog='For fixed Oracle acceptance, use scripts/node_oracle.py run --suite ' + FIXED_SUITE + '.')
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--oracle', type=Path, help='Unverified local Node executable for development comparisons')
    parser.add_argument('--loader', type=Path)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--case', action='append')
    parser.add_argument('--core-deadline', action='store_true', help='Separate Qaplet Core budget probe; no Oracle equivalence')
    args = parser.parse_args()
    if not args.core_deadline and args.oracle is None:
        parser.error('--oracle is required for a development comparison')
    args.output_dir.mkdir(parents=True, exist_ok=False)
    fixtures = ROOT / 'tests/fixtures/node-interop'
    report = {'scope': 'node-interop-controlled-core-deadline' if args.core_deadline else 'node-interop-development-only',
              'fixed_oracle_eligible': False, 'fixed_oracle_suite': FIXED_SUITE, 'runner': identity(__file__),
              'artifact': identity(args.artifact), 'oracle': None if args.core_deadline else identity(args.oracle),
              'oracle_flags': [] if args.core_deadline else FLAGS, 'cleared_environment_variables': list(NODE_ENVIRONMENT_VARIABLES),
              'fixtures': [identity(path) for path in sorted(fixtures.rglob('*')) if path.is_file()], 'cases': []}
    for name in args.case or (['core.cjs'] if args.core_deadline else ['sync.cjs']):
        fixture = fixtures / name
        product = run([*([args.loader] if args.loader else []), args.artifact, *(['--timeout-ms', '2000'] if args.core_deadline else []),
                       'run', '--compat=node', fixture], args.output_dir, name + '-product')
        oracle = ({'status': 'not_run', 'reason': 'Qaplet Core execution budget is a separate product contract'} if args.core_deadline else
                  run([args.oracle, *FLAGS, fixture], args.output_dir, name + '-oracle'))
        passed = (product['exit_code'] == 1 and not product['timed_out'] and not product['stdout']['size_bytes'] and
                  re.search(rb'\bcode=17\b', Path(product['stderr']['path']).read_bytes()) is not None) if args.core_deadline else all(item['exit_code'] == 0 and not item['timed_out'] and
                     not item['stdout']['size_bytes'] and not item['stderr']['size_bytes']
                     for item in (product, oracle))
        report['cases'].append({'fixture': identity(fixture), 'product': product, 'oracle': oracle,
                                'status': 'pass' if passed else 'fail'})
    report['status'] = 'pass' if all(c['status'] == 'pass' for c in report['cases']) else 'fail'
    (args.output_dir / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(report['status'] if args.core_deadline else 'Development comparison ' + report['status'])
    return 0 if report['status'] == 'pass' else 1

if __name__ == '__main__':
    raise SystemExit(main())
