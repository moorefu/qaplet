#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Ubuntu producer and same-byte consumer for real M2 terminal/Console OS probes."""
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import shutil
import sys
import ape_helpers
from build_ape import publish_ape

from build_ape import (BuildError, audit, identity, native_toolchain, run, verify_inputs,
                       prepare_portable_helpers, link_portable)
from input_lock import component
from foundation import ROOT, sha256
from native_toolchain import recheck
from startup import check_ci_commit, measured_host, probe_loader
import probe_cli


def build(args, report, directory):
    distribution = platform.freedesktop_os_release() if report["host"]["os"] == "Linux" else {}
    if report["host"]["os"] != "Linux" or distribution.get("ID") != "ubuntu":
        raise BuildError("M2 terminal/Console artifacts are built on Ubuntu only", "blocked")
    report["host"]["distribution"] = {key: distribution.get(key) for key in ("ID", "VERSION_ID", "PRETTY_NAME")}
    original = verify_inputs(args, report, directory, source=False)
    tree = native_toolchain(args, report, directory, original)
    helpers = prepare_portable_helpers(args, report, directory, tree)
    output = args.output_dir.resolve()
    if output.exists() and any(output.iterdir()):
        raise BuildError("Output directory must be empty; choose a new run")
    work = args.build_dir.resolve() / report["report_id"]
    if any(" " in str(p) for p in (tree, work)):
        raise BuildError("Locked cosmocc does not support spaces in compilation paths")
    work.mkdir(parents=True)
    (work / "tmp").mkdir()
    output.mkdir(parents=True, exist_ok=True)
    source = ROOT / "tests/native/m2_tty.c"
    resize_fixture = ROOT / "tests/native/m2_tty_resize_order.h"
    recipe_files = [source, resize_fixture, *(ROOT / "scripts" / name for name in
        ("m2_tty.py", "m2_tty_terminal.py", "native_io_terminal.py", "probe_cli.py", "build_ape.py", "ape_helpers.py", "native_toolchain.py", "foundation.py", "evidence.py", "nightly_toolchain.py", "workflow_support.py"))]
    files = [identity(p) for p in recipe_files]
    git = shutil.which("git")
    commit = None
    if git:
        _, revision, _ = run(report, directory, "source-revision", [git, "rev-parse", "--verify", "HEAD"], 10, expected=None)
        marker = ROOT / ".git"
        if len(revision.strip()) != 40 and marker.is_file() and platform.system() == "Linux":
            value = marker.read_text().strip().removeprefix("gitdir: ")
            windows = PureWindowsPath(value)
            candidate = Path("/mnt") / windows.drive[0].lower() / Path(*windows.parts[1:]) if windows.drive else Path(value)
            if candidate.is_dir():
                _, revision, _ = run(report, directory, "source-revision-worktree", [git, "--git-dir", candidate, "rev-parse", "HEAD"], 10, expected=None)
        if len(revision.strip()) == 40:
            commit = revision.strip()
    report["source"] = {"git_commit": commit, "files": files,
                        "sha256": hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest(),
                        "note": "Actual recipe/source bytes; commit does not assert a clean working tree"}
    report["build_directory"] = str(work)
    environment = dict(os.environ, TMPDIR=str(work / "tmp"), LC_ALL="C", TZ="UTC", SOURCE_DATE_EPOCH="0")
    environment["BUILDLOG"] = str(output / "m2-tty.build-commands.log")
    own = work / source.name
    shutil.copyfile(source, own)
    shutil.copyfile(resize_fixture, work / resize_fixture.name)
    flags = ["-Os", "-D_GNU_SOURCE", "-ffile-prefix-map=" + str(work) + "=build", *args.cflag]
    report["build"] = {"flags": flags, "recipe_files": files,
                       "portable_helpers_sha256": helpers["sha256"],
                       "toolchain_lock_sha256": report["toolchain_lock"]["sha256"],
                       "native_helpers_sha256": report["native_toolchain"]["helper_set_sha256"],
                       "resource_order": ["ape-x86_64.elf", "ape-aarch64.elf", "ape-m1.c", "x86_64 ELF", "aarch64 ELF"],
                       "source_date_epoch": 0, "libc_source": report["toolchain"]["libc_source"]}
    report["build"]["sha256"] = hashlib.sha256(json.dumps(report["build"], sort_keys=True).encode()).hexdigest()
    run(report, directory, "m2-tty-compile", [tree / "bin/cosmocc", *flags, "-c", own, "-o", work / "m2-tty.o"],
        args.compile_timeout, work, environment)
    link_portable(args, report, directory, tree, helpers, "m2-tty", [work / "m2-tty.o"], work / "m2-tty.com",
                  work, environment, libraries=("-lpthread",))
    publish_ape(work, output, "m2-tty", helpers, ape_helpers.source_cache(args.helper_source_cache.resolve()))
    report["distributed_helpers"] = [identity(output / "ape-aarch64.elf")]
    artifact = audit(args, report, directory, tree, "m2-tty", output)
    artifact["build_commands"] = identity(output / "m2-tty.build-commands.log")
    report["artifacts"].append(artifact)
    if files != [identity(path) for path in recipe_files]:
        raise BuildError("Probe source/recipe changed during build; artifact cannot be signed off")
    verify_inputs(args, report, directory, source=False, stage="after")
    recheck(report["native_toolchain"], original, component("cosmocc"))
    report.update(status="pass", reason="Independent M2 terminal/Console fat APE built and audited on Ubuntu; run evidence is separate")


