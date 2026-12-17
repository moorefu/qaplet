"""Collect one same-repository PR attempt and invoke the offline M3 evidence reader."""
import argparse
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

import ci_evidence
from ci_full import NoRedirect, require
from evidence_m3_actual64k import read_lanes
from evidence_m3_local_full import same_bytes
import evidence_m3_native as native
import evidence_m3_native_provider as provider
from evidence_store import physical
from input_lock import InputLock
from m3_ci_guest import observer_inputs
from node_oracle import require_native_host
from workflow_support import git_read, identity, normalized_evidence_path, parse_evidence_json, read_json, write_json


ROOT = Path(__file__).resolve().parents[1]
API = "https://api.github.com/repos"
MAX_JSON = 16 * 1024**2
PAGE_SIZE = 100
MAX_ARTIFACTS = 1000
FULL_TARGETS = ("linux-x64", "win-x64")
FULL_LANES = {"full-mixed": ("mixed", 10000), "soak": ("soak", 3600)}
GUEST_SCOPES = {
    "actual_64k_endurance": {"single-lifecycle", "mixed"},
    "actual_64k_public": {"public", "checkpoint", "mixed-c"},
    "actual_64k_platform": {"tty", "platform-product", "platform-oracle"},
    "actual_64k_differential": {"public", "signed-node"},
}


def actions_number(key):
    value = os.environ[key]
    require(re.fullmatch(r"[1-9][0-9]*", value), "Invalid Actions identity")
    return int(value)


def api_bytes(endpoint, token, limit):
    headers = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28"}
    request = urllib.request.Request(endpoint, headers=headers)
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=60) as response:
        raw = response.read(limit + 1)
    require(len(raw) <= limit, "GitHub response exceeds byte limit")
    return raw


def merge_reference(output, repository, number, token):
    raw = api_bytes(f"{API}/{repository}/git/ref/pull/{number}/merge", token, MAX_JSON)
    path = output / "pull-request-merge-ref.json"
    path.write_bytes(raw)
    return identity(path)


def previous_merge_original(output, repository, sha):
    # A superseded synthetic merge need not be reachable from any checked-out ref.
    # Fetch only the requested public commit, without modifying the runner checkout.
    with tempfile.TemporaryDirectory() as scratch:
        env = {key: os.environ[key] for key in ("PATH", "SystemRoot", "TEMP", "TMP") if key in os.environ}
        env.update(GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_ALLOW_PROTOCOL="https")
        for args in (["init", "--bare", "."],
                     ["fetch", "--no-tags", "--no-recurse-submodules", "--depth=1", "--filter=tree:0",
                      f"https://github.com/{repository}.git", sha]):
            subprocess.run(["git", "-c", "credential.helper=", "-c", "http.followRedirects=false", *args],
                           cwd=scratch, check=True, timeout=60, stdin=subprocess.DEVNULL, capture_output=True,
                           env=env)
        raw = provider.reviewed_object(scratch, "commit", sha, "Missing previous test merge")
    path = output / "pull-request-previous-merge.commit"
    path.write_bytes(raw)
    return identity(path)


def current_pr(output, token):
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
    ref, commit = os.environ["GITHUB_REF"], os.environ["GITHUB_SHA"]
    pull_ref = re.fullmatch(r"refs/pull/([1-9][0-9]*)/merge", ref)
    require(pull_ref and re.fullmatch(r"[0-9a-f]{40}", commit)
            and git_read(ROOT, "--no-replace-objects", "rev-parse", "HEAD").decode("ascii").strip() == commit,
            "Checkout differs from the submitted merge")
    context = {"repository": repository, "repository_id": repo_id, "run_id": actions_number("GITHUB_RUN_ID"),
               "attempt": actions_number("GITHUB_RUN_ATTEMPT"), "ref": ref, "source_commit": commit,
               "pull_request_event": identity(event_path)}
    branch, head, originals = provider.pull_request_identity(
        context["pull_request_event"], context, pull_ref[1], ROOT,
        load_merge_ref=lambda: merge_reference(output, repository, pull_ref[1], token),
        load_previous=lambda sha: previous_merge_original(output, repository, sha))
    context.update(originals)
    return context, {"ref": branch, "sha": head}


