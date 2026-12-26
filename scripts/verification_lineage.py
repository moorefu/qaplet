#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Validate the producer-to-receipt lineage for a semantic execution."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from verification_model import SCHEMA_VERSION
from workflow_support import parse_evidence_json


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def verify_sdk_consumer(plan, contract, command, inputs, product):
    reuse = contract.id == "sdk.cli_consumer" and "evidence_bundle" in plan["artifacts"]
    operation = contract.executor.split(":")[1]
    if len(command) < 3 or command[2] != operation or ("--from-build" in command) != reuse:
        raise ValueError("SDK command differs from the selected consumer")
    if reuse:
        if (not {"cli-contract/build.json", "cli-contract/artifacts"} <= inputs.keys()
                or command[-2] != "--from-build" or not command[-1].endswith("/cli-contract/build.json")):
            raise ValueError("CLI consumer does not bind the selected build")
    else:
        verify_worker(plan, product.with_suffix("") / "isolation", product, "external-sdk", command[2:])


def verify_worker(plan, directory, product, label, consumer=None):
    """Read the worker, output and original trace from this attempt's transported directory."""
    from offline_integrity import network_trace

    proof = parse_evidence_json((directory / "producer.json").read_bytes())
    source, net = plan["source"], proof["network"]
    ci = proof["ci"]
    if (proof["status"] != "pass" or proof["plan_id"] != plan["plan_id"]
            or (ci["commit"], ci["run_id"], ci["run_attempt"]) != (source["commit"], source["run_id"], source["attempt"])
            or net["parent_namespace"] == net["child_namespace"] or net["uid"] <= 0 or net["gid"] <= 0
            or net["interfaces"] != ["lo"] or net["ipv4_routes"].strip().splitlines()[1:]
            or net["blocked_connect"] != {"address": "203.0.113.1", "port": 443, "errno": 101}
            or proof["producer"]["sha256"] != _sha256(product) or proof["recipe_inputs_after"] != proof["recipe_inputs"]):
        raise ValueError("Disconnected SDK build origin, isolation or output differs")
    child_path = directory / "evidence" / proof["report_id"] / "isolated.json"
    child = parse_evidence_json(child_path.read_bytes())
    namespace, worker = proof["commands"]
    argv = namespace["argv"]
    phase = argv.index("--phase") if "--phase" in argv else len(argv)
    if consumer is not None:
        if "--consumer" not in argv or argv[argv.index("--consumer") + 1:] != list(consumer):
            raise ValueError("SDK namespace command differs from consumer")
        expected = ["scripts/sdk.py", *consumer]
    else:
        expected = ["scripts/sdk.py", "build", "--output-dir", "out/sdk-repeat/second/artifacts",
                    "--report", "out/sdk-repeat/second/build.json"]
    if (namespace != proof["namespace_command"] or argv[:2] != ["unshare", "--net"] or "setpriv" not in argv
            or argv[phase + 1:phase + 2] != [label] or worker["argv"][-len(expected):] != expected
            or proof["child_report"]["sha256"] != _sha256(child_path) or [worker] != child["commands"]
            or any(child.get(k) != proof.get(k) for k in ("status", "plan_id", "ci", "network", "producer", "trace_audits"))
            or any(c["exit_code"] or c["timed_out"] for c in proof["commands"])):
        raise ValueError("Disconnected SDK worker evidence conflicts")
    if "reproducibility" in plan["artifacts"]:
        trace, = proof["trace_audits"]
        original = child_path.parent / "evidence" / child["report_id"] / (label + ".strace.log")
        observed = network_trace(original, loopback=label == "external-sdk")
        if (trace["label"] != label or observed["internet_attempts"] or trace["internet_attempts"]
                or observed["trace"]["sha256"] != trace["trace"]["sha256"]
                or observed["execve_count"] != trace["execve_count"]):
            raise ValueError("Disconnected SDK trace differs")


