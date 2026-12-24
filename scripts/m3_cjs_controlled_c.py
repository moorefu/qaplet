# SPDX-License-Identifier: MIT
"""Replay the sealed CJS native allocation and uncertain close fault fixtures."""
from functools import partial
import re

import m3_checkpoint_c as public_c
from module_format import STREAMS, compile_consumer
from node_buffer_acceptance import node_environment
from node_oracle import supervised
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'cjs-controlled-c'
FIRST_CAUSE = '11-core-first-cause'
UNCERTAIN_CLOSE = '11-close-uncertain-quota'
FIXTURES = 'sdk/modules'
ALLOC_HOST = 'qaplet-cjs-faults'
CLOSE_HOST = 'qaplet-cjs-close-faults'
CHILD = 'cjs-cache-child.cjs'
CASES = {
    FIRST_CAUSE: (ALLOC_HOST, 'cjs-allocation-fault.cjs', 'controlled-native-allocation'),
    UNCERTAIN_CLOSE: (CLOSE_HOST, 'cjs-close-fault.cjs', 'controlled-fclose-uncertain-ownership'),
}
SUCCESS = {
    FIRST_CAUSE: b'M3 CJS controlled allocation: caught reload cannot clear core first cause; close and fresh Runtime: pass\n',
    UNCERTAIN_CLOSE: b'M3 CJS controlled close: uncertain source/stdio/process quota charged; CLOSED ownership retained and destroy BUSY: pass\n',
}
SPEC = public_c.PackageBuild(
    SCOPE, FIXTURES, tuple(fixture for _, fixture, _ in CASES.values()) + (CHILD,),
    {ALLOC_HOST: ('m3-cjs-faults.c', 'sdk_m3_cjs_faults.c', ('calloc', 'realpath')),
     CLOSE_HOST: ('m3-cjs-close-faults.c', 'sdk_m3_cjs_close_faults.c', ('fclose',))},
    'cjs_controlled_consumers',
    dict.fromkeys((ALLOC_HOST, CLOSE_HOST), ('-DSDK_STANDALONE',)),
)
# These inputs contain the assertions that give the exact success markers their meaning.
REVIEWED = {
    'sdk/m3-cjs-faults.c': 'bf4a25c28a1d544b8dc8c8d23ab5d4e550c81f846a0f5461f33b3555261a090f',
    'sdk/m3-cjs-close-faults.c': 'f40a1beafac6a0275500ece931b8b47ba6d1f177213ae7c2583baa65fd19f485',
    f'{FIXTURES}/cjs-allocation-fault.cjs': '226b1048a61167b6d49802663ec0d6e1ff796d28d9ab3b5da1998d9664e18076',
    f'{FIXTURES}/cjs-close-fault.cjs': '152e566c0c46c12659dd0f1fd33aecbbfa5f723169ddc45615ab6d8947ded44f',
    f'{FIXTURES}/{CHILD}': 'd278ab4649e7de2cbd76778492826ad79c02723b40953f9d889f312d3a628ed3',
}
CWD_ANCHOR = 'cwd.anchor'
OUTPUT_LIMIT = 4096
TIMEOUT = public_c.TIMEOUT
require = public_c.require


def check_packaged_inputs(producer):
    members = {item['file']: item['sha256'] for item in producer['package']['members']}
    recipe = {item['path']: item['sha256'] for item in producer['sdk_recipe']['files']}
    sources = SPEC.input_sources()
    for member, expected in REVIEWED.items():
        source = sources[member]
        require(members.get(member) == recipe.get(source) == expected,
                f'Controlled CJS input differs from the reviewed sealed recipe: {source}')


def build(args, producer, handoff_ref, handoff):
    check_packaged_inputs(producer)
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    from m3_native_matrix import distinct_file_ids, same_actual_leaf

    supply = public_c.record_path(handoff['supplier']['path']).parent.parent
    for key, member in (('supplier', 'sdk/build.json'), ('archive', 'sdk/artifacts/qaplet-sdk.zip')):
        public_c.selected_file(originals, handoff[key], supply / member)
    producer, artifacts, fixtures = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)
    check_packaged_inputs(producer)
    artifact_ids = distinct_file_ids(artifacts.values())
    require(len(artifact_ids) == len({identity(image)['sha256'] for image in artifacts.values()}),
            'Controlled CJS cases require distinct audited images')
    receipt = originals.read(build_ref)
    require(same_actual_leaf(originals.file(receipt['lineage']), originals.file(handoff_ref)),
            'Controlled CJS build refers to a different supply receipt')
    for name, (_, _, wraps) in SPEC.hosts.items():
        for arch in ('x86_64', 'aarch64'):
            leaf = f'{name}-{arch}-symbols.stdout.log'
            ref = receipt['build_logs'][leaf]
            symbols = originals.file(ref).read_bytes()
            for symbol in wraps:
                require(re.search(rb'(?m)^[0-9a-fA-F]+ [Tt] __wrap_' + symbol.encode('ascii') + rb'$', symbols),
                        f'Audited controlled CJS image is missing __wrap_{symbol}: {name} {arch}')
    return producer, artifacts, fixtures


def case_argv(launcher, row):
    return [*launcher, row['artifact']['path'], row['fixture']['path']]