def catalog(output, context, token, names):
    endpoint = f"{API}/{context['repository']}/actions/runs/{context['run_id']}/artifacts"
    rows, remaining, total = [], MAX_JSON, None
    for page in range(1, MAX_ARTIFACTS // PAGE_SIZE + 1):
        raw = api_bytes(f"{endpoint}?per_page={PAGE_SIZE}&page={page}", token, remaining)
        remaining -= len(raw)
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
    return provider.catalogue_rows(identity(path), output, unique_names=set(names))


def required_names(context, mode):
    commit, attempt = context["source_commit"], context["attempt"]
    suffix = f"-{commit}-{attempt}"
    roles = [*provider.SUPPLIES, *provider.INPUTS, provider.TYPESCRIPT]
    roles.extend(prefix + target for target in provider.TARGETS for prefix in ("m3-native-", "m3-native-oracle-"))
    if mode == "extended":
        roles.extend("m3-soak-" + target for target in FULL_TARGETS)
    return [role + suffix for role in roles]


def select(context, head, rows, names):
    by_name = {row["name"]: row for row in rows.values()}
    expected = {"id": context["run_id"], "repository_id": context["repository_id"],
                "head_repository_id": context["repository_id"], "head_branch": head["ref"], "head_sha": head["sha"]}
    selected = []
    for name in names:
        require(name in by_name, "Missing current-attempt original " + name)
        row = by_name[name]
        run = row["workflow_run"]
        require(all(type(run[key]) is type(value) and run[key] == value for key, value in expected.items()),
                "Artifact belongs to another run")
        provider.require_pr_attempt(row, context["attempt"])
        endpoint = f"{API}/{context['repository']}/actions/artifacts/{row['id']}"
        require(row["expired"] is False and row["url"] == endpoint and row["archive_download_url"] == endpoint + "/zip"
                and re.fullmatch(r"sha256:[a-f0-9]{64}", row["digest"]), "Invalid provider metadata")
        selected.append({"id": row["id"], "name": name, "archive": {
            "sha256": row["digest"][7:], "size_bytes": row["size_in_bytes"], "reference": endpoint + "/zip"}})
    return ci_evidence.selection(None, {"schema_version": 1, "artifacts": selected})


def download(output, selected, token):
    directory = output / "archives"
    originals = []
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
            and provider.positive(verified["count"]) and provider.positive(verified["measured_ms"])
            and (verified["count"] == requested if mode == "mixed" else verified["measured_ms"] >= requested * 1000)
            and all(lane["host"][key] == run["host"][key] for key in facts)
            and all(verified[key] == run[key] == lane[key] for key in ("source", "sdk", "recipe"))
            and verified["producer"] == run["producer"] and same_bytes(lane["lineage"], run["handoff"]),
            "Extended readback contradicts its lane or original")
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
    return {"run": identity(path), "count": verified["count"], "measured_ms": verified["measured_ms"]}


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
    selection = {"schema_version": 1, "runs": [entry["run"] for entry in runs.values()],
                 "path_mappings": [{"source": key, "root": str(value)} for key, value in mappings.items()]}
    write_json(output / "local-full.json", selection, exclusive=True)
    return runs


def check_guest_verdict(report, actual, cases, references):
    require([identity(actual), identity(cases)] == references, "Guest selection changed during replay")
    endurance, first = native.supplement_manifest(actual, {"lanes"})
    selections, second = native.supplement_manifest(cases, native.ACTUAL_64K_CASE_SCOPES.keys())
    originals = {}
    for name, expected in GUEST_SCOPES.items():
        selection, root = ((endurance, first) if name == "actual_64k_endurance"
                           else (selections[name.removeprefix("actual_64k_")], second))
        selected = read_lanes(selection["lanes"], root, expected, name)
        section = report[name]
        require(section["status"] == "pass" and section["evidence_verified"] is True
                and section["execution_mode"] == "emulated-system" and section["native_arm64_slot"] is False
                and section["provider"] == report["provider"]["provider"]
                and all(section[key] == report["product"][key] for key in ("source", "recipe", "sdk"))
                and set(section["lanes"]) == expected, "Missing or inconsistent actual 64 KiB results: " + name)
        for lane, row in section["lanes"].items():
            record = {key: row[key] for key in ("report_id", "manifest", "guest_report")}
            manifest_ref, guest_ref, _, guest = selected[lane]
            require(record == {"report_id": guest["report_id"], "manifest": manifest_ref, "guest_report": guest_ref},
                    "Replayed guest differs from selected original: " + lane)
            require(record["report_id"] and originals.setdefault(lane, record) == record,
                    "Different public guest originals across the two readers")
    require(len({row["report_id"] for row in originals.values()}) == 9, "Missing distinct 64 KiB guest executions")


