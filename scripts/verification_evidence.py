#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Aggregate semantic receipts and issue a fail-closed gate decision."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any, Mapping

from verification_catalog import load_contracts, load_policies, load_targets
from verification_catalog import native_qualification, validate_platforms
from verification_lineage import ProducerManifest
from workflow_support import parse_evidence_json
from verification_plan import selected_target, matrix
from verification_model import SCHEMA_VERSION, receipt_from_dict
from verification_runner import _expected_host, input_digest_for, report_status


def _read_json_files(results_dir: Path):
    for path in sorted(results_dir.rglob("*.json")):
        if "_executions" in path.relative_to(results_dir).parts:
            continue
        try:
            value = parse_evidence_json(path.read_bytes())
        except (OSError, ValueError):
            value = None
        yield path, value if isinstance(value, Mapping) else {}


def _scope(contract, target, policies, targets, current):
    if contract.kind == "release" or contract.test_family in {"release_contracts", "release_validation"}:
        return "release"
    if contract.test_family.startswith("application") or contract.kind == "application":
        return "application"
    if contract.id in policies["not_implemented_contracts"] and contract.id not in policies["release_required_contracts"]:
        return "not_implemented"
    if contract.id == "compatibility.node_api" and current == "core":
        return "core"
    if contract.test_family in {"guest_contracts", "qualification", "compatibility_contracts"}:
        return "qualification"
    if target in policies["ordinary_push_targets"]:
        return "core"
    if not targets[target].release_supported:
        return "platform_optional"
    # A supported target selected by an integration plan is a real obligation.
    return "core" if current == "core" else "qualification"


def _bound_report(path, expected, mismatch):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(mismatch)
    return parse_evidence_json(raw)


def _native_loader(target, raw, inputs):
    system, arch = _expected_host(target)
    host = raw["host"]
    if (host["os"], host["execution_arch"]) != (system, arch):
        return False
    if system == "Windows":
        return raw["loader"] == {"status": "not_applicable", "route": "Windows PE CreateProcess"} and not raw.get("loader_manifest")
    path = "loaders/ape-" + arch + (".macho" if system == "Darwin" else ".elf")
    if target == "linux-arm64":
        if host["page_size"] not in (4096, 65536):
            return False
        if host["page_size"] == 4096:
            path = "official-arm64/ape-aarch64.elf"
    return (raw["loader"]["sha256"] == inputs[path]
            and raw["loader_manifest"]["sha256"] == inputs["loaders/helpers.json"])


def _darwin_probe(source, target, raw, inputs, files, execution, startup):
    """Replay selected native cases directly in the absence of the full Core matrix."""

    host, ci, loader = raw["host"], raw["ci"], raw["loader"]
    system, arch = _expected_host(target)
    if (raw["report_kind"] != ("ape-startup" if startup else "native-io")
            or not _native_loader(target, raw, inputs)
            or (ci["commit"], ci["run_id"], ci["run_attempt"]) !=
               (source["commit"], source["run_id"], source["attempt"])
            or ci["runner_os"] != "macOS" or ci["runner_arch"] != ("ARM64" if arch == "aarch64" else "X64")
            or not host["kernel"] or host["page_size"] <= 0 or host["cpu"] != arch
            or host["execution_mode"] != "native"
            or host["translation"]["sysctl.proc_translated"]["stdout"].strip() == "1"
            or (arch != "aarch64" and host["translation"]["hw.optional.arm64"]["stdout"].strip() == "1")
            or (loader["os"], loader["arch"]) != (system, arch)
            or (startup and loader["sha256_after"] != loader["sha256"])
            or (startup and arch == "aarch64" and loader["signature_verification"]["exit_code"] != 0)):
        raise ValueError("Darwin probe origin, loader or architecture differs")
    from core_gate import interval, same

    interval(raw)
    producer = "core/build-info.json" if startup else "io/build-info.json"
    if (type(raw["schema_version"]) is not int or raw["schema_version"] != 1
            or raw["status"] != "pass" or raw["controlled_probe"] is not False
            or not same(raw["producer_report"], files[producer])
            or inputs[producer] != raw["producer_report"]["sha256"]):
        raise ValueError("Darwin producer binding differs")
    prefix = [["/usr/sbin/sysctl", "-n", key] for key in ("sysctl.proc_translated", "hw.optional.arm64")]
    if startup and arch == "aarch64":
        prefix.append(["/usr/bin/codesign", "--verify", "--strict", loader["path"]])
    if [cmd["argv"] for cmd in raw["commands"][:len(prefix)]] != prefix:
        raise ValueError("Darwin host probes differ")
    root = execution / ("startup" if startup else "io") / "evidence"
    logs = root / raw["report_id"]
    if logs.resolve().parent != root.resolve():
        raise ValueError("Unexpected native report path")
    for cmd in raw["commands"][:len(prefix)]:
        signature = "--verify" in cmd["argv"]
        key = "loader-signature" if signature else cmd["argv"][-1]
        expected = loader["signature_verification"] if signature else host["translation"][key]
        if (cmd["timed_out"] is not False or type(cmd["exit_code"]) is not int
                or cmd["exit_code"] != expected["exit_code"]
                or any((logs / f"{key}.{stream}.log").read_bytes().decode() != expected[stream]
                       for stream in ("stdout", "stderr"))):
            raise ValueError("Darwin host result differs")
    if startup:
        _darwin_startup(raw, files, logs)
    else:
        _darwin_io(raw, files, logs)


