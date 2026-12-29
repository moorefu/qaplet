#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Use one sealed SDK to build and replay the selected public C and CLI contracts."""

import argparse
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from build_ape import BuildError
from foundation import host_facts
from input_lock import consume_identity
from m3_ci import (PUBLIC_C, NATIVE_PUBLIC_CASES, SIGNED_CLIENTS, Originals, recorded_path,
                   oracle_inputs, replay_loader, run_supplied, ORACLE_LOCK, m3_checkpoint_c as native_evidence, supplier)
from verification_catalog import load_contracts, native_qualification
from sdk_node_mixed import require_identity
from startup import ci_facts, measured_host, select_loader
from workflow_support import identity, read_json, write_json

ROOT = Path(__file__).resolve().parents[1]
CLIENTS = {cid: PUBLIC_C[c.compatibility["driver"]] for cid, c in load_contracts().items()
           if "public_c" in c.capabilities}
SDK_CLIENTS = {cid: (NATIVE_PUBLIC_CASES | SIGNED_CLIENTS)[c.compatibility["driver"]]
               for cid, c in load_contracts().items() if "sdk_client" in c.capabilities}
DRIVERS = CLIENTS | SDK_CLIENTS
REPLAYS = {cid: c.compatibility["driver"] for cid, c in load_contracts().items()
           if "sdk_replay" in c.capabilities}
HANDOFF = "lineage.json"
CLI = "sdk/artifacts/qaplet.com"


def recipe(client):
    if hasattr(client, "spec"):
        return client.spec
    return client.SPEC if hasattr(client, "SPEC") else client.CHECKPOINT_BUILD


def planned_cases(cid, target, workload, *, full_native=True):
    client = DRIVERS[cid]
    if cid in SDK_CLIENTS:
        if cid == "runtime.cli_api":
            return set(client.selected_cases(target))
        if cid == "filesystem.path_intrinsics":
            return {client.INTRINSICS}
        if cid == "process.terminal_signals":
            return set(client.WINDOWS if target == "win-x64" else client.LINUX)
        if cid == "sdk.type_declarations":
            return set(client.CHECKS)
        return set(client.CASES) if hasattr(client, "CASES") else {client.CASE}
    # Scheduled observations use the qualification workload but only the
    # development supply. In particular they have no signed Windows oracle.
    full = full_native and workload in {"qualification_standard", "release_smoke"}
    if hasattr(client, "applicable"):
        rows = client.applicable(target)
        if target == "win-x64" and (not full or cid == "runtime.event_listener_lifecycle"):
            return set(rows) - set(client.applicable("linux-x64"))
        return set(rows)
    if hasattr(client, "applicable_cases"):
        rows = client.applicable_cases(target)
        if target == "win-x64" and not full:
            return {key for key, value in rows.items() if client.applicable_cases("linux-x64").get(key) != value}
        return set(rows)
    if hasattr(client, "cases_for"):
        return set(client.cases_for(target))
    if cid == "runtime.job_checkpoints":
        return {"16-c-" + name for name in client.MODES}
    if cid == "runtime.module_format_failures":
        return {name for name, case in client.CASES.items()
                if (case.kind == client.CANONICAL_CLOSE) == (target == "win-x64")}
    if cid == "runtime.execution_limits" and workload not in {"qualification_standard", "release_smoke"}:
        return {name for name, case in client.CASES.items() if case.minimum_running < 29}
    if cid == "sdk.builtin_discovery":
        return {case for group in client.SCORED.values() for case in group} | {client.MISSING_OBSERVER}
    if cid == "packaging.relocated_sdk":
        return {case for group in client.CONTRACTS.values() for case in group}
    if cid == "sdk.commander_host":
        return {case for group in client.CONTRACTS.values() for case in group}
    if hasattr(client, "CASE_IDS"):
        return set(client.CASE_IDS)
    if hasattr(client, "CASE"):
        return {client.CASE}
    return set(client.CASES if hasattr(client, "CASES") else client.MODES)


