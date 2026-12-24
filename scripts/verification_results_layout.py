#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Normalize merged Actions artifacts into the gate's explicit results root."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path


TARGET_NAMES = {"linux-x64", "linux-arm64", "darwin-x64", "darwin-arm64", "win-x64"}


def normalize(root: Path, results: Path) -> dict[str, object]:
    results.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for source_root in (root, root / "arm", root / "hosted" / "results"):
        for target in sorted(TARGET_NAMES):
            source = source_root / target
            if not source.is_dir():
                continue
            destination = results / target
            for path in source.rglob("*"):
                if path.is_file() and (destination / path.relative_to(source)).exists():
                    raise ValueError("duplicate evidence path: " + str(path.relative_to(source)))
            shutil.copytree(source, destination, dirs_exist_ok=True)
            if target not in copied:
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
