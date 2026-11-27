#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run public execution fixtures on Qaplet and, where applicable, fixed Node."""
import argparse
import json
import os
from pathlib import Path
import platform

from node_buffer_acceptance import FLAGS, NODE_ENVIRONMENT_VARIABLES, identity, run
from node_oracle import oracle_binary

ROOT = Path(__file__).resolve().parents[1]
MISSING_SURFACE = 'performance-missing.mjs'
CASES = ('performance.cjs', 'performance.mjs', 'performance-shape.cjs', MISSING_SURFACE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--oracle', type=Path, required=True)
    parser.add_argument('--loader', type=Path)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--case', action='append', choices=(*CASES, 'long-root-wait.mjs'))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)

    target = 'win-x64' if os.name == 'nt' else 'linux-x64'
    lock_path = ROOT / 'toolchains/node-oracle.lock.json'
    lock = json.loads(lock_path.read_text(encoding='utf-8'))
    _, archive, executable = oracle_binary(args.oracle.resolve().parents[2], target, lock)
    oracle_identity = identity(args.oracle)
    if oracle_identity['sha256'] != executable['sha256'] or FLAGS != lock['flags']:
        raise ValueError('Fixed original Oracle/profile required')

    sentinels = {key: 'qaplet-execution-sentinel-' + key for key in NODE_ENVIRONMENT_VARIABLES}
    environment = dict(os.environ, **sentinels)
    report = {
        'scope': '18-execution-public-cli',
        'target': target,
        'runner': identity(Path(__file__)),
        'artifact': identity(args.artifact),
        'oracle': oracle_identity,
        'oracle_flags': FLAGS,
        'oracle_original_archive': archive,
        'oracle_original_executable': executable,
        'oracle_lock': identity(lock_path),
        'environment_sentinels_before_sanitizing': sentinels,
        'cleared_environment_variables': list(NODE_ENVIRONMENT_VARIABLES),
        'host': platform.platform(),
        'cases': [],
    }
    product_command = [*([args.loader] if args.loader else []), args.artifact, 'run', '--compat=node']
    for name in args.case or CASES:
        fixture = ROOT / 'tests/fixtures/node-execution' / name
        product = run([*product_command, fixture], args.output_dir, name + '-product', env=environment)
        case = {'id': '18-' + name, 'fixture': identity(fixture), 'product': product}
        if name == MISSING_SURFACE:
            case['scope'] = 'product-only-absence'
            case['dependency'] = identity(fixture.with_name('performance-missing-export.mjs'))
            executions = (product,)
        else:
            oracle = run([args.oracle, *FLAGS, fixture], args.output_dir, name + '-oracle', env=environment)
            case['oracle'] = oracle
            executions = (product, oracle)
        passed = all(result['exit_code'] == 0 and not result['timed_out'] and
                     not result['stdout']['size_bytes'] and not result['stderr']['size_bytes']
                     for result in executions)
        case['status'] = 'pass' if passed else 'fail'
        report['cases'].append(case)

    report['status'] = 'pass' if all(case['status'] == 'pass' for case in report['cases']) else 'fail'
    (args.output_dir / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(report['status'])
    return 0 if report['status'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
