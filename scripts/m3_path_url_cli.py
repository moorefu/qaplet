# SPDX-License-Identifier: MIT
"""Collect Windows Path/URL and UNC differentials and controlled hardening."""
import os
from pathlib import Path, PureWindowsPath
from zipfile import ZipFile

from core_gate import interval
from m3_checkpoint_c import (ROOT, blob, checked_sdk, fingerprint, host_logs, record_path, require,
                             selected_file, verify_host, verify_receipt_lineage)
from node_buffer_acceptance import node_environment
import node_oracle
from startup import check_ci_commit, ci_facts
from workflow_support import identity


SCOPE = "path-url-intrinsics"
INTRINSICS = "08-controlled-intrinsics"
WINDOWS = "08-windows-current"
WINDOWS_TARGET = "win-x64"
UNC_CWD = "07-cwd-unc"
UNC_METADATA = "28-unc-metadata-sync"
UNC_CASES = (UNC_CWD, UNC_METADATA)
UNC_DIRECTORY = "unc-cases"
UNC_MARKER = "child/.fixture"
UNC_MARKER_BYTES = b"qaplet owned UNC child\n"
UNC_FILE = "unc.txt"
UNC_FILE_BYTES = b"seed"
FIXTURES = "tests/fixtures/node-path-url"
SOURCES = {INTRINSICS: f"{FIXTURES}/controlled-intrinsics.mjs",
           WINDOWS: f"{FIXTURES}/windows-current.mjs",
           UNC_CWD: "tests/fixtures/modules/node-process-cwd-unc.mjs",
           UNC_METADATA: "tests/fixtures/node-fs/unc-metadata-sync.mjs"}
CLI = "sdk/artifacts/qaplet.com"
STDIO = {"stdio": "regular-files"}
TIMEOUT = 30
LIMIT = 4096
PLATFORM_PROBE = "native-windows-platform.mjs"
PLATFORM_SOURCE = (
    b"if (process.platform !== 'win32') throw new Error('Expected native Windows process.platform');\n"
    b"process.stdout.write(process.env.SystemRoot + '\\n');\n"
)
ROLES = ("product", "oracle")


def check_fixture(originals, producer, handoff, case, source, workspace):
    relative = SOURCES[case]
    expected = fingerprint(identity(ROOT / relative))
    recipe = {row["path"]: fingerprint(row) for row in producer["sdk_recipe"]["files"]}
    require(fingerprint(source) == recipe[relative] == expected,
            "Path/URL fixture differs from the fixed SDK recipe")
    selected_file(originals, source, workspace / relative)
    member = "sdk/" + relative.removeprefix("tests/fixtures/")
    entry, = (row for row in producer["package"]["members"] if row["file"] == member)
    with ZipFile(originals.file(handoff["archive"])) as package:
        require(fingerprint(entry) == blob(package.read(member)) == expected,
                "Path/URL fixture differs from the sealed SDK member")


def verify_side(originals, side, source, launcher, target, cwd, *, stdout=b"", effects=None):
    from m3_native_matrix import (case_file, distinct_file_ids, observed_leader_running_time,
                                  owned_directory, preflight_case_cleanup, preflight_complete_capture,
                                  raw_side, verify_package_tree)

    command = side["command"]
    require(type(command["exit_code"]) is int and command["exit_code"] == 0 and
            type(command["pid"]) is int and command["pid"] > 0 and
            type(command["timeout_seconds"]) is int and command["timeout_seconds"] == TIMEOUT and
            type(command["max_output_bytes"]) is int and command["max_output_bytes"] == LIMIT and
            command["product_cleanup_claimed"] is False,
            "Path/URL command did not complete under the fixed execution budget")
    require(observed_leader_running_time(command) <= TIMEOUT and
            command["leader_observation"]["exited_by_seconds"] > 0, "Missing bounded Path/URL leader exit")
    capture = cwd.with_name(cwd.name + "-capture")
    parent = originals.path(str(cwd.parent))
    local_cwd = owned_directory(originals, cwd.parent, parent, cwd)
    local_capture = owned_directory(originals, cwd.parent, parent, capture)
    fixture_name = record_path(source["path"]).name
    fixture = cwd / fixture_name
    paths = [case_file(originals, side["fixture"], fixture, local_cwd / fixture_name,
                       limit=source["size_bytes"], single_link=True)]
    require(command["logs"].keys() == {"stdout", "stderr"}, "Expected both original Path/URL output streams")
    raw = {"stdin": command["stdin"], **command["logs"]}
    for stream, ref in raw.items():
        name = "stdin.bin" if stream == "stdin" else stream + ".log"
        limit = len(stdout) if stream == "stdout" else 0
        paths.append(case_file(originals, ref, capture / name, local_capture / name, limit=limit, single_link=True))
    effects = effects or {}
    for name, expected in effects.items():
        ref = side["files"][name]
        path = case_file(originals, ref, cwd / name, local_cwd / name, limit=len(expected), single_link=True)
        paths.append(path)
        require(fingerprint(ref) == blob(expected), "Windows UNC effect differs from the contract")
    distinct_file_ids(paths)
    preflight_case_cleanup(originals, command, target, capture, local_capture, single_link=True)
    preflight_complete_capture(command)
    raw_side(originals, side, {**STDIO, "files": list(effects)}, source, source, launcher, [], target, cwd)
    require(originals.file(raw["stdout"]).read_bytes() == stdout, "Path/URL stdout differs from the contract")
    verify_package_tree(originals, str(cwd), fixture_name, effects)
    return {"raw": raw, "pid": command["pid"], "cwd": command["cwd"]}


