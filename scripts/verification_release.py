#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Assemble a release candidate from an already verified evidence bundle."""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

from build_ape import BuildError
from release_alpha import check_distribution
from release_checksums import ORIGINALS, verify_rehearsal
from release_version import check_source
from verification_lineage import ProducerManifest, _digest
from verification_model import SCHEMA_VERSION
from verification_plan import build_semantic_plan, matrix
from verification_qualification import SUPPLEMENTS
from workflow_support import parse_evidence_json, git_read, identity


def check_qualification(plan, evidence, commit, run_id, attempt):
    source = plan["source"]
    if (not all((commit, run_id, attempt, source["tree"], source["inputs"]))
            or (source["commit"], source["run_id"], source["attempt"]) != (commit, run_id, attempt)
            or source["repository"] != "moorefu/qaplet" or evidence["source"] != source):
        raise ValueError("qualification source, run or attempt differs")
    body = {key: value for key, value in plan.items() if key not in ("plan_id", "compatibility")}
    if plan["plan_id"] != _digest(body) or evidence["plan_id"] != plan["plan_id"]:
        raise ValueError("mismatched plan")
    full = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="qualification"))
    if any(plan[key] != full[key] for key in ("schema_version", "delivery_intent", "verification_level",
           "execution_mode", "gate_scope", "contracts", "targets", "workloads", "artifacts")):
        raise ValueError("complete qualification plan required")
    expected = {(cid, row["target"]) for row in matrix(plan)["include"] for cid in row["contracts"]}
    expected.update((cid, target) for cid, target, _, _ in SUPPLEMENTS)
    decisions = evidence["decisions"]
    mandatory = {item["id"] for item in plan["contracts"] if item["required"]}
    mandatory.update(cid for cid, *_ in SUPPLEMENTS)
    if (evidence["status"] != "pass" or evidence["gate_scope"] != "qualification"
            or evidence["conclusion"] != "verification_gate" or evidence["release_ready"] is not False
            or evidence["verification_level"] != plan["verification_level"] or evidence["classification_counts"] != {}
            or any(evidence[key] != [] for key in ("failures", "required_failures", "optional_failures",
                   "qualification_failures", "release_failures", "unknown", "not_implemented",
                   "workflow_orchestration_failure"))
            or len(decisions) != len(expected) or any(row["status"] != "pass" for row in decisions)
            or {(row["contract_id"], row["target"]) for row in decisions} != expected
            or any(row["required"] is not (row["contract_id"] in mandatory) for row in decisions)
            or evidence["required"] != [row for row in evidence["decisions"] if row["required"]]
            or evidence["required_pass"] != len(evidence["required"])):
        raise ValueError("incomplete or failed qualification decisions")


def acquire(args, run):
    import ci_evidence
    from ci_m3_replay import select
    from evidence_m3_native_provider import SUPPLIES, catalogue_rows
    if (run["repository"]["full_name"] != "moorefu/qaplet" or run["path"] != ".github/workflows/ci.yml"
            or str(run["id"]) != args.run_id or str(run["run_attempt"]) != args.attempt
            or run["status"] != "completed" or run["conclusion"] != "success"
            or run["event"] not in ("workflow_dispatch", "pull_request")):
        raise ValueError("successful qualification attempt required")
    context = dict(repository=run["repository"]["full_name"], repository_id=run["repository"]["id"],
                   run_id=run["id"], attempt=run["run_attempt"])
    if run["event"] == "workflow_dispatch":
        context["dispatch_event"] = True
    head = dict(ref=run["head_branch"], sha=run["head_sha"])
    names = [f"{role}-{args.commit}-{args.attempt}" for role in ("evidence-bundle", SUPPLIES[1])]
    rows, _ = catalogue_rows(identity(args.catalog.resolve()), args.catalog.resolve().parent, unique_names=set(names))
    selected = select(context, head, rows, names)
    for item, destination in zip(selected, (args.plan.parent, args.sdk), strict=True):
        path = ci_evidence.acquire(item, Path(".cache/downloads/ci"), args.catalog, True)
        ci_evidence.unpack(path, destination, 8 * 1024**3)
    return selected


