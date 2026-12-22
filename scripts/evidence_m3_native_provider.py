#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Verify a selected M3 native GitHub artifact set entirely from local originals."""
import argparse
from collections import Counter
import hashlib
import json
import lzma
import os
from pathlib import Path
import re
import stat
import subprocess
import zipfile
import zlib

from ci_evidence import matches, members, selection, unpack
from evidence_store import metadata, physical
from node_oracle import TARGETS
from workflow_support import identity, normalized_evidence_path, parse_evidence_json, read_json

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ".github/workflows/m3-acceptance.yml"
TAIL = "-${{ github.sha }}-${{ github.run_attempt }}"
NATIVE = "m3-native-${{ matrix.target }}"
ORACLE = "m3-native-oracle-${{ matrix.target }}"
SUPPLIES = ("m3-ubuntu-supply", "m3-ubuntu-sdk", "m3-ubuntu-c-supply")
INPUTS = ("m3-oracle-inputs", "m3-npm-inputs")
LOCAL_CLI_SUPPLIES = SUPPLIES[:2] + INPUTS
TYPESCRIPT = "m3-typescript-inputs"
LOADER_BUNDLE = "m3-loader-bundle"
ORACLE_LOCK = "toolchains/node-oracle.lock.json"
RC_TAG = re.compile(r"refs/tags/(v[^/]*(?:rc|RC)[^/]*)")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def positive(value):
    return type(value) is int and value > 0


def reviewed_git(repository, error, *arguments):
    require(not str(repository).replace("\\", "/").startswith("//"), "Reviewed Git repository must be local")
    repo = physical(repository)
    result = subprocess.run(
        ["git", "--no-replace-objects", "-c", "safe.directory=" + str(repo),
         "-C", str(repo), *arguments],
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""},
        capture_output=True, timeout=30,
    )
    require(result.returncode == 0, error)
    return result.stdout


def reviewed_object(repository, kind, revision, error):
    return reviewed_git(repository, error, "cat-file", kind, revision)


def workflow_roles(repository, commit):
    raw = reviewed_object(repository, "blob", f"{commit}^{{commit}}:{WORKFLOW}",
                          "Reviewed M3 workflow is absent from local Git")
    jobs = json.loads(raw)["jobs"]

    def uploads(job):
        return Counter(step["with"]["name"] for step in jobs[job]["steps"]
                       if step.get("uses", "").startswith("actions/upload-artifact@"))

    supplier, oracle, native = (uploads(job) for job in ("supply", "oracle-inputs", "native"))
    required_inputs = INPUTS
    if (TYPESCRIPT + TAIL in oracle or "typescript-artifact-id" in jobs["oracle-inputs"].get("outputs", {})
            or any(step.get("id") == "download-typescript" for step in jobs["native"]["steps"])):
        required_inputs += (TYPESCRIPT,)
    # New workflows acquire npm in supply for the preview. Historical workflows
    # uploaded it from oracle-inputs. Bind the role to the reviewed job output.
    npm = INPUTS[1]
    moved = "npm-artifact-id" in jobs["supply"].get("outputs", {})
    require(not moved or "npm-artifact-id" not in jobs["oracle-inputs"].get("outputs", {}),
            "Ambiguous npm supply output")
    owner, other = (supplier, oracle) if moved else (oracle, supplier)
    require(owner[npm + TAIL] == 1 and not other[npm + TAIL], "Expected exactly one reviewed npm upload")
    for declarations, roles in ((supplier, SUPPLIES), (oracle, set(required_inputs) - {npm}), (native, (NATIVE, ORACLE))):
        require(all(declarations[role + TAIL] == 1 for role in roles),
                "Reviewed M3 workflow lacks unique required provider uploads")
    targets = jobs["native"]["strategy"]["matrix"]["include"]
    require(Counter(row["target"] for row in targets) == Counter(TARGETS.keys()),
            "Reviewed M3 workflow must declare exactly the five native targets")
    oracle_upload, = (step["with"] for step in jobs["oracle-inputs"]["steps"]
                      if step.get("uses", "").startswith("actions/upload-artifact@")
                      and step["with"]["name"] == INPUTS[0] + TAIL)
    lock_uploaded = any(path.strip() == ORACLE_LOCK for path in oracle_upload.get("path", "").splitlines())
    return SUPPLIES + required_inputs, hashlib.sha256(raw).hexdigest(), lock_uploaded