def check_ci(consumer, *producers):
    for producer in producers:
        check_ci_commit(producer, consumer)
        if consumer["ci"] is not None:
            require(all(producer["ci"][key] == consumer["ci"][key]
                        for key in ("workflow", "run_id")),
                    "Path/URL originals are from a different workflow run")


def run(output, supply, loader, report, handoff, originals):
    source = ROOT / SOURCES[INTRINSICS]
    executable = identity(supply / CLI)
    host = report["host"]
    report.update(evidence_directory=str(output), host_logs=host_logs(report["commands"]),
                  cli=executable, source_fixture=identity(source), cases={})
    if host["os"] == "Darwin" or (report["target"] == "linux-arm64" and host["page_size"] == 65536):
        report["loader_manifest"] = identity(supply / "loaders/helpers.json")
    launch = [*loader, executable["path"], "run", "--compat=node", "{fixture}"]
    report["cases"][INTRINSICS] = node_oracle.observe(
        launch, source, STDIO, output / INTRINSICS, TIMEOUT, node_environment(), LIMIT)
    outcomes = replay(originals, report, report["lineage"], handoff, report["target"])
    report.update(status=outcomes["controlled"][INTRINSICS]["status"], replay=outcomes)


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS, same_actual_leaf, validate_loader

    require((lane["schema"], lane["scope"], lane["target"], lane["formal_m3"]) ==
            ("qaplet-m3-ci-lane.v1", SCOPE, target, False) and "oracle" not in lane,
            "Expected the controlled product-only Path/URL lane")
    verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane["lineage"]), originals.file(handoff_ref)),
            "Intrinsic lane selected a different sealed SDK receipt")
    producer, _ = checked_sdk(originals, handoff)
    check_ci(lane, producer)
    directory = record_path(lane["evidence_directory"])
    workspace = record_path(lane["workspace"])
    verify_host(originals, lane, directory, workspace, target)
    supply = record_path(lane["lineage"]["path"]).parent
    image = selected_file(originals, lane["cli"], supply / CLI)
    primary, = handoff["primary_artifacts"]
    audited, = (row for row in producer["artifacts"] if row["name"] == "qaplet")
    require(audited["audit"]["status"] == "pass" and
            fingerprint(lane["cli"]) == fingerprint(primary) == fingerprint(audited) and
            image.samefile(originals.file(primary)), "Intrinsic lane used a different sealed product")
    loader = lane["loader"]
    if target == WINDOWS_TARGET:
        require(loader == {"status": "not_applicable", "route": "Windows PE CreateProcess"},
                "Intrinsic lane requires direct PE on Windows")
        loader = None
    validate_loader(originals, target, lane["host"], handoff, loader, lane.get("loader_manifest"))
    launch = ([loader["path"]] if loader else []) + [lane["cli"]["path"], "run", "--compat=node"]
    source = lane["source_fixture"]
    check_fixture(originals, producer, handoff, INTRINSICS, source, workspace)
    cases = lane["cases"]
    require(isinstance(cases, dict) and cases.keys() <= {INTRINSICS}, "Unexpected intrinsic fixture inventory")
    result = {"status": "not_run", "scope": "controlled-public-intrinsic-hardening", "parity": False}
    if INTRINSICS in cases:
        try:
            result.update(status="pass", **verify_side(originals, cases[INTRINSICS], source, launch,
                                                       target, directory / INTRINSICS))
        except CASE_REPLAY_ERRORS as error:
            result.update(status="invalid", reason=str(error))
    return {"controlled": {INTRINSICS: result}}


