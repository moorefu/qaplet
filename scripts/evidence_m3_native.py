#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay an exact M3 GitHub native selection and explicit evidence supplements offline."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from time import monotonic
from pathlib import Path, PurePosixPath
import os
import re
import subprocess
import tarfile
from types import SimpleNamespace
import zipfile

from build_ape import BuildError
import ci_evidence
from evidence import read_json
from evidence_m3_actual64k import verify_endurance
from evidence_m3_actual64k_differential import INPUTS as DIFFERENTIAL_INPUTS, verify_differential
from evidence_m3_actual64k_platform import CACHES as PLATFORM_CACHES, REPORTS as PLATFORM_REPORTS, verify_platform
from evidence_m3_actual64k_public import verify_public_contracts
from evidence_m3_legacy_continuity import verify_target as verify_legacy_target
from evidence_m3_local_full import verify_local_full
import evidence_m3_local_useful_cli as local_cli
from evidence_m3_m0_continuity import verify_m0_continuity
from evidence_m3_native_provider import ORACLE_LOCK, freeze_source, selected_file, stage_supply, verify_native_provider
from input_lock import InputLock, check_loader_bundle
import m3_application_evidence
import m3_native_matrix as matrix
from m3_native_matrix import require
from m3_signals_cli import verify_staged_oracle_host
import m3_typed_capabilities
import node_oracle
import npm_inputs
import sdk
from workflow_support import EvidencePaths, guard_evidence_outputs, identity, normalized_evidence_path, write_json


ROOT = Path(__file__).resolve().parents[1]
LIMIT = 8 * 1024**3
CI = "out/m3-ci"
RESULTS = f"{CI}/results"
SUPPLY = f"{CI}/supply"
HISTORICAL_M2 = {
    "status": "incomplete", "evidence": "not_evaluated",
    "scope_record": ".scratch/qaplet-m3/validation-44-continuity.md",
    "outstanding": {
        "24": "formal native Cross matrix",
        "25": "formal actual ARM64 64 KiB CI, Cross and Full",
        "26": "formal Full and final acceptance",
        "27": "strict M2 gate and independent final review",
    },
}
RAW_ERRORS = (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, RuntimeError,
              subprocess.TimeoutExpired, BuildError, npm_inputs.InputError, tarfile.TarError, zipfile.BadZipFile)


ACTUAL_64K_CASE_SCOPES = {"public": "actual_64k_public", "platform": "actual_64k_platform",
                          "differential": "actual_64k_differential"}
M0_CONTINUITY_FILES = ("input_manifest", "provider_catalog", "full_archive")


def stage_supplies(provider, output):
    roots = {}
    for artifact in provider["supplies"]:
        role = artifact["name"].rsplit("-", 2)[0]
        roots[role], _ = stage_supply(role, artifact["archive"], output)
    if "m3-ubuntu-c-supply" in roots:
        merge_c_supply(output)
    return roots


def merge_c_supply(output):
    supply = output / "m3-ubuntu-supply"
    occupied = {child.name.casefold() for child in supply.iterdir()}
    lanes = list((output / "m3-ubuntu-c-supply").iterdir())
    for lane in lanes:
        name = lane.name.casefold()
        require(lane.is_dir() and name not in occupied and
                lane.resolve().is_relative_to(output) and (supply / lane.name).resolve().is_relative_to(output),
                "Ubuntu C supply overlaps the original Ubuntu supply: " + lane.name)
        occupied.add(name)
    for lane in lanes:
        lane.rename(supply / lane.name)


def reported_path(prefix, suffix):
    return f"{prefix}/{suffix}"


def workspace(path):
    path = normalized_evidence_path(path)
    suffix = f"/{SUPPLY}/lineage.json"
    require(path.endswith(suffix), "Workload lineage is outside the native runner workspace")
    prefix = path.removesuffix(suffix)
    require(re.fullmatch(r"(?:[A-Za-z]:)?/[^/]+(?:/[^/]+)*", prefix) and
            all(part != "." for part in prefix.split("/")), "Invalid native runner workspace")
    return prefix


class StagedOriginals(matrix.Originals):
    """Resolve recorded paths using only the selected source and archive mounts."""

    def __init__(self, staged, source):
        super().__init__([], product_checkout=source)
        self.maps = sorted(staged.items(), key=lambda pair: len(pair[0]), reverse=True)

    def path(self, original):
        normalized = normalized_evidence_path(str(original))
        require(all(part != "." for part in normalized.split("/")), "Original path alias: " + normalized)
        for source, destination in self.maps:
            if normalized == source or normalized.startswith(source + "/"):
                root = Path(destination)
                candidate = root / normalized[len(source):].lstrip("/")
                path = candidate.resolve(strict=True)
                require(path.parts == candidate.absolute().parts and
                        (path == root or path.is_relative_to(root)), "Original path alias: " + normalized)
                return path
        raise ValueError("Original path is outside selected evidence: " + normalized)


