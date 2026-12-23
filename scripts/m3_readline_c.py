#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay the sealed non-TTY Readline Host and default-limit CLI contracts."""
from dataclasses import dataclass
from functools import partial
import os
from pathlib import Path

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, PackageBuild, bound_leaf, fingerprint,
                             host_logs, native_launcher, record_path, require, selected_file, verify_interval,
                             verify_receipt_lineage)
from module_format import STREAMS, compile_consumer
from node_oracle import supervised
from sdk_node_readline import NAME, PIPE_INPUT
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'readline-c'
CLI = 'sdk/artifacts/qaplet.com'
FIXTURES = 'sdk/node-readline'
HOST_SOURCE = 'sdk_node_readline.c'
DRIVER = 'scripts/sdk_node_readline.py'
OUTPUT_LIMIT = 65536
SUCCESS = b'Readline SDK contract passed\n'
DEFAULT_LIMITS_RESULT = (
    b'[["line",65534],["RangeError","ERR_QAPLET_LIMIT"],["line",65536],'
    b'["RangeError","ERR_QAPLET_LIMIT"],["RangeError","ERR_QAPLET_LIMIT"],'
    b'["asynchronous question","RangeError","ERR_QAPLET_LIMIT",1]]\n'
)
REVIEWED_INPUTS = {
    'tests/native/sdk_node_readline.c': '26149f124d79d2dacaad15dc8e347d601a47f4566f3ebef1be631a440c50255f',
    'tests/fixtures/node-readline/sdk-flow.mjs': '5597bcb1a59577591ab8d3a6bb83b36182ae1df34ab3f7fe6681ac640f675997',
    'tests/fixtures/node-readline/sdk-held.mjs': '044b550f41ffae0052ed15ef52e555fc866ad87e04db64011e16c49f8edd31e2',
    'tests/fixtures/node-readline/sdk-limits.mjs': 'fe8c7662e1d7557f8b758e1c4797dd5a8a86aa290a5cf9de8443ea41e8d3a738',
    'tests/fixtures/node-readline/limits.mjs': '5dd066b140b87817606acbc9649571575330fbccf4f1a996dcafe9432832410b',
}
SPEC = PackageBuild(SCOPE, FIXTURES, ('sdk-flow.mjs', 'sdk-held.mjs', 'sdk-limits.mjs', 'limits.mjs'),
                    {NAME: ('host-node-readline.c', HOST_SOURCE, ('read', 'ReadFile'))}, 'readline_consumers')


@dataclass(frozen=True)
class ReadlineCase:
    mode: str
    fixture: str
    stdio: str = 'regular-files'
    stdin: bytes = b''
    kind: str = ORDINARY

    def arguments(self, launcher, artifact, fixture):
        options = ['run', '--compat=node'] if self.mode == 'default-limits' else [self.mode]
        return [*launcher, artifact, *options, fixture]


CASES = {
    '33-readline-' + case.mode: case for case in (
        ReadlineCase('flow', 'sdk-flow.mjs', 'sdk-fed-pipe', PIPE_INPUT),
        ReadlineCase('limits', 'sdk-limits.mjs'),
        ReadlineCase('close', 'sdk-held.mjs', 'sdk-held-pipe'),
        ReadlineCase('stop', 'sdk-held.mjs', 'sdk-held-pipe', kind='controlled-sdk-stop'),
        ReadlineCase('failed', 'sdk-held.mjs', 'sdk-held-pipe', kind='controlled-sdk-deadline'),
        ReadlineCase('default-limits', 'limits.mjs'),
    )
}


def review_inputs():
    for file, expected in REVIEWED_INPUTS.items():
        require(identity(ROOT / file)['sha256'] == expected, 'Readline assertions changed: ' + file)


def build(args, producer, handoff_ref, handoff):
    review_inputs()
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    review_inputs()
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=DRIVER)


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    for case_id, case in CASES.items():
        work = output / 'cases' / case_id
        work.mkdir(parents=True)
        artifact = supply / CLI if case.mode == 'default-limits' else artifacts[NAME]
        if loader:
            artifact.chmod(artifact.stat().st_mode | 0o111)
        fixture = fixtures[f'{FIXTURES}/{case.fixture}']
        command = supervised(case.arguments(loader, str(artifact), str(fixture)), work, TIMEOUT, os.environ,
                             OUTPUT_LIMIT, stdio=case.stdio, stdin_bytes=case.stdin)
        # File-only uploads need a retained file in the actual working directory.
        (work / 'case-cwd.txt').write_bytes(b'Readline C working directory.\n')
        result = work / 'result.json'
        report['cases'][case_id] = dict(artifact=identity(artifact), fixture=identity(fixture), command=command,
                                       result=identity(result) if result.is_file() else None)
    outcomes = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(status='pass' if all(row['status'] == 'pass' for row in outcomes['contracts'].values()) else 'fail',
                  replay=outcomes)


