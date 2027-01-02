#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Create semantic verification plans and target/contract matrices.

Use the checked event and diff from the historical planner without changing replayed identities.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from typing import Any, Mapping

from ci_doc_impact import ROADMAP, complete_delta, documentation
from verification_catalog import load_contracts, load_policies, load_targets, load_workloads, target_ids_for_level, validate_catalog
from verification_catalog import native_qualification, qualification_hosts, validate_platforms
from verification_model import ContractSelection, SCHEMA_VERSION, VerificationPlan


ROOT = Path(__file__).resolve().parents[1]
RUNNERS = {"linux-x64": "ubuntu-24.04", "win-x64": "windows-2022", "darwin-x64": "macos-15-intel",
           "darwin-arm64": "macos-15", "linux-arm64": "ubuntu-24.04-arm"}


def _git(*args: str) -> str:
    try:
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def _change_scopes(paths: list[str], *, narrative=False) -> tuple[str, ...]:
    from ci_network import ISOLATION, PROFILE_INPUTS
    if not paths:
        return ("unknown",)
    scopes: set[str] = set()
    for path in paths:
        normalized = path.replace("\\", "/")
        if documentation(path) or (path == ROADMAP and narrative):
            scopes.add("docs")
        elif normalized in PROFILE_INPUTS or normalized.startswith((
                ISOLATION, "src/network", "src/crypto_provider", "src/tcp", "src/dns", "src/tls",
                "src/reactor", "src/socket", "src/net_", "src/http_", "scripts/ci_network",
                "scripts/network_", "tests/fixtures/network/", "tests/native/tcp",
                "tests/native/dns", "tests/native/tls", "tests/contracts/test_network",
                "scripts/qjb_preview", "scripts/npm_inputs")):
            scopes.add("network")
        elif normalized in {"VERSION", "compat/matrix.json", "scripts/version.py"} or normalized.startswith(
                ("src/", "include/", "types/")):
            scopes.add("runtime")
        elif normalized.startswith(("toolchains/", "third_party/", "patches/")):
            scopes.add("toolchain")
        elif normalized.startswith(("apps/", "examples/", "tests/fixtures/")) and "package" in normalized.lower():
            scopes.add("packaging")
        elif normalized.startswith(("release/", ".github/release")):
            scopes.add("release")
        elif normalized.startswith(("tests/native/", "guests/", "apps/svc/")):
            scopes.add("platform")
        elif normalized.startswith(("scripts/", "tests/", ".github/", "Makefile", "GNUmakefile")):
            scopes.add("platform")
        else:
            scopes.add("unknown")
    return tuple(sorted(scopes))


def _event_scopes(change, paths):
    # The Git planner compares both policy regions and records unverified paths.
    sensitive = change.get("sensitive_paths", paths)
    scopes = _change_scopes(paths, narrative=ROADMAP not in sensitive)
    if scopes != ("docs",):
        return scopes
    if (sensitive != [] or change.get("diff_complete") is False
            or not complete_delta(change.get("diff_base"), change.get("deleted_paths"))
            or not isinstance(change.get("added_paths"), list)
            or not change.get("event_inputs")):
        return ("unknown",)
    return scopes


def _intent_and_level(tier: str, event: str, ref: str) -> tuple[str, str, str, str]:
    if event == "push" and ref.startswith("refs/tags/"):
        return "release_candidate", "release", "assemble", "release_gate"
    if event == "schedule":
        return "qualification", "qualification", "consume", "qualification_gate"
    if event in {"push", "pull_request"}:
        return "developer_feedback", "smoke", "consume", "feedback"
    values = {
        "fast": ("developer_feedback", "smoke", "consume", "feedback"),
        "integration": ("integration", "targeted", "consume", "integration_gate"),
        "cross": ("integration", "targeted", "consume", "integration_gate"),
        "full": ("qualification", "qualification", "consume", "qualification_gate"),
    }
    try:
        return values[tier]
    except KeyError as error:
        raise ValueError("unsupported legacy tier: " + str(tier)) from error


def _runtime_change(paths, *, narrative):
    # Never extend the small runtime-only supply to newly recognized documentation.
    product = [p for p in paths if not (narrative and p == ROADMAP)
               and (not documentation(p) or p.startswith(".agents/") or p == "CHANGELOG.md"
                    or p.startswith("README.") and p != "README.md")]
    return bool(product) and all(p.startswith(("src/events.", "src/node_events.", "src/node_abort.",
        "src/node_checkpoints.", "tests/contracts/test_sdk_node_endurance.",
        "tests/native/sdk_node_endurance.", "tests/fixtures/node-endurance.")) for p in product)