def replay_statuses(raw, client, *, full_native=True):
    cid = next(k for k, d in DRIVERS.items() if d is client)
    target = raw.get("target")
    expected = planned_cases(cid, target, raw.get("workload_id"), full_native=full_native)
    cases = raw.get("cases", {})
    replay = raw.get("replay", {})
    scope = client.SCOPE if cid in SDK_CLIENTS else recipe(client).scope
    if not expected or raw.get("scope") != scope or target not in load_contracts()[cid].targets:
        return {}
    if cid in SDK_CLIENTS:
        if cid == "sdk.type_declarations":
            compiler = replay["compiler"]
            if set(compiler["checks"]) != expected or set(cases) != expected or compiler["version"] != client.VERSION:
                return {}
            return {name: compiler["status"] for name in expected}
        outcomes = replay.get("ordinary", replay.get("controlled", {}))
        if cid == "process.terminal_signals":
            group = outcomes[client.BACKENDS[target][0]]
            if group["status"] != "pass" or set(group["modes"]) != expected or set(cases) != expected:
                return {}
            return {name: sides["product"]["status"] for name, sides in group["modes"].items()
                    if client.accepted_status(target, name, "oracle", sides["oracle"]["status"])}
        return {key: item["status"] for key, item in outcomes.items()} if set(outcomes) == expected else {}
    contracts = replay.get("contracts", {})
    if any(result["status"] != "pass" for result in contracts.values()):
        return {}
    if cid == "packaging.relocated_sdk":
        if set(contracts) != set(client.CONTRACTS):
            return {}
        return {key: contracts[group]["status"] for group, names in client.CONTRACTS.items() for key in names}
    if cid == "filesystem.sync_limits" and target == client.WINDOWS_TARGET:
        # The Windows filemap verdict projects the same capture and five fixtures.
        # Verify both results, but count the full native command only once.
        outcomes = replay.get("ordinary", {})
        if (set(cases) != expected or set(replay) != {"ordinary"}
                or set(outcomes) != {client.CASE, client.WINDOWS_FILEMAP}):
            return {}
        mapped = dict(outcomes[client.WINDOWS_FILEMAP])
        fixtures = cases[client.CASE]["fixtures"]
        windows = {client.fixture_name(mode) for mode in client.MODES if mode.startswith("windows-")}
        if (not windows or not windows <= fixtures.keys()
                or mapped.pop("fixtures", None) != {key: fixtures[key] for key in windows}
                or mapped != outcomes[client.CASE]):
            return {}
        return {client.CASE: mapped["status"]}
    if cid == "sdk.public_c_module_format" and target == "win-x64":
        excluded = set(client.CASES) - expected
        marker = dict(kind=client.PIPE_FIXTURE, status="not_run", reason=client.POSIX_PIPE_REASON)
        if (set(cases) != expected or set(replay) != set(client.CASES)
                or any(client.CASES[key] not in client.POSIX_PIPE_MODES or replay[key] != marker for key in excluded)):
            return {}
        return {key: replay[key]["status"] for key in expected}
    if cid == "runtime.buffer_backing":
        if set(cases) != {client.EXECUTION}:
            return {}
    elif set(cases) != expected:
        return {}
    if hasattr(client, "contract"):
        groups = [contracts[client.contract]["observations"]]
    elif cid == "runtime.execution_limits":
        if any(not row["cases"] for row in contracts.values()):
            return {}
        results = {key: sub["status"] for row in contracts.values() for key, sub in row["cases"].items()}
        return results if set(results) == expected else {}
    elif cid == "sdk.builtin_discovery":
        if set(contracts) != set(client.SCORED) or set(replay["observers"]) != {client.MISSING_OBSERVER}:
            return {}
        return {key: contracts[group]["status"] for group, names in client.SCORED.items() for key in names} | {
            client.MISSING_OBSERVER: replay["observers"][client.MISSING_OBSERVER]["status"]}
    elif "ordinary" in replay or "controlled" in replay:
        groups = [replay.get(key, {}) for key in ("ordinary", "controlled")]
    else:
        groups = [contracts or replay]
    statuses = {key: item["status"] for group in groups for key, item in group.items()}
    if set(statuses) != expected or sum(map(len, groups)) != len(statuses):
        return {}
    return statuses


