#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Qaplet Benchmark & Endurance Harness. Local observations, never an admission."""
import argparse
from datetime import datetime
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace

from copy import copy

import ci_profiles
import evidence_store
import input_lock
import sdk
import sdk_node_endurance as endurance
from sdk_node_endurance import require, require_identity
from workflow_support import identity, now, parse_evidence_json, write_json


STANDARD = ("standard-lifecycle", "standard-mixed")
LIFECYCLE, MIXED = ci_profiles.workloads("qualification")
WORKLOADS = {"standard-lifecycle": ("lifecycle", LIFECYCLE), "standard-mixed": ("mixed", MIXED),
             "smoke": ("mixed", 6), "mixed-10000": ("mixed", 10000),
             "soak-1h": ("soak", 3600), "soak-24h": ("soak", 86400)}
REPEATS = 7
SCRIPTS = Path(__file__).resolve().parent


def same(left, right):
    return input_lock.canonical(left) == input_lock.canonical(right)


def pinned_json(path, digest):
    input_lock.exact_hash(digest)
    raw = evidence_store.physical(path).read_bytes()
    require(input_lock.sha(raw) == digest, "Selected " + ("producer " if path.name == "report.json" else "")
            + "digest differs")
    return parse_evidence_json(raw)


def catalog(root):
    require(evidence_store.physical(root).is_dir(), "Missing workload directory")
    files = []
    for row in evidence_store.inventory(root):
        if row["kind"] == "file":
            require(row["nlink"] == 1, "Linked result file")
            files.append({k: row[k] for k in ("path", "size", "sha256")})
    require(files, "Empty workload")
    return files


def candidate(root, source, digest):
    """Only consume the fixed M3 layout, never execute a path selected by a report."""
    input_lock.exact_hash(source, 40)
    root = evidence_store.physical(root)
    host = root / "endurance"
    artifacts = root / "sdk/artifacts"
    producer_path = host / "report.json"
    producer = pinned_json(producer_path, digest)
    locked = input_lock.consume_scoped_identity(producer, {}, False)
    require(producer["schema"] == "qaplet-node-endurance-build.v1" and producer["status"] == "pass"
            and producer["host"]["os"] == "Linux" and producer["host_artifact"]["audit"]["status"] == "pass"
            and producer["source"] == source and locked.value["lock_state"] == "pinned",
            "Expected the selected audited Ubuntu producer")
    endurance.verify_endurance_source(producer)
    paths = {"handoff": root / "lineage.json", "supplier": root / "sdk/build.json",
             "archive": artifacts / "qaplet-sdk.zip", "cli": artifacts / "qaplet.com",
             "host_artifact": host / (endurance.HOST + ".com"), "host_source": host / endurance.SOURCE.name,
             "fixture": host / endurance.FIXTURE.name}
    bound = {k: require_identity(evidence_store.physical(v), producer[k]) for k, v in paths.items()}
    handoff, supply = (pinned_json(paths[k], bound[k]["sha256"]) for k in ("handoff", "supplier"))
    input_lock.consume_scoped_identity(supply, {}, False)
    require(handoff["schema"] == "qaplet-m3-ci-supply.v1" and handoff["status"] == "pass"
            and not handoff.get("controlled_probe") and input_lock.same_content(handoff["input_lock"], locked.identity())
            and all(handoff[k] == producer[k] for k in ("source", "recipe", "sdk", "supplier", "archive"))
            and handoff["primary_artifacts"] == [producer["cli"]], "M3 lineage differs")
    recipe = supply["sdk_recipe"]
    require(supply["report_kind"] == "qaplet-sdk" and supply["scope"] == "build" and supply["status"] == "pass"
            and supply["host"]["os"] == "Linux" and recipe["working_tree_dirty"] is False
            and recipe["git_commit"] == source and recipe["input_id"] == locked.identity()["input_id"]
            and supply["sdk"]["recipe_id"] == recipe["sha256"] == producer["recipe"]
            and supply["sdk"]["sha256"] == producer["sdk"]
            and input_lock.same_content(supply["package"], bound["archive"]), "SDK identity differs")
    cli, = (row for row in supply["artifacts"] if row["name"] == "qaplet")
    require(cli["audit"]["status"] == "pass" and input_lock.same_content(cli, bound["cli"]),
            "CLI differs from audited SDK output")
    sdk.check_package(supply, artifacts)
    return dict(source=source, input_lock=locked.identity(), recipe=producer["recipe"], sdk=producer["sdk"],
                producer=identity(producer_path), **bound)


def check_workload(receipt, profile):
    mode, count = WORKLOADS[profile]
    require(same({k: receipt[k] for k in ("mode", "requested", "phase_ms", "scope")},
                 dict(mode=mode, requested=count, phase_ms=10000 if mode == "soak" else 0,
                      scope="sensitivity" if profile == "smoke" else "platform" if profile in STANDARD else "local")), "Unexpected workload")


def drivers():
    return {name: input_lock.file_identity(SCRIPTS / name, name)
            for name in ("ci_profiles.py", "quality_harness.py", "benchmark_startup.py", "sdk_node_endurance.py",
                         "sdk_m2_soak.py", "m2_soak_windows_sampler.ps1")}