def _selected_contracts(scopes: tuple[str, ...], level: str, *, narrow=False) -> tuple[ContractSelection, ...]:
    contracts = load_contracts()
    ids = ["planner.plan_generation", "input.lock_integrity"]
    policies = load_policies()
    if narrow:
        ids.extend(("runtime.startup", "sdk.public_abi", "runtime.lifecycle", "runtime.mixed",
                    "runtime.event_listener_lifecycle", "runtime.abort_signal", "runtime.abort_engine_cleanup",
                    "runtime.job_checkpoints"))
    elif level != "smoke" or scopes != ("docs",):
        ids.extend(policies["hosted_contracts"])
        ids.extend(policies["native_contracts"])
        ids.extend(("runtime.lifecycle", "runtime.mixed"))
        if level != "smoke" or "network" in scopes:
            ids.append("network.loopback")
        if level != "smoke":
            ids.append("sdk.cli_consumer")
        ids.extend(c.id for c in contracts.values() if {"public_c", "sdk_client"}.intersection(c.capabilities)
                   and (level != "smoke" or (c.applicability("linux-x64") == "canonical"
                                             and not {"oracle", "npm"}.intersection(c.inputs))))
        ids.extend(policies["release_required_contracts"])
    if level in {"qualification", "release"}:
        ids = [contract_id for contract_id in contracts if contract_id not in {"evidence.aggregation", "qualification.soak"}
               and (level == "release" or contracts[contract_id].kind != "release")]
    selected = []
    for contract_id in dict.fromkeys(ids):
        if contract_id not in contracts:
            raise ValueError("planner selected unknown contract: " + contract_id)
        selected.append(ContractSelection(contract_id, not contract_id.startswith("application."), "selected by semantic scope"))
    return tuple(selected)


def needs_sdk_comparison(change, level):
    # Product sources are packaged too. Select build machinery changes separately.
    return level == "release" or bool(set(change.get("changed_paths", ())) & {
        "scripts/build_supply.sh", "scripts/offline_integrity.py",
        "scripts/sdk.py", "scripts/sdk_link.py", "scripts/m2_process_pe.py", "scripts/build_ape.py", "scripts/ape_helpers.py",
        "scripts/native_toolchain.py", "scripts/nightly_toolchain.py", "scripts/quickjs_source.py",
        "scripts/input_lock.py", "scripts/fetch_locked_toolchain.py", "toolchains/qaplet.lock.json",
    })


def integration_environments(change, targets, chosen, risks):
    """Supplement the native contracts without changing Qualification or the smoke budget."""
    catalog = load_contracts()
    capabilities = {cap for key in chosen for cap in catalog[key].capabilities}
    paths = change.get("changed_paths", ())
    manual = change.get("event") == "workflow_dispatch"
    requested = change.get("environment_checks") if manual else None
    if requested not in (None, "auto", "page-size", "windows-offline", "both"):
        raise ValueError("Unknown integration environment")
    common = ("VERSION", "scripts/version.py", "compat/matrix.json", "toolchains/cosmocc", "toolchains/qaplet.lock", "toolchains/startup-loaders",
              "scripts/build_ape", "scripts/ape_helpers", "scripts/startup", "scripts/qjb",
              "scripts/fetch_locked_toolchain", "src/ape", "src/startup", "src/zip", "src/qjb",
              "src/runtime.", "src/runtime_internal", "src/resource", "src/loader", "patches/cosmo",
              "third_party/ape-helpers", "include/qaplet", "GNUmakefile", "Makefile")
    shared = not manual and ("unknown impact" in risks or any(p.startswith(common) or p.endswith(".ld") for p in paths))
    pages = shared or requested in ("page-size", "both") or any(p.startswith((
        "guests/", "scripts/arm64_guest", "scripts/guest_inputs", "scripts/qualification_guest",
        "scripts/verification_qualification", "scripts/pages64k", "scripts/sdk_guest", "scripts/m3_guest",
        "scripts/quickjs_source", "scripts/native_toolchain", "tests/native/pages64", "tests/native/m2_",
        "scripts/evidence_m3_actual64k", "patches/quickjs", "third_party/quickjs",
        "src/process", "src/thread", "src/pipe", "src/alloc", "src/memory", "src/io.",
        "src/loop.", "src/work.", "src/execution.", "src/values.", "src/ownership", "src/node_resources"))
        for p in paths)
    offline = shared or requested in ("windows-offline", "both") or any(p.startswith((
        "scripts/m44/windows", "scripts/ci_network", "scripts/release_trial", "scripts/verification_qualification",
        "src/windows", "src/network", "src/crypto_provider", "src/tls_provider", "src/app_host",
        "examples/connected-local", "examples/local-service", "examples/offline")) for p in paths)
    if pages and "linux-arm64" in targets and {"startup", "abi", "stdio", "process"} <= capabilities:
        yield "page_variant"
    if offline and "win-x64" in targets and "startup" in capabilities and "network.loopback" in chosen:
        yield "windows_trial"


