# SPDX-License-Identifier: MIT
"""Audit and replay the public C Duplex and composition budget contracts."""
from functools import partial

import m3_checkpoint_c as public_c
import m3_stream_c
from m3_checkpoint_c import record_path, require, selected_file
from public_c_execution import case_inventory, read_lane
from module_format import compile_consumer
import sdk_node_duplex
from workflow_support import identity


SCOPE = 'stream-budget-c'
ANCHOR = 'case-cwd.txt'
DUPLEX = '24-duplex-budget'
COMPOSITION = '25-stream-composition-budget'
CASES = {
    DUPLEX: ('duplex', tuple(f'node-duplex/{name}' for name in sdk_node_duplex.FIXTURES),
             sdk_node_duplex.EXPECTED),
    COMPOSITION: ('composition', ('node-oracle/stream-composition-budget.mjs',
                                  'node-oracle/stream-composition-held.mjs'),
                  b'Stream composition admission and retirement: pass\n'),
}
CONTRACTS = {case: (case,) for case in CASES}
REVIEWED = {
    'sdk/host-node-duplex.c': '46be8a3338575abd89f2ebdc2aabc76cf9c1c3cf2321c0386d328fe41439e949',
    'sdk/node-duplex/budget.mjs': '6d8f226865b54d6bd40746f3b4252c43ef60d509e551206eea878da60dfb3c90',
    'sdk/node-duplex/stop.mjs': 'a3219bd9f0e3d2784738ddddf2cfd22b1d89d424e7c0e88fb86bb2f5ec507648',
}
# The composition example predates this lane and is distributed separately from the SDK ZIP.
STANDALONE = {
    'sdk/host-node-composition.c': 'c00c050e5827eaf80d1a873895736dae9d7d3f152ad8aa5045af25015eb53239',
    'sdk/node-oracle/stream-composition-budget.mjs': 'f34b80aa3f6594b5e422751658629b1df8a8248be730ec80f0e86dff8a6a0df2',
    'sdk/node-oracle/stream-composition-held.mjs': 'f29781da321cc65271fda29c04e945052f9cc3c49e2b4e43272cb07058aa6d5a',
}
SPEC = public_c.PackageBuild(
    SCOPE, 'sdk', tuple(name for _, names, _ in CASES.values() for name in names),
    {f'qaplet-node-{kind}': (f'host-node-{kind}.c', f'sdk_node_{kind}.c', ())
     for kind, _, _ in CASES.values()},
    'stream_budget_consumers', reviewed_inputs=STANDALONE,
)


def review_duplex():
    sources = SPEC.input_sources()
    for name, digest in REVIEWED.items():
        require(identity(public_c.ROOT / sources[name])['sha256'] == digest,
                f'Duplex assertion input changed since review: {sources[name]}')


def build(args, producer, handoff_ref, handoff):
    review_duplex()
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    review_duplex()
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC,
                                 driver='scripts/sdk_node_duplex.py')


def preflight_lane(originals, receipt, target):
    path = record_path(receipt['path'])
    require(path.name == 'lane.json' and '..' not in path.parts, 'Select the original Stream budget lane.json')
    return case_inventory(originals, path.parent, target, case_names=CASES, anchor=ANCHOR)


def run(output, supply, loader, report, lineage, originals):
    m3_stream_c.run_cases(output, supply, loader, report, lineage, originals, SPEC, CASES, verify_build, replay,
                          anchor=ANCHOR)


def replay(originals, lane, handoff_ref, handoff, target, capture_preflight=None):
    if capture_preflight is None:
        capture_preflight = case_inventory(originals, record_path(lane['evidence_directory']), target,
                                           case_names=CASES, anchor=ANCHOR)
    return m3_stream_c.replay_cases(originals, lane, handoff_ref, handoff, target, SCOPE, CASES, verify_build,
                                    preflight=capture_preflight, anchor=ANCHOR)
