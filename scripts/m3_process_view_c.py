#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and replay the sealed SDK's ordinary public C process-view contracts."""
from functools import partial
import os
from pathlib import Path

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, PackageBuild, bound_leaf, fingerprint,
                             host_logs, native_launcher, record_path, require, selected_file,
                             verify_interval, verify_receipt_lineage)
from module_format import compile_consumer
from node_oracle import supervised
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'process-view-c'
HOST = 'qaplet-node-process'
SOURCE = 'host-node-process.c'
SOURCE_REPO = 'sdk_node_process.c'
FIXTURES = 'sdk/modules'
ISOLATION_CHILD = 'node-process-isolation-child.mjs'
CASES = {
    '07-default-budgets': 'default-budgets',
    '07-isolation': 'isolation',
    '07-listener-one': 'listener-one',
    '07-safe-diagnostics': 'safe-error',
    '07-stop-coercion': 'stop-coercion',
    '07-warning-ignore': 'warning-ignore',
    '07-warning-copy-limit': 'warning-copy-limit',
    '07-snapshot': 'snapshot',
}
SPEC = PackageBuild(SCOPE, FIXTURES, (*(f'node-process-{mode}.mjs' for mode in CASES.values()), ISOLATION_CHILD),
                    {HOST: (SOURCE, SOURCE_REPO, ())}, 'process_view_consumers')
REVIEWED_HOST = '7572726ebea476abaffc07aba27fd0504fbdef2012003c4277931047a679a947'
DRIVER = 'scripts/sdk_node_process.py'
OUTPUT_LIMIT = 65536
SUCCESS = b'process07 public budgets, owner/POD, first cause, safe diagnostics and quiescent destruction: pass\n'
WARNING = (b'MaxListenersExceededWarning: Possible EventEmitter memory leak detected\n'
           b'Error: qaplet07 printer reuse\n')
STREAMS = {'stdin': 'stdin.bin', 'stdout': 'stdout.log', 'stderr': 'stderr.log'}


def review_host():
    require(identity(ROOT / 'tests/native' / SOURCE_REPO)['sha256'] == REVIEWED_HOST,
            'Process-view C Host changed since its assertions were reviewed')


def build(args, producer, handoff_ref, handoff):
    review_host()
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    review_host()
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=DRIVER)