def client_targets(plan):
    from verification_plan import selected_target
    catalog = load_contracts()
    return {cid: {t for t in plan["targets"] if selected_target(plan, catalog[cid], t)}
            for cid in (item["id"] for item in plan["contracts"]) if cid in CLIENTS}


def shared_builds(selected):
    """An owner must ship to every consumer of its exact link recipe in this plan."""
    owners, aliases = {}, {}
    def priority(cid):
        # The stdio verifier also requires its own per-image symbol logs.
        # Other multi-host owners can supply standalone clients without chaining aliases.
        return cid != "host.stdio_close", -len(selected[cid]), -len(recipe(CLIENTS[cid]).hosts)

    for cid in sorted(selected, key=priority):
        spec = recipe(CLIENTS[cid])
        for host in spec.hosts:
            key = spec.link_inputs(host)
            if key in owners:
                owner, other = owners[key]
                if selected[cid] <= selected[owner] and owner not in aliases:
                    aliases.setdefault(cid, {})[host] = (recipe(CLIENTS[owner]), other)
            else:
                owners[key] = (cid, host)
    return aliases


def client_inputs(plan):
    from verification_plan import standalone
    if standalone(plan):
        return {"network_profile", "npm"} if "windows_trial" in plan["artifacts"] else set()
    catalog = load_contracts()
    return {requirement for item in plan["contracts"] for requirement in catalog[item["id"]].inputs}


def archive_keys(plan):
    """Choose data archives only. Results, working directories and run identity never enter cache keys."""
    from input_lock import InputLock
    from npm_inputs import LOCK as npm_lock
    from m4_provider import LOCK as tls_lock
    from installer_deps import LOCK as installer_lock

    locked = InputLock()
    deps = client_inputs(plan)
    keys = {"cosmocc": locked.component("cosmocc")["archive"]["sha256"]}
    if native_qualification(plan) or any(t.startswith("darwin-") for t in plan["targets"]):
        keys["zig"] = locked.component("startup_loaders")["zig"]["sha256"]
    if "network_profile" in deps:
        keys["tls"] = read_json(tls_lock)["sha256"]
        if "evidence_bundle" in plan["artifacts"]:
            installer = read_json(installer_lock)
            keys.update({name: installer[name]["sha256"] for name in ("libarchive", "xz")})
    if "typescript" in deps:
        keys["typescript"] = SDK_CLIENTS["sdk.type_declarations"].PIN["sha256"]
    if "oracle" in deps:
        keys["node"] = identity(ORACLE_LOCK)["sha256"]
    if "npm" in deps:
        keys["npm"] = identity(npm_lock)["sha256"]
    return keys


def acquire(plan, supply):
    """Verify or obtain the signed and digest-locked inputs before running compilers."""
    dependencies = client_inputs(plan)
    full = native_qualification(plan)
    if "network_profile" in dependencies:
        from ci_network import acquire as network_inputs
        from workflow_support import workspace
        network_inputs(Path(workspace(ROOT)["cache_root"]), installer="evidence_bundle" in plan["artifacts"])
    if "typescript" in dependencies:
        types = SDK_CLIENTS["sdk.type_declarations"]
        cache = ROOT / ".cache/typescript-m3"
        if types.acquire(SimpleNamespace(output=supply / "typescript", cache=cache, fetch=True)):
            raise ValueError("Pinned TypeScript compiler unavailable")
        shutil.copy2(cache / types.ARCHIVE, supply / "typescript" / types.ARCHIVE)
    if "oracle" in dependencies:
        cache = ROOT / ".cache/node-oracle/v24.21.0"
        receipt = supply.parent / "oracle" if full else supply / "oracle"
        if oracle_inputs(SimpleNamespace(output=receipt, cache=cache, fetch=True,
                                         targets=plan["targets"] if full else ["linux-x64"])):
            raise ValueError("Signed Node comparison input unavailable")
        if full:
            shutil.copytree(receipt, supply / "oracle")
            receipt = supply / "oracle"
        (receipt / "cache").mkdir()
        signed = read_json(ORACLE_LOCK)["targets"]
        archives = [signed[t]["archive"] for t in (plan["targets"] if full else ("linux-x64",))]
        for name in (*archives, "SHASUMS256.txt", "SHASUMS256.txt.sig"):
            shutil.copy2(cache / name, receipt / "cache" / name)
    if "npm" in dependencies:
        npm = ROOT / ".cache/npm-m3-02"
        subprocess.run([sys.executable, "scripts/npm_inputs.py", "fetch", "--cache", str(npm),
                        "--report", str(supply / "npm-acquisition.json")], check=True)
        import npm_inputs
        (supply / "npm").mkdir()
        for package in npm_inputs.read_lock(npm_inputs.LOCK)["packages"].values():
            for kind in ("registry", "archive"):
                original = package[kind]
                name = original["file"]
                require_identity(shutil.copy2(npm / name, supply / "npm" / name), original)
    if "evidence_bundle" in plan["artifacts"]:
        for name, original in (("npm", "npm-acquisition.json"), ("typescript", "typescript/acquisition.json")):
            destination = supply.parent / name
            destination.mkdir()
            shutil.copyfile(supply / original, destination / "acquisition.json")


