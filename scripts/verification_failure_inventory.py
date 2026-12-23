#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Create an auditable inventory for failures reported by the semantic gate.

The full qualification gate can report a missing receipt when an artifact
layout or cancelled matrix job prevents the gate from seeing a report that was
actually produced.  This inventory keeps the gate's original status and adds
the status found in the downloaded evidence, so that those cases are not
silently counted as product failures.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping


def _read(path: Path) -> Mapping[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return value if isinstance(value, Mapping) else None


def _contract_file(root: Path, target: str, contract_id: str) -> Path:
    return root / target / f"{target}-{contract_id.replace('.', '_')}.json"


def _classification(contract_id: str, target: str, raw: Mapping[str, Any] | None) -> tuple[str, str, bool]:
    if raw is None:
        return (
            "workflow_orchestration_failure",
            "No target report was present in the downloaded evidence. The target matrix was cancelled or its artifact was not published.",
            True,
        )
    status = str(raw.get("status", "not_run"))
    if status == "pass":
        return (
            "workflow_orchestration_failure",
            "A passing receipt exists in the evidence bundle, but the full gate recorded it as missing. Check artifact merge/layout before changing product status.",
            True,
        )
    if status == "blocked":
        if contract_id == "packaging.release_manifest":
            return "release_scope_failure", "Release manifest has no migrated real executor in the qualification matrix.", True
        if contract_id == "network.not_implemented":
            return "not_implemented", "The contract is explicitly blocked because its real executor has not been migrated.", True
        return "not_implemented", "The contract report says no migrated real executor is available.", True
    if status == "fail":
        conclusion = str(raw.get("conclusion", ""))
        if "loader SHA-256/size differs" in conclusion:
            return "platform_expected_failure", "The supplied native loader differs on the target platform. This is a platform-specific artifact/loader compatibility failure.", True
        return "core_product_failure", "The target report contains a real failed contract result.", True
    return "environment_failure", "The target report was present but did not reach a terminal pass/fail/blocked state.", True


def build_inventory(gate: Mapping[str, Any], plan: Mapping[str, Any], evidence_root: Path) -> dict[str, Any]:
    records = []
    for index, failure in enumerate(gate.get("failures", []), start=1):
        contract_id = str(failure.get("contract_id", ""))
        target = str(failure.get("target", ""))
        raw_path = _contract_file(evidence_root, target, contract_id)
        raw = _read(raw_path)
        classification = str(failure.get("classification", ""))
        action = str(failure.get("classification_reason", ""))
        blocking = bool(failure.get("blocking", True))
        if not classification:
            classification, action, blocking = _classification(contract_id, target, raw)
        raw_status = raw.get("status") if raw else None
        command = raw.get("command", []) if raw else []
        host = raw.get("host", {}) if raw else {}
        workload = str((raw or {}).get("workload_id") or "qualification_standard")
        source_commit = str((raw or {}).get("source_commit") or plan.get("source", {}).get("commit", ""))
        if raw is None:
            root_cause = "artifact_transfer"
            artifact_input = f"verification-results-{target}-<source_commit>"
            expected_receipt = str(raw_path)
            actual_receipt = None
        elif raw_status == "pass" and failure.get("status") in {"missing", "not_run"}:
            root_cause = "receipt_aggregation"
            artifact_input = f"verification-results-{target}-<source_commit>"
            expected_receipt = str(raw_path)
            actual_receipt = str(raw_path)
        else:
            root_cause = "gate_propagation"
            artifact_input = f"verification-results-{target}-<source_commit>"
            expected_receipt = str(raw_path)
            actual_receipt = str(raw_path) if raw else None
        record_id = f"failure-{index:02d}-{target}-{contract_id.replace('.', '-') }"
        records.append({
            "failure_id": record_id,
            "workflow": "ci.yml",
            "job": "evidence-gate",
            "step": "Evaluate semantic evidence gate",
            "command": command,
            "contract_id": contract_id,
            "target_id": target,
            "workload_id": workload,
            "source_commit": source_commit,
            "producer_lineage": (raw or {}).get("artifact_lineage", {}),
            "raw_log": str(raw_path.with_suffix(".stdout.log")) if raw_path.with_suffix(".stdout.log").is_file() else None,
            "raw_report": str(raw_path) if raw else None,
            "initial_status": failure.get("status", "not_run"),
            "observed_status": raw_status,
            "target_facts": host,
            "final_classification": classification,
            "gate_scope": failure.get("gate_scope", gate.get("gate_scope", plan.get("gate_scope", "qualification"))),
            "blocking": blocking,
            "owner": "CI verification / contract owner",
            "next_action": action,
            "gate_reason": failure.get("reason", ""),
            "matrix_entry": {"target": target, "contract_id": contract_id, "required": True},
            "artifact_input": artifact_input,
            "expected_receipt": expected_receipt,
            "actual_receipt": actual_receipt,
            "classification": classification,
            "root_cause": root_cause,
            "blocking_scope": str(failure.get("gate_scope", gate.get("gate_scope", "qualification"))) if blocking else "diagnostic_only",
            "fix": action,
            "verification_run": source_commit,
        })
    counts: dict[str, int] = {}
    for record in records:
        key = str(record["final_classification"])
        counts[key] = counts.get(key, 0) + 1
    core_classes = {"core_product_failure", "platform_expected_failure", "missing_producer", "missing_fixture", "unsupported_host"}
    return {
        "schema_version": 1,
        "plan_id": plan.get("plan_id"),
        "source_commit": plan.get("source", {}).get("commit", ""),
        "gate_status": gate.get("status", "fail"),
        "total_failures": len(records),
        "classified_failures": len(records),
        "unknown_failures": sum(1 for item in records if item["final_classification"] == "unknown"),
        "core_blocking": sum(1 for item in records if item["final_classification"] in core_classes),
        "classification_counts": counts,
        "records": records,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gate", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    gate = _read(args.gate)
    plan = _read(args.plan)
    if gate is None or plan is None:
        raise SystemExit("gate and plan must be JSON objects")
    result = build_inventory(gate, plan, args.evidence_root)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "pass" if result["unknown_failures"] == 0 else "fail",
        "total_failures": result["total_failures"],
        "unknown_failures": result["unknown_failures"],
        "classification_counts": result["classification_counts"],
    }, sort_keys=True))
    return 0 if result["unknown_failures"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