def qualification_reasons(change):
    """Use the reviewed impact rules even when the requested feedback tier is fast."""
    from ci_tiers import classify, classify_sensitive
    paths = list(change.get("changed_paths", ()))
    rank, _, reasons, _, _ = (classify_sensitive(change["sensitive_paths"])
                              if "sensitive_paths" in change else classify(paths))
    risks = set(reasons if rank == 3 else ())
    if not paths or change.get("diff_complete") is False or change.get("diff_base") == "0" * 40:
        risks.add("unknown impact")
    if change.get("deleted_paths") or set(change.get("added_paths", ())).intersection(
            change.get("sensitive_paths", paths)):
        risks.add("deletion, move, type change or new input")
    if change.get("admission_tier") == "full":
        risks.update(change.get("risk_reasons") or ["full replay requested"])
    if any(path.startswith(("src/node_resources", "src/runtime_internal", "src/loop.", "src/work.",
                            "src/io.", "src/process.", "src/values.", "src/execution.", "src/runtime.",
                            "src/ape", "src/startup", "src/ownership", "scripts/verification_", "scripts/catalog/"))
           for path in paths):
        risks.add("verifier, startup or shared resource ownership")
    if change.get("event") == "pull_request" and any(
            p.startswith(("src/", "include/", "types/", "apps/", "examples/")) for p in paths):
        risks.add("product change")
    return sorted(risks)


def source_identity(change):
    commit = change.get("commit") or os.environ.get("GITHUB_SHA") or _git("rev-parse", "HEAD")
    context = change.get("run_context", {})
    source = dict(commit=commit, tree=context.get("tree") or _git("rev-parse", "HEAD^{tree}"),
                  event=change.get("event", ""), ref=change.get("ref", ""),
                  base=change.get("diff_base") or "", head=change.get("event_inputs", {}).get(
                      "pull_request", {}).get("head", {}).get("sha", commit),
                  inputs=hashlib.sha256((ROOT / "toolchains/qaplet.lock.json").read_bytes()).hexdigest(),
                  workflow=hashlib.sha256((ROOT / ".github/workflows/ci.yml").read_bytes()).hexdigest(),
                  event_plan=change.get("plan_id", ""))
    for key, variable in (("run_id", "GITHUB_RUN_ID"), ("attempt", "GITHUB_RUN_ATTEMPT"),
                          ("repository", "GITHUB_REPOSITORY")):
        if context.get(variable):
            source[key] = context[variable]
    return source


