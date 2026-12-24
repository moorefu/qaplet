#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Emit the explicit CI gate scopes for review and artifact retention."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any, Mapping


def _read(path: Path) -> Mapping[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, Mapping):
        raise ValueError(str(path) + " must contain an object")
    return value


def build(plan: Mapping[str, Any], gate: Mapping[str, Any]) -> dict[str, Any]:
    current = gate["gate_scope"]
    scopes = {}
    for scope, name in (("core", "core_required_gate"), ("application", "application_gate"),
                        ("qualification", "qualification_gate"), ("release", "release_gate"),
                        ("platform_optional", "platform_optional_gate"), ("not_implemented", "not_implemented_report")):
        rows = [row for row in gate["decisions"] if row["gate_scope"] == scope]
        failures = [row for row in gate["failures"] if row["gate_scope"] == scope]
        status = "not_selected" if not rows else "fail" if failures else "pass"
        if scope == "not_implemented" and failures:
            status = "not_implemented"
        scopes[name] = {"status": status, "required": scope in gate["active_scopes"],
                        "selected": len(rows), "failures": len(failures)}
    return {
        "schema_version": 1,
        "gate_scope": current,
        "source_commit": plan.get("source", {}).get("commit", ""),
        "delivery_intent": plan.get("delivery_intent", ""),
        "verification_level": plan.get("verification_level", ""),
        "scopes": scopes,
        "required_pass": gate["required_pass"],
        "required_failures": gate.get("required_failures", []),
        "optional_failures": gate.get("optional_failures", []),
        "qualification_failures": gate.get("qualification_failures", []),
        "release_failures": gate.get("release_failures", []),
        "not_implemented": gate.get("not_implemented", []),
        "unknown": gate.get("unknown", []),
        "workflow_orchestration_failure": gate.get("workflow_orchestration_failure", []),
        "status": gate.get("status", "fail"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--gate", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = build(_read(args.plan), _read(args.gate))
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
                print("## Verification scope", file=summary)
                for name, row in result["scopes"].items():
                    print(f"- {name} — {row['status']} ({row['failures']} failures)", file=summary)
                for key in ("required_failures", "optional_failures"):
                    for item in result[key]:
                        print(f"- {key} — {item['target']} / {item['contract_id']} / {item['status']} "
                              f"({item['classification']})", file=summary)
        print(json.dumps({"status": result["status"], "gate_scope": result["gate_scope"]}, sort_keys=True))
        return 0
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as error:
        print(json.dumps({"status": "fail", "reason": str(error)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
