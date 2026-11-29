#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Execute the public child-process fixture with supplied native child bytes."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from node_oracle import identity


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/node-oracle/child-process-flood.mjs"


def supplied_artifact(report, name, path):
    expected = next(item for item in report["artifacts"] if item["name"] == name)
    actual = identity(path)
    if actual["sha256"] != expected["sha256"]:
        raise ValueError(f"Supplied {name} differs from the Ubuntu build")
    return actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-report", type=Path, required=True)
    parser.add_argument("--artifact-dir", type=Path, required=True)
    parser.add_argument("--loader", type=Path)
    parser.add_argument("--oracle-cache", type=Path, required=True)
    parser.add_argument("--acquisition-report", type=Path)
    parser.add_argument("--target", choices=("linux-x64", "win-x64"), required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if (args.target == "linux-x64") != bool(args.loader):
        parser.error("The Linux target requires the locked APE loader")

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
        arguments = [*prefix, str(child), "--m2-process-child", "--flood", "unused"]
    else:
        child = artifacts / "sdk/process-child.exe"
        child_source = identity(child)
        expected = next(item for item in report["distribution"] if item["file"] == "sdk/process-child.exe")
        if child_source["sha256"] != expected["sha256"]:
            raise ValueError("Supplied Windows child differs from the Ubuntu build")
        arguments = [str(child), "--flood"]
    variant = "Actual native direct child with independent binary stdout and stderr"
    suite = {"cases": [{
        "id": "36-spawn-flood",
        "api": "spawn, ChildProcess, stdout, stderr, exit, close",
        "option": variant,
        "fixture": str(FIXTURE),
        "arguments": arguments,
        "stdio": "regular-files",
        "contract": {"exit_code": 0, "stdout": "raw", "stderr": "raw"},
    }]}
    out = args.output_dir.resolve()
    out.mkdir(parents=True)
    suite_file = out / "suite.json"
    suite_file.write_text(json.dumps(suite, indent=2) + "\n", encoding="utf-8")
    product_inputs = out / "inputs.json"
    inputs = {"supplier": identity(build_report), "source": report["sdk_recipe"],
              "cli": supplied_artifact(report, "qaplet", cli), "child": child_source,
              "fixture": identity(FIXTURE)}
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
