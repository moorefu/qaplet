import argparse
from copy import copy
from pathlib import Path
import subprocess
from time import monotonic

import ci_profiles
from m3_native_matrix import (BOOTSTRAP, CHECKPOINTS_ORACLE, CHILD_PROCESS, CURRENT_PROCESS,
                              DIRECTORY_METADATA, DIRECTORY_MUTATIONS, INTEROP, MODULE_FORMAT,
                              PACKAGE_RESOLUTION, PATH_URL, PROMISE_HOOKS, catalog, current_ci_suites)
import m3_stream_oracle
import m3_sync_files
from startup import ci_facts
from workflow_support import identity, now, parse_evidence_json, write_json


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
# The primary x64 pair runs the selected feature groups. Other Full hosts
# exercise native differences with the same sealed C consumers and workloads.
DARWIN = {
    'engine': ('startup', 'checkpoint-c'),
    'files': ('sync-files-c', 'async-files-c', 'files-c', 'path-url-c', 'oracle'),
    'process': ('child-sdk-c', 'stdio-c', 'signals-c', 'oracle'),
    'terminal': ('tty-c', 'readline-terminal'),
    'sdk': ('relocated',),
    'endurance': LANES['endurance'],
}
ARM_LINUX = {
    'engine': ('startup', 'checkpoint-c'),
    'buffer-stream': ('buffer-c', 'numeric-nan-profile'),
    'sdk': ('builtin-capabilities', 'relocated'),
    'endurance': LANES['endurance'],
}
DIFFERENTIAL = {'darwin-arm64': DARWIN, 'darwin-x64': DARWIN, 'linux-arm64': ARM_LINUX}
DEVELOPMENT = {'fast': ('linux-x64',), 'integration': TARGETS, 'full': (*TARGETS, *DIFFERENTIAL)}


def target_lanes(profile, target, groups):
    if target not in DEVELOPMENT.get(profile, ()):
        raise ValueError(f'Invalid M3 development profile or target: {profile}/{target}')
    selected = list(groups)
    if not selected or len(set(selected)) != len(selected) or not set(selected) <= LANES.keys():
        raise ValueError('Missing, duplicate or unknown M3 groups')
    available = DIFFERENTIAL.get(target, LANES)
    result = {name: available[name] for name in selected if name in available}
    if not result:
        raise ValueError(f'No applicable M3 lanes for {target}')
    return result


def plan_fields(args):
    return dict(validation_profile=args.development_profile, policy_version=args.policy_version,
                plan_scope=args.plan_scope, plan_id=args.plan_id)


