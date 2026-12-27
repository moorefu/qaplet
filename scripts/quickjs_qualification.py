#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Authorize one reviewed C2 qualification ref. This branch has no promotion authority."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
REPO = "moorefu/qaplet"
OWNER = "moorefu"
ACTOR = 1092100
REPO_ID = 1440808250
WORKFLOW = ".github/workflows/ci.yml"
BASE = "1a2dded2e07cc84502cd9ed6aa8c10b1025e2584"
CANDIDATE = "82f50a93f6bd11da6335287102e7c337bf737713"
PRODUCT_TREE = "43d18e837032ba856d4b00b2d87ddfb116af7fe6"
PREFIX = "refs/heads/codex/c2-r9-"
WORKFLOW_ID = 463757936
LOCK = "toolchains/qaplet.lock.json"
LOCK_SHA = "35cceacc486d6a292d39d3f9f17dc1ec6cb4861f91d6c97565773a693d7238cb"
ROLLBACK = "fc4572c56a308ed9577bf9415067e56971ae8081fc78eec9d6df86adf0a5f5af"
INPUTS = {"delivery_intent": "qualification", "page_size": "65536", "environment_checks": "auto"}
DELTA = {WORKFLOW, "docs/development/input-lock.md", "scripts/verification_runner.py", "scripts/quickjs_qualification.py",
         "tests/contracts/test_quickjs_qualification.py"}


def require(value, reason):
    if not value:
        raise ValueError("C2 qualification refused: " + reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


JOBS = {"plan", "checks", "producer", "consumers", "variant-consumers", "offline-rebuild", "build"}


def authorize(env, event, commit):
    # The operator dispatches a branch whose name includes the complete reviewed
    # verification commit. A later push to that branch cannot inherit approval.
    require(re.fullmatch("[a-f0-9]{40}", commit) and commit not in {BASE, CANDIDATE}, "authority")
    # GitHub authenticates the external operator's ref selection. The reviewed
    # source and lock constants constrain that grant but cannot create one.
    ref = "refs/heads/" + event["ref"].removeprefix("refs/heads/")
    require(ref.startswith(PREFIX), "authorization prefix")
    parts = ref.removeprefix(PREFIX).split("-")
    require(parts == [CANDIDATE, LOCK_SHA, commit], "operator-selected source, lock or authority")
    expected = {
        "GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": REPO, "GITHUB_REPOSITORY_ID": str(REPO_ID),
        "GITHUB_REPOSITORY_OWNER_ID": str(ACTOR), "GITHUB_ACTOR": OWNER, "GITHUB_ACTOR_ID": str(ACTOR),
        "GITHUB_TRIGGERING_ACTOR": OWNER, "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REF": ref, "GITHUB_SHA": commit,
        "GITHUB_WORKFLOW_REF": REPO + "/" + WORKFLOW + "@" + ref, "GITHUB_WORKFLOW_SHA": commit,
        "GITHUB_RUN_ATTEMPT": "1", "RUNNER_ENVIRONMENT": "github-hosted",
    }
    require(all(env.get(k) == v for k, v in expected.items()), "event, actor, workflow, ref or platform")
    require(env.get("GITHUB_JOB") in JOBS, "job")
    platform = (env.get("RUNNER_OS"), env.get("RUNNER_ARCH"))
    permitted = {("Linux", "X64")}
    if env["GITHUB_JOB"] == "consumers":
        permitted.update({("Linux", "ARM64"), ("macOS", "ARM64"), ("macOS", "X64"), ("Windows", "X64")})
    elif env["GITHUB_JOB"] == "variant-consumers":
        permitted.add(("Windows", "X64"))
    require(platform in permitted, "runner")
    require(not any(k.startswith("QAPLET_VALIDATION_") for k in env), "inherited approval")
    require(re.fullmatch("[1-9][0-9]*", env.get("GITHUB_RUN_ID", "")), "run")
    repository, sender = event["repository"], event["sender"]
    require(repository["id"] == REPO_ID and repository["full_name"] == REPO and repository["private"] is False,
            "repository")
    require(sender["id"] == ACTOR and sender["login"] == OWNER, "dispatch sender")
    require(event["inputs"] == INPUTS, "dispatch scope")
    return {"repository": REPO, "repository_id": REPO_ID, "workflow": WORKFLOW, "actor": OWNER,
            "ref": ref, "authority": commit, "inputs": INPUTS, "run_id": env["GITHUB_RUN_ID"], "attempt": 1,
            "operator_candidate": parts[0], "operator_lock": parts[1], "workflow_id": WORKFLOW_ID}


def confirm_run(grant, catalog):
    # Reruns and new dispatches against an already used authorization ref are distinct.
    require(catalog["total_count"] == 1 and len(catalog["workflow_runs"]) == 1, "unique dispatch")
    run = catalog["workflow_runs"][0]
    require(run["id"] == int(grant["run_id"]) and run["run_attempt"] == 1 and
            run["workflow_id"] == WORKFLOW_ID and run["event"] == "workflow_dispatch" and
            run["path"] == WORKFLOW and run["head_sha"] == grant["authority"] and
            run["head_branch"] == grant["ref"].removeprefix("refs/heads/") and
            run["repository"]["id"] == run["head_repository"]["id"] == REPO_ID and
            run["actor"]["id"] == run["triggering_actor"]["id"] == ACTOR,
            "authenticated workflow run")


def active_dispatch(grant):
    query = urlencode({"branch": grant["ref"].removeprefix("refs/heads/"), "event": "workflow_dispatch",
                       "per_page": 2})
    endpoint = f"https://api.github.com/repos/{REPO}/actions/workflows/{WORKFLOW_ID}/runs?{query}"
    request = Request(endpoint, headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
                                         "Accept": "application/vnd.github+json"})
    for delay in (0, 2, 5):
        time.sleep(delay)
        with urlopen(request, timeout=15) as response:
            catalog = json.load(response)
        if catalog["total_count"]:
            break
    confirm_run(grant, catalog)


