#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Execute the historical M2 ordinary public SDK catalog on a supplied SDK."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import uuid

from build_ape import BuildError, identity, run
from core_gate import Evidence, require
from foundation import ROOT, host_facts, now
import sdk
import sdk_guest
import sdk_m2_example
import sdk_matrix
from startup import check_ci_commit, ci_facts, measured_host, select_loader
from workflow_support import guard_evidence_outputs, write_evidence_report


# Scope recorded by the M2 SKU4 native matrix at product 8a0badb36c03baed79f74b88f651e7e095ea0dc4.
# Match the exact sorted, newline-delimited case IDs from both native reports.
LEGACY_IDS_SHA256 = "2d58eac5833240736de50de6b565ab52b59b2f7a20439b1e8c619a5271c08412"
NODE_CASES = {
    "qaplet-host.m2-process-node-retirement", "qaplet-host.m2-process-node-limits",
    "qaplet-host.m2-process-node-admission", "qaplet-host.m3-execfile-limits",
    "qaplet-host.m3-execfile-held", "qaplet-host.m3-execfile-retirement",
    "qaplet-host.m3-runtime", "qaplet-host.m3-capabilities", "qaplet-host.m3-cjs",
    "qaplet.node-file", "qaplet.node-eval-refused", "qaplet.node-mode-invalid",
}
MIXED_CASES = {"qaplet-host.m2-mixed-" + suffix for suffix in ("stop", "races", "nonreturning")}


def required(case_id, system):
    return (system, case_id) != ("Windows", "qaplet-host.module-symlinks")


def select_cases(host):
    cases = [case for case in sdk_matrix.catalog(host) if case[0] not in NODE_CASES]
    ids = "\n".join(sorted(case[0] for case in cases)) + "\n"
    require(hashlib.sha256(ids.encode()).hexdigest() == LEGACY_IDS_SHA256,
            "Current SDK contract differs from the historical 229 case IDs")
    return cases


def selection(cases, system):
    return [{"case_id": case_id, "required": required(case_id, system)} for case_id, *_ in cases]


def run_case(args, report, directory, case, artifact, paths, loader, producer):
    case_id, name, arguments, code, output, error, contains = case
    case_required = required(case_id, report["host"]["os"])
    timeout = sdk.HOST_TIMEOUTS.get(case_id, args.timeout)
    cwd = ROOT
    tokens = {"{modules}": paths["qaplet-host"].parent / "sdk/modules", "{self}": paths[name],
              "{cli}": paths["qaplet"], "{launcher}": loader[0] if loader else "-"}
    mixed = case_id in MIXED_CASES
    sidecars = {}
    if mixed:
        cwd = directory / case_id
        cwd.mkdir()
        member = next(row for row in producer["package"]["members"] if row["file"] == "sdk/process-child.exe")
        child = paths["qaplet-host"].parent / member["file"]
        retained = cwd / child.name
        shutil.copyfile(child, retained)
        sidecars["process_child"] = {"package_member": member, "original": identity(child), "retained": identity(retained)}
        sdk_matrix.validate_mixed_child(sidecars, producer, paths["qaplet-host"].as_posix(), cwd.as_posix(), Evidence({}, ROOT))
        tokens["{child}"] = child
    argv = []
    for argument in arguments:
        for token, value in tokens.items():
            argument = argument.replace(token, str(value))
        argv.append(argument)
    executed, _, _ = run(report, directory, case_id, [*loader, paths[name], *argv], timeout, cwd, expected=None)
    stdout = Path(executed["stdout_log"]).read_bytes()
    stderr = Path(executed["stderr_log"]).read_bytes()
    elapsed = (datetime.fromisoformat(executed["finished_at"]) - datetime.fromisoformat(executed["started_at"])).total_seconds()
    deadline = 2 if case_id in ("qaplet.eval-unsettled", "qaplet.run-unsettled") else None
    passed = (executed["exit_code"] == code and not executed["timed_out"] and stdout == output.encode()
              and (stderr == error.encode() if not contains or not error else error.encode() in stderr)
              and (deadline is None or elapsed < deadline))
    if mixed:
        marker, waits = cwd / "mixed-result.txt", cwd / "mixed-waits.ndjson"
        observations = [json.loads(line) for line in waits.read_text(encoding="utf-8").splitlines()] if waits.is_file() else []
        passed = (passed and marker.is_file() and marker.read_bytes() == output.encode()
                  and [row["requested_active_wait_ms"] for row in observations] == [0, 5, 5])
        sidecars.update(marker=identity(marker) if marker.is_file() else None,
                        wait_trace=identity(waits) if waits.is_file() else None, wait_observations=observations,
                        native_cleanup_complete=passed and case_id != "qaplet-host.m2-mixed-nonreturning")
    unavailable = (not case_required and executed["exit_code"] in (77, 77 << 8) and not executed["timed_out"]
                   and not stdout and stderr.startswith(b"file-symlink fixture unavailable: errno="))
    expected = {"exit_code": code, "stdout": output, "stderr_contains" if contains else "stderr": error}
    if name == "qaplet":
        expected["maximum_elapsed_seconds"] = deadline
    report["cases"].append({"case_id": case_id, "status": "pass" if passed else "blocked" if unavailable else "fail",
        "required": case_required, "started_at": executed["started_at"], "finished_at": executed["finished_at"],
        "expected": expected, "actual": {"exit_code": executed["exit_code"], "stdout": stdout.decode(errors="replace"),
            "stderr": stderr.decode(errors="replace"), "timed_out": executed["timed_out"], "elapsed_seconds": elapsed},
        "commands": [executed], "artifact": artifact, "sdk_sha256": producer["sdk"]["sha256"], "timeout_seconds": timeout,
        "reason": "Actual Windows file-symlink fixture unavailable" if unavailable else "Supplied APE process contract checked",
        **sidecars})


