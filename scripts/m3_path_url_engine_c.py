#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay Path/URL heap pressure and the separately wrapped engine GC probe."""
from functools import partial

import m3_checkpoint_c as public_c
import m3_path_url_c as path_url


SCOPE = 'path-url-engine-c'
GC_HOST = path_url.HOST + '-gc'
PRESSURE = 'controlled-engine-pressure'
GC = 'controlled-engine-gc'
MODES = {
    '08-c-precheck-heap': ('precheck-heap', 'host-precheck-heap.mjs', path_url.HOST, PRESSURE, 12 * 1024 * 1024),
    '08-c-heap': ('heap', 'host-heap.mjs', path_url.HOST, PRESSURE, 12 * 1024 * 1024),
    '08-c-gc': ('gc', 'host-gc.mjs', GC_HOST, GC, 64 * 1024 * 1024),
}
SPEC = public_c.PackageBuild(
    SCOPE, path_url.FIXTURES, tuple(mode[1] for mode in MODES.values()),
    {**path_url.SPEC.hosts,
     GC_HOST: (path_url.SOURCE, 'sdk_node_path_url.c', ('JS_NewRuntime2', 'JS_FreeRuntime'))},
    'path_url_engine_consumers', compile_defines={GC_HOST: ('-DURL_GC_PROBE',)},
    extra_sources={GC_HOST: (('host-node-path-url-gc.c', 'sdk_node_path_url_gc.c'),)},
)


def build(args, producer, handoff_ref, handoff):
    compile_consumers = partial(path_url.compile_consumer, spec=SPEC)
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, compile_consumers)


def verify_build(originals, build_ref, handoff_ref, handoff):
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)


def replay(originals, lane, handoff_ref, handoff, target):
    return path_url.replay(originals, lane, handoff_ref, handoff, target, spec=SPEC, modes=MODES,
                           verify=verify_build, group='controlled')


def run(output, supply, loader, report, handoff, originals):
    path_url.run(output, supply, loader, report, handoff, originals, spec=SPEC, modes=MODES,
                 verify=verify_build, group='controlled')
