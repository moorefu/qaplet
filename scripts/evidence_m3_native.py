#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay an exact five-target M3 GitHub native selection offline."""

import argparse
from pathlib import Path, PurePosixPath
import os
import re
import subprocess
import tarfile
from types import SimpleNamespace
import zipfile

from build_ape import BuildError
import ci_evidence
import commander_acceptance
from evidence import read_json
from evidence_m3_native_provider import selected_file, verify_native_provider
from input_lock import InputLock, check_loader_bundle, consume_identity
import m3_application_evidence
import m3_native_matrix as matrix
from m3_native_matrix import require
import m3_product_cli
import m3_typed_capabilities
import node_oracle
import npm_inputs
import sdk
from workflow_support import identity, normalized_evidence_path, write_json


ROOT = Path(__file__).resolve().parents[1]
LIMIT = 8 * 1024**3
ORACLE_CACHE = ".cache/node-oracle/" + read_json(node_oracle.LOCK)["version"]
CI = "out/m3-ci"
RESULTS = f"{CI}/results"
SUPPLY = f"{CI}/supply"
RAW_ERRORS = (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, RuntimeError,
              subprocess.TimeoutExpired, BuildError, npm_inputs.InputError, tarfile.TarError, zipfile.BadZipFile)


def freeze_source(repository, commit, output):
    archive = output / "product-source.zip"
    with archive.open("xb") as stream:
        result = subprocess.run(
            ["git", "--no-replace-objects", "-c", "safe.directory=" + str(repository),
             "-C", str(repository), "archive", "--format=zip", commit],
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""},
            stdout=stream, stderr=subprocess.PIPE, timeout=60,
        )
    require(result.returncode == 0, "Could not read the exact product source from local Git")
    source = output / "product"
    ci_evidence.unpack(archive, source, LIMIT)
    return source


def stage_supplies(provider, output):
    roots = {}
    for artifact in provider["supplies"]:
        role = artifact["name"].rsplit("-", 2)[0]
        root = roots[role] = (roots["m3-ubuntu-supply"] / "sdk" if role == "m3-ubuntu-sdk"
                              else output / role)
        archive = artifact["archive"]
        files = ci_evidence.unpack(Path(archive["path"]), root, LIMIT)
        require(files and ci_evidence.matches(Path(archive["path"]), archive),
                "Shared provider original is empty or changed during staging: " + role)
    supply = roots["m3-ubuntu-supply"]
    for lane in roots["m3-ubuntu-c-supply"].iterdir():
        require(lane.is_dir() and not (supply / lane.name).exists() and
                lane.resolve().is_relative_to(output) and (supply / lane.name).resolve().is_relative_to(output),
                "Ubuntu C supply overlaps the original Ubuntu supply: " + lane.name)
        lane.rename(supply / lane.name)
    return roots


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

    def __init__(self, staged, source, reader_directories):
        super().__init__([], product_checkout=source)
        self.maps = sorted(staged.items(), key=lambda pair: len(pair[0]), reverse=True)
        self.reader_directories = reader_directories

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
                if root in self.reader_directories:
                    frozen = self.product_checkout / path.relative_to(ROOT)
                    if path.is_file() and frozen.is_file() and matrix.same(identity(path), identity(frozen)):
                        return path
                    if path.is_dir() and frozen.is_dir():
                        return path
                    return frozen.resolve(strict=True)
                return path
        raise ValueError("Original path is outside selected evidence: " + normalized)


def mounts(roots, source, producer, native=None, native_workspace=None, compiler=None, compiler_original=None):
    prefixes = {producer} if native_workspace is None else {producer, native_workspace}
    staged = {}
    for prefix in prefixes:
        staged[prefix] = source
        staged[reported_path(prefix, SUPPLY)] = roots["m3-ubuntu-supply"]
        for role, paths in (
            ("m3-oracle-inputs", (f"{CI}/oracle", ORACLE_CACHE)),
            ("m3-npm-inputs", (f"{CI}/npm", ".cache/npm-m3-02")),
            ("m3-typescript-inputs", (f"{CI}/typescript", ".cache/typescript-m3")),
        ):
            if role in roots:
                for path in paths:
                    staged[reported_path(prefix, path)] = roots[role] / path
    # Product CLI pins fixture leaves. Commander pins both the physical
    # parent and its leaf. Limit the shared directories to the Commander route.
    for path in sorted({case.source for case in m3_product_cli.CASES.values()}):
        reader = ROOT / path
        if (source / path).is_file() and matrix.same(identity(source / path), identity(reader)):
            for prefix in prefixes:
                staged[reported_path(prefix, path)] = reader
    directories = {path.parent.relative_to(ROOT) for path in
                   (commander_acceptance.APP, commander_acceptance.IMPORTS)}
    reader_directories = set()
    for path in sorted(directories, key=str):
        reader = ROOT / path
        if reader.is_dir() and (source / path).is_dir():
            reader_directories.add(reader)
            for prefix in prefixes:
                staged[reported_path(prefix, path.as_posix())] = reader
    if native is not None:
        staged[reported_path(native_workspace, RESULTS)] = native / RESULTS
        staged[reported_path(native_workspace, ORACLE_CACHE + "/executables")] = (
            native / (ORACLE_CACHE + "/executables"))
    if compiler is not None:
        staged[normalized_evidence_path(compiler_original)] = compiler
    return StagedOriginals(staged, source, reader_directories)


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


