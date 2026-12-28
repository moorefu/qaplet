#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Local tag routing candidate. Never emits a publication or a passing verdict."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess

from workflow_support import parse_evidence_json


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args])


def identity(version, head, product, merge):
    """Read the immutable tag target and the two-parent relationship from Git."""
    ref = "refs/tags/" + version
    require(git("rev-parse", "--verify", ref + "^{commit}").decode().strip() == head, "unexpected tag target")
    return mainline_identity(head, product, merge)


def mainline_identity(head, product, merge):
    """Check the actual mainline and qualification objects before or after tagging."""
    def resolve(name):
        return git("rev-parse", "--verify", name).decode().strip()

    main = resolve("refs/remotes/origin/main")
    require(head.encode() in git("rev-list", "--first-parent", main).splitlines(), "not mainline")
    trees = {resolve(c + "^{tree}") for c in (head, product, merge)}
    require(len(trees) == 1, "source tree mismatch")
    parents = [git("show", "-s", "--format=%P", c).decode().split() for c in (head, merge)]
    require(parents[0] == parents[1] and len(parents[0]) == 2 and parents[0][1] == product,
            "incorrect ordered merge parents")
    return dict(tree=trees.pop(), base=parents[0][0], inputs=sha(git("show", head + ":toolchains/qaplet.lock.json")),
                workflow=sha(git("show", head + ":.github/workflows/ci.yml")))


def file_digest(path):
    require(path.is_file() and not path.is_symlink(), "missing or linked attachment")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def fingerprint(value):
    require(value, "empty product identity")
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def check_runs(manifest, runs):
    """Cross-check independently archived Actions responses against the pinned inventory."""
    evidence = manifest["evidence_inventory"]
    require(runs and set(runs) == {"main", "qualification"}, "missing original run records")
    identities = {}
    for kind, event, head in (("main", "push", "release_commit"),
                              ("qualification", "pull_request", "product_source_commit")):
        payload = runs[kind]
        require(sha(payload) == evidence["originals"][kind]["sha256"], "changed original run")
        record = parse_evidence_json(payload)
        observed = evidence["hosted"][kind]
        for key, field in (("id", "run_id"), ("run_attempt", "attempt")):
            value = record[key]
            require(type(value) is int and value > 0 and observed[field] == str(value),
                    "inconsistent run or attempt")
        require(record["repository"]["full_name"] == "moorefu/qaplet"
                and record["path"] == ".github/workflows/ci.yml"
                and record["head_sha"] == manifest[head] and record["event"] == observed["event"] == event
                and record["status"] == "completed" and record["conclusion"] == "success",
                "incorrect run origin or result")
        if kind == "main":
            require(record["head_branch"] == "main", "wrong push branch")
        identities[kind] = (record["repository"]["id"], record["workflow_id"])
        require(all(type(value) is int and value > 0 for value in identities[kind]),
                "invalid repository or workflow ID")
    require(identities["main"] == identities["qualification"]
            and evidence["hosted"]["main"]["run_id"] != evidence["hosted"]["qualification"]["run_id"],
            "inconsistent run pair")


