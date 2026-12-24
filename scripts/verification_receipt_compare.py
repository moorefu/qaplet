#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare semantic receipts from two hosts without comparing host paths."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from verification_model import SCHEMA_VERSION


def _receipts(root: Path) -> dict[str, dict[str, Any]]:
    result = {}
    for path in sorted(root.glob("linux-x64-*.json")):
        value = json.loads(path.read_text(encoding="utf-8"))
        if value.get("schema_version") == SCHEMA_VERSION and value.get("contract_id"):
            result[str(value["contract_id"])] = value
    return result


def _consumed_inputs(receipt: dict[str, Any]) -> dict[str, tuple[str, int | None, bool]]:
    result = {}
    for item in receipt.get("artifact_lineage", {}).get("consumed_inputs", []):
        path = str(item.get("path", ""))
        result[path] = (str(item.get("sha256", "")), item.get("size_bytes"), bool(item.get("directory", False)))
    return result


def _without_manifest(inputs: dict[str, tuple[str, int | None, bool]]) -> dict[str, tuple[str, int | None, bool]]:
    """Return product inputs while ignoring the manifest's own file identity.

    A manifest can differ because an archive or build records host metadata while
    the consumed product artifacts remain identical.  The manifest itself is
    still reported as a difference, but it does not turn that case into a
    product-result mismatch on its own.
    """
    return {path: identity for path, identity in inputs.items()
            if Path(path).name != "manifest.json"}


def _manifest_summary(path: Path | None) -> dict[str, Any] | None:
    if path is None:
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    summary = value.get("input_summary")
    return summary if isinstance(summary, dict) else None


def _manifest_layers(path: Path | None) -> dict[str, str] | None:
    if path is None:
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    layers = value.get("digest_layers")
    return layers if isinstance(layers, dict) else None


def _compare_digest_layers(left: dict[str, str] | None,
                           right: dict[str, str] | None) -> dict[str, Any]:
    fields = ("canonical_input_digest", "portable_artifact_digest",
              "host_derived_semantic_digest", "diagnostic_lineage_digest")
    if left is None or right is None:
        return {"available": False, "equal": None, "changed_fields": []}
    changed = [field for field in fields if left.get(field) != right.get(field)]
    return {"available": True, "equal": not changed, "changed_fields": changed,
            "left": {field: left.get(field, "") for field in fields},
            "right": {field: right.get(field, "") for field in fields}}


def _compare_manifest_summaries(left: dict[str, Any] | None,
                                right: dict[str, Any] | None) -> dict[str, Any]:
    if left is None or right is None:
        return {"available": False, "equal": None, "changed_fields": []}
    fields = (
        "source_tree_digest", "submodule_state_digest", "toolchain_lock_digest",
        "toolchain_archive_digest", "toolchain_expanded_tree_digest", "quickjs_tree_digest",
        "patchset_digest", "ape_helper_digest", "loader_input_digest", "build_script_digest",
        "recipe_digest", "compiler_identity_digest", "linker_identity_digest",
        "normalized_environment_digest", "normalized_path_digest",
    )
    changed = [field for field in fields if left.get(field) != right.get(field)]
    return {"available": True, "equal": not changed, "changed_fields": changed}


def _classify(checks: dict[str, bool], left: dict[str, Any] | None,
              right: dict[str, Any] | None) -> tuple[str, list[str]]:
    if not checks["present_on_both"]:
        return "mismatch", ["missing_receipt"]
    semantic_checks = ("status", "result_cases", "source_commit", "workload")
    if not all(checks[name] for name in semantic_checks):
        reasons = [name for name in semantic_checks if not checks[name]]
        reasons.extend(name for name in ("input_digest", "manifest_body_digest",
                                         "manifest_file_digest") if not checks[name])
        if not checks["consumed_input_digests"]:
            reasons.append("consumed_artifact_digest")
        return "mismatch", reasons
    left_inputs = _consumed_inputs(left or {})
    right_inputs = _consumed_inputs(right or {})
    if _without_manifest(left_inputs) != _without_manifest(right_inputs):
        return "mismatch", ["consumed_artifact_digest"]
    if all(checks.values()):
        return "reproducible_equal", []
    reasons = [name for name, value in checks.items() if not value and name != "present_on_both"]
    return "semantically_equivalent", reasons or ["host_path_or_command_ignored"]


