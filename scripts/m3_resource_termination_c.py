# SPDX-License-Identifier: MIT
"""Run and independently replay native mixed resource termination contracts."""
from collections import deque
from functools import partial
import os
from pathlib import PurePosixPath, PureWindowsPath
import re

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, host_logs, native_launcher,
                             record_path, require, selected_file, verify_interval, verify_receipt_lineage)
from module_format import STREAMS, compile_consumer, verify_fixture_tree
from node_oracle import supervised
from sdk_node_mixed import CASES, DATA, FIXTURE, HOST, OUTPUT_LIMIT, TIMEOUT, case_argv
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'resource-termination-c'
CASE_ID = '38-resource-termination'
CONTRACTS = {CASE_ID: CASES}
FIXTURE_MEMBER = 'sdk/modules/' + FIXTURE.name
SOURCE_MEMBER = 'sdk/host-node-mixed.c'
SPEC = public_c.PackageBuild(
    SCOPE, 'sdk/modules', (FIXTURE.name,), {HOST: ('host-node-mixed.c', 'sdk_node_mixed.c', ())},
    'mixed_resource_consumer',
    reviewed_inputs={SOURCE_MEMBER: '0a32ca2761b6f61e3e39a24798cc8af9e5625145f1920e3b06a03640731517b7'},
)
# Public qaplet.h values, in the order recorded by the Host.
ABRUPT = {
    'stop-before-claim': (3, 0, 2, 23),
    'stop-after-claim': (3, 0, 2, 23),
    'strong-exit': (5, 7, 0, 0),
    'core-failure': (4, 0, 3, 17),
    'pending-close': (1, 0, 4, 0),
}
SHARED = {'shared-operation-limit': (1, 64), 'shared-data-limit': (4, 3)}
OWNER = 'owner.log'
SEED = 'input.bin'
OUTPUT = 'output.bin'
OWNER_LIMIT = 4096
HELD = re.compile(rb'held wait_ms=(0|10) elapsed_ms=([0-9]{1,5}\.[0-9]{3}) reason=2 destroy=4 lifecycle=4'
                  rb' engine_bytes=0 queue=0 operations=([1-9][0-9]{0,2}) operation_bytes=([1-9][0-9]{0,6})'
                  rb' worker_threads=([1-9][0-9]{0,5}) worker_stack_bytes=([1-9][0-9]{0,19})')
LIVE_CHILD = re.compile(rb'live managed child pid=([1-9][0-9]{0,9}) backend=(posix|win32)')
CALLBACKS = {b'owner file callback before terminal boundary=1', b'owner stdio callback before terminal boundary=1'}


def build(args, producer, handoff_ref, handoff):
    require(producer['controlled_probe'] is False, 'Mixed termination requires the ordinary SDK')
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    root = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], root / 'sdk/build.json')
    selected_file(originals, handoff['archive'], root / 'sdk/artifacts/qaplet-sdk.zip')
    producer, images, fixtures = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)
    require(producer['controlled_probe'] is False, 'Mixed termination requires the ordinary SDK')
    return producer, images[HOST], fixtures[FIXTURE_MEMBER]