def inspect_source(git, commit):
    def metadata(rev):
        return git("show", "-s", "--format=%T %P", rev).decode().split()

    head = metadata(commit)
    require(head[1:] == [CANDIDATE], "qualification parent")
    require(metadata(CANDIDATE) == [PRODUCT_TREE, BASE], "candidate tree or baseline")
    changed = set(git("diff", "--no-renames", "--name-only", CANDIDATE, commit).decode().splitlines())
    require(changed == DELTA, "qualification delta")
    require(not git("status", "--porcelain", "--untracked-files=no"), "dirty checkout")
    require(digest(git("show", BASE + ":" + LOCK)) == ROLLBACK, "rollback")
    raw = git("show", commit + ":" + LOCK)
    require(digest(raw) == LOCK_SHA and raw == git("show", commit + ":toolchains/quickjs-05ea3cca-c2.lock.json"),
            "candidate lock")
    lock = json.loads(raw)
    require(lock["lock_state"] == "selected_pending_validation", "lock state")
    engine = lock["selection"]["quickjs"]
    patches = git("show", commit + ":third_party/quickjs/patches.json")
    require(digest(patches) == engine["patchset_sha256"] and len(json.loads(patches)["patches"]) == 16,
            "patches")
    return {"base": BASE, "base_lock": ROLLBACK, "candidate": CANDIDATE, "product_tree": PRODUCT_TREE,
            "tree": head[0], "lock_sha256": LOCK_SHA, "lock_state": lock["lock_state"], "engine": engine,
            "compiler": lock["selection"]["cosmocc"]["archive"], "recipes": lock["recipes"],
            "workflow_sha256": digest(git("show", commit + ":" + WORKFLOW)), "purpose": "qualification",
            "pinned": False, "release_ready": False}


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT)