def arguments(loader, artifact, mode, fixture):
    # The snapshot Host launches its actual C child using the same portable loader on POSIX.
    return [*loader, artifact, '--' + mode, fixture, *(loader if mode == 'snapshot' else [])]


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    artifact = artifacts[HOST]
    if loader:
        artifact.chmod(artifact.stat().st_mode | 0o111)
    companion = f'{FIXTURES}/{ISOLATION_CHILD}'
    for case_id, mode in CASES.items():
        here = output / 'cases' / case_id
        here.mkdir(parents=True)
        fixture = fixtures[f'{FIXTURES}/node-process-{mode}.mjs']
        command = supervised(arguments(loader, str(artifact), mode, str(fixture)), here, TIMEOUT, os.environ,
                             OUTPUT_LIMIT, stdio='regular-files')
        # File-only uploads omit empty directories, including the cwd needed for replay.
        (here / 'case-cwd.txt').write_bytes(b'Process-view C working directory.\n')
        report['cases'][case_id] = dict(artifact=identity(artifact), fixture=identity(fixture), command=command,
                                       companions={companion: identity(fixtures[companion])} if mode == 'isolation' else {})
    outcomes = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(status='pass' if all(row['status'] == 'pass' for row in outcomes['ordinary'].values()) else 'fail',
                  replay=outcomes)


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import same_actual_leaf

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native public C process-view lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'Process-view C ran with a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= CASES.keys(), 'Unexpected ordinary process-view C case')
    outcomes, used = {}, set()
    for case_id, mode in CASES.items():
        outcome = outcomes[case_id] = {'kind': ORDINARY, 'status': 'not_run'}
        if case_id not in cases:
            continue
        try:
            row = cases[case_id]
            artifact = selected_file(originals, row['artifact'], native_build / ARTIFACTS / (HOST + '.com'))
            member = f'{FIXTURES}/node-process-{mode}.mjs'
            fixture = selected_file(originals, row['fixture'], native_build / 'inputs' / member)
            require(same_actual_leaf(artifact, artifacts[HOST]) and same_actual_leaf(fixture, fixtures[member]),
                    'Process-view case differs from the audited Host or sealed fixture')
            verify_companions(originals, row['companions'], mode, native_build, fixture, fixtures)
            raw = verify_case(originals, row, mode, directory, case_id, launcher, target, used, cases)
            outcome.update(status='pass', raw=raw)
        except (AttributeError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            outcome.update(status='fail', reason=str(error))
    return {'ordinary': outcomes}


def verify_companions(originals, companions, mode, native_build, fixture, fixtures):
    from m3_native_matrix import same_actual_leaf

    member = f'{FIXTURES}/{ISOLATION_CHILD}'
    require(isinstance(companions, dict) and set(companions) == ({member} if mode == 'isolation' else set()),
            'Process-view fixture companion inventory differs')
    if mode == 'isolation':
        child = selected_file(originals, companions[member], native_build / 'inputs' / member)
        require(same_actual_leaf(child, fixtures[member]) and same_actual_leaf(child, fixture.parent / ISOLATION_CHILD),
                'Isolation import did not use the sibling sealed fixture')


def verify_case(originals, row, mode, directory, case_id, launcher, target, used, case_names=()):
    from m3_native_matrix import (check_command, check_invocation, distinct_file_ids, preflight_native_c_cleanup,
                                  same_actual_leaf)

    here = directory / 'cases' / case_id
    local = originals.path(str(directory)) / 'cases' / case_id
    capture = here.with_name(case_id + '-capture')
    local_capture = local.with_name(capture.name)
    require(same_actual_leaf(originals.path(str(here)), local)
            and same_actual_leaf(originals.path(str(capture)), local_capture),
            'Process-view case or capture directory was redirected')
    command = row['command']
    pid = command.get('pid')
    require(type(pid) is int and pid > 0, 'Process-view C command requires a positive integer PID')
    require(command['argv'] == arguments(launcher, row['artifact']['path'], mode, row['fixture']['path'])
            and record_path(command['cwd']) == here and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and command['max_output_bytes'] == OUTPUT_LIMIT, 'Process-view C actual invocation, timeout or exit differs')
    require(set(command['logs']) == {'stdout', 'stderr'}, 'Process-view C raw stream inventory differs')
    raw = {'stdin': command['stdin'], **command['logs']}
    paths, sizes = {}, {}
    for stream, name in STREAMS.items():
        recorded = raw[stream]['path']
        fingerprint(raw[stream])
        expected = capture / name
        require(record_path(recorded) == expected, 'Process-view C raw stream path differs')
        path, info = bound_leaf(originals, recorded, expected)
        require(same_actual_leaf(path, local_capture / name),
                'Process-view C capture is outside its actual case capture directory')
        paths[stream], sizes[stream] = path, info.st_size
    require(sizes['stdin'] == 0, 'Process-view C stdin must be empty')
    require(sizes['stdout'] + sizes['stderr'] <= OUTPUT_LIMIT,
            'Process-view C stdout and stderr exceed the combined capture budget')
    verify_interval(command)
    cleanup = preflight_native_c_cleanup(originals, command, target, capture, local_capture, paths.values(), case_names)
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, command['cwd'])
    streams = {key: path.read_bytes() for key, path in paths.items()}
    require(streams == {'stdin': b'', 'stdout': SUCCESS, 'stderr': WARNING if mode == 'warning-copy-limit' else b''},
            'Process-view C raw stdin, stdout or stderr differs')
    physical = distinct_file_ids(paths.values()) | cleanup
    require(used.isdisjoint(physical), 'Process-view C captures alias another case')
    used.update(physical)
    return raw