def bind_oracle_lock(roots, source, upload_declared):
    frozen = selected_file(str(source / ORACLE_LOCK), source)
    archived = roots["m3-oracle-inputs"] / ORACLE_LOCK
    if archived.exists():
        lock = selected_file(str(archived), archived.parent)
        require(matrix.same(identity(lock), identity(frozen)), "The uploaded Oracle lock differs from exact Git")
    else:
        # Workflows before the separate lock upload retain the same pinned bytes
        # in Git and still bind them through the original signed acquisition.
        require(not upload_declared, "The provider archive is missing uploaded Oracle lock")
        lock = frozen
    acquired = read_json(roots["m3-oracle-inputs"] / CI / "oracle/acquisition.json")
    require(matrix.same(identity(lock), acquired["lock"]), "The Oracle lock differs from the signed acquisition")
    # Several existing semantic readers enforce their pinned Oracle profile.
    require(matrix.same(identity(frozen), identity(node_oracle.LOCK)),
            "The frozen Node Oracle lock is unsupported by this semantic reader")
    return lock


def mounts(roots, source, producer, oracle_lock, native=None, native_workspace=None,
           compiler=None, compiler_original=None):
    oracle_cache = ".cache/node-oracle/" + read_json(oracle_lock)["version"]
    prefixes = {producer} if native_workspace is None else {producer, native_workspace}
    staged = {}
    for prefix in prefixes:
        staged[prefix] = source
        staged[reported_path(prefix, ORACLE_LOCK)] = oracle_lock
        staged[reported_path(prefix, SUPPLY)] = roots["m3-ubuntu-supply"]
        for role, paths in (
            ("m3-oracle-inputs", (f"{CI}/oracle", oracle_cache)),
            ("m3-npm-inputs", (f"{CI}/npm", ".cache/npm-m3-02")),
            ("m3-typescript-inputs", (f"{CI}/typescript", ".cache/typescript-m3")),
        ):
            if role in roots:
                for path in paths:
                    staged[reported_path(prefix, path)] = roots[role] / path
    if native is not None:
        staged[reported_path(native_workspace, RESULTS)] = native / RESULTS
        staged[reported_path(native_workspace, oracle_cache + "/executables")] = (
            native / (oracle_cache + "/executables"))
    if compiler is not None:
        staged[normalized_evidence_path(compiler_original)] = compiler
    return StagedOriginals(staged, source)


def reference(originals, path):
    return {**identity(originals.path(path)), "path": path}


def original_at(originals, record, expected):
    path = originals.path(expected)
    require(originals.file(record) == path, "Supply path differs from its selected provider original: " + expected)
    return path


def require_provider_run(report, provider, subject):
    ci = report["ci"]
    require((ci["commit"], ci["run_id"], ci["run_attempt"]) ==
            (provider["source_commit"], str(provider["run_id"]), str(provider["attempt"])),
            subject + " came from another provider run or attempt")