def _darwin_io(raw, files, logs):
    from core_gate import same, unique
    from native_io import REQUIRED, matches_contract

    host, fixture = raw["execution"], raw["process_fixture"]
    loader = raw["loader"]["path"]
    artifact, = raw["artifacts"]
    expected = ["os", "kernel", "page_size", "execution_arch", "execution_mode"]
    if (raw["scope"] != "host" or any(host[k] != raw["host"][k] for k in expected)
            or not same(artifact, files["io/artifacts/native-io.com"]) or not same(fixture, artifact)):
        raise ValueError("Darwin I/O fixture or host differs")
    cases = unique(raw["cases"])
    observations = unique([parse_evidence_json(line) for line in (logs / "suite.stdout.log").read_bytes().splitlines()])
    if set(cases) != REQUIRED or set(observations) != REQUIRED or (logs / "suite.stderr.log").read_bytes():
        raise ValueError("Incomplete Darwin I/O originals")
    binary = logs / "进程 空格 fixture" / "native io.com"
    if (len(raw["commands"]) != 3 or fixture["child_argv"] != ["--child", "参数 空格", 'quote"slash\\', "literal&|;$()"]
            or not fixture["path"].endswith("/" + binary.relative_to(logs.parent).as_posix())
            or binary.stat().st_size != fixture["size_bytes"]
            or hashlib.sha256(binary.read_bytes()).hexdigest() != fixture["sha256"]):
        raise ValueError("Darwin Unicode executable differs")
    command = raw["commands"][-1]
    if (command["argv"] != [loader, fixture["path"], "--suite", "--launcher", loader]
            or command["exit_code"] != 0 or command["timed_out"]):
        raise ValueError("Darwin I/O command differs")
    for key, case in cases.items():
        row = observations[key]
        if (row["status"] != "pass" or case["commands"] != [command] or case["status"] != "pass"
                or not same(case["artifact"], artifact) or row["actual"] != case["actual"]
                or not matches_contract(case, host)):
            raise ValueError("Darwin I/O semantic mismatch")


def _darwin_startup(raw, files, logs):
    from core_gate import same, unique
    from startup import CASES, evaluate_case

    host, loader = raw["host"], raw["loader"]
    artifacts = unique(raw["artifacts"], "name")
    cases = unique(raw["cases"])
    if set(artifacts) != {row[1] for row in CASES} or set(cases) != {row[0] for row in CASES}:
        raise ValueError("Incomplete Darwin startup")
    prefix = 3 if host["execution_arch"] == "aarch64" else 2
    if raw["commands"][prefix:] != [cmd for row in CASES for cmd in cases[row[0]]["commands"]]:
        raise ValueError("Darwin startup command list differs")
    for case_id, name, args, kind in CASES:
        artifact, case = artifacts[name], cases[case_id]
        if (not same(artifact, files["core/artifacts/" + name + ".com"])
                or artifact["sha256_after"] != artifact["sha256"] or not same(artifact, case["artifact"])):
            raise ValueError("Darwin startup binary differs")
        command, = case["commands"]
        if command["argv"] != [loader["path"], artifact["path"], *args]:
            raise ValueError("Darwin startup invocation differs")
        out, err = [(logs / f"{case_id}.{stream}.log").read_bytes().decode() for stream in ("stdout", "stderr")]
        replay = evaluate_case(case_id, name, kind, host, command, out, err, artifact)
        if case["status"] != "pass" or replay["status"] != "pass" or replay["actual"] != case["actual"]:
            raise ValueError("Darwin startup output differs")


def _preview_command(command, target, raw_path):
    # Paths belong to the consumer. The independent Linux reader also sees Windows separators.
    if not isinstance(command, (list, tuple)) or len(command) != 9 or not all(isinstance(v, str) and v for v in command):
        return False
    saved = raw_path.with_suffix(".command.json")
    if saved.is_symlink() or not saved.is_file() or parse_evidence_json(saved.read_bytes()) != list(command):
        return False
    args = [v.replace("\\", "/") for v in command] if target == "win-x64" else list(command)
    return (args[:2] == ["python", "scripts/preview_tag.py"]
            and args[2:] == ["verify", "--plan", "out/verification/plan.json", "--target", target, "--report",
                             f"out/verification/results/{target}/_executions/packaging_release_manifest.json"])