def supply_selection(args, provider, roots, source):
    lineage_path = roots["m3-ubuntu-supply"] / "lineage.json"
    handoff = read_json(lineage_path)
    prefix = handoff["workspace"]
    require(workspace(reported_path(prefix, f"{SUPPLY}/lineage.json")) == prefix,
            "Invalid workspace in Ubuntu lineage")
    require((handoff["schema"], handoff["status"], handoff["source"]) ==
            (matrix.CI_SUPPLY, "pass", args.source_commit), "Ubuntu lineage differs from the selected source")
    compiler = selected_file(str(args.toolchain_archive), Path.cwd()) if args.toolchain_archive else None
    originals = mounts(roots, source, prefix, compiler=compiler, compiler_original=handoff["provider_zip"]["path"])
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
    consume_identity(producer, {})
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


def target_selection(originals, native, prefix):
    selected = {"workloads": {}}
    for mode in matrix.WORKLOADS:
        path = f"{RESULTS}/{mode}/run/report.json"
        if (native / path).is_file():
            selected["workloads"][mode] = reference(originals, reported_path(prefix, path))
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


def replay_target(args, output, roots, source, supply, handoff, compiler, target, partitions):
    partition_path = output / f"{target}-partitions.json"
    write_json(partition_path, partitions, exclusive=True)
    native = output / target
    stage = ci_evidence.stage_m3_native(SimpleNamespace(
        repo=args.repo, output_dir=native, manifest=partition_path, operation="stage-m3-native",
        max_unpacked_bytes=LIMIT,
    ))
    # Use the recorded runner path only to locate preserved originals. The matrix
    # independently verifies the host, loader, actual commands and workload bytes.
    lane = read_json(native / RESULTS / "lifecycle/lane.json")
    prefix = workspace(lane["lineage"]["path"])
    originals = mounts(roots, source, handoff["workspace"], native, prefix, compiler, handoff["provider_zip"]["path"])
    selection = output / f"{target}-selection.json"
    report = output / f"{target}-replay.json"
    write_json(selection, {**supply, "native": {target: target_selection(originals, native, prefix)}}, exclusive=True)
    matrix.evaluate(SimpleNamespace(selection=selection, report=report, endurance_driver=None), originals=originals)
    replay = read_json(report)
    row, = [row for row in replay["native"] if row["target"] == target]
    errors = {key: item.get("error", item.get("reason")) for key, item in row.items()
              if isinstance(item, dict) and ("error" in item or item.get("status") == "invalid")}
    errors.update({mode: item["reason"] for mode, item in row["workloads"].items()
                   if item["status"] == "invalid"})
    unsettled = matrix.m3_exit_finish.UNSETTLED_CASE
    difference = row.get("oracle", {}).get("expected_differences", {}).get(unsettled)
    if difference:
        require((difference["status"], difference["comparison"], difference["execution"]) ==
                ("expected_difference", "mismatch", "fail") and difference["parity"] is False and
                unsettled in row["cases"]["nonpassing"] and unsettled not in row["cases"]["pass"],
                "The unsettled diagnostic must retain nonpassing parity and failed execution")
    invalid = [case for case, outcome in row["cases"]["nonpassing"].items() if invalid_case(outcome)]
    if invalid:
        errors["invalid_cases"] = invalid
    if replay.get("error"):
        errors["supply"] = replay["error"]
    if row.get("oracle_error") or row.get("oracle", {}).get("errors"):
        errors["oracle"] = row.get("oracle_error") or row["oracle"]["errors"]
    return {"target": target, "status": row["status"], "replay_errors": errors,
            "staging": stage, "selection": identity(selection), "replay": identity(report), "row": row,
            "path_mappings": [{"source": name, "root": str(path)} for name, path in originals.maps]}


def evaluate(args, output, report):
    provider = verify_native_provider(args.manifest, args.repo, args.source_commit)
    report["provider"] = provider
    roots = stage_supplies(provider, output)
    source = freeze_source(args.repo, args.source_commit, output)
    supply, handoff, compiler, product = supply_selection(args, provider, roots, source)
    report["product"] = {"source": args.source_commit, "source_archive": identity(output / "product-source.zip"),
                         "shared_selection": supply, **product}
    rows = report["native_evidence"]["targets"]
    for target, partitions in provider["native"].items():
        try:
            rows.append(replay_target(args, output, roots, source, supply, handoff, compiler, target, partitions))
        except RAW_ERRORS as error:
            rows.append({"target": target, "status": "invalid", "reason": str(error)})
    invalid = any(row["status"] == "invalid" or row["replay_errors"] for row in rows)
    report["native_evidence"]["status"] = "invalid" if invalid else "replayed"
    if not invalid and all(row["status"] == "pass" for row in rows):
        report["native_acceptance"]["status"] = "pass"
        report["status"] = "pass"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--toolchain-archive", type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    report = {"schema": "qaplet-m3-strict-native-evidence.v1", "status": "incomplete",
              "native_evidence": {"status": "invalid", "targets": []}, "native_acceptance": {"status": "incomplete"},
              "local_useful_cli": {"status": "not_evaluated"}, "formal_m3": {"status": "incomplete"},
              "historical_m2": {"status": "not_evaluated"}, "release_ready": False,
              "reader": identity(__file__)}
    try:
        checkout = Path(ci_evidence.workspace(args.repo)["checkout"])
        output = args.output_dir.resolve()
        out = (checkout / "out").resolve()
        require(output.parts == args.output_dir.absolute().parts and output.is_relative_to(out) and output != out and
                out.parts == (checkout / "out").parts, "Native replay output must be a new directory below checkout out/")
        output.mkdir(parents=True, exist_ok=False)
    except RAW_ERRORS as error:
        parser.exit(1, str(error) + "\n")
    try:
        evaluate(args, output, report)
    except RAW_ERRORS as error:
        report["native_evidence"]["reason"] = str(error)
    path = output / "native-evidence.json"
    write_json(path, report, exclusive=True)
    print(f"{report['status']}: {path}")
    return int(report["status"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
