#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Emit explicit evidence for a temporarily disabled native platform."""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    rows = plan.get("native_matrix", {}).get("include", [])
    row = next((item for item in rows if item.get("target") == args.target), None)
    if row is None:
        raise SystemExit(f"Missing disabled native row {args.target} for commit {args.commit}")
    expected = {
        "status": "not_run",
        "required": False,
        "reason": "temporarily disabled",
        "restore_task": "macos-intel-native-recovery",
    }
    if any(row.get(key) != value for key, value in expected.items()):
        raise SystemExit(f"Invalid disabled native row for commit {args.commit}: {row}")
    result = {"schema": "qaplet-native-platform-status.v1", "status": "not_run",
              "required": False, "target": args.target, "runner": row["runner"],
              "reason": expected["reason"], "restore_task": expected["restore_task"],
              "source_commit": args.commit, "plan_id": plan.get("plan_id")}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()