def loader_bundle_declared(repository, commit):
    """Return whether the reviewed workflow publishes the strict loader bundle."""
    try:
        raw = reviewed_object(repository, "blob", f"{commit}^{{commit}}:{WORKFLOW}",
                             "Reviewed M3 workflow is absent from local Git")
        jobs = json.loads(raw)
    except (OSError, ValueError, TypeError, KeyError, AssertionError, subprocess.TimeoutExpired):
        return False
    return any(
        step.get("uses", "").startswith("actions/upload-artifact@")
        and step.get("with", {}).get("name") == LOADER_BUNDLE + TAIL
        for job in jobs.get("jobs", {}).values()
        for step in job.get("steps", [])
    )


def selected_file(value, base, *, basename=None, allow_missing=False):
    string = normalized_evidence_path(value)
    spelling = value.replace("\\", "/")
    require(spelling == string and not spelling.startswith("//") and
            all(part not in ("", ".") for part in spelling.removeprefix("/").split("/")),
            "Provider input path alias or nonlocal path rejected: " + spelling)
    raw = Path(string)
    candidate = raw if raw.is_absolute() else base / raw
    require(not raw.drive or raw.is_absolute(), "Provider input requires a physical local path")
    require(all(":" not in part and not part.endswith((".", " ")) for part in raw.parts
                if part != raw.anchor), "Provider input path alias rejected")
    path = physical(candidate)
    require(path.parts == candidate.absolute().parts and (basename is None or path.name == basename),
            "Provider input path/name alias or mismatch: " + str(candidate))
    try:
        info = path.lstat()
    except FileNotFoundError:
        if allow_missing:
            return path
        raise
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
            "Provider input requires an unaliased regular file: " + str(path))
    return path


def checked_identity(path, expected):
    size = expected["size_bytes"]
    require(positive(size) and path.stat().st_size == size,
            "Provider original size mismatch: " + path.name)
    actual = identity(path)
    require(actual["sha256"] == expected["sha256"] and actual["size_bytes"] == size,
            "Provider original SHA-256/size mismatch: " + path.name)
    return actual


def freeze_source(repository, commit, output):
    archive = output / "product-source.zip"
    with archive.open("xb") as stream:
        result = subprocess.run(
            ["git", "--no-replace-objects", "-c", "safe.directory=" + str(repository),
             "-C", str(repository), "archive", "--format=zip", commit],
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""},
            stdout=stream, stderr=subprocess.PIPE, timeout=60,
        )
    require(result.returncode == 0, "Could not read the exact product source from local Git")
    source = output / "product"
    unpack(archive, source, 8 * 1024**3)
    return source


def original_bytes(reference, base, label):
    path = selected_file(reference["path"], base)
    original = checked_identity(path, reference)
    raw = path.read_bytes()
    require(len(raw) == original["size_bytes"] and hashlib.sha256(raw).hexdigest() == original["sha256"],
            f"Provider {label} changed during verification")
    return raw, original


def original_json(reference, base, label):
    raw, original = original_bytes(reference, base, label)
    return parse_evidence_json(raw), original


def catalogue_rows(reference, base, *, allow_repeated_names=False, unique_names=None):
    catalogue, original = original_json(reference, base, "catalogue")
    rows = catalogue["artifacts"]
    require(isinstance(rows, list) and type(catalogue["total_count"]) is int
            and len(rows) == catalogue["total_count"], "Provider catalogue is incomplete")
    ids, names = {}, {}
    reason = "Duplicate or invalid provider catalogue identity"
    for row in rows:
        number, name = row["id"], row["name"]
        require(positive(number) and number not in ids and isinstance(name, str) and name, reason)
        folded = name.casefold()
        if folded in names:
            repeatable = allow_repeated_names if unique_names is None else name not in unique_names
            require(repeatable and names[folded] == name, reason)
        ids[number] = row
        names[folded] = name
    return ids, original


def event_original(reference, label, *, binary=False):
    require(isinstance(reference, dict) and set(reference) == {"path", "sha256", "size_bytes"}
            and isinstance(reference["path"], str) and Path(reference["path"]).is_absolute(),
            f"Expected an absolute {label} original with SHA-256 and size")
    if binary:
        return original_bytes(reference, Path.cwd(), label)
    return original_json(reference, Path.cwd(), label)


