#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Assemble a release candidate from an already verified evidence bundle."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from build_ape import BuildError
from release_alpha import check_distribution
from release_checksums import ORIGINALS
from release_version import check_source
from verification_lineage import ProducerManifest, _digest
from verification_model import SCHEMA_VERSION
from verification_plan import build_semantic_plan, matrix
from verification_qualification import SUPPLEMENTS
from workflow_support import parse_evidence_json


def check_qualification(plan, evidence, commit, run_id, attempt):
    source = plan["source"]
    if (not all((commit, run_id, attempt, source["tree"], source["inputs"]))
            or (source["commit"], source["run_id"], source["attempt"]) != (commit, run_id, attempt)
            or source["repository"] != "moorefu/qaplet" or evidence["source"] != source):
        raise ValueError("qualification source, run or attempt differs")
    body = {key: value for key, value in plan.items() if key not in ("plan_id", "compatibility")}
    if plan["plan_id"] != _digest(body) or evidence["plan_id"] != plan["plan_id"]:
        raise ValueError("mismatched plan")
    full = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="qualification"))
    if any(plan[key] != full[key] for key in ("schema_version", "delivery_intent", "verification_level",
           "execution_mode", "gate_scope", "contracts", "targets", "workloads", "artifacts")):
        raise ValueError("complete qualification plan required")
    expected = {(cid, row["target"]) for row in matrix(plan)["include"] for cid in row["contracts"]}
    expected.update((cid, target) for cid, target, _, _ in SUPPLEMENTS)
    decisions = [row for row in evidence["decisions"] if row["contract_id"] != "packaging.release_manifest"]
    mandatory = {item["id"] for item in plan["contracts"] if item["required"]}
    mandatory.update(cid for cid, *_ in SUPPLEMENTS)
    if (evidence["status"] != "pass" or evidence["gate_scope"] != "qualification"
            or evidence["required_failures"] or evidence["release_failures"]
            or len(decisions) != len(expected) or any(row["status"] != "pass" for row in decisions)
            or {(row["contract_id"], row["target"]) for row in decisions} != expected
            or any(row["required"] is not (row["contract_id"] in mandatory) for row in decisions)
            or evidence["required"] != [row for row in evidence["decisions"] if row["required"]]
            or evidence["required_pass"] != len(evidence["required"])):
        raise ValueError("incomplete or failed qualification decisions")


def assemble(plan, gate, args):
    check_qualification(plan, gate, args.commit, args.run_id, args.attempt)
    approvals = [row for row in gate["decisions"] if row["contract_id"] == "packaging.release_manifest"]
    if not args.rehearse and not approvals:
        raise ValueError("release manifest evidence is required")
    if approvals and (len(approvals) != 1 or approvals[0]["status"] != "pass"
                      or approvals[0]["required"] is not True or approvals[0]["gate_scope"] != "release"):
        raise ValueError("release manifest did not pass")
    facts = check_source()
    if facts["version"] != args.version:
        raise ValueError("version differs from checkout")
    supply = ProducerManifest(args.plan.parent / "hosted/manifest.json", args.commit, plan["plan_id"])
    if (supply.data["origin"] != plan["source"] or supply.data["source_tree"] != plan["source"]["tree"]
            or supply.data["selected_contracts"] != [c["id"] for c in plan["contracts"]]
            or supply.data["selected_targets"] != plan["targets"] or supply.data["workloads"] != plan["workloads"]
            or supply.data["input_summary"]["toolchain_lock_digest"] != plan["source"]["inputs"]):
        raise ValueError("supply origin differs")
    raw = (args.sdk / "build.json").read_bytes()
    build = parse_evidence_json(raw)
    ci = build["ci"]
    if (build["status"] != "pass" or build["sdk_recipe"]["git_commit"] != args.commit
            or (ci["commit"], ci["run_id"], ci["run_attempt"]) != (args.commit, args.run_id, args.attempt)):
        raise ValueError("SDK producer differs from qualification")
    check_distribution(build, args.sdk / "artifacts", facts)
    supply.verify_inputs([dict(path="sdk/build.json", sha256=hashlib.sha256(raw).hexdigest(),
                               size_bytes=len(raw)),
                          *(dict(path="sdk/artifacts/" + name, **facts[role]) for role, name in ORIGINALS)])
    manifest = dict(schema_version=SCHEMA_VERSION, artifact_kind="rehearsal" if args.rehearse else "release_candidate",
                    version=args.version, source=plan["source"], plan_id=plan["plan_id"], gate_sha256=_digest(gate),
                    supply_sha256=supply.file_sha, files={name: facts[role] for role, name in ORIGINALS},
                    sdk_abi=facts["sdk_abi"], release_ready=False)
    manifest["manifest_sha256"] = _digest(manifest)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "SHA256SUMS").write_bytes("".join(
        f"{item['sha256']}  {name}\n" for name, item in manifest["files"].items()).encode("ascii"))
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("assemble",))
    parser.add_argument("--rehearse", action="store_true", help="Check the supplied SDK without release admission")
    parser.add_argument("--version", required=True)
    parser.add_argument("--sdk", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt", required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--gate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        plan = parse_evidence_json(args.plan.read_bytes())
        gate = parse_evidence_json(args.gate.read_bytes())
        manifest = assemble(plan, gate, args)
        result = dict(status="pass", artifact_kind=manifest["artifact_kind"], release_ready=False,
                      manifest_sha256=manifest["manifest_sha256"])
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(result))
        return 0
    except (BuildError, OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        result = {"status": "fail", "reason": str(error)}
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
