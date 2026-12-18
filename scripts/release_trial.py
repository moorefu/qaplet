#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Supply the Windows trial from a reviewed main manifest and a pinned Actions artifact."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

from ci_evidence import members
from input_lock import exact_hash
from workflow_support import identity, parse_evidence_json

REPOSITORY = "moorefu/qaplet"
FILES = {"qaplet.com": "CLI_SHA", "commander.qjb": "QJB_SHA", "my-app.com": "APP_SHA"}
NUMBER = r"(?:0|[1-9][0-9]*)"
PART = rf"(?:{NUMBER}|[0-9A-Za-z-]*[A-Za-z-][0-9A-Za-z-]*)"
VERSION = rf"{NUMBER}\.{NUMBER}\.{NUMBER}(?:-{PART}(?:\.{PART})*)?"


def candidate(version, commit):
    if not re.fullmatch(VERSION, version):
        raise ValueError("Invalid release version")
    exact_hash(commit, 40)
    path = Path("docs/releases") / ("v" + version) / "trial.json"
    manifest = parse_evidence_json(path.read_bytes())
    if (set(manifest) != {"source_commit", "version", "run_id", "artifact_id", "archive", "files"}
            or manifest["source_commit"] != commit or manifest["version"] != version
            or set(manifest["files"]) != FILES.keys()):
        raise ValueError("Frozen candidate identity or file set differs")
    for key in ("run_id", "artifact_id"):
        if type(manifest[key]) is not int or manifest[key] <= 0:
            raise ValueError("Invalid frozen " + key)
    for item in (manifest["archive"], *manifest["files"].values()):
        if (set(item) != {"size_bytes", "sha256"} or type(item["size_bytes"]) is not int
                or item["size_bytes"] <= 0):
            raise ValueError("Invalid frozen file identity")
        exact_hash(item["sha256"])
    return manifest


def download(manifest, archive):
    endpoint = f"repos/{REPOSITORY}/actions/artifacts/{manifest['artifact_id']}"
    api = ["gh", "api", "--hostname", "github.com"]
    row = parse_evidence_json(subprocess.check_output([*api, endpoint]))
    repo_id = int(os.environ["GITHUB_REPOSITORY_ID"])
    expected_run = dict(id=manifest["run_id"], head_sha=manifest["source_commit"],
                        repository_id=repo_id, head_repository_id=repo_id)
    run = row["workflow_run"]
    if (type(row["id"]) is not int or row["id"] != manifest["artifact_id"] or row["expired"] is not False
            or any(type(run.get(k)) is not type(v) or run[k] != v for k, v in expected_run.items())
            or row["digest"] != "sha256:" + manifest["archive"]["sha256"]
            or type(row["size_in_bytes"]) is not int or row["size_in_bytes"] != manifest["archive"]["size_bytes"]):
        raise ValueError("Actions artifact origin, expiry or archive identity differs")
    print(f"Actions run {run['id']} artifact {row['id']}")
    with archive.open("xb") as output:
        subprocess.run([*api, endpoint + "/zip"], stdout=output, check=True)


def check(path, expected):
    actual = identity(path)
    if any(actual[key] != expected[key] for key in ("size_bytes", "sha256")):
        raise ValueError("Frozen bytes differ: " + path.name)
    print(actual["sha256"], path.name)


def supply(archive, manifest):
    check(archive, manifest["archive"])
    directory = Path("supply")
    directory.mkdir()
    with zipfile.ZipFile(archive) as kit:
        if sorted(kit.namelist()) != sorted(FILES):
            raise ValueError("Expected exactly one each of " + ", ".join(FILES))
        maximum = sum(item["size_bytes"] for item in manifest["files"].values())
        for item in members(kit, maximum, portable_names=True):
            name = item.filename
            expected = manifest["files"][name]
            if item.file_size != expected["size_bytes"]:
                raise ValueError("Wrong-sized member: " + name)
            path = directory / name
            with kit.open(name) as source, path.open("xb") as output:
                shutil.copyfileobj(source, output)
            check(path, expected)


def main():
    version, commit = os.environ["TRIAL_VERSION"], os.environ["TRIAL_COMMIT"]
    manifest = candidate(version, commit)
    print(f"Release v{version} at {commit}")
    with tempfile.TemporaryDirectory() as temp:
        archive = Path(temp) / "artifact.zip"
        download(manifest, archive)
        supply(archive, manifest)
    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as env:
        print("TRIAL_VERSION=" + version, file=env)
        for name, key in FILES.items():
            print(key + "=" + manifest["files"][name]["sha256"], file=env)


if __name__ == "__main__":
    main()