def replay(originals, lane, handoff_ref, handoff, target):
    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native non-TTY Readline lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'Readline ran with a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= CASES.keys(), 'Unexpected Readline case inventory')
    outcomes, used = {}, set()
    for case_id, case in CASES.items():
        outcome = outcomes[case_id] = {'kind': case.kind, 'status': 'not_run'}
        if case_id not in cases:
            continue
        try:
            row = cases[case_id]
            verify_subjects(originals, row, case, native_build, handoff, artifacts, fixtures)
            raw = verify_case(originals, row, case, directory, case_id, launcher, target, used, cases)
            outcome.update(status='pass', raw=raw)
        except (AttributeError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            outcome.update(status='fail', reason=str(error))
    return {'contracts': outcomes}


def verify_subjects(originals, row, case, native_build, handoff, artifacts, fixtures):
    member = f'{FIXTURES}/{case.fixture}'
    fixture = selected_file(originals, row['fixture'], native_build / 'inputs' / member)
    require(fixture == fixtures[member], 'Readline case used a different sealed fixture')
    if case.mode == 'default-limits':
        expected_cli = record_path(handoff['supplier']['path']).parent.parent / CLI
        cli = selected_file(originals, handoff['primary_artifacts'][0], expected_cli)
        require(selected_file(originals, row['artifact'], native_build.parent / CLI) == cli,
                'Readline limits did not use the supplied CLI')
    else:
        artifact = selected_file(originals, row['artifact'], native_build / ARTIFACTS / (NAME + '.com'))
        require(artifact == artifacts[NAME], 'Readline case used a different audited Host')


def verify_case(originals, row, case, directory, case_id, launcher, target, used, case_names):
    from m3_native_matrix import (TARGETS, check_command, check_invocation, distinct_file_ids,
                                  preflight_native_c_cleanup, same_actual_leaf)

    work = directory / 'cases' / case_id
    local = originals.path(str(directory)) / 'cases' / case_id
    capture = work.with_name(case_id + '-capture')
    local_capture = local.with_name(capture.name)
    require(same_actual_leaf(originals.path(str(work)), local)
            and same_actual_leaf(originals.path(str(capture)), local_capture), 'Readline case or capture was redirected')
    command = row['command']
    require(type(command['pid']) is int and command['pid'] > 0, 'Readline requires a positive integer PID')
    require(command['argv'] == case.arguments(launcher, row['artifact']['path'], row['fixture']['path'])
            and record_path(command['cwd']) == work and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == OUTPUT_LIMIT,
            'Readline actual invocation, timeout or exit differs')
    verify_interval(command)
    raw = {'stdin': command['stdin'], **command['logs']}
    limits = case.mode == 'default-limits'
    expected = {'stdin': case.stdin, 'stdout': b'' if limits else SUCCESS, 'stderr': b''}
    require(set(command['logs']) == {'stdout', 'stderr'}, 'Readline raw stream inventory differs')
    require((row['result'] is not None) is limits, 'Readline default limits result presence differs')
    filenames = dict(STREAMS)
    if limits:
        raw['result'], expected['result'], filenames['result'] = row['result'], DEFAULT_LIMITS_RESULT, 'result.json'
    paths = {}
    for stream, data in expected.items():
        name = filenames[stream]
        logical, physical = (work, local) if stream == 'result' else (capture, local_capture)
        recorded = raw[stream]['path']
        require(record_path(recorded) == logical / name
                and (stream not in ('stdout', 'stderr') or command[f'{stream}_log'] == recorded),
                'Readline capture path differs: ' + stream)
        path, info = bound_leaf(originals, recorded, logical / name)
        require(same_actual_leaf(path, physical / name), 'Readline capture was redirected: ' + stream)
        require(fingerprint(raw[stream])['size_bytes'] == info.st_size == len(data),
                'Readline capture size differs: ' + stream)
        paths[stream] = path
    cleanup = preflight_native_c_cleanup(originals, command, target, capture, local_capture, paths.values(), case_names)
    physical = distinct_file_ids(paths.values()) | cleanup
    require_distinct_peer_captures(local, case_names, physical, check_stdio=TARGETS[target][0] != 'Darwin')
    require(used.isdisjoint(physical), 'Readline captures alias another case')
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': case.stdio, 'stdin_bytes': case.stdin}, target, command['cwd'])
    if limits:
        originals.file(raw['result'])
    for stream, data in expected.items():
        require(paths[stream].read_bytes() == data, 'Readline capture bytes differ: ' + stream)
    used.update(physical)
    return raw


def require_distinct_peer_captures(local, case_names, physical, *, check_stdio):
    # The Darwin cleanup preflight already checks peer stdio and group samples.
    for name in case_names:
        if name == local.name:
            continue
        peer = local.with_name(name)
        candidates = [peer / 'result.json']
        if check_stdio:
            capture = peer.with_name(name + '-capture')
            candidates.extend(capture / stream for stream in STREAMS.values())
        for path in candidates:
            try:
                info = path.lstat()
            except (FileNotFoundError, NotADirectoryError):
                continue
            require((info.st_dev, info.st_ino) not in physical, 'Readline captures alias another case')
