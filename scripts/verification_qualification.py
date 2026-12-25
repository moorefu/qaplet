#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Join independent Guest, disconnected rebuild and Windows originals to the event plan."""

import argparse
import hashlib
import json
import os
from pathlib import Path

from ci_full import require
from workflow_support import parse_evidence_json, read_json, write_json

ROOT = Path(__file__).resolve().parents[1]


def guest(plan, verify):
    import ci_m3_replay as replay
    from input_lock import InputLock
    from verification_plan import build_semantic_plan
    from ci_tiers import plan as original_plan

    token = os.environ.pop("GITHUB_TOKEN")
    event = Path(os.environ["GITHUB_EVENT_PATH"])
    name = os.environ["GITHUB_EVENT_NAME"]
    ref = os.environ["GITHUB_REF"]
    change = original_plan(argparse.Namespace(event_name=name, event_json=event, ref=ref, changed_paths=None,
                                              conservative_diff=True))
    payload = read_json(event)
    if name == "workflow_dispatch":
        change["delivery_intent"] = payload["inputs"]["delivery_intent"]
    require(build_semantic_plan(change) == plan and "guest_payload" in plan["artifacts"], "Wrong Guest plan")
    origin = plan["source"]
    output = ROOT / ("out/guest-readback" if verify else "out/m3-guest")
    output.mkdir(parents=True)
    context = dict(repository=origin["repository"], repository_id=int(os.environ["GITHUB_REPOSITORY_ID"]),
                   run_id=int(origin["run_id"]), attempt=int(origin["attempt"]), ref=ref, source_commit=origin["commit"])
    head = dict(ref=payload["pull_request"]["head"]["ref"] if name == "pull_request" else ref.split("/", 2)[-1],
                sha=origin["head"])
    if name in ("workflow_dispatch", "push"):
        context["dispatch_event" if name == "workflow_dispatch" else "push_event"] = replay.identity(event)
    names = replay.required_names(context, "targeted")
    if verify:
        names.append(f"m3-guest-{origin['commit']}-{origin['attempt']}")
    rows, _ = replay.catalog(output, context, token, names)
    originals = replay.download(output, replay.select(context, head, rows, names), token)
    transfer = originals.pop() if verify else None
    archive = ROOT / ".cache/downloads/cosmocc.zip"
    replay.provider.checked_identity(archive, InputLock().component("cosmocc")["archive"])
    binding = dict(scope="qualification", producer_manifest=os.environ["PRODUCER_MANIFEST"],
                   plan_id=plan["plan_id"], head=head, origin=origin,
                   provider={key: context[key] for key in replay.RUN_KEYS}, oracle_lock_uploaded=True,
                   workloads=plan["workloads"], target="linux-arm64", page_size=65536,
                   supplies=[dict(id=row["id"], name=row["name"], sha256=row["archive"]["sha256"],
                                  size_bytes=row["archive"]["size_bytes"]) for row in originals])
    require(len(binding["supplies"]) == 6, "Incomplete Guest supply")
    receipt = dict(timings_seconds={})
    replay.split_guests(output, receipt, binding, originals, archive, transfer)
    write_json(output / "receipt.json", receipt)


def check_pages(plan, root, jobs):
    from sdk_guest import catalog
    native = read_json(root / "results/linux-arm64/_executions/runtime_startup.json")
    host = native["host"]
    require((host["os"], host["execution_arch"], host["execution_mode"]) == ("Linux", "aarch64", "native"),
            "Missing native ARM64 observation")
    page = host["page_size"]
    require(page in (4096, 65536), "Unknown native page size")
    if page == 65536:
        return  # The full Core reader requires the native deep probe and the 4 KiB supplement.
    report = read_json(root / "pages/sdk/import.json")
    expected = {case["case_id"] for case in catalog(65536)}
    require(report["status"] == "pass" and report["evidence_verified"] is True
            and report["qaplet_commit"] == plan["source"]["commit"] and report["plan_id"] == plan["plan_id"]
            and report["page_size"] == report["guest"]["page_size"] == 65536
            and report["guest"]["architecture"] == "aarch64" and report["execution_mode"] == "emulated-system"
            and len(report["cases"]) == len(expected) and set(report["required_cases"]) == expected
            and jobs["page-gaps"]["outputs"]["sdk_plan_id"] == plan["plan_id"], "Incomplete SDK guest")
    for probe in ("process", "tty", "stdio", "waker"):
        item = read_json(root / f"pages/m2/{probe}.json")
        require(item["status"] == "pass" and item["cases"] and all(c["status"] == "pass" for c in item["cases"]),
                "Guest probe failed " + probe)