def _problem(plan, contract, target, receipt, manifest, directory):
    if receipt.get("source_commit") != plan["source"]["commit"]:
        return "receipt source commit differs from plan"
    if receipt["status"] != "pass":
        return ""
    lineage = receipt.get("artifact_lineage") or {}
    if (not receipt.get("producer_manifest") or not receipt.get("command")
            or not re.fullmatch(r"[0-9a-f]{64}", str(receipt.get("input_digest", "")))
            or not lineage or receipt.get("workload_id") not in plan["workloads"]
            or receipt.get("host", {}).get("target") != target or receipt["executor"] != contract.executor
            or receipt["delivery_intent"] != plan["delivery_intent"]):
        return "missing or inconsistent command, executor, target, workload or lineage"
    if contract.kind == "product_behavior" and (
            not lineage.get("consumed_inputs") or lineage.get("source_commit") != receipt["source_commit"]
            or not receipt.get("cases") or set(receipt["cases"].values()) != {"pass"}):
        return "incomplete product lineage or nonpassing cases"
    if contract.id == "packaging.release_manifest" and not manifest:
        return "release evidence requires a producer"
    if manifest:
        from verification_public_c import HANDOFF
        if receipt.get("execution_mode") != plan["execution_mode"]:
            return "execution mode differs from plan"
        try:
            if plan["source"].get("run_id"):
                if lineage["origin"] != plan["source"] or lineage["execution"] != {
                        key: plan["source"][key] for key in ("run_id", "attempt", "commit", "repository")}:
                    return "wrong execution origin"
                actual = receipt["host"]
                arch = actual["arch"].lower()
                if (actual["os"], {"amd64": "x86_64", "arm64": "aarch64"}.get(arch, arch)) != _expected_host(target):
                    return "wrong measured execution host"
            manifest.verify_inputs(lineage["consumed_inputs"])
            if (lineage["manifest_sha256"] != manifest.signature or lineage["manifest_file"]["sha256"] != manifest.file_sha
                    or lineage["plan_id"] != plan["plan_id"]):
                return "receipt does not bind this producer"
            raw_path = directory / "_executions" / (contract.id.replace(".", "_") + ".json")
            raw = _bound_report(raw_path, lineage["raw_report"]["sha256"], "raw executor report changed")
            inputs = {row["path"]: row["sha256"] for row in lineage["consumed_inputs"]}
            digest = input_digest_for(contract.id, target, contract.compatibility, lineage["consumed_inputs"])
            if receipt["input_digest"] != digest:
                return "input digest differs from consumed inputs"
            status, _, cases = report_status(raw, 0, contract.id, full_native=native_qualification(plan))
            if contract.id == "runtime.startup" and "evidence_bundle" in plan["artifacts"]:
                from verification_product import replay_startup, startup_cases
                replay_startup(manifest, target, raw_path.parent, lineage["qualified_applications"])
                cases.update(startup_cases())
            if status != "pass" or cases != receipt["cases"]:
                return "raw report or case outcomes differ from receipt"
            if (target == "linux-x64" and plan["source"].get("run_id")
                    and contract.id in {"packaging.sdk_external", "runtime.resource_failure", "sdk.cli_consumer"}):
                from verification_lineage import verify_sdk_consumer
                verify_sdk_consumer(plan, contract, receipt["command"], inputs, raw_path)
            if contract.id == "runtime.startup" and target == "linux-arm64" and plan["source"].get("run_id"):
                from verification_runner import arm_facts
                facts = arm_facts(raw)
                if (any(receipt["host"].get(k) != v for k, v in facts.items())
                        or inputs["loaders/ape-aarch64.elf"] != facts["loader_sha256"]
                        or any(manifest.files["core/artifacts/" + name + ".com"]["sha256"] != sha
                               for name, sha in facts["artifacts"].items())):
                    return "ARM64 startup observations differ from receipt or producer"
            if contract.id == "packaging.release_manifest":
                from preview_tag import validate_receipt
                command = receipt["command"]
                if (not _preview_command(command, target, raw_path)
                        or lineage["raw_report"]["path"] != raw_path.relative_to(directory).as_posix()
                        or lineage["raw_report"]["size_bytes"] != raw_path.stat().st_size):
                    return "unbound release command or evidence path"
                validate_receipt(raw, plan, target)
            if contract.id == "planner.plan_generation" and plan["source"].get("run_id") and raw != matrix(plan):
                return "executed matrix differs from selection"
            if contract.id in ("runtime.lifecycle", "runtime.mixed") and native_qualification(plan):
                verified = raw_path.with_suffix("") / "verified.json"
                run = verified.parent / "run/report.json"
                mismatch = "continuous workload or replay identity differs"
                check = _bound_report(verified, raw["result"]["sha256"], mismatch)
                observed = _bound_report(run, check["run"]["sha256"], mismatch)
                mode = contract.id.split(".")[1]
                count = {"mixed": 100, "lifecycle": 1000}[mode]
                if (len(raw["invocations"]) != 2 or any(row["exit_code"] for row in raw["invocations"])
                        or observed["requested"] != count or observed["mode"] != mode
                        or observed["status"] != "observed" or observed["scope"] != "platform"
                        or check["host"] != observed["host"]
                        or any(check["host"][key] != raw["host"][key] for key in ("os", "execution_arch", "page_size"))
                        or any(check[key] != raw[key] or observed[key] != raw[key] for key in ("source", "sdk", "recipe"))
                        or check["producer"] != observed["producer"]
                        or observed["producer"]["sha256"] != manifest.files["endurance/report.json"]["sha256"]
                        or observed["handoff"]["sha256"] != inputs[HANDOFF]
                        or (check["source"], check["scope"], check["count"], check["mode"], check["status"]) !=
                           (plan["source"]["commit"], "platform", count, mode, "pass")):
                    return mismatch
                if target == "win-x64":
                    if observed["loader"] is not None or raw["loader"] != {
                            "status": "not_applicable", "route": "Windows PE CreateProcess"}:
                        return mismatch
                else:
                    system, arch = _expected_host(target)
                    loader = "loaders/ape-" + arch + (".macho" if system == "Darwin" else ".elf")
                    if target == "linux-arm64" and raw["host"]["page_size"] != 65536:
                        loader = "official-arm64/ape-aarch64.elf"
                    if (observed["loader"]["sha256"] != inputs[loader] or raw["loader"]["sha256"] != inputs[loader]
                            or system == "Darwin" and observed["loader_manifest"]["sha256"] != inputs["loaders/helpers.json"]):
                        return mismatch
            if "sdk_replay" in contract.capabilities:
                from verification_public_c import replay_cases
                selection = next(item for item in plan["contracts"] if item["id"] == contract.id)
                if (not cases or replay_cases(contract.id, raw) != cases or set(cases.values()) != {"pass"}
                        or raw.get("suite_groups", []) != selection.get("suite_groups", [])
                        or raw["source"] != receipt["source_commit"] or raw["target"] != target
                        or raw["workload_id"] != receipt["workload_id"]
                        or (raw["host"]["os"], raw["host"]["execution_arch"]) != _expected_host(target)
                        or raw["lineage"]["sha256"] != inputs[HANDOFF]):
                    return "replay differs from selected workload, supply or host"
            if contract.id == "network.loopback":
                from ci_network import replay_profile
                if (raw["host"]["os"], raw["host"]["execution_arch"]) != _expected_host(target):
                    return "network execution host differs from target"
                if target == "linux-x64" and "npm" not in inputs:
                    return "missing locked download fixture"
                replay_profile(raw, target, inputs)
            if contract.id == "runtime.startup":
                from startup import CASES
                expected = {case[0] for case in CASES}
                if "evidence_bundle" in plan["artifacts"]:
                    expected.update(startup_cases())
                if set(cases) != expected:
                    return "incomplete startup selection"
            if "darwin_native" in plan["artifacts"] and contract.id in ("runtime.startup", "host.native_io"):
                group = "startup" if contract.id == "runtime.startup" else "io"
                original = raw_path.parent / group / (group + ".json")
                reference = lineage["raw_report"]
                if (reference["path"] != original.relative_to(directory).as_posix()
                        or reference["size_bytes"] != original.stat().st_size
                        or _bound_report(original, reference["sha256"], "original probe changed") != raw):
                    return "Darwin original differs from receipt"
                _darwin_probe(plan["source"], target, raw, inputs, manifest.files, raw_path.parent,
                              contract.id == "runtime.startup")
            if contract.id == "sdk.public_abi":
                from sdk import NATIVE_SMOKE
                from sdk_matrix import catalog
                host = raw["host"]
                expected = ({row[0] for row in catalog(host)} if (target == "linux-x64" and receipt["workload_id"] != "feedback_short") or native_qualification(plan) else
                            {"qaplet-host." + suffix for suffix in NATIVE_SMOKE})
                if set(cases) != expected:
                    return "incomplete SDK case inventory"
            if {"sdk_client", "public_c", "sdk_replay"}.intersection(contract.capabilities):
                if not _native_loader(target, raw, inputs):
                    return "native loader differs from measured host or supply"
            if "sdk_client" in contract.capabilities:
                if (not raw.get("replay") or raw["source"] != receipt["source_commit"]
                        or raw["target"] != target or raw["workload_id"] != receipt["workload_id"]
                        or raw["lineage"]["sha256"] != inputs[HANDOFF]
                        or raw["executables"]["cli"]["sha256"] != inputs["sdk/artifacts/qaplet.com"]):
                    return "CLI command differs from SDK supply"
            if "public_c" in contract.capabilities:
                from verification_public_c import CLIENTS, recipe
                command = receipt["command"]
                if (not isinstance(command, list) or len(command) < 2
                        or command[1].replace("\\", "/").split("/")[-1] != "verification_public_c.py"
                        or command.count("--contract") != 1 or command[-1] == "--contract"
                        or command[command.index("--contract") + 1] != contract.id):
                    return "public C command differs from selected contract"
                spec = recipe(CLIENTS[contract.id])
                images = {name: inputs[f"{spec.scope}/artifacts/{name}.com"] for name in spec.hosts}
                build = _bound_report(raw_path.with_suffix(".build.json"), inputs[spec.receipt],
                                      "public consumer build report differs from producer")
                for name, link in build.get("reused", {}).items():
                    owner, host = link["scope"], link["host"]
                    if (link["build"]["sha256"] != inputs[f"{owner}/build.json"]
                            or link["image"]["sha256"] != images[name]
                            or images[name] != inputs[f"{owner}/artifacts/{host}.com"]):
                        return "shared executable differs from original build"
                allowed = set(images.values())
                if contract.id in {"sdk.builtin_discovery", "host.readline_lifecycle", "runtime.util_console", "sdk.commander_host"}:
                    allowed.add(inputs["sdk/artifacts/qaplet.com"])
                for case in raw.get("cases", {}).values():
                    if "artifact" in case and case["artifact"]["sha256"] not in allowed:
                        return "case executable differs from public build"
                if (raw["source"] != receipt["source_commit"] or raw["build"]["sha256"] != inputs[spec.receipt]
                        or raw["target"] != target or raw["workload_id"] != receipt["workload_id"]
                        or raw["lineage"]["sha256"] != inputs[HANDOFF]
                        or {k: v["sha256"] for k, v in raw["executables"].items()} != images):
                    return "public C raw replay or executable differs from receipt"
        except (KeyError, OSError, TypeError, ValueError, AttributeError) as error:
            return "invalid producer or raw evidence: " + str(error)
    return ""


