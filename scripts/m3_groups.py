import argparse
from copy import copy
from pathlib import Path
import subprocess
from time import monotonic

from m3_native_matrix import (BOOTSTRAP, CHECKPOINTS_ORACLE, CHILD_PROCESS, CURRENT_PROCESS,
                              DIRECTORY_METADATA, DIRECTORY_MUTATIONS, INTEROP, MODULE_FORMAT,
                              PACKAGE_RESOLUTION, PATH_URL, PROMISE_HOOKS, catalog, current_ci_suites)
import m3_stream_oracle
import m3_sync_files
from startup import ci_facts
from workflow_support import identity, now, read_json, write_json


TARGETS = ('linux-x64', 'win-x64')
LANES = {
    'engine': ('startup', 'checkpoint-c', 'abort-engine-c', 'oracle'),
    'modules': ('format-c', 'cjs-interop-c', 'json-c', 'package-c', 'package-cache-files', 'oracle'),
    'files': ('sync-files-c', 'async-files-c', 'files-c', 'path-url-c', 'path-url-intrinsics', 'oracle'),
    'buffer-stream': ('buffer-c', 'numeric-nan-profile', 'stream-c', 'stream-budget-c', 'oracle'),
    'process': ('process-view-c', 'child-sdk-c', 'stdio-c', 'signals-c', 'signals-cli', 'oracle'),
    'terminal': ('tty-c', 'readline-c', 'readline-terminal', 'util-console-c', 'oracle'),
    'sdk': ('builtin-capabilities', 'typed-capabilities', 'relocated'),
    'applications': ('commander', 'commander-host', 'clack'),
    'endurance': ('lifecycle', 'mixed'),
}
# The Windows PowerShell sampler can start after a ten-cycle host has exited.
# Keep native samples mandatory and give that host enough work to observe.
SHORT_COUNTS = {
    'linux-x64': {'lifecycle': 10, 'mixed': 9},
    'win-x64': {'lifecycle': 100, 'mixed': 30},
}


def oracle_suite(name):
    return f'tests/fixtures/node-oracle/{name}-suite.json'


SUITES = {
    'engine': (BOOTSTRAP, CHECKPOINTS_ORACLE),
    'modules': (MODULE_FORMAT, oracle_suite('cjs'), INTEROP, oracle_suite('json'), PACKAGE_RESOLUTION),
    'files': (m3_sync_files.SUITE, oracle_suite('fs-async'), DIRECTORY_METADATA, DIRECTORY_MUTATIONS,
              PATH_URL, oracle_suite('fs-stream'), PROMISE_HOOKS),
    'buffer-stream': (oracle_suite('buffer'), m3_stream_oracle.SUITE, oracle_suite('stream-composition')),
    'process': (CURRENT_PROCESS, CHILD_PROCESS, oracle_suite('stdio')),
    'terminal': ('tests/fixtures/node-readline/oracle-suite.json', oracle_suite('util-console')),
}


def parse_groups(value):
    names = [name.strip() for name in value.split(',')]
    for name in names:
        if name not in LANES:
            raise argparse.ArgumentTypeError(f'Unknown or empty M3 group: {name!r}')
    return names


def oracle_suites(group, target):
    suites = current_ci_suites(target, catalog(), SUITES[group])
    if not suites:
        raise ValueError(f'No applicable Oracle suites for {group} on {target}')
    return suites


def check_observations(target, inventory, selected, row, report):
    suites = row.get('oracle', {}).get('replayed_suites', {})
    missing = []
    for case_id, case in inventory['cases'].items():
        route = case['route']
        if target in case['applicable'] and route and route['suite'] in selected:
            cases = suites.get(route['suite'], {})
            if any(cases.get(name) in (None, 'not_run') for name in route['cases']):
                missing.append(case_id)
    if missing:
        report['missing_cases'] = missing
        raise ValueError(row.get('oracle_error') or f'Missing targeted Oracle observations for {missing[0]}')


