# SPDX-License-Identifier: MIT
"""Bound and replay the empty blocking POSIX pipe inherited-spawn refusal."""
import argparse
import os
from pathlib import Path
import shutil
import sys

import node_oracle
from node_child_process_acceptance import run_inherit_pipe
from workflow_support import identity


CASE = "36-spawn-inherit-pipe-lease"
TARGETS = ("linux-x64", "linux-arm64", "darwin-x64", "darwin-arm64")
SOURCE = "tests/fixtures/node-oracle/child-process-inherit-pipe.mjs"
DRIVER = "scripts/node_child_process_acceptance.py"
OBSERVER = "scripts/m3_inherit_pipe.py"
STDIO = {"stdio": "regular-files"}
TIMEOUT = 15
LIMIT = 4096
REFUSAL = b"spawn inherit: unsafe pipe refused\n"
# F_GETFL returns native open flags. The replay host can be a different OS.
NONBLOCK = {"linux": 0x800, "darwin": 0x4}


def product_argv(product, loader, child, fixture):
    return [*product, fixture, "--", loader, child, "--m2-process-child", "--pipe", "unused"]


def observer_argv(python, observer, directory, command):
    return [python, "-B", observer, "--output", str(directory), "--", *command]


def collect(directory, product, loader, child):
    directory.mkdir()
    fixture = directory / Path(SOURCE).name
    shutil.copyfile(node_oracle.ROOT / SOURCE, fixture)
    python = str(Path(sys.executable).resolve())
    observer = identity(node_oracle.ROOT / OBSERVER)
    argv = product_argv(product, loader, child, str(fixture))
    launch = observer_argv(python, observer["path"], directory, argv)
    command = node_oracle.supervised(launch, directory, TIMEOUT, dict(os.environ),
                                    LIMIT, STDIO["stdio"])
    report = directory / "report.json"
    return {"python": python, "observer": observer, "fixture": identity(fixture), "command": command,
            "report": identity(report) if report.is_file() else None}


def replay(originals, supplement, directory, target, checkout, frozen_files, product, loader, child, neighbors):
    from m3_native_matrix import (
        case_file, check_command, check_invocation, distinct_file_ids, owned_directory,
        preflight_complete_capture, preflight_regular_capture, recorded_path, require,
        same, verify_bounded_leader_exit, verify_suite_capture_uniqueness,
    )

    require(target in TARGETS and loader and child, "Inherited pipe requires the declared POSIX child route")
    root = directory.parent
    local_root = originals.path(str(root))
    local = owned_directory(originals, root, local_root, directory)
    observer = supplement["observer"]
    require(recorded_path(observer["path"]) == checkout / OBSERVER and
            same(observer, identity(node_oracle.ROOT / OBSERVER)),
            "Inherited pipe observer differs from reviewed source")
    originals.file(observer)
    for source in (SOURCE, DRIVER):
        frozen = frozen_files[source]
        require(same(frozen, identity(node_oracle.ROOT / source)), "Inherited pipe input differs from the SDK recipe")
        originals.file({**frozen, "path": str(checkout / source)})
    fixture = supplement["fixture"]
    name = Path(SOURCE).name
    fixture_path = case_file(originals, fixture, directory / name, local / name,
                             limit=frozen_files[SOURCE]["size_bytes"], single_link=True)
    require(same(fixture, frozen_files[SOURCE]), "Inherited pipe executed fixture differs from the SDK recipe")

    command = supplement["command"]
    outer = preflight_regular_capture(originals, root, local_root, directory, command, target, LIMIT)
    verify_suite_capture_uniqueness(originals, [*neighbors, command])
    require(type(command["pid"]) is int and command["pid"] > 0 and
            type(command["timeout_seconds"]) is int and command["timeout_seconds"] == TIMEOUT and
            type(command["max_output_bytes"]) is int and command["max_output_bytes"] == LIMIT and
            type(command["exit_code"]) is int and command["exit_code"] == 0,
            "Inherited pipe observer failed or used a different watchdog budget")
    argv = product_argv(product, loader, child, fixture["path"])
    require(recorded_path(supplement["python"]).is_absolute() and
            command["argv"] == observer_argv(supplement["python"], observer["path"], directory, argv),
            "Inherited pipe observer invocation differs from the audited CLI and child")
    check_command(originals, command, passed=True)
    check_invocation(originals, command, STDIO, target, directory)
    verify_bounded_leader_exit(command, "Inherited pipe observer")
    preflight_complete_capture(command)
    require(all(ref["size_bytes"] == 0 for ref in command["logs"].values()),
            "Inherited pipe observer wrote unexpected output")

    report_ref = supplement["report"]
    report_path = case_file(originals, report_ref, directory / "report.json", local / "report.json",
                            limit=LIMIT, single_link=True)
    report = originals.read(report_ref)
    driver = report["inputs"]["driver"]
    require(set(report["inputs"]) == {"driver", "fixture"} and report["inputs"]["fixture"] == fixture and
            recorded_path(driver["path"]) == checkout / DRIVER and same(driver, frozen_files[DRIVER]),
            "Inherited pipe driver or fixture differs from its observed inputs")
    originals.file(driver)
    before, after = report["stdin_flags_before"], report["stdin_flags_after"]
    nonblock = NONBLOCK[target.split("-", 1)[0]]
    require(report["id"] == CASE and report["status"] == "pass" and report["command"] == argv and
            type(report["exit_code"]) is int and report["exit_code"] == 0 and
            type(before) is int and type(after) is int and 0 <= before == after and not (before & nonblock),
            "Inherited pipe flags, exit status or invocation differ")
    outputs = {}
    for stream, expected in (("stdout", REFUSAL), ("stderr", b"")):
        filename = stream + ".raw"
        path = case_file(originals, report[stream], directory / filename, local / filename,
                         limit=len(expected), single_link=True)
        require(originals.file(report[stream]).read_bytes() == expected, "Inherited pipe raw " + stream + " differs")
        outputs[stream] = path
    distinct_file_ids([fixture_path, report_path, *outer, *outputs.values()])
    return {"status": "pass", "observation": "unsupported", "error_code": "ERR_QAPLET_UNSUPPORTED",
            "stdin_flags_before": before, "stdin_flags_after": after,
            "exit_code": report["exit_code"],
            "raw": {"report": report_ref, **{key: report[key] for key in outputs}}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not args.command or args.command[0] != "--":
        parser.error("The product command must follow --")
    fixture = args.output / Path(SOURCE).name
    return run_inherit_pipe(args.output, args.command[1:],
                            {"fixture": identity(fixture), "driver": identity(node_oracle.ROOT / DRIVER)})


if __name__ == "__main__":
    raise SystemExit(main())