def supply_selection(args, provider, roots, source, oracle_lock):
    lineage_path = roots["m3-ubuntu-supply"] / "lineage.json"
    handoff = read_json(lineage_path)
    prefix = handoff["workspace"]
    require(workspace(reported_path(prefix, f"{SUPPLY}/lineage.json")) == prefix,
            "Invalid workspace in Ubuntu lineage")
    require((handoff["schema"], handoff["status"], handoff["source"]) ==
            (matrix.CI_SUPPLY, "pass", args.source_commit), "Ubuntu lineage differs from the selected source")
    compiler = selected_file(str(args.toolchain_archive), Path.cwd()) if args.toolchain_archive else None
    originals = mounts(roots, source, prefix, oracle_lock,
                       compiler=compiler, compiler_original=handoff["provider_zip"]["path"])
    producer_path = original_at(originals, handoff["supplier"], reported_path(prefix, f"{SUPPLY}/sdk/build.json"))
    producer = read_json(producer_path)
    recipe = producer["sdk_recipe"]
    require((producer["report_kind"], producer["scope"], producer["status"], producer["host"]["os"]) ==
            ("qaplet-sdk", "build", "pass", "Linux") and producer["controlled_probe"] is False and
            recipe["working_tree_dirty"] is False and recipe["git_commit"] == args.source_commit and
            recipe["sha256"] == handoff["recipe"] == producer["sdk"]["recipe_id"] and
            producer["sdk"]["sha256"] == handoff["sdk"], "Ubuntu SDK recipe or SDK identity differs")
    require_provider_run(producer, provider["provider"], "Ubuntu SDK")
    files = recipe["files"]
    names = [row["path"] for row in files]
    require(names and len(names) == len(set(names)), "Ubuntu SDK recipe must list unique source files")
    for row in files:
        row_path = row["path"]
        relative = PurePosixPath(row_path)
        require(not relative.is_absolute() and ".." not in relative.parts and
                not any(char in row_path for char in ("\\", ":", "\x00")) and
                relative.as_posix() == row_path and matrix.same(identity(source / relative), row),
                "Ubuntu SDK recipe member differs from exact Git source: " + row["path"])
    lock_path = original_at(originals, handoff["input_lock"], reported_path(prefix, "toolchains/qaplet.lock.json"))
    locked = InputLock(lock_path)
    require(locked.identity() == producer["input_lock"], "Ubuntu SDK toolchain identity differs from exact Git lock")
    require(compiler is not None, "Select the original locked toolchain archive with --toolchain-archive")
    toolchain = identity(compiler)
    require(matrix.same(toolchain, handoff["provider_zip"]) and matrix.same(toolchain, producer["toolchain"]["archive"])
            and matrix.same(toolchain, locked.component("cosmocc")["archive"]),
            "Original toolchain ZIP differs from the locked Ubuntu supplier archive")
    package = original_at(originals, handoff["archive"], reported_path(prefix, f"{SUPPLY}/sdk/artifacts/qaplet-sdk.zip"))
    cli, = handoff["primary_artifacts"]
    binary = original_at(originals, cli, reported_path(prefix, f"{SUPPLY}/sdk/artifacts/qaplet.com"))
    artifact, = [item for item in producer["artifacts"] if item["name"] == "qaplet"]
    require(artifact["audit"]["status"] == "pass" and matrix.same(cli, artifact),
            "The Ubuntu CLI differs from the audited APE")
    sdk.check_package(producer, package.parent)
    for key, path in (("bootstrap", "startup/build-info.json"), ("loaders", "loaders/helpers.json"),
                      ("official_arm_loader", "official-arm64/ape-aarch64.elf")):
        original_at(originals, handoff[key], reported_path(prefix, f"{SUPPLY}/{path}"))
    loaders = originals.read(handoff["loaders"])
    require_provider_run(loaders, provider["provider"], "Ubuntu loader bundle")
    require((loaders["report_kind"], loaders["operation"], loaders["status"], loaders["host"]["os"]) ==
            ("ape-loaders", "build", "pass", "Linux") and loaders["input_lock"] == locked.identity(),
            "Ubuntu loader bundle does not bind the locked toolchain")
    check_loader_bundle(loaders, locked, producer["portable_helpers"]["loader"])
    for loader in loaders["helpers"]:
        original_at(originals, loader, reported_path(prefix, f"{SUPPLY}/loaders/{loader['file']}"))
    selection = {"schema": "qaplet-m3-native-selection.v1",
                 "handoff": reference(originals, reported_path(prefix, f"{SUPPLY}/lineage.json")),
                 "endurance_producer": reference(originals, reported_path(prefix, f"{SUPPLY}/endurance/report.json")),
                 "oracle_acquisition": reference(originals, reported_path(prefix, f"{CI}/oracle/acquisition.json")),
                 "npm_acquisition": reference(originals, reported_path(prefix, f"{CI}/npm/acquisition.json"))}
    acquired, lock, _, _, _ = m3_application_evidence.read_inputs(originals, selection, handoff, producer)
    require_provider_run(acquired, provider["provider"], "Signed Node acquisition")
    original_at(originals, acquired["lock"], reported_path(prefix, ORACLE_LOCK))
    for target in matrix.TARGETS:
        archive = matrix.verify_signed_acquisition(originals, selection["oracle_acquisition"],
                                                   {"lock": acquired["lock"], "acquisition": acquired},
                                                   lock, target, historical=False)
        originals.file(archive)
    if "m3-typescript-inputs" in roots:
        selection["typescript_acquisition"] = reference(originals, reported_path(prefix, f"{CI}/typescript/acquisition.json"))
        selection["typescript_archive"] = reference(
            originals, reported_path(prefix, ".cache/typescript-m3/" + m3_typed_capabilities.ARCHIVE))
        m3_typed_capabilities.selected_compiler(originals, selection["typescript_acquisition"],
                                               selection["typescript_archive"], producer)
    return selection, handoff, compiler, {"recipe": handoff["recipe"], "sdk": handoff["sdk"],
                                         "archive": identity(package), "ape": identity(binary),
                                         "toolchain_archive": toolchain, "input_lock": identity(lock_path)}


