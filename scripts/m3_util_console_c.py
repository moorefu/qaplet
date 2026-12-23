#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run and replay sealed public util and console cases on native targets."""
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, PackageBuild, fingerprint,
                             host_logs, native_launcher, record_path, require, selected_file, verify_interval,
                             verify_receipt_lineage)
from module_format import OUTPUT_LIMIT, STREAMS, compile_consumer
from node_buffer_acceptance import node_environment
from node_oracle import observe
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'util-console-c'
FIXTURES = 'sdk/node-util'
UTIL = 'qaplet-node-util'
HELD = 'qaplet-node-console-held'
ALLOCATOR = 'qaplet-node-util-allocator'
CLI = 'sdk/artifacts/qaplet.com'
TEXT_BYTES = 1 << 20
SPEC = PackageBuild(
    SCOPE, FIXTURES, ('budget.mjs', 'diagnostic.mjs', 'defaults.mjs', 'held.mjs', 'allocator.mjs'),
    {UTIL: ('host-node-util.c', 'sdk_node_util.c', ()),
     HELD: ('host-node-stdio-faults.c', 'sdk_node_stdio_faults.c', ('write', 'WriteFile')),
     ALLOCATOR: ('node-checkpoint-faults.c', 'sdk_node_checkpoints_faults.c', ('malloc', 'calloc'))},
    'node_util_consumers',
)
REVIEWED_INPUTS = {
    'tests/native/sdk_node_util.c': '218731ca8a66c0daa67448dcd8d33b3ef9171af6b694a0358d25107d89910f35',
    'tests/native/sdk_node_stdio_faults.c': 'adc50774fcb90d9ebc68119090c1d45f636a61271b70a7bc0b62ef536468d699',
    'tests/native/sdk_node_checkpoints_faults.c': '9ada79aa64d8ec09366244370b8e22533abdc103d21c47e27de05adc9671055b',
    'tests/fixtures/node-util/budget.mjs': '4bc787d19c75edd848aca1d4a45748ed3e97bb02ba631950404935e8200d4b70',
    'tests/fixtures/node-util/diagnostic.mjs': 'c193a899b3ba4948c52e448902bba14551b981b60707b484ab1b435bae454096',
    'tests/fixtures/node-util/defaults.mjs': '27f58ccfbf5e0b00f883d7d34a2f8a068898a2b55b60d88f5190a720de53e1ae',
    'tests/fixtures/node-util/held.mjs': '86367d7d864e6f23e90c0f1bd9f8a20d596298cabf1619e94e4010481e3782d1',
    'tests/fixtures/node-util/allocator.mjs': '355ca3dfe9f5efa3b1cce9612e2e9e85babbf6afb7e0f1de01d6fa549484553f',
}


@dataclass(frozen=True)
class Case:
    member: str
    host: str
    arguments: tuple[str, ...]
    stdout: bytes = b''
    stderr: bytes = b''
    kind: str = ORDINARY
    output_limit: int = OUTPUT_LIMIT

    def argv(self, launcher, artifact, fixture):
        return [*launcher, artifact, *self.arguments, fixture]


