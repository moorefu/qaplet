#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Stage a private review packet and restore the seven immutable public CI archives."""
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import sys
import tempfile
import urllib.request

import ci_evidence
from preview_tag import REPOSITORY, checked, offline_original, route
from tag_routing import require
from version import tag
from workflow_support import parse_evidence_json


def positive(value):
    return type(value) is int and value > 0


def endpoint(repository, suffix):
    return f"https://api.github.com/repos/{repository}/actions/{suffix}"


def metadata(url):
    request = urllib.request.Request(url, headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]})
    with urllib.request.build_opener(ci_evidence.NoReferenceRedirect()).open(request, timeout=45) as response:
        return parse_evidence_json(response.read())


def check_origin(origin, run, artifact, run_id, artifact_id, pin, now):
    """The supplier is a distinct, first-attempt dispatch, never the product workflow."""
    repo = run["repository"]
    require(repo["full_name"] == origin["repository"] and repo["private"] is True
            and positive(origin["repository_id"]) and repo["id"] == origin["repository_id"]
            and run["id"] == run_id and run["event"] == "workflow_dispatch"
            and run["head_branch"] == "main" and run["head_sha"] == origin["commit"]
            and re.fullmatch("[0-9a-f]{40}", run["head_sha"])
            and positive(origin["workflow_id"]) and run["workflow_id"] == origin["workflow_id"]
            and run["path"] == ".github/workflows/preview-supplier.yml"
            and positive(run["run_attempt"]) and run["run_attempt"] == 1
            and run["status"] == "completed" and run["conclusion"] == "success",
            "unexpected private supplier run")
    source = artifact["workflow_run"]
    require(artifact["id"] == artifact_id and source["id"] == run_id
            and source["repository_id"] == source["head_repository_id"] == repo["id"]
            and source["head_sha"] == run["head_sha"] and artifact["name"] == "preview-" + pin
            and artifact["expired"] is False and now < datetime.fromisoformat(artifact["expires_at"].replace("Z", "+00:00"))
            and re.fullmatch("[0-9a-f]{64}", origin["sha256"]) and artifact["digest"] == "sha256:" + origin["sha256"]
            and positive(artifact["size_in_bytes"]) and artifact["size_in_bytes"] <= 512 * 1024**2,
            "unexpected private supplier artifact")


def fetch(directory, repository, artifact_id, name, size, digest):
    archive = dict(size_bytes=size, sha256=digest,
                   reference=endpoint(repository, f"artifacts/{artifact_id}/zip"))
    return ci_evidence.acquire(dict(id=artifact_id, name=name, archive=archive), directory, None, True)


def supplier(root, pin, now):
    origin = parse_evidence_json(os.environ["QAPLET_PREVIEW_ORIGIN"].encode())
    repo = origin["repository"]
    require(re.fullmatch("moorefu/[a-zA-Z0-9][a-zA-Z0-9_.-]*", repo) and repo.lower() != REPOSITORY,
            "expected an independent supplier")
    ids = [os.environ["QAPLET_PREVIEW_" + key] for key in ("RUN_ID", "ARTIFACT_ID")]
    require(all(re.fullmatch("[1-9][0-9]*", value) for value in ids)
            and ids[0] != os.environ["GITHUB_RUN_ID"], "missing independent supplier IDs")
    run_id, artifact_id = map(int, ids)
    run = metadata(endpoint(repo, f"runs/{run_id}"))
    artifact = metadata(endpoint(repo, f"artifacts/{artifact_id}"))
    check_origin(origin, run, artifact, run_id, artifact_id, pin, now)
    require(not root.exists(), "review directory already exists")
    with tempfile.TemporaryDirectory(dir=root.parent) as folder:
        path = fetch(Path(folder), repo, artifact_id, "review", artifact["size_in_bytes"], origin["sha256"])
        ci_evidence.unpack(path, root, 512 * 1024**2, portable_names=True)
    checked(root / "PREVIEW-ADMISSION.json", pin)


def restore(root, pin, now):
    admission = checked(root / "PREVIEW-ADMISSION.json", pin)
    manifest = checked(root / "RELEASE-MANIFEST.json", admission["original_release_manifest_sha256"])
    commit = os.environ["GITHUB_SHA"]
    require(admission["release_commit"] == manifest["release_commit"] == commit
            and re.fullmatch("[a-f0-9]{40}", commit), "supplier targets another release")
    for event, roles in (("qualification_result", ("m3-ubuntu-sdk", "offline-trial")),
                         ("main_push", ("portable-supply",))):
        source = manifest[event]["source"]
        run, attempt = source["run_id"], source["attempt"]
        require(source["commit"] == commit and source["repository"] == REPOSITORY
                and all(re.fullmatch("[1-9][0-9]*", item) for item in (run, attempt)),
                "invalid original source")
        directory = root / "ci" / run
        directory.mkdir()
        for role in ("verification-plan", "evidence-bundle", *roles):
            name = f"{role}-{commit}-{attempt}"
            replay = manifest["replays"][run]
            if role == "offline-trial":
                path = f"ci/attempts/{run}-{attempt}/{run}-artifacts.json"
                catalog = checked(root / path, manifest["evidence_inventory"][path])
                record = offline_original(catalog, replay, name)
                row = dict(artifact_id=record["id"], sha256=record["digest"][7:], expires_at=record["expires_at"])
            else:
                row = replay["originals"][role]
            artifact_id = row["artifact_id"]
            require(positive(artifact_id), "invalid original artifact ID")
            item = metadata(endpoint(REPOSITORY, f"artifacts/{artifact_id}"))
            require(item["id"] == artifact_id and item["name"] == name and item["expired"] is False
                    and item["workflow_run"]["id"] == int(run) and item["workflow_run"]["head_sha"] == commit
                    and item["expires_at"] == row["expires_at"]
                    and now < datetime.fromisoformat(row["expires_at"].replace("Z", "+00:00"))
                    and positive(item["size_in_bytes"]) and item["digest"] == "sha256:" + row["sha256"],
                    "original archive unavailable or changed")
            verified = fetch(directory, REPOSITORY, artifact_id, name, item["size_in_bytes"], row["sha256"])
            verified.rename(directory / (name + ".zip"))


def main(step):
    env = os.environ
    require(env["GITHUB_ACTIONS"] == "true" and env["GITHUB_EVENT_NAME"] == "push"
            and env["GITHUB_REPOSITORY"] == REPOSITORY and env["GITHUB_REF"] == "refs/tags/" + tag()
            and route(env["GITHUB_REF"]) == "preview", "release preview tag push required")
    if step == "context":
        return
    pin = env["QAPLET_PREVIEW_PIN"]
    require(re.fullmatch("[0-9a-f]{64}", pin) and env["GITHUB_TOKEN"], "missing supplier pin or read access")
    root = Path(env["RUNNER_TEMP"]) / "approved-preview"
    {"supplier": supplier, "originals": restore}[step](root, pin, datetime.now(timezone.utc))


if __name__ == "__main__":
    main(sys.argv[1])