def producer_inputs(args, report):
    producer, artifact = probe_cli.producer_inputs(args, report, "m2-tty")
    if args.operation == "run":
        check_ci_commit(producer, report)
    return producer, artifact


REQUIRED = {"facts", "stdin.observed", "stdin.pipe", "stdin.file", "stdin.invalid", "stdin.terminal",
            "stdin.cleanup", "lease.normal", "lease.error", "lease.stop", "lease.close", "tty.resize",
            "text.chunks", "text.invalid", "text.invalid-input", "text.vt", "stream.binary", "tty.borrowed", "tty.cleanup"}


def matches_contract(record, execution):
    actual = record.get("actual")
    if not isinstance(actual, dict) or record.get("status") != "pass":
        return False
    case = record["case_id"]
    if case == "stdin.console":
        return execution["os"] == "Windows" and actual.get("type") == "Console" and all(actual.get(key) is True for key in
            ("native_standard_handle_rerouted", "native_standard_handle_console", "original_standard_handle_restored")) and actual.get("private_terminal_inference") is False and actual.get("runtime_fd0_rerouted") is False
    if case in ("text.invalid-input", "text.supplementary-input"):
        if actual.get("input_hex") != ("f09f998251" if case == "text.supplementary-input" else "c0afeda08051") or actual.get("replacement_as_byte_proof") is not False or actual.get("mode_restored") is not True:
            return False
        if execution["os"] == "Windows":
            units = actual.get("observed_utf16_units")
            if not isinstance(units, list) or not units or units[-1] != 81 or actual.get("sentinel_seen") is not True:
                return False
            return actual.get("support") == ("EXACT_OBSERVED" if case == "text.supplementary-input" and units == [55357, 56898, 81] else "UNSUPPORTED")
        return case == "text.invalid-input" and actual.get("raw_transport_exact") is True and actual.get("strict_rejected") is True
    if case == "facts":
        os_match = str(actual.get("os", "")).startswith("Windows") if execution["os"] == "Windows" else actual.get("os") == execution["os"]
        # uname reports arm64 on Darwin; keep the raw spelling in evidence.
        architecture = {"arm64": "aarch64", "amd64": "x86_64"}.get(actual.get("arch"), actual.get("arch"))
        return (os_match and actual.get("probe") == "m2-tty" and architecture == execution["execution_arch"]
                and actual.get("page_size") == execution["page_size"])
    if case.startswith("stdin.") and case != "stdin.cleanup":
        expected = {"stdin.pipe": "pipe", "stdin.file": "file", "stdin.invalid": "invalid",
                    "stdin.terminal": None if execution["os"] == "Windows" else "TTY"}.get(case)
        return (actual.get("type") == expected if expected else actual.get("type") in ("Console", "TTY", "pipe", "file", "invalid", "other")) and actual.get("actual_fd") == 0 and actual.get("private_terminal_inference") is False
    if case.startswith("lease."):
        fields = {"input_mode", "output_mode"} if execution["os"] == "Windows" else {
            "iflag", "oflag", "cflag", "lflag", "cc_hex", "ispeed", "ospeed"}
        for name in ("before", "modified", "restored"):
            snapshot = actual.get(name)
            if not isinstance(snapshot, dict) or set(snapshot) != fields:
                return False
            for key, value in snapshot.items():
                if key == "cc_hex":
                    if not isinstance(value, str) or not value or len(value) % 2 or set(value) - set("0123456789abcdef"):
                        return False
                elif type(value) is not int or value < 0:
                    return False
        return (actual.get("acquire") == 0 and all(actual.get(key) is True for key in
                ("conflict_busy", "changed_readback", "restored_all_fields", "idempotent", "path_triggered", "close_verified"))
                and (case != "lease.error" or actual.get("raw_error", 0) != 0)
                and isinstance(actual.get("before"), dict) and actual["before"] == actual.get("restored")
                and actual["before"] != actual.get("modified"))
    expected = {
        "stdin.cleanup": {"owned_routes_closed": True, "original_fd0_restored": True},
        "tty.resize": {"initial_cols": 80, "initial_rows": 24, "resize_calls": 2,
                       "latest_cols": 100, "latest_rows": 33, "queried_cols": 100, "queried_rows": 33},
        "text.chunks": {"input_exact": True, "output_exact": True, "one_byte_chunks": True,
                        "hex": "41e4b8adf09f99825a", "unicode_scalars": 4, "strict_valid": True, "mode_restored": True},
        "text.invalid": {"strict_rejected": 5, "replacement_decode": False, "console_writes": 0,
                         "policy": "reject-before-Console-encoding"},
        "stream.binary": {"all_byte_values": 256, "nul_preserved": True, "invalid_utf8_preserved": True,
                          "exact": True, "pipes_closed": True, "console_binary": "UNSUPPORTED"},
        "tty.borrowed": {"duplicate_shares_mode": True, "shared_state_restored": True, "cancel_observed": True,
                         "joined": True, "owner_still_open": True, "owned_wait_endpoints_closed": True,
                         "unsafe_borrow": "UNSUPPORTED", "pending_shared_read_cancel": "UNSUPPORTED"},
        "tty.cleanup": {"all_owned_endpoints_closed": True, "lease_released": True},
        "text.vt": {"subset": "SGR-31-and-reset"},
    }.get(case)
    if expected is None or any(actual.get(key) != value for key, value in expected.items()):
        return False
    if case == "tty.resize":
        return (actual.get("notifications", 0) >= 1 and (all(actual.get(key) is True for key in
                ("mode_restored", "query_after_final_notification")) and actual.get("resize_wait_timed_out") is False
                and actual.get("notification") == "WINDOW_BUFFER_SIZE_EVENT" if execution["os"] == "Windows" else
                actual.get("notification") == "SIGWINCH-self-pipe" and all(actual.get(key) is True for key in
                ("controlled_foreground", "child_reaped", "fixture_pipes_closed", "query_before_child_exit", "private_terminal_closed"))))
    if case == "text.chunks":
        return actual.get("input_hex") == ("41e4b8ad5a" if execution["os"] == "Windows" else "41e4b8adf09f99825a")
    if case == "tty.borrowed" and execution["os"] != "Windows":
        return actual.get("duplicate_shares_status_flags") is True and actual.get("borrowed_ready_on_cancel") is True
    if case == "text.vt":
        if execution["os"] == "Windows":
            return actual.get("rendered_character") == 88 and actual.get("red_foreground") is True
        return actual.get("exact_hex") == "1b5b33316d581b5b306d" and actual.get("rendering_claim") is False
    return True


