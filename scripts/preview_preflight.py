#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline check before creating a preview tag. Never supply a hosted receipt."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

import preview_tag as preview
from tag_routing import git, require, sha
from verification_catalog import load_contracts
from verification_plan import build_semantic_plan, matrix
from verification_runner import _compat_context


def release_plan(version):
    ref = "refs/tags/" + version
    require(preview.route(ref) == "preview", "expected an alpha or beta preview")
    head = git("rev-parse", "HEAD").decode().strip()
    plan = build_semantic_plan(dict(event="push", ref=ref, commit=head, changed_paths=[],
                                    run_context={"GITHUB_REPOSITORY": preview.REPOSITORY}))
    cid = "packaging.release_manifest"
    contract = load_contracts()[cid]
    require(contract.executor == "scripts/preview_tag.py:verify", "missing preview executor")
    targets = [row["target"] for row in matrix(plan)["include"] if cid in row["contracts"]]
    require(sorted(targets) == ["linux-x64", "win-x64"], "missing preview consumer")
    with tempfile.TemporaryDirectory() as folder:
        for target in targets:
            preview.selection(plan, target)
            command, report, _, _ = _compat_context(cid, contract.compatibility, target, "", Path(folder),
                                                    {"plan_path": "plan.json"})
            require(Path(command[1]).resolve() == Path(preview.__file__).resolve()
                    and command[2:] == ["verify", "--plan", "plan.json", "--target", target,
                                        "--report", str(report)], "release executor arguments differ")
    return plan


def inspect(version, target):
    require(os.environ.get("GITHUB_ACTIONS") != "true", "local preview preflight only")
    require(not git("status", "--porcelain").strip(), "use a clean release checkout")
    plan = release_plan(version)
    require(not git("tag", "--list", version).strip(), "tag already exists")
    root = os.environ.get("QAPLET_PREVIEW_ROOT")
    require(root and Path(root).is_dir(), "missing staged preview originals")
    root = Path(root)
    pin = os.environ.get("QAPLET_PREVIEW_PIN", "")
    supplier = {key: os.environ.get("QAPLET_PREVIEW_" + key.upper(), "") for key in ("run_id", "artifact_id")}
    require(all(re.fullmatch("[1-9][0-9]*", value) for value in supplier.values()), "missing supplier configuration")
    approval, runs, cli = preview.read_originals(
        plan, pin, datetime.now(timezone.utc), root / "PREVIEW-ADMISSION.json", root / "RELEASE-MANIFEST.json",
        root / "builder.py", root / "ci", root / "public", before_tag=True)
    observed = preview.version_check(cli, version, target)
    return dict(status="observed", route="preview_preflight", target=target, version=version,
                source=plan["source"], planned_selection=plan["plan_id"], configured_supplier=supplier,
                admission_sha256=pin, original_runs=runs, evidence=preview.release_evidence(approval),
                cli=sha(cli), version_stdout_sha256=observed, cli_smoke=preview.cli_smoke(cli))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--target", required=True, choices=("linux-x64", "win-x64"))
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    root = os.environ.get("QAPLET_PREVIEW_ROOT")
    if root and args.report.resolve().is_relative_to(Path(root).resolve()):
        parser.error("keep the report outside the supplied originals")
    try:
        result = inspect(args.version, args.target)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError,
            zipfile.BadZipFile) as exc:
        result = dict(status="blocked", reason=str(exc), route="preview_preflight")
    result.update(grants_qualification=False, release_ready=False, publish=False)
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
    return int(result["status"] != "observed")


if __name__ == "__main__":
    raise SystemExit(main())
