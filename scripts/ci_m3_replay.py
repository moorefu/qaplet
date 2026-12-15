#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Collect one same-repository PR attempt and invoke the offline M3 evidence reader."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.request

import ci_evidence
from ci_full import NoRedirect, require
from evidence_m3_local_full import same_bytes
import evidence_m3_native as native
import evidence_m3_native_provider as provider
from evidence_store import physical
from input_lock import InputLock
from node_oracle import require_native_host
from workflow_support import git_read, identity, normalized_evidence_path, parse_evidence_json, read_json, write_json


ROOT = Path(__file__).resolve().parents[1]
API = "https://api.github.com/repos"
MAX_JSON = 16 * 1024**2
PAGE_SIZE = 100
MAX_ARTIFACTS = 1000
FULL_TARGETS = ("linux-x64", "win-x64")
FULL_LANES = {"full-mixed": ("mixed", 10000), "soak": ("soak", 3600)}


def actions_number(key):
    value = os.environ[key]
    require(re.fullmatch(r"[1-9][0-9]*", value), "Invalid Actions identity")
    return int(value)


def current_pr(output):
    require(os.environ["GITHUB_ACTIONS"] == "true" and os.environ["GITHUB_EVENT_NAME"] == "pull_request",
            "Only Actions pull_request runs can collect M3 originals")
    repository = os.environ["GITHUB_REPOSITORY"]
    require(re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+", repository)
            and repository.split("/")[1] not in (".", ".."), "Invalid repository")
    repo_id = actions_number("GITHUB_REPOSITORY_ID")
    event_path = output / "pull-request-event.json"
    with Path(os.environ["GITHUB_EVENT_PATH"]).open("rb") as stream:
        raw = stream.read(MAX_JSON + 1)
    require(len(raw) <= MAX_JSON, "PR event exceeds limit")
    event_path.write_bytes(raw)
    event = parse_evidence_json(raw)
    pr = event["pull_request"]
    head, base = pr["head"], pr["base"]
    for repo in (event["repository"], head["repo"], base["repo"]):
        require(repo["full_name"] == repository and type(repo["id"]) is int and repo["id"] == repo_id,
                "Same-repository PR required")
    number = event["number"]
    ref, commit = os.environ["GITHUB_REF"], os.environ["GITHUB_SHA"]
    require(provider.positive(number) and type(pr["number"]) is int and pr["number"] == number
            and ref == f"refs/pull/{number}/merge" and isinstance(head["ref"], str) and head["ref"],
            "Invalid PR merge ref")
    require(all(re.fullmatch(r"[0-9a-f]{40}", sha) for sha in (commit, base["sha"], head["sha"]))
            and pr.get("merge_commit_sha") in (None, commit)
            and git_read(ROOT, "--no-replace-objects", "rev-parse", "HEAD").decode("ascii").strip() == commit,
            "Checkout differs from the submitted merge")
    # Read the object itself, including both parent headers even on a depth-one checkout.
    header = git_read(ROOT, "--no-replace-objects", "cat-file", "commit", commit).split(b"\n\n", 1)[0]
    parents = [line[7:].decode("ascii") for line in header.splitlines() if line.startswith(b"parent ")]
    require(parents == [base["sha"], head["sha"]], "Merge parents differ from PR base/head")
    return {"repository": repository, "repository_id": repo_id, "run_id": actions_number("GITHUB_RUN_ID"),
            "attempt": actions_number("GITHUB_RUN_ATTEMPT"), "ref": ref, "source_commit": commit,
            "pull_request_event": identity(event_path)}, head