def build(plan, supply):
    commit = plan["source"]["commit"]
    from verification_plan import standalone
    if standalone(plan) and "windows_trial" in plan["artifacts"]:
        from ci_network import build_profile
        build_profile(supply, fetch=False, windows_offline=True)
        return
    sdk = supplier(supply, commit)
    from m3_native_matrix import PORTABLE_SUPPLY
    from verification_producer import distribute_loaders
    distribute_loaders(plan, supply)
    handoff = dict(schema=PORTABLE_SUPPLY, input_lock=identity(ROOT / "toolchains/qaplet.lock.json"),
                   loaders=identity(supply / "loaders/helpers.json"),
                   status="pass", source=commit, workspace=str(ROOT), recipe=sdk["sdk_recipe"]["sha256"],
                   sdk=sdk["sdk"]["sha256"], supplier=identity(supply / "sdk/build.json"),
                   archive=require_identity(supply / "sdk/artifacts/qaplet-sdk.zip", sdk["package"]),
                   primary_artifacts=[identity(supply / CLI)], replay={})
    full = native_qualification(plan)
    if full:
        from m3_ci import seal
        # Historical readers bind this original path and the official ARM loader.
        (supply / "startup").mkdir()
        shutil.copyfile(supply / "core/build-info.json", supply / "startup/build-info.json")
        seal(SimpleNamespace(supply=supply, commit=commit))
        handoff = read_json(supply / HANDOFF)
    else:
        write_json(supply / HANDOFF, handoff)
    selected = client_targets(plan)
    if sum(item["id"] in CLIENTS for item in plan["contracts"]) != len(selected):
        raise ValueError("duplicate public consumer")
    dependencies = client_inputs(plan)
    if "endurance" in dependencies:
        subprocess.run([sys.executable, "scripts/sdk_node_endurance.py", "build", "--handoff", supply / HANDOFF,
                        "--supplier", supply / "sdk/build.json", "--archive", supply / "sdk/artifacts/qaplet-sdk.zip",
                        "--output-dir", supply / "endurance"], check=True)
    if "cycle_fixture" in dependencies:
        subprocess.run([sys.executable, "scripts/sdk_m2_cycles.py", "build", "--producer", supply / "sdk/build.json",
                        "--supplied", supply / "sdk/artifacts", "--output-dir", supply / "m2-cycles/artifacts",
                        "--report", supply / "m2-cycles/build.json"], check=True)
    if "network_profile" in dependencies:
        from ci_network import build_profile
        build_profile(supply, qualification="evidence_bundle" in plan["artifacts"], fetch=False,
                      windows_offline="windows_trial" in plan["artifacts"])
    ref = identity(supply / HANDOFF)
    aliases = shared_builds(selected)
    native = sdk["native_toolchain"]
    locked = consume_identity(sdk, {}).component("cosmocc")
    native_evidence.check_package(sdk, supply / "sdk/artifacts")
    native_evidence.recheck(native, Path(native["original_tree"]), locked)

    def compile_client(cid):
        client = CLIENTS[cid]
        options = SimpleNamespace(supply=supply, shared_sdk=sdk, reuse=aliases.get(cid, {}))
        if client.build(options, sdk, ref, handoff) or read_json(supply / recipe(client).receipt)["status"] != "pass":
            raise ValueError("Incomplete build for " + cid)

    with ThreadPoolExecutor(max_workers=3) as workers:
        list(workers.map(compile_client, [cid for cid in selected if cid not in aliases]))
        list(workers.map(compile_client, aliases))
    native_evidence.recheck(native, Path(native["original_tree"]), locked)
    require_identity(supply / "sdk/artifacts/qaplet-sdk.zip", handoff["archive"])