CASES = {
    '31-util-budget': Case('budget.mjs', UTIL, ('budget',), b'ok\n', b'other?\n'),
    '31-util-diagnostic': Case('diagnostic.mjs', UTIL, ('diagnostic',)),
    '31-util-defaults': Case('defaults.mjs', CLI, ('run', '--compat=node'),
                            b'\xc3\xa9' * (TEXT_BYTES // 2 - 1) + b'.\n',
                            b'default text budget verified\n', output_limit=TEXT_BYTES + OUTPUT_LIMIT),
    '31-console-held-stop': Case('held.mjs', HELD, ('stop',), b'held native output\n', kind=public_c.HELD),
    '31-console-held-close': Case('held.mjs', HELD, ('close',), b'held native output\n', kind=public_c.HELD),
    '31-util-allocator': Case('allocator.mjs', ALLOCATOR, ('engine',),
                             b'checkpoint controlled allocation first cause; observed NULL: pass\n',
                             kind=public_c.ALLOCATION),
}
HELD_CASES = ('31-console-held-stop', '31-console-held-close')


def reviewed_inputs():
    for path, expected in REVIEWED_INPUTS.items():
        require(identity(ROOT / path)['sha256'] == expected, f'Util/console reviewed input changed: {path}')


def build(args, producer, handoff_ref, handoff):
    reviewed_inputs()
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    reviewed_inputs()
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    producer, artifacts, fixtures = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)
    cli, = [row for row in producer['artifacts'] if row['name'] == 'qaplet']
    member, = [row for row in producer['package']['members'] if row['file'] == 'qaplet.com']
    supplied, = handoff['primary_artifacts']
    require(cli['audit']['status'] == 'pass' and fingerprint(supplied) == fingerprint(cli) == fingerprint(member),
            'Util defaults requires the audited CLI from the sealed SDK')
    artifacts[CLI] = selected_file(originals, supplied, supply / CLI)
    return producer, artifacts, fixtures


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    if loader:
        for artifact in artifacts.values():
            artifact.chmod(artifact.stat().st_mode | 0o111)
    environment = node_environment()
    case_root = output / 'cases'
    case_root.mkdir()
    for name, case in CASES.items():
        artifact = identity(artifacts[case.host])
        fixture = fixtures[f'{FIXTURES}/{case.member}']
        observed = observe(case.argv(loader, artifact['path'], '{fixture}'), fixture, {'stdio': 'regular-files'},
                           case_root / name, TIMEOUT, environment, case.output_limit)
        report['cases'][name] = dict(kind=case.kind, artifact=artifact, sealed_fixture=identity(fixture),
                                     fixture=observed['fixture'], fixture_after=observed['fixture_after'],
                                     command=observed['command'])
    outcomes = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(status='pass' if all(item['status'] == 'pass' for item in outcomes['contracts'].values()) else 'fail',
                  replay=outcomes)


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS, case_capture_paths, case_file_ids, case_preflights, same_actual_leaf

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native util/console lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane['lineage']), originals.file(handoff_ref)),
            'Util/console lane refers to a different supply receipt')
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    require((lane['ci'] is None) == (producer['ci'] is None),
            'Util/console build and lane must have matching CI provenance')
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'Util/console lane used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= CASES.keys(), 'Unexpected util/console case inventory')
    local = originals.path(str(directory))

    def inventory(name):
        cwd = directory / 'cases' / name
        paths = [*case_capture_paths(cwd, target), cwd / CASES[name].member]
        return case_file_ids(originals, directory, local, paths)

    def check(name):
        if name in cases:
            return preflight_case(originals, cases[name], name, CASES[name], directory, local, launcher, target)

    prepared, errors = case_preflights(CASES, inventory, check)
    ordinary, controlled = {}, {}
    for name, case in CASES.items():
        group = ordinary if case.kind == ORDINARY else controlled
        outcome = group[name] = dict(kind=case.kind, status='not_run')
        if name not in cases:
            continue
        if name in errors:
            outcome.update(status='fail', reason=errors[name])
            continue
        try:
            row = cases[name]
            require(row['kind'] == case.kind, 'Util/console evidence scope differs from the fixed case')
            artifact_path = (native_build.parent / CLI if case.host == CLI
                             else native_build / ARTIFACTS / (case.host + '.com'))
            member = f'{FIXTURES}/{case.member}'
            artifact = selected_file(originals, row['artifact'], artifact_path)
            fixture = selected_file(originals, row['sealed_fixture'], native_build / 'inputs' / member)
            require(same_actual_leaf(artifact, artifacts[case.host]) and same_actual_leaf(fixture, fixtures[member]),
                    'Util/console case used a different audited executable or sealed fixture')
            raw = verify_case(originals, row, case, target, *prepared[name])
            outcome.update(status='pass', raw=raw)
        except CASE_REPLAY_ERRORS as error:
            outcome.update(status='fail', reason=str(error))
    return {'ordinary': ordinary, 'controlled': controlled, 'contracts': contract_results(ordinary, controlled)}


def contract_results(ordinary, controlled):
    modes = {key: controlled[key] for key in HELD_CASES}
    statuses = {item['status'] for item in modes.values()}
    status = 'fail' if 'fail' in statuses else 'not_run' if 'not_run' in statuses else 'pass'
    return {**ordinary, '31-util-allocator': controlled['31-util-allocator'],
            '31-console-held': dict(kind=public_c.HELD, status=status, modes=modes)}


def preflight_case(originals, row, name, case, directory, local, launcher, target):
    from m3_native_matrix import case_file, owned_directory, preflight_case_cleanup, preflight_complete_capture

    cwd = directory / 'cases' / name
    capture = cwd.with_name(name + '-capture')
    local_cwd = owned_directory(originals, directory, local, cwd)
    local_capture = owned_directory(originals, directory, local, capture)
    fixture_ref = row['fixture']
    require(fixture_ref == row['fixture_after'] and fingerprint(fixture_ref) == fingerprint(row['sealed_fixture']),
            'Util/console invoked fixture differs from the unchanged sealed bytes')
    case_file(originals, fixture_ref, cwd / case.member, local_cwd / case.member,
              limit=(ROOT / 'tests/fixtures/node-util' / case.member).stat().st_size)
    command = row['command']
    require(command['argv'] == case.argv(launcher, row['artifact']['path'], fixture_ref['path'])
            and record_path(command['cwd']) == cwd
            and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == case.output_limit
            and type(command['pid']) is int and command['pid'] > 0,
            'Util/console actual invocation, timeout, capture budget or exit differs')
    verify_interval(command)
    require(set(command['logs']) == {'stdout', 'stderr'}, 'Util/console raw stream inventory differs')
    preflight_complete_capture(command)
    raw = {'stdin': command['stdin'], **command['logs']}
    expected = {'stdin': b'', 'stdout': case.stdout, 'stderr': case.stderr}
    paths = {}
    for stream, filename in STREAMS.items():
        ref, subject = raw[stream], capture / filename
        require(record_path(ref['path']) == subject and (stream == 'stdin' or command[stream + '_log'] == ref['path']),
                'Util/console raw stream path differs')
        path = case_file(originals, ref, subject, local_capture / filename, limit=len(expected[stream]))
        require(ref['size_bytes'] == len(expected[stream]), 'Util/console raw capture byte length differs')
        paths[stream] = path
    preflight_case_cleanup(originals, command, target, capture, local_capture)
    return cwd, raw, paths


def verify_case(originals, row, case, target, cwd, raw, paths):
    from m3_native_matrix import check_command, check_invocation

    originals.file(row['fixture'])
    command = row['command']
    expected = {'stdin': b'', 'stdout': case.stdout, 'stderr': case.stderr}
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, str(cwd))
    require(all(paths[stream].read_bytes() == data for stream, data in expected.items()),
            'Util/console raw output differs from the reviewed contract')
    return raw
