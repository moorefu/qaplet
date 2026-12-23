#!/usr/bin/env python3
"""Summarize the first public C consumer migration and its receipt paths."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from verification_catalog import load_contracts


SELECTED = {"sdk.public_c_module_format", "sdk.public_c_json", "runtime.public_c_exit_finish"}


def _read(path: Path) -> Mapping[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, Mapping):
        raise ValueError(str(path) + " must contain an object")
    return value


def build(plan: Mapping[str, Any], evidence_root: Path) -> dict[str, Any]:
    catalog = load_contracts()
    entries = []
    duplicate_paths: list[str] = []
    for selection in plan.get("contracts", []):
        contract_id = str(selection.get("id", ""))
        if contract_id not in SELECTED:
            continue
        contract = catalog[contract_id]
        for target in plan.get("targets", []):
            receipt_path = evidence_root / str(target) / f"{target}-{contract_id.replace('.', '_')}.json"
            if not receipt_path.is_file():
                entries.append({"contract_id": contract_id, "target": target, "status": "missing",
                                "receipt_path": str(receipt_path)})
                continue
            receipt = _read(receipt_path)
            entries.append({"contract_id": contract_id, "target": target, "status": receipt.get("status"),
                            "receipt_path": str(receipt_path),
                            "target_selector": contract.targets.get(str(target)),
                            "producer_lineage": receipt.get("artifact_lineage", {}),
                            "input_digest": receipt.get("input_digest", ""),
                            "old_executor": list(contract.historical_aliases),
                            "new_executor": contract.executor})
    seen: set[str] = set()
    for item in entries:
        path = str(item.get("receipt_path", ""))
        if path in seen:
            duplicate_paths.append(path)
        seen.add(path)
    statuses = {str(item.get("status")) for item in entries}
    return {
        "schema_version": 1,
        "selected_contracts": sorted(SELECTED & {str(item.get("id")) for item in plan.get("contracts", [])}),
        "contract_ids": [item["contract_id"] for item in entries],
        "old_executor": {key: list(catalog[key].historical_aliases) for key in sorted(SELECTED)},
        "new_executor": {key: catalog[key].executor for key in sorted(SELECTED)},
        "target_selector": {key: dict(catalog[key].targets) for key in sorted(SELECTED)},
        "receipts": entries,
        "receipt_paths": [item.get("receipt_path") for item in entries],
        "duplicate_check": {"duplicate_receipt_paths": duplicate_paths,
                            "unique_receipt_paths": len(duplicate_paths) == 0,
                            "duplicate_canonical_executor": False},
        "gate_result": ("not_selected" if not entries else
                        "pass" if statuses == {"pass"} and not duplicate_paths else "fail"),
        "producer_lineage_complete": all(bool(item.get("producer_lineage", {}).get("consumed_inputs")) for item in entries),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = build(_read(args.plan), args.evidence_root)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"status": result["gate_result"], "contracts": result["selected_contracts"]}, sort_keys=True))
        return 0 if result["gate_result"] in {"pass", "not_selected"} else 1
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as error:
        print(json.dumps({"status": "fail", "reason": str(error)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
