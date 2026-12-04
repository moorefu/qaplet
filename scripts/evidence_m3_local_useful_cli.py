# SPDX-License-Identifier: MIT
"""Read original local Commander and Clack CLI observations against Ubuntu supplies."""

import errno
from hashlib import sha256
from pathlib import Path, PureWindowsPath
import re
import shutil
import subprocess

import clack_acceptance
import commander_acceptance
from evidence_m3_native_provider import selected_file
import m3_application_evidence as application
import m3_native_matrix as matrix
import node_oracle
import npm_inputs
from workflow_support import guard_evidence_outputs, identity, normalized_evidence_path, parse_evidence_json


TARGETS = ("linux-x64", "win-x64")
SUPPLEMENTS = ("windows_observer_mismatch", "windows_supervisor_timeouts")


def mapping_paths(mapping, parent):
    matrix.require(isinstance(mapping, dict) and set(mapping) == {"source", "root"},
                   "Invalid local CLI path mapping")
    original = normalized_evidence_path(mapping["source"])
    # Validate the physical spelling without losing a trailing root separator.
    normalized_evidence_path(mapping["root"])
    local = mapping["root"].replace("\\", "/")
    root = Path(local)
    matrix.require(not original.startswith("//") and re.fullmatch(r"(?:[A-Za-z]:)?/[^/]+(?:/[^/]+)*", original)
                   and "." not in original.split("/") and not local.startswith("//")
                   and (root.is_absolute() or not root.drive),
                   "Invalid local CLI path mapping: " + original)
    return original, parent / root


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
        original, candidate = mapping_paths(mapping, path.parent)
        matrix.require(original not in maps, "Invalid local CLI path mapping: " + original)
        physical = candidate.resolve(strict=True)
        matrix.require(candidate.absolute().parts == physical.parts and physical.is_dir(),
                       "Aliased local CLI path mapping: " + original)
        maps[original] = physical
    return targets, supplemental, maps


def guard_outputs(path, output):
    if path is None:
        return
    path = selected_file(str(path), Path.cwd(), allow_missing=True)
    manifest = guard_report(path)
    files, roots, mappings = {path}, set(), {}
    for mapping in manifest.get("path_mappings", []) if isinstance(manifest.get("path_mappings"), list) else []:
        try:
            prefix, root = mapping_paths(mapping, path.parent)
            mappings.setdefault(prefix, set()).add(root.resolve())
        except (OSError, RuntimeError, ValueError):
            continue

    def protect(reference):
        try:
            original = normalized_evidence_path(as_object(reference).get("path"))
            if original.startswith("//"):
                return ()
            prefix = max((prefix for prefix in mappings if original == prefix or original.startswith(prefix + "/")),
                         key=len, default=None)
            if prefix is None:
                local = Path(original)
                resolved = [local.resolve()] if local.is_absolute() else []
            else:
                resolved = [(root / original[len(prefix):].lstrip("/")).resolve() for root in mappings[prefix]]
        except (OSError, RuntimeError, ValueError):
            return ()
        files.update(resolved)
        return resolved

    targets = as_object(manifest.get("targets"))
    selections = [(lane, ref) for row in targets.values()
                  for lane, ref in as_object(row).items() if lane in ("commander", "clack")]
    selections.extend(("file-fields", ref) for ref in as_object(manifest.get("file_error_observations")).values())
    for lane, reference in selections:
        for report_path in protect(reference):
            roots.add(report_path.parent if lane == "clack" else report_path.parent / (lane + "-raw"))
            report = guard_report(report_path)
            for field in ("product", "product_inputs", "acquisition", "loader", "cli", "sdk_report", "sdk_zip"):
                for selected in protect(report.get(field)):
                    if field in ("product_inputs", "sdk_report") and selected.name == "build.json":
                        roots.add(selected.parent)
            oracle = as_object(report.get("oracle"))
            for field in ("archive", "executable", "lock", "acquisition"):
                protect(oracle.get(field))
            for field in ("fixtures", "drivers"):
                if isinstance(report.get(field), list):
                    for item in report[field]:
                        protect(item)
            protect(as_object(report.get("npm")).get("lock"))
    guard_evidence_outputs([output], [], roots=roots, files=files)


def as_object(value):
    return value if isinstance(value, dict) else {}


def guard_report(path):
    try:
        return as_object(parse_evidence_json(path.read_bytes())) if path.is_file() else {}
    except (OSError, ValueError):
        return {}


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
    signed = {"lock": lock_ref, "acquisition": {"signature": acquired["signature"]}}
    archive = matrix.verify_signed_acquisition(originals, acquisition, signed, oracle_lock, target, historical=False)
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


