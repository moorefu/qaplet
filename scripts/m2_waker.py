#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Ubuntu producer and same-byte consumer for real M2 waker/socket OS probes."""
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
        raise BuildError("M2 waker/socket artifacts are built on Ubuntu only", "blocked")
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
    source = ROOT / "tests/native/m2_waker.c"
    recipe_files = [source, *(ROOT / "scripts" / name for name in
        ("m2_waker.py", "probe_cli.py", "build_ape.py", "ape_helpers.py", "native_toolchain.py", "foundation.py", "evidence.py", "nightly_toolchain.py", "workflow_support.py"))]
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
    environment["BUILDLOG"] = str(output / "m2-waker.build-commands.log")
    own = work / source.name
    shutil.copyfile(source, own)
    flags = ["-Os", "-D_GNU_SOURCE", "-ffile-prefix-map=" + str(work) + "=build", *args.cflag]
    report["build"] = {"flags": flags, "recipe_files": files,
                       "portable_helpers_sha256": helpers["sha256"],
                       "toolchain_lock_sha256": report["toolchain_lock"]["sha256"],
                       "native_helpers_sha256": report["native_toolchain"]["helper_set_sha256"],
                       "resource_order": ["ape-x86_64.elf", "ape-aarch64.elf", "ape-m1.c", "x86_64 ELF", "aarch64 ELF"],
                       "source_date_epoch": 0, "libc_source": report["toolchain"]["libc_source"]}
    report["build"]["sha256"] = hashlib.sha256(json.dumps(report["build"], sort_keys=True).encode()).hexdigest()
    run(report, directory, "m2-waker-compile", [tree / "bin/cosmocc", *flags, "-c", own, "-o", work / "m2-waker.o"],
        args.compile_timeout, work, environment)
    link_portable(args, report, directory, tree, helpers, "m2-waker", [work / "m2-waker.o"], work / "m2-waker.com",
                  work, environment, libraries=("-lpthread",))
    publish_ape(work, output, "m2-waker", helpers, ape_helpers.source_cache(args.helper_source_cache.resolve()))
    report["distributed_helpers"] = [identity(output / "ape-aarch64.elf")]
    artifact = audit(args, report, directory, tree, "m2-waker", output)
    artifact["build_commands"] = identity(output / "m2-waker.build-commands.log")
    report["artifacts"].append(artifact)
    if files != [identity(path) for path in recipe_files]:
        raise BuildError("Probe source/recipe changed during build; artifact cannot be signed off")
    verify_inputs(args, report, directory, source=False, stage="after")
    recheck(report["native_toolchain"], original, component("cosmocc"))
    report.update(status="pass", reason="Independent M2 waker/socket fat APE built and audited on Ubuntu; run evidence is separate")


def producer_inputs(args, report):
    producer, artifact = probe_cli.producer_inputs(args, report, "m2-waker")
    if args.operation == "run":
        check_ci_commit(producer, report)
    return producer, artifact


REQUIRED = {"facts", "waker.before-check", "waker.prepared", "waker.blocked",
            "waker.coalesced", "waker.redundant", "waker.cancel", "waker.close-before-notify",
            "waker.notify-before-close", "waker.control-failure", "waker.cleanup",
            "socket.connect", "socket.readiness", "socket.halfclose", "socket.eof",
            "socket.connect-error", "socket.invalid", "socket.reuse", "socket.cleanup"}


def matches_contract(record, execution):
    actual = record.get("actual")
    if not isinstance(actual, dict) or record.get("status") != "pass":
        return False
    case = record["case_id"]
    if case == "facts":
        os_match = str(actual.get("os", "")).startswith("Windows") if execution["os"] == "Windows" else actual.get("os") == execution["os"]
        return (os_match and actual.get("probe") == "m2-waker" and actual.get("arch") == execution["execution_arch"]
                and actual.get("page_size") == execution["page_size"] and actual.get("helper_limit") == 1)
    expected = {
        "waker.before-check": {"accepted": 1, "observed": 1, "joined": True},
        "waker.prepared": {"empty_check": 0, "accepted": 1, "observed": 1, "poll": 1, "joined": True},
        "waker.blocked": {"accepted": 1, "observed": 1, "poll": 1, "poll_calls": 1, "timeout_ms": -1, "joined": True},
        "waker.coalesced": {"accepted": 1000, "observed": 1000, "signal_bytes": 1, "drained_bytes": 1,
                            "extra_poll": 0, "joined": True, "closed": True},
        "waker.redundant": {"send": 1, "poll": 1, "observed": 0, "drained_bytes": 1, "extra_poll": 0, "closed": True},
        "waker.cancel": {"accepted": 1, "observed": 1, "poll": 1, "cancel_seen": True, "joined": True},
        "waker.close-before-notify": {"accepted": 0, "closed": True, "joined": True},
        "waker.notify-before-close": {"accepted": 1, "closed": True, "joined": True},
        "waker.control-failure": {"accepted": 1, "observed": 1, "send": -1, "control_failed": True, "fault_fixture": "closed-notify-descriptor"},
        "waker.cleanup": {"all_descriptors_closed": True, "threads_joined": 7, "live_helpers": 0},
        "socket.connect": {"nonblocking": True, "connected": True, "socket_error": 0},
        "socket.readiness": {"empty_poll": 0, "send": 1, "poll": 1, "readable": True, "read": 1, "byte": 83},
        "socket.halfclose": {"shutdown": 0, "poll": 1, "eof": 0, "reverse_send": 1, "reverse_read": 1, "byte": 82},
        "socket.eof": {"peer_closed": True, "poll": 1, "eof": 0},
        "socket.connect-error": {"connection_failed": True},
        "socket.invalid": {"invalid_observed": True},
        "socket.reuse": {"same_descriptor": True, "read": 1, "byte": 78},
        "socket.cleanup": {"all_descriptors_closed": True},
    }.get(case)
    if expected is None or any(actual.get(key) != value for key, value in expected.items()):
        return False
    if case == "waker.blocked":
        return (actual.get("elapsed_ms", -1) >= 80 and actual.get("gate_deadline_ms") == 100
                and actual.get("usage_measured") is True and actual.get("process_cpu_us", -1) >= 0
                and actual.get("maxrss_raw", -1) >= 0)
    if case == "waker.control-failure":
        return actual.get("errno", 0) != 0
    if case == "socket.connect-error":
        return (actual.get("connect") == -1 and actual.get("socket_error", 0) != 0
                and (actual.get("poll") == 1 or actual.get("select", 0) > 0))
    return True


