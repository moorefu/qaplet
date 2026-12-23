# SPDX-License-Identifier: MIT
"""Run and replay package-external native async file contracts."""
from dataclasses import dataclass, replace
from functools import partial
import os
from pathlib import Path
import re
import stat
import tempfile

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, host_logs, native_launcher,
                             record_path, require, selected_file, verify_interval, verify_receipt_lineage)
from module_format import STREAMS, compile_consumer
from node_buffer_acceptance import node_environment
from node_oracle import TARGETS, supervised
from startup import check_ci_commit
from workflow_support import identity, write_json


SCOPE = 'async-files-c'
HOST = 'qaplet-node-async-files'
SOURCE = 'sdk_node_async_files.c'
LINUX_TARGETS = ('linux-x64', 'linux-arm64')
DARWIN_TARGETS = ('darwin-x64', 'darwin-arm64')
WINDOWS_TARGET = 'win-x64'
MIXED = '27-mixed-logical-fd'
HELD = '27-held-read-abort-write'
BUDGET = '27-whole-fifo-budget'
LIMIT = 1024
FIXTURE_RECORD = 'fifo.json'
WINDOWS_FILE = 'mixed.txt'
WINDOWS_BYTES = b'abc'
WINDOWS_ENTRY = 'node-fs-async/host-async-mixed-windows.mjs'
WINDOWS_QUEUED = re.compile(rb'controlled host executor (complete|pending-close): running=1 queued=2'
                            rb' operations=3 data=([0-9]{4}) sharing=32 limit=refused')
WINDOWS_CLOSED = re.compile(rb'closed wait_timeout busy: running=1 operations=([1-3]) data=([0-9]{4}) owner=1')
READ_CHARGE = re.compile(rb'pipe_read closed wait_timeout busy: operations=1 data=([1-9][0-9]{0,6})')
WRITE_CHARGE = re.compile(rb'pipe_write aborted: operations=1 data=([1-9][0-9]{0,6}) running=1 callbacks=1 '
                          rb'capacity=([1-9][0-9]{0,4})')
PARTIAL_WRITE = re.compile(rb'aborted write left ([1-9][0-9]{0,5}) FIFO bytes, worker running 0')


@dataclass(frozen=True)
class Case:
    fixtures: tuple
    fifos: tuple
    mode: str = ''
    stdout: bytes = b''
    kind: str = ORDINARY

    def argv(self, loader, artifact, fixtures):
        return [*loader, artifact['path'], *([self.mode] if self.mode else []), *(ref['path'] for ref in fixtures)]


CASES = {
    MIXED: Case(('node-fs-async/host-async-mixed.mjs',), ('mixed-close.fifo',), 'mixed',
                b'closeSync FIFO writer rejected with ENXIO before Runtime close\n'
                b'mixed synchronous admission and physical close: pass\n'),
    HELD: Case(('node-fs/host-async-hold.mjs', 'node-fs/host-async-limits.mjs', 'node-fs-async/host-abort-write.mjs'),
               ('held.fifo', 'write.fifo')),
    BUDGET: Case(('node-fs-async/host-async-whole-fifo.mjs',), ('budget-fit.fifo', 'budget-overflow.fifo'), 'whole-fifo',
                 b'whole FIFO data fits available quota and overflow recovers: pass\n'),
}

WINDOWS_CASE = Case((WINDOWS_ENTRY,), (), 'mixed-windows', kind=public_c.HELD)
DARWIN_CASE = replace(CASES[MIXED], mode='mixed-posix')


def cases_for(target):
    if target in LINUX_TARGETS:
        return CASES
    if target in DARWIN_TARGETS:
        return {MIXED: DARWIN_CASE}
    require(target == WINDOWS_TARGET, 'Unknown native async file target')
    return {MIXED: WINDOWS_CASE}


