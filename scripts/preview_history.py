#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Read the two historical preview decisions without issuing a gate receipt."""
import argparse
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from preview_tag import ALPHA3_COMMIT, REPOSITORY, checked, file_digest, git, identity, require, selection, sha, version_check
from tag_routing import check_runs, inventory
from workflow_support import parse_evidence_json


# Provider evidence ZIPs and separately retained admissions. These are immutable
# historical observations and are never consulted by the live tag executor.
ORIGINALS = {
    "v0.3.0-alpha.2": (
        "52065120164", 17960265408, "0cebd28b5e57e054fbf713c5ea881c5982604ab5f5ab9927de7426a86140466c",
        "9216f8eb6ac0c9705b1ba0af145c40208de9f842809fc02f28ae6317beddf642"),
    "v0.3.0-alpha.3": (
        "52107140061", 17977840333, "83dc677b728f74932fc9e4301bddca9969fecf5a8c443d25ab5d82fb8eb05593",
        "8091f1f17cdd97ea212cf7e0731c89d143a019003925f2b2f66e9fcb88905465"),
}
CONTRACT = "packaging.release_manifest"
MISSING = "contract has no migrated real executor"


def frozen_plan_time(catalog, source):
    """Observe Alpha.3 when its tag plan was recorded in the digest-pinned bundle."""
    name = f"verification-plan-{source['commit']}-{source['attempt']}"
    item, = [row for row in catalog["artifacts"] if row["name"] == name]
    run = item["workflow_run"]
    require(str(run["id"]) == source["run_id"] and run["head_sha"] == source["commit"]
            and "refs/tags/" + run["head_branch"] == source["ref"] and item["expired"] is False,
            "different historical plan provider")
    instant = datetime.strptime(item["created_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    require(instant < datetime.fromisoformat(item["expires_at"].replace("Z", "+00:00")), "expired tag plan")
    return instant


def failed_tag(version, ci):
    run, artifact_id, digest, _ = ORIGINALS[version]
    attempt = ci / "attempts" / (run + "-1")
    record = parse_evidence_json((attempt / (run + ".json")).read_bytes())
    require(record["repository"]["full_name"] == REPOSITORY and record["path"] == ".github/workflows/ci.yml"
            and record["event"] == "push" and record["head_branch"] == version
            and record["status"] == "completed" and record["conclusion"] == "failure"
            and record["id"] == int(run) and record["run_attempt"] == 1, "not the historical tag failure")
    catalog = parse_evidence_json((attempt / (run + "-artifacts.json")).read_bytes())
    item, = [a for a in catalog["artifacts"] if a["id"] == artifact_id]
    name = "evidence-bundle-" + record["head_sha"] + "-1"
    require(item["name"] == name and item["digest"] == "sha256:" + digest
            and item["workflow_run"]["id"] == int(run), "different tag provider")
    path = ci / run / (name + ".zip")
    require(file_digest(path) == digest and path.stat().st_size == item["size_in_bytes"], "changed tag evidence")
    with zipfile.ZipFile(path) as archive:
        def read(name):
            return parse_evidence_json(archive.read(name))

        gate, plan = read("gate.json"), read("plan.json")
        source = plan["source"]
        require(gate["plan_id"] == plan["plan_id"] and gate["source"] == source
                and source["run_id"] == run and source["attempt"] == "1"
                and source["ref"] == "refs/tags/" + version and source["commit"] == record["head_sha"]
                and gate["status"] == "fail" and gate["release_ready"] is False
                and gate["required_pass"] == 181 and len(gate["required"]) == 183
                and len(gate["failures"]) == 2, "historical verdict differs")
        for platform in ("linux-x64", "win-x64"):
            selection(plan, platform)
            failed, = [r for r in gate["failures"] if r["target"] == platform]
            row = read(f"results/{platform}/{platform}-packaging_release_manifest.json")
            require(row["contract_id"] == failed["contract_id"] == CONTRACT and failed["blocking"] is True
                    and row["status"] == failed["status"] == "blocked" and row["target"] == platform
                    and row["conclusion"] == failed["reason"] == MISSING, "missing blocked receipt")
        observed = frozen_plan_time(read("provider-catalog.json"), source) if version == "v0.3.0-alpha.3" else None
    return plan, gate["failures"], observed


def ecosystem(plan, target, root, pin):
    admission = checked(root / "admit-archive.json", pin)
    data = root / "archive"
    raw = (data / "RELEASE-MANIFEST.json").read_bytes()
    require(admission["status"] == "PREVIEW_ADMISSION_PASSED" and admission["release_ready"] is False
            and admission["publish_authorized"] is False and sha(raw) == admission["manifest_sha256"],
            "unapproved ecosystem preview")
    m = parse_evidence_json(raw)
    version = m["release_version"]
    facts = identity(version, m["release_commit"], m["product_source_commit"], m["qualified_merge_commit"])
    require(version == "v0.3.0-alpha.2" and m["artifact_sha256"] == admission["artifact_sha256"]
            and m["release_commit"] == admission["release_commit"] == plan["source"]["commit"]
            and m["source_tree"] == facts["tree"] and m["parents"] == [facts["base"], m["product_source_commit"]]
            and all(plan["source"][k] == facts[k] for k in ("workflow", "tree", "inputs")), "different source")
    inputs = parse_evidence_json((data / "inputs.json").read_bytes())
    runs = {}
    for name, item in m["evidence_inventory"]["originals"].items():
        path = data / inputs[name]
        require(path.resolve().is_relative_to((data / "originals").resolve())
                and file_digest(path) == item["sha256"], "different original " + name)
        if name in ("main", "qualification"):
            runs[name] = path.read_bytes()
    check_runs(m, runs)
    require(file_digest(data / "candidate/qaplet-sdk-0b34c5e0.zip") == m["sdk_sha256"],
            "different historical product SDK")
    public = data / "public"
    require({p.name for p in public.iterdir()} == set(m["attachments"]), "changed ecosystem attachments")
    inventory(version, raw, public)
    with zipfile.ZipFile(public / ("qaplet-" + version[1:] + ".zip")) as archive:
        cli = archive.read("qaplet.com")
        require(sha(cli) == m["programs"]["qaplet.com"], "different CLI")
    return dict(manifest=sha(raw), checksum=m["attachments"]["SHA256SUMS"], sbom=m["attachments"]["SBOM.json"],
                artifact=m["artifact_sha256"], sdk=m["sdk_sha256"]), version_check(cli, version, target)


def desktop(plan, target, root, pin, product_sdk, network_supply, observed):
    # The SDK checks its three generated version inputs against the verifier checkout.
    # Keep the original package verifier and all its source inputs together.
    commit = ALPHA3_COMMIT
    require(plan["source"]["commit"] == commit, "wrong historical verifier source")
    reader = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as folder:
        snapshot = Path(folder)
        with zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", commit))) as source:
            source.extractall(snapshot)
        # The pinned tag lacks preview_tag.py. Load today's reader after the
        # original SDK and native contract modules on this process's search path.
        command = """
import importlib.util, json, sys
from datetime import datetime
from pathlib import Path
sys.path[:0] = sys.argv[1:3]
# The original SDK verifier uses the tag's own Network version. Only
# preview_tag needs the current detached network archive reader.
import ci_network as pinned
spec = importlib.util.spec_from_file_location("ci_network", Path(sys.argv[2]) / "ci_network.py")
reader = importlib.util.module_from_spec(spec)
sys.modules["ci_network"] = reader
spec.loader.exec_module(reader)
from preview_tag import evaluate
sys.modules["ci_network"] = pinned
import sdk
if sdk.ROOT.resolve() != Path(sys.argv[1]).parent.resolve() or pinned.ROOT != sdk.ROOT:
    raise ValueError("unexpected SDK reader")
# evaluate enforces completion <= observation < expiry on the original evidence.
result = evaluate(json.load(sys.stdin), sys.argv[3], Path(sys.argv[4]), sys.argv[5], datetime.fromisoformat(sys.argv[8]),
                  product_sdk=Path(sys.argv[6]), network_supply=Path(sys.argv[7]))
print(json.dumps({k: result[k] for k in ("evidence", "version_stdout_sha256", "cli_smoke")}))
"""
        raw = subprocess.check_output([sys.executable, "-IB", "-c", command, str(snapshot / "scripts"),
                                       str(reader), target, str(root.resolve()), pin, str(product_sdk),
                                       str(network_supply), observed.isoformat()], input=json.dumps(plan).encode())
        return parse_evidence_json(raw)


def observe(version, target, ci, root, product_sdk=None, network_supply=None):
    require(os.environ.get("GITHUB_ACTIONS") != "true", "local historical observation only")
    plan, failures, observed = failed_tag(version, ci)
    run, artifact_id, digest, pin = ORIGINALS[version]
    if version == "v0.3.0-alpha.2":
        evidence, output = ecosystem(plan, target, root, pin)
        smoke = None
    else:
        require(product_sdk is not None and network_supply is not None, "missing historical SDK or network kit")
        local = desktop(plan, target, root, pin, product_sdk, network_supply, observed)
        evidence, output = local["evidence"], local["version_stdout_sha256"]
        smoke = local["cli_smoke"]
    return dict(status="observed", route="historical_replay", historical_gate="fail", tag=version,
                historical_as_of=observed.isoformat() if observed else None,
                source=plan["source"], plan_id=plan["plan_id"], failures=failures, target=target,
                original=dict(run_id=run, artifact_id=artifact_id, sha256=digest), admission_sha256=pin,
                evidence=evidence, local_version_stdout_sha256=output, local_cli_smoke=smoke,
                grants_qualification=False, release_ready=False, publish=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", choices=ORIGINALS, required=True)
    parser.add_argument("--target", choices=("linux-x64", "win-x64"), required=True)
    parser.add_argument("--ci", required=True, type=Path)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--product-sdk", type=Path)
    parser.add_argument("--network-supply", type=Path)
    args = parser.parse_args()
    try:
        result = observe(args.tag, args.target, args.ci, args.root, args.product_sdk, args.network_supply)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError,
            zipfile.BadZipFile) as error:
        result = dict(status="blocked", reason=str(error), release_ready=False, publish=False)
    with args.report.open("x", encoding="utf-8") as report:
        json.dump(result, report, sort_keys=True, indent=2)
    raise SystemExit(0 if result["status"] == "observed" else 1)