def assemble(plan, gate, args, run, selected):
    check_qualification(plan, gate, args.commit, args.run_id, args.attempt)
    if not args.rehearse:
        raise ValueError("independent release manifest evidence is required")
    source = plan["source"]
    repo = Path(__file__).resolve().parents[1]
    if (git_read(repo, "rev-parse", "HEAD").decode().strip() != args.commit or
            git_read(repo, "rev-parse", "HEAD^{tree}").decode().strip() != source["tree"]):
        raise ValueError("checkout differs from qualified source")
    if run["event"] != source["event"] or run["head_sha"] != source["head"]:
        raise ValueError("qualification provider head or event differs")
    facts = check_source()
    if facts["version"] != args.version:
        raise ValueError("version differs from checkout")
    supply = ProducerManifest(args.plan.parent / "hosted/manifest.json", args.commit, plan["plan_id"])
    supply.verify_plan(plan)
    lineage = parse_evidence_json((args.plan.parent / "lineage.json").read_bytes())
    if (lineage["required_checks_pass"] is not True or lineage["source_commit"] != args.commit
            or lineage["manifest_file_sha256"] != supply.file_sha or lineage["manifest_sha256"] != supply.signature):
        raise ValueError("independent producer lineage differs")
    raw = (args.sdk / "build.json").read_bytes()
    build = parse_evidence_json(raw)
    ci = build["ci"]
    if (build["status"] != "pass" or build["sdk_recipe"]["git_commit"] != args.commit
            or (ci["commit"], ci["run_id"], ci["run_attempt"]) != (args.commit, args.run_id, args.attempt)):
        raise ValueError("SDK producer differs from qualification")
    if build["sdk"]["abi_version"] != facts["sdk_abi"]:
        raise ValueError("SDK producer ABI differs from public header")
    check_distribution(build, args.sdk / "artifacts", facts)
    supply.verify_inputs([dict(path="sdk/build.json", sha256=hashlib.sha256(raw).hexdigest(),
                               size_bytes=len(raw)),
                          *(dict(path="sdk/artifacts/" + name, **facts[role]) for role, name in ORIGINALS)])
    manifest = dict(schema_version=SCHEMA_VERSION, artifact_kind="rehearsal",
                    version=args.version, source=plan["source"], plan_id=plan["plan_id"], gate_sha256=_digest(gate),
                    supply_sha256=supply.file_sha, files={name: facts[role] for role, name in ORIGINALS},
                    sdk_abi=facts["sdk_abi"], originals=selected, release_ready=False)
    manifest["manifest_sha256"] = _digest(manifest)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "SHA256SUMS").write_bytes("".join(
        f"{item['sha256']}  {name}\n" for name, item in manifest["files"].items()).encode("ascii"))
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    verify_rehearsal(args.output, args.sdk, source, selected)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("assemble",))
    parser.add_argument("--rehearse", action="store_true", help="Check the supplied SDK without release admission")
    parser.add_argument("--version", required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        args.sdk = args.output.parent / "sdk"
        args.plan = args.output.parent / "bundle/plan.json"
        run = parse_evidence_json(args.run.read_bytes())
        selected = acquire(args, run)
        plan = parse_evidence_json(args.plan.read_bytes())
        gate = parse_evidence_json(args.plan.with_name("gate.json").read_bytes())
        manifest = assemble(plan, gate, args, run, selected)
        result = dict(status="pass", artifact_kind=manifest["artifact_kind"], release_ready=False,
                      manifest_sha256=manifest["manifest_sha256"])
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(result))
        return 0
    except (BuildError, OSError, ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile) as error:
        result = {"status": "fail", "reason": str(error)}
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
