#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and replay the released package-external managed child Host."""
import os
from pathlib import Path, PureWindowsPath
import shutil

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, PackageBuild, bound_leaf, fingerprint,
                             host_logs, native_launcher, record_path, require, selected_file, verify_interval,
                             verify_receipt_lineage)
from m3_format_c import OUTPUT_LIMIT, STREAMS, compile_consumer
from node_buffer_acceptance import node_environment
from node_oracle import supervised
from sdk import HOST_CASES
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'child-sdk-c'
HOST = 'qaplet-process-host'
SOURCE = 'tests/native/sdk_process.c'
PE_CHILD = 'sdk/process-child.exe'
ANCHOR = 'cwd.anchor'
REVIEWED_HOST_SHA256 = '0c5ee77f2d117acf5416f01791109f8ff7e45ab9cb79ec44b793ce8c7c2863e9'
SPEC = PackageBuild(SCOPE, '', (), {HOST: ('host-process.c', 'sdk_process.c', ())},
                    'process_consumers', {HOST: ('-DSDK_STANDALONE',)}, sealed_files=(PE_CHILD,))
CASES = {
    '36-sdk-retirement': 'm2-process-node-retirement',
    '37-execfile-sdk-limits': 'm3-execfile-limits',
    '37-execfile-sdk-retirement': 'm3-execfile-retirement',
    '37-execfile-sdk-held': 'm3-execfile-held',
}
HELD = '37-execfile-sdk-held'
RELEASED = {mode: (arguments, stdout.encode()) for mode, arguments, stdout in HOST_CASES if mode in CASES.values()}
CASE_REPLAY_ERRORS = (AttributeError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError)


def applicable_cases(target):
    # The released held fixture uses an actual SIGTERM-ignoring POSIX child.
    return {case_id: mode for case_id, mode in CASES.items() if case_id != HELD or target != 'win-x64'}


def reviewed_source():
    require(identity(ROOT / SOURCE)['sha256'] == REVIEWED_HOST_SHA256,
            'The released child Host assertions changed since review')


def compile_host(args, report, directory, tree, helpers, sdk, work, output):
    compile_consumer(args, report, directory, tree, helpers, sdk, work, output, spec=SPEC)
    child = output / PE_CHILD
    child.parent.mkdir()
    shutil.copyfile(sdk / 'process-child.exe', child)
    report['process_child'] = identity(child)


def build(args, producer, handoff_ref, handoff):
    reviewed_source()
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, compile_host)


def verify_build(originals, build_ref, handoff_ref, handoff):
    reviewed_source()
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    producer, hosts, inputs = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC,
                                                   driver='scripts/sdk.py')
    report = originals.read(build_ref)
    ref = report['process_child']
    child = selected_file(originals, ref, supply / SCOPE / ARTIFACTS / PE_CHILD)
    require(child.read_bytes() == inputs[PE_CHILD].read_bytes(), 'The native PE child differs from the sealed SDK')
    return producer, hosts[HOST], child


def arguments(mode, launcher, artifact):
    values = {'{self}': artifact['path'], '{launcher}': launcher[0] if launcher else '-'}
    return [*launcher, artifact['path'], *(values.get(arg, arg) for arg in RELEASED[mode][0])]


