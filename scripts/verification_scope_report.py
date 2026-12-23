#!/usr/bin/env python3
"""Emit the explicit CI gate scopes for review and artifact retention."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping


def _read(path: Path) -> Mapping[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, Mapping):
        raise ValueError(str(path) + " must contain an object")
    return value


def build(plan: Mapping[str, Any], gate: Mapping[str, Any]) -> dict[str, Any]:
    current = str(gate.get("gate_scope") or plan.get("gate_scope") or
                  plan.get("compatibility", {}).get("gate_scope", "core"))
    failures = list(gate.get("failures", []))
    scopes = {
        "core_required_gate": {"status": gate.get("status", "fail"), "required": current == "core"},
        "application_gate": {"status": "not_selected", "required": False},
        "qualification_gate": {"status": "not_selected", "required": current == "qualification"},
        "release_gate": {"status": "not_selected", "required": current == "release"},
        "platform_optional_gate": {"status": "pass" if not any(
            item.get("classification") == "platform_expected" for item in failures) else "optional_failure",
            "required": False},
    }
    return {
        "schema_version": 1,
        "gate_scope": current,
        "source_commit": plan.get("source", {}).get("commit", ""),
        "delivery_intent": plan.get("delivery_intent", ""),
        "verification_level": plan.get("verification_level", ""),
        "scopes": scopes,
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
        print(json.dumps({"status": result["status"], "gate_scope": result["gate_scope"]}, sort_keys=True))
        return 0
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as error:
        print(json.dumps({"status": "fail", "reason": str(error)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
