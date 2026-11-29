#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Execute the public child-process fixture with supplied native child bytes."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from node_oracle import identity


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/node-oracle"


def supplied_artifact(report, name, path):
    expected = next(item for item in report["artifacts"] if item["name"] == name)
    actual = identity(path)
    if actual["sha256"] != expected["sha256"]:
        raise ValueError(f"Supplied {name} differs from the Ubuntu build")
    return actual


def run_inherit_pipe(out, command, inputs):
    import fcntl

    read_end, write_end = os.pipe()
    with os.fdopen(read_end, "rb") as stdin, os.fdopen(write_end, "wb"):
        before = fcntl.fcntl(stdin, fcntl.F_GETFL)
        stdout_path = out / "stdout.raw"
        stderr_path = out / "stderr.raw"
        # Hold the empty pipe open throughout the run. A blocking child would
        # wait for input, while a child given Qaplet's temporary mode sees EAGAIN.
        with stdout_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
            try:
                result = subprocess.run(command, stdin=stdin, stdout=stdout, stderr=stderr, timeout=5)
                exit_code = result.returncode
            except subprocess.TimeoutExpired:
                exit_code = None
        after = fcntl.fcntl(stdin, fcntl.F_GETFL)
    passed = (exit_code == 0 and not (before & os.O_NONBLOCK) and before == after and
              stdout_path.read_bytes() == b"spawn inherit: unsafe pipe refused\n" and not stderr_path.read_bytes())
    report = {"id": "36-spawn-inherit-pipe-lease", "status": "pass" if passed else "fail",
              "inputs": inputs, "command": command,
              "exit_code": exit_code, "stdin_flags_before": before, "stdin_flags_after": after,
              "stdout": identity(stdout_path), "stderr": identity(stderr_path)}
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0 if passed else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-report", type=Path, required=True)
    parser.add_argument("--artifact-dir", type=Path, required=True)
    parser.add_argument("--loader", type=Path)
    parser.add_argument("--oracle-cache", type=Path, required=True)
    parser.add_argument("--acquisition-report", type=Path)
    parser.add_argument("--target", choices=("linux-x64", "win-x64"), required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--case", choices=("flood", "context", "stdio", "signal", "edges", "inherit-pipe", "execfile"), default="flood")
    args = parser.parse_args()
    if (args.target == "linux-x64") != bool(args.loader):
        parser.error("The Linux target requires the locked APE loader")
    if args.case == "inherit-pipe" and args.target != "linux-x64":
        parser.error("The inherited pipe lease regression requires a POSIX target")

    build_report = args.build_report.resolve()
    report = json.loads(build_report.read_text(encoding="utf-8"))
    if report["status"] != "pass" or report["sdk_recipe"]["working_tree_dirty"]:
        raise ValueError("A passing source-fixed Ubuntu supplier report is required")
    artifacts = args.artifact_dir.resolve()
    cli = artifacts / "qaplet.com"
    prefix = [str(args.loader.resolve())] if args.loader else []
    if args.target == "linux-x64":
        child = artifacts / "qaplet-host.com"
        child_source = supplied_artifact(report, "qaplet-host", child)
        child_prefix = [str(child), "--m2-process-child"]
        arguments = [*prefix, *child_prefix, "--flood", "unused"]
    else:
        child = artifacts / "sdk/process-child.exe"
        child_source = identity(child)
        expected = next(item for item in report["distribution"] if item["file"] == "sdk/process-child.exe")
        if child_source["sha256"] != expected["sha256"]:
            raise ValueError("Supplied Windows child differs from the Ubuntu build")
        arguments = [str(child), "--flood"]
        child_prefix = []
    out = args.output_dir.resolve()
    out.mkdir(parents=True)
    fixture = FIXTURES / f"child-process-{args.case}.mjs"
    if args.case == "inherit-pipe":
        command = [*prefix, str(cli), "run", "--compat=node", str(fixture), "--",
                   *prefix, *child_prefix, "--pipe", "unused"]
        return run_inherit_pipe(out, command, {"supplier": identity(build_report), "source": report["sdk_recipe"],
                                "cli": supplied_artifact(report, "qaplet", cli), "child": child_source,
                                "fixture": identity(fixture), "loader": identity(args.loader.resolve())})
    if args.case == "context":
        directory = out / "child cwd 子"
        executables = directory / "bin"
        executables.mkdir(parents=True)
        resolved_child = executables / ("qaplet-probe.exe" if args.target == "win-x64" else "qaplet-probe")
        shutil.copy2(args.loader if args.loader else child, resolved_child)
        arguments = [str(directory), resolved_child.name, *child_prefix]
        variant = "Relative PATH plus changes to instance cwd and env after spawn, explicit cwd/env and exact argv"
    else:
        resolved_child = None
        variant = "Actual native direct child with independent binary stdout and stderr"
    case = {
        "id": f"36-spawn-{args.case}",
        "api": "spawn, ChildProcess, stdout, stderr, exit, close",
        "option": variant,
        "fixture": str(fixture),
        "arguments": arguments,
        "stdio": "regular-files",
        "contract": {"exit_code": 0, "stdout": "raw", "stderr": "raw"},
    }
    suite = {"cases": [case]}
    if args.case == "stdio":
        fixture_args = [*prefix, *child_prefix, "--pipe", "unused"] if prefix else [str(child), "--pipe"]
        suite["cases"] = [
            dict(case, id="36-spawn-inherit", arguments=["inherit", *fixture_args],
                 stdin_bytes=[73, 0, 255, 78, 10], option="Actual authorized regular files"),
            dict(case, id="36-spawn-pipe", arguments=["pipe", *fixture_args],
                 option="Binary pipe stdin, both outputs and closed write end"),
        ]
    if args.case == "signal":
        case["arguments"] = [*prefix, *child_prefix, "--hang", "unused"] if prefix else [str(child), "--hang"]
        case["option"] = "Signal requested after a ready byte and confirmed by native termination"
    if args.case == "edges":
        def child_args(mode):
            return [*prefix, *child_prefix, mode, "unused"] if prefix else [str(child), mode]
        suite["cases"] = [
            dict(case, id="36-spawn-missing", arguments=["missing", str(out/"missing-executable"), "literal"],
                 option="Actual executable lookup failure, error fields and close"),
            dict(case, id="36-spawn-eof", arguments=["eof", *child_args("--eof-before-exit")],
                 option="Both output descriptors close while child still waits for stdin EOF"),
            dict(case, id="36-spawn-epipe", arguments=["broken", *child_args("--broken-input")],
                 option="Native EPIPE while a direct child remains alive without a stdin reader"),
        ]
    if args.case == "execfile":
        modes = {
            "success": ("--pipe", "Binary stdout and stderr, callback and close order"),
            "order": ("--pipe", "Prepended close listener precedes the execFile callback"),
            "missing": (None, "Actual executable lookup failure and callback error fields"),
            "abort": ("--cancel-output", "Abort while live, preserving acquired binary output"),
            "pre-data": ("--cancel-output", "Prepended data abort comes before output capture"),
            "pre-abort": ("--hang", "Already aborted signal with one callback before close"),
            "timeout": ("--hang", "Timeout with actual SIGKILL, preserving partial output"),
            "completion": ("--pipe", "Natural exit before Abort and timeout"),
            "boundary": ("--flood", "Default exact 1 MiB stdout plus independent stderr"),
            "overflow": ("--flood", "Stdout overflow and exact binary prefix"),
            "stderr": ("--exec-output", "Stderr overflow and Oracle UTF-16 slicing"),
            "unicode": ("--exec-output", "Complete Unicode output and successful callback"),
            "explicit-undefined": ("--exec-output", "Explicit undefined selects Buffer output"),
            "mutated-encoding": ("--exec-output", "Changing only stdout stream encoding produces mixed callback types"),
            "throwing-callback": ("--exec-output", "Callback exception reaches uncaughtException before later close listeners"),
            "zero": ("--exec-output", "Zero maxBuffer keeps an empty prefix"),
            "broken": ("--broken-input", "Actual broken child stdin with separate partial stdout"),
        }
        if args.target == "linux-x64":
            modes["timeout-abort"] = ("--exec-held", "Abort still reaches a live direct child after timeout sends SIGTERM")
            modes["overflow-abort"] = ("--exec-held", "Abort still reaches a live direct child after maxBuffer sends SIGTERM")
        suite["cases"] = []
        for name, (mode, description) in modes.items():
            if mode is None:
                child_args = [str(out / "missing-executable"), "literal"]
            elif prefix:
                child_args = [*prefix, *child_prefix, mode, "unused"]
            else:
                child_args = [str(child), mode]
            suite["cases"].append(dict(case, id=f"37-execfile-{name}", arguments=[name, *child_args],
                                       api="execFile, ChildProcess, callback, stdout, stderr, exit, close",
                                       option=description))
    suite_file = out / "suite.json"
    suite_file.write_text(json.dumps(suite, indent=2) + "\n", encoding="utf-8")
    product_inputs = out / "inputs.json"
    inputs = {"supplier": identity(build_report), "source": report["sdk_recipe"],
              "cli": supplied_artifact(report, "qaplet", cli), "child": child_source,
              "fixture": identity(fixture)}
    if resolved_child:
        inputs["resolved_child"] = identity(resolved_child)
    if args.loader:
        inputs["loader"] = identity(args.loader.resolve())
    product_inputs.write_text(json.dumps(inputs, indent=2) + "\n", encoding="utf-8")
    command = [sys.executable, str(ROOT / "scripts/node_oracle.py"), "run",
               "--suite", str(suite_file), "--cache", str(args.oracle_cache.resolve()),
               "--target", args.target, "--product-inputs", str(product_inputs),
               "--product-command", json.dumps([*prefix, str(cli), "run", "--compat=node", "{fixture}", "--"]),
               "--report", str(out / "report.json")]
    if args.acquisition_report:
        command += ["--acquisition-report", str(args.acquisition_report.resolve())]
    return subprocess.call(command)


if __name__ == "__main__":
    raise SystemExit(main())
