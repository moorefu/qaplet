#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise the three fail-closed negative receipt states."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from verification_runner import run


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def execute(plan_path: Path, producer_manifest: Path, output: Path) -> dict:
    plan = _load(plan_path)
    output.mkdir(parents=True, exist_ok=True)
    missing_manifest = output / "missing" / "manifest.json"
    missing = run(plan, "linux-x64", ["runtime.startup"], output / "missing",
                  source_commit=str(plan.get("source", {}).get("commit", "")),
                  producer_manifest=str(missing_manifest), execute=True,
                  plan_path=plan_path)[0]

    raw_root = output / "raw-failure" / "portable_supply"
    raw_root.mkdir(parents=True, exist_ok=True)
    # Keep the negative evidence artifact small. The SDK executor only consumes
    # these sealed inputs, while the producer cache is already restored by the
    # hosted job and must not be duplicated into the receipt bundle.
    shutil.copy2(producer_manifest, raw_root / "manifest.json")
    (raw_root / "sdk" / "artifacts").mkdir(parents=True, exist_ok=True)
    shutil.copy2(producer_manifest.parent / "sdk" / "build.json",
                 raw_root / "sdk" / "build.json")
    shutil.copy2(producer_manifest.parent / "sdk" / "artifacts" / "qaplet-host.com",
                 raw_root / "sdk" / "artifacts" / "qaplet-host.com")
    shutil.copytree(producer_manifest.parent / "loaders", raw_root / "loaders")
    artifact = raw_root / "sdk" / "artifacts" / "qaplet-host.com"
    data = bytearray(artifact.read_bytes())
    data[-1] ^= 0x01
    artifact.write_bytes(data)
    raw = run(plan, "linux-x64", ["sdk.public_abi"], output / "raw-failure",
              source_commit=str(plan.get("source", {}).get("commit", "")),
              producer_manifest=str(raw_root / "manifest.json"), execute=True,
              plan_path=plan_path)[0]

    preview = run(plan, "linux-x64", ["runtime.startup"], output / "not-selected",
                  source_commit=str(plan.get("source", {}).get("commit", "")),
                  producer_manifest=str(producer_manifest), dry_run=True,
                  plan_path=plan_path)[0]
    cases = [
        {"case": "missing", "receipt": str(output / "missing" / "linux-x64-runtime_startup.json"),
         "status": missing["status"], "expected_status": "blocked"},
        {"case": "raw-failure", "receipt": str(output / "raw-failure" / "linux-x64-sdk_public_abi.json"),
         "status": raw["status"], "expected_status": "fail"},
        {"case": "not-selected", "receipt": str(output / "not-selected" / "linux-x64-runtime_startup.json"),
         "status": preview["status"], "expected_status": "not_selected"},
    ]
    for item in cases:
        item["passed"] = item["status"] == item["expected_status"]
    return {"schema_version": 1, "all_negative_checks_pass": all(item["passed"] for item in cases),
            "cases": cases}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--producer-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = execute(args.plan, args.producer_manifest, args.output)
        report = args.output / "summary.json"
        report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"status": "pass" if result["all_negative_checks_pass"] else "fail",
                          "cases": result["cases"]}))
        return 0 if result["all_negative_checks_pass"] else 1
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        print(json.dumps({"status": "fail", "reason": str(error)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
