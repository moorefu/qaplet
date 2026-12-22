#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and seal the single portable verification supply.

The producer owns shared inputs and writes a stage-free manifest.  Consumer
jobs should download this manifest and never reconstruct the portable supply.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from verification_model import SCHEMA_VERSION


def _sha256(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(chunk)
            digest.update(chunk)
    return digest.hexdigest(), size


def build(plan: dict[str, Any], output_dir: Path, files: list[Path] | None = None, scan: bool = False) -> dict[str, Any]:
    if plan.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("portable producer requires semantic plan schema version 2")
    output_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    selected_files = files or []
    if scan:
        selected_files = [path for path in sorted(output_dir.rglob("*"))
                          if path.is_file() and path.name not in {"manifest.json", "producer.json"}]
    for path in selected_files:
        if not path.is_file():
            raise ValueError("producer input is not a file: " + str(path))
        sha256, size = _sha256(path)
        try:
            name = path.resolve().relative_to(output_dir.resolve()).as_posix()
        except ValueError:
            name = path.name
        entries.append({"name": name, "sha256": sha256, "size_bytes": size})
    manifest_body = {"schema_version": 1, "artifact_kind": "portable_supply",
                     "source_commit": plan.get("source", {}).get("commit", os.environ.get("GITHUB_SHA", "")),
                     "source_tree": plan.get("source", {}).get("tree", ""),
                     "plan_id": plan.get("plan_id", ""), "producer": entries,
                     "selected_contracts": [item["id"] for item in plan.get("contracts", [])],
                     "selected_targets": list(plan.get("targets", [])),
                     "workloads": list(plan.get("workloads", [])),
                     "delivery_intent": plan.get("delivery_intent"), "verification_level": plan.get("verification_level")}
    manifest_body["manifest_sha256"] = hashlib.sha256(json.dumps(manifest_body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    path = output_dir / "manifest.json"
    path.write_text(json.dumps(manifest_body, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest_body


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("build", "build-supply", "verify"))
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--file", action="append", default=[])
    parser.add_argument("--scan", action="store_true", help="hash all files already produced below --output")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        with args.plan.open(encoding="utf-8") as stream:
            plan = json.load(stream)
        if args.operation in {"build", "build-supply"}:
            if not args.output:
                raise ValueError("build requires --output")
            result = build(plan, args.output, [Path(item) for item in args.file], args.scan)
        else:
            manifest = args.manifest or (args.output / "manifest.json" if args.output else None)
            if not manifest or not manifest.is_file():
                raise ValueError("verify requires --manifest or --output containing manifest.json")
            with manifest.open(encoding="utf-8") as stream:
                result = json.load(stream)
            if result.get("artifact_kind") != "portable_supply" or result.get("source_commit") != plan.get("source", {}).get("commit"):
                raise ValueError("portable supply manifest does not match semantic plan")
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"status": "pass", "artifact_kind": result.get("artifact_kind")}))
        return 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        result = {"status": "fail", "reason": str(error)}
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
