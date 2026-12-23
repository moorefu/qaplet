#!/usr/bin/env python3
"""Compatibility adapter for the first migrated public C consumers.

The adapter owns the translation boundary from the historical public-C build
and replay scripts to one semantic executor receipt.  It does not select a
stage or create a second producer.  The portable verification supply remains
the only producer input.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Mapping

from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
LANES = {"format-c", "json-c", "exit-finish-c"}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _copy_file(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise ValueError("required portable producer file is missing: " + str(source))
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


def prepare_supply(portable_root: Path, output: Path) -> Path:
    """Create a disposable compatibility view without rebuilding product bytes."""
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    sdk_source = portable_root / "sdk"
    if not sdk_source.is_dir():
        raise ValueError("portable producer SDK directory is missing: " + str(sdk_source))
    shutil.copytree(sdk_source, output / "sdk")
    _copy_file(portable_root / "core/build-info.json", output / "startup/build-info.json")
    _copy_file(portable_root / "loaders.json", output / "loaders/helpers.json")
    for source in (portable_root / "loaders").glob("ape-*"):
        if source.is_file():
            _copy_file(source, output / "loaders" / source.name)
    _copy_file(portable_root / "core/artifacts/ape-aarch64.elf", output / "official-arm64/ape-aarch64.elf")
    return output


def _lineage(supply: Path, source_commit: str) -> dict[str, Any]:
    producer = json.loads((supply / "sdk/build.json").read_text(encoding="utf-8"))
    return {
        "schema": "qaplet-m3-ci-supply.v1",
        "status": "pass",
        "source": source_commit,
        "recipe": producer["sdk_recipe"]["sha256"],
        "sdk": producer["sdk"]["sha256"],
        "workspace": str(ROOT),
        "supplier": identity(supply / "sdk/build.json"),
        "archive": identity(supply / "sdk/artifacts/qaplet-sdk.zip"),
        "primary_artifacts": [identity(supply / "sdk/artifacts/qaplet.com")],
        "input_lock": identity(ROOT / "toolchains/qaplet.lock.json"),
        "bootstrap": identity(supply / "startup/build-info.json"),
        "loaders": identity(supply / "loaders/helpers.json"),
        "official_arm_loader": identity(supply / "official-arm64/ape-aarch64.elf"),
        "replay": {},
    }


def _statuses(value: Any, prefix: str = "") -> dict[str, str]:
    result: dict[str, str] = {}
    if isinstance(value, Mapping):
        if isinstance(value.get("status"), str) and prefix:
            result[prefix] = value["status"]
        for key, child in value.items():
            if key in {"status", "reason"}:
                continue
            child_prefix = f"{prefix}.{key}" if prefix else str(key)
            result.update(_statuses(child, child_prefix))
    return result


def _artifact_lineage(manifest: Path, raw_report: Path, supply: Path, source_commit: str, lane: str) -> dict[str, Any]:
    manifest_value = json.loads(manifest.read_text(encoding="utf-8"))
    raw_identity = identity(raw_report) if raw_report.is_file() else {"path": str(raw_report), "status": "missing"}
    consumed = [identity(manifest), identity(supply / "sdk/build.json"), identity(supply / "sdk/artifacts/qaplet-sdk.zip")]
    artifacts = []
    lane_dir = supply / "sdk" / {"format-c": "node-format", "json-c": "node-format", "exit-finish-c": "node-exit"}[lane]
    for path in sorted(lane_dir.glob("**/*")) if lane_dir.exists() else []:
        if path.is_file():
            artifacts.append(identity(path))
    return {"manifest_sha256": manifest_value.get("manifest_sha256", ""), "source_commit": source_commit,
            "lane": lane, "raw_report": raw_identity, "artifacts": artifacts,
            "consumed_inputs": consumed}


def execute(args: argparse.Namespace) -> int:
    if args.lane not in LANES:
        raise ValueError("unsupported migrated public C lane: " + args.lane)
    portable_root = args.portable_root.resolve()
    manifest = args.producer_manifest.resolve()
    work = args.work_dir.resolve()
    supply = prepare_supply(portable_root, work / "supply")
    lineage = _lineage(supply, args.source_commit)
    manifest_value = json.loads(manifest.read_text(encoding="utf-8"))
    lineage["manifest_sha256"] = manifest_value.get("manifest_sha256", "")
    lineage_path = supply / "lineage.json"
    lineage_path.write_text(json.dumps(lineage, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    raw_output = work / "lane"
    build = [sys.executable, str(ROOT / "scripts/m3_ci.py"), "build-" + args.lane,
             "--supply", str(supply), "--commit", args.source_commit]
    build_run = subprocess.run(build, cwd=ROOT, capture_output=True, text=True, check=False)
    raw_report = supply / "sdk" / {"format-c": "node-format", "json-c": "node-format", "exit-finish-c": "node-exit"}[args.lane] / "build.json"
    run_command = [sys.executable, str(ROOT / "scripts/m3_ci.py"), "run", "--lane", args.lane,
                   "--supply", str(supply), "--commit", args.source_commit, "--target", args.target,
                   "--runner", args.runner_label, "--output", str(raw_output)]
    run_process = None
    if build_run.returncode == 0:
        run_process = subprocess.run(run_command, cwd=ROOT, capture_output=True, text=True, check=False)
    if run_process is not None:
        raw_candidates = sorted(raw_output.glob("*.json"))
        if raw_candidates:
            raw_report = raw_candidates[0]
    status = "pass" if run_process is not None and run_process.returncode == 0 else "fail"
    reason = "public C consumer passed" if status == "pass" else "public C compatibility executor failed"
    if build_run.returncode != 0:
        reason = "public C consumer build failed"
    raw = {}
    if raw_report.is_file():
        try:
            raw = json.loads(raw_report.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            status, reason = "fail", "public C raw report is not valid JSON"
    if raw.get("status") not in {None, "pass"}:
        status, reason = "fail", str(raw.get("reason", "public C raw report failed"))
    result = {"status": status, "reason": reason, "cases": _statuses(raw.get("replay", {})),
              "input_digest": hashlib.sha256(json.dumps({"manifest": lineage["manifest_sha256"],
                                                           "source_commit": args.source_commit, "lane": args.lane,
                                                           "target": args.target}, sort_keys=True).encode()).hexdigest(),
              "artifact_lineage": _artifact_lineage(manifest, raw_report, supply, args.source_commit, args.lane),
              "raw_report": str(raw_report), "build_command": build, "run_command": run_command}
    if build_run.stdout:
        result["build_stdout"] = build_run.stdout
    if build_run.stderr:
        result["build_stderr"] = build_run.stderr
    if run_process is not None:
        if run_process.stdout:
            result["run_stdout"] = run_process.stdout
        if run_process.stderr:
            result["run_stderr"] = run_process.stderr
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0 if status == "pass" else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("run",))
    parser.add_argument("--lane", required=True)
    parser.add_argument("--portable-root", type=Path, required=True)
    parser.add_argument("--producer-manifest", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--runner-label", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        return execute(args)
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps({"status": "blocked", "reason": str(error), "cases": {}}) + "\n",
                               encoding="utf-8")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