def workload_selection(originals, prefix, path, mode, target, provider, handoff):
    directory = reported_path(prefix, path)
    lane = read_json(originals.path(directory + "/lane.json"))
    require((lane["schema"], lane["scope"], lane["target"], lane["status"])
            == ("qaplet-m3-ci-lane.v1", mode, target, "pass")
            and lane["formal_m3"] is False and type(lane["exit_code"]) is int and lane["exit_code"] == 0,
            f"Contradictory native workload lane: {mode}")
    require_provider_run(lane, provider, f"Native {mode} workload lane")
    original_at(originals, lane["lineage"], reported_path(prefix, f"{SUPPLY}/lineage.json"))
    subjects = ("source", "recipe", "sdk")
    require(all(lane[key] == handoff[key] for key in subjects), "Native workload lane differs from Ubuntu lineage")
    invocations = lane["invocations"]
    require(len(invocations) == 2 and
            all(type(item["exit_code"]) is int and item["exit_code"] == 0 for item in invocations),
            "Native workload execution or readback failed")

    verified = read_json(original_at(originals, lane["result"], directory + "/verified.json"))
    observed = original_at(originals, verified["run"], directory + "/run/report.json")
    raw = read_json(observed)
    if matrix.TARGETS[target][0] == "Darwin":
        verify_staged_oracle_host({"host": raw["host"]}, lane["host"], target)
    else:
        facts = ("os", "cpu", "execution_arch", "execution_mode", "kernel", "page_size")
        require(all(lane["host"][key] == raw["host"][key] for key in facts),
                "Native workload lane and raw report differ on the measured host")
    require((verified["scope"], verified["mode"], verified["status"]) == ("platform", mode, "pass")
            and type(verified["count"]) is int and verified["count"] == raw["requested"]
            and verified["host"] == raw["host"]
            and verified["producer"] == raw["producer"]
            and all(verified[key] == lane[key] for key in subjects),
            "Native workload readback contradicts the lane or raw observations")
    return {**identity(observed), "path": directory + "/run/report.json"}


def target_selection(originals, native, prefix, target, provider, handoff):
    selected = {"workloads": {}}
    for mode in matrix.WORKLOADS:
        directory = f"{RESULTS}/{mode}"
        if any((native / directory / name).is_file() for name in ("lane.json", "run/report.json")):
            selected["workloads"][mode] = workload_selection(
                originals, prefix, directory, mode, target, provider, handoff)
    index = f"{RESULTS}/oracle/oracle/index.json"
    if (native / index).is_file():
        selected["oracle"] = reference(originals, reported_path(prefix, index))
    keys = [name for name, _ in matrix.NATIVE_PUBLIC_CASES] + [*m3_application_evidence.LANES, "relocated"]
    for name in keys:
        path = f"{RESULTS}/{name.replace('_', '-')}/lane.json"
        if (native / path).is_file():
            selected[name] = reference(originals, reported_path(prefix, path))
    return selected


def invalid_case(outcome):
    if outcome.get("status") == "invalid":
        return True
    return any(invalid_case(value) for value in outcome.values() if isinstance(value, dict))


def replay_target(args, output, roots, source, oracle_lock, supply, handoff, compiler, target, partitions, provider):
    partition_path = output / f"{target}-partitions.json"
    write_json(partition_path, partitions, exclusive=True)
    native = output / target
    stage = ci_evidence.stage_m3_native(SimpleNamespace(
        repo=args.repo, output_dir=native, manifest=partition_path, operation="stage-m3-native",
        max_unpacked_bytes=LIMIT,
    ))
    def lane_originals(scope):
        # The recorded runner path locates preserved originals. The semantic
        # readers independently verify the host, supply and actual commands.
        lane = read_json(native / RESULTS / scope / "lane.json")
        prefix = workspace(lane["lineage"]["path"])
        originals = mounts(roots, source, handoff["workspace"], oracle_lock, native, prefix,
                           compiler, handoff["provider_zip"]["path"])
        return prefix, originals

    try:
        prefix, originals = lane_originals("lifecycle")
        native_result = replay_target_matrix(output, supply, handoff, target, provider, native, prefix, originals)
    except RAW_ERRORS as error:
        native_result = {"target": target, "status": "invalid", "reason": str(error)}

    try:
        prefix, originals = lane_originals("legacy")
        continuity = verify_legacy_target(originals, prefix, target, provider, handoff)
    except RAW_ERRORS as error:
        continuity = {"status": "invalid", "reason": str(error)}
    return {**native_result, "staging": stage, "legacy_continuity": continuity}


def replay_target_matrix(output, supply, handoff, target, provider, native, prefix, originals):
    selection = output / f"{target}-selection.json"
    report = output / f"{target}-replay.json"
    selected = target_selection(originals, native, prefix, target, provider, handoff)
    write_json(selection, {**supply, "native": {target: selected}}, exclusive=True)
    matrix.evaluate(SimpleNamespace(selection=selection, report=report, endurance_driver=None), originals=originals)
    replay = read_json(report)
    row, = [row for row in replay["native"] if row["target"] == target]
    errors = {key: item.get("error", item.get("reason")) for key, item in row.items()
              if isinstance(item, dict) and ("error" in item or item.get("status") == "invalid")}
    errors.update({mode: item["reason"] for mode, item in row["workloads"].items()
                   if item["status"] == "invalid"})
    unsettled = matrix.m3_exit_finish.UNSETTLED_CASE
    oracle = row.get("oracle", {})
    cases = row["cases"]
    difference = oracle.get("expected_differences", {}).get(unsettled)
    accepted = cases.get("accepted_differences", {})
    if accepted or difference is not None:
        acceptance = matrix.m3_exit_finish.unsettled_acceptance(target, difference)
        require(acceptance and unsettled not in cases["pass"] and unsettled not in cases["not_run"],
                "The unsettled diagnostic must retain mismatched parity and failed execution")
        if accepted:
            require(accepted == {unsettled: acceptance} and oracle.get("unsettled_acceptance_policy")
                    and unsettled not in cases["nonpassing"],
                    "The unsettled acceptance must agree with the registered raw difference")
        else:
            require(cases["nonpassing"].get(unsettled) == {unsettled: difference},
                    "The historical unsettled observation must remain nonpassing")
    invalid = [case for case, outcome in row["cases"]["nonpassing"].items() if invalid_case(outcome)]
    if invalid:
        errors["invalid_cases"] = invalid
    if replay.get("error"):
        errors["supply"] = replay["error"]
    if row.get("oracle_error") or row.get("oracle", {}).get("errors"):
        errors["oracle"] = row.get("oracle_error") or row["oracle"]["errors"]
    return {"target": target, "status": row["status"], "replay_errors": errors,
            "selection": identity(selection), "replay": identity(report), "row": row,
            "path_mappings": [{"source": name, "root": str(path)} for name, path in originals.maps]}


