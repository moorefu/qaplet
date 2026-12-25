#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay the sealed SDK's package-external public C exception contracts."""
from functools import partial
import os
import re

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, host_logs, native_launcher,
                             record_path, require, selected_file, verify_receipt_lineage)
from module_format import OUTPUT_LIMIT, STREAMS, compile_consumer, verify_fixture_tree
from node_oracle import supervised
from sdk_node_exception_acceptance import CASES
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'exception-c'
HOST = 'qaplet-node-exceptions'
SOURCE = 'host-node-exceptions.c'
CASE_ID = '21-exception-public-c'
CONTRACTS = {CASE_ID: CASES}
SPEC = public_c.PackageBuild(
    SCOPE, 'sdk/node-exceptions', (), {HOST: (SOURCE, 'sdk_node_exceptions.c', ())},
    'node_exception_consumers',
    reviewed_inputs={'sdk/' + SOURCE: '9c645941948c3fdd32c833cb1074bb42f7e77f652a2e2f6037de3c9b1429982b'},
)
# The reviewed Host writes these embedded JavaScript fixtures as binary files.
ENTRY_SHA256 = {
    'diagnostic': '5e730c6856c39c3d8be19d8043a84d725d7fac32bf1e188520beffdce2cffa3a',
    'getter': '7cb19edc6ee798ee2549fcc38371e21174f5e560359babab0922e5fc668b2f2d',
    'proxy': '55214cc620e2b39f303c73c4e56b5111892d0a7495010f9bbd36d93ffa83474b',
    'rejection-shape': '0e688dd2fe93532ef93419355d770fc07cf3c6d010dd02c6215f00e86c7455df',
    'late': '4e584e2a890d3df604723ef486d8151d9a17471f1fc3a67c1a4f7d4ec0baccb9',
    'budget': '9c774080a6381d14e091dc2ebfe037f54095eb2dd9d84ed24589747dfb99310a',
    'allocation': '8e648d76f86ddd0d2d814fb0e2e08270fdd9f2de5f01ddb9f5aecb94d0bba880',
    'stop': '56b78acd51896e94ebff0cdec3cd752171cb6736289b090033a4390315c4631f',
    'close': '56b78acd51896e94ebff0cdec3cd752171cb6736289b090033a4390315c4631f',
    'held-close': 'c89cbec8b2c4fad1b2296e0b4b4797ce8b9d456c5e61915898a88c79e247d3f8',
}
TRACES = {
    'rejection-shape': b'original\nwrapped\n',
    'late': b'unhandled:original\nattach\ncatch:original\nhandled:original\nexit:0\n',
    'held-close': b'first\n',
}
OBSERVATION = 'held-observation.json'
HELD_OBSERVATION = re.compile(
    rb'\{"at_close":\{"operations":1,"data_bytes":([1-9][0-9]{0,19}),"worker_threads":1\},'
    rb'"after_quiesce":\{"operations":0,"data_bytes":0,"worker_threads":0\},'
    rb'"worker_cancelled":true,"runtime_destroyed":true\}\n'
)
ENTRY_LIMIT = 2048
OBSERVATION_LIMIT = 256


def build(args, producer, handoff_ref, handoff):
    require(producer['controlled_probe'] is False, 'Public exception C requires the ordinary SDK')
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    producer, images, _ = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)
    require(producer['controlled_probe'] is False, 'Public exception C requires the ordinary SDK')
    return producer, images[HOST]


def entry_name(mode):
    return 'entry.mjs' if mode == 'held-close' else 'entry.cjs'


def expected_files(mode):
    files = {entry_name(mode): ENTRY_LIMIT}
    if mode in TRACES:
        files['trace.log'] = len(TRACES[mode])
    if mode == 'held-close':
        files[OBSERVATION] = OBSERVATION_LIMIT
    return files


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, image = verify_build(originals, build_ref, report['lineage'], lineage)
    if loader:
        image.chmod(image.stat().st_mode | 0o111)
    artifact = identity(image)
    for mode in CASES:
        here = output / 'cases' / mode
        here.mkdir(parents=True)
        command = supervised([*loader, artifact['path'], mode], here, TIMEOUT, os.environ.copy(), OUTPUT_LIMIT,
                             stdio='regular-files')
        files = {name: identity(here / name) for name in expected_files(mode) if (here / name).is_file()}
        report['cases'][mode] = dict(artifact=artifact, command=command, files=files)
    outcomes = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(status=outcomes['contracts'][CASE_ID]['status'], replay=outcomes)
    if report['status'] != 'pass':
        report['reason'] = 'Public exception C requires all ten raw case observations'