def replay_cases(cid, raw):
    """Check the selected workload or case inventory again at the receipt boundary."""
    from verification_catalog import load_workloads
    driver = REPLAYS[cid]
    work = load_workloads()[raw["workload_id"]]
    if raw["scope"] != driver or raw["status"] != "pass" or raw.get("exit_code", 0):
        return {}
    if driver in ("lifecycle", "mixed", "soak"):
        import m3_groups
        profile = {"feedback_short": "fast", "integration_standard": "integration"}.get(work.id)
        record = raw["workload"]
        if profile:
            m3_groups.development_workload(profile, driver, record)
        else:
            count = {"lifecycle": work.lifecycle_iterations, "mixed": work.mixed_iterations,
                     "soak": work.duration_seconds}[driver]
            scope = "local" if work.execution_mode == "endurance" else "platform"
            if (not count or record["scope"] != scope or record["mode"] != driver or record["count"] != count
                    or driver == "soak" and record["measured_ms"] < count * 1000):
                return {}
        return {driver: "pass"} if raw["result"]["sha256"] else {}
    if cid == "compatibility.host_cycles":
        for key, count in (("lifecycle", work.lifecycle_iterations), ("mixed", work.mixed_iterations)):
            row = raw["cycles"][key]
            if row["requested"] != count or not row["observations"]:
                return {}
        return {key: raw["cycles"][key]["status"] for key in ("lifecycle", "mixed")}
    verified = raw["verified_cases"]
    if driver == "commander":
        from commander_acceptance import selected_cases
        expected = {case.name for case in selected_cases(raw["target"])}
    elif driver == "clack":
        from node_clack import CASES
        # clack_acceptance verifies the explicit Console-only exemption before omitting SIGTERM.
        expected = set(CASES) - ({"sigterm"} if raw["target"] == "win-x64" else set())
        return verified if verified == dict.fromkeys(expected, "pass") else {}
    else:
        from m3_ci import catalog, current_ci_suites, m3_exit_finish
        inventory = catalog()
        from m3_groups import oracle_suites
        groups = raw.get("suite_groups", [])
        if bool(groups) != (work.id == "feedback_short"):
            return {}
        suites = ({suite for group in groups for suite in oracle_suites(group, raw["target"])}
                  if groups else current_ci_suites(raw["target"], inventory, delta=raw["target"] != "linux-x64"))
        expected = {key for key, case in inventory["cases"].items()
                    if raw["target"] in case["applicable"] and case["route"] and case["route"]["suite"] in suites
                    and not case.get("c_route") and not case.get("native_route")}
        differences = set(raw.get("accepted_differences", {}))
        if differences != expected & {m3_exit_finish.UNSETTLED_CASE} or set(raw["oracle_suites"]) != set(suites):
            return {}
        expected -= differences
    return dict.fromkeys(verified, "pass") if len(verified) == len(expected) and set(verified) == expected else {}