def select(args, host):
    items = candidate(args.supply, args.source_commit, args.producer_sha256)
    require(host["os"] in ("Linux", "Windows") and host["execution_arch"] == "x86_64"
            and host["cpu"] == "x86_64", "Initial harness requires native Linux or Windows x64")
    if host["os"] == "Linux":
        require(os.access(items["host_artifact"]["path"], os.X_OK), "Host needs execute permission")
    loader = identity(evidence_store.physical(args.loader)) if args.loader else None
    _, route = endurance.loader_route(dict(host=host, loader=loader), items, Path)
    return dict(profile=args.profile, candidate=items, host=host, loader=loader, route=route, drivers=drivers())


def benchmark_args(directory, selection):
    _, _, _, stdout, stderr = next(case for case in sdk.CLI_CASES if case[0] == "version")
    require(not stderr, "Unexpected version contract")
    return (directory, Path(selection["candidate"]["cli"]["path"]),
            Path(selection["loader"]["path"]) if selection["loader"] else None, stdout.encode(), REPEATS)


def execute(directory, selection):
    profile = selection["profile"]
    if profile == "startup":
        import benchmark_startup
        return benchmark_startup.measure(*benchmark_args(directory, selection))
    if selection["host"]["os"] == "Linux":
        require(os.access(selection["candidate"]["host_artifact"]["path"], os.X_OK),
                "Host needs execute permission before measurement")
    mode, count = WORKLOADS[profile]
    launch = SimpleNamespace(producer=Path(selection["candidate"]["producer"]["path"]),
                             loader=Path(selection["loader"]["path"]) if selection["loader"] else None,
                             loader_manifest=None, output_dir=directory, mode=mode, count=count, phase_ms=10000,
                             short=profile == "smoke", platform=profile in STANDARD, controlled_probe=False,
                             timeout=90000 if profile == "soak-24h" else 4800, interval=1.0)
    require(not endurance.run_host(launch, immutable_supply=True), "Workload failed, see retained report")


def check_run_start(directory, run):
    path = evidence_store.physical(directory / "started.json")
    raw = path.read_bytes()
    require(dict(path=str(path), size_bytes=len(raw), sha256=input_lock.sha(raw)) == run["started_capture"],
            "Endurance start bytes differ from launch")
    initial = parse_evidence_json(raw)
    expected = {k: v for k, v in run.items() if k not in ("command", "raw", "started_capture")}
    require(same(initial, dict(expected, status="running")), "Missing or changed endurance start record")


def inspect(directory, selection):
    profile = selection["profile"]
    if profile == "startup":
        import benchmark_startup
        return benchmark_startup.verify(*benchmark_args(directory, selection))
    report = directory / "report.json"
    run = parse_evidence_json(report.read_bytes())
    check_workload(run, profile)
    check_run_start(directory, run)
    items = selection["candidate"]
    require(run["host"] == selection["host"] and run["loader"] == selection["loader"]
            and run["cwd"] == str(directory) and run["producer"] == items["producer"]
            and run["input_lock"] == items["input_lock"], "Run selection differs")
    require(input_lock.same_content(run["driver"], selection["drivers"]["sdk_node_endurance.py"]),
            "Endurance driver differs")
    producer = pinned_json(Path(items["producer"]["path"]), items["producer"]["sha256"])
    originals = {}
    for key in ("host_artifact", "fixture", "host_source", "supplier", "archive", "cli", "handoff"):
        expected = producer[key] if key in ("supplier", "archive", "cli", "handoff") else items[key]
        require(run[key] == expected, "Unexpected " + key)
        originals[expected["path"]] = Path(items[key]["path"])
    originals[run["producer"]["path"]] = Path(items["producer"]["path"])
    if run["loader"]:
        originals[run["loader"]["path"]] = Path(run["loader"]["path"])

    def resolve(name):
        if name in originals:
            return originals[name]
        path = evidence_store.physical(Path(name))
        require(path.is_relative_to(directory), "Unselected result file")
        return path

    return endurance.inspect_run(report, resolve, allow_short=profile == "smoke",
                                 expected_source=items["source"], expected_handoff=items["handoff"]["sha256"])


def observation(directory, selection):
    raw = directory / "workload"
    files = catalog(raw)
    result = inspect(raw, selection)
    require(files == catalog(raw), "Workload changed during replay")
    return dict(files=files, result=result)


def check_start(root, start, original):
    path = evidence_store.physical(root / "started.json")
    require(start["directory"] == str(root) and identity(path) == original
            and same(start, parse_evidence_json(path.read_bytes())), "Start record or directory changed")