def same_repository(repository, provider):
    return (isinstance(repository, dict) and repository.get("full_name") == provider["repository"]
            and positive(repository.get("id")) and repository["id"] == provider["repository_id"]
            and repository.get("fork", False) is False)


def check_event_document(event):
    """Do not accept a Git ref response embedded as structured event data."""
    pending = [event]
    while pending:
        value = pending.pop()
        if isinstance(value, dict):
            require("pull_request_merge_ref" not in value and "pull_request_previous_merge" not in value
                    and not {"ref", "object"} <= value.keys(),
                    "Expected an independent PR event without a Git ref object")
            pending.extend(value.values())
        elif isinstance(value, list):
            pending.extend(value)


def check_merge_ref(ref, ref_original, event_original_id, provider, number):
    require(not Path(event_original_id["path"]).samefile(ref_original["path"]),
            "PR event and merge ref use the same file")
    require(event_original_id["sha256"] != ref_original["sha256"], "PR event and merge ref have the same digest")
    require(isinstance(ref, dict) and {"ref", "url", "object"} <= ref.keys() <= {"ref", "node_id", "url", "object"}
            and ("node_id" not in ref or isinstance(ref["node_id"], str) and bool(ref["node_id"]))
            and isinstance(ref["object"], dict) and set(ref["object"]) == {"type", "sha", "url"},
            "Expected an independent GitHub PR merge ref original")
    api = f"https://api.github.com/repos/{provider['repository']}/git"
    expected = f"refs/pull/{number}/merge"
    merge = provider["source_commit"]
    obj = ref["object"]
    require(ref["ref"] == provider["ref"] == expected and ref["url"] == f"{api}/{expected}"
            and obj["type"] == "commit" and obj["sha"] == merge and obj["url"] == f"{api}/commits/{merge}",
            "GitHub PR merge ref differs from the tested merge")


def previous_merge(event, provider, number, load_previous):
    """Only a synchronize webhook may still describe the prior test merge."""
    pull = event["pull_request"]
    base, head = pull["base"]["sha"], pull["head"]["sha"]
    previous, before = pull["merge_commit_sha"], event.get("before")
    require(load_previous is not None and event.get("action") == "synchronize"
            and pull.get("state") == "open" and pull.get("merged") is False
            and pull.get("url") == f"https://api.github.com/repos/{provider['repository']}/pulls/{number}"
            and event.get("after") == head
            and all(isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{40}", sha) and sha != "0" * 40
                    for sha in (previous, before, base, head, provider["source_commit"]))
            and len({previous, before, base, head, provider["source_commit"]}) == 5,
            "Invalid pull request merge SHA or synchronize transition")
    raw, original = event_original(load_previous(previous), "pull_request_previous_merge", binary=True)
    # Recompute Git's object ID, separately from the archive's SHA-256.
    oid = hashlib.sha1(b"commit %d\0" % len(raw) + raw, usedforsecurity=False).hexdigest()
    headers, separator, _ = raw.partition(b"\n\n")
    lines = headers.split(b"\n")
    require(oid == previous and separator and re.fullmatch(rb"tree [0-9a-f]{40}", lines[0])
            and [line[7:] for line in lines if line.startswith(b"parent ")] == [base.encode(), before.encode()],
            "Previous merge object or parents differ from the synchronize event")
    return original