def check_guest(plan, root, jobs):
    raw = (root / "guest.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == jobs["guest-readback"]["outputs"]["digest"], "Guest digest differs")
    check_guest_records(plan, parse_evidence_json(raw), jobs["producer"]["outputs"]["manifest"])


def check_guest_records(plan, report, manifest):
    from ci_m3_replay import GUEST_SCOPES, SUPPLY_ROLES
    source = plan["source"]
    require(report["status"] == "pass"
            and report["scope"] == "qualification" and report["plan_id"] == plan["plan_id"]
            and report["producer_manifest"] == manifest
            and report["workloads"] == plan["workloads"] and report["origin"] == source
            and report["page_size"] == 65536 and report["target"] == "linux-arm64"
            and report["product"]["source"] == source["commit"], "Guest origin differs")
    expected = [f"{role}-{source['commit']}-{source['attempt']}" for role in SUPPLY_ROLES]
    require([row["name"] for row in report["supplies"]] == expected
            and len({row["id"] for row in report["supplies"]}) == len(expected), "Guest supply set differs")
    seen = set()
    for name, lanes in GUEST_SCOPES.items():
        section = report[name]
        require(set(section["lanes"]) == lanes and section["status"] == "pass"
                and section["evidence_verified"] is True and section["execution_mode"] == "emulated-system"
                and section["provider"] == report["provider"]["provider"], "Incomplete Guest replay " + name)
        seen.update(row["report_id"] for row in section["lanes"].values())
    require(len(seen) == 9, "Duplicate Guest execution")


def check_windows(plan, root, jobs):
    import ci_network
    digest = jobs["producer"]["outputs"]["network"]
    require(ci_network.check_supply(digest) == digest, "Windows trial supplier differs")
    for host, folder in (("linux-x64", "hosted"), ("win-x64", "windows")):
        differential = read_json(root / "results" / host / "_executions/network_loopback.json")
        ci_network.check_receipt(host, digest, read_json(root / folder / "receipt.json"),
                                 differential=differential, trial=root / "windows/offline.json")
    check_windows_diagnostics(root)


def check_windows_diagnostics(root):
    expected = read_json(root / "results/linux-x64/linux-x64-sdk_cli_consumer.json")
    for key in ("run", "m3-windows-diagnostics"):
        report = read_json(root / f"windows/{key}.json")
        require(report["scope"] == key and report["status"] == "pass" and report["host"]["os"] == "Windows"
                and report["consumer_report"]["sha256"] == expected["artifact_lineage"]["raw_report"]["sha256"]
                and report["cases"] and all(c["status"] == "pass" for c in report["cases"]),
                "Windows CLI diagnostics differ")


def check_core(plan, root, jobs):
    data = read_json(root / "core.json")["core"]
    require(data["status"] == "pass" and len(data["coverage"]) == 6
            and data["offline"]["status"] == "pass" and len(data["offline"]["cases"]) == 16,
            "Missing full Core, page or disconnected rebuild evidence")
    for producer in data["producers"].values():
        ci = producer["ci"]
        require((ci["run_id"], ci["run_attempt"], ci["commit"]) ==
                tuple(plan["source"][key] for key in ("run_id", "attempt", "commit")), "Wrong Core origin")
    return data


def supplements():
    from verification_catalog import load_policies
    policies = load_policies()
    rows = policies["qualification_readbacks"]
    readers = {fn.__name__: fn for fn in (check_core, check_pages, check_guest, check_windows)}
    require(len(rows) == len(readers) and {item["reader"] for item in rows.values()} == set(readers)
            and all(item["jobs"] and item["target"] in policies["qualification_targets"] for item in rows.values()),
            "Incomplete qualification readback catalog")
    return [(cid, item["target"], item["jobs"], readers[item["reader"]]) for cid, item in rows.items()]


def readback(plan, root, jobs):
    for cid, target, prerequisites, verify in supplements():
        try:
            for job in prerequisites:
                require(jobs[job]["result"] == "success", job + " did not pass")
            verify(plan, root, jobs)
            yield cid, target, ""
        except (KeyError, TypeError, ValueError, OSError, AttributeError) as error:
            yield cid, target, str(error)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("guest", "verify"))
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    guest(read_json(args.plan), args.phase == "verify")