# The original hold/limits JS already ships in the SDK. The other reviewed
# inputs belong to the package-external consumer and are retained separately.
PACKAGED_PINS = {
    'host-async-hold.mjs': '76b730ede81bf06a3c734c0540a0d568c77e2eb7be46771246399d71644206be',
    'host-async-limits.mjs': '553da2394511d27c0294ab6943009effa4cfa76020d2897e57127401f837d050',
}
EXTERNAL_PINS = {
    'host-abort-write.mjs': '8f7e4e0e5bc5adadcc9f9395cee80439341dbbc44617d768e438dce3ed16c177',
    'host-async-whole-fifo.mjs': '3d0db61291f0c401a14099d4344266bfa862bd48f69551cb6c7019e28a08a917',
    'host-async-mixed.mjs': '163675fcb5af57fd655be6a6249568b252a2916a5036598f918d38ec27d1baf6',
    'host-async-mixed-windows.mjs': 'd3051b3708d03a48d37910bf8b9f4ffc8a42b46a85b67075d7e6c85c85b75af9',
}
SPEC = public_c.PackageBuild(
    SCOPE, 'sdk', tuple(fixture for case in (*CASES.values(), WINDOWS_CASE) for fixture in case.fixtures),
    {HOST: ('host-node-async-files.c', SOURCE, ())}, 'node_async_files_consumers', reviewed_inputs={
        'sdk/host-node-async-files.c': 'f79c6594abc2aa3b4b6299fce59b36543791305b99ec1ef304cf69f8df40a27a',
        **{f'sdk/node-fs-async/{name}': digest for name, digest in EXTERNAL_PINS.items()},
    })

# The archived Linux FIFO build shipped this exact package-external inventory.
ARCHIVED_LINUX_SOURCE = '923caf0ccdedf57f4b27559b908c90744b1ea3ea'
ARCHIVED_LINUX_SPEC = replace(
    SPEC, fixture_files=tuple(fixture for case in CASES.values() for fixture in case.fixtures),
    reviewed_inputs={
        'sdk/host-node-async-files.c': 'e32c905b459b7c9ecd39a331ad877560fb2aadeddc8b5da2e17c4723e7d69b1d',
        'sdk/node-fs-async/host-async-mixed.mjs': 'af7e2a40948936b6009c8a8d2b2972d9f386dc0eccf8195684f9e5d5ffdd4d19',
        **{f'sdk/node-fs-async/{name}': EXTERNAL_PINS[name]
           for name in ('host-abort-write.mjs', 'host-async-whole-fifo.mjs')},
    })


def check_packaged_fixtures(producer):
    members = {item['file']: item['sha256'] for item in producer['package']['members']}
    for name, digest in PACKAGED_PINS.items():
        require(members.get(f'sdk/node-fs/{name}') == digest, 'Async file fixture differs from reviewed bytes: ' + name)


def build(args, producer, handoff_ref, handoff):
    require(producer['controlled_probe'] is False, 'Native async files require the ordinary SDK')
    check_packaged_fixtures(producer)
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff, *, target=None):
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    spec = SPEC
    if target in LINUX_TARGETS and handoff['source'] == ARCHIVED_LINUX_SOURCE:
        selected_file(originals, build_ref, supply / SPEC.receipt)
        report = originals.read(build_ref)
        inventory = {*public_c.PUBLIC_ARCHIVES, *ARCHIVED_LINUX_SPEC.input_sources()}
        if report['inputs'].keys() == inventory:
            spec = ARCHIVED_LINUX_SPEC
    producer, artifacts, fixtures = public_c.verify_build(
        originals, build_ref, handoff_ref, handoff, spec, driver=None, archived_reviewed_inputs=spec is ARCHIVED_LINUX_SPEC)
    require(producer['controlled_probe'] is False, 'Native async files require the ordinary SDK')
    check_packaged_fixtures(producer)
    return producer, artifacts, fixtures


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    image = artifacts[HOST]
    if loader:
        image.chmod(image.stat().st_mode | 0o111)
    artifact = identity(image)
    for name, case in cases_for(report['target']).items():
        directory = output / 'cases' / name
        directory.mkdir(parents=True)
        inputs = [identity(fixtures['sdk/' + member]) for member in case.fixtures]
        if not case.fifos:
            seed = directory / WINDOWS_FILE
            seed.write_bytes(WINDOWS_BYTES)
            command = supervised(case.argv(loader, artifact, inputs), directory, TIMEOUT, node_environment(),
                                 LIMIT, stdio='regular-files')
            report['cases'][name] = dict(artifact=artifact, fixtures=inputs, command=command, file=identity(seed))
            continue
        with tempfile.TemporaryDirectory(prefix=f'qaplet-{name}-', dir='/tmp') as temporary:
            cwd = Path(temporary)
            for fifo in case.fifos:
                os.mkfifo(cwd / fifo, 0o600)
            before = {fifo: stat.S_IFMT((cwd / fifo).lstat().st_mode) for fifo in case.fifos}
            command = supervised(case.argv(loader, artifact, inputs), directory, TIMEOUT, node_environment(),
                                 LIMIT, stdio='regular-files', cwd=cwd)
            remaining = sorted(path.name for path in cwd.iterdir())
        record = directory / FIXTURE_RECORD
        write_json(record, dict(cwd=str(cwd), before=before, remaining=remaining, removed=not os.path.lexists(cwd)))
        report['cases'][name] = dict(artifact=artifact, fixtures=inputs, command=command, fifo=identity(record))
    outcomes = replay(originals, report, report['lineage'], lineage, report['target'])
    passed = all(row['status'] == 'pass' for group in outcomes.values() for row in group.values())
    report.update(status='pass' if passed else 'fail', replay=outcomes)


