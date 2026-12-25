#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Audit migrated public C receipt ownership, artifacts and case outcomes."""

import argparse
from collections import Counter
from pathlib import Path

from verification_catalog import load_contracts, load_policies
from verification_plan import selected_target
from verification_public_c import CLIENTS, planned_cases, recipe
from workflow_support import read_json, write_json


def build(plan, root, gate):
    catalog = load_contracts()
    selected = [item["id"] for item in plan["contracts"] if item["id"] in CLIENTS]
    hosted = set(load_policies()["hosted_contracts"])
    rows = []
    errors = []
    recorded = [read_json(path) for path in root.glob("*/*-*.json") if path.name.startswith(path.parent.name + "-")]
    counts = Counter((row.get("contract_id"), row.get("target")) for row in recorded)
    identities = Counter(tuple(row.get(field) for field in
                               ("contract_id", "target", "workload_id", "input_digest", "execution_mode"))
                         for row in recorded)
    duplicate = [list(pair) for pair, count in counts.items() if count > 1]
    if set(selected) & hosted or len(set(selected)) != len(selected):
        errors.append("duplicate selection")
    drivers = [client.run for client in CLIENTS.values()]
    if len(set(drivers)) != len(drivers):
        errors.append("duplicate driver")
    pairs = [(cid, target) for cid in selected for target in plan["targets"] if selected_target(plan, catalog[cid], target)]
    for cid, target in pairs:
        spec = catalog[cid]
        path = root / target / (target + "-" + cid.replace(".", "_") + ".json")
        receipt = read_json(path) if path.is_file() else {}
        lineage = receipt.get("artifact_lineage", {})
        reports = [row for row in gate["decisions"] if row["contract_id"] == cid and row["target"] == target]
        raw = path.parent / "_executions" / (cid.replace(".", "_") + ".json")
        command = receipt.get("command", [])
        required = len(reports) == 1 and reports[0]["required"]
        if (counts[cid, target] != 1 or len(reports) != 1 or reports[0]["status"] != "pass"
                or set(receipt.get("cases", {})) != planned_cases(cid, target, plan["workloads"][0])
                or not raw.is_file() or read_json(raw).get("status") != "pass"
                or receipt.get("status") != "pass" or not receipt.get("cases")
                or not lineage.get("consumed_inputs") or not lineage.get("raw_report")
                or not lineage.get("manifest_sha256") or not receipt.get("input_digest")
                or cid not in command or not any(arg.endswith("verification_public_c.py") for arg in command)):
            if required or not reports:
                errors.append([cid, target])
        rows.append(dict(contract_id=cid, target=target, required=required, execution_mode=receipt.get("execution_mode"), test_family=spec.test_family, target_selector=spec.targets,
                         old_executor="m3_ci.py run --lane " + recipe(CLIENTS[cid]).scope,
                         new_executor=spec.executor, command=command, workload_id=receipt.get("workload_id"),
                         receipt_path=path.relative_to(root.parent).as_posix(), status=receipt.get("status", "missing"),
                         input_requirements=list(spec.inputs), evidence_policy=list(spec.evidence),
                         input_digest=receipt.get("input_digest"), producer_lineage=lineage,
                         case_counts=dict(Counter(receipt.get("cases", {}).values()))))
    return dict(schema_version=1, selected_contracts=selected, contract_ids=sorted(CLIENTS),
                source_commit=plan["source"]["commit"], receipts=rows,
                receipt_paths=[row["receipt_path"] for row in rows],
                duplicate_check=dict(duplicate_receipts=duplicate, unique_executions=len(identities), shared_with_hosted=sorted(set(selected) & hosted),
                                     unique_drivers=len(set(drivers)), checked_receipts=len(recorded)),
                errors=errors, gate_result="fail" if errors or duplicate else "pass" if rows else "not_selected")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    root = parser.parse_args().root
    report = build(read_json(root / "plan.json"), root / "results", read_json(root / "gate.json"))
    write_json(root / "public-c-migration.json", report)
    print(report["gate_result"], report["duplicate_check"], report["errors"])
    return int(report["gate_result"] == "fail")


if __name__ == "__main__":
    raise SystemExit(main())