def supplement_manifest(path, fields, *, subset=False):
    path = selected_file(str(path), Path.cwd())
    value = read_json(path)
    require(isinstance(value, dict) and type(value.get("schema_version")) is int and value["schema_version"] == 1,
            "Invalid M3 supplement selection: " + str(path))
    selected = value.keys() - {"schema_version"}
    require((selected and selected <= fields) if subset else selected == fields,
            "Invalid M3 supplement selection fields: " + str(path))
    return value, path.parent


def guard_case_and_continuity_inputs(args, output):
    # The evidence readers diagnose malformed selections after supply validation.
    # At preflight, follow only the local paths that those readers can consume.
    files, roots = [], []

    def path_at(value, base):
        if isinstance(value, dict):
            value = value.get("path")
        if not isinstance(value, str) or not value or value.replace("\\", "/").startswith("//"):
            return None
        try:
            raw = Path(normalized_evidence_path(value))
            return (base / raw).resolve() if not raw.drive or raw.is_absolute() else None
        except (OSError, ValueError, RuntimeError):
            return None

    def document(path):
        if path is not None:
            try:
                value = read_json(selected_file(str(path), Path.cwd()))
                if isinstance(value, dict):
                    return value
            except RAW_ERRORS:
                pass
        return {}

    cases_path = args.actual_64k_cases_manifest
    for group, selection in document(cases_path).items():
        if group not in ACTUAL_64K_CASE_SCOPES or not isinstance(selection, dict):
            continue
        base = cases_path.absolute().parent
        lanes = selection.get("lanes")
        for pair in lanes.values() if isinstance(lanes, dict) else ():
            if not isinstance(pair, dict):
                continue
            for name in ("manifest", "guest_report"):
                if path := path_at(pair.get(name), base):
                    roots.append(path.parent)
            # Guest transport also resolves these original files outside the lane tree.
            guest_path = pair.get("guest_report")
            if isinstance(guest_path, dict) and isinstance(guest_path.get("path"), str):
                guest = document(base / guest_path["path"])
                qemu = guest.get("qemu")
                inputs = guest.get("inputs")
                external = list(inputs) if isinstance(inputs, list) else []
                if isinstance(qemu, dict):
                    external.extend(qemu.get(name) for name in ("rootfs", "kernel", "config", "compressed_kernel", "executable"))
                for ref in external:
                    if path := path_at(ref, base):
                        files.append(path)
        inputs = selection.get("inputs")
        if isinstance(inputs, dict) and group != "public":
            receipts = PLATFORM_REPORTS if group == "platform" else ("oracle_libraries",)
            caches = PLATFORM_CACHES if group == "platform" else DIFFERENTIAL_INPUTS - set(receipts)
            files.extend(path for name in receipts if (path := path_at(inputs.get(name), base)))
            roots.extend(path for name in caches if (path := path_at(inputs.get(name), base)))

    continuity_path = args.m0_continuity_manifest
    m0 = document(continuity_path)
    if m0:
        base = continuity_path.absolute().parent
        files.extend(path for name in M0_CONTINUITY_FILES if (path := path_at(m0.get(name), base)))
        if manifest := path_at(m0.get("input_manifest"), base):
            transports = document(manifest).get("transports")
            for row in transports if isinstance(transports, list) else ():
                if not isinstance(row, dict):
                    continue
                if path := path_at(row.get("archive"), manifest.parent):
                    files.append(path)
                if path := path_at(row.get("root"), manifest.parent):
                    roots.append(path)

    selections = [cases_path, continuity_path]
    all_paths = [*files, *roots, *(path for value in selections
                                  if value is not None and (path := path_at(str(value), Path.cwd())))]
    require(not any(path.is_relative_to(output) or output.is_relative_to(path) for path in all_paths),
            "Output may not overlap selected immutable inputs or provider transport bytes")
    guard_evidence_outputs([output], [], roots=roots, files=all_paths)