def check_console(records):
    cases = records['cases']
    expected = {prefix + mode for prefix in ('windows-console-', 'windows-cli-')
                for mode in ('control', 'log', 'wait', 'menu', 'destroy')}
    expected.update('qaplet-cli.node-null-stdin-' + mode for mode in ('write-only', 'readable', 'eof'))
    expected.update(('qaplet-cli.process-read-backpressure', 'qaplet-cli.process-dual-channel'))
    if (len(cases) != len(expected) or {row['case_id'] for row in cases} != expected
            or any(row['status'] != 'pass' or row['required'] is not True for row in cases)):
        raise ValueError('Missing, duplicate or failing Windows console CLI observation')


def record_lane(args, group, result, summary):
    path = args.output / 'lane.json'
    lane = read_json(path)
    result['receipt'] = identity(path)
    if (lane['schema'] != 'qaplet-m3-ci-lane.v1' or lane['scope'] != args.lane
            or lane['target'] != args.target or lane['formal_m3'] is not False or lane['feedback_group'] != group):
        raise ValueError('Wrong targeted lane receipt')
    if isinstance(lane.get('cases'), dict):
        result['cases'] = list(lane['cases'])
    for key in ('verified_cases', 'oracle_suites', 'workload', 'missing_suites', 'missing_cases', 'missing_file'):
        if key in lane:
            result[key] = lane[key]
    if lane['status'] != 'pass' or result['exit_code'] != 0:
        result.update(status='not_run' if lane['status'] == 'not_run' else 'fail',
                      reason=lane.get('reason', f'Lane status {lane["status"]}, exit {result["exit_code"]}'))
        return
    if args.target == 'win-x64' and args.lane == 'stdio-c':
        check_console(lane['console_cli'])
    for key in ('source', 'recipe', 'sdk', 'lineage'):
        if not lane[key] or summary.setdefault(key, lane[key]) != lane[key]:
            raise ValueError(f'Inconsistent lane {key}')
    summary.setdefault('host', lane['host'])
    result['status'] = 'pass'


def run(args, run_lane):
    start = monotonic()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    path = output / 'groups.json'
    lanes = {f'{group}/{lane}': dict(group=group, lane=lane, status='not_run')
             for group in args.groups for lane in LANES[group]}
    supplied = {key: str(path.resolve()) for key, path in vars(args).items()
                if isinstance(path, Path) and key not in ('output', 'supply')}
    summary = dict(schema='qaplet-m3-ci-groups.v1', scope='targeted-feedback', status='incomplete',
                   formal_m3=False, release_ready=False, qualification='not_run',
                   pending_required=['full-native-matrix', 'extended-endurance', 'actual-64k', 'strict-replay'],
                   started_at=now(), source=args.commit, supply=str(args.supply.resolve()), provided_inputs=supplied,
                   target=args.target, runner=args.runner, ci=ci_facts(),
                   evaluators=[identity(Path(__file__).with_name(name)) for name in ('m3_ci.py', 'm3_groups.py')],
                   selected_groups=args.groups, not_selected_groups=[g for g in LANES if g not in args.groups],
                   lanes=lanes)

    def save():
        summary.update(elapsed_seconds=monotonic() - start,
                       missing_lanes=[name for name, row in lanes.items() if 'receipt' not in row
                                      or row['status'] == 'not_run' or row.get('missing_file')
                                      or row.get('missing_cases') or row.get('missing_suites')],
                       failed_lanes=[name for name, row in lanes.items() if row['status'] == 'fail'])
        write_json(path, summary)

    save()
    for name, result in lanes.items():
        child = copy(args)
        child.lane, child.output = result['lane'], output / name
        before = monotonic()
        try:
            result['exit_code'] = run_lane(child, group=result['group'])
            record_lane(child, result['group'], result, summary)
        except (AttributeError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError,
                subprocess.SubprocessError) as error:
            result.update(status='fail', reason=str(error))
        finally:
            result['elapsed_seconds'] = monotonic() - before
            save()
    summary['group_statuses'] = {
        group: 'pass' if all(lanes[f'{group}/{lane}']['status'] == 'pass' for lane in LANES[group]) else 'fail'
        for group in args.groups
    }
    passed = (bool(lanes) and not summary['missing_lanes'] and not summary['failed_lanes']
              and all(row['status'] == 'pass' and row['receipt'] == identity(output / name / 'lane.json')
                      for name, row in lanes.items()))
    summary.update(status='pass' if passed else 'fail', finished_at=now())
    save()
    print(f'{args.target}: targeted feedback: {summary["status"]} ({path})')
    return int(not passed)
