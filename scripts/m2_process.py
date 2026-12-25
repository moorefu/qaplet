#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Ubuntu producer and same-byte consumer for real M2 process/inheritance OS probes."""
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import shutil
import sys
import struct
import tempfile
import ape_helpers
import m2_process_pe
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
        raise BuildError("M2 process/inheritance artifacts are built on Ubuntu only", "blocked")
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
    source = ROOT / "tests/native/m2_process.c"
    recipe_files = [source, ROOT / "tests/native/m2_process_winchild.c", *(ROOT / "scripts" / name for name in
        ("m2_process.py", "m2_process_pe.py", "probe_cli.py", "build_ape.py", "ape_helpers.py", "native_toolchain.py", "foundation.py", "evidence.py", "nightly_toolchain.py", "workflow_support.py"))]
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
    environment["BUILDLOG"] = str(output / "m2-process.build-commands.log")
    own = work / source.name
    shutil.copyfile(source, own)
    flags = ["-Os", "-D_GNU_SOURCE", "-ffile-prefix-map=" + str(work) + "=build", *args.cflag]
    report["build"] = {"flags": flags, "recipe_files": files,
                       "portable_helpers_sha256": helpers["sha256"],
                       "toolchain_lock_sha256": report["toolchain_lock"]["sha256"],
                       "native_helpers_sha256": report["native_toolchain"]["helper_set_sha256"],
                       "resource_order": ["ape-x86_64.elf", "ape-aarch64.elf", "ape-m1.c", "x86_64 ELF", "aarch64 ELF"],
                       "source_date_epoch": 0, "libc_source": report["toolchain"]["libc_source"]}
    report["build"]["windows_child"] = {"format": "fixed-base freestanding Windows x64 PE", "crt": False,
        "imports": m2_process_pe.IMPORTS, "image_base": m2_process_pe.BASE,
        "flags": ["-Os", "-mcmodel=large", "-mabi=ms", "-ffreestanding", "-fno-builtin", "-fno-stack-protector", "-fno-pie", "-fno-asynchronous-unwind-tables", "-mno-red-zone"]}
    report["build"]["sha256"] = hashlib.sha256(json.dumps(report["build"], sort_keys=True).encode()).hexdigest()
    run(report, directory, "m2-process-compile", [tree / "bin/cosmocc", *flags, "-c", own, "-o", work / "m2-process.o"],
        args.compile_timeout, work, environment)
    link_portable(args, report, directory, tree, helpers, "m2-process", [work / "m2-process.o"], work / "m2-process.com",
                  work, environment, libraries=("-lpthread",))
    publish_ape(work, output, "m2-process", helpers, ape_helpers.source_cache(args.helper_source_cache.resolve()))
    report["distributed_helpers"] = [identity(output / "ape-aarch64.elf")]
    artifact = audit(args, report, directory, tree, "m2-process", output)
    artifact["build_commands"] = identity(output / "m2-process.build-commands.log")
    report["artifacts"].append(artifact)
    child_source = work / "m2_process_winchild.c"
    shutil.copyfile(ROOT / "tests/native/m2_process_winchild.c", child_source)
    run(report, directory, "windows-child-compile", [tree / "bin/x86_64-linux-cosmo-gcc", *report["build"]["windows_child"]["flags"], "-c", child_source, "-o", work / "winchild.o"], args.compile_timeout, work, environment)
    run(report, directory, "windows-child-link", [tree / "bin/x86_64-linux-cosmo-ld", "-Ttext=0x140001000", "-e", "entry", *m2_process_pe.link_flags(), work / "winchild.o", "-o", work / "winchild.elf"], args.compile_timeout, work, environment)
    run(report, directory, "windows-child-binary", [tree / "bin/x86_64-linux-cosmo-objcopy", "-O", "binary", "-j", ".text", "-j", ".rodata", work / "winchild.elf", work / "winchild.bin"], args.compile_timeout, work, environment)
    entry = struct.unpack_from("<Q", (work / "winchild.elf").read_bytes(), 24)[0]
    m2_process_pe.package(work / "winchild.bin", output / "m2-process-winchild.exe", entry - m2_process_pe.BASE - 0x1000)
    report["windows_child"] = {**identity(output / "m2-process-winchild.exe"), "os": "Windows", "arch": "x86_64", "libc_startup": False}
    if files != [identity(path) for path in recipe_files]:
        raise BuildError("Probe source/recipe changed during build; artifact cannot be signed off")
    verify_inputs(args, report, directory, source=False, stage="after")
    recheck(report["native_toolchain"], original, component("cosmocc"))
    report.update(status="pass", reason="Independent M2 process/inheritance fat APE built and audited on Ubuntu; run evidence is separate")


