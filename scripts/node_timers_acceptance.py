#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run public timer fixtures with the fixed Node Oracle where applicable."""
import argparse
import json
import os
from pathlib import Path
import platform

from node_buffer_acceptance import FLAGS, NODE_ENVIRONMENT_VARIABLES, identity, run
from node_oracle import oracle_binary

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path('tests/fixtures/node-timers')
PRODUCT_ONLY = {'17-timer-shape', '17-timer-promise-budget', '17-timer-refresh-quota'}


def passed(result):
    return (result['exit_code'] == 0 and not result['timed_out'] and
            not result['stdout']['size_bytes'] and not result['stderr']['size_bytes'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--oracle', type=Path, required=True)
    parser.add_argument('--loader', type=Path)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--case', action='append', help='Matrix case ID or timer fixture filename')
    args = parser.parse_args()
    catalog = json.loads((ROOT / 'compat/matrix.json').read_text(encoding='utf-8'))['cases']
    selected = {}
    for case in catalog:
        source = Path(case['source'])
        if case['id'].startswith('17-') and source.parent == FIXTURES:
            selected[case['id']] = selected[source.name] = (case['id'], ROOT / source)
    try:
        cases = [selected[name] for name in (args.case or ['17-timer-identity'])]
    except KeyError as error:
        parser.error(f'unknown timer case: {error.args[0]}')
    if len({case_id for case_id, _ in cases}) != len(cases):
        parser.error('duplicate timer case')
    args.artifact = args.artifact.resolve()
    args.oracle = args.oracle.resolve()
    args.loader = args.loader.resolve() if args.loader else None
    args.output_dir = args.output_dir.resolve()
    args.output_dir.mkdir(parents=True, exist_ok=False)

    target = 'win-x64' if os.name == 'nt' else 'linux-x64'
    lock_path = ROOT / 'toolchains/node-oracle.lock.json'
    lock = json.loads(lock_path.read_text(encoding='utf-8'))
    _, archive, executable = oracle_binary(args.oracle.parents[2], target, lock)
    if identity(args.oracle)['sha256'] != executable['sha256'] or FLAGS != lock['flags']:
        raise ValueError('Oracle executable/profile differs from the fixed original archive')
    sentinels = {key: 'qaplet-timer-sentinel-' + key for key in NODE_ENVIRONMENT_VARIABLES}
    environment = dict(os.environ, **sentinels)
    report = {
        'scope': '17-timers-public-cli', 'runner': identity(Path(__file__)),
        'artifact': identity(args.artifact), 'oracle': identity(args.oracle), 'target': target,
        'oracle_flags': FLAGS, 'cleared_environment_variables': list(NODE_ENVIRONMENT_VARIABLES),
        'host': platform.platform(), 'oracle_original_archive': archive,
        'oracle_original_executable': executable, 'oracle_lock': identity(lock_path),
        'environment_sentinels_before_sanitizing': sentinels, 'cases': [],
    }
    product_command = [*([args.loader] if args.loader else []), args.artifact, 'run', '--compat=node']
    for case_id, fixture in cases:
        timeout = 5 if case_id == '17-timer-unref-exit' else 60
        product = run([*product_command, fixture], args.output_dir, case_id + '-product', env=environment, timeout=timeout)
        oracle = None if case_id in PRODUCT_ONLY else run(
            [args.oracle, *FLAGS, fixture], args.output_dir, case_id + '-oracle', env=environment, timeout=timeout)
        status = 'pass' if passed(product) and (oracle is None or passed(oracle)) else 'fail'
        report['cases'].append({
            'id': case_id, 'fixture': identity(fixture), 'product': product,
            'oracle': oracle, 'timeout_seconds': timeout, 'status': status,
        })
    report['status'] = 'pass' if all(case['status'] == 'pass' for case in report['cases']) else 'fail'
    (args.output_dir / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(report['status'])
    return 0 if report['status'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