class ProducerManifest:
    """Bind one read of the supply to one plan, for this verification only."""

    def __init__(self, path, source_commit, plan_id):
        self.path = path
        raw = path.read_bytes()
        self.data = parse_evidence_json(raw)
        if not isinstance(self.data, dict):
            raise ValueError("invalid producer manifest")
        self.signature = self.data.pop("manifest_sha256")
        if (self.data["artifact_kind"] != "portable_supply" or self.signature != _digest(self.data)
                or self.data["source_commit"] != source_commit or self.data["plan_id"] != plan_id):
            raise ValueError("producer manifest digest, plan or source differs")
        self.files = {item["name"]: item for item in self.data["producer"]}
        if len(self.files) != len(self.data["producer"]) or "manifest.json" in self.files:
            raise ValueError("duplicate producer file")
        self.file_sha = hashlib.sha256(raw).hexdigest()
        self.files["manifest.json"] = {"sha256": self.file_sha, "size_bytes": len(raw)}

        self.lineage = {key: self.data[key] for key in ("source_commit", "source_tree", "plan_id", "artifact_kind", "origin")}
        self.lineage.update(manifest_path=str(path), manifest_sha256=self.signature,
                            manifest_file=dict(path=str(path), **self.files["manifest.json"]))

    def verify_selection(self, plan):
        data, source = self.data, plan["source"]
        if (data["origin"] != source or data["source_tree"] != source["tree"]
                or data["selected_targets"] != plan["targets"]
                or data["selected_contracts"] != [item["id"] for item in plan["contracts"]]
                or data["workloads"] != plan["workloads"]
                or data["input_summary"]["toolchain_lock_digest"] != source["inputs"]):
            raise ValueError("producer origin or selected inputs differ")

        if "sdk_comparison" in plan.get("artifacts", ()):
            if not {"sdk/build.json", "sdk/artifacts/qaplet-sdk.zip"} <= self.files.keys():
                raise ValueError("Missing SDK Build A")

    def verify_plan(self, plan, *, sdk_repeat=None):
        self.verify_selection(plan)
        source = plan["source"]
        if "sdk_comparison" in plan.get("artifacts", ()):
            from verification_artifact_inventory import compare_sdk
            from build_ape import BuildError
            import zipfile
            root = sdk_repeat or self.path.parent.parent / "sdk-repeat"
            first, second = root / "first", root / "second"
            ci = dict(commit=source["commit"], run_id=source["run_id"], run_attempt=source["attempt"],
                      inputs=source["inputs"])
            try:
                proof = compare_sdk(first / "build.json", second / "build.json", first / "artifacts",
                                    second / "artifacts", origin=ci, supply=self.files)
            except (BuildError, zipfile.BadZipFile) as exc:
                raise ValueError("Invalid SDK comparison originals") from exc
            original = parse_evidence_json((root / "sdk-comparison.json").read_bytes())
            if (proof != original or proof["status"] != "pass" or proof["commit"] != source["commit"]
                    or len(set(proof["builds"])) != 2
                    or proof["builds"][0] != self.files["sdk/build.json"]["sha256"]
                    or proof["sha256"] != self.files["sdk/artifacts/qaplet-sdk.zip"]["sha256"]):
                raise ValueError("Inconsistent SDK comparison")
            verify_worker(plan, root / "isolation", second / "build.json", "sdk-repeat")

    def verify_inputs(self, consumed):
        files = self.files
        if not consumed or len({item["path"] for item in consumed}) != len(consumed):
            raise ValueError("empty or duplicate consumed input list")
        for item in consumed:
            name = item["path"]
            if item.get("directory"):
                entries = [{"file": key[len(name)+1:], "sha256": row["sha256"], "size_bytes": row["size_bytes"]}
                           for key, row in sorted(files.items()) if key.startswith(name + "/")]
                if not entries or len(entries) != item["file_count"] or item["sha256"] != _digest(entries):
                    raise ValueError("directory differs from producer: " + name)
            elif name not in files or any(item[key] != files[name][key] for key in ("sha256", "size_bytes")):
                raise ValueError("input differs from producer: " + name)