def producer_inputs(args, report):
    producer, artifact = probe_cli.producer_inputs(args, report, "m2-process")
    if report["host"]["os"] == "Windows" and args.operation == "run":
        child = args.artifact.resolve().parent / "m2-process-winchild.exe"
        expected = producer.get("windows_child", {})
        if not child.is_file() or sha256(child) != expected.get("sha256") or child.stat().st_size != expected.get("size_bytes"):
            raise BuildError("Supplied native Windows child SHA-256/length differs from Ubuntu producer")
        report["windows_child"] = {**expected, "path": str(child)}
    if args.operation == "run":
        check_ci_commit(producer, report)
    return producer, artifact


REQUIRED = {"facts", "process.path", "process.argv-env-cwd", "process.pipe", "process.inherit",
            "process.ignore", "process.eof-before-exit", "process.exit-before-eof", "process.inheritance",
            "process.kill-reap", "process.missing", "process.bad-cwd", "process.cleanup"}
WINDOWS_REQUIRED = {"process.posix-spawn-difference", "process.native-environment",
                    "process.native-kill-reap", "process.native-create-failure", "process.native-inheritance-control"}


def matches_contract(record, execution):
    actual = record.get("actual")
    if not isinstance(actual, dict) or record.get("status") != "pass":
        return False
    if record["case_id"] == "facts":
        os_match = str(actual.get("os", "")).startswith("Windows") if execution["os"] == "Windows" else actual.get("os") == execution["os"]
        return (os_match and actual.get("probe") == "m2-process" and actual.get("arch") == execution["execution_arch"]
                and actual.get("page_size") == execution["page_size"])
    expected = {
        "process.path": {"same_bytes": True, "unicode_space_executable": True, "unicode_space_cwd": True},
        "process.argv-env-cwd": {("CreateProcess" if execution["os"] == "Windows" else "posix_spawn"): True if execution["os"] == "Windows" else 0,
                                 "argv_exact": True, "environment_replaced": True, "environment_count": 2,
                                 "cwd_exact": True, "explicit_path": True, "shell": False, "exit_status": 37, "reaped": True},
        "process.pipe": {"stdin_bytes": 5, "stdout_bytes": 5, "stderr_bytes": 4, "binary_exact": True,
                         "stdout_eof": True, "stderr_eof": True, "reaped": True},
        "process.inherit": {"posix_spawn": 0, "authorized_stdio": 3, "stdin_bytes": 5, "stdout_bytes": 5,
                            "binary_exact": True, "parent_stdio_restored": True, "reaped": True},
        "process.ignore": {"posix_spawn": 0, "exit_status": 43, "stdin_eof": True, "output_discarded": True, "managed_pipe_count": 0, "reaped": True},
        "process.eof-before-exit": {"posix_spawn": 0, "stdout_eof": True, "stderr_eof": True, "running_after_eof": True, "gate_released": True, "exit_status": 41, "reaped": True},
        "process.exit-before-eof": {"posix_spawn": 0, "reaped_before_drain": True, "stdout_after_reap": 4, "stderr_after_reap": 4, "stdout_eof": True, "stderr_eof": True, "exit_status": 42},
        "process.inheritance": {"posix_spawn": 0, "fixture_file": True, "fixture_socket": True, "fixture_extra_fd": 197,
            "waker_kind": "pipe", "waker_eof_while_child_running": True, "child_observed_running": True,
            "unexpected_descriptors": 0, "cosmo_startup_trace_duplicate_closed_or_absent": True, "authorized_stdio": 3, "reaped": True},
        "process.kill-reap": {"posix_spawn": 0, "ready_gate": True, "observed_running": True, "kill": 0,
            "reaped": True, "repeat_wait": -1, "repeat_wait_echild": True, "direct_child_only": True},
        "process.missing": {"posix_spawn": 2, "expected_errno": 2, "pid": -1, "no_child": True},
        "process.bad-cwd": {"posix_spawn": 2, "expected_errno": 2, "pid": -1, "no_child": True},
        "process.cleanup": {"all_descriptors_closed": True, "temporary_files_removed": True, "live_direct_children": 0},
        "process.posix-spawn-difference": {"posix_spawn": 0, "argv_exact": True, "environment_replaced": False, "cwd_exact": True, "exit_status": 37, "reaped": True},
        "process.native-environment": {"application_environment_exact": True, "os_environment_count": 2,
            "libc_startup": False, "explicit_handle_count": 3, "sentinel_inherited": False, "stdin_bytes": 5,
            "stdout_bytes": 5, "stderr_bytes": 4, "binary_exact": True, "process_handles_closed": True, "sentinel_identity": "volume+file-index"},
        "process.native-inheritance-control": {"CreateProcess": True, "winerror": 0, "deliberately_inherited_sentinel": True,
            "sentinel_identity_detected": True, "native_exit_code": 44, "native_wait": 0, "process_handles_closed": True},
        "process.native-kill-reap": {"CreateProcess": True, "create_winerror": 0, "ready_gate": True,
            "observed_running": True, "TerminateProcess": True, "native_exit_code": 0xD00D, "native_wait": 0,
            "reaped": True, "process_handles_closed": True, "after_close_wait": 0xFFFFFFFF, "after_close_winerror": 6, "direct_child_only": True},
        "process.native-create-failure": {"CreateProcess": False, "no_child": True},
    }.get(record["case_id"])
    if expected is None or not all(actual.get(key) == value for key, value in expected.items()):
        return False
    if record["case_id"] == "process.posix-spawn-difference":
        return (actual.get("environment_count", 0) > 2 and "_COSMO_" in actual.get("environment_names", "")
                and actual.get("os_environment_count", 0) >= 2 and actual.get("protocol_environment_count", 0) > 0
                and isinstance(actual.get("libc_generated_names"), str) and isinstance(actual.get("os_only_names"), str))
    if record["case_id"] == "process.native-create-failure":
        return actual.get("winerror") in (2, 3)
    if record["case_id"] == "process.kill-reap":
        return (actual.get("native_signaled") is True and actual.get("native_signal") == 9
                and isinstance(actual.get("raw_wait_status"), int) and actual.get("repeat_wait_errno", 0) != 0)
    return True