def run(output, supply, loader, report, handoff, originals):
    report['host']['measurement'] = public_c.HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={},
                  host_logs=public_c.host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], handoff)
    environment = node_environment()
    for case_id, (name, entry, kind) in CASES.items():
        image = artifacts[name]
        if loader:
            image.chmod(image.stat().st_mode | 0o111)
        here = output / 'cases' / case_id
        here.mkdir(parents=True)
        anchor = here / CWD_ANCHOR
        anchor.touch(exist_ok=False)
        row = report['cases'][case_id] = dict(
            kind=kind, artifact=identity(image), fixture=identity(fixtures[f'{FIXTURES}/{entry}']),
            companion=identity(fixtures[f'{FIXTURES}/{CHILD}']), anchor=identity(anchor))
        row['command'] = supervised(case_argv(loader, row), here, TIMEOUT, environment,
                                    OUTPUT_LIMIT, stdio='regular-files')
    results = replay(originals, report, report['lineage'], handoff, report['target'])
    report.update(status='pass' if all(row['status'] == 'pass' for row in results['controlled'].values()) else 'fail',
                  replay=results)


def verify_capture(originals, row, case_id, directory, target, launcher):
    from m3_native_matrix import (case_capture_paths, case_file, check_command, check_invocation,
                                  observed_leader_running_time, owned_directory, preflight_case_cleanup,
                                  preflight_complete_capture)

    local = originals.path(str(directory))
    here = directory / 'cases' / case_id
    capture = here.with_name(case_id + '-capture')
    work = owned_directory(originals, directory, local, here)
    raw = owned_directory(originals, directory, local, capture)
    require({child.name for child in work.iterdir()} == {CWD_ANCHOR}
            and {child.name for child in raw.iterdir()} == {path.name for path in case_capture_paths(here, target)},
            'Unexpected controlled CJS work or raw capture inventory')
    case_file(originals, row['anchor'], here / CWD_ANCHOR, work / CWD_ANCHOR, limit=0, single_link=True)
    originals.file(row['anchor'])
    command = row['command']
    require(command['argv'] == case_argv(launcher, row) and public_c.record_path(command['cwd']) == here
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == OUTPUT_LIMIT
            and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['pid']) is int and command['pid'] > 0
            and command['product_cleanup_claimed'] is False, 'Controlled CJS invocation, bounds or exit differs')
    public_c.verify_interval(command)
    require(0 < command['leader_observation']['exited_by_seconds']
            and observed_leader_running_time(command) <= TIMEOUT, 'Controlled CJS case exceeded its watchdog')
    require(command['logs'].keys() == {'stdout', 'stderr'}, 'Unexpected controlled CJS stream inventory')
    preflight_complete_capture(command)
    streams = {'stdin': command['stdin'], **command['logs']}
    for stream, filename in STREAMS.items():
        case_file(originals, streams[stream], capture / filename, raw / filename,
                  limit=len(SUCCESS[case_id]) if stream == 'stdout' else 0, single_link=True)
    preflight_case_cleanup(originals, command, target, capture, raw, single_link=True)
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, str(here))
    require(originals.file(streams['stdout']).read_bytes() == SUCCESS[case_id],
            'Controlled CJS public assertion marker differs')
    return streams


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS, same_actual_leaf

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False and lane['host']['measurement'] == public_c.HOST_MEASUREMENT,
            'Select the native controlled CJS lane')
    public_c.verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane['lineage']), originals.file(handoff_ref)),
            'Controlled CJS run refers to a different supply receipt')
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    require((lane['ci'] is None) == (producer['ci'] is None), 'Controlled CJS CI provenance differs')
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'Controlled CJS run used a different workflow supply')
    directory, native_build, launcher = public_c.native_launcher(originals, lane, handoff, target)
    rows = lane['cases']
    require(isinstance(rows, dict) and rows.keys() <= CASES.keys(), 'Unexpected controlled CJS case inventory')
    outcomes = {}
    for case_id, (name, entry, kind) in CASES.items():
        outcome = outcomes[case_id] = dict(kind=kind, status='not_run')
        if case_id not in rows:
            continue
        try:
            row = rows[case_id]
            require(row['kind'] == kind, 'Controlled CJS case evidence kind differs')
            require(public_c.selected_file(originals, row['artifact'], native_build / public_c.ARTIFACTS / (name + '.com'))
                    == artifacts[name], 'Controlled CJS case did not use its audited image')
            for field, member in (('fixture', f'{FIXTURES}/{entry}'), ('companion', f'{FIXTURES}/{CHILD}')):
                require(public_c.selected_file(originals, row[field], native_build / 'inputs' / member) == fixtures[member],
                        f'Controlled CJS case did not use its sealed {field}')
            outcome.update(status='pass', raw=verify_capture(originals, row, case_id, directory, target, launcher))
            if case_id == UNCERTAIN_CLOSE:
                outcome.update(native_cleanup_complete=False, unknown_ownership_retained=True,
                               core_lifecycle='CLOSED', close_code='QAPLET_IO_ERROR',
                               quiesce_code='QAPLET_IO_ERROR', destroy_code='QAPLET_BUSY')
            else:
                outcome.update(native_cleanup_complete=True, first_cause='QAPLET_MEMORY_LIMIT', core_lifecycle='FAILED')
        except CASE_REPLAY_ERRORS as error:
            outcome.update(status='fail', reason=str(error))
    return {'controlled': outcomes}
