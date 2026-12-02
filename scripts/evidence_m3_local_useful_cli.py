# SPDX-License-Identifier: MIT
"""Read original local Commander and Clack CLI observations against Ubuntu supplies."""

from hashlib import sha256
from pathlib import Path
import re
import shutil
import subprocess

import clack_acceptance
import commander_acceptance
from evidence_m3_native_provider import selected_file
import m3_application_evidence as application
import m3_native_matrix as matrix
import node_oracle
from node_clack import CLACK_DRIVERS, driver_names
import npm_inputs
from workflow_support import EvidencePaths, identity, normalized_evidence_path, parse_evidence_json


TARGETS = ("linux-x64", "win-x64")
SUPPLEMENTS = ("windows_observer_mismatch", "windows_supervisor_timeouts")


def selection(path):
    path = selected_file(str(path), Path.cwd())
    manifest = parse_evidence_json(path.read_bytes())
    required = {"schema_version", "targets", "path_mappings"}
    matrix.require(isinstance(manifest, dict) and required <= manifest.keys() <= required | {"file_error_observations"}
                   and type(manifest["schema_version"]) is int and manifest["schema_version"] == 1,
                   "Invalid local Useful CLI selection")
    targets = manifest["targets"]
    matrix.require(isinstance(targets, dict) and set(targets) == set(TARGETS),
                   "Select Linux x64 and Windows x64 local Useful CLI originals")
    for target in TARGETS:
        row = targets[target]
        matrix.require(isinstance(row, dict) and set(row) == {"commander", "clack"},
                       "Select both direct CLI reports for " + target)
    supplemental = manifest.get("file_error_observations", {})
    matrix.require(isinstance(supplemental, dict) and supplemental.keys() <= set(SUPPLEMENTS),
                   "Unknown supplemental file-error observation")
    matrix.require(isinstance(manifest["path_mappings"], list), "Select explicit local CLI path mappings")
    maps = {}
    for mapping in manifest["path_mappings"]:
        matrix.require(isinstance(mapping, dict) and set(mapping) == {"source", "root"},
                       "Invalid local CLI path mapping")
        original = normalized_evidence_path(mapping["source"])
        local = normalized_evidence_path(mapping["root"])
        root = Path(local)
        matrix.require(not original.startswith("//") and re.fullmatch(r"(?:[A-Za-z]:)?/[^/]+(?:/[^/]+)*", original)
                       and "." not in original.split("/") and original not in maps
                       and not local.startswith("//") and (root.is_absolute() or not root.drive),
                       "Invalid local CLI path mapping: " + original)
        candidate = path.parent / root
        physical = candidate.resolve(strict=True)
        matrix.require(candidate.absolute().parts == physical.parts and physical.is_dir(),
                       "Aliased local CLI path mapping: " + original)
        maps[original] = physical
    return targets, supplemental, maps


def guard_outputs(path, output):
    if path is None:
        return
    path = selected_file(str(path), Path.cwd(), allow_missing=True)
    matrix.require(not path.is_relative_to(output), "Output may not overlap the local CLI selection")
    try:
        manifest = parse_evidence_json(path.read_bytes())
    except (OSError, ValueError):
        return
    # Guard even a selection with incomplete target inventory.
    if isinstance(manifest, dict) and isinstance(manifest.get("path_mappings"), list):
        paths = EvidencePaths({}, path.parent)
        for mapping in manifest["path_mappings"]:
            if isinstance(mapping, dict) and isinstance(mapping.get("root"), str):
                if mapping["root"].replace("\\", "/").startswith("//"):
                    continue
                try:
                    root = paths.local(mapping["root"])
                except (OSError, ValueError):
                    continue
                matrix.require(not (output.is_relative_to(root) or root.is_relative_to(output)),
                               "Output may not overlap local CLI originals")


def verify_signature(originals, acquisition, gpgv):
    executable = gpgv or shutil.which("gpgv")
    matrix.require(executable is not None, "Select the installed gpgv executable with --gpgv")
    signature = acquisition["signature"]
    argv = [str(Path(executable).resolve(strict=True)), "--status-fd=1",
            "--keyring", originals.file(signature["keyring"]).as_posix(),
            originals.file(signature["original"]).as_posix(), originals.file(acquisition["checksums"]).as_posix()]
    result = subprocess.run(argv, capture_output=True, timeout=30)
    signers = node_oracle.signing_fingerprints(result.stdout.decode("utf-8"))
    matrix.require(result.returncode == 0 and signers and signers == signature["signing_fingerprints"],
                   "Independent Node signature verification differs from the acquisition")
    return signers


def match_file(originals, record, expected, description):
    matrix.require(matrix.same(record, expected), "Local CLI used a different " + description)
    return originals.file(record)


