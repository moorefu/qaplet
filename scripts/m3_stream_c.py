#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and replay the sealed Writable and Readable public C budget examples."""
from functools import partial
from pathlib import Path

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, PackageBuild, bound_leaf, fingerprint,
                             host_logs, native_launcher, record_path, require, selected_file,
                             verify_interval, verify_receipt_lineage)
from module_format import OUTPUT_LIMIT, STREAMS, compile_consumer
from node_buffer_acceptance import node_environment
from node_oracle import supervised
from node_writable_acceptance import C_FIXTURES as WRITABLE_FIXTURES
import sdk_node_readable
import sdk_node_writable
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'stream-c'
CASES = {
    '22-writable-budget': ('writable', tuple('node-writable/' + name for name in WRITABLE_FIXTURES), sdk_node_writable.C_STDOUT),
    '23-readable-budget': ('readable', tuple('node-readable/' + name for name in sdk_node_readable.FIXTURES), sdk_node_readable.EXPECTED),
}
SPEC = PackageBuild(
    SCOPE, 'sdk',
    tuple(name for _, names, _ in CASES.values() for name in names),
    {f'qaplet-node-{stream}': (f'host-node-{stream}.c', f'sdk_node_{stream}.c', ())
     for stream, _, _ in CASES.values()},
    'stream_consumers',
)
# The combined markers attest both the ordinary budget scenario and the
# deliberately pending stop and direct-close scenarios in the same C invocation.
REVIEWED_INPUTS = {
    'tests/native/sdk_node_writable.c': '360ae3e7740b82d4a4e1e3f22d6349175b17ecd621286a095bb1e2761a5b3f6d',
    'tests/native/sdk_node_readable.c': '8160183d4036fc2c72beca49a09d1ada581ce8609e307e38cb20902646a17c2a',
    'tests/fixtures/node-writable/budget.mjs': '90c575850308c5065737bee02ac08001bde47e5c9f27ffdf8c2994b07d0fe895',
    'tests/fixtures/node-writable/stop.mjs': '192d0025e70403965cfee845c116fb475d547aeeda5ea3ba7e93a4be32b16625',
    'tests/fixtures/node-readable/budget.mjs': '69935ce8e180c677801b2078392dba30fcc2765245b9218c9b2bf7137e43d72b',
    'tests/fixtures/node-readable/stop.mjs': '96354d6046e4a1b86c3ab36416dc4efefce57335e0a04060105210c1eb404d9f',
}


def review_inputs():
    for path, digest in REVIEWED_INPUTS.items():
        require(identity(ROOT / path)['sha256'] == digest,
                f'Stream C input changed since the budget and retirement assertions were reviewed: {path}')


def build(args, producer, handoff_ref, handoff):
    review_inputs()
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    review_inputs()
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    producer, artifacts, fixtures = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)
    recipe = {entry['path']: entry for entry in producer['sdk_recipe']['files']}
    drivers = ('scripts/sdk_node_writable.py', 'scripts/sdk_node_readable.py', 'scripts/node_writable_acceptance.py')
    for driver in drivers:
        require(fingerprint(recipe[driver]) == fingerprint(identity(ROOT / driver)),
                f'Stream C invocation contract differs from the sealed recipe: {driver}')
    return producer, artifacts, fixtures


def case_inputs(case_id, cases=CASES):
    stream, names, _ = cases[case_id]
    return f'qaplet-node-{stream}', [f'sdk/{name}' for name in names]


def arguments(launcher, row):
    return [*launcher, row['artifact']['path'], *(fixture['path'] for fixture in row['fixtures'])]


def run(output, supply, loader, report, lineage, originals):
    run_cases(output, supply, loader, report, lineage, originals, SPEC, CASES, verify_build, replay)


def run_cases(output, supply, loader, report, lineage, originals, spec, cases, build_reader, replay_lane, *, anchor=None):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / spec.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixtures = build_reader(originals, build_ref, report['lineage'], lineage)
    environment = node_environment()
    for case_id in cases:
        host, members = case_inputs(case_id, cases)
        artifact = artifacts[host]
        if loader:
            artifact.chmod(artifact.stat().st_mode | 0o111)
        here = output / 'cases' / case_id
        here.mkdir(parents=True)
        row = dict(artifact=identity(artifact), fixtures=[identity(fixtures[member]) for member in members])
        row['command'] = supervised(arguments(loader, row), here, TIMEOUT, environment, OUTPUT_LIMIT,
                                    stdio='regular-files')
        # File-only uploads need a retained file in the actual working directory.
        if anchor:
            (here / anchor).touch(exist_ok=False)
            row['cwd_anchor'] = identity(here / anchor)
        else:
            (here / 'case-cwd.txt').write_bytes(b'Stream C working directory.\n')
        report['cases'][case_id] = row
    outcomes = replay_lane(originals, report, report['lineage'], lineage, report['target'])
    report.update(status='pass' if all(row['status'] == 'pass' for row in outcomes['ordinary'].values()) else 'fail',
                  replay=outcomes)


