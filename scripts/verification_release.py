#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Assemble a release candidate from an already verified evidence bundle."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from verification_model import SCHEMA_VERSION


def assemble(plan: dict, evidence: dict, output_dir: Path) -> dict:
    if plan.get("verification_level") not in {"qualification", "release"}:
        raise ValueError("release assembly requires qualification or release verification")
    if evidence.get("status") != "pass":
        raise ValueError("release assembly requires a passing semantic gate")
    if evidence.get("plan_id") != plan.get("plan_id") or evidence.get("release_failures"):
        raise ValueError("mismatched plan or unresolved release evidence")
    if not any(row.get("contract_id") == "packaging.release_manifest" and row.get("status") == "pass"
               for row in evidence.get("decisions", [])):
        raise ValueError("release manifest evidence is required")
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"schema_version": SCHEMA_VERSION, "artifact_kind": "release_candidate",
                "source": plan.get("source", {}), "plan_id": plan.get("plan_id"),
                "evidence": evidence, "release_ready": True}
    manifest["manifest_sha256"] = hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("assemble",))
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--gate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        gate = json.loads(args.gate.read_text(encoding="utf-8"))
        result = assemble(plan, gate, args.output)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"status": "pass", "artifact_kind": "release_candidate"}))
        return 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        result = {"status": "fail", "reason": str(error)}
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