def build_lineage(plan, results: Path, manifest: ProducerManifest) -> dict[str, Any]:
    from verification_catalog import load_contracts
    from verification_plan import selected_target
    catalog = load_contracts()
    expected = {str(item["id"]) for item in plan.get("contracts", [])
                if selected_target(plan, catalog[item["id"]], "linux-x64")}
    source_commit = str(plan.get("source", {}).get("commit", ""))
    if (manifest.data["origin"] != plan["source"] or manifest.data["source_tree"] != plan["source"]["tree"]):
        raise ValueError("manifest origin or tree differs from plan")
    rows: list[dict[str, Any]] = []
    failures: list[str] = []
    found: set[str] = set()
    for path in sorted(results.glob("linux-x64-*.json")):
        value = parse_evidence_json(path.read_bytes())
        contract_id = str(value.get("contract_id", ""))
        duplicate = contract_id in found
        found.add(contract_id)
        lineage = value.get("artifact_lineage") if isinstance(value.get("artifact_lineage"), dict) else {}
        consumed = lineage.get("consumed_inputs") if isinstance(lineage.get("consumed_inputs"), list) else []
        reason = ""
        try:
            manifest.verify_inputs(consumed)
            if (manifest.signature != lineage["manifest_sha256"] or lineage["plan_id"] != plan["plan_id"]
                    or lineage.get("origin") != plan["source"]):
                raise ValueError("lineage manifest digest, plan or origin differs")
        except (OSError, KeyError, ValueError, TypeError) as error:
            reason = str(error)
        checks = [
            not duplicate and not reason,
            value.get("target") == "linux-x64" and value.get("host", {}).get("target") == "linux-x64",
            value.get("workload_id") in plan["workloads"],
            value.get("execution_mode") == plan["execution_mode"],
            value.get("schema_version") == SCHEMA_VERSION,
            contract_id in expected,
            value.get("status") == "pass",
            bool(value.get("input_digest")),
            bool(value.get("workload_id")),
            value.get("source_commit") == source_commit,
            lineage.get("source_commit") == source_commit,
            lineage.get("manifest_file", {}).get("sha256") == manifest.file_sha,
            bool(consumed),
            all(isinstance(item, dict) and item.get("sha256") for item in consumed),
        ]
        if not all(checks):
            failures.append(contract_id or path.name)
        rows.append({"contract_id": contract_id, "status": value.get("status"),
                     "input_digest": value.get("input_digest"),
                     "consumed_inputs": consumed, "checks": checks, "reason": reason})
    optional_apps = {item["id"] for item in plan["contracts"] if not item.get("required", True)
                     and catalog[item["id"]].test_family.startswith("application")}
    missing = sorted(expected - found)
    if missing:
        failures.extend(missing)
    return {"schema_version": 1, "all_checks_pass": bool(expected) and not failures and found == expected,
            "source_commit": source_commit, "manifest_file_sha256": manifest.file_sha,
            "manifest_sha256": manifest.signature,
            "required_checks_pass": bool(expected - optional_apps) and not (set(failures) - optional_apps),
            "optional_application_failures": sorted(set(failures) & optional_apps),
            "expected_contracts": sorted(expected), "missing_contracts": missing,
            "failures": sorted(set(failures)), "receipts": rows}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--producer-manifest", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        plan = parse_evidence_json(args.plan.read_bytes())
        manifest = ProducerManifest(args.producer_manifest, plan["source"]["commit"], plan["plan_id"])
        result = build_lineage(plan, args.results, manifest)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        result = dict(schema_version=1, all_checks_pass=False, required_checks_pass=False,
                      failures=[str(error)], receipts=[])
    try:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"status": "pass" if result["all_checks_pass"] else "fail",
                          "receipts": len(result["receipts"]),
                          "failures": result["failures"]}))
        return 0 if result["required_checks_pass"] else 1
    except OSError as error:
        print(json.dumps({"status": "fail", "reason": str(error)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
