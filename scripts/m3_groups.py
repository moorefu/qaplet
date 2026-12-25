import ci_profiles
from m3_native_matrix import (BOOTSTRAP, CHECKPOINTS_ORACLE, CHILD_PROCESS, CURRENT_PROCESS,
                              DIRECTORY_METADATA, DIRECTORY_MUTATIONS, INTEROP, MODULE_FORMAT,
                              PACKAGE_RESOLUTION, PATH_URL, PROMISE_HOOKS, catalog, current_ci_suites)
import m3_stream_oracle
import m3_sync_files


TARGETS = ('linux-x64', 'win-x64')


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