def _read_native_64k(plan, root, manifest):
    """Replay the native deep suite and the missing 4 KiB kernel independently."""
    from ci_full import require
    from core_gate import Evidence, same, unique
    from verification_qualification import check_page_observations

    source = plan["source"]
    paths = root / "pages"
    native = parse_evidence_json((paths / "native/pages64k.json").read_bytes())
    guest = parse_evidence_json((paths / "guest.json").read_bytes())
    for item in (native, guest):
        ci = item["ci"]
        require(item["status"] == "pass" and (ci["run_id"], ci["run_attempt"], ci["commit"]) ==
                (source["run_id"], source["attempt"], source["commit"]), "Wrong ARM64 page origin")
    host = native["host"]
    require((host["os"], host["execution_arch"], host["execution_mode"], host["page_size"]) ==
            ("Linux", "aarch64", "native", 65536) and native["report_kind"] == "pages64k-validation"
            and same(native["artifact"], manifest.files["pages64k/artifacts/pages64k.com"])
            and same(native["loader"], manifest.files["loaders/ape-aarch64.elf"]), "Wrong native deep probe")
    executions = unique(native["executions"])
    require(set(executions) == {"pages64k.facts", "pages64k.suite", "pages64k.shell-header"},
            "Incomplete native deep probe")
    for name, row in executions.items():
        command = row["command"]
        suite = name == "pages64k.suite"
        loader = "/bin/sh" if name == "pages64k.shell-header" else native["loader"]["path"]
        raw = paths / "native/evidence" / native["report_id"]
        evidence = Evidence(dict(path_mappings=[dict(source=str(Path(command["stdout_log"]).parent),
                                                       root=str(raw.resolve()))]), raw)
        out, error = evidence.command(command, 0)
        require(out == row["stdout"] and not error and command["argv"] == [
                loader, native["artifact"]["path"], "--suite" if suite else "--facts"], "Wrong native command")
        if suite:
            check_page_observations(out.encode())
        else:
            require(json.loads(out) == dict(probe="pages64k", arch="aarch64", page_size=65536), "Wrong native facts")
    _read_guest_4k(paths, guest, manifest.files)


