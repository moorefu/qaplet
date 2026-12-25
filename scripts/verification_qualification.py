#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Join independent Guest, disconnected rebuild and Windows originals to the event plan."""

import argparse
import hashlib
import json
import os
from pathlib import Path

from ci_full import require
from workflow_support import identity, parse_evidence_json, read_json, write_json

ROOT = Path(__file__).resolve().parents[1]


def prepare_qemu(root, *, fetch=False, warm=False):
    """Read a pinned Ubuntu member independently of the guest transfer. Never install or execute it."""
    import io
    import subprocess
    import tarfile
    import tempfile
    from core_gate import same
    from evidence_m3_actual64k import QEMU_ID, QEMU_MEMBER
    from evidence_m3_native_provider import checked_identity
    from workflow_support import acquire_archive

    name = "qemu-system-arm_6.2+dfsg-2ubuntu6.32_amd64.deb"
    archive = root / ".cache/guest-raw/tools" / name
    installed = Path("/") / QEMU_MEMBER
    if not warm and installed.is_file() and same(identity(installed), QEMU_ID):
        return identity(installed)
    # The signed jammy-updates Packages index locks the archive independently
    # of the runner distribution, so warming on Ubuntu 24.04 also works.
    acquire_archive(archive, dict(url="https://archive.ubuntu.com/ubuntu/pool/main/q/qemu/" + name,
        size_bytes=10070682, sha256="d8af25c8ca8b99e18dab05cfd0c21ca04f30e1f8c496727057a29c69ff972c7b"), fetch=fetch)
    selected = root / ".cache/guests/tools" / installed.name
    require(selected.resolve() == selected and not selected.is_symlink(), "Aliased QEMU readback path")
    if not selected.exists():
        selected.parent.mkdir(parents=True, exist_ok=True)
        data = subprocess.check_output(["dpkg-deb", "--fsys-tarfile", archive], timeout=60)
        with tempfile.TemporaryDirectory(dir=selected.parent) as directory, tarfile.open(fileobj=io.BytesIO(data)) as package:
            member = package.getmember("./" + QEMU_MEMBER)
            require(member.isfile() and member.size == QEMU_ID["size_bytes"], "Unexpected QEMU package member")
            staged = Path(directory) / installed.name
            staged.write_bytes(package.extractfile(member).read())
            checked_identity(staged, QEMU_ID)
            staged.replace(selected)
    return checked_identity(selected, QEMU_ID)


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


def check_page_observations(raw):
    """Compare the deep probe's original NDJSON to the Core semantic contract."""
    import pages64k
    from core_gate import unique

    deep = {"pages64k." + name: 0 for name in pages64k.REQUIRED}
    deep.update({"pages64k.environment": 65536, "pages64k.unaligned-munmap-rejected": 22,
                 "pages64k.zero-map-rejected": 22, "pages64k.unaligned-map-rejected": -1,
                 "pages64k.unaligned-file-map-rejected": 22, "pages64k.zip-missing-rejected": 2})
    rows = unique([parse_evidence_json(line) for line in raw.splitlines()])
    require(rows.keys() == deep.keys() and all(
        row["status"] == "pass" and type(row["actual"]) is type(row["expected"]) is int
        and row["actual"] == row["expected"] == deep[key] for key, row in rows.items()),
        "Incomplete or incorrect 64 KiB observations")
    errno = rows["pages64k.unaligned-map-rejected"]["observed_errno"]
    require(type(errno) is int and errno in (1, 22), "Wrong unaligned map refusal")
    return sorted(deep)


def check_page_pipe(raw, case):
    import m2_stdio

    row = parse_evidence_json(raw)
    m2_stdio.collect({"cases": []}, [row], dict(case, timed_out=False), {"pipe.backpressure"}, {"os": "Linux"})
    pipe = row["actual"]
    require(pipe["filled"] >= 65536 and pipe["drained"] == pipe["write"] == 65536
            and pipe["requested"] == 131072 and pipe["errno"] == 11, "64 KiB pipe boundary differs")