def windows_observations(output):
    lines = output.split(b'\n')
    require(len(lines) == 7 and lines[1:3] == [
        b'regular file exclusive reopen before Runtime close; read then close; fd budget recovered',
        b'quiescent destroyed: operations=0 data=0 handles=0 workers=0 owner=2 cancelled=0',
    ] and lines[5:] == [
        b'quiescent destroyed: operations=0 data=0 handles=0 workers=0 owner=1 cancelled=1', b'',
    ], 'Windows mixed logical fd order, physical reopen or final retirement differs')
    complete = WINDOWS_QUEUED.fullmatch(lines[0])
    pending = WINDOWS_QUEUED.fullmatch(lines[3])
    closed = WINDOWS_CLOSED.fullmatch(lines[4])
    require(complete and complete[1] == b'complete' and pending and pending[1] == b'pending-close' and closed,
            'Windows mixed logical fd is missing queued requests, sharing refusal or BUSY destroy')
    queued_data, pending_data, closed_data = int(complete[2]), int(pending[2]), int(closed[2])
    require(4099 <= queued_data == pending_data <= 8192 and 4097 <= closed_data <= pending_data,
            'Windows mixed logical fd retained data charge differs')
    return dict(file='regular', scheduling='controlled public Host work', queued_operations=2,
                queued_data_bytes=queued_data, closed_operations=int(closed[1]), closed_data_bytes=closed_data,
                sharing_violation=32, exclusive_reopen_before_runtime_close=True)


def observations(case, output):
    if case.kind == public_c.HELD:
        return windows_observations(output)
    if case.stdout:
        require(output == case.stdout, 'Async file FIFO stdout differs from the reviewed contract')
        return {}
    lines = output.split(b'\n')
    require(len(lines) == 8 and lines[1:3] == [
        b'pipe_read released=1 quiescent destroyed: operations=0 data=0 callbacks=1',
        b'held read observed in Linux pipe_read and retired after write',
    ] and lines[5:] == [
        b'pipe_write drained quiescent destroyed: operations=0 data=0 callbacks=1',
        b'async file physical retirement and quota recovery: pass', b'',
    ], 'Async file physical retirement sequence differs')
    read = READ_CHARGE.fullmatch(lines[0])
    write = WRITE_CHARGE.fullmatch(lines[3])
    partial_write = PARTIAL_WRITE.fullmatch(lines[4])
    require(read and write and partial_write, 'Missing real pipe_read or pipe_write activity')
    read_bytes, write_bytes = int(read[1]), int(write[1])
    capacity, transferred = int(write[2]), int(partial_write[1])
    require(8 <= read_bytes <= 8 * 1024**2 and 512 * 1024 <= write_bytes <= 8 * 1024**2
            and capacity <= 65536 and 1 < transferred < 512 * 1024 and capacity <= transferred,
            'FIFO retained charge, capacity or partial-write count differs')
    return dict(read_bytes_held=read_bytes, write_bytes_held=write_bytes,
                pipe_capacity=capacity, partial_bytes_written=transferred)