def guard_replay_output(args, output):
    files, roots = [], []
    for manifest, fields in ((args.local_full_manifest, {"runs", "path_mappings"}),
                             (args.actual_64k_manifest, {"lanes"})):
        if manifest is None:
            continue
        manifest = selected_file(str(manifest), Path.cwd(), allow_missing=True)
        files.append(manifest)
        if not manifest.is_file():
            continue
        selection, base = supplement_manifest(manifest, fields)
        paths = EvidencePaths(selection, base)
        if "runs" in fields:
            require(isinstance(selection["path_mappings"], list) and isinstance(selection["runs"], list),
                    "Expected lists of local Full runs and path mappings")
            for reference in selection["runs"]:
                run = paths.resolve(reference["path"])
                files.append(run)
                roots.append(run.parent)
                if not run.is_file():
                    continue
                receipt = read_json(run)
                for raw in receipt.get("raw", {}).values():
                    if raw is not None:
                        path = paths.resolve(raw["path"])
                        files.append(path)
                        roots.append(path.parent)
                for key in ("input", "driver_snapshot"):
                    if reference := receipt.get(key):
                        files.append(paths.resolve(reference["path"]))
        else:
            require(isinstance(selection["lanes"], dict), "Expected a mapping of actual 64 KiB supplement lanes")
            for pair in selection["lanes"].values():
                if not isinstance(pair, dict):
                    continue
                for key in ("manifest", "guest_report"):
                    reference = pair.get(key)
                    if not isinstance(reference, dict) or not isinstance(reference.get("path"), str):
                        continue
                    path = paths.local(reference["path"])
                    files.append(path)
                    roots.append(path.parent)
    guard_evidence_outputs(
        [output], [args.manifest, args.local_full_manifest, args.actual_64k_manifest],
        roots=roots, files=[args.toolchain_archive, *files],
    )
    guard_case_and_continuity_inputs(args, output)
    local_cli.guard_outputs(args.local_useful_cli_manifest, output)


def replay_local_full(args, report, source, supply_root, supply, handoff):
    if args.local_full_manifest is not None:
        try:
            selection, base = supplement_manifest(args.local_full_manifest, {"runs", "path_mappings"})
            require(isinstance(selection["path_mappings"], list), "Expected a list of local Full path mappings")
            paths = EvidencePaths(selection, base)
            report["linux_windows_full"] = verify_local_full(
                selection["runs"], paths.resolve, handoff=handoff,
                lineage={**supply["handoff"], "path": str(supply_root / "lineage.json")},
                endurance_producer={**supply["endurance_producer"], "path": str(supply_root / "endurance/report.json")},
                endurance_driver=identity(source / "scripts/sdk_node_endurance.py"),
            )
        except RAW_ERRORS as error:
            report["linux_windows_full"] = {"status": "invalid", "reason": str(error)}


def replay_case_and_continuity_supplements(args, report, source, roots, supply, handoff, provider, compiler):
    inputs = dict(supply_root=roots["m3-ubuntu-supply"], product_source=source, supply_refs=supply,
                  handoff=handoff, provider=provider["provider"], toolchain_archive=compiler)
    selected_reports = {}
    if args.actual_64k_manifest is not None:
        scope = "actual_64k_endurance"
        try:
            selection, base = supplement_manifest(args.actual_64k_manifest, {"lanes"})
            originals = selected_reports.setdefault(scope, {})
            report[scope] = verify_endurance(selection["lanes"], base, selected_reports=originals, **inputs)
        except RAW_ERRORS as error:
            report[scope] = {"status": "invalid", "reason": str(error)}

    cases_path = getattr(args, "actual_64k_cases_manifest", None)
    if cases_path is not None:
        try:
            selection, base = supplement_manifest(cases_path, ACTUAL_64K_CASE_SCOPES.keys(), subset=True)
        except RAW_ERRORS as error:
            for scope in ACTUAL_64K_CASE_SCOPES.values():
                report[scope] = {"status": "invalid", "reason": str(error)}
        else:
            for name, verify in (("public", verify_public_contracts), ("platform", verify_platform),
                                 ("differential", verify_differential)):
                if name not in selection:
                    continue
                scope = ACTUAL_64K_CASE_SCOPES[name]
                originals = selected_reports.setdefault(scope, {})
                try:
                    group = selection[name]
                    if name == "public":
                        require(isinstance(group, dict) and set(group) == {"lanes"}, "Select public 64 KiB lanes explicitly")
                        result = verify(group["lanes"], base, selected_reports=originals, **inputs)
                    else:
                        result = verify(group, base, oracle_root=roots["m3-oracle-inputs"], selected_reports=originals, **inputs)
                    require(result["status"] == "pass", "Actual 64 KiB readback did not pass: " + name)
                    report[scope] = result
                except RAW_ERRORS as error:
                    report[scope] = {"status": "invalid", "reason": str(error)}
    by_id = {}
    for scope, originals in selected_reports.items():
        for report_id, references in originals.items():
            by_id.setdefault(report_id, {})[scope] = references
    for report_id, scopes in by_id.items():
        if len(set().union(*scopes.values())) > 1:
            for scope in scopes:
                report[scope] = {"status": "invalid", "reason": "Conflicting actual 64 KiB report identity: " + report_id}

    continuity_path = getattr(args, "m0_continuity_manifest", None)
    if continuity_path is not None:
        try:
            selection, base = supplement_manifest(continuity_path, set(M0_CONTINUITY_FILES))
            files = [selected_file(selection[name], base) for name in M0_CONTINUITY_FILES]
            result = verify_m0_continuity(*files, provider, product_source=source)
            require(result["status"] == "pass", "M0 Full Core continuity readback did not pass")
            report["m0_full_continuity"] = result
        except RAW_ERRORS as error:
            report["m0_full_continuity"] = {"status": "invalid", "reason": str(error)}