def check_native_verdict(path, context, manifest, toolchain):
    report = read_json(path)
    verified = report["provider"]
    for key in ("repository", "repository_id", "ref", "run_id", "attempt", "source_commit"):
        require(verified["provider"][key] == context[key], "Unrelated M3 provider")
    for key, name in (("pull_request_merge_ref", "pull-request-merge-ref.json"),
                      ("pull_request_previous_merge", "pull-request-previous-merge.commit")):
        if key in context or key in verified:
            require(verified[key] == context[key] == identity(manifest.parent / name), "Changed PR original: " + key)
    require(report["schema"] == "qaplet-m3-strict-native-evidence.v1" and report["status"] == "pass"
            and report["release_ready"] is False and report["product"]["source"] == context["source_commit"]
            and report["product"]["toolchain_archive"] == toolchain
            and verified["status"] == "verified" and verified["selection"] == identity(manifest)
            and verified["pull_request_event"] == context["pull_request_event"] == identity(manifest.parent / "pull-request-event.json")
            and verified["artifact_count"] == 16 and verified["provider_catalog"] == identity(manifest.parent / "provider-catalog.json")
            and report["legacy_continuity"]["source"] == context["source_commit"]
            and report["native_evidence"]["status"] == "replayed" and report["native_acceptance"]["status"] == "pass"
            and report["legacy_continuity"]["status"] == "pass",
            "Strict M3 verdict incomplete or unrelated")
    for section in ("native_evidence", "legacy_continuity"):
        rows = report[section]["targets"]
        require(len(rows) == len(provider.TARGETS) and {row["target"] for row in rows} == set(provider.TARGETS)
                and all(row["status"] == "pass" and not row.get("replay_errors") for row in rows),
                "Incomplete native target coverage")
    return report


def check_extended_verdict(report, context, runs):
    require(report["linux_windows_full"]["status"] == "pass", "Extended replay failed")
    workloads = report["linux_windows_full"]["workloads"]
    require(len(workloads) == len(runs) == 4, "Incomplete extended workload coverage")
    remaining = runs.copy()
    for item in workloads:
        slot = (item["host"]["os"], item["mode"])
        require(item["status"] == "pass" and item["scope"] == "local" and item["source"] == context["source_commit"]
                and slot in remaining and provider.positive(item["count"]) and provider.positive(item["measured_ms"])
                and {key: item[key] for key in ("run", "count", "measured_ms")} == remaining.pop(slot),
                "Wrong extended replay original")


def guest_support(output, cache, originals):
    """Materialize checked local selections without changing the transport receipts."""
    support = output / "guest-support"
    support.mkdir()
    runtime_file = originals / "45-arm64-python-v2.json"
    libraries_file = originals / "45-arm64-oracle-libraries.json"
    runtime = read_json(runtime_file)
    libraries = read_json(libraries_file)
    source = originals / "45-arm64-python.py"
    provider.checked_identity(source, runtime["source"])
    local_source = support / source.name
    with local_source.open("xb") as target:
        target.write(source.read_bytes())
    runtime["source"] = provider.checked_identity(local_source, runtime["source"])
    for record in observer_inputs(runtime, libraries):
        previous = PurePosixPath(record["path"])
        require(previous.is_absolute() and ".." not in previous.parts
                and previous.parent.parent.parts[-2:] == (".cache", "guests"), "Invalid observer input role")
        local = cache / previous.parent.name / previous.name
        require(physical(local) == local and local.is_file(), "Missing physical observer input")
        record.update(provider.checked_identity(local, record))
    bindings = []
    for path, selection in ((runtime_file, runtime), (libraries_file, libraries)):
        materialized = support / path.name
        write_json(materialized, selection, exclusive=True)
        bindings.append({"original": identity(path), "selection": identity(materialized)})
    write_json(output / "guest-bindings.json", {"bindings": bindings}, exclusive=True)
    return support


def run_guests(output, manifest, context):
    from m3_ci_guest import execute

    staged = output / "staged"
    verified = provider.verify_native_provider(manifest, ROOT, context["source_commit"])
    native.stage_supplies(verified, staged)
    cache = ROOT / ".cache/guests"
    source = provider.freeze_source(ROOT, context["source_commit"], staged)
    support = guest_support(output, cache, cache / "support")
    return execute(source, staged, cache, support, output / "guests")