def check_context(start, finish):
    then, until = (datetime.fromisoformat(s) for s in (start["started_at"], finish["finished_at"]))
    require(then.utcoffset() is not None and until.utcoffset() is not None and then <= until,
            "Invalid host observation times")
    host = start["selection"]["host"]
    env = start["environment"]
    timer, storage = env["timer"], env["storage"]
    require(same(env, finish["environment"]) and timer["monotonic"] is True
            and timer["name"] == "monotonic_ns" and isinstance(timer["implementation"], str)
            and timer["implementation"] and type(timer["resolution_seconds"]) in (float, int)
            and math.isfinite(timer["resolution_seconds"]) and timer["resolution_seconds"] > 0
            and all(env[k] == host[k] for k in ("kernel", "os", "page_size", "execution_arch"))
            and env["arch"] == host["cpu"], "Inconsistent execution environment")
    require(isinstance(env["cpu_model"], str) and env["cpu_model"].strip(), "Invalid CPU model")
    for key in ("memory_bytes", "logical_cpus"):
        require(env[key] == "unverified" or type(env[key]) is int and env[key] > 0, "Invalid " + key)
    require(storage == "unverified" or isinstance(storage, dict) and storage["scope"] == "cwd"
            and storage["medium"] == "unverified" and type(storage["total_bytes"]) is int
            and storage["total_bytes"] > 0, "Invalid storage observation")


def run(args):
    import benchmark_startup

    root = evidence_store.physical(args.directory)
    supply = evidence_store.physical(args.supply)
    require(not root.is_relative_to(supply), "Output must be outside the supply")
    root.mkdir(parents=True, exist_ok=False)
    try:
        host = endurance.measured_host()
        selection = select(args, host)
        start = dict(selection=selection, environment=benchmark_startup.environment(), started_at=now(),
                     directory=str(root))
        write_json(root / "started.json", start, exclusive=True)
        original = identity(root / "started.json")
        measured = execute(root / "workload", selection)
        finish = dict(environment=benchmark_startup.environment(), finished_at=now())
        check_context(start, finish)
        observed = observation(root, selection)
        if args.profile == "startup":
            require(same(measured, observed["result"]), "Startup results differ from measurement")
        require(same(selection, select(args, endurance.measured_host())), "Inputs or host changed during execution")
        check_start(root, start, original)
        receipt = dict(schema="qaplet-quality-observation.v1", scope="diagnostic", release_ready=False,
                       original=original,
                       admission=False, start=start, finish=finish, observation=observed)
        path = root / "receipt.json"
        write_json(path, receipt, exclusive=True)
        print(json.dumps(identity(path)))
    except Exception as error:
        write_json(root / "failure.json", dict(status="fail", reason=str(error), at=now()), exclusive=True)
        raise


def verify(args):
    require(args.profile in (*WORKLOADS, "startup"), "Unknown profile")
    root = evidence_store.physical(args.directory)
    receipt = pinned_json(root / "receipt.json", args.receipt_sha256)
    require(set(receipt) == {"schema", "scope", "release_ready", "admission", "start", "finish", "original", "observation"}
            and receipt["schema"] == "qaplet-quality-observation.v1" and receipt["scope"] == "diagnostic"
            and receipt["release_ready"] is receipt["admission"] is False
            and not (root / "failure.json").exists(), "Unexpected qualification or failed execution")
    start = receipt["start"]
    check_start(root, start, receipt["original"])
    check_context(start, receipt["finish"])
    selection = select(args, start["selection"]["host"])
    require(same(selection, start["selection"]), "Different candidate, profile or driver")
    actual = observation(root, selection)
    require(same(actual, receipt["observation"]), "Recorded observations differ from originals")
    require(same(selection, select(args, selection["host"])), "Inputs or driver changed during replay")
    check_start(root, start, receipt["original"])
    require(same(receipt, pinned_json(root / "receipt.json", args.receipt_sha256)), "Receipt changed")
    return dict(status="pass", scope="diagnostic", admission=False, release_ready=False,
                profile=args.profile, source=args.source_commit, receipt_sha256=args.receipt_sha256)


def profiles(selection):
    if selection == "standard":
        return STANDARD
    return ({"extended": "mixed-10000", "soak": "soak-1h", "benchmark": "startup"}.get(selection, selection),)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=("run", "verify"))
    parser.add_argument("--profile", required=True, choices=(*WORKLOADS, "startup", "standard", "extended", "soak", "benchmark"))
    parser.add_argument("--supply", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--producer-sha256", required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--loader", type=Path)
    parser.add_argument("--receipt-sha256")
    args = parser.parse_args()
    if (args.action == "verify") != bool(args.receipt_sha256):
        parser.error("Exactly verify requires an independently selected --receipt-sha256")
    try:
        selected = profiles(args.profile)
        hashes = args.receipt_sha256.split(",") if args.receipt_sha256 else [None] * len(selected)
        require(len(hashes) == len(selected), "Pin one receipt per workload in execution order")
        for name, digest in zip(selected, hashes):
            job = copy(args)
            job.profile, job.receipt_sha256 = name, digest
            if len(selected) > 1:
                job.directory = args.directory / name
            if args.action == "run":
                run(job)
            else:
                print(json.dumps(verify(job)))
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, IndexError, sdk.BuildError) as error:
        print(json.dumps(dict(status="fail", admission=False, release_ready=False, reason=str(error))))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