def inventory(version, manifest, directory):
    """Recheck the pinned bytes, not the production conclusion of the external verifier."""
    require(re.fullmatch(r"v\d+\.\d+\.\d+-alpha\.[1-9]\d*", version), "not a preview")
    m = parse_evidence_json(manifest)
    require(m["release_version"] == version and m["release_channel"] == "preview"
            and m["release_ready"] is False and type(m["sdk_abi"]) is int and m["sdk_abi"] == 1,
            "wrong preview identity")
    product = "qaplet-" + version[1:] + ".zip"
    names = {"SBOM.json", "SOURCES.json", "THIRD-PARTY-NOTICES.md", "SHA256SUMS", "CHANGELOG.md",
             "RELEASE-NOTES.md", product}
    actual = {name: file_digest(directory / name) for name in names}
    require(m["attachments"] == actual and m["artifact_sha256"] == actual[product], "different attachment")
    lines = (directory / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    expected = [actual[name] + "  " + name for name in names - {"SHA256SUMS"}]
    require(sorted(lines) == sorted(expected), "wrong public checksum inventory")
    licenses = m["license_inventory"]
    notices = "THIRD-PARTY-NOTICES.md"
    require(licenses["sbom"] == actual["SBOM.json"] and licenses["sources"] == actual["SOURCES.json"]
            and licenses["notices"][notices] == actual[notices] and licenses["npm"], "licenses incomplete")
    evidence = m["evidence_inventory"]
    push = evidence["hosted"]["main"]
    require(all(re.fullmatch("[1-9][0-9]*", push[key]) for key in ("run_id", "attempt")),
            "invalid main run identity")
    require(push == m["main_push"] and push["event"] == "push" and push["commit"] == m["release_commit"]
            and type(push["gate"]) is int and push["gate"] > 0, "main evidence missing")
    for host in ("Linux", "Windows"):
        platform = evidence["platforms"][host]
        require(platform["external_host"] == "scalar: 42; closed: true", "external host failed")
        for role, digest, label in (("product", actual[product], version[1:]), ("sdk", m["sdk_sha256"], m["sdk_version"])):
            launch = platform["profiles"][role]
            require(launch["archive"] == digest and re.fullmatch("[a-f0-9]{64}", digest)
                    and type(launch["exit"]) is int and launch["exit"] == 0 and launch["stderr"] == ""
                    and launch["stdout"] == f"qaplet {label} (Embed SDK ABI 1)\n", "wrong runtime evidence")
            require(re.fullmatch("[a-f0-9]{64}", launch["program"]), "missing executable digest")
        require(platform["profiles"]["product"]["program"] == m["programs"]["qaplet.com"], "different CLI")
    profile = [m[k] for k in ("product_profile", "sdk_profile", "sdk_version", "sdk_abi", "sdk_sha256")]
    require(all(profile) and evidence["originals"] and m["dependency_locks"] and m["toolchain_identity"],
            "missing original evidence")
    return dict(artifact=actual[product], recipe=fingerprint(m["build_recipe"]), profile=fingerprint(profile),
                raw_inventory=fingerprint(evidence), toolchain=fingerprint([m["dependency_locks"], m["toolchain_identity"]]))


def route(version, bundle, trusted_digest, now, resolve=identity, *, manifest=None, directory=None, runs=None):
    """The pin must come from an independent trusted verifier, never from the tag."""
    tasks = ["tag identity", "manifest and profile", "artifact and recipe", "SBOM and licenses",
             "linux-x64 product smoke", "win-x64 product smoke", "release-only contracts"]
    result = dict(route="full_qualification_required", publish=False, release_ready=False,
                  tasks=tasks, preview_ready=False)
    try:
        require(re.fullmatch(r"v\d+\.\d+\.\d+-alpha\.[1-9]\d*", version), "not a preview")
        require(sha(bundle) == trusted_digest, "untrusted verifier receipt")
        v = parse_evidence_json(bundle)
        require(v["release_version"] == version and v["release_channel"] == "preview", "wrong release")
        commits = [v[k] for k in ("release_commit", "product_source_commit", "qualified_merge_commit")]
        require(all(re.fullmatch("[a-f0-9]{40}", x) for x in commits), "incomplete commit")
        require(manifest and directory and sha(manifest) == v["manifest_sha256"], "missing or wrong manifest")
        m = parse_evidence_json(manifest)
        for key in ("release_commit", "product_source_commit", "qualified_merge_commit", "source_tree"):
            require(m[key] == v[key], "manifest differs: " + key)
        check_runs(m, runs)
        product = inventory(version, manifest, directory)
        facts = resolve(version, *commits)
        require(v["source_tree"] == facts["tree"], "tree differs")
        proof = v["verified_qualification"]
        require(proof["event"] == "pull_request" and proof["repository"] == "moorefu/qaplet"
                and proof["level"] == "qualification" and proof["conclusion"] == "success"
                and proof["required_build"] == "success", "qualification missing")
        require(proof["source"] == dict(facts, head=commits[1], commit=commits[2]), "different qualification")
        for key in ("run_id", "attempt", "required"):
            require(type(proof[key]) is int and proof[key] > 0, "invalid qualification counts")
        require(type(proof["passed"]) is int and proof["required"] == proof["passed"] and proof["failures"] == [], "incomplete coverage")
        completed = datetime.fromisoformat(proof["completed_at"].replace("Z", "+00:00"))
        expires = datetime.fromisoformat(proof["valid_until"].replace("Z", "+00:00"))
        require(completed <= now < expires, "invalid qualification interval")
        originals = m["evidence_inventory"]["originals"]
        for role in ("qualification-evidence-bundle", "qualification-m3-ubuntu-sdk", "qualification-offline-trial",
                     "main-evidence-bundle", "main-portable-supply"):
            item = originals[role]
            require(type(item["artifact_id"]) is int and item["artifact_id"] > 0
                    and re.fullmatch("[a-f0-9]{64}", item["sha256"])
                    and expires <= datetime.fromisoformat(item["expires_at"].replace("Z", "+00:00")),
                    "qualification outlives original evidence")
        observed = m["evidence_inventory"]["hosted"]["qualification"]
        require(observed["event"] == proof["event"] and observed["commit"] == commits[2]
                and observed["gate"] == proof["passed"]
                and m["qualification_run_id"] == observed["run_id"] == str(proof["run_id"])
                and m["qualification_attempt"] == observed["attempt"] == str(proof["attempt"]),
                "different qualification receipt")
        require(set(observed["raw_reports"]) == {"linux-x64", "win-x64", "darwin-x64", "darwin-arm64", "linux-arm64"}
                and all(type(n) is int and n > 0 for n in observed["raw_reports"].values()), "incomplete targets")
        for field in ("recipe", "toolchain", "profile", "artifact", "raw_inventory"):
            value = v["verified_product"][field]
            require(re.fullmatch("[0-9a-f]{64}", value) and value == proof[field] == product[field],
                    "different product input: " + field)
        result.update(route="verify_release_only", run=proof["run_id"], attempt=proof["attempt"],
                      main_run=m["main_push"]["run_id"], main_attempt=m["main_push"]["attempt"])
    except (ValueError, KeyError, TypeError, AttributeError, subprocess.CalledProcessError, OSError) as exc:
        result["reason"] = str(exc)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--verified-receipt", required=True, type=Path)
    parser.add_argument("--external-pin", required=True)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--attachments", required=True, type=Path)
    parser.add_argument("--main-run", required=True, type=Path)
    parser.add_argument("--qualification-run", required=True, type=Path)
    args = parser.parse_args()
    try:
        receipt = args.verified_receipt.read_bytes()
        manifest_bytes = args.manifest.read_bytes()
        raw_runs = {"main": args.main_run.read_bytes(), "qualification": args.qualification_run.read_bytes()}
    except OSError:
        receipt = manifest_bytes = b""
        raw_runs = None
    decision = route(args.version, receipt, args.external_pin, datetime.now(timezone.utc),
                     manifest=manifest_bytes, directory=args.attachments, runs=raw_runs)
    print(json.dumps(decision, sort_keys=True))
    raise SystemExit(0 if decision["route"] == "verify_release_only" else 1)