def collect_observations(report, records, executed, artifact, execution, timeout):
    report["execution"] = {key: execution[key] for key in ("os", "execution_arch", "kernel", "page_size", "execution_mode")}
    ids = [record["case_id"] for record in records]
    for record in records:
        if record["status"] not in ("pass", "fail", "blocked"):
            raise BuildError("Unknown probe status; limitations cannot replace required execution")
        if not matches_contract(record, execution):
            record = {**record, "status": "fail", "reason": "Observed native result does not satisfy the probe contract"}
        event = record.pop("terminal_command", executed)
        report["cases"].append({**record, "artifact": artifact, "commands": [event],
                                "execution_kind": "normal-os-probe",
                                "started_at": event["started_at"], "finished_at": event["finished_at"],
                                "timeout_seconds": timeout, "exit_code": event["exit_code"]})
    required = REQUIRED | ({"stdin.console", "text.supplementary-input"} if execution["os"] == "Windows" else set())
    report["required_cases"] = sorted(required)
    missing = required - set(ids)
    for case in sorted(missing):
        report["cases"].append({"case_id": case, "status": "not_run", "actual": None, "commands": [],
                                "reason": "Required native observation missing"})
    if missing or len(ids) != len(set(ids)) or set(ids) - required:
        raise BuildError("Probe returned missing/duplicate/unexpected cases; raw evidence retained")
    if executed["exit_code"] != 0 or executed["timed_out"] or any(case["status"] != "pass" for case in report["cases"]):
        raise BuildError("Real OS probe did not complete every required case")
    report["backend_evidence"] = {"facility": "private PTY/ConPTY; never the user's terminal",
        "cancellation": "owned control wake cancels waiting before shared read; helper joined, borrowed owner preserved",
        "limitations": ["pending shared blocking read cancellation UNSUPPORTED", "Console arbitrary binary UNSUPPORTED",
                        "uncoordinated terminal mode ownership UNSUPPORTED", "strong kill does not guarantee mode restoration"],
        "scope": "OS feasibility evidence only; not Runtime/SDK API support"}