def collect_observations(report, records, executed, artifact, execution, timeout):
    report["execution"] = {key: execution[key] for key in ("os", "execution_arch", "kernel", "page_size", "execution_mode")}
    ids = [record["case_id"] for record in records]
    for record in records:
        if not matches_contract(record, execution):
            record = {**record, "status": "fail", "reason": "Observed native result does not satisfy the probe contract"}
        report["cases"].append({**record, "artifact": artifact, "commands": [executed],
                                "execution_kind": "controlled-inheritance-fixture" if record["case_id"] == "process.native-inheritance-control" else "normal-os-probe", "started_at": executed["started_at"],
                                "finished_at": executed["finished_at"], "timeout_seconds": timeout, "exit_code": executed["exit_code"]})
    required = REQUIRED | (WINDOWS_REQUIRED if execution["os"] == "Windows" else set())
    report["required_cases"] = sorted(required)
    missing = required - set(ids)
    for case in sorted(missing):
        report["cases"].append({"case_id": case, "status": "not_run", "actual": None, "commands": [],
                                "reason": "Required native observation missing"})
    if missing or len(ids) != len(set(ids)) or set(ids) - required:
        raise BuildError("Probe returned missing/duplicate/unexpected cases; raw evidence retained")
    if executed["exit_code"] != 0 or executed["timed_out"] or any(case["status"] != "pass" for case in report["cases"]):
        raise BuildError("Real OS probe did not complete every required case")
    report["backend_evidence"] = {
        "scope": "OS feasibility evidence only; no Runtime API, process-tree or graceful-termination claim",
        "posix_spawn": "Explicit executable and cwd file actions; full envp; close all owned bounded fixture descriptors after authorized stdio dup2",
        "windows_environment": "CreateProcess Unicode environment block and exactly three STARTUPINFOEX handles; freestanding Ubuntu-built child proves actual app environment; posix_spawn difference retained" if execution["os"] == "Windows" else None,
        "controlled_child_stdio": "Child explicitly closes its pinned-libc startup trace OS duplicate before EOF; closing fd 2 alone did not end stderr in the retained failed experiment",
        "exit_eof": "EOF observed while child waits on input gate; separate child reaped before four-byte output drain",
        "cancellation": "Ready handshake, direct-child force termination, wait and repeat native/POSIX observation; no timing sleep"}