def pull_request_identity(reference, provider, number, repo, *, load_merge_ref, load_previous=None):
    """Bind the API head to the second parent of the exact tested merge."""
    event, original = event_original(reference, "pull_request_event")
    check_event_document(event)
    require(matches_event_attempt(event, "pull_request", provider["attempt"]),
            "Pull request event or attempt differs from provider")
    pull = event["pull_request"]
    require(all(positive(value) and str(value) == number for value in (event["number"], pull["number"])),
            "Pull request number differs from the selected merge ref")
    base, head = pull["base"], pull["head"]
    for repository in (event["repository"], base["repo"], head["repo"]):
        require(same_repository(repository, provider), "Expected a same-repository pull request")
    merge = provider["source_commit"]
    require("merge_commit_sha" in pull and base["sha"] != head["sha"]
            and all(re.fullmatch(r"[0-9a-f]{40}", tip["sha"]) for tip in (base, head))
            and re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", head["ref"]),
            "Invalid pull request merge, base or head identity")
    raw = reviewed_object(repo, "commit", merge, "Reviewed pull request merge is absent from local Git")
    headers = raw.partition(b"\n\n")[0].split(b"\n")
    parents = [line[7:] for line in headers if line.startswith(b"parent ")]
    require(headers[0].startswith(b"tree ") and parents == [base["sha"].encode(), head["sha"].encode()],
            "Reviewed merge parents must be exactly the pull request base then head")
    originals = {"pull_request_event": original}
    if pull["merge_commit_sha"] != merge:
        if pull["merge_commit_sha"] is None:
            require(event.get("action") in ("opened", "synchronize", "reopened") and pull.get("state") == "open",
                    "Unexpected event for an unresolved PR merge")
        else:
            originals["pull_request_previous_merge"] = previous_merge(event, provider, number, load_previous)
        # Neither an unresolved nor a stale webhook identifies the current test merge.
        ref, originals["pull_request_merge_ref"] = event_original(load_merge_ref(), "pull_request_merge_ref")
        check_merge_ref(ref, originals["pull_request_merge_ref"], original, provider, number)
    return head["ref"], head["sha"], originals


def matches_event_attempt(record, event, attempt):
    return (record.get("event", event) == event
            and all(positive(record[key]) and record[key] == attempt
                    for key in ("run_attempt", "attempt") if key in record))


def branch_name(ref):
    branch = ref.removeprefix("refs/heads/")
    require(ref != branch and re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", branch),
            "Expected an explicit GitHub branch ref, repository, run ID and attempt")
    return branch


def dispatch_identity(reference, provider, tier):
    event, original = event_original(reference, "dispatch_event")
    ref = provider["ref"]
    branch = branch_name(ref)
    require(event.get("ref") in (branch, ref) and event.get("inputs", {}).get("tier") == tier
            and not {"pull_request", "after", "before"} & event.keys()
            and same_repository(event.get("repository"), provider)
            and matches_event_attempt(event, "workflow_dispatch", provider["attempt"]),
            "Unexpected manual dispatch identity")
    return original


def tag_push_identity(reference, provider, repo):
    event, original = event_original(reference, "push_event")
    ref, commit = provider["ref"], provider["source_commit"]
    require(event.get("ref") == ref and event.get("after") == commit and event.get("deleted", False) is False
            and "pull_request" not in event and matches_event_attempt(event, "push", provider["attempt"])
            and same_repository(event.get("repository"), provider),
            "Expected a same-repository RC tag push for the reviewed commit")
    error = "Expected an exact local RC tag pointing to the reviewed commit"
    fields = reviewed_git(repo, error, "for-each-ref",
                          "--format=%(refname) %(objectname) %(symref)", "--", ref).split()
    require(len(fields) == 2 and fields[0] == ref.encode(), error)
    peeled = reviewed_git(repo, error, "rev-parse", "--verify", fields[1].decode("ascii") + "^{commit}")
    require(peeled.strip() == commit.encode(), error)
    return original


def require_run_attempt(row, attempt, event):
    require(positive(attempt) and all(matches_event_attempt(item, event, attempt)
                                      for item in (row, row["workflow_run"])),
            f"Provider run/ref/source mismatch: {row.get('name', '')}")


def require_pr_attempt(row, attempt):
    require_run_attempt(row, attempt, "pull_request")


def member_sizes(bundle, files):
    for entry in files:
        try:
            with bundle.open(entry) as stream:
                size = sum(len(block) for block in iter(lambda: stream.read(1024 * 1024), b""))
        except (RuntimeError, OSError, EOFError, zipfile.BadZipFile, zlib.error, lzma.LZMAError) as error:
            raise ValueError(f"Provider ZIP member {entry.filename}: {error}") from error
        yield size


def stage_supply(role, archive, output):
    if role == LOADER_BUNDLE:
        # Native jobs download the bundle into the Ubuntu supply root. Keep the
        # same layout during replay so recorded loader paths remain meaningful.
        root = output / "m3-ubuntu-supply/loader-bundle"
    else:
        root = output / "m3-ubuntu-supply/sdk" if role == "m3-ubuntu-sdk" else output / role
    path = Path(archive["path"])
    files = unpack(path, root, 8 * 1024**3,
                   portable_names=role in {"m3-ubuntu-supply", "m3-ubuntu-c-supply"})
    require(files and matches(path, archive),
            "Shared provider original is empty or changed during staging: " + role)
    return root, files