def consume(args, report, directory):
    sdk.capture_consumer_inputs(report, directory)
    distribution = args.artifact.parent
    reference = str(args.build_report)
    supplied = identity(args.build_report)
    producer = sdk_guest.producer(Evidence({}, ROOT), reference, distribution, report)
    check_ci_commit(producer, report)
    for key in ("source", "toolchain", "build", "sdk", "sdk_recipe", "distribution", "package"):
        report[key] = producer[key]
    report["producer_report"] = supplied
    paths = {item["name"]: distribution / (item["name"] + ".com") for item in producer["artifacts"]}
    artifacts = {item["name"]: {**item, "path": str(paths[item["name"]])} for item in producer["artifacts"]}
    report["artifacts"] = list(artifacts.values())
    measured_host(args, report, directory)
    cases = select_cases(report["host"])
    report["case_selection"] = selection(cases, report["host"]["os"])
    loader = select_loader(args, report)
    if os.name != "nt":
        for path in paths.values():
            path.chmod(path.stat().st_mode | 0o111)
    for case in cases:
        name = case[1]
        if name != "qaplet-m2-example":
            run_case(args, report, directory, case, artifacts[name], paths, loader, producer)
    examples = tuple(case_id.split(".", 1)[1] for case_id, name, *_ in cases if name == "qaplet-m2-example")
    sdk_m2_example.run_cases(args, report, directory, paths["qaplet-m2-example"], loader, sdk.M2_RUNTIME_METADATA, examples)
    actual_selection = [{key: row[key] for key in ("case_id", "required")} for row in report["cases"]]
    require(actual_selection == report["case_selection"], "Actual legacy cases differ from the selected catalog")
    require(sdk_guest.producer(Evidence({}, ROOT), reference, distribution, report) == producer
            and identity(args.build_report) == supplied, "Supplied SDK changed during legacy execution")
    for name, path in paths.items():
        artifacts[name]["sha256_after"] = identity(path)["sha256"]
    if loader:
        after = identity(Path(loader[0]))
        require(all(after[key] == report["loader"][key] for key in ("sha256", "size_bytes")),
                "Native loader changed during legacy execution")
        report["loader"]["sha256_after"] = after["sha256"]
    report["required_cases"] = [row["case_id"] for row in report["cases"] if row["required"]]
    report["unavailable_cases"] = [row["case_id"] for row in report["cases"] if row["status"] == "blocked"]
    lifetime = next(row for row in report["cases"] if row["case_id"] == "qaplet-host.lifetime")
    report["lifecycle"] = {"case_id": lifetime["case_id"], "minimum_cycles": 1000,
                           "completed_cycles": 1000 if lifetime["status"] == "pass" else 0, "status": lifetime["status"]}
    success = all(row["status"] == "pass" or not row["required"] and row["status"] == "blocked" for row in report["cases"])
    report.update(status="pass" if success else "fail", reason="Historical M2 ordinary SDK catalog checked against supplied APEs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("catalog", "run"))
    for name in ("artifact", "build-report", "loader-dir", "loader-manifest", "report"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--expected-os", choices=("Linux", "Windows", "Darwin"), required=True)
    parser.add_argument("--expected-arch", choices=("x86_64", "aarch64"))
    parser.add_argument("--runner-label", default="local")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args()
    if args.operation == "catalog":
        cases = select_cases({"execution_arch": args.expected_arch, "page_size": None})
        print(json.dumps(selection(cases, args.expected_os)))
        return 0
    if not (args.artifact and args.build_report and args.report and args.expected_arch):
        parser.error("run requires --artifact, --build-report, --report and --expected-arch")
    if not 1 <= args.timeout <= 300:
        parser.error("Invalid execution timeout")
    args.artifact, args.build_report, args.report = (path.resolve() for path in (args.artifact, args.build_report, args.report))
    if args.artifact.name != "qaplet-host.com":
        parser.error("--artifact must select the supplied qaplet-host.com")
    directory = args.report.parent / "evidence" / str(uuid.uuid4())
    try:
        guard_evidence_outputs([args.report, directory], [args.build_report, args.loader_manifest],
                               [args.artifact.parent, *([args.loader_dir] if args.loader_dir else [])])
    except ValueError as error:
        parser.error(str(error))
    directory.mkdir(parents=True)
    report = {"schema_version": 1, "report_kind": "qaplet-sdk-legacy", "scope": "run",
              "report_id": directory.name, "status": "not_run", "reason": "", "started_at": now(),
              "host": host_facts(), "ci": ci_facts(), "commands": [], "cases": [], "artifacts": [],
              "evidence_directory": str(directory), "case_ids_sha256": LEGACY_IDS_SHA256, "release_ready": False}
    try:
        consume(args, report, directory)
    except BuildError as error:
        report.update(status=error.status, reason=str(error))
    except (OSError, ValueError, KeyError, TypeError) as error:
        report.update(status="fail", reason=str(error))
    report["finished_at"] = now()
    write_evidence_report(args.report, report)
    print(json.dumps({key: report[key] for key in ("status", "reason")}))
    return {"pass": 0, "fail": 1, "blocked": 2}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