def run(args, supply):
    client = DRIVERS.get(args.contract)
    spec = recipe(client) if args.contract in CLIENTS else None
    output = args.report.with_suffix("").resolve()
    output.mkdir(parents=True)
    # This is the original replay driver's native report. The runner owns
    # the separate semantic receipt and binds it to these exact bytes.
    raw = dict(schema="qaplet-m3-ci-lane.v1", formal_m3=False,
               scope=spec.scope if spec else client.SCOPE if client else REPLAYS[args.contract], status="fail",
               target=args.target, workload_id=args.workload, host=host_facts(), ci=ci_facts(), commands=[], invocations=[],
               workspace=str(ROOT))
    try:
        sdk = supplier(supply, args.source_commit)
        handoff = read_json(supply / HANDOFF)
        require_identity(supply / "sdk/build.json", handoff["supplier"])
        require_identity(supply / "sdk/artifacts/qaplet-sdk.zip", handoff["archive"])
        require_identity(supply / CLI, handoff["primary_artifacts"][0])
        if args.target != "win-x64":
            (supply / CLI).chmod((supply / CLI).stat().st_mode | 0o111)
        raw.update(source=args.source_commit, recipe=sdk["sdk_recipe"]["sha256"],
                   sdk=sdk["sdk"]["sha256"], lineage=identity(supply / HANDOFF))
        from verification_runner import _expected_host
        system, arch = _expected_host(args.target)
        options = SimpleNamespace(expected_os=system, expected_arch=arch, runner_label=args.runner_label,
                                  timeout=30, loader_dir=supply / "loaders", loader_manifest=None)
        measured_host(options, raw, output)
        loader = (replay_loader(options, raw, supply) if args.full_native else select_loader(options, raw))
        original = recorded_path(handoff["supplier"]["path"]).parent.parent
        originals = Originals([str(original) + "=" + supply.as_posix()])
        invocation = (output, supply, loader, raw, handoff, originals)
        # Oracle extraction writes executables. Never extract into the sealed supply.
        cache = ROOT / ".cache/node-oracle" / args.target
        full = args.full_native
        if full != bool(handoff.get("official_arm_loader")):
            raise ValueError("Native supply differs from the planned scope")
        names = planned_cases(args.contract, args.target, args.workload, full_native=full) if client else set()
        dependencies = load_contracts()[args.contract].inputs
        if "oracle" in dependencies and (args.target == "linux-x64" or full):
            cache.mkdir(parents=True, exist_ok=True)
            archive = read_json(ORACLE_LOCK)["targets"][args.target]["archive"]
            for name in (archive, "SHASUMS256.txt", "SHASUMS256.txt.sig"):
                source = supply / "oracle/cache" / name
                local = cache / name
                if not local.exists():
                    shutil.copyfile(source, local)
                require_identity(local, identity(source))
        if args.contract in REPLAYS:
            import ci_profiles
            lane = REPLAYS[args.contract]
            if lane == "mixed" and args.workload == "release_endurance":
                lane = "full-mixed"
            profile = {"feedback_short": "fast", "integration_standard": "integration"}.get(args.workload)
            options = SimpleNamespace(lane=lane, target=args.target, runner=args.runner_label, commit=args.source_commit,
                                      development_profile=profile, policy_version=ci_profiles.VERSION,
                                      oracle_cache=cache, oracle_receipt=supply / "oracle/acquisition.json",
                                      npm_cache=supply / "npm", npm_receipt=supply / "npm-acquisition.json")
            group = "endurance" if profile and "endurance" in dependencies else None
            if lane == "oracle":
                if bool(args.suite_group) != bool(profile):
                    raise ValueError("Oracle subset differs from workload")
                options.platform_delta = full and args.target != "linux-x64"
                raw["suite_groups"] = args.suite_group
                group = args.suite_group or None
            run_supplied(options, raw, output, supply, handoff, loader, handoff_name=HANDOFF, group=group)
            if raw["status"] == "pass":
                raw["cases"] = replay_cases(args.contract, raw)
                if not raw["cases"] or set(raw["cases"].values()) != {"pass"}:
                    raise ValueError("missing or failed original replay")
            return int(raw["status"] != "pass")
        if args.contract in SDK_CLIENTS:
            options.oracle_cache, options.oracle_receipt = cache, supply / "oracle/acquisition.json"
            if "typescript" in dependencies:
                options.typescript_receipt = supply / "typescript/acquisition.json"
                options.typescript_archive = supply / "typescript" / client.ARCHIVE
            if "oracle" in dependencies:
                client.run(options, *invocation)
            else:
                client.run(*invocation)
        elif args.contract in {"runtime.execution_limits", "runtime.module_format_failures",
                              "runtime.event_listener_lifecycle", "process.child_host_isolation"}:
            client.run(*invocation, selected=names)
        elif args.contract == "process.warning_diagnostics":
            client.run(*invocation, selected=None if client.WARNING in names else names, oracle_cache=cache,
                       oracle_receipt=supply / "oracle/acquisition.json")
        elif args.contract in {"host.terminal", "host.readline_terminal", "sdk.commander_host"}:
            client.run(SimpleNamespace(oracle_cache=cache, npm_cache=supply / "npm",
                                       oracle_receipt=supply / "oracle/acquisition.json"), *invocation)
        else:
            client.run(*invocation)
        if raw.get("status") == "pass":
            results = replay_statuses(raw, client, full_native=full)
            if set(results) != names or set(results.values()) != {"pass"}:
                raise ValueError("incomplete or nonpassing public replay")
            raw["executables"] = {host: identity(supply / spec.scope / "artifacts" / (host + ".com"))
                                  for host in spec.hosts} if spec else {"cli": identity(supply / CLI)}
    except (BuildError, KeyError, ValueError, TypeError, OSError) as error:
        raw.update(status="fail", reason=str(error))
    finally:
        write_json(args.report, raw)
    return int(raw["status"] != "pass")


