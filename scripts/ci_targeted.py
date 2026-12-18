# SPDX-License-Identifier: MIT
"""Bind targeted M3 lane receipts to the uploaded originals without replaying products."""
import hashlib
import os
from pathlib import Path
import re

from ci_full import require
import ci_profiles
from m3_groups import development_workload, target_lanes
from node_oracle import TARGETS
from startup import ci_facts
from workflow_support import identity, parse_evidence_json, write_json


def digest(value):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), "Invalid targeted SHA-256")
    return value


def inputs(jobs):
    plan = jobs["m3-plan"]["outputs"]
    groups = plan["m3_groups"].split(",")
    full = plan["m3_mode"] != "targeted"
    supply, oracle = (jobs[name]["outputs"] for name in ("supply", "oracle-inputs"))
    ids = {"m3-ubuntu-supply": supply.get("artifact-id"), "m3-ubuntu-sdk": supply.get("sdk-artifact-id"),
           "m3-ubuntu-c-supply": supply.get("c-artifact-id"), "m3-oracle-inputs": oracle.get("artifact-id")}
    if full or "applications" in groups:
        ids["m3-npm-inputs"] = supply.get("npm-artifact-id")
    if full or "sdk" in groups:
        ids["m3-typescript-inputs"] = oracle.get("typescript-artifact-id")
    require(all(isinstance(i, str) and re.fullmatch("[1-9][0-9]*", i) for i in ids.values())
            and len(set(ids.values())) == len(ids), "Missing or repeated M3 input artifact")
    return ids


def binding(jobs, commit, target, runner):
    plan, supply = (jobs[name]["outputs"] for name in ("m3-plan", "supply"))
    run, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
    require(all(re.fullmatch("[1-9][0-9]*", i) for i in (run, attempt)) and commit
            and plan["m3_mode"] == "targeted", "Missing targeted run identity")
    profile = plan["validation_profile"]
    require(plan["scope"] == "development" and plan["policy_version"] == str(ci_profiles.VERSION),
            "Wrong targeted policy or scope")
    selected = target_lanes(profile, target, plan["m3_groups"].split(","))
    return dict(schema="qaplet-m3-targeted.v3", validation_profile=profile, plan_scope="development",
                policy_version=ci_profiles.VERSION, source=commit, target=target, runner=runner,
                run_id=run, run_attempt=attempt, plan_id=digest(plan["plan_id"]), inputs=inputs(jobs),
                lineage=digest(supply["lineage-sha256"]),
                crypto=digest(supply["crypto-sha256"]) if plan["run_crypto"] == "true" and target in ("linux-x64", "win-x64") else None,
                groups=dict.fromkeys(selected, "pass"))


def lanes(binding):
    selected = target_lanes(binding["validation_profile"], binding["target"], binding["groups"])
    return {f"{group}/{lane}": (group, lane) for group, names in selected.items() for lane in names}


