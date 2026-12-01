# SPDX-License-Identifier: MIT
"""Run the package-external async file consumer against real Linux FIFOs."""
from dataclasses import dataclass
from functools import partial
import os
from pathlib import Path
import re
import stat
import tempfile

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, host_logs, native_launcher,
                             record_path, require, selected_file, verify_interval, verify_receipt_lineage)
from m3_format_c import STREAMS, compile_consumer
from node_buffer_acceptance import node_environment
from node_oracle import supervised
from startup import check_ci_commit
from workflow_support import identity, write_json


SCOPE = 'async-files-c'
HOST = 'qaplet-node-async-files'
SOURCE = 'sdk_node_async_files.c'
TARGETS = ('linux-x64', 'linux-arm64')
MIXED = '27-mixed-logical-fd'
HELD = '27-held-read-abort-write'
BUDGET = '27-whole-fifo-budget'
LIMIT = 1024
FIXTURE_RECORD = 'fifo.json'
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

# The original hold/limits JS already ships in the SDK. The other reviewed
# inputs belong to the package-external consumer and are retained separately.
PACKAGED_PINS = {
    'host-async-hold.mjs': '76b730ede81bf06a3c734c0540a0d568c77e2eb7be46771246399d71644206be',
    'host-async-limits.mjs': '553da2394511d27c0294ab6943009effa4cfa76020d2897e57127401f837d050',
}
EXTERNAL_PINS = {
    'host-abort-write.mjs': '8f7e4e0e5bc5adadcc9f9395cee80439341dbbc44617d768e438dce3ed16c177',
    'host-async-whole-fifo.mjs': '3d0db61291f0c401a14099d4344266bfa862bd48f69551cb6c7019e28a08a917',
    'host-async-mixed.mjs': 'af7e2a40948936b6009c8a8d2b2972d9f386dc0eccf8195684f9e5d5ffdd4d19',
}
SPEC = public_c.PackageBuild(
    SCOPE, 'sdk', tuple(fixture for case in CASES.values() for fixture in case.fixtures),
    {HOST: ('host-node-async-files.c', SOURCE, ())}, 'node_async_files_consumers', external_sources={
        'sdk/host-node-async-files.c': (f'tests/native/{SOURCE}',
                                      'e32c905b459b7c9ecd39a331ad877560fb2aadeddc8b5da2e17c4723e7d69b1d'),
        **{f'sdk/node-fs-async/{name}': (f'tests/fixtures/node-fs-async/{name}', digest)
           for name, digest in EXTERNAL_PINS.items()},
    })


def check_packaged_fixtures(producer):
    members = {item['file']: item['sha256'] for item in producer['package']['members']}
    for name, digest in PACKAGED_PINS.items():
        require(members.get(f'sdk/node-fs/{name}') == digest, 'Async file fixture differs from reviewed bytes: ' + name)


def build(args, producer, handoff_ref, handoff):
    check_packaged_fixtures(producer)
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    producer, artifacts, fixtures = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)
    check_packaged_fixtures(producer)
    return producer, artifacts, fixtures


def run(output, supply, loader, report, lineage, originals):
    require(report['target'] in TARGETS, 'The native async file contract uses Linux FIFO wait channels')
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    image = artifacts[HOST]
    if loader:
        image.chmod(image.stat().st_mode | 0o111)
    artifact = identity(image)
    for name, case in CASES.items():
        directory = output / 'cases' / name
        directory.mkdir(parents=True)
        inputs = [identity(fixtures['sdk/' + member]) for member in case.fixtures]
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
    report.update(status='pass' if all(row['status'] == 'pass' for row in outcomes['ordinary'].values()) else 'fail',
                  replay=outcomes)


def observations(case, output):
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
    from m3_native_matrix import (case_file, check_command, check_stdio_cleanup, observed_leader_running_time,
                                  owned_directory, preflight_complete_capture)

    case = CASES[name]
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
    require({path.name for path in local_case.iterdir()} == {FIXTURE_RECORD}
            and {path.name for path in local_capture.iterdir()} == set(STREAMS.values()),
            'Unexpected async file evidence paths')
    command = row['command']
    cwd = record_path(command['cwd'])
    require(cwd.parent == record_path('/tmp') and re.fullmatch(f'qaplet-{name}-[a-z0-9_]{{8}}', cwd.name)
            and command['argv'] == case.argv(launcher, row['artifact'], row['fixtures'])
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
    for stream, filename in STREAMS.items():
        case_file(originals, raw[stream], capture / filename, local_capture / filename,
                  limit=LIMIT if stream == 'stdout' else 0, single_link=True)
    case_file(originals, row['fifo'], here / FIXTURE_RECORD, local_case / FIXTURE_RECORD, limit=LIMIT, single_link=True)
    check_command(originals, command, passed=True)
    check_stdio_cleanup(originals, command, {'stdio': 'regular-files'}, target, command['cwd'], raw['stdin'])
    fifo = originals.read(row['fifo'])
    require(fifo == {'cwd': str(cwd), 'before': dict.fromkeys(case.fifos, stat.S_IFIFO), 'remaining': [], 'removed': True}
            and fifo['removed'] is True and all(type(value) is int for value in fifo['before'].values()),
            'Actual FIFO inventory or cleanup differs')
    return dict(raw={**raw, 'fifo': row['fifo']}, observations=observations(case, originals.file(raw['stdout']).read_bytes()))


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS, same_actual_leaf

    require(target in TARGETS and (lane['schema'], lane['scope'], lane['target']) ==
            ('qaplet-m3-ci-lane.v1', SCOPE, target) and lane['formal_m3'] is False,
            'Select a native Linux async file lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane['lineage']), originals.file(handoff_ref)),
            'Async file lane refers to a different supply receipt')
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    require((lane['ci'] is None) == (producer['ci'] is None), 'Async file lane CI provenance differs')
    if lane['ci'] is not None:
        require(lane['ci']['run_id'] == producer['ci']['run_id'] and lane['ci']['commit'] == handoff['source'],
                'Async file lane used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= CASES.keys(), 'Unexpected async file case inventory')
    outcomes = {}
    for name in CASES:
        outcome = outcomes[name] = dict(kind=ORDINARY, status='not_run')
        if name not in cases:
            continue
        try:
            outcome.update(status='pass', **verify_case(originals, cases[name], name, directory, native_build,
                                                        launcher, target, artifacts[HOST], fixtures))
        except CASE_REPLAY_ERRORS as error:
            outcome.update(status='fail', reason=str(error))
    return {'ordinary': outcomes}
