#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and replay package-external managed child contracts."""
import os
from pathlib import Path, PureWindowsPath
import re
import shutil

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HELD as CONTROLLED_HELD, HOST_MEASUREMENT, ORDINARY, TIMEOUT,
                             PackageBuild, bound_leaf, fingerprint,
                             host_logs, native_launcher, record_path, require, selected_file, verify_interval,
                             verify_receipt_lineage)
from module_format import OUTPUT_LIMIT, STREAMS, compile_consumer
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
REVIEWED_HOST_SHA256 = '1295dc86ffb99e7807c23f6f7229d092e1abdfb54eebf166bd56761c97854f06'
WIN_HOST = 'qaplet-execfile-held-win32'
WIN_SOURCE = 'host-execfile-held-win32.c'
WIN_SOURCE_REPO = 'tests/native/sdk_execfile_held_win32.c'
RELEASED_HOSTS = {HOST: ('host-process.c', 'sdk_process.c', ())}
DEFINES = {HOST: ('-DSDK_STANDALONE',)}
RELEASED_SPEC = PackageBuild(SCOPE, '', (), RELEASED_HOSTS, 'process_consumers', DEFINES, sealed_files=(PE_CHILD,))
SPEC = PackageBuild(SCOPE, '', (), {
    **RELEASED_HOSTS, WIN_HOST: (WIN_SOURCE, Path(WIN_SOURCE_REPO).name, ('WaitForSingleObject',)),
}, 'process_consumers', DEFINES, sealed_files=(PE_CHILD,), reviewed_inputs={
    'sdk/' + WIN_SOURCE: '3da85ac476f2c14fa7ce131dc8bce632725919af8b0480355ab16235521576f9',
})
CASES = {
    '36-sdk-retirement': 'm2-process-node-retirement',
    '37-execfile-sdk-limits': 'm3-execfile-limits',
    '37-execfile-sdk-retirement': 'm3-execfile-retirement',
    '37-execfile-sdk-held': 'm3-execfile-held',
}
HELD = '37-execfile-sdk-held'
RELEASED = {mode: (arguments, stdout.encode()) for mode, arguments, stdout in HOST_CASES if mode in CASES.values()}
WIN_MODE = 'm3-execfile-held-win32'
WIN_MODULE = 'execfile.mjs'
ALL_MODES = (*CASES.values(), WIN_MODE)
CASE_REPLAY_ERRORS = (AttributeError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError)


def win_trace(route):
    return (
        f'{route} child live backend=win32 pid=<pid> SIGTERM=unsupported\n'
        f'{route} abort calls=1 cause=ABORT_ERR stdout=R stderr=0 admission=ERR_QAPLET_LIMIT\n'
        f'{route} process exited code=1 wait_executor=held processes=1 retained=1 helpers=1\n'
        f'{route} drive wait=0 reason=2\n'
        f'{route} drive wait=10 reason=2\n'
        + (f'{route} quiesce wait=0 elapsed_ms=<poll> reason=2 destroy=4 native=cleaning helpers=1\n'
           f'{route} quiesce wait=100 elapsed_ms=<wait> reason=2 destroy=4 native=cleaning helpers=1\n'
           if route == 'close' else '')
        + f'{route} wait executor released\n'
        + (f'{route} callback remained single; exit and close SIGKILL\n' if route == 'continue' else '')
        + f'{route} destroy=0 native=quiescent child_handles=0 processes=0 shared_io=0\n'
    ).encode()


WIN_TRACE = win_trace('continue') + win_trace('close')
ELAPSED_MS = rb'([0-9]{1,4}\.[0-9]{3})'
WIN_TRACE_PATTERN = re.compile(re.escape(WIN_TRACE).replace(b'<pid>', rb'([1-9][0-9]{0,9})')
                               .replace(b'<poll>', ELAPSED_MS).replace(b'<wait>', ELAPSED_MS))
WIN_TRACE_MIN = len(WIN_TRACE.replace(b'<pid>', b'1').replace(b'<poll>', b'0.000').replace(b'<wait>', b'0.000'))
WIN_TRACE_MAX = len(WIN_TRACE.replace(b'<pid>', b'2147483647').replace(b'<poll>', b'9999.999')
                    .replace(b'<wait>', b'9999.999'))


def applicable_cases(target):
    # Windows SIGKILL is forceful. Only POSIX can hold a live child by ignoring SIGTERM.
    return {**CASES, HELD: WIN_MODE} if target == 'win-x64' else CASES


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
    report_path = supply / SPEC.receipt
    bound_leaf(originals, build_ref['path'], report_path)
    report = originals.read(build_ref)
    # Earlier sealed lanes carry the released Host only. They have no Windows held case.
    spec = SPEC if 'sdk/' + WIN_SOURCE in report['inputs'] else RELEASED_SPEC
    producer, hosts, inputs = public_c.verify_build(originals, build_ref, handoff_ref, handoff, spec,
                                                   driver='scripts/sdk.py')
    ref = report['process_child']
    child = selected_file(originals, ref, supply / SCOPE / ARTIFACTS / PE_CHILD)
    require(child.read_bytes() == inputs[PE_CHILD].read_bytes(), 'The native PE child differs from the sealed SDK')
    return producer, hosts, child


def arguments(mode, launcher, artifact, child, cwd):
    if mode == WIN_MODE:
        return [artifact['path'], '--' + mode, 'path=' + child['path'], 'path=' + str(cwd / WIN_MODULE)]
    values = {'{self}': artifact['path'], '{launcher}': launcher[0] if launcher else '-'}
    return [*launcher, artifact['path'], *(values.get(arg, arg) for arg in RELEASED[mode][0])]