def replay_local_useful_cli(args, selection, roots, source, oracle_lock, supply, handoff):
    targets, supplemental, mappings = selection
    provider_originals = mounts(roots, source, handoff["workspace"], oracle_lock)
    producer = provider_originals.read(handoff["supplier"])
    inputs = m3_application_evidence.read_inputs(provider_originals, supply, handoff, producer)
    signers = local_cli.verify_signature(provider_originals, inputs[0], args.gpgv)
    maps = dict(mappings)
    maps.update(provider_originals.maps)
    rows = {target: local_cli.replay_target(StagedOriginals(maps, source), targets[target], target, source,
                                            supply, handoff, inputs)
            for target in local_cli.TARGETS}
    observations = {name: local_cli.read_supplement(StagedOriginals(maps, source), reference, name, handoff, supply, inputs)
                    for name, reference in supplemental.items()}
    return {"status": "pass", "scope": "original-npm-application-cli", "source": handoff["source"],
            "recipe": handoff["recipe"], "sdk": handoff["sdk"], "oracle_signers": signers,
            "reader": identity(local_cli.__file__),
            "npm_packages": {row["name"]: {"version": row["version"], "archive_sha256": row["archive_sha256"]}
                             for row in inputs[4]["packages"]},
            "targets": rows, "file_error_observations": observations}


def read_target(job):
    target = job[-3]
    started = monotonic()
    try:
        row = replay_target(*job)
        legacy = row.pop("legacy_continuity")
    except RAW_ERRORS as error:
        legacy = {"status": "invalid", "reason": str(error)}
        row = {"target": target, **legacy}
    return target, row, legacy, monotonic() - started


def read_targets(jobs, workers):
    # The supplier and source are read-only. Each worker writes only its
    # target-named partition, staging, selection and verdict in a fresh root.
    if workers == 1:
        return list(map(read_target, jobs))
    if workers != 2:
        raise ValueError("Native replay supports one or two workers")
    with ProcessPoolExecutor(max_workers=2) as pool:
        return list(pool.map(read_target, jobs))


