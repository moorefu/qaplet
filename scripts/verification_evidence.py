#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Aggregate semantic receipts and issue a fail-closed gate decision."""

from __future__ import annotations

import argparse
import re
import json
from pathlib import Path
from typing import Any, Mapping

from verification_catalog import find_contract, load_contracts
from verification_model import SCHEMA_VERSION, receipt_from_dict


def _read_json_files(results_dir: Path) -> list[Mapping[str, Any]]:
    if not results_dir.exists():
        return []
    values = []
    for path in sorted(results_dir.rglob("*.json")):
        try:
            with path.open(encoding="utf-8") as stream:
                value = json.load(stream)
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        if isinstance(value, Mapping):
            values.append(value)
    return values


def _receipt(value: Mapping[str, Any]) -> Mapping[str, Any] | None:
    # Old reports are readable at the archive seam, but they are never emitted
    # or accepted as new required evidence.
    if value.get("schema_version") == SCHEMA_VERSION and value.get("contract_id"):
        receipt_from_dict(value)
        return value
    return None


def read_legacy_receipt(value: Mapping[str, Any]) -> dict[str, Any] | None:
    """Read a historical report without allowing it to become new evidence."""
    if value.get("schema_version") != 1 and not str(value.get("report_kind", "")).startswith("m3"):
        return None
    alias = str(value.get("contract_id") or value.get("scope") or value.get("lane") or value.get("report_kind", ""))
    try:
        contract = find_contract(alias)
        contract_id = contract.id
    except ValueError:
        contract_id = "historical." + alias.replace("/", "_").replace(" ", "_")
    host = value.get("host", {}) if isinstance(value.get("host", {}), Mapping) else {}
    target = value.get("target") or value.get("target_id") or host.get("target") or "unknown"
    return {"schema_version": SCHEMA_VERSION, "legacy": True, "legacy_alias": alias,
            "contract_id": contract_id, "target": target, "status": value.get("status", "not_run"),
            "source_commit": value.get("commit") or value.get("source_commit", ""),
            "read_only": True}


def _gate_scope(plan: Mapping[str, Any]) -> str:
    return str(plan.get("gate_scope") or plan.get("compatibility", {}).get("gate_scope") or
               ("core" if plan.get("delivery_intent") == "developer_feedback" else "qualification"))


def _failure_classification(contract_id: str, target: str, status: str, plan: Mapping[str, Any]) -> tuple[str, bool, str]:
    """Classify a fact without changing the receipt status.

    The classification is a gate decision.  It never turns a non-pass receipt
    into a pass receipt, and it keeps optional scope failures visible in the
    emitted inventory.
    """
    contracts = load_contracts()
    scope = _gate_scope(plan)
    contract = contracts[contract_id]
    if contract_id == "network.not_implemented":
        return "not_implemented", False, "contract has no migrated real executor"
    if contract.kind == "release" or contract_id == "packaging.release_manifest":
        return "release_scope", scope == "release", "release-only contract is outside normal Core CI"
    if target != "linux-x64":
        return "platform_expected", False, "target is optional for the current Core scope"
    return "core_product_failure", True, "real Core contract evidence did not pass"


def _failure(contract_id: str, target: str, status: str, reason: str, plan: Mapping[str, Any]) -> dict[str, Any]:
    classification, blocking, classification_reason = _failure_classification(contract_id, target, status, plan)
    return {"contract_id": contract_id, "target": target, "status": status, "reason": reason,
            "classification": classification, "blocking": blocking, "gate_scope": _gate_scope(plan),
            "classification_reason": classification_reason}