def launch_commands(originals, report, work, target, lane, selected, handoff, inputs):
    acquired, oracle_lock, lock_ref, _, _ = inputs
    commander = lane == "commander"
    cli = report["product" if commander else "cli"]
    build = report["product_inputs" if commander else "sdk_report"]
    oracle = report["oracle"]
    acquisition = report["acquisition"] if commander else oracle["acquisition"]

    cli_path = match_file(originals, cli, handoff["primary_artifacts"][0], "Ubuntu APE")
    producer = match_file(originals, build, handoff["supplier"], "Ubuntu SDK producer")
    match_file(originals, acquisition, selected["oracle_acquisition"], "signed Node acquisition")
    matrix.require(producer == cli_path.parent.parent / "build.json", "Local CLI used a separate SDK directory")
    matrix.require((report["flags"] if commander else oracle["flags"]) == oracle_lock["flags"],
                   "Local CLI used different signed Node flags")
    if commander:
        matrix.require(report["sdk"] == {"sha256": handoff["sdk"], "recipe_id": handoff["recipe"]},
                       "Commander SDK identity differs")
    else:
        match_file(originals, report["sdk_zip"], handoff["archive"], "Ubuntu SDK ZIP")
        match_file(originals, oracle["lock"], lock_ref, "Node lock")
        matrix.require((report["source_commit"], report["sdk_recipe"], oracle["signature"], oracle["target"], oracle["profile"])
                       == (handoff["source"], handoff["recipe"], acquired["signature"], target, oracle_lock["profile"]),
                       "Clack source, SDK recipe or signed Node identity differs")

    loader = report.get("loader")
    if loader:
        bundle = originals.read(handoff["loaders"])
        expected, = [row for row in bundle["helpers"] if (row["os"], row["arch"]) == matrix.TARGETS[target]]
        match_file(originals, loader, expected, "Ubuntu APE loader")
    matrix.validate_loader(originals, target, report["host"], handoff, loader, handoff["loaders"] if loader else None)
    archive = acquired["targets"][target]
    match_file(originals, oracle["archive"], archive, "signed Node target archive")
    originals.oracle_executable(oracle["archive"], oracle["executable"], oracle_lock["targets"][target])
    profile = matrix.recorded_path(oracle["probe"]["cwd"])
    matrix.require(matrix.same_actual_leaf(originals.path(str(profile)), work / "oracle-profile"),
                   "Local CLI Node profile used a different workspace")
    matrix.verify_profile_probe(originals, oracle, oracle_lock, target, profile)
    return ([oracle["executable"]["path"], *oracle_lock["flags"]],
            [*([loader["path"]] if loader else []), cli["path"], "run", "--compat=node"])


def read_report(originals, reference, basename):
    matrix.require(isinstance(reference, dict) and set(reference) == {"path", "sha256", "size_bytes"}
                   and isinstance(reference["path"], str) and type(reference["size_bytes"]) is int
                   and reference["size_bytes"] > 0, "Select an exact local CLI report reference")
    path = selected_file(str(originals.path(reference["path"])), Path.cwd(), basename=basename)
    raw = path.read_bytes()
    matrix.require(matrix.same({"sha256": sha256(raw).hexdigest(), "size_bytes": len(raw)}, reference),
                   "Local CLI report digest or length differs: " + str(path))
    return path, parse_evidence_json(raw)


def verify_npm(originals, records, work, handoff, inputs, case_files=None):
    _, _, _, npm_lock, checked = inputs
    for reference, name, command, directory in records:
        receipt = originals.read(reference)
        matrix.require(matrix.same_actual_leaf(originals.file(reference), work / name)
                       and matrix.same_actual_leaf(originals.path(receipt["materialized"]), work / directory),
                       "Local npm materialization receipt is outside its original workspace")
        application.verify_npm_receipt(originals, receipt, handoff["source"], command, checked)
    npm_inputs.verify_materialized(work / directory, npm_lock, identity(npm_inputs.LOCK)["sha256"],
                                   case_files=case_files or {})