class WindowsBackendUnavailable(ValueError):
    """This host cannot run the drive and UNC observation."""


def unc_path(cwd, system):
    if not (cwd.is_absolute() and len(cwd.drive) == 2 and cwd.drive[0].isascii() and
            cwd.drive[0].isalpha() and system.is_absolute() and len(system.drive) == 2 and
            system.drive[0].isascii() and system.drive[0].isalpha() and system.drive.lower() != cwd.drive.lower()):
        raise WindowsBackendUnavailable("Windows Path/URL needs a drive cwd distinct from the system drive")
    return str(PureWindowsPath("//localhost/" + cwd.drive[0] + "$", *cwd.parts[1:]))


def collect_windows_unc(report, directory, system, environment, oracle, product):
    directory.mkdir()
    result = report["windows_unc_cases"] = {}
    for case in UNC_CASES:
        root = directory / case
        root.mkdir()
        source = ROOT / SOURCES[case]
        evidence = result[case] = {"source": identity(source), "runs": {}, "observations": {}}
        effects = [] if case == UNC_CWD else [UNC_FILE]
        for role, launcher in zip(ROLES, (product, oracle), strict=True):
            cwd = root / role
            env = environment.copy()
            if case == UNC_CWD:
                target = root / (role + "-target")
                marker = target / UNC_MARKER
                marker.parent.mkdir(parents=True)
                marker.write_bytes(UNC_MARKER_BYTES)
                alias = Path(unc_path(PureWindowsPath(target), PureWindowsPath(system)))
                env["QAPLET_07_UNC"] = str(alias)
                observation = {"unc": str(alias), "marker": identity(marker),
                               "same_directory": alias.samefile(target),
                               "same_child": (alias / "child").samefile(marker.parent)}
            side = node_oracle.observe([*launcher, "{fixture}"], source, {**STDIO, "files": effects},
                                       cwd, TIMEOUT, env, LIMIT)
            evidence["runs"][role] = side
            if case == UNC_METADATA:
                alias = Path(unc_path(PureWindowsPath(cwd), PureWindowsPath(system))) / UNC_FILE
                effect = cwd / UNC_FILE
                observation = {"unc": str(alias), "same_file": alias.is_file() and alias.samefile(effect)}
            evidence["observations"][role] = observation
            command = side["command"]
            if (side["status"] != "executed" or command["exit_code"] != 0
                    or any(ref["size_bytes"] for ref in command["logs"].values())
                    or (case == UNC_CWD and not (observation["same_directory"] and observation["same_child"]))
                    or (case == UNC_METADATA and
                        (not observation["same_file"] or effect.read_bytes() != UNC_FILE_BYTES))):
                report["status"] = "mismatch"


def collect_windows(report, directory, oracle, product):
    node_oracle.require_native_host(report["host"], WINDOWS_TARGET)
    require(os.name == "nt", "Windows Path/URL requires an actual Windows runner")
    environment = node_environment()
    try:
        system = Path(environment.get("SystemRoot") or r"C:\Windows").resolve(strict=True)
        system_directory = system.is_dir()
    except OSError as error:
        raise WindowsBackendUnavailable("Windows SystemRoot is unavailable: " + str(error)) from error
    if not system_directory:
        raise WindowsBackendUnavailable("Windows SystemRoot is not a directory")
    environment["SystemRoot"] = str(system)
    directory.mkdir()
    alias = Path(unc_path(PureWindowsPath(directory), PureWindowsPath(system)))
    share_error = "Windows drive cwd has no matching localhost UNC share"
    try:
        share_matches = alias.is_dir() and alias.samefile(directory)
    except OSError as error:
        raise WindowsBackendUnavailable(share_error + ": " + str(error)) from error
    if not share_matches:
        raise WindowsBackendUnavailable(share_error)
    source = ROOT / SOURCES[WINDOWS]
    probe = directory / PLATFORM_PROBE
    probe.write_bytes(PLATFORM_SOURCE)
    result = {"ci": ci_facts(), "source": identity(source), "system_root": str(system),
              "platform_source": identity(probe), "runs": {}, "cwd_aliases": {}}
    report["path_url_windows"] = result
    result["platform"] = node_oracle.observe([*product, "{fixture}"], probe, STDIO, directory / "platform",
                                             TIMEOUT, environment, LIMIT)
    for role, launcher in zip(ROLES, (product, oracle), strict=True):
        cwd = directory / role
        side = node_oracle.observe([*launcher, "{fixture}"], source, STDIO, cwd, TIMEOUT, environment, LIMIT)
        result["runs"][role] = side
        alias = Path(unc_path(PureWindowsPath(cwd), PureWindowsPath(system)))
        result["cwd_aliases"][role] = {"unc": str(alias), "same_directory": alias.is_dir() and alias.samefile(cwd)}
    observations = [result["platform"], *result["runs"].values()]
    expected_stdout = [(str(system) + "\n").encode(), b"", b""]
    if (any(side["status"] != "executed" or side["command"]["exit_code"] != 0 or
            side["command"]["logs"]["stderr"]["size_bytes"] or
            Path(side["command"]["stdout_log"]).read_bytes() != expected
            for side, expected in zip(observations, expected_stdout, strict=True)) or
            not all(item["same_directory"] for item in result["cwd_aliases"].values())):
        report["status"] = "mismatch"
    collect_windows_unc(report, directory / UNC_DIRECTORY, system, environment, oracle, product)