def replay(output, receipt, token, actual, cases, run_actual, mode):
    context, head = current_pr(output, token)
    receipt.update(source_commit=context["source_commit"], run_id=context["run_id"], attempt=context["attempt"], mode=mode)
    require(mode in ("functional", "extended") or not (actual or cases or run_actual), "Native replay excludes Full supplements")
    receipt["stage"] = "toolchain"
    archive = provider.selected_file(str(ROOT / ".cache/downloads/cosmocc.zip"), ROOT)
    toolchain = provider.checked_identity(archive, InputLock().component("cosmocc")["archive"])
    receipt["stage"] = "catalog"
    names = required_names(context, mode)
    rows, catalog_ref = catalog(output, context, token, names)
    selected = select(context, head, rows, names)
    receipt["stage"] = "download"
    originals = download(output, selected, token)
    extended = [item for item in originals if item["name"].startswith("m3-soak-")]
    native_inputs = [item for item in originals if not item["name"].startswith("m3-soak-")]
    manifest = output / "provider.json"
    write_json(manifest, {"schema_version": 1, **context, "provider_catalog": catalog_ref,
                          "artifacts": native_inputs}, exclusive=True)
    supplements = []
    if mode == "extended":
        write_json(output / "extended.json", {"schema_version": 1, **context, "provider_catalog": catalog_ref,
                                             "artifacts": extended}, exclusive=True)
        receipt["stage"] = "extended"
        runs = supplement(output, context, extended)
        supplements.extend(("--local-full-manifest", str(output / "local-full.json")))
    if run_actual:
        receipt["stage"] = "actual-64k-execution"
        require(not actual and not cases, "Select one source for 64 KiB evidence")
        actual, cases = run_guests(output, manifest, context)
    receipt["stage"] = "reader"
    destination = output / "replay"
    if actual and cases:
        receipt["guest_manifests"] = [identity(actual), identity(cases)]
        supplements.extend(("--actual-64k-manifest", str(actual), "--actual-64k-cases-manifest", str(cases)))
    with (output / "reader.stdout.log").open("xb") as stdout, (output / "reader.stderr.log").open("xb") as stderr:
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/evidence_m3_native.py"), "--repo", str(ROOT),
             "--manifest", str(manifest), "--source-commit", context["source_commit"], "--toolchain-archive", str(archive),
             *supplements, "--output-dir", str(destination)],
            cwd=ROOT, env={key: value for key, value in os.environ.items() if key not in ("GITHUB_TOKEN", "GH_TOKEN")},
            stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, check=False)
    receipt["reader_exit_code"] = result.returncode
    require(result.returncode == 0, "Strict M3 replay failed")
    receipt["stage"] = "verdict"
    verdict = destination / "native-evidence.json"
    report = check_native_verdict(verdict, context, manifest, toolchain)
    if mode == "extended":
        check_extended_verdict(report, context, runs)
    if mode in ("functional", "extended"):
        if not actual or not cases:
            receipt.update(status="blocked", stage="actual-64k", pending_required=sorted(GUEST_SCOPES),
                           native_evidence=identity(verdict))
            return
        check_guest_verdict(report, actual, cases, receipt["guest_manifests"])
    receipt.update(status="pass", native_evidence=identity(verdict))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--actual-64k-manifest", type=Path)
    parser.add_argument("--actual-64k-cases-manifest", type=Path)
    parser.add_argument("--run-actual-64k", action="store_true")
    parser.add_argument("--mode", choices=("native", "functional", "extended"), default="extended")
    args = parser.parse_args()
    output = args.output_dir.absolute()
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
        require(token and token.isascii() and not any(char.isspace() for char in token), "Invalid Actions read token")
        replay(output, receipt, token, args.actual_64k_manifest, args.actual_64k_cases_manifest,
               args.run_actual_64k, args.mode)
    except Exception as error:
        receipt["error_type"] = type(error).__name__
        # Preserve the failing check without recording signed URLs or request headers.
        trace = error.__traceback__
        while trace.tb_next and Path(trace.tb_next.tb_frame.f_code.co_filename).parent == Path(__file__).parent:
            trace = trace.tb_next
        receipt["failure"] = {"file": Path(trace.tb_frame.f_code.co_filename).name,
                              "function": trace.tb_frame.f_code.co_name, "line": trace.tb_lineno}
        if isinstance(error, urllib.error.HTTPError):
            receipt["http_status"] = error.code
    write_json(output / "receipt.json", receipt, exclusive=True)
    print(f"M3 PR replay {receipt['status']} at {receipt['stage']}")
    return int(receipt["status"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