def check_delta_outputs(commands, cases, evidence):
    """Replay the page-specific observations from the captured process bytes."""
    import m2_guest_cli_matrix as cli
    import pages64k
    import sdk_guest
    from arm64_guest import SDK_DEVELOPMENT_COMMAND_TIMEOUT
    from core_gate import unique

    signals = unique([row for row in cli.catalog() if row["kind"] == "signal" and row["mode"] in ("output", "help")])
    partial = unique(sdk_guest.catalog(65536))["qaplet-host.m2-process-js-partial"]
    expected = {*unique(pages64k.guest_commands()), partial["case_id"], *signals, "m2-stdio.pipe.backpressure"}
    require(commands.keys() == cases.keys() == expected, "Incomplete page delta commands")
    pages64k.check_probe_commands(commands, cases)
    require(commands[partial["case_id"]] == partial, "Wrong SDK partial-write assertion")
    for name, case in cases.items():
        command = commands[name]
        require(case["argv"] == command["argv"] and case["cwd"] == "/" and case["exit_code"] == 0
                and case["timeout_seconds"] == SDK_DEVELOPMENT_COMMAND_TIMEOUT
                and case["expected"] == {k: v for k, v in command.items() if k.startswith("expected_")}
                and not evidence.read(case["stderr_log"]), "Wrong page delta command: " + name)
        raw = evidence.read(case["stdout_log"])
        if name == "pages64k.suite":
            observations = check_page_observations(raw)
        elif name in signals:
            actual = cli.inspect_cli_capture(signals[name], raw)["actual"]
            require(actual["pipe_capacity_bytes"] == 65536 and actual["controller_child_reaped"] is True,
                    "Wrong CLI pipe size or missing child cleanup")
        elif name == partial["case_id"]:
            require(raw == partial["expected_stdout"].encode(), "Wrong runtime result: " + name)
        elif name == "m2-stdio.pipe.backpressure":
            check_page_pipe(raw, case)
        else:
            require(parse_evidence_json(raw) == dict(probe="pages64k", arch="aarch64", page_size=65536),
                    "64 KiB loader or shell facts differ")
    return observations


def verify_page_delta(supply, cache, output, plan_id, **options):
    """Read back a single page-size experiment. Never issue a qualification verdict."""
    import stat
    from uuid import UUID
    from arm64_guest import cpio
    from core_gate import Evidence, unique, verify_guest_transport
    from qualification_guest import build_delta_manifest
    from sdk_guest import verify_64k_init

    supply, cache, output = (path.resolve() for path in (supply, cache, output))
    selected = build_delta_manifest(supply, cache, plan_id, **options)
    plan_id = selected["sdk_development_plan_id"]
    evidence = Evidence({}, output)
    ref = identity(output / "guest.json")
    item = evidence.report(ref, "arm64-guest")
    report_id = item["report_id"]
    producer_ci = read_json(supply / "sdk/build.json")["ci"] or {}
    require(all((item["ci"] or {}).get(k) == producer_ci.get(k) for k in ("commit", "run_id", "run_attempt")),
            "Guest execution differs from the SDK run or attempt")
    require(str(UUID(report_id)) == report_id and item["plan_id"] == plan_id
            and item["manifest"] == identity(output / "manifest.json")
            and evidence.json(item["manifest"]) == selected and item["files"] == selected["files"],
            "Wrong page delta plan or payload")
    qemu = item["qemu"]
    raw = output / "evidence" / report_id
    require(qemu["rootfs"] == identity(cache / "build" / report_id / "initramfs.cpio.gz")
            and qemu["init"] == identity(raw / "init") and qemu["protocol"]["log"] == identity(raw / "qemu-evidence.log")
            and qemu["serial_log"] == identity(raw / "qemu-serial.stdout.log")
            and qemu["stderr_log"] == identity(raw / "qemu-serial.stderr.log"), "Wrong page delta boot evidence")
    _, cases = verify_guest_transport(evidence, item, {}, sdk_64k=True, sdk_development=True)
    init = evidence.read(qemu["init"])
    token = "QAPLET_" + report_id.replace("-", "")
    verify_64k_init(init, selected, token)
    serial = evidence.read(qemu["serial_log"])
    require((token + " DONE ").encode() in serial and serial.rstrip().endswith(b"reboot: Power down"),
            "Truncated page delta serial console")
    lock = read_json(ROOT / "guests/arm64.lock.json")
    unpacked = cache / "unpacked" / lock["profiles"]["65536"]["id"]
    mode = stat.S_IFREG | 0o755
    files = {"init": (mode, init)}
    for entry in item["files"]:
        files[entry["guest_path"].lstrip("/")] = (mode, evidence.read(entry))
    if "base" in qemu:
        from evidence_m3_actual64k import checked_base
        expected = checked_base(cache, item) + cpio(files, section="overlay")
    else:
        for name, entry in lock["rootfs_files"].items():
            path = unpacked / entry["package"].removesuffix(".deb") / entry["path"]
            files[name] = (mode, evidence.read(dict(entry, path=str(path))))
        expected = cpio(files)
    require(expected == evidence.read(qemu["rootfs"]), "Page delta initramfs contents differ")
    deep = check_delta_outputs(unique(selected["commands"]), cases, evidence)
    return dict(scope="page_delta", status="pass", evidence_verified=True, release_ready=False,
                plan_id=plan_id, source=selected["source"], execution_mode="emulated-system", native_arm64_slot=False,
                page_size=item["guest"]["page_size"], report_id=report_id, guest_report=ref,
                manifest=item["manifest"], rootfs=qemu["rootfs"], commands=list(cases), observations=deep,
                **{k: selected[k] for k in ("producer_manifest", "workloads", "origin", "target", "scripts") if k in selected})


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