def check_crypto(receipt, output, expected, supply, sealed):
    from m3_ci import CRYPTO_APPS, LOADER_MANIFEST, require_identity

    output = output.resolve()
    loader = receipt.get("loader", {})
    if receipt["target"] == "win-x64":
        require(loader == {"status": "not_applicable", "route": "Windows PE CreateProcess"},
                "Wrong Crypto Windows launch route")
        prefix = []
    else:
        require(receipt["target"] == "linux-x64" and loader.get("os") == "Linux"
                and loader.get("arch") == "x86_64" and loader.get("path"), "Missing Crypto Linux loader")
        manifest = supply / LOADER_MANIFEST
        require_identity(manifest, sealed["loaders"])
        helpers = parse_evidence_json(manifest.read_bytes())
        matches = [h for h in helpers["helpers"] if (h["os"], h["arch"]) == ("Linux", "x86_64")]
        require(helpers.get("schema_version") == 1 and helpers.get("report_kind") == "ape-loaders"
                and helpers.get("status") == "pass" and len(matches) == 1
                and matches[0]["file"] == "ape-x86_64.elf", "Wrong Crypto loader manifest")
        observed = require_identity(manifest.parent / matches[0]["file"], matches[0])
        require(observed.items() <= loader.items(), "Wrong Crypto loader identity")
        prefix = [observed["path"]]
    checks = receipt.get("crypto_preview", {})
    names = ("app-host.com", *CRYPTO_APPS)
    require(set(checks) == set(names), "Incomplete Crypto executions")
    manifest = "".join(digest(checks[n]["sha256"]) + "  " + n + "\n" for n in names)
    require(hashlib.sha256(manifest.encode("ascii")).hexdigest() == expected, "Wrong Crypto execution manifest")
    for name, value in CRYPTO_APPS.items():
        app = checks[name]
        cmd = app.get("command", {})
        stdout = output / (name + ".stdout.log")
        stderr = output / (name + ".stderr.log")
        require(cmd.get("timed_out") is False and type(cmd.get("exit_code")) is int and cmd["exit_code"] == 0
                and cmd.get("argv") == [*prefix, app["path"]] and Path(app["path"]).name == name
                and cmd.get("cwd") == str(output) and cmd.get("stdout_log") == str(stdout)
                and cmd.get("stderr_log") == str(stderr) and cmd.get("timeout_seconds") == 30
                and stdout.read_bytes().splitlines() == [value.encode("ascii")]
                and not stderr.stat().st_size, "Failed Crypto execution " + name)


def summarize(root, jobs, target, runner, archive_id, archive_digest):
    ci = ci_facts()
    require(ci and ci["runner_os"] == ("macOS" if target.startswith("darwin-") else TARGETS[target][0])
            and ci["runner_arch"] == ("ARM64" if target.endswith("-arm64") else "X64"),
            "Wrong targeted runner")
    summary = binding(jobs, ci["commit"], target, runner)
    lineage = root / "supply/lineage.json"
    sealed = parse_evidence_json(lineage.read_bytes())
    lineage_id = identity(lineage)
    require(lineage_id["sha256"] == summary["lineage"] and sealed["source"] == summary["source"]
            and sealed["status"] == "pass" and sealed["schema"] == "qaplet-m3-ci-supply.v1",
            "Wrong targeted supply")
    common = dict(source=sealed["source"], sdk=digest(sealed["sdk"]), recipe=digest(sealed["recipe"]),
                  lineage=lineage_id, ci=ci, target=target, status="pass",
                  **{key: summary[key] for key in ("plan_id", "validation_profile", "policy_version", "plan_scope")})
    results = root / "results"
    path = results / "groups.json"
    report = parse_evidence_json(path.read_bytes())
    expected = lanes(summary)
    require(report.items() >= dict(**common, schema="qaplet-m3-ci-groups.v1", scope="targeted-feedback",
                                   runner=runner, selected_groups=list(summary["groups"]),
                                   group_statuses=summary["groups"], failed_lanes=[], missing_lanes=[]).items()
            and report["formal_m3"] is False and report["lanes"].keys() == expected.keys(),
            "Incomplete or mismatched targeted groups")
    if summary["crypto"]:
        require("engine/startup" in expected, "Missing Crypto startup lane")
    receipts = {}
    for name, (group, lane) in expected.items():
        lane_path = results / name / "lane.json"
        row = report["lanes"][name]
        receipt = parse_evidence_json(lane_path.read_bytes())
        require(row["group"] == group and row["lane"] == lane and row["status"] == "pass"
                and type(row["exit_code"]) is int and row["exit_code"] == 0 and row["receipt"] == identity(lane_path)
                and receipt["formal_m3"] is False and receipt.items() >= dict(
                    **common, schema="qaplet-m3-ci-lane.v1", scope=lane, feedback_group=group).items(),
                "Incomplete or mismatched targeted lane " + name)
        if summary["crypto"] and name == "engine/startup":
            check_crypto(receipt, lane_path.parent, summary["crypto"], root / "supply", sealed)
        if group == "endurance":
            development_workload(summary["validation_profile"], lane, receipt["workload"])
        receipts[name] = row["receipt"]["sha256"]
    require(re.fullmatch("[1-9][0-9]*", archive_id), "Missing targeted result archive")
    return dict(summary, lanes=receipts, report=identity(path)["sha256"], archive_id=archive_id,
                archive_sha256=digest(archive_digest.removeprefix("sha256:")))