def check_windows_ci(evidence, supplier, acquisitions):
    # Local execution can consume an independently obtained signed Node archive.
    providers = (supplier,) if evidence.get("ci") is None and supplier.get("ci") is None else (supplier, acquisitions)
    check_ci(evidence, *providers)


def replay_windows(originals, receipt, handoff, supplier, directory, target, oracle, product, commands):
    from m3_native_matrix import owned_directory, verify_suite_capture_uniqueness

    require(target == WINDOWS_TARGET, "Windows Path/URL observation is out of scope for this target")
    evidence = receipt["path_url_windows"]
    if evidence.get("status") == "not_run":
        require(evidence.keys() == {"status", "reason"} and isinstance(evidence["reason"], str)
                and evidence["reason"], "Unrun Windows Path/URL observation requires a reason")
        return evidence
    acquisitions = originals.read(receipt["acquisition"]["report"])
    check_windows_ci(evidence, supplier, acquisitions)
    workspace = record_path(receipt["supervisor_inputs"][0]["path"]).parent.parent
    source = evidence["source"]
    check_fixture(originals, supplier, handoff, WINDOWS, source, workspace)
    directory = record_path(directory)
    owned_directory(originals, directory.parent, originals.path(str(directory.parent)), directory)
    probe = evidence["platform_source"]
    selected_file(originals, probe, directory / PLATFORM_PROBE)
    require(fingerprint(probe) == blob(PLATFORM_SOURCE), "Windows product platform probe changed")
    runs = evidence["runs"]
    aliases = evidence["cwd_aliases"]
    require(runs.keys() == aliases.keys() == set(ROLES), "Windows Path/URL requires both independent executions")
    probe_command = evidence["platform"]["command"]
    verify_suite_capture_uniqueness(originals, [*commands, probe_command, *(runs[role]["command"] for role in ROLES)])
    system = PureWindowsPath(evidence["system_root"])
    require(str(system) == evidence["system_root"] and ".." not in system.parts,
            "Windows Path/URL SystemRoot is not canonical")
    verify_side(originals, evidence["platform"], probe, product, target, directory / "platform",
                stdout=(str(system) + "\n").encode())
    probe_start, previous = interval(probe_command)
    require(interval(receipt["oracle"]["probe"])[1] <= probe_start,
            "Windows Path/URL ran before the Oracle runtime was verified")
    sides = {}
    for role, launcher in zip(ROLES, (product, oracle), strict=True):
        cwd = directory / role
        alias = unc_path(PureWindowsPath(str(cwd)), system)
        require(aliases[role] == {"unc": alias, "same_directory": True} and
                aliases[role]["same_directory"] is True, "Missing actual Windows localhost UNC cwd observation")
        start, end = interval(runs[role]["command"])
        require(previous <= start, "Windows Path/URL command chronology differs")
        previous = end
        sides[role] = verify_side(originals, runs[role], source, launcher, target, cwd)
    return {"status": "pass", "comparison_status": "match", "parity": True, "runs": sides}