def _difference_kind(checks: dict[str, bool], classification: str) -> str:
    """Explain a non-equal comparison without turning every digest into failure.

    Product bytes that differ under the same source commit are recorded as a
    reproducibility issue. A changed source or workload is an input mismatch,
    while equal consumed inputs with changed manifest identities indicate
    archive or environment metadata.
    """
    if classification == "reproducible_equal":
        return "none"
    if not checks["present_on_both"]:
        return "missing_receipt"
    if not checks["status"] or not checks["result_cases"]:
        return "contract_result_mismatch"
    if not checks["source_commit"] or not checks["workload"]:
        return "true_input_mismatch"
    if not checks["consumed_input_digests"]:
        return "build_non_reproducible"
    if (not checks["input_digest"] or not checks["manifest_body_digest"] or
            not checks["manifest_file_digest"]):
        return "archive_or_environment_metadata"
    return "host_metadata_or_command"


def compare(left: Path, right: Path, left_manifest: Path | None = None,
            right_manifest: Path | None = None) -> dict[str, Any]:
    left_receipts, right_receipts = _receipts(left), _receipts(right)
    contracts = sorted(set(left_receipts) | set(right_receipts))
    rows = []
    for contract_id in contracts:
        a, b = left_receipts.get(contract_id), right_receipts.get(contract_id)
        checks = {
            "present_on_both": a is not None and b is not None,
            "status": bool(a and b and a.get("status") == b.get("status")),
            "result_cases": bool(a and b and a.get("cases") == b.get("cases")),
            "input_digest": bool(a and b and a.get("input_digest") == b.get("input_digest")),
            "manifest_body_digest": bool(a and b and a.get("artifact_lineage", {}).get("manifest_sha256") ==
                                          b.get("artifact_lineage", {}).get("manifest_sha256")),
            "manifest_file_digest": bool(a and b and a.get("artifact_lineage", {}).get("manifest_file", {}).get("sha256") ==
                                          b.get("artifact_lineage", {}).get("manifest_file", {}).get("sha256")),
            "consumed_input_digests": bool(a and b and _consumed_inputs(a) == _consumed_inputs(b)),
            "source_commit": bool(a and b and a.get("source_commit") == b.get("source_commit")),
            "workload": bool(a and b and a.get("workload_id") == b.get("workload_id")),
        }
        classification, reasons = _classify(checks, a, b)
        rows.append({"contract_id": contract_id, "checks": checks,
                     "classification": classification, "reasons": reasons,
                     "difference_kind": _difference_kind(checks, classification),
                     "match": classification != "mismatch"})
    classifications = [row["classification"] for row in rows]
    if any(value == "mismatch" for value in classifications):
        overall = "mismatch"
    elif any(value == "semantically_equivalent" for value in classifications):
        overall = "semantically_equivalent"
    else:
        overall = "reproducible_equal" if rows else "mismatch"
    input_summary = _compare_manifest_summaries(_manifest_summary(left_manifest), _manifest_summary(right_manifest))
    digest_layers = _compare_digest_layers(_manifest_layers(left_manifest), _manifest_layers(right_manifest))
    if digest_layers["available"]:
        changed = set(digest_layers["changed_fields"])
        semantic_contracts_match = all(
            row["checks"][name] for row in rows
            for name in ("present_on_both", "status", "result_cases", "source_commit", "workload")
        )
        if not semantic_contracts_match or "canonical_input_digest" in changed or "portable_artifact_digest" in changed:
            overall = "mismatch"
        elif "host_derived_semantic_digest" in changed:
            overall = "semantically_equivalent"
        elif "diagnostic_lineage_digest" in changed:
            overall = "lineage_equivalent"
        else:
            overall = "reproducible_equal"
        if semantic_contracts_match and overall in {"semantically_equivalent", "lineage_equivalent"}:
            for row in rows:
                if row["classification"] == "mismatch":
                    row["classification"] = overall
                    row["difference_kind"] = ("host_derived_semantic_difference"
                                               if overall == "semantically_equivalent"
                                               else "diagnostic_lineage_difference")
                    row["reasons"] = ["digest_layer_policy"]
                    row["match"] = True
    elif input_summary["available"] and not input_summary["equal"] and overall == "reproducible_equal":
        overall = "mismatch"
    return {"schema_version": 1, "left": str(left), "right": str(right),
            "classification": overall, "all_match": overall == "reproducible_equal",
            "manifest_input_summary": input_summary, "digest_layers": digest_layers,
            "contracts": rows}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--left", type=Path, required=True)
    parser.add_argument("--right", type=Path, required=True)
    parser.add_argument("--left-manifest", type=Path)
    parser.add_argument("--right-manifest", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = compare(args.left, args.right, args.left_manifest, args.right_manifest)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"status": "pass" if result["classification"] != "mismatch" else "fail",
                          "classification": result["classification"],
                          "contracts": len(result["contracts"])}))
        return 0 if result["classification"] != "mismatch" else 1
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as error:
        print(json.dumps({"status": "fail", "reason": str(error)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