def _read_guest_4k(paths, guest, supplied):
    from ci_full import require
    from core_gate import Evidence, guest_requirements, same, unique, verify_guest_transport
    from native_io import REQUIRED as IO_REQUIRED, matches_contract
    from startup import CASES, evaluate_case
    from sdk_guest import verify_64k_init

    original = str(Path(guest["manifest"]["path"]).parent)
    evidence = Evidence(dict(path_mappings=[dict(source=original, root=str(paths.resolve()))]), paths)
    files, cases = verify_guest_transport(evidence, guest, {})
    require(guest["guest"]["page_size"] == 4096 and set(cases) == set(guest_requirements(4096)["case_ids"])
            and guest["report_kind"] == "arm64-guest", "Missing actual 4 KiB supplement")
    qemu = guest["qemu"]
    image = (paths / "initramfs.cpio.gz").read_bytes()
    require(hashlib.sha256(image).hexdigest() == qemu["rootfs"]["sha256"], "Changed 4 KiB initramfs")
    verify_64k_init(evidence.read(qemu["init"]), evidence.json(guest["manifest"]),
                    "QAPLET_" + guest["report_id"].replace("-", ""), sdk_64k=False)
    loader = "/payload/ape-aarch64.elf"
    execution = dict(os="Linux", execution_arch="aarch64", page_size=4096)
    require(same(files[loader], supplied["loaders/ape-aarch64.elf"]), "Wrong 4 KiB loader")
    for case_id, name, arguments, kind in CASES:
        row = cases[case_id]
        binary = f"/payload/{name}.com"
        require(same(files[binary], supplied[f"core/artifacts/{name}.com"])
                and row["argv"] == [loader, binary, *arguments] and row["exit_code"] != 137
                and evaluate_case(case_id, name, kind, execution, dict(row, timed_out=False),
                                  row["actual"]["stdout"], row["actual"]["stderr"], files[binary])["status"] == "pass",
                "4 KiB startup mismatch")
    io = cases["native-io.suite"]
    require(len(io["argv"]) == 5, "Invalid 4 KiB I/O command")
    binary = io["argv"][1]
    rows = unique([json.loads(line) for line in io["actual"]["stdout"].splitlines()])
    require(io["argv"] == [loader, binary, "--suite", "--launcher", loader] and io["exit_code"] == 0
            and not io["actual"]["stderr"] and same(files[binary], supplied["io/artifacts/native-io.com"])
            and set(rows) == set(IO_REQUIRED) and all(matches_contract(row, execution) for row in rows.values()),
            "4 KiB I/O mismatch")


def check_negatives(root, plan, supply):
    folder = root / "hosted/negative"
    negative = parse_evidence_json((folder / "summary.json").read_bytes())
    expected = {"missing": "blocked", "raw-failure": "fail", "not-selected": "not_selected"}
    if (negative["all_negative_checks_pass"] is not True or len(negative["cases"]) != len(expected)
            or {item["case"]: item["status"] for item in negative["cases"]} != expected
            or any(item["passed"] is not True or item["expected_status"] != item["status"]
                   for item in negative["cases"])):
        raise ValueError("hosted negative replay differs")
    contracts = load_contracts()
    for case, status in expected.items():
        cid = "sdk.public_abi" if case == "raw-failure" else "runtime.startup"
        path, = (folder / case).glob("linux-x64-*.json")
        receipt = receipt_from_dict(parse_evidence_json(path.read_bytes()))
        lineage = receipt.artifact_lineage
        if (path.name != "linux-x64-" + cid.replace(".", "_") + ".json"
                or receipt.status != status or receipt.contract_id != cid or receipt.executor != contracts[cid].executor
                or receipt.target != "linux-x64" or receipt.host.get("target") != receipt.target
                or receipt.source_commit != plan["source"]["commit"] or lineage.get("origin") != plan["source"]
                or lineage.get("plan_id") != plan["plan_id"] or receipt.delivery_intent != plan["delivery_intent"]
                or receipt.execution_mode != plan["execution_mode"] or [receipt.workload_id] != plan["workloads"]
                or receipt.cases or receipt.producer_manifest != lineage["manifest_path"]):
            raise ValueError("Negative receipt identity differs")
        if case == "missing":
            if (not receipt.conclusion.startswith("required producer input is missing: ")
                    or not Path(receipt.producer_manifest).as_posix().endswith("/missing/manifest.json")
                    or receipt.producer_manifest not in receipt.conclusion or "manifest_file" in lineage):
                raise ValueError("Expected missing supplier refusal")
            continue
        if lineage["manifest_file"]["sha256"] != supply.file_sha or lineage["manifest_sha256"] != supply.signature:
            raise ValueError("Wrong negative supplier")
        if case == "not-selected":
            if receipt.command or receipt.input_digest or receipt.conclusion != "preview requested; no product command executed":
                raise ValueError("Expected unexecuted preview")
        else:
            name = "sdk/artifacts/qaplet-host.com"
            damaged = bytearray((path.parent / "portable_supply" / name).read_bytes())
            if not damaged or receipt.conclusion != "input differs from producer: " + name:
                raise ValueError("Expected damaged SDK fixture refusal")
            damaged[-1] ^= 1
            if hashlib.sha256(damaged).hexdigest() != supply.files[name]["sha256"]:
                raise ValueError("Damaged SDK fixture is unrelated to supplier")