def replay_windows_unc(originals, receipt, handoff, supplier, directory, target, oracle, product, commands):
    from m3_native_matrix import (CASE_REPLAY_ERRORS, case_file, owned_directory, verify_package_tree,
                                  verify_suite_capture_uniqueness)

    require(target == WINDOWS_TARGET, "Windows UNC observation is out of scope for this target")
    evidence = receipt["windows_unc_cases"]
    if evidence.get("status") == "not_run":
        require(evidence == receipt["path_url_windows"] and evidence.keys() == {"status", "reason"} and
                isinstance(evidence["reason"], str) and evidence["reason"], "Missing Windows UNC backend reason")
        return dict.fromkeys(UNC_CASES, evidence)
    require(evidence.keys() <= set(UNC_CASES), "Unexpected Windows UNC case")
    platform = receipt["path_url_windows"]
    check_windows_ci(platform, supplier, originals.read(receipt["acquisition"]["report"]))
    workspace = record_path(receipt["supervisor_inputs"][0]["path"]).parent.parent
    directory = record_path(directory)
    local = owned_directory(originals, directory.parent, originals.path(str(directory.parent)), directory)
    system = PureWindowsPath(platform["system_root"])
    require(str(system) == platform["system_root"] and ".." not in system.parts,
            "Windows UNC SystemRoot is not canonical")
    probe = platform["platform_source"]
    selected_file(originals, probe, directory / PLATFORM_PROBE)
    require(fingerprint(probe) == blob(PLATFORM_SOURCE), "Windows product platform probe changed")
    verify_side(originals, platform["platform"], probe, product, target, directory / "platform",
                stdout=(str(system) + "\n").encode())
    probe_command = platform["platform"]["command"]
    require(interval(receipt["oracle"]["probe"])[1] <= interval(probe_command)[0],
            "Windows UNC ran before the Oracle runtime was verified")
    supplement = directory / UNC_DIRECTORY
    owned_directory(originals, directory, local, supplement)

    outcomes = {}
    for case in UNC_CASES:
        if case not in evidence:
            outcomes[case] = {"status": "not_run", "reason": "Missing Windows UNC case original"}
            continue
        try:
            row = evidence[case]
            source, runs, observations = row["source"], row["runs"], row["observations"]
            check_fixture(originals, supplier, handoff, case, source, workspace)
            require(runs.keys() == observations.keys() == set(ROLES), "Windows UNC requires both independent executions")
            verify_suite_capture_uniqueness(
                originals, [*commands, probe_command, *(runs[role]["command"] for role in ROLES)])
            root = supplement / case
            previous = interval(probe_command)[1]
            sides = {}
            for role, launcher in zip(ROLES, (product, oracle), strict=True):
                side, observed = runs[role], observations[role]
                cwd = root / role
                start, end = interval(side["command"])
                require(previous <= start, "Windows UNC command chronology differs")
                previous = end
                if case == UNC_CWD:
                    owned = root / (role + "-target")
                    alias = unc_path(PureWindowsPath(str(owned)), system)
                    require(observed.keys() == {"unc", "marker", "same_directory", "same_child"} and
                            observed["unc"] == alias and observed["same_directory"] is True and
                            observed["same_child"] is True, "Missing actual Windows localhost UNC cwd or child")
                    child = owned / "child"
                    local_child = owned_directory(originals, directory, local, child)
                    marker = observed["marker"]
                    case_file(originals, marker, owned / UNC_MARKER, local_child / ".fixture",
                              limit=len(UNC_MARKER_BYTES), single_link=True)
                    require(originals.file(marker).read_bytes() == UNC_MARKER_BYTES, "Windows UNC child fixture differs")
                    verify_package_tree(originals, str(owned), UNC_MARKER, ())
                    effects = {}
                else:
                    alias = str(PureWindowsPath(unc_path(PureWindowsPath(str(cwd)), system)) / UNC_FILE)
                    require(observed == {"unc": alias, "same_file": True} and observed["same_file"] is True,
                            "Missing actual Windows localhost UNC metadata file")
                    effects = {UNC_FILE: UNC_FILE_BYTES}
                sides[role] = verify_side(originals, side, source, launcher, target, cwd, effects=effects)
                sides[role]["unc"] = alias
                sides[role]["files"] = side["files"]
            outcomes[case] = {"status": "pass", "comparison_status": "match", "parity": True, "runs": sides}
        except CASE_REPLAY_ERRORS as error:
            outcomes[case] = {"status": "invalid", "reason": str(error)}
    return outcomes