def verify_case(originals, row, name, directory, native_build, launcher, target, artifact, fixtures):
    from m3_native_matrix import (case_capture_paths, case_file, check_command, check_stdio_cleanup,
                                  observed_leader_running_time, owned_directory, preflight_case_cleanup,
                                  preflight_complete_capture)

    case = cases_for(target)[name]
    require(selected_file(originals, row['artifact'], native_build / ARTIFACTS / (HOST + '.com')) == artifact,
            'Async file case did not use its audited Host')
    for name_in_sdk, ref in zip(case.fixtures, row['fixtures'], strict=True):
        member = 'sdk/' + name_in_sdk
        require(selected_file(originals, ref, native_build / 'inputs' / member) == fixtures[member],
                'Async file case did not use its reviewed fixture')

    local = originals.path(str(directory))
    here = directory / 'cases' / name
    capture = here.with_name(name + '-capture')
    local_case = owned_directory(originals, directory, local, here)
    local_capture = owned_directory(originals, directory, local, capture)
    filename = FIXTURE_RECORD if case.fifos else WINDOWS_FILE
    require({path.name for path in local_case.iterdir()} == {filename}
            and {path.name for path in local_capture.iterdir()} == {path.name for path in case_capture_paths(here, target)},
            'Unexpected async file evidence paths')
    command = row['command']
    cwd = record_path(command['cwd'])
    if case.fifos:
        temp_roots = {'/tmp', '/private/tmp'} if target in DARWIN_TARGETS else {'/tmp'}
        require(str(cwd.parent) in temp_roots and re.fullmatch(f'qaplet-{name}-[a-z0-9_]{{8}}', cwd.name),
                'Async file FIFO working directory differs')
    else:
        require(cwd == here, 'Windows mixed logical fd regular-file working directory differs')
    require(command['argv'] == case.argv(launcher, row['artifact'], row['fixtures'])
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == LIMIT
            and type(command['pid']) is int and command['pid'] > 0
            and type(command['exit_code']) is int and command['exit_code'] == 0
            and command['product_cleanup_claimed'] is False,
            'Async file command target, arguments, bounds or exit differs')
    verify_interval(command)
    require(observed_leader_running_time(command) <= TIMEOUT and command['leader_observation']['exited_by_seconds'] > 0,
            'Async file leader execution observation differs')
    require(set(command['logs']) == {'stdout', 'stderr'}, 'Unexpected async file stream inventory')
    preflight_complete_capture(command)
    raw = {'stdin': command['stdin'], **command['logs']}
    for stream, stream_name in STREAMS.items():
        case_file(originals, raw[stream], capture / stream_name, local_capture / stream_name,
                  limit=LIMIT if stream == 'stdout' else 0, single_link=True)
    preflight_case_cleanup(originals, command, target, capture, local_capture, single_link=True)
    fixture_key = 'fifo' if case.fifos else 'file'
    require(set(row) == {'artifact', 'fixtures', 'command', fixture_key}, 'Unexpected async file case fields')
    fixture = row[fixture_key]
    case_file(originals, fixture, here / filename, local_case / filename,
              limit=LIMIT if case.fifos else len(WINDOWS_BYTES), single_link=True)
    check_command(originals, command, passed=True)
    check_stdio_cleanup(originals, command, {'stdio': 'regular-files'}, target, command['cwd'], raw['stdin'],
                        capture_dir=capture)
    if case.fifos:
        fifo = originals.read(fixture)
        require(fifo == {'cwd': str(cwd), 'before': dict.fromkeys(case.fifos, stat.S_IFIFO),
                        'remaining': [], 'removed': True}
                and fifo['removed'] is True and all(type(value) is int for value in fifo['before'].values()),
                'Actual FIFO inventory or cleanup differs')
    else:
        require(originals.file(fixture).read_bytes() == WINDOWS_BYTES, 'Windows regular-file bytes differ')
    return dict(raw={**raw, fixture_key: fixture},
                observations=observations(case, originals.file(raw['stdout']).read_bytes()))


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS, same_actual_leaf

    require(target in TARGETS and (lane['schema'], lane['scope'], lane['target']) ==
            ('qaplet-m3-ci-lane.v1', SCOPE, target) and lane['formal_m3'] is False,
            'Select a native async file lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane['lineage']), originals.file(handoff_ref)),
            'Async file lane refers to a different supply receipt')
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff, target=target)
    check_ci_commit(producer, lane)
    require((lane['ci'] is None) == (producer['ci'] is None), 'Async file lane CI provenance differs')
    if lane['ci'] is not None:
        require(lane['ci']['run_id'] == producer['ci']['run_id'] and lane['ci']['commit'] == handoff['source'],
                'Async file lane used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    expected = cases_for(target)
    require(isinstance(cases, dict) and cases.keys() <= expected.keys(), 'Unexpected async file case inventory for target')
    outcomes = {'ordinary': {}, 'controlled': {}}
    for name, case in expected.items():
        group = 'ordinary' if case.kind == ORDINARY else 'controlled'
        outcome = outcomes[group][name] = dict(kind=case.kind, status='not_run')
        if name not in cases:
            continue
        try:
            outcome.update(status='pass', **verify_case(originals, cases[name], name, directory, native_build,
                                                        launcher, target, artifacts[HOST], fixtures))
        except CASE_REPLAY_ERRORS as error:
            outcome.update(status='fail', reason=str(error))
    return outcomes
