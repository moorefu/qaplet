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
CHILD_PROCESS_TEMPLATE = "tests/fixtures/node-oracle/child-process-suite.json"
LINUX_HELD_CASES = {"37-execfile-timeout-abort", "37-execfile-overflow-abort"}


def read_child_process_template():
    template = json.loads((ROOT / CHILD_PROCESS_TEMPLATE).read_bytes())
    if template.get("schema") != "qaplet.child-process-oracle-template.v1":
        raise ValueError("Unknown child-process Oracle template")
    return template


def resolve_child_cases(template, entries, fixture_directory, child, loader, context, missing):
    """Resolve case metadata into an executable Oracle suite for one native child."""
    cases = []
    child_prefix = [child, "--m2-process-child"] if loader else []
    for entry in entries:
        case = {**entry, "stdio": template["stdio"], "contract": template["contract"]}
        mode = case.pop("child")
        if mode == "context":
            args = [str(context.parent.parent), context.name, *child_prefix]
        elif mode == "missing":
            args = [str(missing), "literal"]
        elif loader:
            args = [loader, *child_prefix, mode, "unused"]
        else:
            args = [child, mode]
        case["arguments"] = [*entry.get("arguments", []), *args]
        case["fixture"] = str(fixture_directory / entry["fixture"])
        case["api"] = ("spawn, ChildProcess, stdout, stderr, exit, close" if entry["id"].startswith("36-")
                       else "execFile, ChildProcess, callback, stdout, stderr, exit, close")
        cases.append(case)
    return {"cases": cases}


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
    else:
        child = artifacts / "sdk/process-child.exe"
        child_source = identity(child)
        expected = next(item for item in report["distribution"] if item["file"] == "sdk/process-child.exe")
        if child_source["sha256"] != expected["sha256"]:
            raise ValueError("Supplied Windows child differs from the Ubuntu build")
    out = args.output_dir.resolve()
    out.mkdir(parents=True)
    fixture = FIXTURES / f"child-process-{args.case}.mjs"
    if args.case == "inherit-pipe":
        command = [*prefix, str(cli), "run", "--compat=node", str(fixture), "--",
                   *prefix, *child_prefix, "--pipe", "unused"]
        return run_inherit_pipe(out, command, {"supplier": identity(build_report), "source": report["sdk_recipe"],
                                "cli": supplied_artifact(report, "qaplet", cli), "child": child_source,
                                "fixture": identity(fixture), "loader": identity(args.loader.resolve())})
    resolved_child = None
    if args.case == "context":
        executables = out / "child cwd 子" / "bin"
        executables.mkdir(parents=True)
        resolved_child = executables / ("qaplet-probe.exe" if args.target == "win-x64" else "qaplet-probe")
        shutil.copy2(args.loader if args.loader else child, resolved_child)
    template = read_child_process_template()
    entries = [entry for entry in template["cases"] if entry["fixture"] == fixture.name
               and (args.target == "linux-x64" or entry["id"] not in LINUX_HELD_CASES)]
    suite = resolve_child_cases(template, entries, FIXTURES, str(child), prefix[0] if prefix else None,
                                resolved_child, out / "missing-executable")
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