def evaluate(args, output, report):
    local_path = getattr(args, "local_useful_cli_manifest", None)
    local_only = getattr(args, "local_useful_cli_only", False)
    if local_only:
        report["native_evidence"]["status"] = "not_evaluated"
        report["native_acceptance"]["status"] = "not_evaluated"
    local_selection = None
    if local_path is not None:
        try:
            local_selection = local_cli.selection(local_path)
        except RAW_ERRORS as error:
            report["local_useful_cli"] = {"status": "invalid", "reason": str(error)}
            if local_only:
                return
    timings = report["timings_seconds"] = {}
    started = monotonic()
    if local_only:
        provider = verify_native_provider(args.manifest, args.repo, args.source_commit, local_useful_cli_only=True)
    else:
        provider = verify_native_provider(args.manifest, args.repo, args.source_commit)
    timings["verify_native_provider"] = monotonic() - started
    report["provider"] = provider
    started = monotonic()
    roots = stage_supplies(provider, output)
    timings["stage_supplies"] = monotonic() - started
    started = monotonic()
    source = freeze_source(args.repo, args.source_commit, output)
    timings["freeze_source"] = monotonic() - started
    started = monotonic()
    oracle_lock = bind_oracle_lock(roots, source, provider["workflow"]["oracle_lock_uploaded"])
    supply, handoff, compiler, product = supply_selection(args, provider, roots, source, oracle_lock)
    report["product"] = {"source": args.source_commit, "source_archive": identity(output / "product-source.zip"),
                         "shared_selection": supply, "oracle_lock": identity(oracle_lock), **product}
    if local_selection is not None:
        try:
            report["local_useful_cli"] = replay_local_useful_cli(
                args, local_selection, roots, source, oracle_lock, supply, handoff,
            )
        except RAW_ERRORS as error:
            report["local_useful_cli"] = {"status": "invalid", "reason": str(error)}
    if local_only:
        if report["local_useful_cli"]["status"] == "pass":
            report["status"] = "pass"
        return
    timings["select_supply"] = monotonic() - started
    started = monotonic()
    replay_local_full(args, report, source, roots["m3-ubuntu-supply"], supply, handoff)
    replay_case_and_continuity_supplements(args, report, source, roots, supply, handoff, provider, compiler)
    rows = report["native_evidence"]["targets"]
    continuity = []
    timings["supplements"] = monotonic() - started
    jobs = [(args, output, roots, source, oracle_lock, supply, handoff, compiler,
             target, partitions, provider["provider"]) for target, partitions in provider["native"].items()]
    started = monotonic()
    workers = getattr(args, "replay_workers", 1)
    report["replay_workers"] = workers
    for target, row, legacy, elapsed in read_targets(jobs, workers):
        timings["replay_target/" + target] = elapsed
        rows.append(row)
        continuity.append({"target": target, **legacy})
    timings["targets_wall"] = monotonic() - started
    continuity_pass = bool(continuity) and all(row["status"] == "pass" for row in continuity)
    report["legacy_continuity"] = {"status": "pass" if continuity_pass else "invalid",
                                   "source": args.source_commit, "targets": continuity}
    invalid = any(row["status"] == "invalid" or row["replay_errors"] for row in rows)
    report["native_evidence"]["status"] = "invalid" if invalid else "replayed"
    if rows and not invalid and all(row["status"] == "pass" for row in rows):
        report["native_acceptance"]["status"] = "pass"
        if continuity_pass and all(path is None or report[scope]["status"] == "pass" for path, scope in (
            (args.local_full_manifest, "linux_windows_full"),
            (args.actual_64k_manifest, "actual_64k_endurance"),
        )) and all(report.get(scope, {}).get("status", "not_evaluated") in ("pass", "not_evaluated")
                   for scope in (*ACTUAL_64K_CASE_SCOPES.values(), "m0_full_continuity", "local_useful_cli")):
            report["status"] = "pass"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay-workers", type=int, choices=(1, 2), default=1)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--toolchain-archive", type=Path)
    parser.add_argument("--local-full-manifest", type=Path, help="Explicit four-run Linux and Windows Full selection")
    parser.add_argument("--actual-64k-manifest", type=Path, help="Explicit two-lane actual ARM64 64 KiB selection")
    parser.add_argument("--actual-64k-cases-manifest", type=Path,
                        help="Explicit actual ARM64 64 KiB public, platform, and/or differential selection")
    parser.add_argument("--m0-continuity-manifest", type=Path, help="Explicit same-source M0 Full Core originals")
    parser.add_argument("--local-useful-cli-manifest", type=Path,
                        help="Explicit local Linux and Windows Commander and Clack originals")
    parser.add_argument("--local-useful-cli-only", action="store_true",
                        help="Verify only Ubuntu application supplies and the selected local CLI observations")
    parser.add_argument("--gpgv", type=Path, help="Installed executable for independent Node signature verification")
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    if args.local_useful_cli_only and (args.local_useful_cli_manifest is None or any((
        args.local_full_manifest, args.actual_64k_manifest, args.actual_64k_cases_manifest, args.m0_continuity_manifest,
    ))):
        parser.error("--local-useful-cli-only requires --local-useful-cli-manifest as the only supplement")
    if args.gpgv is not None and args.local_useful_cli_manifest is None:
        parser.error("--gpgv requires --local-useful-cli-manifest")
    report = {"schema": "qaplet-m3-strict-native-evidence.v1", "status": "incomplete",
              "native_evidence": {"status": "invalid", "targets": []}, "native_acceptance": {"status": "incomplete"},
              "linux_windows_full": {"status": "not_evaluated"}, "actual_64k_endurance": {"status": "not_evaluated"},
              "local_useful_cli": ({"status": "not_evaluated"} if args.local_useful_cli_manifest is None else
                                   {"status": "invalid", "reason": "Selected Ubuntu supply was not verified"}),
              "formal_m3": {"status": "incomplete"},
              "historical_m2": HISTORICAL_M2, "release_ready": False,
              "legacy_continuity": {"status": "not_evaluated"},
              "reader": identity(__file__),
              **{scope: {"status": "not_evaluated"}
                 for scope in (*ACTUAL_64K_CASE_SCOPES.values(), "m0_full_continuity")}}
    try:
        checkout = Path(ci_evidence.workspace(args.repo)["checkout"])
        output = args.output_dir.resolve()
        out = (checkout / "out").resolve()
        require(output.parts == args.output_dir.absolute().parts and output.is_relative_to(out) and output != out and
                out.parts == (checkout / "out").parts, "Native replay output must be a new directory below checkout out/")
        guard_replay_output(args, output)
        output.mkdir(parents=True, exist_ok=False)
    except RAW_ERRORS as error:
        parser.exit(1, str(error) + "\n")
    try:
        evaluate(args, output, report)
    except RAW_ERRORS as error:
        scope = "local_useful_cli" if args.local_useful_cli_only else "native_evidence"
        report[scope]["reason"] = str(error)
    path = output / "native-evidence.json"
    write_json(path, report, exclusive=True)
    print(f"{report['status']}: {path}")
    return int(report["status"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