def consume(args, report, directory):
    producer, artifact = producer_inputs(args, report)
    measured_host(args, report, directory)
    selected = probe_loader(args, report, producer)
    loader = Path(selected[0]) if selected else None
    args.artifact.chmod(args.artifact.stat().st_mode | 0o111)
    argv = ([loader] if loader else []) + [args.artifact, "--" + args.probe_mode, "--fixture-root", directory.resolve()]
    executed, stdout, stderr = run(report, directory, "suite", argv, args.timeout, expected=None)
    if executed["timed_out"]:
        report["cases"].append({"case_id": "runner.timeout", "status": "fail", "actual": {
            "timed_out": True, "exit_code": executed["exit_code"], "process_reaped": executed["exit_code"] is not None},
            "commands": [executed], "reason": "External deadline is failure, not successful native cancellation"})
        raise BuildError("Probe deadline exceeded; raw logs and supervisor cleanup retained")
    records = [json.loads(line) for line in stdout.splitlines() if line.strip()]
    if report["host"]["os"] == "Windows" and args.probe_mode == "suite":
        from m2_tty_terminal import conpty
        terminal_file = directory / "console-results.ndjson"
        executable = directory / "tty fixture.exe"
        shutil.copyfile(args.artifact, executable)
        if sha256(executable) != artifact["sha256"]:
            raise BuildError("Private ConPTY executable differs from supplied bytes")
        command, raw = conpty([str(executable.resolve()), "--console", "--result", str(terminal_file.resolve()),
                               "--gate", str(directory.resolve())], directory.resolve(), args.timeout)
        report["commands"].append(command)
        report["terminal_fixture"] = {"results_log": identity(terminal_file) if terminal_file.is_file() else None,
                                      "executable": identity(executable), "cleanup": command["cleanup"],
                                      "raw_output": identity(Path(command["stdout_log"]))}
        actions = command["actions"]
        resized = [(a["cols"], a["rows"], a["hresult"]) for a in actions if a["operation"] == "ResizePseudoConsole"]
        phases = {phase: [a["byte"] for a in actions if a["operation"] == "WriteFile" and a.get("phase") == phase and a["written"] == 1]
                  for phase in (None, "invalid", "supplementary")}
        actions_verified = resized == [(90, 31, 0), (100, 33, 0)] and phases == {
            None: list(bytes.fromhex("41e4b8ad5a")), "invalid": list(bytes.fromhex("c0afeda08051")),
            "supplementary": list(bytes.fromhex("f09f998251"))}
        report["terminal_fixture"]["actions_verified"] = actions_verified
        if terminal_file.is_file():
            for line in terminal_file.read_text(encoding="utf-8").splitlines():
                item = json.loads(line)
                item["terminal_command"] = command
                if item["case_id"] == "text.chunks" and bytes.fromhex("41e4b8adf09f99825a") not in raw:
                    item["actual"]["output_exact"] = False
                    item["status"] = "fail"
                records.append(item)
        if command["error"] or command["exit_code"] != 0 or command["timed_out"] or not all(command["cleanup"].values()) or not actions_verified:
            report["terminal_fixture"]["status"] = "fail"
            # Preserve available native observations before rejecting fixture failure.
            report["cases"].extend(records)
            raise BuildError("Real ConPTY setup/execution/cleanup failed; raw observations retained")
    collect_observations(report, records, executed, identity(args.artifact), report["host"], args.timeout)
    if stderr:
        raise BuildError("Unexpected native stderr; raw output retained")
    if sha256(args.artifact) != artifact["sha256"] or (loader and sha256(loader) != report["loader"]["sha256"]):
        raise BuildError("Supplied artifact/helper changed during execution")
    report.update(status="pass", reason="Same supplied probe bytes passed on measured host; product support and full M2 matrix remain separate")


def main():
    return probe_cli.main(
        __doc__, kind="m2-tty", output="out/m2/tty/artifacts",
        required=REQUIRED, runner=("m2_tty.py", "m2_tty_terminal.py"),
        guest_paths=("/payload/m2-tty/ape-aarch64.elf", "/payload/m2-tty/终端 空格/m2-tty.com"),
        build=build, consume=consume, inputs=producer_inputs, collect=collect_observations)


if __name__ == "__main__":
    sys.exit(main())
