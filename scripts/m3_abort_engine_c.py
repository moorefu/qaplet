#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay actual Abort engine-heap failure and separately wrapped GC liveness."""
from functools import partial

import m3_abort_c as abort
import m3_checkpoint_c as public_c


SCOPE = 'abort-engine-c'
GC_HOST = abort.HOST + '-gc'
MEMORY = '06-real-engine-memory-first-cause'
RETENTION = '06-controlled-engine-retention'
CASES = {
    MEMORY: (abort.HOST, 'failed-host.mjs', ('failed',), 'controlled-engine-memory'),
    RETENTION: (GC_HOST, 'retention-probe.mjs', ('retention',), 'controlled-engine-gc'),
}
SPEC = public_c.PackageBuild(
    SCOPE, abort.FIXTURES, tuple(fixture for _, fixture, _, _ in CASES.values()),
    {abort.HOST: abort.SPEC.hosts[abort.HOST],
     GC_HOST: (abort.SOURCE, 'sdk_node_abort.c', ('JS_ExecutePendingJob',))},
    'abort_engine_consumers',
    extra_sources={GC_HOST: (('host-node-abort-gc.c', 'sdk_node_abort_gc.c'),)},
)


def build(args, producer, handoff_ref, handoff):
    compile_consumers = partial(abort.compile_consumer, spec=SPEC)
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, compile_consumers)


def verify_build(originals, build_ref, handoff_ref, handoff):
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)


def replay(originals, lane, handoff_ref, handoff, target):
    return abort.replay(originals, lane, handoff_ref, handoff, target,
                        spec=SPEC, cases_by_id=CASES, verify=verify_build)


def run(output, supply, loader, report, handoff, originals):
    abort.run(output, supply, loader, report, handoff, originals,
              spec=SPEC, cases=CASES, verify=verify_build, replay_cases=replay)
