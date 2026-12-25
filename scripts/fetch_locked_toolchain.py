#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Explicitly acquire the exact GitHub Release or Actions ZIP named by the lock.

This bootstrap is separate from the offline build. An expired/unavailable
upstream artifact fails without choosing a rolling channel or rewriting a lock.
GH_TOKEN is sent to curl on stdin, never in argv, JSON, or command logs.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

from input_lock import attach
from foundation import ROOT, host_facts, now, sha256
from nightly_toolchain import RELEASE_API, validate_lock, write_json
from workflow_support import guard_evidence_outputs


def download_request(source):
    if source["provider"] == "github-release":
        # Public, immutable-by-digest input. Never forward CI credentials.
        return (f"{RELEASE_API}/releases/assets/{source['github']['asset_id']}",
                b"Accept: application/octet-stream\n", None)
    if source["provider"] != "github-actions":
        raise ValueError("Expected a fixed GitHub Release or Actions artifact")
    token = os.environ.get("GH_TOKEN")
    if not token:
        raise PermissionError("Explicit GitHub artifact acquisition requires GH_TOKEN in the environment")
    if "\r" in token or "\n" in token:
        raise ValueError("Invalid authentication token format")
    return source["url"], ("Authorization: Bearer " + token + "\nAccept: application/vnd.github+json\n").encode(), token


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, default=ROOT / "toolchains/cosmocc.lock.json")
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=900)
    args = parser.parse_args()
    if not 1 <= args.timeout <= 1800:
        parser.error("--timeout must be between 1 and 1800 seconds")
    try:
        guard_evidence_outputs([args.report], [], roots=[ROOT / "toolchains", ROOT / ".cache"],
                               files=[args.archive, args.lock])
    except ValueError as error:
        parser.error(str(error))
    args.archive, args.report = args.archive.absolute(), args.report.resolve()
    directory = args.report.parent / "evidence" / str(uuid.uuid4())
    directory.mkdir(parents=True)
    report = {"schema_version": 1, "report_kind": "locked-nightly-download", "report_id": directory.name,
              "started_at": now(), "status": "fail", "m0_core_status": "not_run", "commands": [],
              "artifact": None, "reason": "", "lock_sha256": None}
    report.update(host=host_facts(), ci=None, qemu=None, build=None, toolchain=None)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        report["ci"] = {key: os.environ.get(value) for key, value in {
            "run_id": "GITHUB_RUN_ID", "run_attempt": "GITHUB_RUN_ATTEMPT", "workflow": "GITHUB_WORKFLOW",
            "commit": "GITHUB_SHA", "runner_os": "RUNNER_OS", "runner_arch": "RUNNER_ARCH",
            "runner_name": "RUNNER_NAME", "image_os": "ImageOS", "image_version": "ImageVersion"}.items()}
    partial = args.archive.with_name(args.archive.name + "." + directory.name + ".partial")
    try:
        lock = attach(report, "fetch").component("cosmocc", args.lock)
        validate_lock(lock)
        report["lock_sha256"] = sha256(args.lock)
        if lock["source"]["provider"] == "github-release":
            report["report_kind"] = "locked-release-download"
        report["source"] = lock["source"]
        if args.archive.is_symlink() or args.archive.exists() and not args.archive.is_file():
            raise ValueError("Expected a regular locked archive")
        if not args.archive.exists():
            try:
                url, headers, token = download_request(lock["source"])
            except PermissionError:
                report["status"] = "blocked"
                raise
            curl = shutil.which("curl")
            if not curl:
                report["status"] = "blocked"
                raise ValueError("curl is required for explicit archive acquisition")
            args.archive.parent.mkdir(parents=True, exist_ok=True)
            # Shared runners may hit the unauthenticated asset API limit. Only try
            # the validated Release download URL on HTTP failure, before any ZIP
            # is accepted. A completed transfer with wrong bytes is always fatal.
            endpoints = [url]
            if lock["source"]["provider"] == "github-release":
                endpoints.append(lock["source"]["url"])
            for attempt, endpoint in enumerate(endpoints, 1):
                argv = [curl, "--disable", "--proto", "=https", "--proto-redir", "=https",
                        "--location", "--fail", "--silent", "--show-error", "--connect-timeout", "20",
                        "--retry", "2", "--retry-max-time", str(args.timeout), "--max-time", str(args.timeout),
                        "--header", "@-", "--output", str(partial), endpoint]
                record = {"argv": argv, "cwd": str(ROOT), "started_at": now(), "exit_code": None,
                          "timeout_seconds": args.timeout + 10, "timed_out": False,
                          "stdout_log": str(directory / f"download-{attempt}.stdout.log"),
                          "stderr_log": str(directory / f"download-{attempt}.stderr.log")}
                report["commands"].append(record)
                try:
                    result = subprocess.run(argv, input=headers,
                                            capture_output=True, timeout=args.timeout + 10, cwd=ROOT)
                    record["exit_code"] = result.returncode
                    # Sanitize even exceptional curl diagnostics before persisting bytes.
                    output, errors = result.stdout, result.stderr
                    if token:
                        output = output.replace(token.encode(), b"[redacted]")
                        errors = errors.replace(token.encode(), b"[redacted]")
                except subprocess.TimeoutExpired:
                    record["timed_out"] = True
                    output, errors = b"", b"Bounded archive acquisition timed out\n"
                record["finished_at"] = now()
                Path(record["stdout_log"]).write_bytes(output)
                Path(record["stderr_log"]).write_bytes(errors)
                if record["exit_code"] != 22:
                    break
            if record["exit_code"] != 0 or record["timed_out"]:
                raise ValueError("Exact locked upstream artifact acquisition failed; no rolling-channel fallback")
            measured = {"sha256": sha256(partial), "size_bytes": partial.stat().st_size}
            if measured != lock["archive"]:
                raise ValueError("Downloaded original ZIP SHA-256/length differs from lock")
            os.link(partial, args.archive)
        if {"sha256": sha256(args.archive), "size_bytes": args.archive.stat().st_size} != lock["archive"]:
            raise ValueError("Existing archive SHA-256/length differs from lock; refusing overwrite")
        report.update(status="pass", reason="Exact locked original ZIP verified; cache extraction/compiler checks remain separate",
                      artifact={"path": str(args.archive), **lock["archive"]})
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        report["reason"] = str(error)
    finally:
        partial.unlink(missing_ok=True)
    report["finished_at"] = now()
    write_json(args.report, report)
    print(json.dumps({"status": report["status"], "reason": report["reason"], "report": str(args.report)}))
    return {"pass": 0, "fail": 1, "blocked": 2}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