def verify_commander_npm(originals, report, raw, source, handoff, inputs, *, timeout=False):
    npm = report["npm"]
    matrix.require(type(npm["exit_code"]) is int and npm["exit_code"] == 0
                   and (raw / "npm-materialize.stderr.log").read_bytes() == b"", "Commander npm materialization failed")
    match_file(originals, npm["lock"], identity(source / "toolchains/npm-m3.lock.json"), "npm lock")
    reference = npm["receipt"]
    if timeout:
        # The historical D: staging tree cannot be reopened in the reader's
        # execution context. Replay the receipt and each retained case tree.
        recorded = matrix.recorded_path(reference["path"])
        matrix.require(matrix.same_actual_leaf(originals.file(reference), raw / "npm-materialize.json"),
                       "Timeout npm receipt differs from its original workspace")
        application.verify_offline_npm(originals, reference, recorded, recorded.parent / "package-inputs",
                                       handoff["source"], "materialize", inputs[4])
    else:
        verify_npm(originals, [(reference, "npm-materialize.json", "materialize", "package-inputs")], raw, handoff, inputs)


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
    application.verify_clack_drivers(originals, clack_workspace, clack["drivers"], target, product_source=source)

    raw = commander_path.parent / "commander-raw"
    commands = launch_commands(originals, commander, raw, target, "commander", selected, handoff, inputs)
    verify_commander_npm(originals, commander, raw, source, handoff, inputs)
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


def replay_file_fields(originals, report, raw, fixture, commands, lock, *, timeout):
    commander = commander_acceptance
    target = "win-x64"
    expected = commander.file_field_cases(target)
    rows = report["cases"]
    matrix.require([(row["case_id"], row["variant"], row["operand"], row["status"]) for row in rows]
                   == [(case.case_id, case.name, case.file_error[1], "fail") for case in expected],
                   "Unexpected supplemental Windows file-error case inventory")
    lock_sha = identity(commander.NPM_LOCK)["sha256"]
    captures = [report["oracle"]["probe"]]
    results = {}
    for case, row in zip(expected, rows, strict=True):
        case_files = {fixture.name: identity(fixture), commander.SOURCE: {
            "sha256": sha256(commander.SOURCE_BYTES).hexdigest(), "size_bytes": len(commander.SOURCE_BYTES)}}
        if case.destination is not None:
            case_files[commander.DESTINATION] = {
                "sha256": sha256(case.destination).hexdigest(), "size_bytes": len(case.destination)}
        sides = {}
        for side, launcher in zip(("oracle", "product"), commands, strict=True):
            observed = row[side]
            command = observed["command"]
            captures.append(command)
            cwd = PureWindowsPath(command["cwd"])
            local = raw / case.name / side
            matrix.require(cwd.is_absolute() and matrix.same_actual_leaf(originals.path(str(cwd)), local)
                           and matrix.same_actual_leaf(originals.file(observed["fixture"]), fixture),
                           "Supplemental file-error workspace or fixture differs")
            suffix = ["--"] if side == "product" else []
            matrix.require(command["argv"] == [*launcher, str(cwd / fixture.name), *suffix, *case.arguments],
                           "Supplemental file-error command arguments differ")
            matrix.require(type(command["pid"]) is int and command["pid"] > 0
                           and type(command["timeout_seconds"]) is int and command["timeout_seconds"] == 30
                           and type(command["max_output_bytes"]) is int and command["max_output_bytes"] == 1024 * 1024
                           and command["product_cleanup_claimed"] is False,
                           "Supplemental file-error supervisor profile differs")
            timed_out = timeout and side == "product"
            if timed_out:
                cleanup_ownership = verify_file_timeout(originals, command, cwd, case.stdio)
            else:
                matrix.check_command(originals, command, passed=True)
                matrix.check_invocation(originals, command, {"stdio": case.stdio}, target, cwd)
            npm_inputs.verify_materialized(local, lock, lock_sha, case_files=case_files)
            destination = observed["destination"]
            output = local / commander.DESTINATION
            matrix.require(destination is None if case.destination is None else
                           matrix.same_actual_leaf(originals.file(destination), output),
                           "Supplemental file-error destination differs")
            denied = errno.EACCES if case.denied else None
            matrix.require(observed["permission_rejected_by_host"] == denied,
                           "Supplemental file-error host permission check differs")
            stdout, stderr = (originals.file(command["logs"][stream]).read_bytes().decode("utf-8")
                              for stream in ("stdout", "stderr"))
            result = commander.evaluate_output(case, side, command, commander.FILE_ERRORS, stdout, stderr,
                                               output.read_bytes() if destination is not None else None, True, True,
                                               target=target)
            matrix.require(all(result[field] == observed[field] for field in ("stdout", "stderr", "error_fields")),
                           "Supplemental file-error saved output differs from raw captures")
            matrix.require(not (stdout or stderr) if timed_out else all(result["checks"].values()),
                           "Supplemental file-error raw outcome differs")
            sides[side] = result
        if timeout:
            results[case.name] = {"status": "timeout", "cleanup_ownership": cleanup_ownership}
        else:
            differences = commander.windows_file_field_differences(sides["oracle"], sides["product"])
            expected_difference = ["code", "errno"] if case.name == "nested-regular-file" else []
            matrix.require(differences == expected_difference, "Supplemental file-error difference differs from the original")
            results[case.name] = {"status": "mismatch" if differences else "match", "differing_fields": differences}
    matrix.verify_suite_capture_uniqueness(originals, captures)
    return results