def build_semantic_plan(legacy: Mapping[str, Any]) -> dict[str, Any]:
    validate_catalog()
    paths = list(legacy.get("changed_paths", []))
    event = str(legacy.get("event", ""))
    ref = str(legacy.get("ref", ""))
    tier = str(legacy.get("tier", "fast"))
    intent, level, execution_mode, evidence_policy = _intent_and_level(tier, event, ref)
    if event == "push" and ref.startswith("refs/heads/") and legacy.get("delivery_intent") == "integration":
        intent, level, execution_mode, evidence_policy = "integration", "targeted", "consume", "integration_gate"
    development_full = event == "schedule" or (event == "workflow_dispatch"
                                                and legacy.get("delivery_intent") == "development_full")
    if development_full:
        intent, level, execution_mode, evidence_policy = "qualification", "qualification", "consume", "scheduled_observation"
    elif event == "workflow_dispatch" and legacy.get("delivery_intent"):
        intent = "qualification" if legacy["delivery_intent"] == "extended_endurance" else legacy["delivery_intent"]
        level, execution_mode, evidence_policy = {
            "developer_feedback": ("smoke", "consume", "feedback"),
            "integration": ("targeted", "consume", "integration_gate"),
            "qualification": ("qualification", "consume", "qualification_gate"),
            "release_candidate": ("release", "assemble", "release_gate"),
        }[intent]
    scopes = _event_scopes(legacy, paths)
    default = legacy.get("event_inputs", {}).get("repository", {}).get("default_branch")
    if event == "push" and default and ref == "refs/heads/" + default and scopes != ("docs",):
        intent, level, execution_mode, evidence_policy = "integration", "targeted", "consume", "integration_gate"
    risks = qualification_reasons(legacy) if event == "pull_request" or (
        event == "push" and ref.startswith("refs/heads/")) else []
    if event == "pull_request" and risks:
        intent, level, execution_mode, evidence_policy = "qualification", "qualification", "consume", "qualification_gate"
    narrow = (event in {"push", "pull_request"} and level == "smoke"
              and not legacy.get("deleted_paths") and not legacy.get("added_paths")
              and _runtime_change(paths, narrative=ROADMAP not in legacy.get("sensitive_paths", paths)))
    # The generated header belongs to the same change only when its bytes agree.
    # Keep required PR selection and integration independent of this Push shortcut.
    if (event == "push" and level == "smoke" and not risks
            and set(paths) == {"src/node_events.js", "src/node_events_source.h"}):
        from embed_node_events import generate
        generate(check=True)
        narrow = True
    contracts = _selected_contracts(scopes, level, narrow=narrow)
    if event == "pull_request" and level == "smoke":
        from ci_tiers import node_groups
        from m3_groups import SUITES
        affected = {group for path in paths for group in node_groups(path)}
        if any(p.startswith(("src/node_checkpoints", "src/events.")) for p in paths):
            affected.add("engine")
        groups = tuple(sorted(affected.intersection(SUITES)))
        if groups:
            contracts += (ContractSelection("compatibility.node_api", True, "affected Node API", groups),)
        if "applications" in affected or any(p.startswith(("src/cli.", "toolchains/npm", "tests/fixtures/commander",
                                                          "tests/fixtures/clack")) for p in paths):
            contracts += tuple(ContractSelection(cid, False, "third-party CLI compatibility")
                               for cid in ("application.commander", "application.interactive_cli"))
    targets = tuple(load_policies()["integration_targets"]) if development_full else target_ids_for_level(level)
    requested_scope = legacy.get("platform_scope", "auto")
    manual = event == "workflow_dispatch" and legacy.get("delivery_intent") == "qualification"
    if requested_scope != "auto" and not manual:
        raise ValueError("Platform selection is only available for manual qualification")
    platform_scope = None
    extension = False
    if level == "release":
        platform_scope = "all"
    elif level == "qualification" and not development_full and legacy.get("delivery_intent") != "extended_endurance":
        platform_scope = "product" if event == "pull_request" else "all"
        if manual and requested_scope != "auto":
            platform_scope = requested_scope
        targets = qualification_hosts(platform_scope)
        extension = platform_scope.startswith("darwin")
        if extension:
            if legacy.get("environment_checks") not in (None, "auto"):
                raise ValueError("Darwin extension cannot run product environment variants")
            catalog = load_contracts()
            contracts = tuple(item for item in contracts if any(
                catalog[item.id].applicability(target) is not None for target in targets))
            evidence_policy = "extended_platform"
    if event == "pull_request" and level == "smoke":
        changed = [p.lower() for p in paths if _change_scopes([p]) != ("docs",)]
        for target, markers in (("win-x64", ("windows", "win32", "winchild", "_win.", "win_x64", "tcp_transport.c", "src/net_wait.h")),
                                ("linux-arm64", ("arm64", "aarch64", "ape-loader", "page_size"))):
            if any(word in path for path in changed for word in markers):
                targets += (target,)
    if intent == "release_candidate":
        execution_mode = "assemble"
    workload = {"smoke": "feedback_short", "targeted": "integration_standard", "standard": "integration_standard",
                "qualification": "qualification_standard", "release": "release_smoke"}[level]
    if event == "workflow_dispatch" and legacy.get("delivery_intent") == "extended_endurance":
        workload, execution_mode, evidence_policy = "release_endurance", "endurance", "endurance_observation"
        targets = ("linux-x64", "win-x64")
        contracts = tuple(ContractSelection(key, True, "explicit continuous workload")
                          for key in ("runtime.startup", "sdk.public_abi", "runtime.mixed", "qualification.soak"))
    chosen = {item.id for item in contracts}
    artifacts = [] if scopes == ("docs",) and level == "smoke" else ["portable_supply", "native_consumer"]
    if chosen.intersection({"packaging.sdk_external", "runtime.resource_failure", "sdk.cli_consumer"}):
        artifacts.append("compiler_cache")
    if chosen.intersection(load_policies()["native_contracts"]):
        artifacts.append("native_probes")
    if chosen.intersection({"process.child_lifecycle", "host.stdio_borrowing", "host.socket_wake"}):
        artifacts.append("host_probes")
    if any(item.id == "network.loopback" for item in contracts):
        artifacts.append("network_profile")
    if extension:
        artifacts.append("darwin_native")
    elif level in {"qualification", "release"} and execution_mode != "endurance" and not development_full:
        artifacts += ["page_variant", "offline_rebuild", "windows_trial", "evidence_bundle"]
    request = legacy.get("environment_checks") if event == "workflow_dispatch" else None
    if request in ("windows-only", "guest-only"):
        if intent != "integration":
            raise ValueError("Standalone environments cannot replace a qualification")
        if request == "windows-only":
            targets, cid = ("win-x64",), "qualification.windows_trial"
            artifacts = ["portable_supply", "network_profile", "windows_trial"]
        else:
            if str(legacy.get("page_size", "65536")) != "65536":
                raise ValueError("Standalone deep guest requires the 64 KiB kernel")
            targets, cid = ("linux-arm64",), "pagesize.compatibility"
            artifacts = ["portable_supply", "host_probes", "native_probes", "page_variant"]
        contracts = (ContractSelection(cid, True, "standalone environment observation"),)
        evidence_policy = "environment_observation"
    elif level == "targeted" and intent == "integration":
        artifacts.extend(integration_environments(legacy, targets, chosen, risks))
    if intent in {"release_candidate", "publish"}:
        artifacts += ["release_candidate"]
    if "offline_rebuild" in artifacts or needs_sdk_comparison(legacy, level):
        artifacts.extend(("reproducibility", "sdk_comparison"))
        if "compiler_cache" not in artifacts:
            artifacts.append("compiler_cache")
    pending = []
    if evidence_policy in ("integration_gate", "environment_observation", "extended_platform") or development_full or (event == "push" and risks):
        pending.append("qualification_gate")
    if evidence_policy == "release_gate":
        pending.append("publish_gate")
    source = source_identity(legacy)
    gate_scope = "core" if intent in {"developer_feedback", "integration"} else (
        "release" if intent in {"release_candidate", "publish"} else "qualification")
    body = {"schema_version": SCHEMA_VERSION, "source": source, "change_scope": list(scopes),
            "delivery_intent": intent, "verification_level": level, "execution_mode": execution_mode,
            "contracts": [item.to_dict() for item in contracts], "targets": list(targets),
            "workloads": [workload], "artifacts": artifacts, "pending_requirements": pending,
            "execution_status": "planned", "release_ready": False, "gate_scope": gate_scope,
            "qualification_reasons": risks}
    if platform_scope:
        body["platform_scope"] = platform_scope
    if "page_variant" in artifacts:
        requested = str(legacy.get("page_size", "65536"))
        if requested not in {"4096", "65536"}:
            raise ValueError("Unknown page variant")
        body["page_size"] = int(requested)
    plan_id = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    result = VerificationPlan(SCHEMA_VERSION, plan_id, source, scopes, intent, level, execution_mode,
                              contracts, targets, (workload,), tuple(artifacts), tuple(pending), "planned", False,
                              {"legacy_tier": tier, "evidence_policy": evidence_policy}).to_dict()
    result["gate_scope"] = gate_scope
    result["qualification_reasons"] = risks
    if platform_scope:
        result["platform_scope"] = platform_scope
        validate_platforms(result)
    if "page_size" in body:
        result["page_size"] = body["page_size"]
    return result