def consume(args, report, directory):
    producer, artifact = producer_inputs(args, report)
    measured_host(args, report, directory)
    selected = probe_loader(args, report, producer)
    loader = Path(selected[0]) if selected else None
    args.artifact.chmod(args.artifact.stat().st_mode | 0o111)
    argv = ([loader] if loader else []) + [args.artifact, "--" + args.probe_mode]
    if loader:
        argv += ["--launcher", loader]
    if report["host"]["os"] == "Windows":
        argv += ["--native-child", Path(report["windows_child"]["path"])]
    # A Windows host need not have the literal POSIX /tmp directory. The
    # controller owns an independent host temporary root, including on early
    # native setup failure; the probe owns its mkdtemp child inside that root.
    root = None
    try:
        with tempfile.TemporaryDirectory(prefix="qaplet-m2-process-") as temporary:
            root = Path(temporary).resolve()
            report["temporary_fixture"] = {"root": str(root), "created_before_execution": root.is_dir(),
                                           "removed_after_execution": False}
            argv += ["--fixture-root", root]
            executed, stdout, stderr = run(report, directory, "suite", argv, args.timeout, expected=None)
    finally:
        if root is not None:
            report["temporary_fixture"]["removed_after_execution"] = not root.exists()
    if executed["timed_out"]:
        report["cases"].append({"case_id": "runner.timeout", "status": "fail", "actual": {
            "timed_out": True, "exit_code": executed["exit_code"], "process_reaped": executed["exit_code"] is not None},
            "commands": [executed], "reason": "External deadline is failure, not successful native cancellation"})
        raise BuildError("Probe deadline exceeded; raw logs and supervisor cleanup retained")
    records = [json.loads(line) for line in stdout.splitlines() if line.strip()]
    collect_observations(report, records, executed, identity(args.artifact), report["host"], args.timeout)
    actual = next(record["actual"] for record in records if record["case_id"] == "process.path")
    observed = bytes.fromhex(actual["temporary_directory_hex"]).decode("utf-8").replace("\\", "/")
    if report["host"]["os"] == "Windows" and len(observed) > 3 and observed[0] == "/" and observed[2] == "/":
        observed = observed[1] + ":" + observed[2:]
    if Path(observed).parent != root or not report["temporary_fixture"]["removed_after_execution"]:
        raise BuildError("Native fixture did not use and release the independent supplied host temporary root")
    if stderr:
        raise BuildError("Unexpected native stderr; raw output retained")
    if sha256(args.artifact) != artifact["sha256"] or (loader and sha256(loader) != report["loader"]["sha256"]):
        raise BuildError("Supplied artifact/helper changed during execution")
    if report.get("windows_child") and sha256(Path(report["windows_child"]["path"])) != report["windows_child"]["sha256"]:
        raise BuildError("Supplied Windows child changed during execution")
    report.update(status="pass", reason="Same supplied probe bytes passed on measured host; product support and full M2 matrix remain separate")


def guest_argv(loader, program):
    return [loader, program, "--suite", "--launcher", loader, "--fixture-root", "/tmp"]


def main():
    return probe_cli.main(
        __doc__, kind="m2-process", output="out/m2/process/artifacts",
        required=REQUIRED, runner=("m2_process.py",),
        guest_paths=("/payload/m2-process/ape-aarch64.elf", "/payload/m2-process/进程 空格/m2-process.com"),
        build=build, consume=consume, inputs=producer_inputs, collect=collect_observations, suite_argv=guest_argv)


if __name__ == "__main__":
    sys.exit(main())
