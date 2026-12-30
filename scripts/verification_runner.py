#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Execute semantic contracts and emit independently gateable receipts.

The compatibility adapter in this module is deliberately small. It translates
the contract catalog into existing audited script entry points while the
catalog migration is completed. Stage names never select an executor.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
from pathlib import Path
from typing import Any, Mapping

from verification_lineage import ProducerManifest, _sha256
from workflow_support import parse_evidence_json
from verification_catalog import load_contracts, load_targets, native_qualification
from verification_model import EvidenceReceipt, SCHEMA_VERSION


ROOT = Path(__file__).resolve().parents[1]


def _file_identity(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.exists():
        return None
    if path.is_dir():
        entries = []
        for child in sorted(path.rglob("*")):
            if child.is_file():
                entries.append({"file": child.relative_to(path).as_posix(), "sha256": _sha256(child),
                                "size_bytes": child.stat().st_size})
        entries.sort(key=lambda row: row["file"])
        digest = hashlib.sha256(json.dumps(entries, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return {"path": str(path), "sha256": digest, "file_count": len(entries), "directory": True}
    return {"path": str(path), "sha256": _sha256(path), "size_bytes": path.stat().st_size}


def _canonical_identity(identity: Mapping[str, Any], root: Path | None) -> dict[str, Any]:
    result = dict(identity)
    path = result.get("path")
    if root is not None and isinstance(path, str):
        try:
            result["path"] = Path(path).resolve().relative_to(root.resolve()).as_posix()
        except (OSError, ValueError):
            pass
    return result


def _expected_host(target: str) -> tuple[str, str]:
    spec = load_targets().get(target)
    if spec is None:
        raise ValueError("unknown target: " + target)
    os_name = {"linux": "Linux", "windows": "Windows", "darwin": "Darwin"}.get(spec.os_family, spec.os_family)
    arch = {"x86_64": "x86_64", "arm64": "aarch64", "aarch64": "aarch64"}.get(spec.architecture, spec.architecture)
    return os_name, arch


def _path(value: Any, base: Path | None = None) -> Path | None:
    if not value:
        return None
    result = Path(str(value))
    return result if result.is_absolute() or base is None else base / result


def input_digest_for(contract_id, target, config, inputs):
    body = {"contract_id": contract_id, "target": target,
            "executor": {"script": config["script"], "operation": config["operation"]}, "inputs": inputs}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _compat_context(contract_id: str, config: Mapping[str, Any], target: str, producer_manifest: str,
                    results_dir: Path, context: Mapping[str, Any]) -> tuple[list[str], Path, list[Path], dict[str, Any]]:
    script = str(config.get("script", ""))
    operation = str(config.get("operation", ""))
    if not script or not operation:
        raise ValueError("contract has no compatibility script and operation: " + contract_id)
    manifest_path = Path(producer_manifest) if producer_manifest else None
    supply = manifest_path.parent if manifest_path else None
    build_report = _path(context.get("build_report", config.get("build_report")), supply)
    artifact = _path(context.get("artifact", config.get("artifact")), supply)
    artifact_dir = _path(context.get("artifact_dir", config.get("artifact_dir")), supply)
    loader_dir = _path(context.get("loader_dir", config.get("loader_dir")), supply)
    report = results_dir / "_executions" / (contract_id.replace(".", "_") + ".json")
    if context.get("full_native") and contract_id in ("runtime.startup", "host.native_io"):
        role = "startup" if contract_id == "runtime.startup" else "io"
        report = report.parent / role / (role + ".json")
    output_dir = results_dir / "_executions" / (contract_id.replace(".", "_") + "-output")
    expected_os, expected_arch = _expected_host(target)
    command = [sys.executable, str(ROOT / script), operation]

    extra = []
    if script == "scripts/verification_public_c.py":
        if not manifest_path or not build_report:
            raise ValueError("public C execution requires a producer")
        from verification_public_c import CLIENTS, HANDOFF, CLI, recipe
        extra = [supply / HANDOFF, supply / "sdk/artifacts/qaplet-sdk.zip", supply / CLI]
        if contract_id in CLIENTS:
            spec = recipe(CLIENTS[contract_id])
            if build_report != supply / spec.receipt:
                raise ValueError("catalog build input differs from consumer")
            extra += [supply / "sdk/build.json", *(build_report.parent / "artifacts" / (host + ".com") for host in spec.hosts)]
            if build_report.is_file():
                reused = json.loads(build_report.read_bytes()).get("reused", {})
                owners = {recipe(client).scope: recipe(client) for client in CLIENTS.values()}
                for name, link in reused.items():
                    owner = owners[link["scope"]]
                    if owner.link_inputs(link["host"]) != spec.link_inputs(name):
                        raise ValueError("mismatched consumer build inputs")
                    extra += [supply / owner.receipt, supply / owner.scope / "artifacts" / (link["host"] + ".com")]
            if contract_id == "process.child_host_isolation":
                extra.append(build_report.parent / "artifacts" / CLIENTS[contract_id].PE_CHILD)
        if expected_os != "Windows":
            extra += [supply / "loaders/helpers.json", supply / "loaders" / ("ape-" + expected_arch +
                      (".macho" if expected_os == "Darwin" else ".elf"))]
        dependencies = load_contracts()[contract_id].inputs
        if target == "linux-arm64" and context.get("full_native"):
            extra.append(supply / "official-arm64/ape-aarch64.elf")
        if "endurance" in dependencies:
            extra.append(supply / "endurance")
        if "cycle_fixture" in dependencies:
            extra.append(supply / "m2-cycles")
        if "oracle" in dependencies and (target == "linux-x64" or context.get("full_native")):
            from m3_ci import ORACLE_LOCK
            archive = parse_evidence_json(ORACLE_LOCK.read_bytes())["targets"][target]["archive"]
            extra.append(supply / "oracle/acquisition.json")
            extra.extend(supply / "oracle/cache" / name for name in (archive, "SHASUMS256.txt", "SHASUMS256.txt.sig"))
        if "npm" in dependencies:
            extra += [supply / "npm", supply / "npm-acquisition.json"]
        if "typescript" in dependencies:
            extra.append(supply / "typescript")
        command = [sys.executable, str(ROOT / script), "--supply", str(supply), operation,
                   "--contract", contract_id, "--source-commit", str(context["source_commit"]),
                   "--target", target, "--workload", context.get("workload_id", "feedback_short"),
                   "--runner-label", str(context.get("runner_label", "semantic-runner")), "--report", str(report)]
        if context.get("full_native"):
            command.append("--full-native")
        if contract_id == "compatibility.node_api":
            for group in context.get("suite_groups", ()):
                command.extend(["--suite-group", group])
    elif script == "scripts/ci_network.py":
        if not manifest_path:
            raise ValueError("network profile requires a producer")
        from ci_network import HOST_CASES, profile_image
        extra = [supply / "network" / profile_image(key) for key in HOST_CASES[target]]
        if "download" in HOST_CASES[target]:
            extra.append(supply / "npm")
        command.extend([str(supply), target, str(report)])
    elif script == "scripts/preview_tag.py":
        # Fixed portable argv. Bind argv[0] to this Python interpreter at launch, never via PATH.
        command = ["python", script, operation]
        command += ["--plan", str(context["plan_path"]), "--target", target, "--report", str(report)]
    elif script == "scripts/verification_plan.py":
        command += ["--plan", str(context["plan_path"]), "--report", str(report)]
    elif script == "scripts/input_lock.py":
        command += ["--report", str(report)]
    else:
        if build_report:
            command += ["--build-report", str(build_report)]
        if artifact:
            command += ["--artifact", str(artifact)]
        if artifact_dir:
            command += ["--artifact-dir", str(artifact_dir)]
        if loader_dir:
            command += ["--loader-dir", str(loader_dir)]
        command += ["--expected-os", expected_os, "--expected-arch", expected_arch,
                    "--runner-label", str(context.get("runner_label", "semantic-runner")),
                    "--report", str(report)]
        if contract_id == "sdk.public_abi" and not context.get("full_native") and (target != "linux-x64" or
                                             context.get("workload_id") == "feedback_short"):
            command.append("--native-smoke")
        if contract_id == "sdk.cli_consumer" and context.get("full_native"):
            shared = supply / "cli-contract"
            command += ["--from-build", str(shared / "build.json")]
            extra.extend([shared / "build.json", shared / "artifacts"])
        elif script == "scripts/sdk.py" or contract_id in {"process.child_lifecycle", "host.stdio_borrowing"}:
            command += ["--output-dir", str(output_dir)]

    if loader_dir:
        extra.append(loader_dir / "helpers.json")
        if expected_os != "Windows":
            extra.append(loader_dir / ("ape-" + expected_arch + (".macho" if expected_os == "Darwin" else ".elf")))
    required = list(dict.fromkeys(p for p in (build_report, artifact, artifact_dir, *extra, manifest_path) if p))
    lineage = context.get("lineage", {})
    inputs = [item for path in required
              if (item := lineage.get("manifest_file") if path == manifest_path else _file_identity(path))]
    canonical_inputs = [_canonical_identity(item, supply) for item in inputs]
    input_digest = input_digest_for(contract_id, target, config, canonical_inputs)
    return command, report, required, {
        "input_digest": input_digest, "canonical_inputs": canonical_inputs,
        "manifest": lineage,
    }


def report_status(value, returncode, contract_id, *, full_native=True):
    if not isinstance(value, dict):
        return "fail", "executor report is not an object", {}
    raw = str(value.get("status", "not_run"))
    matrix = contract_id == "planner.plan_generation" and value.get("include") and "status" not in value
    if returncode == 0 and (raw == "pass" or matrix):
        status = "pass"
    elif raw in {"blocked", "not_run", "not_applicable"}:
        status = raw
    else:
        status = "fail"
    if contract_id and ("replay" in value or (status == "pass" and not matrix)):
        from verification_public_c import DRIVERS, replay_statuses
        if contract_id in DRIVERS:
            if not value.get("replay"):
                return "fail", "missing public replay", {}
            try:
                cases = replay_statuses(value, DRIVERS[contract_id], full_native=full_native)
            except (TypeError, AttributeError, KeyError, ValueError):
                return "fail", "invalid public C replay", {}
            if not cases or any(outcome != "pass" for outcome in cases.values()):
                return "fail", "incomplete or failed public C replay", cases
            if raw != "pass" or returncode:
                return "fail", str(value.get("reason", raw)), cases
            return "pass", "all public C cases replayed", cases
    raw_cases = value.get("cases", [])
    if not isinstance(raw_cases, (list, Mapping)):
        return "fail", "invalid raw cases", {}
    if isinstance(raw_cases, Mapping):
        cases = {str(key): str(item) for key, item in raw_cases.items()}
    else:
        cases = {str(item.get("case_id", index)): str(item.get("status", status))
                 for index, item in enumerate(raw_cases) if isinstance(item, Mapping)}
    if status == "pass":
        if isinstance(raw_cases, list) and (len(raw_cases) != len(cases) or any(not item.get("status") for item in raw_cases)):
            return "fail", "duplicate or incomplete raw cases", cases
        if any(result != "pass" for result in cases.values()):
            return "fail", "nonpassing raw case", cases
        if set(value.get("required_cases", [])) - cases.keys():
            return "fail", "missing declared cases", cases
    return status, str(value.get("reason", raw)), cases


def _execute(contract_id: str, contract: Any, target: str, producer_manifest: str, results_dir: Path,
             context: Mapping[str, Any]) -> tuple[str, str, tuple[str, ...], str, dict[str, Any], dict[str, str]]:
    try:
        command, report, required_paths, metadata = _compat_context(contract_id, contract.compatibility, target,
                                                                     producer_manifest, results_dir, context)
    except (OSError, ValueError, KeyError, TypeError) as error:
        return "blocked", str(error), (), "", {}, {}
    missing = [str(path) for path in required_paths if not path.exists()]
    if missing:
        return "blocked", "required producer input is missing: " + ", ".join(missing), tuple(command), metadata["input_digest"], metadata["manifest"], {}
    public_c = contract.compatibility["script"] == "scripts/verification_public_c.py"
    if producer_manifest or public_c or "network_profile" in contract.inputs:
        try:
            if not context.get("producer"):
                raise ValueError(context.get("manifest_error", "missing producer manifest"))
            context["producer"].verify_inputs(metadata["canonical_inputs"])
        except (KeyError, ValueError, TypeError) as error:
            return "fail", str(error), tuple(command), metadata["input_digest"], metadata["manifest"], {}
    report.parent.mkdir(parents=True, exist_ok=True)
    if "public_c" in contract.capabilities:
        shutil.copyfile(required_paths[0], report.with_suffix(".build.json"))
    report.with_suffix(".command.json").write_text(json.dumps(command, indent=2) + "\n", encoding="utf-8")
    try:
        invocation = command
        if (os.environ.get("GITHUB_ACTIONS") == "true" and target == "linux-x64"
                and contract_id in {"packaging.sdk_external", "runtime.resource_failure", "sdk.cli_consumer"}
                and "--from-build" not in command):
            # These applications must unpack and compile outside the checkout on the consuming host.
            proof = report.with_suffix("") / "isolation/producer.json"
            proof.parent.mkdir(parents=True, exist_ok=True)
            invocation = ["sudo", "--preserve-env=GITHUB_ACTIONS,GITHUB_RUN_ID,GITHUB_RUN_ATTEMPT,GITHUB_WORKFLOW,"
                          "GITHUB_SHA,RUNNER_OS,RUNNER_ARCH,RUNNER_NAME,ImageOS,ImageVersion,LANG,LC_ALL,TZ,"
                          "SOURCE_DATE_EPOCH,QAPLET_VALIDATION_LOCK_SHA256,QAPLET_VALIDATION_REF",
                          sys.executable, "scripts/offline_integrity.py", "external-sdk", "--uid", str(os.getuid()),
                          "--gid", str(os.getgid()), "--report", str(proof), "--consumer", *command[2:]]
        options = {"executable": sys.executable} if contract_id == "packaging.release_manifest" else {}
        completed = subprocess.run(invocation, cwd=ROOT, text=True, capture_output=True, check=False, **options)
    except OSError as error:
        return "blocked", "executor could not start: " + str(error), tuple(command), metadata["input_digest"], metadata["manifest"], {}
    lineage = dict(metadata["manifest"], consumed_inputs=metadata["canonical_inputs"])
    try:
        raw = report.read_bytes()
        if context.get("full_native") and contract_id in ("runtime.startup", "host.native_io"):
            (results_dir / "_executions" / (contract_id.replace(".", "_") + ".json")).write_bytes(raw)
        lineage["raw_report"] = dict(path=report.relative_to(results_dir).as_posix(),
                                     sha256=hashlib.sha256(raw).hexdigest(), size_bytes=len(raw))
        status, reason, cases = report_status(parse_evidence_json(raw), completed.returncode, contract_id,
                                               full_native=context["full_native"])
    except (OSError, ValueError, TypeError) as error:
        status, reason, cases = "fail", "executor report missing or invalid: " + str(error), {}
    if public_c and not cases and status == "pass":
        status, reason = "fail", "public C executor supplied no replay"
    if metadata["manifest"].get("origin", {}).get("run_id"):
        lineage["execution"] = {key: os.environ.get(name) for key, name in (
            ("commit", "GITHUB_SHA"), ("run_id", "GITHUB_RUN_ID"),
            ("attempt", "GITHUB_RUN_ATTEMPT"), ("repository", "GITHUB_REPOSITORY"))}
    if completed.stdout:
        report.with_name(report.stem + ".stdout.log").write_text(completed.stdout, encoding="utf-8")
    if completed.stderr:
        report.with_name(report.stem + ".stderr.log").write_text(completed.stderr, encoding="utf-8")
    return status, reason, tuple(command), metadata["input_digest"], lineage, cases


def arm_facts(raw):
    host = raw["host"]
    artifacts = {a["name"]: a["sha256"] for a in raw["artifacts"]}
    facts = [case["actual"]["facts"] for case in raw["cases"] if case["case_id"].endswith(".facts")]
    if ((host["os"], host["cpu"], host["execution_arch"], host["execution_mode"]) != ("Linux", "aarch64", "aarch64", "native")
            or raw["qemu"] != {"status": "not_applicable"} or type(host["page_size"]) is not int
            or host["page_size"] not in (4096, 65536) or raw["status"] != "pass"
            or (raw["loader"]["os"], raw["loader"]["arch"]) != ("Linux", "aarch64")
            or len(facts) != 2 or {fact["probe"] for fact in facts} != set(artifacts)
            or any((fact["arch"], fact["page_size"]) != ("aarch64", host["page_size"]) for fact in facts)
            or len(raw["artifacts"]) != 2 or set(artifacts) != {"hello", "quickjs-eval"}
            or any(a["sha256"] != a["sha256_after"] for a in [*raw["artifacts"], raw["loader"]])):
        raise ValueError("Invalid native ARM64 startup measurement")
    return dict(execution_mode="native", page_size=host["page_size"], artifacts=artifacts,
                loader_sha256=raw["loader"]["sha256"])


def run(plan: Mapping[str, Any], target: str, contract_ids: list[str], results_dir: Path,
        source_commit: str = "", producer_manifest: str = "", dry_run: bool = False,
        execute: bool = False, context: Mapping[str, Any] | None = None,
        plan_path: Path | None = None) -> list[dict[str, Any]]:
    contracts = load_contracts()
    if target not in plan.get("targets", []):
        raise ValueError("target is not selected by plan: " + target)
    intent = str(plan.get("delivery_intent", "developer_feedback"))
    workload_id = str((plan.get("workloads") or [""])[0])
    context = dict(context or {})
    if plan_path:
        context["plan_path"] = str(plan_path)
    context.update(full_native=native_qualification(plan), workload_id=workload_id, source_commit=str(plan.get("source", {}).get("commit", "")), plan_id=plan.get("plan_id"))
    if len(set(contract_ids)) != len(contract_ids) or not set(contract_ids) <= {item["id"] for item in plan["contracts"]}:
        raise ValueError("execution requires unique selected contracts")
    if not plan.get("execution_mode") or len(plan["workloads"]) != 1:
        raise ValueError("one workload per execution required")
    for cid in contract_ids:
        existing = results_dir / (target + "-" + cid.replace(".", "_") + ".json")
        if existing.exists():
            raise ValueError("receipt already exists, use a fresh execution directory: " + cid)
        if cid not in contracts:
            raise ValueError("unknown contract: " + cid)

    selections = {item["id"]: item for item in plan["contracts"]}
    if producer_manifest:
        try:
            producer = ProducerManifest(Path(producer_manifest), context["source_commit"], plan["plan_id"])
            context.update(producer=producer, lineage=producer.lineage)
        except (KeyError, OSError, ValueError, TypeError) as error:
            context.update(manifest_error=str(error), lineage={"manifest_path": producer_manifest,
                                                                 "origin": plan["source"], "plan_id": plan["plan_id"]})

    def execute_one(contract_id):
        started = time.monotonic()
        contract = contracts[contract_id]
        from verification_plan import selected_target
        command: tuple[str, ...] = ()
        input_digest = ""
        cases: dict[str, str] = {}
        if not selected_target(plan, contract, target):
            status, conclusion = "not_applicable", "contract not applicable to target"
        elif dry_run:
            status, conclusion = "not_selected", "preview requested; no product command executed"
        elif not execute:
            status, conclusion = "not_run", "execution was not enabled"
        elif not contract.compatibility:
            status, conclusion = "blocked", "contract has no migrated real executor"
        else:
            status, conclusion, command, input_digest, lineage, cases = _execute(
                contract_id, contract, target, producer_manifest, results_dir,
                dict(context, suite_groups=selections[contract_id].get("suite_groups", ())))
        if not command:
            lineage = context.get("lineage", {})
        host = {"os": platform.system(), "arch": platform.machine(), "target": target}
        try:
            expected_os, expected_arch = _expected_host(target)
            host.update({"expected_os": expected_os, "expected_arch": expected_arch})
        except ValueError:
            pass
        if target == "linux-arm64" and contract_id == "runtime.startup" and status == "pass":
            host.update(arm_facts(parse_evidence_json((results_dir / lineage["raw_report"]["path"]).read_bytes())))
        if status == "pass" and "qualified_applications" in contract.evidence and "evidence_bundle" in plan["artifacts"]:
            from verification_product import consume, startup_cases
            try:
                origin = context["producer"]
                origin.verify_selection(plan)
                lineage["qualified_applications"] = consume(origin, target, results_dir / "_executions")
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
                status, conclusion = "fail", "qualified application startup: " + str(error)
            cases.update(startup_cases(status))
        receipt = EvidenceReceipt(contract_id=contract_id, delivery_intent=intent, target=target,
                                  source_commit=source_commit or str(plan.get("source", {}).get("commit", "")),
                                  producer_manifest=producer_manifest, executor=contract.executor,
                                  cases=cases, host=host, status=status, conclusion=conclusion,
                                  command=command, input_digest=input_digest,
                                  artifact_lineage=lineage, workload_id=workload_id,
                                  execution_mode=plan["execution_mode"]).to_dict()
        print(f"{target} {contract_id} {status} elapsed={time.monotonic() - started:.3f}s", flush=True)
        path = results_dir / (target + "-" + contract_id.replace(".", "_") + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return receipt

    def independent(cid):
        spec = contracts[cid]
        # Each C executor owns its output tree and subprocesses. Keep the writable
        # Oracle cache, terminal probes and timed qualification runs serial.
        return (execute and not dry_run and "public_c" in spec.capabilities
                and not {"oracle", "npm"}.intersection(spec.inputs)
                and not cid.startswith(("process.", "host."))
                and cid not in {"runtime.execution_limits", "runtime.resource_termination"})

    results = []
    for parallel, group in groupby(contract_ids, independent):
        if parallel:
            with ThreadPoolExecutor(max_workers=3 if target == "linux-x64" else 2) as workers:
                results.extend(workers.map(execute_one, group))
        else:
            results.extend(map(execute_one, group))
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("run", "build-consumers", "list"))
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--target")
    parser.add_argument("--contracts", default="")
    parser.add_argument("--results-dir", type=Path)
    parser.add_argument("--source-commit", default="")
    parser.add_argument("--producer-manifest", default="")
    parser.add_argument("--build-report", type=Path)
    parser.add_argument("--artifact", type=Path)
    parser.add_argument("--artifact-dir", type=Path)
    parser.add_argument("--loader-dir", type=Path)
    parser.add_argument("--runner-label", default="semantic-runner")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--collect", action="store_true", help="retain matrix outcomes for the scoped evidence gate")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        if args.operation == "list":
            result = {"schema_version": SCHEMA_VERSION, "contracts": [contract.to_dict() for contract in load_contracts().values()]}
        else:
            if not args.plan or not args.target or not args.results_dir:
                raise ValueError(args.operation + " requires --plan, --target and --results-dir")
            with args.plan.open(encoding="utf-8") as stream:
                plan = json.load(stream)
            ids = [item.strip() for item in args.contracts.split(",") if item.strip()] or [item["id"] for item in plan.get("contracts", [])]
            context = {key: value for key, value in {"build_report": args.build_report, "artifact": args.artifact,
                                                      "artifact_dir": args.artifact_dir, "loader_dir": args.loader_dir,
                                                      "runner_label": args.runner_label}.items() if value is not None}
            result = {"schema_version": SCHEMA_VERSION, "plan_id": plan.get("plan_id"), "target": args.target,
                      "receipts": run(plan, args.target, ids, args.results_dir, args.source_commit,
                                      args.producer_manifest, args.dry_run, args.execute, context, args.plan)}
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        receipts = result.get("receipts")
        failures = [item for item in (receipts or []) if item.get("status") not in {"pass", "not_applicable"}]
        status = "fail" if failures else "pass"
        print(json.dumps({"status": status, "count": len(result.get("receipts", result.get("contracts", []))),
                          "failures": len(failures)}))
        if args.collect and args.execute and not args.dry_run and receipts and args.report:
            return 0  # Only the aggregation job can decide which reported failures block this event.
        return 1 if failures else 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        print(json.dumps({"status": "fail", "reason": str(error)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