def variant_receipt(plan, cid, root, producer_digest):
    from input_lock import exact_hash
    exact_hash(producer_digest)
    row, = (item for item in matrix(plan)["variants"] if item["contracts"] == [cid])
    size = row.get("page_size")
    name = "offline.json" if size is None else "readback.json" if size == 65536 else "guest.json"
    raw = (root / name).read_bytes()
    doc = parse_evidence_json(raw)
    if doc["status"] != "pass":
        raise ValueError("Nonpassing variant report")
    return dict(row, contract_id=cid, source=plan["source"], plan_id=plan["plan_id"], workload_id=plan["workloads"][0],
                input_digest=producer_digest if size else doc["consumed_artifact_digest"],
                producer_manifest=producer_digest, report_sha256=hashlib.sha256(raw).hexdigest(), status="pass")


def check_variants(plan, root, producer_digest):
    from ci_full import require
    rows = matrix(plan)["variants"]
    expected = {}
    for row in rows:
        folder = root / ("pages" if "page_size" in row else "isolated")
        expected[folder / "variant.json"] = variant_receipt(plan, row["contracts"][0], folder, producer_digest)
    found = {path for folder in ("pages", "isolated") for path in (root / folder).rglob("variant.json")}
    require(found == set(expected) and len(found) == len(rows), "Missing, unexpected or duplicate variant receipt")
    for path, receipt in expected.items():
        require(parse_evidence_json(path.read_bytes()) == receipt, "Wrong environment, workload or execution identity")


def _check_page_variant(plan, root, jobs):
    from ci_full import require
    require(jobs["variant-consumers"]["result"] == "success", "Missing variant consumers")
    manifest = ProducerManifest(root / "hosted/manifest.json", plan["source"]["commit"], plan["plan_id"])
    require(manifest.file_sha == jobs["producer"]["outputs"]["manifest"], "Wrong ARM64 producer")
    digest = parse_evidence_json((root / "pages/variant.json").read_bytes())["report_sha256"] if plan["page_size"] == 65536 else ""
    replay_pages(plan, root, manifest, digest)


def replay_pages(plan, root, manifest, digest):
    from ci_full import require
    from qualification_guest import delta_commands
    from verification_qualification import replay_page_delta

    from verification_plan import standalone
    if standalone(plan):
        require(plan["page_size"] == 65536 and digest, "Missing standalone deep guest")
    else:
        host = parse_evidence_json((root / "results/linux-arm64/_executions/runtime_startup.json").read_bytes())["host"]
        require((host["os"], host["execution_arch"], host["execution_mode"]) == ("Linux", "aarch64", "native"),
                "Wrong ARM64 measurement")
        require(type(host["page_size"]) is int and {plan.get("page_size"), host["page_size"]} == {4096, 65536},
                "Missing complementary page size")
        if host["page_size"] == 65536:
            require(digest == "", "Unexpected emulated 64 KiB result")
            return _read_native_64k(plan, root, manifest)
        require(host["page_size"] == 4096 and digest, "Missing complementary page size")
    report = _bound_report(root / "pages/readback.json", digest, "Changed page-size readback")
    require(report["scope"] == "page_delta" and report["status"] == "pass"
            and report["evidence_verified"] is True and report["release_ready"] is False
            and report["native_arm64_slot"] is False and report["target"] == "linux-arm64"
            and report["execution_mode"] == "emulated-system" and report["page_size"] == 65536
            and report["plan_id"] == plan["plan_id"] and report["origin"] == plan["source"]
            and report["producer_manifest"] == manifest.file_sha
            and report["workloads"] == plan["workloads"]
            and report["commands"] == [row["case_id"] for row in delta_commands()],
            "Wrong page-size workload, source or producer")
    replay_page_delta(root / "pages", report, plan, manifest)