def verify_file_timeout(originals, command, cwd, stdio):
    from core_gate import interval

    matrix.check_command(originals, command, passed=False)
    stdin = matrix.verify_capture_paths(originals, command, cwd)
    matrix.preflight_complete_capture(command)
    if stdio == "regular-files":
        matrix.check_parent_regular_stdio(command)
    stream_kind = "regular file" if stdio == "regular-files" else "pipe"
    expected_stdio = {"stdin": "empty regular file", "stdout": stream_kind, "stderr": stream_kind}
    cleanup = command["supervisor_cleanup"]
    pid = command["pid"]
    retained = cleanup["retained_processes_before_cleanup"]
    start, finish = interval(command)
    matrix.require(type(command["exit_code"]) is int and command["exit_code"] != 0
                   and command["timed_out"] is True and command["supervisor_reason"] == "timeout"
                   and (finish - start).total_seconds() >= command["timeout_seconds"]
                   and command["stdio"] == expected_stdio and originals.file(stdin).read_bytes() == b""
                   and type(pid) is int and pid > 0 and type(retained) is int and retained >= 0
                   and cleanup["scope"] == "owned non-breakaway Job" and cleanup["created_suspended"] is True
                   and cleanup["assigned_before_resume"] is True and cleanup["terminate_owned_job"] is True
                   and cleanup["complete"] is True and type(cleanup["active_processes"]) is int
                   and cleanup["active_processes"] == 0,
                   "Supplemental supervisor timeout differs from the original")
    membership_fields = {"leader_pid", "job_process_ids_before_cleanup", "live_job_members_before_cleanup"}
    if membership_fields.isdisjoint(cleanup):
        # The producer skips the membership query while the leader is running.
        matrix.require(retained == 0, "Supplemental Job membership evidence is missing for retained processes")
        return "unverified"
    matrix.require(membership_fields <= cleanup.keys(), "Supplemental Job membership evidence is incomplete")
    leader = cleanup["leader_pid"]
    matrix.require(type(leader) is int and leader == pid, "Supplemental Job leader PID differs from the timed-out command")
    pids = cleanup["job_process_ids_before_cleanup"]
    matrix.require(isinstance(pids, list) and all(type(member) is int and member > 0 for member in pids)
                   and len(set(pids)) == len(pids), "Supplemental Job membership evidence has invalid process IDs")
    job_pids = set(pids)
    live = cleanup["live_job_members_before_cleanup"]
    matrix.require(isinstance(live, list) and len(live) == retained and all(
        isinstance(member, dict) and member.keys() == {"pid", "image"}
        and type(member["pid"]) is int and member["pid"] != leader and member["pid"] in job_pids
        and (member["image"] is None or isinstance(member["image"], str))
        for member in live) and len({member["pid"] for member in live}) == retained,
        "Supplemental Job membership evidence differs from its retained live processes")
    return "verified"


def read_supplement(originals, reference, name, handoff, selected, inputs):
    path, report = read_report(originals, reference, "file-fields.json")
    matrix.require((report["schema"], report["target"], report["scope"], report["status"])
                   == ("qaplet.commander-acceptance.v1", "win-x64", "public-file-error-differential", "mismatch")
                   and report["retained_case_workspaces"] is True and report["product_path"] == "empty",
                   "Expected the original supplemental Windows file-error mismatch")
    node_oracle.require_native_host(report["host"], "win-x64")
    workspace = matrix.recorded_path(report["fixtures"][0]["path"]).parent.parent
    fixture = commander_acceptance.FILE_ERRORS
    application.verify_source_files(originals, workspace, report["fixtures"],
                                    (Path(commander_acceptance.__file__), fixture))
    fixture = originals.file(report["fixtures"][1])
    raw = path.parent / "file-fields-raw"
    commands = launch_commands(originals, report, raw, "win-x64", "commander", selected, handoff, inputs)
    timeout = name == "windows_supervisor_timeouts"
    verify_commander_npm(originals, report, raw, originals.product_checkout, handoff, inputs, timeout=timeout)
    outcomes = replay_file_fields(originals, report, raw, fixture, commands, inputs[3], timeout=timeout)
    return {"report": reference, "status": "timeout" if timeout else "mismatch",
            "recorded_status": report["status"], "cases": list(outcomes), "outcomes": outcomes,
            "npm_materialization": "receipt-and-case-trees" if timeout else "receipt-and-all-retained-trees"}
