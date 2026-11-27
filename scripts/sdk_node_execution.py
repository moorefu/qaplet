#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and run the sealed-package public Node execution consumers."""
import os
import shutil

from build_ape import audit, identity, publish_ape, run
from input_lock import consumption_purpose
from sdk_link import link_portable
from sdk_node_format import regular_case
import ape_helpers


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    shutil.copytree(sdk / "node-execution", output / "node-execution")
    consumers = {
        "qaplet-node-execution-config": (),
        "qaplet-node-execution-deadline": (),
        "qaplet-node-execution-active": (),
        "qaplet-node-execution-probes": ("clock_gettime", "JS_ExecutePendingJob", "poll", "malloc", "send"),
    }
    for name, wraps in consumers.items():
        here = work / name
        (here / "tmp").mkdir(parents=True)
        source = sdk / (name.replace("qaplet-", "host-", 1) + ".c")
        archive = sdk / "lib/libqaplet.a"
        headers = sdk / "include"
        report.setdefault("node_execution_consumers", []).append({
            "source": identity(source), "header": identity(headers / "qaplet.h"),
            "archive": identity(archive), "private_headers": False, "wrapped_symbols": wraps,
        })
        environment = dict(os.environ, TMPDIR=str(here / "tmp"), SOURCE_DATE_EPOCH="0", LC_ALL="C", TZ="UTC",
                           BUILDLOG=str(output / (name + ".build-commands.log")))
        obj = here / "host.o"
        target = here / (name + ".com")
        run(report, directory, name + "-compile",
            [tree / "bin/cosmocc", "-Os", "-D_GNU_SOURCE", "-I" + str(headers), "-c", source, "-o", obj],
            args.compile_timeout, here, environment)
        libraries = (*("-Wl,--wrap=" + symbol for symbol in wraps), "-lm", "-lpthread")
        link_portable(args, report, directory, tree, helpers, name, [obj, archive], target, here, environment,
                      libraries=libraries)
        publish_ape(here, output, name, helpers,
                    ape_helpers.source_cache(args.helper_source_cache.resolve(), consumption_purpose("build", args.controlled_probe)))
        report["artifacts"].append(audit(args, report, directory, tree, name, output))


def run_supplied(args, report, directory, output, loader):
    regular_case(report, directory, "18-c-execution-config",
                 [*loader, output / "qaplet-node-execution-config.com"], "execution config public C: pass\n", args.timeout)
    binary = output / "qaplet-node-execution-deadline.com"
    fixtures = output / "node-execution"
    for mode, fixture in (("wait", "pending.mjs"), ("dwell", "settled.cjs"), ("stop-first", "pending.mjs")):
        source = fixtures / fixture
        regular_case(report, directory, "18-c-total-" + mode,
                     [*loader, binary, mode, source], "application elapsed deadline: pass\n", args.timeout)
        report["cases"][-1].update(artifact=identity(binary), fixture=identity(source))

    binary = output / "qaplet-node-execution-active.com"
    active_cases = (
        ("root", "active-root.mjs", "root-ledger"),
        ("checkpoint", "active-callback.mjs", "callback-ledger"),
        ("callbacks", "independent-callback.mjs", "separate-ledgers"),
        ("effective-limits", "effective-limits.mjs", "effective-limits"),
        ("long-host-dwell", "long-host-dwell.mjs", "long-host-dwell"),
        ("dispatch", "infinite-jobs.cjs", "infinite-jobs"),
        ("dispatch", "infinite-ticks.cjs", "infinite-ticks"),
        ("shared-dispatch", "shared-dispatch.mjs", "shared-dispatch"),
        ("owner-js", "owner-js.cjs", "owner-js"),
        ("held-deadline", "pending.mjs", "held-deadline"),
    )
    for mode, fixture, case in active_cases:
        source = fixtures / fixture
        timeout = max(args.timeout, 45) if mode == "long-host-dwell" else args.timeout
        regular_case(report, directory, "18-c-" + case, [*loader, binary, mode, source],
                     "active execution: pass\n", timeout)
        report["cases"][-1].update(artifact=identity(binary), fixture=identity(source))
    for mode in ("legacy-m1", "legacy-m2"):
        regular_case(report, directory, "18-c-" + mode, [*loader, binary, mode],
                     "legacy absolute deadline: pass\n", max(args.timeout, 45))
        report["cases"][-1].update(artifact=identity(binary))

    binary = output / "qaplet-node-execution-probes.com"
    probes = (
        ("reference", "gc-job.mjs"),
        ("gc", "gc-job.mjs"),
        ("clock", "gc-job.mjs"),
        ("creation-clock", None),
        ("performance-reference", "performance-clock.mjs"),
        ("performance-clock", "performance-clock.mjs"),
        ("stop-before-clock", "pending.mjs"),
        ("stop-before-allocation", "allocation-order.mjs"),
        ("allocation-before-stop", "allocation-order.mjs"),
        ("control-before-allocation", "allocation-order.mjs"),
        ("allocation-before-control", "allocation-order.mjs"),
    )
    for mode, fixture in probes:
        command = [*loader, binary, mode]
        if fixture:
            source = fixtures / fixture
            command.append(source)
        regular_case(report, directory, "18-c-probe-" + mode, command,
                     "controlled execution probe: pass\n", args.timeout, controlled=True)
        result = report["cases"][-1]
        result.update(artifact=identity(binary), controlled_engine_gc=mode == "gc",
                      controlled_clock_failure=mode in ("clock", "creation-clock", "performance-clock", "stop-before-clock"),
                      controlled_allocation_failure=fixture == "allocation-order.mjs",
                      controlled_wake_failure=mode in ("control-before-allocation", "allocation-before-control"))
        if fixture:
            result["fixture"] = identity(source)