def development_workload(profile, mode, verified):
    lifecycle, mixed = ci_profiles.workloads(profile)
    count = {'lifecycle': lifecycle, 'mixed': mixed}[mode]
    outcomes = dict.fromkeys(('load', 'cancel', 'error'), mixed // 3 if mode == 'mixed' else 0)
    expected = dict(scope='development', validation_profile=profile, mode=mode, count=count,
                    warmup_count=3, measured_workloads=outcomes)
    actual = {key: verified[key] for key in expected}
    if (actual != expected or type(actual['count']) is not int or type(actual['warmup_count']) is not int
            or any(type(value) is not int for value in actual['measured_workloads'].values())):
        raise ValueError('Development replay differs from the requested workload')
    return actual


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


def check_public_replay(scope, target, replay):
    # These readers return flat case maps. Other consumers group observations
    # by contract type, including controlled and ordinary cases.
    if scope == 'format-c':
        from module_format import applicable_cases
        outcomes = [replay[name] for name in applicable_cases(target)]
    elif scope == 'typed-capabilities':
        outcomes = [replay['compiler']]
    else:
        outcomes = [item for cases in replay.values() for item in cases.values()]
    if not outcomes or any(item.get('status') != 'pass' for item in outcomes):
        raise ValueError(f'Incomplete or failed {scope} replay')


def record_lane(args, group, result, summary):
    path = args.output / 'lane.json'
    lane = parse_evidence_json(path.read_bytes())
    result['receipt'] = identity(path)
    if (lane['schema'] != 'qaplet-m3-ci-lane.v1' or lane['scope'] != args.lane
            or lane['target'] != args.target or lane['formal_m3'] is not False or lane['feedback_group'] != group):
        raise ValueError('Wrong targeted lane receipt')
    if not plan_fields(args).items() <= lane.items():
        raise ValueError('Wrong targeted plan identity')
    if isinstance(lane.get('cases'), dict):
        result['cases'] = list(lane['cases'])
    for key in ('verified_cases', 'oracle_suites', 'workload', 'missing_suites', 'missing_cases', 'missing_file'):
        if key in lane:
            result[key] = lane[key]
    if lane['status'] != 'pass' or result['exit_code'] != 0:
        result.update(status='not_run' if lane['status'] == 'not_run' else 'fail',
                      reason=lane.get('reason', f'Lane status {lane["status"]}, exit {result["exit_code"]}'))
        return
    if any(lane.get(key) for key in ('missing_suites', 'missing_cases', 'missing_file')):
        raise ValueError('Passing lane reports missing evidence')
    if args.target == 'win-x64' and args.lane == 'stdio-c':
        check_console(lane['console_cli'])
    if group == 'endurance':
        development_workload(args.development_profile, args.lane, lane['workload'])
    elif args.lane not in ('startup', 'oracle', 'commander', 'clack'):
        check_public_replay(args.lane, args.target, lane['replay'])
    for key in ('source', 'recipe', 'sdk', 'lineage'):
        if not lane[key] or summary.setdefault(key, lane[key]) != lane[key]:
            raise ValueError(f'Inconsistent lane {key}')
    summary.setdefault('host', lane['host'])
    result['status'] = 'pass'
    return lane


def run(args, run_lane):
    selected = target_lanes(args.development_profile, args.target, args.groups)
    start = monotonic()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    path = output / 'groups.json'
    lanes = {f'{group}/{lane}': dict(group=group, lane=lane, status='not_run')
             for group, names in selected.items() for lane in names}
    supplied = {key: str(path.resolve()) for key, path in vars(args).items()
                if isinstance(path, Path) and key not in ('output', 'supply')}
    summary = dict(**plan_fields(args), schema='qaplet-m3-ci-groups.v1', scope='targeted-feedback', status='incomplete',
                   formal_m3=False, release_ready=False, qualification='not_run',
                   pending_required=['full-native-matrix', 'extended-endurance', 'actual-64k', 'strict-replay'],
                   started_at=now(), source=args.commit, supply=str(args.supply.resolve()), provided_inputs=supplied,
                   target=args.target, runner=args.runner, ci=ci_facts(),
                   evaluators=[identity(Path(__file__).with_name(name)) for name in ('m3_ci.py', 'm3_groups.py')],
                   selected_groups=list(selected), not_selected_groups=[g for g in LANES if g not in selected],
                   excluded_lanes={g: [lane for lane in LANES[g] if lane not in selected.get(g, ())]
                                   for g in args.groups if LANES[g] != selected.get(g)},
                   exclusion_reason='Platform differences only' if args.target in DIFFERENTIAL else None,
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
        group: 'pass' if all(lanes[f'{group}/{lane}']['status'] == 'pass' for lane in names) else 'fail'
        for group, names in selected.items()
    }
    passed = (bool(lanes) and not summary['missing_lanes'] and not summary['failed_lanes']
              and all(row['status'] == 'pass' and row['receipt'] == identity(output / name / 'lane.json')
                      for name, row in lanes.items()))
    summary.update(status='pass' if passed else 'fail', finished_at=now())
    save()
    print(f'{args.target}: targeted feedback: {summary["status"]} ({path})')
    return int(not passed)