def replay(originals, lane, handoff_ref, handoff, target):
    return replay_cases(originals, lane, handoff_ref, handoff, target, SCOPE, CASES, verify_build)


def replay_cases(originals, lane, handoff_ref, handoff, target, scope, expected_cases, build_reader, *,
                 preflight=None, anchor=None):
    from m3_native_matrix import same_actual_leaf

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', scope, target)
            and lane['formal_m3'] is False, 'Select the native public C stream lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, fixtures = build_reader(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'The stream C lane used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= expected_cases.keys(), 'Unexpected stream C budget case inventory')
    outcomes = {}
    for case_id, (_, _, expected) in expected_cases.items():
        outcome = outcomes[case_id] = dict(kind=ORDINARY, status='not_run')
        if case_id not in cases:
            continue
        try:
            row = cases[case_id]
            if preflight is not None:
                require(case_id not in preflight, preflight.get(case_id))
                selected_file(originals, row['cwd_anchor'], directory / 'cases' / case_id / anchor)
            host, members = case_inputs(case_id, expected_cases)
            artifact = selected_file(originals, row['artifact'], native_build / ARTIFACTS / (host + '.com'))
            require(same_actual_leaf(artifact, artifacts[host]), 'Stream C case used a different audited Host')
            require(isinstance(row['fixtures'], list) and len(row['fixtures']) == len(members),
                    'Stream C requires the budget and held-retirement fixtures in order')
            for ref, member in zip(row['fixtures'], members, strict=True):
                fixture = selected_file(originals, ref, native_build / 'inputs' / member)
                require(same_actual_leaf(fixture, fixtures[member]), 'Stream C case used a different sealed fixture')
            raw = verify_case(originals, row, expected, directory, case_id, launcher, target, cases,
                              strict_capture=preflight is not None)
            outcome.update(status='pass', raw=raw)
        except (AttributeError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            outcome.update(status='fail', reason=str(error))
    return {'ordinary': outcomes}


def verify_case(originals, row, stdout, directory, case_id, launcher, target, case_names, *, strict_capture):
    from m3_native_matrix import (check_command, check_invocation, distinct_file_ids, preflight_complete_capture,
                                  preflight_native_c_cleanup, same_actual_leaf)

    here = directory / 'cases' / case_id
    local = originals.path(str(directory)) / 'cases' / case_id
    capture = here.with_name(case_id + '-capture')
    local_capture = local.with_name(capture.name)
    require(same_actual_leaf(originals.path(str(here)), local)
            and same_actual_leaf(originals.path(str(capture)), local_capture),
            'Stream C case or capture directory was redirected')
    command = row['command']
    require(command['argv'] == arguments(launcher, row) and record_path(command['cwd']) == here
            and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == OUTPUT_LIMIT,
            'Stream C actual invocation, timeout, capture budget or exit differs')
    require(type(command['pid']) is int and command['pid'] > 0, 'Stream C requires a positive integer PID')
    require(set(command['logs']) == {'stdout', 'stderr'}, 'Stream C raw stream inventory differs')
    verify_interval(command)
    raw = {'stdin': command['stdin'], **command['logs']}
    expected = {'stdin': b'', 'stdout': stdout, 'stderr': b''}
    paths = {}
    for stream, filename in STREAMS.items():
        ref, subject = raw[stream], capture / filename
        require(record_path(ref['path']) == subject
                and (stream == 'stdin' or command[f'{stream}_log'] == ref['path']),
                'Stream C raw stream path differs')
        path, info = bound_leaf(originals, ref['path'], subject)
        require(same_actual_leaf(path, local_capture / filename), 'Stream C raw stream was redirected')
        require(fingerprint(ref)['size_bytes'] == info.st_size == len(expected[stream]),
                'Stream C raw capture length differs from the complete budget and retirement output')
        paths[stream] = path
    physical = distinct_file_ids(paths.values())
    require_distinct_peer_captures(local_capture, case_id, case_names, physical)
    preflight_native_c_cleanup(originals, command, target, capture, local_capture, paths.values(), case_names)
    if strict_capture:
        preflight_complete_capture(command)
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, command['cwd'])
    require(all(paths[stream].read_bytes() == data for stream, data in expected.items()),
            'Stream C raw bytes differ from the complete budget and retirement output')
    return raw


def require_distinct_peer_captures(capture, case_id, case_names, own_ids):
    for other_case in case_names:
        if other_case == case_id:
            continue
        sibling = capture.with_name(other_case + '-capture')
        for name in STREAMS.values():
            try:
                info = (sibling / name).lstat()
            except (FileNotFoundError, NotADirectoryError):
                continue
            require((info.st_dev, info.st_ino) not in own_ids, 'Stream C captures alias another case')
