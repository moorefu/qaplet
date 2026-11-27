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
    for name in ("qaplet-node-execution-config", "qaplet-node-execution-deadline"):
        here = work / name
        (here / "tmp").mkdir(parents=True)
        source = sdk / (name.replace("qaplet-", "host-", 1) + ".c")
        archive = sdk / "lib/libqaplet.a"
        headers = sdk / "include"
        report.setdefault("node_execution_consumers", []).append({
            "source": identity(source), "header": identity(headers / "qaplet.h"),
            "archive": identity(archive), "private_headers": False,
        })
        environment = dict(os.environ, TMPDIR=str(here / "tmp"), SOURCE_DATE_EPOCH="0", LC_ALL="C", TZ="UTC",
                           BUILDLOG=str(output / (name + ".build-commands.log")))
        obj = here / "host.o"
        target = here / (name + ".com")
        run(report, directory, name + "-compile",
            [tree / "bin/cosmocc", "-Os", "-D_GNU_SOURCE", "-I" + str(headers), "-c", source, "-o", obj],
            args.compile_timeout, here, environment)
        link_portable(args, report, directory, tree, helpers, name, [obj, archive], target, here, environment)
        publish_ape(here, output, name, helpers,
                    ape_helpers.source_cache(args.helper_source_cache.resolve(), consumption_purpose("build", args.controlled_probe)))
        report["artifacts"].append(audit(args, report, directory, tree, name, output))


def run_supplied(args, report, directory, output, loader):
    regular_case(report, directory, "18-c-execution-config",
                 [*loader, output / "qaplet-node-execution-config.com"], "execution config public C: pass\n", args.timeout)
    binary = output / "qaplet-node-execution-deadline.com"
    for mode, fixture in (("wait", "pending.mjs"), ("dwell", "settled.cjs")):
        source = output / "node-execution" / fixture
        regular_case(report, directory, "18-c-total-" + mode,
                     [*loader, binary, mode, source], "application elapsed deadline: pass\n", args.timeout)
        report["cases"][-1].update(artifact=identity(binary), fixture=identity(source))