def run(output, supply, loader, report, handoff, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, image, entry = verify_build(originals, build_ref, report['lineage'], handoff)
    if loader:
        image.chmod(image.stat().st_mode | 0o111)
    artifact, fixture = identity(image), identity(entry)
    for mode in CASES:
        here = output / 'cases' / mode
        here.mkdir(parents=True)
        (here / SEED).write_bytes(DATA)
        argv = case_argv(loader, image, entry, mode, here / SEED, here / OUTPUT)
        command = supervised(argv, here, TIMEOUT, os.environ.copy(), OUTPUT_LIMIT, stdio='regular-files')
        files = {name: identity(here / name) for name in (SEED, OWNER, OUTPUT) if (here / name).is_file()}
        report['cases'][mode] = dict(artifact=artifact, fixture=fixture, command=command, files=files)
    outcomes = replay(originals, report, report['lineage'], handoff, report['target'])
    report.update(status=outcomes['contracts'][CASE_ID]['status'], replay=outcomes)


def application_line(reason, code, lifecycle, primary):
    return f'application state=2 reason={reason} code={code} lifecycle={lifecycle} primary={primary} cleanup=0'


def verify_owner(mode, raw, target, pid):
    """Check owner observations in execution order, allowing OS-dependent scheduling."""
    require(raw.endswith(b'\n') and b'\r' not in raw, 'Owner transcript is incomplete or not binary LF')
    lines = deque(raw[:-1].split(b'\n'))

    def take():
        require(lines, 'Missing mixed-resource owner observation')
        return lines.popleft()

    def expect(expected):
        require(take() == expected.encode(), 'Mixed-resource owner observation differs: ' + expected)

    def quiescent(primary):
        expect(f'quiescent reason=6 lifecycle=4 native=2 primary={primary} cleanup=0 handles=0'
               ' engine_bytes=0 operations=0 operation_bytes=0 io_endpoints=0 helper_threads=0'
               ' helper_stack_bytes=0 worker_threads=0 worker_stack_bytes=0')

    observations = {}
    if mode == 'saturation':
        expect('owner stdout already written bytes=6')
        expect('owner ready')
        require({take() for _ in range(6)} ==
                {b'owner ' + mark for mark in (b'timer', b'stdio', b'file', b'child', b'signal', b'fifo')},
                'Saturated queue did not deliver all coexisting resources')
        expect('owner beforeExit')
        expect('owner exit')
        expect(application_line(6, 0, 0, 0))
        expect('saturation events=256 dropped=0 queue=0 engine_limit=67108864 storage_limit=16777216'
               ' operation_limit=128 data_limit=8388608')
        quiescent(0)
    elif mode in SHARED:
        operations, size = SHARED[mode]
        expect(f'shared limits operations={operations} bytes={size}; '
               'I/O refused before accept and during retained result, accepted after release')
        quiescent(0)
    else:
        reason, code, lifecycle, primary = ABRUPT[mode]
        expect('entry phase=2')
        child = LIVE_CHILD.fullmatch(take())
        backend = b'win32' if target == 'win-x64' else b'posix'
        require(child and child[2] == backend and 1 < int(child[1]) < 2**31 and int(child[1]) != pid,
                'Missing distinct, live managed child on the native backend')
        child_pid = int(child[1])
        pending = mode == 'pending-close'
        callbacks = set()
        if mode not in ('pending-close', 'stop-before-claim'):
            while lines and lines[0] in CALLBACKS:
                callback = take()
                require(callback not in callbacks, 'Mixed-resource I/O callback ran more than once')
                callbacks.add(callback)
        if not pending:
            expect(f'owner drive code={primary}')
            expect(f'managed child retired pid={child_pid} phase=before-close')
            expect(application_line(reason, code, lifecycle, primary))
        else:
            expect(f'managed child retired pid={child_pid} phase=after-close')
        expect(application_line(reason, code, 4, primary))
        expect('closed native=1')
        waits = []
        for requested in (0, 10, 10):
            held = HELD.fullmatch(take())
            require(held and int(held[1]) == requested, 'Held worker quiesce timeout or BUSY destroy differs')
            elapsed = float(held[2])
            operations, data, threads, stack = map(int, held.groups()[2:])
            require(elapsed <= TIMEOUT * 1000 and operations <= 128 and 4097 <= data <= 8 * 1024 * 1024
                    and 1024 * 1024 <= stack < 2**64,
                    'Held worker public resource charges differ')
            waits.append(dict(wait_ms=requested, elapsed_ms=elapsed, operations=operations, operation_bytes=data,
                              worker_threads=threads, worker_stack_bytes=stack))
        expect('owner ready')
        if mode not in ('stop-before-claim', 'pending-close'):
            expect('owner claimed')
        if mode == 'strong-exit':
            expect('owner exit')
        expect(f'diagnostic primary={primary} cleanup=0')
        expect('released held worker')
        quiescent(primary)
        expect('worker returned=1 data_valid=1')
        expect(f'owner I/O callbacks before terminal={len(callbacks)} after terminal=0')
        observations = dict(child_pid=child_pid, child_retired='after-close' if pending else 'before-close',
                            waits=waits, exit_code=code, primary_reason=primary)
    expect('destroy code=0')
    expect(f'mixed Node SDK {mode}: pass')
    require(not lines, 'Unexpected mixed-resource owner observations')
    return observations


def case_files(mode, row):
    names = {SEED, OWNER}
    if mode == 'saturation' or mode in ABRUPT and OUTPUT in row['files']:
        names.add(OUTPUT)
    return names


def preflight_case(originals, row, launcher, mode, directory, local, target):
    from m3_native_matrix import (case_capture_paths, case_file, observed_leader_running_time, owned_directory,
                                  preflight_case_cleanup, preflight_complete_capture)

    here = directory / 'cases' / mode
    capture = here.with_name(mode + '-capture')
    local_work = owned_directory(originals, directory, local, here)
    local_capture = owned_directory(originals, directory, local, capture)
    command = row['command']
    path_type = PureWindowsPath if target == 'win-x64' else PurePosixPath
    cwd = path_type(command['cwd'])
    require(record_path(cwd) == here and command['argv'] == case_argv(
                launcher, row['artifact']['path'], row['fixture']['path'], mode, cwd / SEED, cwd / OUTPUT)
            and type(command['pid']) is int and command['pid'] > 0
            and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == OUTPUT_LIMIT
            and command['product_cleanup_claimed'] is False,
            'Mixed-resource command, child route, watchdog or exit differs')
    verify_interval(command)
    require(observed_leader_running_time(command) <= TIMEOUT and command['leader_observation']['exited_by_seconds'] > 0,
            'Mixed-resource command did not complete under the watchdog')
    require(command['logs'].keys() == {'stdout', 'stderr'}, 'Unexpected mixed-resource capture inventory')
    preflight_complete_capture(command)
    streams = {'stdin': command['stdin'], **command['logs']}
    for stream, filename in STREAMS.items():
        case_file(originals, streams[stream], capture / filename, local_capture / filename,
                  limit=6 if stream == 'stdout' else 0, single_link=True)
    preflight_case_cleanup(originals, command, target, capture, local_capture, single_link=True)
    require({path.name for path in local_capture.iterdir()} == {path.name for path in case_capture_paths(here, target)},
            'Unexpected mixed-resource capture files')
    names = case_files(mode, row)
    require(row['files'].keys() == names, 'Unexpected mixed-resource input, trace or output inventory')
    verify_fixture_tree(local_work, names, 'Mixed-resource')
    limits = {SEED: len(DATA), OWNER: OWNER_LIMIT, OUTPUT: len(DATA)}
    for name in names:
        case_file(originals, row['files'][name], here / name, local_work / name, limit=limits[name], single_link=True)
    return here, streams


def verify_case(originals, row, mode, target, here, streams):
    from m3_native_matrix import check_command, check_invocation

    command = row['command']
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, str(here))
    files = {name: originals.file(ref).read_bytes() for name, ref in row['files'].items()}
    require(files[SEED] == DATA, 'Mixed-resource initial file bytes differ')
    stdout = originals.file(streams['stdout']).read_bytes()
    if mode == 'saturation':
        require(stdout == b'stdio\n' and files[OUTPUT] == DATA, 'Natural completion did not drain stdout and file output')
    elif mode in SHARED:
        require(stdout == b'OK', 'Shared-limit refusal or accepted output bytes differ')
    else:
        require(b'stdio\n'.startswith(stdout) and DATA.startswith(files.get(OUTPUT, b'')),
                'Abrupt completion captured unexpected stdout or file bytes')
    observations = verify_owner(mode, files[OWNER], target, command['pid'])
    return dict(raw=streams, files=row['files'], observations=observations,
                supervisor_cleanup=command['supervisor_cleanup'])


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import (CASE_REPLAY_ERRORS, case_capture_paths, case_file_ids, case_preflights,
                                  same_actual_leaf)

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the ordinary native mixed-resource termination lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane['lineage']), originals.file(handoff_ref)),
            'Mixed-resource lane refers to a different supply receipt')
    producer, image, entry = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    require((lane['ci'] is None) == (producer['ci'] is None), 'Mixed-resource CI provenance differs')
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'Mixed-resource lane used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= set(CASES), 'Unexpected mixed-resource mode')
    local = originals.path(str(directory))

    def inventory(mode):
        here = directory / 'cases' / mode
        return case_file_ids(originals, directory, local,
                             [*case_capture_paths(here, target), *(here / name for name in (SEED, OUTPUT, OWNER))])

    def check(mode):
        if mode in cases:
            return preflight_case(originals, cases[mode], launcher, mode, directory, local, target)

    prepared, errors = case_preflights(CASES, inventory, check)
    modes = {}
    for mode in CASES:
        outcome = modes[mode] = dict(kind=ORDINARY, status='not_run')
        if mode not in cases:
            continue
        if mode in errors:
            outcome.update(status='fail', reason=errors[mode])
            continue
        row = cases[mode]
        try:
            require(selected_file(originals, row['artifact'], native_build / ARTIFACTS / (HOST + '.com')) == image and
                    selected_file(originals, row['fixture'], native_build / 'inputs' / FIXTURE_MEMBER) == entry,
                    'Mixed-resource case did not use the audited Ubuntu Host and reviewed entry')
            outcome.update(status='pass', **verify_case(originals, row, mode, target, *prepared[mode]))
        except CASE_REPLAY_ERRORS as error:
            outcome.update(status='fail', reason=str(error))
    statuses = {outcome['status'] for outcome in modes.values()}
    status = 'fail' if 'fail' in statuses else 'not_run' if 'not_run' in statuses else 'pass'
    return {'ordinary': modes, 'contracts': {CASE_ID: {'status': status, 'modes': list(CASES)}}}