def selected_target(plan, contract, target):
    if contract.applicability(target) == "qualification":
        return native_qualification(plan)
    return contract.applicability(target) is not None


def standalone(plan):
    return (plan.get("source", {}).get("event") == "workflow_dispatch" and plan["delivery_intent"] == "integration"
            and "native_consumer" not in plan["artifacts"] and "portable_supply" in plan["artifacts"])


def matrix(plan: Mapping[str, Any]) -> dict[str, Any]:
    targets = load_targets()
    contracts = load_contracts()
    from verification_public_c import canonical_paths, host_tools
    rows, variants = [], []
    artifacts = plan.get("artifacts", [])
    full = "evidence_bundle" in artifacts
    selected = [item["id"] if isinstance(item, Mapping) else item.id for item in plan["contracts"]]
    target_ids = plan["targets"]
    if len(set(target_ids)) != len(target_ids) or len(set(selected)) != len(selected):
        raise ValueError("duplicate target or contract")
    docs = plan.get("change_scope") == ["docs"] and plan.get("verification_level") == "smoke"
    tools = host_tools(plan) if not docs else {}
    single = standalone(plan)
    if "platform_scope" in plan:
        validate_platforms(plan)
    for target in (() if docs or single else target_ids):
        if target not in targets:
            raise ValueError("unknown target in plan: " + target)
        applicable = [cid for cid in selected if cid in contracts and selected_target(plan, contracts[cid], target)]
        required = ["verification-plan"]
        if full:
            required += ["m3-ubuntu-supply", "m3-ubuntu-sdk"]
            if target in ("win-x64", "linux-x64"):
                required += ["m3-ubuntu-c-supply", "offline-trial"]
        else:
            required.append("portable-supply")
            if target == "linux-x64" and canonical_paths(plan):
                required.append("canonical-clients")
        if target in tools:
            required.append("tools-" + target)
        if target == "linux-x64":
            core = (load_policies()["hosted_contracts"] if "host_probes" in artifacts else
                    ["runtime.startup", "sdk.public_abi"])
            if not set(core) <= set(applicable):
                raise ValueError("incomplete hosted contract selection")
            if "compiler_cache" in artifacts:
                required.append("compiler-cache")
        applicable.sort(key=lambda cid: cid != "runtime.startup")
        rows.append(dict(consumer_id=target, target=target, runner=RUNNERS[target], execution_mode="native",
                         contracts=applicable, workloads=plan["workloads"], required_artifacts=required))
    if "page_variant" in artifacts:
        size = plan["page_size"]
        if type(size) is not int or size not in (4096, 65536) or not single and not any(
                row["target"] == "linux-arm64" and "runtime.startup" in row["contracts"] for row in rows):
            raise ValueError("A page variant requires a supported size and native ARM64 startup")
        variants.append(dict(consumer_id=f"linux-arm64-{size // 1024}k", target="linux-arm64", runner="ubuntu-22.04",
                             execution_mode="emulated-system", page_size=size, workloads=plan["workloads"],
                             contracts=["qualification.page_coverage" if full else "pagesize.compatibility"],
                             required_artifacts=["verification-plan", "page-supply"]))
    if "windows_trial" in artifacts:
        if not single and not any(row["target"] == "win-x64" for row in rows):
            raise ValueError("Windows trial requires native Windows")
        variants.append(dict(consumer_id="windows-x64-offline", target="win-x64", runner=RUNNERS["win-x64"],
                             execution_mode="network-isolated", contracts=["qualification.windows_trial"],
                             workloads=plan["workloads"], required_artifacts=["verification-plan", "windows-offline-payload"]))
    if single:
        row, = variants
        if (target_ids != [row["target"]] or selected != row["contracts"] or not plan["contracts"][0]["required"]
                or full or ("page_size" in row and row["page_size"] != 65536)):
            raise ValueError("Invalid standalone environment selection")
    return dict(schema_version=SCHEMA_VERSION, plan_id=plan.get("plan_id"), include=rows, variants=variants)