def run(output, supply, loader, report, handoff, originals, *, selected=None):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, hosts, pe_child = verify_build(originals, build_ref, report['lineage'], handoff)
    report['fixture_tmpdir'] = '.'
    environment = dict(node_environment(), TMPDIR=report['fixture_tmpdir'])
    child = identity(Path(loader[0]) if loader else pe_child)
    for case_id, mode in applicable_cases(report['target']).items():
        if selected is not None and case_id not in selected:
            continue
        host = hosts[WIN_HOST if mode == WIN_MODE else HOST]
        if loader:
            host.chmod(host.stat().st_mode | 0o111)
        image = identity(host)
        here = output / 'cases' / mode
        here.mkdir(parents=True)
        (here / ANCHOR).touch()
        command = supervised(arguments(mode, loader, image, child, here), here, TIMEOUT, environment, OUTPUT_LIMIT,
                             stdio='regular-files')
        report['cases'][case_id] = {'artifact': image, 'child': child, 'command': command}
    outcomes = replay(originals, report, report['lineage'], handoff, report['target'], selected=selected)
    report.update(status='pass' if all(row['status'] == 'pass' for group in outcomes.values() for row in group.values())
                  else 'fail', replay=outcomes)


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

def replay(originals, lane, handoff_ref, handoff, target, *, selected=None):
    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False and lane['fixture_tmpdir'] == '.',
            'Select the native package-external child SDK lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, hosts, pe_child = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'The native child Host used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    applicable = applicable_cases(target)
    if selected is not None:
        applicable = {name: applicable[name] for name in selected}
    require(isinstance(cases, dict) and cases.keys() <= applicable.keys(), 'Unexpected native child SDK case')
    child_path = record_path(launcher[0]) if launcher else native_build / ARTIFACTS / PE_CHILD
    child = originals.path(launcher[0]) if launcher else pe_child
    outcomes = {'ordinary': {}, 'controlled': {}}
    for case_id, mode in applicable.items():
        controlled = mode == WIN_MODE
        kind = CONTROLLED_HELD if controlled else ORDINARY
        group = outcomes['controlled' if controlled else 'ordinary']
        outcome = group[case_id] = {'kind': kind, 'status': 'not_run'}
        if case_id not in cases:
            continue
        row = cases[case_id]
        try:
            name = WIN_HOST if controlled else HOST
            host_path = native_build / ARTIFACTS / (name + '.com')
            require(name in hosts and selected_file(originals, row['artifact'], host_path) == hosts[name]
                    and selected_file(originals, row['child'], child_path) == child,
                    'Child SDK case did not use the audited Host and sealed native child route')
            outcome.update(status='pass', **verify_case(originals, row, mode, directory, launcher, target))
        except CASE_REPLAY_ERRORS as error:
            outcome.update(status='fail', reason=str(error))
    return outcomes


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
    native_cwd = PureWindowsPath(command['cwd']) if target == 'win-x64' else work
    require(command['argv'] == arguments(mode, launcher, row['artifact'], row['child'], native_cwd)
            and record_path(command['cwd']) == work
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
    expected = {'stdin': b'', 'stdout': WIN_TRACE if mode == WIN_MODE else RELEASED[mode][1], 'stderr': b''}
    paths = {}
    for stream, filename in STREAMS.items():
        ref = raw[stream]
        subject = capture / filename
        size = fingerprint(ref)['size_bytes']
        valid_size = (WIN_TRACE_MIN <= size <= WIN_TRACE_MAX
                      if mode == WIN_MODE and stream == 'stdout' else size == len(expected[stream]))
        require(record_path(ref['path']) == subject
                and (stream == 'stdin' or command[f'{stream}_log'] == ref['path']) and valid_size,
                f'Child SDK {stream} capture differs')
        paths[stream] = single_original(originals, ref['path'], subject, size)
    if TARGETS[target][0] == 'Darwin':
        for subject in list(case_capture_paths(work, target))[len(STREAMS):]:
            _, info = bound_leaf(originals, str(subject), subject)
            require(info.st_ino > 0 and info.st_nlink == 1 and info.st_size <= DARWIN_CLEANUP_LOG_LIMIT,
                    'Child SDK Darwin cleanup capture has an alias or exceeds its byte bound')
    preflight_native_c_cleanup(originals, command, target, capture, local_capture, paths.values(), ALL_MODES)
    preflight_complete_capture(command)
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, str(work))
    result = {'raw': raw}
    if mode == WIN_MODE:
        trace = WIN_TRACE_PATTERN.fullmatch(paths['stdout'].read_bytes())
        require(trace and all(1 < int(pid) < 2**31 and int(pid) != command['pid'] for pid in trace.groups()[:2]),
                'Raw Windows execFile wait or child ownership observations differ')
        poll, finite = map(float, trace.groups()[2:])
        # A 100 ms deadline separates an immediate poll from a finite wait
        # while allowing for the native timer and supervisor scheduling.
        require(poll <= 75 and 90 <= finite <= 1000
                and poll + finite <= command['leader_observation']['exited_by_seconds'] * 1000 + 0.001,
                'Raw Windows execFile elapsed quiesce waits differ')
        result['observations'] = {'quiesce_elapsed_ms': {'0': poll, '100': finite}}
        del expected['stdout']
    require(all(paths[stream].read_bytes() == contents for stream, contents in expected.items()),
            'Raw output differs from the reviewed child Host assertions')
    return result