def replay_target(originals, references, target, source, selected, handoff, inputs):
    commander_path, commander = read_report(originals, references["commander"], "commander.json")
    clack_path, clack = read_report(originals, references["clack"], "clack.json")
    matrix.require(commander["status"] == clack["status"] == "pass" and commander["host"] == clack["host"],
                   "Both direct application reports must pass on the same native host")
    node_oracle.require_native_host(commander["host"], target)

    names = (Path(commander_acceptance.__file__), commander_acceptance.APP, commander_acceptance.IMPORTS)
    workspace = matrix.recorded_path(commander["fixtures"][0]["path"]).parent.parent
    application.verify_source_files(originals, workspace, commander["fixtures"], names, product_source=source)
    clack_workspace = matrix.recorded_path(clack["drivers"][0]["path"]).parent.parent
    frozen_driver = identity(source / "scripts/node_clack.py")
    old_drivers = (application.CLACK_PRE_PTY_DRIVER, application.CLACK_X64_DRIVERS["node_clack.py"])
    drivers = CLACK_DRIVERS if any(matrix.same(driver, frozen_driver) for driver in old_drivers) else driver_names(target)
    application.verify_source_files(originals, clack_workspace, clack["drivers"],
                                    [application.ROOT / "scripts" / name for name in drivers], product_source=source)

    raw = commander_path.parent / "commander-raw"
    commands = launch_commands(originals, commander, raw, target, "commander", selected, handoff, inputs)
    npm = commander["npm"]
    matrix.require(type(npm["exit_code"]) is int and npm["exit_code"] == 0
                   and (raw / "npm-materialize.stderr.log").read_bytes() == b"", "Commander npm materialization failed")
    match_file(originals, npm["lock"], identity(source / "toolchains/npm-m3.lock.json"), "npm lock")
    verify_npm(originals, [(npm["receipt"], "npm-materialize.json", "materialize", "package-inputs")], raw, handoff, inputs)
    # The Commander replay checks the retained fixture reference against its original checkout.
    originals.product_checkout = originals.path(str(workspace))
    commander_cases = commander_acceptance.replay_cases(originals, commander, raw, target, *commands, inputs[3])

    work = clack_path.parent
    commands = launch_commands(originals, clack, work, target, "clack", selected, handoff, inputs)
    records = [(clack["npm_inputs"], "npm-inputs.json", "materialize", "app"),
               (clack["npm_replay"], "npm-inputs-replayed.json", "verify", "app")]
    fixtures = source / "tests/fixtures/node-clack"
    verify_npm(originals, records, work, handoff, inputs, {name: identity(fixtures / name) for name in clack_acceptance.FIXTURES})
    clack_cases = clack_acceptance.replay_cases(originals, clack, work, target, *commands, commander["host"], source)
    return {"host": commander["host"],
            "commander": {"report": references["commander"], "driver": commander["fixtures"][0],
                          "cases": commander_cases,
                          "regular_file_cases": [case.name for case in commander_acceptance.selected_cases(target)
                                                 if case.stdio == "regular-files"]},
            "clack": {"report": references["clack"], "drivers": clack["drivers"], "cases": clack_cases,
                      "terminal": "classic-console" if target == "win-x64" else "pty",
                      "sigterm": clack["differential"]["sigterm"]["status"]}}


def read_supplement(originals, reference, name, handoff):
    path, report = read_report(originals, reference, "file-fields.json")
    matrix.require((report["schema"], report["target"], report["scope"], report["status"])
                   == ("qaplet.commander-acceptance.v1", "win-x64", "public-file-error-differential", "mismatch"),
                   "Expected the original supplemental Windows file-error mismatch")
    node_oracle.require_native_host(report["host"], "win-x64")
    match_file(originals, report["product"], handoff["primary_artifacts"][0], "supplemental Ubuntu APE")
    match_file(originals, report["product_inputs"], handoff["supplier"], "supplemental Ubuntu SDK producer")
    expected = [case.name for case in commander_acceptance.selected_cases("win-x64") if case.file_error]
    expected += ["nested-regular-file"]
    matrix.require([(row["variant"], row["status"]) for row in report["cases"]] == [(case, "fail") for case in expected],
                   "Unexpected supplemental Windows file-error case inventory")
    timeout = name == "windows_supervisor_timeouts"
    captures = []
    for row in report["cases"]:
        for side in ("oracle", "product"):
            command = row[side]["command"]
            cwd = matrix.recorded_path(command["cwd"])
            local = path.parent / "file-fields-raw" / row["variant"] / side
            matrix.require(matrix.same_actual_leaf(originals.path(str(cwd)), local),
                           "Supplemental file-error command is outside its original workspace")
            matrix.verify_capture_paths(originals, command, cwd)
            timed_out = timeout and side == "product"
            matrix.check_command(originals, command, passed=not timed_out)
            matrix.require(type(command["exit_code"]) is int and
                           ((command["exit_code"] != 0) if timed_out else command["exit_code"] == 0),
                           "Unexpected supplemental file-error command exit")
            if timed_out:
                matrix.require(command["timed_out"] is True and command["supervisor_reason"] == "timeout"
                               and command["product_cleanup_claimed"] is False
                               and all(originals.file(command["logs"][stream]).stat().st_size == 0
                                       for stream in ("stdout", "stderr")),
                               "Supplemental supervisor timeout differs from the original")
            captures.append(command)
    matrix.verify_suite_capture_uniqueness(originals, captures)
    return {"report": reference, "status": "timeout" if timeout else "mismatch",
            "recorded_status": report["status"], "cases": expected}
