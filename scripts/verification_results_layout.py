#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Validate separate Actions artifacts into the gate's explicit results root."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path


def normalize(root: Path, results: Path) -> dict[str, object]:
    from workflow_support import parse_evidence_json
    plan = parse_evidence_json((root / "plan.json").read_bytes())
    source = plan["source"]
    expected = {f"verification-results-{target}-{source['commit']}-{source['attempt']}": target
                for target in plan["targets"]}
    results.mkdir(parents=True, exist_ok=True)
    copied = []
    for archive in sorted((root / "incoming").iterdir()):
        target = expected.get(archive.name)
        if not target or not archive.is_dir() or list(archive.iterdir()) != [archive / target]:
            raise ValueError("Unexpected matrix artifact or target: " + archive.name)
        if (results / target).exists() or target in copied:
            raise ValueError("duplicate evidence path: " + target)
        shutil.move(str(archive / target), str(results / target))
        copied.append(target)
    report = {"schema_version": 1, "root": str(root), "results": str(results), "targets": copied,
              "status": "pass" if copied else "fail"}
    (root / "results-layout.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    result = normalize(args.root, args.results)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
