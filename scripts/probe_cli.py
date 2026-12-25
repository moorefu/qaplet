# SPDX-License-Identifier: MIT
"""Shared public CLI and evidence checks for the native OS probes."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from build_ape import BuildError, identity
from evidence import parse_json
from foundation import ROOT, host_facts, now, sha256
from input_lock import consume_identity
from nightly_toolchain import write_json
from startup import ci_facts, check_ci_commit, probe_arm_loader
from workflow_support import guard_evidence_outputs


def read_original(path):
    raw = path.read_bytes()
    reference = {"path": str(path.resolve()), "size_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    return parse_json(raw.decode("utf-8")), reference


def producer_inputs(args, report, kind):
    if not args.artifact or not args.artifact.is_file() or not args.build_report or not args.build_report.is_file():
        raise BuildError("Supplied artifact and producer build report are required; no compilation on validation hosts", "blocked")
    producer, reference = read_original(args.build_report)
    consume_identity(producer, report)
    if not isinstance(producer, dict) or producer.get("report_kind") != kind or producer.get("status") != "pass":
        raise BuildError(f"Invalid or nonpassing {kind} producer report")
    artifacts = [a for a in producer["artifacts"] if a["name"] == kind]
    if len(artifacts) != 1:
        raise BuildError(f"Producer must identify exactly one {kind} artifact")
    artifact = artifacts[0]
    if sha256(args.artifact) != artifact["sha256"] or args.artifact.stat().st_size != artifact["size_bytes"]:
        raise BuildError("Artifact SHA-256/length differs from Ubuntu producer; refused before execution")
    if producer.get("scope") != "build":
        raise BuildError("A host run report cannot substitute for the Ubuntu producer report")
    if producer.get("schema_version") != 1 or not isinstance(producer.get("source"), dict) or not isinstance(producer.get("build"), dict):
        raise BuildError("Producer schema/source/build identity is missing")
    if producer.get("host", {}).get("distribution", {}).get("ID") != "ubuntu":
        raise BuildError("Probe producer must record its actual Ubuntu distribution")
    digests = (producer["source"].get("sha256"), producer["build"].get("sha256"))
    if not all(isinstance(value, str) and len(value) == 64 and set(value) <= set("0123456789abcdef") for value in digests):
        raise BuildError("Producer schema/source/build identity is missing")
    for name, payload in (("source", producer["source"].get("files")),
                          ("build", {key: value for key, value in producer["build"].items() if key != "sha256"})):
        if hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest() != producer[name]["sha256"]:
            raise BuildError("Producer " + name + " recipe digest conflicts with recorded fields")
    if artifact.get("audit", {}).get("status") != "pass" or [s.get("machine") for s in artifact.get("headers", {}).get("slices", [])] != [62, 183]:
        raise BuildError("Producer does not prove audited fat x86_64/AArch64 content")
    report.update(source=producer["source"], toolchain=producer["toolchain"], build=producer["build"],
                  producer_report=reference, artifacts=[{**artifact, "path": str(args.artifact.resolve())}])
    return producer, artifact


def import_guest(args, report, inputs, collect, suite_argv):
    if not args.guest_report or not args.guest_report.is_file():
        raise BuildError("Full-system guest evidence report is required", "blocked")
    producer, artifact = inputs(args, report)
    guest_report, reference = read_original(args.guest_report)
    check_ci_commit(producer, guest_report)
    report["guest_report"] = reference
    if guest_report.get("schema_version") != 1 or guest_report.get("report_kind") != "arm64-guest" or guest_report.get("status") != "pass":
        raise BuildError("Complete successful arm64-guest v1 transport evidence is required")
    guest, qemu = guest_report["guest"], guest_report["qemu"]
    if guest.get("os") != "Linux" or guest.get("architecture") != "aarch64" or guest.get("execution_mode") != "emulated-system" or guest.get("page_size") not in (4096, 65536):
        raise BuildError("Actual full-system Linux ARM64 4K/64K guest facts are required")
    if guest.get("page_size_alias") != guest["page_size"] or guest.get("smaps_kib") != guest["page_size"] // 1024 or not guest.get("kernel"):
        raise BuildError("Independent guest page-size/kernel observations conflict")
    execution = {"os": "Linux", "execution_arch": "aarch64", "kernel": guest["kernel"],
                 "page_size": guest["page_size"], "execution_mode": "emulated-system"}
    if args.expected_os and args.expected_os != "Linux" or args.expected_arch and args.expected_arch != "aarch64":
        raise BuildError("Guest execution identity differs from requested target")
    cleanup = guest_report["cleanup"]
    transports = [c for c in guest_report["commands"] if "-kernel" in c["argv"] and "-initrd" in c["argv"]]
    if qemu.get("guest_arch") != "aarch64" or qemu.get("acceleration") != "tcg,thread=single" or not qemu.get("machine") or not qemu.get("cpu") or not qemu.get("version"):
        raise BuildError("Full-system QEMU/TCG machine, CPU, and version identities are required")
    if len(transports) != 1 or "qemu-system-aarch64" not in Path(transports[0]["argv"][0]).name or transports[0]["exit_code"] != 0 or transports[0]["timed_out"] or not cleanup["qemu_exited"] or cleanup["timed_out"]:
        raise BuildError("Full-system guest transport/cleanup did not finish successfully")
    for name in ("kernel", "config", "rootfs", "executable", "serial_log"):
        value = qemu[name]["sha256"]
        if not isinstance(value, str) or len(value) != 64 or set(value) - set("0123456789abcdef"):
            raise BuildError("Missing QEMU/guest input SHA-256 identity: " + name)
    files = guest_report["files"]
    before = {item["guest_path"]: item["sha256"] for item in files}
    if len(before) != len(files) or guest["file_sha256"] != before or guest["file_sha256_after"] != before:
        raise BuildError("Guest payload before/after SHA-256 identities conflict")
    targets = [item for item in files if item["sha256"] == artifact["sha256"] and item["size_bytes"] == artifact["size_bytes"]]
    if len(targets) != 1:
        raise BuildError("Guest did not execute the same probe artifact as the Ubuntu producer")
    target = targets[0]["guest_path"]
    suites = [case for case in guest_report["cases"] if target in case["argv"] and "--suite" in case["argv"]]
    if len(suites) != 1:
        raise BuildError("Exactly one actual probe suite command is required")
    suite = suites[0]
    loader = suite["argv"][0]
    if suite["argv"] != suite_argv(loader, target) or loader not in before:
        raise BuildError("Guest probe must use explicit loader/program argv with no shell")
    expected_loader = probe_arm_loader(producer, guest["page_size"])["sha256"]
    if before[loader] != expected_loader:
        raise BuildError("Guest loader differs from producer's derived portable helper")
    if suite["status"] != "pass" or suite["exit_code"] != 0 or suite["actual"]["exit_code"] != 0 or suite["actual"]["stderr"]:
        raise BuildError("Guest probe command did not return a clean success")
    paths = {}
    for kind in ("stdout", "stderr"):
        entry = suite[kind + "_log"]
        path = args.guest_report.parent / "evidence" / guest_report["report_id"] / Path(entry["path"]).name
        if not path.is_file():
            raise BuildError("Guest raw " + kind + " evidence is missing", "blocked")
        raw = path.read_bytes()
        if (hashlib.sha256(raw).hexdigest() != entry["sha256"] or len(raw) != entry["size_bytes"]
                or raw.decode("utf-8") != suite["actual"][kind]):
            raise BuildError("Guest raw " + kind + " log differs from reported bytes")
        paths[kind] = str(path.resolve())
    records = [parse_json(line) for line in suite["actual"]["stdout"].splitlines() if line.strip()]
    report.update(validation_host=report["host"], validation_ci=report["ci"], host=guest_report["host"],
                  ci=guest_report.get("ci"), guest=guest, qemu=qemu, transport_commands=guest_report["commands"],
                  transport_cleanup=cleanup, loader={"guest_path": loader, "sha256": before[loader]},
                  process_fixture={"guest_path": target, "sha256": artifact["sha256"]},
                  validation_started_at=report["started_at"],
                  guest_execution_window={"started_at": guest_report["started_at"], "finished_at": guest_report["finished_at"]})
    event = {"argv": suite["argv"], "cwd": "guest:/", "started_at": suite["started_at"], "finished_at": suite["finished_at"],
             "timeout_seconds": suite["timeout_seconds"], "exit_code": 0, "timed_out": False,
             "stdout_log": paths["stdout"], "stderr_log": paths["stderr"], "guest_report": report["guest_report"]}
    collect(report, records, event, identity(args.artifact), execution, suite["timeout_seconds"])
    report.update(status="pass", reason="Same-artifact full-system guest probe observations validated; no native hardware claim")


def guest_manifest(args, report, inputs, paths, suite_argv):
    producer, artifact = inputs(args, report)
    if not args.manifest or not args.loader or not args.loader.is_file():
        raise BuildError("Guest manifest output and supplied ARM64 loader are required", "blocked")
    loader = identity(args.loader)
    expected_loader = probe_arm_loader(producer, args.page_size)["sha256"]
    if loader["sha256"] != expected_loader:
        raise BuildError("Guest loader SHA-256 differs from producer's supplied/locked ARM64 helper")
    arm = next(item for item in artifact["headers"]["slices"] if item["machine"] == 183)
    if not all(load["alignment"] >= args.page_size and (load["virtual_address"] - load["offset"]) % args.page_size == 0 for load in arm["load_segments"]):
        raise BuildError("Producer ARM64 LOAD layout is not proven for the requested guest page size", "blocked")
    guest_loader, guest_program = paths
    payload = {"schema_version": 1, "page_size": args.page_size,
               "files": [{**loader, "guest_path": guest_loader}, {**identity(args.artifact), "guest_path": guest_program}],
               "commands": [{"case_id": report["report_kind"] + ".suite", "argv": suite_argv(guest_loader, guest_program),
                             "expected_exit_code": 0, "expected_stderr": ""}]}
    write_json(args.manifest, payload)
    report.update(status="pass", reason="Same-byte Unicode/space probe guest payload exported; guest execution not performed",
                  manifest=identity(args.manifest), loader=loader)


def main(description, *, kind, output, required, runner, guest_paths,
         build, consume, inputs, collect, modes=("suite", "hang"),
         suite_argv=lambda loader, program: [loader, program, "--suite"]):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("operation", choices=("build", "run", "import-guest", "guest-manifest"))
    for option in ("artifact", "build-report", "guest-report", "manifest", "loader", "loader-dir", "loader-manifest"):
        parser.add_argument("--" + option, type=Path)
    parser.add_argument("--page-size", type=int, choices=(4096, 65536), default=65536)
    parser.add_argument("--toolchain-cache", type=Path, default=ROOT / ".cache/toolchains/cosmocc")
    parser.add_argument("--helper-source-cache", type=Path, default=ROOT / ".cache/sources/ape-loader")
    parser.add_argument("--build-dir", type=Path, default=ROOT / ".cache/build")
    parser.add_argument("--output-dir", type=Path, default=ROOT / output)
    help_text = "hang is the deadline negative fixture"
    if "connect-error-ready" in modes:
        help_text += ". connect-error-ready gates real connect completion before the error observation"
    parser.add_argument("--probe-mode", choices=modes, default="suite",
                        help=help_text)
    parser.add_argument("--expected-os", choices=("Linux", "Windows", "Darwin"))
    parser.add_argument("--expected-arch", choices=("x86_64", "aarch64"))
    parser.add_argument("--runner-label")
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--compile-timeout", type=int, default=300)
    parser.add_argument("--cflag", action="append", default=[])
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.timeout <= 300 or not 1 <= args.compile_timeout <= 900:
        parser.error("timeout outside allowed bounds")
    args.report = args.report.resolve()
    try:
        if args.manifest and args.manifest.resolve() == args.report:
            raise ValueError("Manifest and report must have separate output paths")
        guard_evidence_outputs([args.report, args.manifest],
                               [path for path in (args.build_report, args.guest_report, args.loader_manifest) if path],
                               files=[args.artifact, args.loader])
    except (OSError, ValueError) as error:
        print(json.dumps({"status": "fail", "reason": str(error)}))
        return 1
    directory = args.report.parent / "evidence" / str(uuid.uuid4())
    directory.mkdir(parents=True)
    report = {"schema_version": 1, "report_kind": kind, "report_id": directory.name,
              "scope": {"build": "build", "run": "host", "import-guest": "guest", "guest-manifest": "manifest"}[args.operation],
              "started_at": now(), "finished_at": None, "status": "not_run", "product_support_verified": False,
              "reason": "", "host": host_facts(), "ci": ci_facts(), "qemu": None, "source": None,
              "toolchain": None, "build": None, "artifacts": [], "cases": [], "commands": [],
              "input_reports": {}, "evidence_directory": str(directory)}
    report["required_cases"] = sorted(required) if args.operation in ("run", "import-guest") else []
    report["runner"] = [identity(ROOT / "scripts" / name) for name in (*runner, "probe_cli.py", "startup.py")]
    report["requested_host"] = {"os": args.expected_os, "arch": args.expected_arch, "runner_label": args.runner_label}
    try:
        if args.operation in ("run", "build") and (args.expected_os and args.expected_os != report["host"]["os"] or args.expected_arch and args.expected_arch != report["host"]["execution_arch"]):
            raise BuildError("Actual host OS/execution architecture differs from scheduled target")
        if args.operation == "run":
            consume(args, report, directory)
        elif args.operation == "import-guest":
            import_guest(args, report, inputs, collect, suite_argv)
        elif args.operation == "guest-manifest":
            guest_manifest(args, report, inputs, guest_paths, suite_argv)
        else:
            build(args, report, directory)
    except BuildError as error:
        report.update(status=error.status, reason=str(error))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        report.update(status="fail", reason=str(error))
    report["finished_at"] = now()
    if "guest_execution_window" in report:
        report["validation_finished_at"] = report["finished_at"]
        report.update(report["guest_execution_window"])
    if not report["cases"] and report["status"] != "pass":
        report["cases"].append({"case_id": kind + "." + args.operation, "status": report["status"],
                                "reason": report["reason"], "commands": report["commands"],
                                "started_at": report["started_at"], "finished_at": report["finished_at"]})
    write_json(args.report, report)
    print(json.dumps({"status": report["status"], "reason": report["reason"], "report": str(args.report)}))
    return {"pass": 0, "fail": 1, "blocked": 2}[report["status"]]