def catalog(output, context, token):
    endpoint = f"{API}/{context['repository']}/actions/runs/{context['run_id']}/artifacts"
    headers = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28"}
    opener = urllib.request.build_opener(NoRedirect())
    rows, remaining, total = [], MAX_JSON, None
    for page in range(1, MAX_ARTIFACTS // PAGE_SIZE + 1):
        request = urllib.request.Request(f"{endpoint}?per_page={PAGE_SIZE}&page={page}", headers=headers)
        with opener.open(request, timeout=60) as response:
            raw = response.read(remaining + 1)
        remaining -= len(raw)
        require(remaining >= 0, "Artifact catalog exceeds byte limit")
        (output / f"catalog-page-{page}.json").write_bytes(raw)
        data = parse_evidence_json(raw)
        count, items = data["total_count"], data["artifacts"]
        require(type(count) is int and 0 < count <= MAX_ARTIFACTS and total in (None, count)
                and isinstance(items, list) and len(items) == min(PAGE_SIZE, count - len(rows)),
                "Incomplete or changing artifact catalog")
        total = count
        rows.extend(items)
        if len(rows) == total:
            break
    path = output / "provider-catalog.json"
    if page == 1:
        path.write_bytes(raw)
    else:
        write_json(path, {"total_count": total, "artifacts": rows}, exclusive=True)
    return provider.catalogue_rows(identity(path), output)


def select(context, head, rows):
    commit, attempt = context["source_commit"], context["attempt"]
    suffix = f"-{commit}-{attempt}"
    roles = [*provider.SUPPLIES, *provider.INPUTS, provider.TYPESCRIPT]
    roles.extend(prefix + target for target in provider.TARGETS for prefix in ("m3-native-", "m3-native-oracle-"))
    roles.extend("m3-soak-" + target for target in FULL_TARGETS)
    by_name = {row["name"]: row for row in rows.values()}
    expected = {"id": context["run_id"], "repository_id": context["repository_id"],
                "head_repository_id": context["repository_id"], "head_branch": head["ref"], "head_sha": head["sha"]}
    selected = []
    for role in roles:
        name = role + suffix
        require(name in by_name, "Missing current-attempt original")
        row = by_name[name]
        run = row["workflow_run"]
        require(all(type(run[key]) is type(value) and run[key] == value for key, value in expected.items())
                and all(type(item.get("run_attempt", attempt)) is int and item.get("run_attempt", attempt) == attempt
                        for item in (row, run)), "Artifact belongs to another run or attempt")
        endpoint = f"{API}/{context['repository']}/actions/artifacts/{row['id']}"
        require(row["expired"] is False and row["url"] == endpoint and row["archive_download_url"] == endpoint + "/zip"
                and re.fullmatch(r"sha256:[a-f0-9]{64}", row["digest"]), "Invalid provider metadata")
        selected.append({"id": row["id"], "name": name, "archive": {
            "sha256": row["digest"][7:], "size_bytes": row["size_in_bytes"], "reference": endpoint + "/zip"}})
    return ci_evidence.selection(None, {"schema_version": 1, "artifacts": selected})


def download(output, selected, token):
    directory = output / "archives"
    originals = []
    # Only the shared reference resolver needs the ambient token. It opens signed URLs separately.
    os.environ["GITHUB_TOKEN"] = token
    try:
        for item in selected:
            path = ci_evidence.acquire(item, directory, output / "provider-catalog.json", True)
            originals.append({**item, "archive": {"path": str(path), "sha256": item["archive"]["sha256"],
                                                  "size_bytes": item["archive"]["size_bytes"]}})
    finally:
        os.environ.pop("GITHUB_TOKEN", None)
    return originals


def bound_record(path, reference, expected):
    require(normalized_evidence_path(reference["path"]) == expected, "Unexpected hosted original path")
    provider.checked_identity(path, reference)
    return read_json(path)


def full_lane(directory, context, target, lane_name, mappings, supply):
    mode, requested = FULL_LANES[lane_name]
    lane = read_json(directory / "lane.json")
    native.require_provider_run(lane, context, "Extended workload")
    require((lane["schema"], lane["status"], lane["scope"], lane["target"], lane["source"]) ==
            ("qaplet-m3-ci-lane.v1", "pass", lane_name, target, context["source_commit"])
            and lane["formal_m3"] is False and len(lane["invocations"]) == 2
            and all(type(item["exit_code"]) is int and item["exit_code"] == 0 for item in [lane, *lane["invocations"]]),
            "Failed or mismatched extended lane")
    prefix = native.workspace(lane["lineage"]["path"])
    original = f"{prefix}/{native.RESULTS}/{lane_name}"
    verified = bound_record(directory / "verified.json", lane["result"], original + "/verified.json")
    path = directory / "run/report.json"
    run = bound_record(path, verified["run"], original + "/run/report.json")
    require_native_host(run["host"], target)
    facts = ("os", "cpu", "execution_arch", "execution_mode", "kernel", "page_size")
    require(run["schema"] == "qaplet-node-endurance-run.v1" and run["status"] == "observed"
            and run["scope"] == verified["scope"] == "local" and verified["status"] == "pass"
            and run["mode"] == verified["mode"] == mode and type(run["requested"]) is int
            and run["requested"] == requested and verified["host"] == run["host"]
            and all(lane["host"][key] == run["host"][key] for key in facts)
            and all(verified[key] == run[key] == lane[key] for key in ("source", "sdk", "recipe"))
            and verified["producer"] == run["producer"] and same_bytes(lane["lineage"], run["handoff"]),
            "Extended readback contradicts its lane or original")
    # The Ubuntu producer and the consumer can have different absolute workspaces.
    # The reader stages the authenticated SDK under its m3-ubuntu-supply directory.
    producer = native.workspace(run["handoff"]["path"])
    local = f"{prefix}/{native.SUPPLY}"
    hosted = f"{producer}/{native.SUPPLY}"
    cwd = original + "/run"
    require(normalized_evidence_path(run["cwd"]) == cwd, "Unexpected run directory")
    for source, root in ((cwd, path.parent), (local, supply), (hosted, supply)):
        require(mappings.setdefault(source, root) == root, "Ambiguous hosted path mapping")
    for root, records in ((cwd, [run["driver_snapshot"], run["input"], *run["raw"].values()]),
                          (local, [run[key] for key in ("producer", "host_artifact", "host_source", "fixture", "loader")]),
                          (hosted, [run[key] for key in ("supplier", "archive", "cli")])):
        for record in records:
            if record is not None:
                require(normalized_evidence_path(record["path"]).startswith(root + "/"),
                        "Extended original outside the selected run or supply")
    return identity(path)


def supplement(output, context, extended):
    runs, mappings = {}, {}
    for target, item in zip(FULL_TARGETS, extended, strict=True):
        archive = item["archive"]
        directory = output / target
        ci_evidence.unpack(Path(archive["path"]), directory, native.LIMIT, portable_names=True)
        provider.checked_identity(Path(archive["path"]), archive)
        for lane, (mode, _) in FULL_LANES.items():
            slot = (provider.TARGETS[target][0], mode)
            runs[slot] = full_lane(directory / lane, context, target, lane, mappings, output / "replay/m3-ubuntu-supply")
    selection = {"schema_version": 1, "runs": list(runs.values()),
                 "path_mappings": [{"source": key, "root": str(value)} for key, value in mappings.items()]}
    write_json(output / "local-full.json", selection, exclusive=True)
    return runs


def check_verdict(path, context, manifest, runs, toolchain):
    report = read_json(path)
    verified = report["provider"]
    for key in ("repository", "repository_id", "ref", "run_id", "attempt", "source_commit"):
        require(verified["provider"][key] == context[key], "Unrelated M3 provider")
    require(report["schema"] == "qaplet-m3-strict-native-evidence.v1" and report["status"] == "pass"
            and report["release_ready"] is False and report["product"]["source"] == context["source_commit"]
            and report["product"]["toolchain_archive"] == toolchain
            and verified["status"] == "verified" and verified["selection"] == identity(manifest)
            and verified["artifact_count"] == 16 and verified["provider_catalog"] == identity(manifest.parent / "provider-catalog.json")
            and report["legacy_continuity"]["source"] == context["source_commit"]
            and report["native_evidence"]["status"] == "replayed" and report["native_acceptance"]["status"] == "pass"
            and report["legacy_continuity"]["status"] == report["linux_windows_full"]["status"] == "pass",
            "Strict M3 verdict incomplete or unrelated")
    for section in ("native_evidence", "legacy_continuity"):
        rows = report[section]["targets"]
        require(len(rows) == len(provider.TARGETS) and {row["target"] for row in rows} == set(provider.TARGETS)
                and all(row["status"] == "pass" and not row.get("replay_errors") for row in rows),
                "Incomplete native target coverage")
    workloads = report["linux_windows_full"]["workloads"]
    require(len(workloads) == len(runs) == 4, "Incomplete extended workload coverage")
    remaining = runs.copy()
    for item in workloads:
        slot = (item["host"]["os"], item["mode"])
        require(item["status"] == "pass" and item["scope"] == "local" and item["source"] == context["source_commit"]
                and slot in remaining and item["run"] == remaining.pop(slot),
                "Wrong extended replay original")


def replay(output, receipt, token):
    context, head = current_pr(output)
    receipt.update(source_commit=context["source_commit"], run_id=context["run_id"], attempt=context["attempt"])
    receipt["stage"] = "toolchain"
    archive = provider.selected_file(str(ROOT / ".cache/downloads/cosmocc.zip"), ROOT)
    toolchain = provider.checked_identity(archive, InputLock().component("cosmocc")["archive"])
    receipt["stage"] = "catalog"
    rows, catalog_ref = catalog(output, context, token)
    selected = select(context, head, rows)
    receipt["stage"] = "download"
    originals = download(output, selected, token)
    manifest = output / "provider.json"
    write_json(manifest, {"schema_version": 1, **context, "provider_catalog": catalog_ref,
                          "artifacts": originals[:-2]}, exclusive=True)
    write_json(output / "extended.json", {"schema_version": 1, **context, "provider_catalog": catalog_ref,
                                         "artifacts": originals[-2:]}, exclusive=True)
    receipt["stage"] = "extended"
    runs = supplement(output, context, originals[-2:])
    receipt["stage"] = "reader"
    destination = output / "replay"
    result = subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts/evidence_m3_native.py"), "--repo", str(ROOT),
         "--manifest", str(manifest), "--source-commit", context["source_commit"], "--toolchain-archive", str(archive),
         "--local-full-manifest", str(output / "local-full.json"), "--output-dir", str(destination)],
        cwd=ROOT, env={key: value for key, value in os.environ.items() if key not in ("GITHUB_TOKEN", "GH_TOKEN")},
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    receipt["reader_exit_code"] = result.returncode
    require(result.returncode == 0, "Strict M3 replay failed")
    receipt["stage"] = "verdict"
    verdict = destination / "native-evidence.json"
    check_verdict(verdict, context, manifest, runs, toolchain)
    receipt.update(status="pass", native_evidence=identity(verdict))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    output = parser.parse_args().output_dir.absolute()
    # Never expose the read token to Git, the offline reader, or its descendants.
    token = os.environ.pop("GITHUB_TOKEN", "")
    os.environ.pop("GH_TOKEN", None)
    try:
        require(physical(output).parts == output.parts and output != ROOT / "out"
                and output.is_relative_to(ROOT / "out"), "Fresh physical checkout out/ directory required")
        output.mkdir(parents=True, exist_ok=False)
    except (OSError, ValueError):
        parser.exit(1, "M3 replay requires a new physical directory below checkout out/\n")
    receipt = {"schema_version": 1, "report_kind": "ci-m3-pr-replay", "status": "fail", "stage": "identity",
               "release_ready": False}
    try:
        require(token and token.isascii() and not any(c.isspace() for c in token), "Invalid Actions read token")
        replay(output, receipt, token)
    except Exception as error:
        # Provider exceptions can contain signed URLs or untrusted event text.
        receipt["error_type"] = type(error).__name__
    write_json(output / "receipt.json", receipt, exclusive=True)
    print(f"M3 PR replay {receipt['status']} at {receipt['stage']}")
    return int(receipt["status"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