def verify_native_provider(manifest, repo, source_commit, *, local_useful_cli_only=False, guest_stage=None):
    """Bind originals and return stageable partition selections for semantic replay."""
    manifest = selected_file(str(manifest), Path.cwd())
    selection_identity = identity(manifest)
    selected = read_json(manifest)
    require(identity(manifest) == selection_identity, "Provider selection changed during verification")
    artifacts = selection(manifest, selected)
    require(type(selected["schema_version"]) is int, "Expected native provider selection schema version 1")
    provider = {key: selected[key] for key in ("repository", "repository_id", "run_id", "attempt", "ref", "source_commit")}
    require(isinstance(source_commit, str) and re.fullmatch(r"[0-9a-f]{40}", source_commit)
            and provider["source_commit"] == source_commit, "Selection differs from the reviewed source commit")
    require(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", provider["repository"])
            and all(positive(provider[key]) for key in ("repository_id", "run_id", "attempt")),
            "Expected an explicit GitHub repository, run ID and attempt")
    pull_ref = re.fullmatch(r"refs/pull/([1-9][0-9]*)/merge", provider["ref"])
    tag_ref = RC_TAG.fullmatch(provider["ref"])
    dispatch = "dispatch_event" in selected
    require(pull_ref or "pull_request_event" not in selected, "Unexpected pull_request_event")
    require(tag_ref or "push_event" not in selected, "Unexpected push_event")
    require(not dispatch or not (pull_ref or tag_ref), "Unexpected dispatch_event")
    events = {}
    api_sha = source_commit
    if pull_ref:
        branch, api_sha, events = pull_request_identity(
            selected.get("pull_request_event"), provider, pull_ref[1], repo,
            load_merge_ref=lambda: selected.get("pull_request_merge_ref"),
            load_previous=lambda sha: selected.get("pull_request_previous_merge"))
    elif tag_ref:
        branch = tag_ref[1]
        events["push_event"] = tag_push_identity(selected.get("push_event"), provider, repo)
    else:
        branch = branch_name(provider["ref"])
        if dispatch:
            events["dispatch_event"] = dispatch_identity(selected["dispatch_event"], provider, "qualification")
    require("pull_request_merge_ref" not in selected or "pull_request_merge_ref" in events,
            "Unexpected pull_request_merge_ref")
    require("pull_request_previous_merge" not in selected or "pull_request_previous_merge" in events,
            "Unexpected pull_request_previous_merge")
    supplies, workflow_sha, lock_uploaded = workflow_roles(repo, source_commit)
    suffix = f"-{source_commit}-{provider['attempt']}"
    selected_targets = tuple(selected.get("native_targets", TARGETS.keys()))
    require(selected_targets and all(target in TARGETS for target in selected_targets) and
            len(set(selected_targets)) == len(selected_targets),
            "Native provider selection has an invalid execution target set")
    pairs = {target: tuple(f"m3-native-{part}{target}{suffix}" for part in ("", "oracle-"))
             for target in selected_targets}
    selected_names = {item["name"] for item in artifacts}
    loader_name = LOADER_BUNDLE + suffix
    loader_declared = loader_bundle_declared(repo, source_commit)
    supply_names = tuple(role + suffix for role in supplies)
    if loader_declared and not local_useful_cli_only:
        require(loader_name in selected_names,
                "Reviewed workflow declares loader bundle but provider selection omits " + loader_name)
        supply_names += (loader_name,)
    names = {name for pair in pairs.values() for name in pair} | set(supply_names)
    if local_useful_cli_only:
        supply_names = tuple(role + suffix for role in LOCAL_CLI_SUPPLIES)
        require(selected_names in (names, set(supply_names)),
                "Local CLI provider selection requires all four reviewed Ubuntu and application input uploads")
        artifacts = [item for item in artifacts if item["name"] in supply_names]
        pairs = {}
    else:
        require(selected_names == names, "Native provider selection differs from the complete reviewed workflow artifact set")

    catalogue, catalog_identity = catalogue_rows(selected["provider_catalog"], manifest.parent,
                                                unique_names=selected_names if pull_ref or tag_ref or dispatch else None)
    run_id = provider["run_id"]
    repository_id = provider["repository_id"]
    expected_run = {"id": run_id, "repository_id": repository_id, "head_repository_id": repository_id,
                    "head_branch": branch, "head_sha": api_sha}
    if tag_ref:
        # Non-selected artifacts may recur on a rerun, but no anonymous or
        # cross-run record can establish an exception to RC name uniqueness.
        for row in catalogue.values():
            if row["name"] not in selected_names:
                require(all(type(row.get("workflow_run", {}).get(k)) is type(v)
                            and row["workflow_run"][k] == v for k, v in expected_run.items()),
                        "Duplicate or invalid provider catalogue identity")
    paths = {}
    for artifact in artifacts:
        number, name, archive = artifact["id"], artifact["name"], artifact["archive"]
        row = catalogue.get(number)
        require(row is not None and row["name"] == name, "Provider artifact ID/name mismatch: " + name)
        actual_run = row["workflow_run"]
        require(all(actual_run.get(key) == value and type(actual_run[key]) is type(value)
                    for key, value in expected_run.items()), "Provider run/ref/source mismatch: " + name)
        if pull_ref:
            require_pr_attempt(row, provider["attempt"])
        elif tag_ref:
            require_run_attempt(row, provider["attempt"], "push")
        elif dispatch:
            require_run_attempt(row, provider["attempt"], "workflow_dispatch")
        else:
            # A legacy branch manifest cannot attest a dispatch or another attempt.
            require_run_attempt(row, provider["attempt"], "push")
        endpoint = f"https://api.github.com/repos/{provider['repository']}/actions/artifacts/{number}"
        require(row["expired"] is False and row["url"] == endpoint and row["archive_download_url"] == endpoint + "/zip",
                "Expired provider original or wrong provider artifact path: " + name)
        require(row["digest"] == "sha256:" + archive["sha256"] and type(row["size_in_bytes"]) is int
                and row["size_in_bytes"] == archive["size_bytes"], "Provider archive identity differs from selection: " + name)
        require(set(archive) == {"path", "sha256", "size_bytes"}, "Select an explicit local archive: " + name)
        paths[name] = selected_file(archive["path"], manifest.parent, basename=f"{number}-{name}.zip")

    verified = {}
    if guest_stage is not None:
        # Check every native partition first. Stage the supplies in workflow order
        # so the SDK always lands inside the already unpacked Ubuntu supply.
        order = {name: index for index, name in enumerate(supply_names)}
        artifacts.sort(key=lambda item: order.get(item["name"], -1))
    for artifact in artifacts:
        path = paths[artifact["name"]]
        before = metadata(path)
        measured = checked_identity(path, artifact["archive"])
        with zipfile.ZipFile(path) as bundle:
            files = [entry for entry in members(bundle, 8 * 1024**3) if not entry.is_dir()]
            require(files, "Provider archive is empty: " + path.name)
            if guest_stage is not None and artifact["name"] in supply_names:
                # unpack streams every member to EOF (CRC) and measures the bytes
                # written. Retain the provider's independent declared length check.
                role = artifact["name"].removesuffix(suffix)
                _, records = stage_supply(role, measured, guest_stage)
                sizes = (record["size_bytes"] for record in records)
            else:
                sizes = member_sizes(bundle, files)
            for entry, size in zip(files, sizes, strict=True):
                require(size == entry.file_size, "Provider ZIP member size mismatch: " + entry.filename)
        require(metadata(path) == before, "Provider archive changed during verification: " + path.name)
        verified[artifact["name"]] = {**artifact, "archive": measured}
    scope = "m3-local-useful-cli-provider-supplies" if local_useful_cli_only else "m3-native-provider-originals"
    return {"schema_version": 1, "scope": scope, "status": "verified",
            "provider": provider, "provider_catalog": catalog_identity, "selection": selection_identity,
            "native_targets": list(selected_targets),
            **events,
            "workflow": {"path": WORKFLOW, "sha256": workflow_sha, "oracle_lock_uploaded": lock_uploaded},
            "artifact_count": len(verified),
            "supplies": [verified[name] for name in supply_names],
            "native": {target: {"schema_version": 1, "artifacts": [verified[name] for name in pair]}
                       for target, pair in pairs.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    try:
        result = verify_native_provider(args.manifest, args.repo, args.source_commit)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.TimeoutExpired, zipfile.BadZipFile) as error:
        print(json.dumps({"status": "fail", "scope": "m3-native-provider-originals", "reason": str(error)}))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