def canonical_paths(plan):
    if native_qualification(plan):
        return []
    names = {recipe(CLIENTS[cid]).scope for cid, targets in client_targets(plan).items()
             if targets == {"linux-x64"}}
    names.update(client_inputs(plan) & {"oracle", "npm", "typescript"})
    if "npm" in names:
        names.add("npm-acquisition.json")
    # A single directory upload loses its enclosing directory.
    return sorted(names) if len(names) > 1 else []


def host_tools(plan):
    """Keep the upload selection and row downloads in agreement."""
    targets = plan["targets"]
    signed = native_qualification(plan) and "oracle" in client_inputs(plan)
    archives = read_json(ORACLE_LOCK)["targets"] if signed else {}
    tools = {}
    for target in targets:
        files = []
        if target == "darwin-x64":
            files += ["loaders/ape-x86_64.macho", "loaders-acquisition.json"]
        elif target == "darwin-arm64":
            files += ["loaders/ape-aarch64.macho", "loader-evidence"]
        if signed:
            files.append("oracle/cache/" + archives[target]["archive"])
        if files:
            tools[target] = files
    return tools


def transport_paths(plan, supply):
    """Keep a single producer inventory while transporting host-specific inputs separately."""
    canonical = [(supply / name).as_posix() for name in canonical_paths(plan)]
    tools = {t: [(supply / name).as_posix() for name in paths] for t, paths in host_tools(plan).items()}
    exclude = ["!" + path for paths in tools.values() for path in paths]
    shared = [supply.as_posix() + "/", "!" + (supply / "verification-cache.tar.zst").as_posix()]
    return {**tools, "canonical": canonical, "exclude_tools": exclude,
            "shared": [*shared, *("!" + path for path in canonical), *exclude]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--supply", type=Path, required=True)
    commands = parser.add_subparsers(dest="operation", required=True)
    for operation in ("keys", "acquire", "build"):
        commands.add_parser(operation).add_argument("--plan", type=Path, required=operation == "build")
    consumer = commands.add_parser("run")
    consumer.add_argument("--contract", choices=sorted(DRIVERS.keys() | REPLAYS.keys()), required=True)
    consumer.add_argument("--full-native", action="store_true")
    consumer.add_argument("--suite-group", action="append", default=[])
    consumer.add_argument("--target", required=True)
    consumer.add_argument("--workload", required=True)
    consumer.add_argument("--source-commit", required=True)
    consumer.add_argument("--runner-label", required=True)
    consumer.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.operation != "run":
        if args.plan:
            plan = read_json(args.plan)
        else:
            from verification_plan import build_semantic_plan
            plan = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="qualification"))
        if args.operation == "keys":
            from input_lock import exact_hash
            for name, digest in archive_keys(plan).items():
                exact_hash(digest)
                print(f"{name}=qaplet-{name}-{digest}")
            return 0
        if args.operation == "acquire":
            acquire(plan, args.supply.resolve())
            return 0
        build(plan, args.supply.resolve())
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
                for name, paths in transport_paths(plan, args.supply).items():
                    print(name + "<<END", *paths, "END", sep="\n", file=stream)
        return 0
    return run(args, args.supply.resolve())


if __name__ == "__main__":
    raise SystemExit(main())
