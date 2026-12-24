#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run and replay the sealed SDK's aggregate public C Buffer consumer."""
from functools import partial
from pathlib import Path

import m3_checkpoint_c as public_c
from module_format import STREAMS, compile_consumer
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'buffer-c'
HOST = 'qaplet-node-buffer'
FIXTURES = 'sdk/node-buffer'
EXECUTION = 'backing'
ENTRY = f'{FIXTURES}/{EXECUTION}.mjs'
CASE_IDS = ('09-buffer-public-c', '10-numeric-public-c')
REVIEWED_HOST_SHA256 = '17480b351f7fdcd4f97a102fd7e85ea2a1432c72a35c4d80d0e78d1f1afb9800'
# The host uses backing.mjs as its entry and opens these five siblings itself.
REVIEWED_FIXTURES = {
    'backing.mjs': '5f225d3a406c589022128f9aaefdcfc70d7165457c07d88aee3f891cb7b6f06b',
    'stop.mjs': '3379b0bab46ae300db4158d72d15ac3995f3c15ca6c16690c42f0bc0d8fd101c',
    'heap.mjs': 'aea8eb2b6cb0c3304ca8df4ba69165d7fed1aeaf116cf11d9c33d00f86ca3a11',
    'metadata-budget.mjs': '801bda946bfb9242a421a7a5b532d397a7fde1a46b281745ce4b8df6cc3da4f9',
    'stop-coercion.mjs': 'ba6b7061cffa71f9733edc055a7f98eefa5d9100cab38c4f931db085594bc5c2',
    'numeric-stop-coercion.mjs': '7e3a969d45724f92d86ec2f66315dd460a7a27ca39d06fd5855ce807d65b2be4',
}
SPEC = public_c.PackageBuild(SCOPE, FIXTURES, tuple(REVIEWED_FIXTURES),
                            {HOST: ('host-node-buffer.c', 'sdk_node_buffer.c', ())}, 'buffer_consumers')
SUCCESS = (b'Buffer public C: physical backing, aliases, transfer, resize, shared growth, '
           b'reusable precheck, permanent heap failure, stop and CLOSED retirement: pass\n')


def reviewed_sources():
    public_c.require(identity(ROOT / 'tests/native/sdk_node_buffer.c')['sha256'] == REVIEWED_HOST_SHA256,
                     'Buffer C host changed since the aggregate assertions were reviewed')
    for name, expected in REVIEWED_FIXTURES.items():
        public_c.require(identity(ROOT / 'tests/fixtures/node-buffer' / name)['sha256'] == expected,
                         f'Buffer C fixture changed since its assertions were reviewed: {name}')


def build(args, producer, handoff_ref, handoff):
    reviewed_sources()
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    reviewed_sources()
    supply = public_c.record_path(handoff['supplier']['path']).parent.parent
    public_c.selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    public_c.selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = public_c.HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={},
                  host_logs=public_c.host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    artifact, fixture = artifacts[HOST], fixtures[ENTRY]
    if loader:
        artifact.chmod(artifact.stat().st_mode | 0o111)
    cases = output / 'cases'
    cases.mkdir()
    report['cases'][EXECUTION] = public_c.capture_case(cases, EXECUTION, public_c.ORDINARY, artifact, fixture,
                                                       [*loader, artifact, fixture], SUCCESS.decode())
    results = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(status='pass' if all(row['status'] == 'pass' for row in results['ordinary'].values()) else 'fail',
                  replay=results)
    if report['status'] == 'fail':
        report['reason'] = 'The aggregate public Buffer C execution failed raw evidence replay'


def preflight_captures(originals, row, directory):
    from m3_native_matrix import distinct_file_ids, same_actual_leaf

    public_c.require(set(row['raw']) == set(STREAMS), 'Incomplete public Buffer C capture inventory')
    local = originals.path(str(directory.parent.parent)) / directory.parent.name / directory.name
    public_c.require(same_actual_leaf(originals.path(str(directory)), local),
                     'Buffer C capture directory was redirected')
    paths = []
    for stream, filename in STREAMS.items():
        ref = row['raw'][stream]
        expected = directory / filename
        public_c.require(public_c.record_path(ref['path']) == expected, 'Buffer C raw stream path differs')
        path, info = public_c.bound_leaf(originals, ref['path'], expected)
        public_c.require(same_actual_leaf(path, local / filename), 'Buffer C raw stream was redirected')
        length = len(SUCCESS) if stream == 'stdout' else 0
        public_c.require(public_c.fingerprint(ref)['size_bytes'] == info.st_size == length,
                         'Buffer C raw stream length differs from the complete retirement receipt')
        paths.append(path)
    distinct_file_ids(paths)


def replay(originals, lane, handoff_ref, handoff, target):
    require = public_c.require
    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native public Buffer C lane')
    public_c.verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'Buffer C native run used a different workflow supply')
    directory, native_build, launcher = public_c.native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= {EXECUTION}, 'Unknown public Buffer C execution')
    outcome = {'kind': public_c.ORDINARY, 'status': 'not_run'}
    if EXECUTION in cases:
        row = cases[EXECUTION]
        try:
            require(set(fixtures) == {f'{FIXTURES}/{name}' for name in REVIEWED_FIXTURES},
                    'The public Buffer C execution requires all reviewed sibling fixtures')
            artifact = public_c.selected_file(originals, row['artifact'],
                                              native_build / public_c.ARTIFACTS / (HOST + '.com'))
            fixture = public_c.selected_file(originals, row['fixture'], native_build / 'inputs' / ENTRY)
            require(artifact == artifacts[HOST] and fixture == fixtures[ENTRY],
                    'Buffer C execution used a different audited image or sealed entry')
            argv = [*launcher, row['artifact']['path'], row['fixture']['path']]
            case_directory = directory / 'cases' / EXECUTION
            preflight_captures(originals, row, case_directory)
            captures = public_c.case_captures(originals, row, public_c.ORDINARY, case_directory, argv, set())
            require(captures['stdout'] == SUCCESS, 'Buffer C stdout differs from the complete retirement receipt')
            outcome.update(status='pass', raw=row['raw'])
        except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            outcome.update(status='fail', reason=str(error))
            if isinstance(row, dict):
                outcome['raw'] = row.get('raw', {})
                if isinstance(row.get('reason'), str):
                    outcome['reported_reason'] = row['reason']
    # Both case IDs name assertions in this one run, including numeric work at
    # full quota, recovery from numeric bounds refusal, and stop during coercion.
    return {'ordinary': {case_id: dict(outcome) for case_id in CASE_IDS}}