def verify(jobs, selection, replay):
    import evidence_m3_native_provider as provider

    root = replay.parent if replay else Path("out")
    folders = list((root / "m3-summaries").iterdir())
    commit = selection["commit"]
    hosts = selection["m3_matrix"]["include"]
    expected = {row["target"]: binding(jobs, commit, **row) for row in hosts}
    require(expected and len(folders) == len(expected) == len(hosts), "Missing or duplicate targeted host")
    run, attempt = int(os.environ["GITHUB_RUN_ID"]), int(os.environ["GITHUB_RUN_ATTEMPT"])
    suffix = f"-{commit}-{attempt}"
    required = {name + suffix: number for name, number in inputs(jobs).items()}
    names = {*required, *(f"m3-targeted-{target}{suffix}" for target in expected), *(p.name for p in folders)}
    if replay:
        rows, _ = provider.catalogue_rows(identity(root / "artifacts.json"), root, unique_names=names)
    else:
        from ci_m3_replay import catalog
        context = dict(repository=os.environ["GITHUB_REPOSITORY"], run_id=run)
        output = root / "m3-gate"
        output.mkdir(parents=True, exist_ok=True)
        rows, _ = catalog(output, context, os.environ["GITHUB_TOKEN"], names)

    # For PRs the provider records the head, while the checkout and receipts
    # identify the tested merge. Both are bound by the recomputed plan.
    head = selection["event_inputs"].get("pull_request", {}).get("head", {}).get("sha", commit)
    archives = {row["name"]: row for row in rows.values()}
    claimed = {name for name in archives if name.startswith("m3-summary-") and suffix + "-" in name}
    require(claimed == {p.name for p in folders}, "Missing or duplicate targeted summary")
    for name in names:
        row = archives.get(name)
        require(row and row["expired"] is False and provider.positive(row["size_in_bytes"])
                and row["workflow_run"]["id"] == run and row["workflow_run"]["head_sha"] == head
                and re.fullmatch("sha256:[a-f0-9]{64}", row["digest"])
                and (name not in required or str(row["id"]) == required[name]),
                "Missing or mismatched M3 archive " + name)
        provider.require_run_attempt(row, attempt, selection["event"])

    results = {}
    for folder in folders:
        path = folder / "summary.json"
        require(list(folder.iterdir()) == [path], "Missing or duplicate targeted summary file")
        summary = parse_evidence_json(path.read_bytes())
        target = summary["target"]
        require(target in expected and target not in results, "Unexpected or duplicate targeted host")
        require(folder.name == f"m3-summary-{target}{suffix}-{identity(path)['sha256']}",
                "Wrong targeted summary digest")
        original = archives[f"m3-targeted-{target}{suffix}"]
        receipts = summary["lanes"]
        require(receipts.keys() == lanes(expected[target]).keys()
                and len({digest(value) for value in receipts.values()}) == len(receipts)
                and summary == dict(expected[target], lanes=receipts, report=digest(summary["report"]),
                                    archive_id=str(original["id"]), archive_sha256=original["digest"][7:]),
                "Incomplete or mismatched targeted summary")
        results[target] = folder.name
    return results


if __name__ == "__main__":
    env = os.environ
    result = summarize(Path("out/m3-ci"), parse_evidence_json(env["CI_JOB_RESULTS"]), env["M3_TARGET"],
                       env["M3_RUNNER"], env["ARCHIVE_ID"], env["ARCHIVE_DIGEST"])
    output = Path("out/m3-summary/summary.json")
    write_json(output, result, exclusive=True)
    with Path(env["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
        print("sha256=" + identity(output)["sha256"], file=stream)
