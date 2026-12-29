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
import os
from collections import Counter
from pathlib import Path
from typing import Any, Mapping


def _read(path: Path) -> Mapping[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return value if isinstance(value, Mapping) else None


def _contract_file(root: Path, target: str, contract_id: str) -> Path:
    base = root / "results" if (root / "results").is_dir() else root
    return base / target / f"{target}-{contract_id.replace('.', '_')}.json"


ACTIONS = {
    "not_implemented": "Implement and declare the contract before requiring verification.",
    "platform_expected": "Verify the target loader bundle and measured OS/architecture.",
    "release_scope": "Supply release evidence before RC assembly.",
    "workflow_orchestration_failure": "Check job outcomes, receipt transport, uniqueness and lineage.",
}


def build_inventory(gate: Mapping[str, Any], plan: Mapping[str, Any], evidence_root: Path) -> dict[str, Any]:
    records = []
    for index, failure in enumerate(gate.get("failures", []), start=1):
        contract_id = str(failure.get("contract_id", ""))
        target = str(failure.get("target", ""))
        pages = contract_id in ("qualification.page_coverage", "pagesize.compatibility")
        offline = contract_id == "qualification.windows_trial"
        raw_path = (evidence_root / ("pages" if pages else "isolated") / "variant.json" if pages or offline
                    else _contract_file(evidence_root, target, contract_id))
        raw = _read(raw_path)
        classification = str(failure.get("classification", ""))
        action = ACTIONS.get(classification, "Inspect the original executor report and repair the failing contract.")
        blocking = bool(failure.get("blocking", True))
        if not classification:
            classification = "unknown"
        raw_status = raw.get("status") if raw else None
        command = raw.get("command", []) if raw else []
        host = raw.get("host", {}) if raw else {}
        workload = str((raw or {}).get("workload_id") or plan["workloads"][0])
        source_commit = str((raw or {}).get("source_commit") or plan.get("source", {}).get("commit", ""))
        execution = raw_path.parent / "_executions" / (contract_id.replace(".", "_") + ".json")
        logs = [str(path) for path in sorted(execution.parent.glob(execution.stem + ".*.log"))]
        root_cause = failure.get("reason") or classification
        actual_receipt = str(raw_path) if raw else None
        expected_receipt = str(raw_path)
        attempt = plan["source"].get("attempt", "")
        prefix = "windows-offline-trial" if offline else f"verification-results-{target}"
        artifact_input = f"{prefix}-{source_commit}" + ("-" + attempt if attempt else "")
        if pages:
            artifact_input = f"m0-page-gap-{plan.get('page_size')}-{attempt}-{source_commit}"
            execution = raw_path.parent / ("readback.json" if plan.get("page_size") == 65536 else "guest.json")
        elif offline:
            execution = raw_path.parent / "offline.json"
        record_id = f"failure-{index:02d}-{target}-{contract_id.replace('.', '-') }"
        records.append({
            "failure_id": record_id,
            "workflow": "ci.yml",
            "job": "build",
            "step": "Evaluate semantic evidence gate",
            "command": command,
            "contract_id": contract_id,
            "target_id": target,
            "workload_id": workload,
            "source_commit": source_commit,
            "producer_lineage": (raw or {}).get("artifact_lineage", {}),
            "raw_log": logs[0] if logs else None, "raw_logs": logs,
            "raw_report": str(execution) if execution.is_file() else None,
            "initial_status": failure.get("status", "not_run"),
            "observed_status": raw_status,
            "target_facts": host,
            "final_classification": classification,
            "gate_scope": failure.get("gate_scope", gate.get("gate_scope", plan.get("gate_scope", "qualification"))),
            "blocking": blocking,
            "owner": "CI verification / contract owner",
            "next_action": action,
            "gate_reason": failure.get("reason", ""),
            "matrix_entry": {"target": target, "contract_id": contract_id, "required": blocking},
            "artifact_input": artifact_input,
            "expected_receipt": expected_receipt,
            "actual_receipt": actual_receipt,
            "classification": classification,
            "root_cause": root_cause,
            "blocking_scope": str(failure.get("gate_scope", gate.get("gate_scope", "qualification"))) if blocking else "diagnostic_only",
            "fix": action,
            "verification_run": source_commit,
        })
    counts = Counter(row["final_classification"] for row in records)
    return {
        "schema_version": 1,
        "plan_id": plan.get("plan_id"),
        "source_commit": plan.get("source", {}).get("commit", ""),
        "gate_status": gate.get("status", "fail"),
        "platform_scope": gate.get("platform_scope"),
        "not_selected": gate.get("not_selected", []),
        "pending_requirements": plan.get("pending_requirements", []),
        "total_failures": len(records),
        "classified_failures": len(records),
        "unknown_failures": sum(1 for item in records if item["final_classification"] == "unknown"),
        "core_blocking": sum(1 for item in records if item["gate_scope"] == "core" and item["blocking"]),
        "classification_counts": counts,
        "records": records,
    }


def write_summary(gate, summary):
    print("## Verification scope", file=summary)
    platform = gate.get("platform_scope")
    if platform:
        print(f"- Platforms — {platform}", file=summary)
    for key in ("not_selected", "pending_requirements"):
        if gate.get(key):
            print(f"- {key} — {', '.join(gate[key])}", file=summary)
    for scope in sorted(set(gate["active_scopes"]) | {row["gate_scope"] for row in gate["decisions"]}):
        rows = [row for row in gate["decisions"] if row["gate_scope"] == scope]
        failures = sum(row["gate_scope"] == scope for row in gate["failures"])
        status = "not_selected" if not rows else "pass" if not failures else "fail"
        if scope == "not_implemented" and failures:
            status = scope
        label = scope
        if scope == "qualification" and "qualification_gate" in gate.get("pending_requirements", []):
            label = "selected checks only (qualification pending)"
        print(f"- {label} — {status} ({failures} failures)", file=summary)
    for key in ("required_failures", "optional_failures"):
        for row in gate[key]:
            print(f"- {key} — {row['target']} / {row['contract_id']} / {row['status']} "
                  f"({row['classification']})", file=summary)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gate", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    gate = _read(args.gate)
    plan = _read(args.plan)
    if gate is None or plan is None or "failures" not in gate:
        raise SystemExit("gate and plan must be JSON objects")
    if gate["plan_id"] != plan["plan_id"] or gate["source"] != plan["source"]:
        raise SystemExit("gate and plan identities differ")
    result = build_inventory(gate, plan, args.evidence_root)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            write_summary(gate, summary)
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