def evaluate(plan: Mapping[str, Any], results_dir: Path) -> dict[str, Any]:
    contracts = load_contracts()
    unknown = [item.get("id") for item in plan.get("contracts", []) if item.get("id") not in contracts]
    if unknown:
        raise ValueError("plan references unknown contracts: " + ", ".join(map(str, unknown)))
    if set(plan.get("change_scope", ())) == {"docs"}:
        return {"schema_version": SCHEMA_VERSION, "plan_id": plan.get("plan_id"), "status": "pass",
                "conclusion": "no_product_execution_selected", "verification_level": plan.get("verification_level", "smoke"),
                "gate_scope": _gate_scope(plan), "required": [], "failures": [], "required_failures": [],
                "optional_failures": [], "qualification_failures": [], "release_failures": [],
                "not_implemented": [], "unknown": [], "workflow_orchestration_failure": [],
                "classification_counts": {}, "legacy_files_read": 0, "release_ready": False,
                "reason": "documentation-only change has no product contract requirement"}
    receipts: dict[tuple[str, str], list[Mapping[str, Any]]] = {}
    legacy_files = 0
    for value in _read_json_files(results_dir):
        current = _receipt(value)
        if current is None:
            if value.get("schema_version") == 1 or str(value.get("report_kind", "")).startswith("m3"):
                legacy_files += 1
            continue
        receipts.setdefault((current["contract_id"], current["target"]), []).append(current)

    required = {(item["id"], target) for item in plan.get("contracts", []) if item.get("required", True)
                for target in plan.get("targets", []) if item["id"] in contracts and contracts[item["id"]].applicability(target)}
    decisions = []
    failures = []
    for contract_id, target in sorted(required):
        found = receipts.get((contract_id, target), [])
        if not found:
            status = "not_run"
            failures.append(_failure(contract_id, target, status, "required receipt missing", plan))
        elif len(found) > 1:
            status = "fail"
            failures.append(_failure(contract_id, target, status, "duplicate receipts", plan))
        else:
            receipt = found[0]
            status = str(receipt["status"])
            identity_mismatch = bool(plan.get("source", {}).get("commit")) and receipt.get("source_commit") != plan["source"]["commit"]
            missing_manifest = status == "pass" and not receipt.get("producer_manifest")
            missing_execution_facts = status == "pass" and (
                not receipt.get("command") or
                not re.fullmatch(r"[0-9a-f]{64}", str(receipt.get("input_digest", ""))) or
                not receipt.get("artifact_lineage") or
                (contracts[contract_id].kind == "product_behavior" and
                 not receipt.get("artifact_lineage", {}).get("consumed_inputs")) or
                not receipt.get("workload_id") or
                not isinstance(receipt.get("host"), Mapping) or
                receipt.get("host", {}).get("target") != target
            )
            lineage_mismatch = status == "pass" and bool(receipt.get("artifact_lineage", {}).get("source_commit")) and (
                receipt.get("artifact_lineage", {}).get("source_commit") != receipt.get("source_commit")
            )
            if identity_mismatch:
                status = "fail"
                failures.append(_failure(contract_id, target, status, "receipt source commit differs from plan", plan))
            elif missing_manifest:
                status = "fail"
                failures.append(_failure(contract_id, target, status, "passing receipt has no producer manifest", plan))
            elif missing_execution_facts:
                status = "fail"
                failures.append(_failure(contract_id, target, status, "passing receipt is missing command, input digest, lineage, workload or target facts", plan))
            elif lineage_mismatch:
                status = "fail"
                failures.append(_failure(contract_id, target, status, "producer lineage source commit differs from receipt", plan))
            elif status in {"fail", "blocked", "not_run", "not_applicable", "not_selected"}:
                failures.append(_failure(contract_id, target, status, "required receipt did not pass", plan))
        decision = {"contract_id": contract_id, "target": target, "status": status}
        if failures and failures[-1]["contract_id"] == contract_id and failures[-1]["target"] == target:
            decision.update({key: failures[-1][key] for key in ("classification", "blocking", "gate_scope")})
        decisions.append(decision)
    blocking_failures = [item for item in failures if item.get("blocking", True)]
    optional_failures = [item for item in failures if not item.get("blocking", True)]
    status = "fail" if blocking_failures else "pass"
    level = plan.get("verification_level", "smoke")
    classification_counts: dict[str, int] = {}
    for item in failures:
        key = str(item.get("classification", "unknown"))
        classification_counts[key] = classification_counts.get(key, 0) + 1
    qualification_failures = [item for item in failures if item.get("gate_scope") == "qualification"]
    release_failures = [item for item in failures if item.get("classification") == "release_scope"]
    not_implemented = [item for item in failures if item.get("classification") == "not_implemented"]
    unknown_failures = [item for item in failures if item.get("classification") == "unknown"]
    orchestration_failures = [item for item in failures if item.get("classification") == "workflow_orchestration_failure"]
    return {"schema_version": SCHEMA_VERSION, "plan_id": plan.get("plan_id"), "status": status,
            "conclusion": "verification_gate" if status == "pass" else "verification_gate_failed",
            "verification_level": level, "required": decisions, "failures": failures,
            "gate_scope": _gate_scope(plan), "required_failures": blocking_failures,
            "optional_failures": optional_failures, "qualification_failures": qualification_failures,
            "release_failures": release_failures, "not_implemented": not_implemented,
            "unknown": unknown_failures, "workflow_orchestration_failure": orchestration_failures,
            "classification_counts": classification_counts,
            "legacy_files_read": legacy_files, "release_ready": False,
            "reason": ("all required semantic receipts passed; optional scope failures remain visible"
                       if status == "pass" and optional_failures else
                       "all required semantic receipts passed" if status == "pass" else
                       "required contract evidence is incomplete or failed")}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("gate", "read-legacy"))
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--results", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.operation == "gate":
            if not args.plan or not args.results:
                raise ValueError("gate requires --plan and --results")
            with args.plan.open(encoding="utf-8") as stream:
                plan = json.load(stream)
            result = evaluate(plan, args.results)
        else:
            if not args.results:
                raise ValueError("read-legacy requires --results")
            converted = [converted for value in _read_json_files(args.results)
                         if (converted := read_legacy_receipt(value)) is not None]
            result = {"schema_version": SCHEMA_VERSION, "legacy_files_read": len(converted),
                      "legacy_receipts": converted, "status": "pass", "mode": "read_only"}
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"status": result.get("status"), "failures": len(result.get("failures", []))}))
        return 0 if result.get("status") == "pass" else 1
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        result = {"schema_version": SCHEMA_VERSION, "status": "fail", "reason": str(error)}
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