def run(output, supply, loader, report, handoff, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, host, pe_child = verify_build(originals, build_ref, report['lineage'], handoff)
    if loader:
        host.chmod(host.stat().st_mode | 0o111)
    report['fixture_tmpdir'] = '.'
    environment = dict(node_environment(), TMPDIR=report['fixture_tmpdir'])
    image = identity(host)
    child = identity(Path(loader[0]) if loader else pe_child)
    for case_id, mode in applicable_cases(report['target']).items():
        here = output / 'cases' / mode
        here.mkdir(parents=True)
        (here / ANCHOR).touch()
        command = supervised(arguments(mode, loader, image), here, TIMEOUT, environment, OUTPUT_LIMIT,
                             stdio='regular-files')
        report['cases'][case_id] = {'artifact': image, 'child': child, 'command': command}
    outcomes = replay(originals, report, report['lineage'], handoff, report['target'])
    report.update(status='pass' if all(row['status'] == 'pass' for row in outcomes['ordinary'].values()) else 'fail',
                  replay=outcomes)


def read_lane(originals, receipt):
    path = record_path(receipt['path'])
    require((path.is_absolute() or PureWindowsPath(receipt['path']).is_absolute()) and path.name == 'lane.json'
            and '..' not in path.parts, 'Select the child SDK lane receipt')
    _, info = bound_leaf(originals, receipt['path'], path)
    require(info.st_nlink == 1 and info.st_size == fingerprint(receipt)['size_bytes'] <= 1024 * 1024,
            'The child SDK lane receipt aliases another file or exceeds its byte bound')
    lane = originals.read(receipt)
    expected = record_path(lane['evidence_directory']) / 'lane.json'
    bound_leaf(originals, receipt['path'], expected)
    return lane

def replay(originals, lane, handoff_ref, handoff, target):
    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False and lane['fixture_tmpdir'] == '.',
            'Select the native package-external child SDK lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, host, pe_child = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'The native child Host used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    applicable = applicable_cases(target)
    require(isinstance(cases, dict) and cases.keys() <= applicable.keys(), 'Unexpected native child SDK case')
    host_path = native_build / ARTIFACTS / (HOST + '.com')
    child_path = record_path(launcher[0]) if launcher else native_build / ARTIFACTS / PE_CHILD
    child = originals.path(launcher[0]) if launcher else pe_child
    outcomes = {}
    for case_id, mode in applicable.items():
        outcome = outcomes[case_id] = {'kind': ORDINARY, 'status': 'not_run'}
        if case_id not in cases:
            continue
        row = cases[case_id]
        try:
            require(selected_file(originals, row['artifact'], host_path) == host
                    and selected_file(originals, row['child'], child_path) == child,
                    'Child SDK case did not use the audited Host and sealed native child route')
            raw = verify_case(originals, row, mode, directory, launcher, target)
            outcome.update(status='pass', raw=raw)
        except CASE_REPLAY_ERRORS as error:
            outcome.update(status='fail', reason=str(error))
    return {'ordinary': outcomes}


def single_original(originals, record, expected, length):
    path, info = bound_leaf(originals, record, expected)
    require(info.st_ino > 0 and info.st_nlink == 1 and info.st_size == length,
            f'Unexpected child case raw length or physical alias: {expected}')
    return path


def verify_case(originals, row, mode, directory, launcher, target):
    from m3_native_matrix import (DARWIN_CLEANUP_LOG_LIMIT, TARGETS, case_capture_paths, check_command, check_invocation,
                                  observed_leader_running_time, owned_directory, preflight_complete_capture,
                                  preflight_native_c_cleanup)

    local = originals.path(str(directory.parent)) / directory.name
    work = directory / 'cases' / mode
    capture = work.with_name(mode + '-capture')
    local_work = owned_directory(originals, directory.parent, local.parent, work)
    local_capture = owned_directory(originals, directory.parent, local.parent, capture)
    single_original(originals, str(work / ANCHOR), work / ANCHOR, 0)
    require({path.name for path in local_work.iterdir()} == {ANCHOR},
            'Unexpected files remain in the child Host case working directory')
    require({path.name for path in local_capture.iterdir()} == {path.name for path in case_capture_paths(work, target)},
            'Unexpected child Host raw capture files')
    command = row['command']
    require(command['argv'] == arguments(mode, launcher, row['artifact']) and record_path(command['cwd']) == work
            and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == OUTPUT_LIMIT,
            'Child Host invocation, bounds or exit differs')
    require(type(command['pid']) is int and command['pid'] > 0 and command['product_cleanup_claimed'] is False,
            'Child SDK requires an observed leader and independent Host cleanup')
    verify_interval(command)
    require(observed_leader_running_time(command) <= TIMEOUT, 'Child SDK command exceeded its watchdog bounds')
    require(set(command['logs']) == {'stdout', 'stderr'}, 'Unexpected child SDK stream inventory')
    raw = {'stdin': command['stdin'], **command['logs']}
    expected = {'stdin': b'', 'stdout': RELEASED[mode][1], 'stderr': b''}
    paths = {}
    for stream, filename in STREAMS.items():
        ref = raw[stream]
        subject = capture / filename
        require(record_path(ref['path']) == subject
                and (stream == 'stdin' or command[f'{stream}_log'] == ref['path'])
                and fingerprint(ref)['size_bytes'] == len(expected[stream]),
                f'Child SDK {stream} capture differs')
        paths[stream] = single_original(originals, ref['path'], subject, len(expected[stream]))
    if TARGETS[target][0] == 'Darwin':
        for subject in list(case_capture_paths(work, target))[len(STREAMS):]:
            _, info = bound_leaf(originals, str(subject), subject)
            require(info.st_ino > 0 and info.st_nlink == 1 and info.st_size <= DARWIN_CLEANUP_LOG_LIMIT,
                    'Child SDK Darwin cleanup capture has an alias or exceeds its byte bound')
    preflight_native_c_cleanup(originals, command, target, capture, local_capture, paths.values(), CASES.values())
    preflight_complete_capture(command)
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, str(work))
    require(all(paths[stream].read_bytes() == contents for stream, contents in expected.items()),
            'Raw output differs from the reviewed child Host assertions')
    return raw