def preflight_case(originals, row, launcher, mode, directory, local, target):
    from m3_native_matrix import (case_file, owned_directory, preflight_case_cleanup,
                                  preflight_complete_capture, verify_bounded_leader_exit)

    here = directory / 'cases' / mode
    capture = here.with_name(mode + '-capture')
    local_cwd = owned_directory(originals, directory, local, here)
    local_capture = owned_directory(originals, directory, local, capture)
    command = row['command']
    require(command['argv'] == [*launcher, row['artifact']['path'], mode] and
            record_path(command['cwd']) == here and type(command['pid']) is int and command['pid'] > 0 and
            type(command['exit_code']) is int and command['exit_code'] == 0 and
            type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT and
            type(command['max_output_bytes']) is int and command['max_output_bytes'] == OUTPUT_LIMIT,
            'Public exception C command, mode, watchdog or exit differs')
    verify_bounded_leader_exit(command)
    require(set(command['logs']) == {'stdout', 'stderr'}, 'Public exception C raw stream inventory differs')
    preflight_complete_capture(command)
    streams = {'stdin': command['stdin'], **command['logs']}
    marker = f'exception public C {mode}: pass\n'.encode()
    limits = {'stdin': 0, 'stderr': 0, 'stdout': len(marker) + int(target == 'win-x64')}
    for key, filename in STREAMS.items():
        case_file(originals, streams[key], capture / filename, local_capture / filename,
                  limit=limits[key], single_link=True)
    preflight_case_cleanup(originals, command, target, capture, local_capture, single_link=True)
    files = expected_files(mode)
    require(isinstance(row['files'], dict) and row['files'].keys() == files.keys(),
            'Public exception C fixture and raw observation inventory differs')
    verify_fixture_tree(local_cwd, files.keys(), 'Public exception C')
    for filename, limit in files.items():
        case_file(originals, row['files'][filename], here / filename, local_cwd / filename,
                  limit=limit, single_link=True)
    return here, marker


def verify_case(originals, row, mode, target, here, marker):
    from m3_native_matrix import check_command, check_invocation

    command = row['command']
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, str(here))
    stdout = originals.file(command['logs']['stdout']).read_bytes()
    if target == 'win-x64':
        stdout = stdout.replace(b'\r\n', b'\n')
    require(stdout == marker and not originals.file(command['logs']['stderr']).read_bytes(),
            'Public exception C stdout or stderr differs')
    files = {name: originals.file(ref).read_bytes() for name, ref in row['files'].items()}
    require(public_c.blob(files[entry_name(mode)])['sha256'] == ENTRY_SHA256[mode],
            'Public exception C embedded fixture differs')
    if mode in TRACES:
        require(files['trace.log'] == TRACES[mode], 'Public exception C event trace differs')
    if mode == 'held-close':
        held = HELD_OBSERVATION.fullmatch(files[OBSERVATION])
        require(held and int(held[1]) < 2**64, 'Public exception C physical work did not quiesce after close')


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS, case_capture_paths, case_file_ids, case_preflights

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native public C exception lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, image = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'The native exception case used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= set(CASES), 'Unexpected public exception C mode')
    local = originals.path(str(directory))

    def inventory(mode):
        here = directory / 'cases' / mode
        return case_file_ids(originals, directory, local,
                             [*case_capture_paths(here, target), *(here / name for name in expected_files(mode))])

    def check(mode):
        if mode in cases:
            return preflight_case(originals, cases[mode], launcher, mode, directory, local, target)

    prepared, errors = case_preflights(CASES, inventory, check)
    modes = {}
    for mode in CASES:
        outcome = modes[mode] = {'kind': ORDINARY, 'status': 'not_run'}
        if mode not in cases:
            continue
        if mode in errors:
            outcome.update(status='fail', reason=errors[mode])
            continue
        row = cases[mode]
        try:
            require(selected_file(originals, row['artifact'], native_build / ARTIFACTS / (HOST + '.com')) == image,
                    'The case did not use the audited Ubuntu exception Host')
            verify_case(originals, row, mode, target, *prepared[mode])
            outcome.update(status='pass', raw={'stdin': row['command']['stdin'], **row['command']['logs']},
                           files=row['files'], supervisor_cleanup=row['command']['supervisor_cleanup'])
        except CASE_REPLAY_ERRORS as error:
            outcome.update(status='fail', reason=str(error))
    statuses = {outcome['status'] for outcome in modes.values()}
    status = 'fail' if 'fail' in statuses else 'not_run' if 'not_run' in statuses else 'pass'
    return {'ordinary': modes, 'contracts': {CASE_ID: {'status': status, 'modes': list(CASES)}}}