def evaluate(plan: Mapping[str, Any], results_dir: Path, manifest=None, jobs=None) -> dict[str, Any]:
    contracts, targets, policies = load_contracts(), load_targets(), load_policies()
    intent = plan.get("delivery_intent")
    current = plan.get("gate_scope") or {"qualification": "qualification", "release_candidate": "release",
                                         "publish": "release"}.get(intent, "core")
    if intent in {"release_candidate", "publish"}:
        current = "release"
    from verification_plan import standalone
    single = standalone(plan)
    if single:
        matrix(plan)
    active = {"core", current}
    if current == "release":
        active.add("qualification")
    docs = plan.get("change_scope") == ["docs"] and plan["verification_level"] == "smoke" and current == "core"
    decisions, failures = [], []
    receipts = {}
    legacy_files = 0

    def record(cid, target, status, scope, required, classification="", reason=""):
        decision = dict(contract_id=cid, target=target, status=status, gate_scope=scope, required=required)
        decision["scope_status"] = classification if classification in {
            "not_implemented", "release_scope", "platform_expected"} else status
        decisions.append(decision)
        if classification:
            failures.append(dict(decision, classification=classification, blocking=required, reason=reason,
                                 classification_reason=reason))

    full = "evidence_bundle" in plan.get("artifacts", ())
    extension = "darwin_native" in plan.get("artifacts", ())
    if (full or extension) and jobs is None:
        record("qualification", "workflow", "not_run", "qualification", True, "qualification_failure",
               "missing independent qualification jobs and originals")
    producer = None
    try:
        if full or extension or "platform_scope" in plan:
            validate_platforms(plan)
        if not docs and manifest is not None:
            producer = ProducerManifest(manifest, plan["source"]["commit"], plan["plan_id"])
        if jobs is not None and plan["source"].get("run_id"):
            source = plan["source"]
            if (source["event"] == "pull_request" and plan.get("qualification_reasons") and not full):
                raise ValueError("risk requires qualification")
            if full and (not {"page_variant", "offline_rebuild", "windows_trial", "reproducibility", "sdk_comparison"} <= set(plan["artifacts"]) or
                         plan["workloads"] != (["release_smoke"] if current == "release" else ["qualification_standard"])):
                raise ValueError("incomplete qualification matrix or workload")
            if jobs["plan"]["outputs"]["plan_id"] != plan["plan_id"]:
                raise ValueError("job plan identity differs")
            if not docs:
                if producer is None:
                    raise ValueError("missing or invalid producer manifest")
                producer.verify_plan(plan)
                if full:
                    from ci_network import KIT
                    from verification_product import readback as read_product
                    read_product(producer, plan["targets"], results_dir, KIT / "combined")
                check_variants(plan, results_dir.parent, producer.file_sha)
                if not single and not extension:
                    check_negatives(results_dir.parent, plan, producer)
                if producer.file_sha != jobs["producer"]["outputs"]["manifest"]:
                    raise ValueError("producer origin or selected inputs differ")
    except (OSError, KeyError, ValueError, TypeError, AttributeError) as error:
        record("origin", "workflow", "fail", "core", True, "workflow_orchestration_failure", str(error))
    if docs:
        # A scope edit must never hide required product receipts.
        if (intent != "developer_feedback" or plan["artifacts"] or plan.get("qualification_reasons")
                or plan["targets"] != ["linux-x64"] or plan["workloads"] != ["feedback_short"]
                or [(c["id"], c["required"]) for c in plan["contracts"]] != [
                    ("planner.plan_generation", True), ("input.lock_integrity", True)]):
            record("plan", "workflow", "invalid", "core", True, "workflow_orchestration_failure",
                   "inconsistent documentation plan")
    if not docs:
        for path, value in _read_json_files(results_dir):
            if value.get("schema_version") == 1:
                legacy_files += 1
            if value.get("schema_version") != SCHEMA_VERSION or not value.get("contract_id"):
                if jobs is not None and path.name.startswith(path.parent.name + "-"):
                    record(path.name, path.parent.name, "invalid", "core", True,
                           "workflow_orchestration_failure", "invalid canonical receipt")
                continue
            try:
                receipt_from_dict(value)
                cid, target = value["contract_id"], value["target"]
                if not isinstance(cid, str) or not isinstance(target, str):
                    raise ValueError("invalid receipt identity")
                if jobs is not None and path != results_dir / target / (target + "-" + cid.replace(".", "_") + ".json"):
                    record(cid, target, "invalid", "core", True, "workflow_orchestration_failure",
                           "noncanonical receipt path")
                    continue
                receipts.setdefault((cid, target), []).append(value)
            except (ValueError, TypeError, KeyError):
                record(value.get("contract_id"), value.get("target"), "invalid", "core", True,
                       "workflow_orchestration_failure", "invalid receipt schema")
    selections = {item["id"]: item.get("required", True) for item in plan["contracts"]}
    if not docs:
        from verification_public_c import CLIENTS
        if (set(CLIENTS).intersection(selections, policies["hosted_contracts"])
                or len({client.run for client in CLIENTS.values()}) != len(CLIENTS)):
            record("plan", "workflow", "invalid", "core", True, "workflow_orchestration_failure",
                   "duplicate public consumer or hosted selection")
    if not selections or len(selections) != len(plan["contracts"]) or not plan["targets"]:
        record("plan", "workflow", "invalid", "core", True, "workflow_orchestration_failure", "empty or duplicate selection")
    native = {} if single else selections
    for name in sorted((set(native) - contracts.keys()) | (set(plan["targets"]) - targets.keys())):
        record(name, "workflow", "unknown", "core", True, "unknown", "unknown contract or target")
    pairs = {(cid, t) for cid in native if cid in contracts and not docs
             for t in plan["targets"] if t in targets and selected_target(plan, contracts[cid], t)}
    if not docs:
        for cid in sorted(set(native).intersection(contracts) - {name for name, _ in pairs}):
            record(cid, "workflow", "not_run", "core", True, "workflow_orchestration_failure",
                   "selected contract has no applicable target")
    for cid, target in sorted(receipts.keys() - pairs):
        record(cid, target, "unexpected", "core", True, "unknown", "receipt outside selected target and contract")
    for cid, target in sorted(pairs):
        contract = contracts[cid]
        scope = _scope(contract, target, policies, targets, current)
        if scope == "platform_optional" and (full or extension or target in policies["integration_targets"] and (plan["delivery_intent"] == "integration" or
                                             plan["source"].get("event") in ("pull_request", "schedule"))):
            scope = "qualification" if full or extension else "core"
        required = scope in active and (selections[cid] or scope == "core")
        if scope == "release" and current == "release":
            required = True
        found = receipts.get((cid, target), [])
        if plan["verification_level"] in {"qualification", "release"} and any(r["status"] == "not_selected" for r in found):
            required = True  # Invalid or duplicate previews cannot replace a selected execution.
        if len(found) != 1:
            record(cid, target, "fail" if found else "not_run", scope, required, "workflow_orchestration_failure",
                   "duplicate receipts" if found else ("required receipt missing" if required else "optional receipt missing"))
            continue
        receipt, = found
        status, reason = receipt["status"], receipt.get("conclusion", "")
        problem = ("invalid producer manifest" if manifest is not None and producer is None else
                   _problem(plan, contract, target, receipt, producer, results_dir / target))
        if problem:
            record(cid, target, "fail", scope, required, "workflow_orchestration_failure", problem)
        elif scope == "not_implemented" and status == "blocked" and reason == "contract has no migrated real executor":
            record(cid, target, status, scope, False, "not_implemented", reason)
        elif scope == "not_implemented":
            record(cid, target, status, scope, True, "unknown", "unexpected result for undeclared capability")
        elif status == "pass":
            record(cid, target, status, scope, required)
        elif (scope == "platform_optional" and status in ("blocked", "fail")
              and reason == policies["optional_loader_failures"].get(target)):
            record(cid, target, status, scope, False, "platform_expected", reason)
        else:
            kind = {"core": "core_product_failure", "release": "release_scope", "application": "application_failure",
                    "qualification": "qualification_failure", "platform_optional": "optional_platform_failure"}[scope]
            if status in {"not_selected", "not_run", "not_applicable"}:
                kind = "workflow_orchestration_failure"
            record(cid, target, status, scope, required, kind, reason or "receipt did not pass")

    if not full:
        for artifact, cid, target in (("page_variant", "pagesize.compatibility", "linux-arm64"),
                                       ("windows_trial", "qualification.windows_trial", "win-x64")):
            if artifact not in plan.get("artifacts", ()):
                continue
            try:
                if jobs is None:
                    raise ValueError("Missing environment jobs")
                if artifact == "windows_trial":
                    from verification_qualification import check_windows_offline
                    check_windows_offline(plan, results_dir.parent, jobs)
                else:
                    _check_page_variant(plan, results_dir.parent, jobs)
            except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
                record(cid, target, "fail", "core", True, "workflow_orchestration_failure", str(error))
            else:
                record(cid, target, "pass", "core", True, "")
    if jobs is not None:
        if full:
            from verification_qualification import readback
            for cid, target, reason in readback(plan, results_dir.parent, jobs):
                record(cid, target, "fail" if reason else "pass", "qualification", True,
                       "qualification_failure" if reason else "", reason)
        selected_jobs = {"plan": True, "checks": True, "producer": not docs, "consumers": not docs and not single,
                         "variant-consumers": bool(set(plan.get("artifacts", ())) & {"page_variant", "windows_trial"}),
                         "offline-rebuild": "reproducibility" in plan.get("artifacts", ())}
        for name, selected in selected_jobs.items():
            expected = "success" if selected else "skipped"
            actual = jobs.get(name, {}).get("result")
            if actual != expected:
                # A hosted runner can be abandoned before allocation. Keep this
                # visible only in optional scope if entire optional rows alone
                # are absent and every required decision has already passed.
                missing = {t for _, t in pairs} - {t for _, t in receipts}
                optional = (name == "consumers" and actual == "abandoned" and current == "core"
                            and bool(missing) and any(d["required"] for d in decisions)
                            and all(d["status"] == "pass" for d in decisions if d["required"])
                            and all(d["gate_scope"] == "platform_optional" for d in decisions if d["target"] in missing)
                            and all(f["target"] in missing for f in failures))
                record(name, "workflow", actual or "missing", "platform_optional" if optional else "core",
                       not optional, "workflow_orchestration_failure",
                       f"job {name} expected {expected}, observed {actual}")
    required_failures = [item for item in failures if item["blocking"]]
    required = [item for item in decisions if item["required"]]
    status = "fail" if required_failures else "pass"
    return dict(schema_version=SCHEMA_VERSION, plan_id=plan.get("plan_id"), source=plan["source"], status=status,
                conclusion=("verification_gate_failed" if required_failures else
                            "no_product_execution_selected" if docs else "verification_gate"),
                gate_scope=current, active_scopes=sorted(active), verification_level=plan["verification_level"],
                platform_scope=plan.get("platform_scope"),
                pending_requirements=plan.get("pending_requirements", []),
                not_selected=[t for t in targets if t not in plan["targets"] or docs],
                decisions=decisions, required=required, required_pass=sum(row["status"] == "pass" for row in required),
                failures=failures, required_failures=required_failures,
                optional_failures=[row for row in failures if not row["blocking"]],
                qualification_failures=[row for row in failures if row["gate_scope"] == "qualification"],
                release_failures=[row for row in failures if row["gate_scope"] == "release"],
                not_implemented=[row for row in failures if row["classification"] == "not_implemented"],
                unknown=[row for row in failures if row["classification"] == "unknown"],
                workflow_orchestration_failure=[row for row in failures if row["classification"] == "workflow_orchestration_failure"],
                classification_counts=dict(Counter(row["classification"] for row in failures)),
                legacy_files_read=legacy_files, release_ready=False)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("gate", "variant"))
    parser.add_argument("--variant-contract")
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--results", type=Path)
    parser.add_argument("--producer-manifest", type=Path)
    parser.add_argument("--workflow", action="store_true")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.operation == "variant":
            plan = parse_evidence_json(args.plan.read_bytes())
            result = variant_receipt(plan, args.variant_contract, args.report.parent, os.environ["PRODUCER_MANIFEST"])
            if args.report.exists():
                raise ValueError("Variant receipt already exists")
        else:
            if not args.plan or not args.results:
                raise ValueError("gate requires --plan and --results")
            plan = parse_evidence_json(args.plan.read_bytes())
            jobs = parse_evidence_json(os.environ["CI_JOB_RESULTS"]) if args.workflow else None
            if args.workflow and os.environ.get("PLAN_RECOMPUTED") != "success":
                jobs["plan"]["result"] = "inconsistent"
            result = evaluate(plan, args.results, args.producer_manifest, jobs)
        summary = {"status": result["status"], "failures": len(result.get("failures", []))}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        result = {"schema_version": SCHEMA_VERSION, "status": "fail", "reason": str(error)}
        summary = result
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary))
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