def check_windows_offline(plan, root, jobs):
    import ci_network

    producer = jobs["producer"]["outputs"]
    offline = jobs["windows-offline-trial"]
    require("windows_trial" in plan["artifacts"] and "win-x64" in plan["targets"]
            and offline["result"] == "success", "Missing Windows offline execution")
    path = root / "windows/offline.json"
    require(identity(path)["sha256"] == offline["outputs"]["digest"], "Windows offline digest differs")
    supplied = ci_network.check_offline_supply(producer["offline"])
    require(supplied["profile"] == ("combined" if "evidence_bundle" in plan["artifacts"] else "network"),
            "Windows offline profile differs")
    actual = ci_network.replay_offline(path.parent, plan["source"], plan["plan_id"],
                                       producer["manifest"], producer["offline"])
    require(read_json(path) == actual, "Windows offline summary contradicts originals")
    return supplied["files"]


def check_windows(plan, root, jobs):
    import ci_network
    offline = check_windows_offline(plan, root, jobs)
    digest = jobs["producer"]["outputs"]["network"]
    require(ci_network.check_supply(digest) == digest, "Windows trial supplier differs")
    files = read_json(ci_network.KIT / "manifest.json")["files"]
    require(all(files["combined/" + k] == offline[k] for k in ("qaplet-one.com",
                *(app + ext for app in ci_network.APPS for ext in (".com", ".qjb")))), "Windows combined inputs differ")
    for host, folder in (("linux-x64", "hosted"), ("win-x64", "windows")):
        differential = read_json(root / "results" / host / "_executions/network_loopback.json")
        ci_network.check_receipt(host, digest, read_json(root / folder / "receipt.json"), differential=differential)
    check_windows_diagnostics(root)


def check_windows_diagnostics(root, *, legacy=False):
    expected = read_json(root / "results/linux-x64/linux-x64-sdk_cli_consumer.json")
    digest = expected["artifact_lineage"]["raw_report"]["sha256"]
    diagnostic = "m3-windows-diagnostics"
    if not legacy:
        diagnostic = "windows-cli-diagnostics"
        raw = root / "results/linux-x64/_executions/sdk_cli_consumer.json"
        require(identity(raw)["sha256"] == digest, "Linux CLI execution differs")
        linux = read_json(raw)
        digest = linux["consumer_report"]["sha256"]
        supplied, = (row for row in read_json(root / "hosted/manifest.json")["producer"]
                     if row["name"] == "cli-contract/build.json")
        require(linux["scope"] == "cli-consume" and linux["status"] == "pass"
                and digest == supplied["sha256"], "CLI build differs from Ubuntu producer")
    for key in ("run", diagnostic):
        report = read_json(root / f"windows/{key}.json")
        require(report["scope"] == key and report["status"] == "pass" and report["host"]["os"] == "Windows"
                and report["consumer_report"]["sha256"] == digest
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
    from build_ape import BuildError
    parser = argparse.ArgumentParser(description=__doc__)
    phases = parser.add_subparsers(dest="phase", required=True)
    tool = phases.add_parser("prepare-qemu")
    tool.add_argument("--fetch", action="store_true", help="Allow fetching the pinned original Ubuntu package")
    tool.add_argument("--warm", action="store_true", help="Check the archive even when the installed member matches")
    for phase in ("guest", "verify"):
        phases.add_parser(phase).add_argument("--plan", type=Path, required=True)
    delta = phases.add_parser("verify-page-delta")
    for name in ("supply", "cache", "output"):
        delta.add_argument("--" + name, type=Path, required=True)
    choice = delta.add_mutually_exclusive_group(required=True)
    choice.add_argument("--plan-id")
    choice.add_argument("--plan", type=Path)
    delta.add_argument("--producer-manifest")
    args = parser.parse_args()
    if args.phase == "prepare-qemu":
        print(json.dumps(prepare_qemu(ROOT, fetch=args.fetch, warm=args.warm)))
    elif args.phase == "verify-page-delta":
        try:
            print(json.dumps(verify_page_delta(args.supply, args.cache, args.output, args.plan_id,
                                              plan=args.plan, producer_manifest=args.producer_manifest)))
        except (BuildError, OSError, KeyError, TypeError, ValueError, AttributeError) as error:
            parser.exit(1, f"64 KiB page delta rejected: {error}\n")
    else:
        guest(read_json(args.plan), args.phase == "verify")