def collect_observations(report, records, executed, artifact, execution, timeout):
    report["execution"] = {key: execution[key] for key in ("os", "execution_arch", "kernel", "page_size", "execution_mode")}
    ids = [record["case_id"] for record in records]
    for record in records:
        if record["status"] not in ("pass", "fail", "blocked"):
            raise BuildError("Unknown probe status; limitations cannot replace required execution")
        if not matches_contract(record, execution):
            record = {**record, "status": "fail", "reason": "Observed native result does not satisfy the probe contract"}
        kind = "normal-os-probe"
        if record["case_id"] == "waker.control-failure":
            kind = "controlled-system-fault"
        elif record["case_id"] == "socket.connect-error" and record["actual"].get("completion_gate"):
            kind = "controlled-system-order"
        report["cases"].append({**record, "artifact": artifact, "commands": [executed],
                                "execution_kind": kind,
                                "started_at": executed["started_at"], "finished_at": executed["finished_at"],
                                "timeout_seconds": timeout, "exit_code": executed["exit_code"]})
    missing = REQUIRED - set(ids)
    for case in sorted(missing):
        report["cases"].append({"case_id": case, "status": "not_run", "actual": None, "commands": [],
                                "reason": "Required native observation missing"})
    if missing or len(ids) != len(set(ids)) or set(ids) - REQUIRED:
        raise BuildError("Probe returned missing/duplicate/unexpected cases; raw evidence retained")
    if executed["exit_code"] != 0 or executed["timed_out"] or any(case["status"] != "pass" for case in report["cases"]):
        raise BuildError("Real OS probe did not complete every required case")
    report["backend_evidence"] = {
        "waker": "nonblocking loopback TCP pair; owner poll; state published under mutex before signal",
        "socket_wait": "owner poll for connected readiness; failed-connect poll and explicit select observation retained separately",
        "helper_limit": 1, "cancellation": "cooperative state publication plus socket wake; join before close",
        "already_waiting_observation": "condition handoff then timed notification gate; one infinite poll measured >=80ms",
        "scope": "OS feasibility evidence only; does not prove Runtime generation filtering or product APIs"}
    failed_connect = next(record["actual"] for record in records if record["case_id"] == "socket.connect-error")
    report["backend_evidence"]["failed_connect_wait"] = "poll" if failed_connect["poll"] == 1 else "select; poll did not report completion within its recorded deadline"
    report["backend_evidence"]["failed_connect_select_api"] = "Cosmopolitan select wrapper; native Winsock select fd sets are a separate observation"
    report["backend_evidence"]["socket_error_domain"] = "Raw getsockopt(SO_ERROR) output is retained separately from syscall errno; no numeric-domain inference"


def consume(args, report, directory):
    producer, artifact = producer_inputs(args, report)
    measured_host(args, report, directory)
    selected = probe_loader(args, report, producer)
    loader = Path(selected[0]) if selected else None
    args.artifact.chmod(args.artifact.stat().st_mode | 0o111)
    argv = ([loader] if loader else []) + [args.artifact, "--" + args.probe_mode]
    executed, stdout, stderr = run(report, directory, "suite", argv, args.timeout, expected=None)
    if executed["timed_out"]:
        report["cases"].append({"case_id": "runner.timeout", "status": "fail", "actual": {
            "timed_out": True, "exit_code": executed["exit_code"], "process_reaped": executed["exit_code"] is not None},
            "commands": [executed], "reason": "External deadline is failure, not successful native cancellation"})
        raise BuildError("Probe deadline exceeded; raw logs and supervisor cleanup retained")
    records = [json.loads(line) for line in stdout.splitlines() if line.strip()]
    collect_observations(report, records, executed, identity(args.artifact), report["host"], args.timeout)
    if stderr:
        raise BuildError("Unexpected native stderr; raw output retained")
    if sha256(args.artifact) != artifact["sha256"] or (loader and sha256(loader) != report["loader"]["sha256"]):
        raise BuildError("Supplied artifact/helper changed during execution")
    report.update(status="pass", reason="Same supplied probe bytes passed on measured host; product support and full M2 matrix remain separate")


def main():
    return probe_cli.main(
        __doc__, kind="m2-waker", output="out/m2/waker/artifacts",
        required=REQUIRED, runner=("m2_waker.py",),
        guest_paths=("/payload/ape-aarch64.elf", "/payload/进程 空格/native io.com"),
        build=build, consume=consume, inputs=producer_inputs, collect=collect_observations,
        modes=("suite", "hang", "connect-error-ready"))


if __name__ == "__main__":
    sys.exit(main())