def _legacy_args(args: argparse.Namespace) -> argparse.Namespace:
    return argparse.Namespace(event_name=args.event_name, event_json=args.event_json, changed_paths=args.changed_paths,
                              ref=args.ref, conservative_diff=True, semantic=True)


def feedback_owner(legacy, plan):
    if legacy.get("event") != "push" or plan["delivery_intent"] != "developer_feedback":
        return ""
    from ci_tiers import push_feedback_owner
    selected = {(row["target"], cid) for row in matrix(plan)["include"] for cid in row["contracts"]}

    def covers(candidate):
        if not set(legacy["changed_paths"]) <= set(candidate["changed_paths"]):
            return False
        other = build_semantic_plan(candidate)
        pairs = {(row["target"], cid) for row in matrix(other)["include"] for cid in row["contracts"]}
        return (plan["workloads"] == other["workloads"] or "evidence_bundle" in other["artifacts"]) and selected <= pairs

    return push_feedback_owner(legacy, workflow="ci.yml", covers=covers,
                               retry_empty=bool(plan["artifacts"]))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("plan", "matrix"))
    parser.add_argument("--event-name")
    parser.add_argument("--event-json", type=Path)
    parser.add_argument("--changed-paths", type=Path)
    parser.add_argument("--ref", default="")
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--github-output", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.operation == "plan":
            if not args.event_name or not args.event_json:
                raise ValueError("semantic plan requires event name and payload")
            from ci_tiers import plan as event_plan
            legacy = event_plan(_legacy_args(args))
            if args.event_name == "workflow_dispatch":
                inputs = json.loads(args.event_json.read_text())["inputs"]
                legacy["delivery_intent"] = inputs.get("delivery_intent")
                legacy["platform_scope"] = inputs.get("platform_scope", "auto")
                legacy["environment_checks"] = inputs.get("environment_checks")
                legacy["page_size"] = inputs.get("page_size", "65536")
            elif args.event_name == "push":
                if args.ref.startswith("refs/tags/"):
                    from release_version import check_request
                    from version import product_version
                    check_request(product_version(), _git("rev-parse", "HEAD"),
                                  ref=args.ref, sha=os.environ.get("GITHUB_SHA"))
                payload = json.loads(args.event_json.read_bytes())
                message = (payload.get("head_commit") or {}).get("message", "")
                if message.rstrip().endswith("\n\nVerification-Intent: integration"):
                    legacy["delivery_intent"] = "integration"
            result = build_semantic_plan(legacy)
            if legacy["diff_base"] not in (None, "0" * 40) and args.event_name in ("pull_request", "push"):
                from ci_docs import check
                changed = [p for p in legacy["changed_paths"] if p not in legacy["deleted_paths"]
                           and (documentation(p) or p == ROADMAP)]
                if changed:
                    checked = check(ROOT, changed, related=True)
                    print(json.dumps({"documentation": checked}, ensure_ascii=True))
            if args.github_output:
                with args.github_output.open("a", encoding="utf-8") as stream:
                    if os.getenv("GITHUB_STEP_SUMMARY"):
                        missing = [t for t in qualification_hosts("darwin") if t not in result["targets"]]
                        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
                            for host in missing:
                                summary.write(f"{host} — not_selected. Native coverage requires manual qualification.\n")
                            if missing and any(any(s in p.lower() for s in ("darwin", "macos", "macho", "mach-o"))
                                               for p in legacy.get("changed_paths", ())):
                                summary.write("Darwin-specific paths changed. Native validation is outstanding.\n")
                    owner = feedback_owner(legacy, result)
                    stream.write("feedback_owner=" + owner + "\n")
                    if owner and os.getenv("GITHUB_STEP_SUMMARY"):
                        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
                            url = "https://github.com/" + os.environ["GITHUB_REPOSITORY"] + "/actions/runs/" + owner
                            summary.write(f"Push observation only. [PR run {owner}]({url}) owns verification.\n")
                    stream.write("artifacts=" + json.dumps(result["artifacts"], separators=(",", ":")) + "\n")
                    stream.write("plan_id=" + result["plan_id"] + "\n")
                    stream.write("targets=" + json.dumps(result["targets"], separators=(",", ":")) + "\n")
                    stream.write("contracts=" + json.dumps([item["id"] for item in result["contracts"]], separators=(",", ":")) + "\n")
                    stream.write("gate_scope=" + result["gate_scope"] + "\n")
                    docs_only = result["change_scope"] == ["docs"] and result["verification_level"] == "smoke"
                    stream.write("needs_producer=" + ("false" if docs_only else "true") + "\n")
        else:
            if not args.plan:
                raise ValueError("matrix requires --plan")
            with args.plan.open(encoding="utf-8") as stream:
                plan = json.load(stream)
                result = matrix(plan)
            if args.github_output:
                with args.github_output.open("a", encoding="utf-8") as stream:
                    for key, rows in (("matrix", result["include"]), ("variants", result["variants"])):
                        stream.write(key + "=" + json.dumps(rows, separators=(",", ":")) + "\n")
                    stream.write("page_size=" + str(plan.get("page_size", "")) + "\n")
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"status": "pass", "plan_id": result.get("plan_id")}))
        return 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        result = {"status": "fail", "reason": str(error), "schema_version": SCHEMA_VERSION}
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