def preflight_target(env, event, commit):
    # GitHub expressions compare strings without case sensitivity. A near match
    # must continue through the unmodified Push planner.
    ref = PREFIX + CANDIDATE + "-" + LOCK_SHA + "-" + commit
    expected = {
        "GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": REPO, "GITHUB_REPOSITORY_ID": str(REPO_ID),
        "GITHUB_REPOSITORY_OWNER_ID": str(ACTOR), "GITHUB_ACTOR": OWNER, "GITHUB_ACTOR_ID": str(ACTOR),
        "GITHUB_EVENT_NAME": "push", "GITHUB_JOB": "plan",
        "GITHUB_REF": ref, "GITHUB_SHA": commit, "GITHUB_WORKFLOW_SHA": commit,
        "GITHUB_WORKFLOW_REF": REPO + "/" + WORKFLOW + "@" + ref,
        "RUNNER_ENVIRONMENT": "github-hosted", "RUNNER_OS": "Linux", "RUNNER_ARCH": "X64",
    }
    repository = event.get("repository", {})
    sender = event.get("sender", {})
    return (bool(re.fullmatch("[a-f0-9]{40}", commit)) and commit not in {BASE, CANDIDATE}
            and all(env.get(k) == v for k, v in expected.items())
            and event.get("ref") == ref and event.get("after") == commit
            and repository.get("id") == REPO_ID and repository.get("full_name") == REPO
            and repository.get("private") is False and sender.get("id") == ACTOR and sender.get("login") == OWNER)


def push_target():
    commit = git("rev-parse", "HEAD").decode().strip()
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    return commit if preflight_target(os.environ, event, commit) else None


def route_push():
    # Publish only the route from a successful step. A later failed preflight
    # must not send the always-running build job looking for a semantic plan.
    if push_target():
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
            print("preflight_only=true", file=stream)


def preflight():
    commit = push_target()
    require(commit, "preflight target")
    # A rerun keeps the original Push route even when another actor requested it.
    require(os.environ.get("GITHUB_TRIGGERING_ACTOR") == OWNER, "triggering actor")
    require(re.fullmatch("[1-9][0-9]*", os.environ.get("GITHUB_RUN_ID", "")), "run")
    require(os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "first attempt")
    require(not any(k.startswith("QAPLET_VALIDATION_") for k in os.environ), "inherited approval")
    source = inspect_source(git, commit)
    out = ROOT / "out/verification"
    out.mkdir(parents=True, exist_ok=True)
    refusal = out / "c2-no-approval.json"
    require(not refusal.exists(), "previous refusal")
    denied = subprocess.run([sys.executable, "-B", "scripts/input_lock.py", "audit", "--purpose", "build",
                             "--report", str(refusal)], cwd=ROOT)
    result = json.loads(refusal.read_bytes())
    require(denied.returncode == 1 and result["status"] == "fail" and result["reason"] ==
            "selected_pending_validation requires an explicit probe or exact validation lock SHA-256",
            "unapproved build did not reject the pending lock")
    subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests/contracts",
                    "-p", "test_quickjs_qualification.py", "-v"], cwd=ROOT, check=True)
    with (out / "c2-preflight.json").open("x", encoding="utf-8") as stream:
        json.dump({**source, "authority": commit, "purpose": "preflight", "authorization": False,
                   "run_id": os.environ["GITHUB_RUN_ID"], "attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
                   "product_verification": "not_run", "refusal_sha256": digest(refusal.read_bytes())}, stream)


def main():
    commit = git("rev-parse", "HEAD").decode().strip()
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    approved = authorize(os.environ, event, commit)
    report = {**approved, **inspect_source(git, commit)}
    raw = json.dumps(report, sort_keys=True, separators=(",", ":")).encode()
    if os.environ["GITHUB_JOB"] == "plan":
        active_dispatch(approved)
        path = ROOT / "out/verification/c2-admission.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
            print("receipt=" + digest(raw), file=stream)
    else:
        require(os.environ.get("C2_RECEIPT") == digest(raw), "independent plan receipt")
    with Path(os.environ["GITHUB_ENV"]).open("a", encoding="utf-8") as stream:
        print("QAPLET_VALIDATION_REF=" + approved["ref"], file=stream)
        print("QAPLET_VALIDATION_LOCK_SHA256=" + approved["operator_lock"], file=stream)


if __name__ == "__main__":
    if sys.argv[1:] == ["route-push"]:
        route_push()
    elif sys.argv[1:] == ["preflight"]:
        preflight()
    else:
        require(not sys.argv[1:], "unexpected argument")
        main()
