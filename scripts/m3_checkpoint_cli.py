#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Ordinary public CLI contracts for the extended Node checkpoint suite."""
import os
from pathlib import Path
import re

import node_oracle
from workflow_support import identity


DRIVER = "scripts/m3_checkpoint_cli.py"
ORIGINAL_SUITE = {
    "sha256": "c8afb77dd6fb29622fd7729c76cda6d7a1e171ed5c36fe9ecbe24d4cd1cb637b",
    "size_bytes": 2569,
}
TIMEOUT = 30
FORBIDDEN = "checkpoint-forbidden"
SENTINELS = {
    key: "qaplet-checkpoint-sentinel-" + key
    for key in ("NODE_OPTIONS", "NODE_PATH", "NODE_EXTRA_CA_CERTS", "NODE_ICU_DATA")
}
ENVIRONMENT = {"QAPLET_CHECKPOINT_FORBIDDEN": FORBIDDEN, **SENTINELS}


def extended_case(case):
    return "diagnostic" in case or case["id"] == "16-validation-mjs"


def differential(args, report):
    report.update(checkpoint_driver=identity(Path(__file__)), checkpoint_environment=ENVIRONMENT)
    # This CLI collects suites sequentially. The shared supervisor snapshots the
    # environment before launching children and strips the four Node sentinels.
    previous = {key: os.environ.get(key) for key in ENVIRONMENT}
    try:
        os.environ.update(ENVIRONMENT)
        node_oracle.differential(args, report)
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    for case, row in zip(node_oracle.load(args.suite)["cases"], report["cases"], strict=True):
        if extended_case(case) and row["status"] in ("match", "mismatch"):
            row.update(comparison(case, row["oracle"], row["product"], args.target))
    if report["status"] == "pass" and any(row["status"] == "mismatch" for row in report["cases"]):
        report["status"] = "mismatch"


def oracle_diagnostic(stderr, fixture, heading, version):
    lines = stderr.splitlines()
    if len(lines) < 8:
        return False
    source, _, caret, blank, first_error, frame, *tail = lines
    leaf = rb"[/\\]" + re.escape(fixture.encode("ascii"))
    return (
        re.search(leaf + rb":\d+$", source) is not None
        and caret.strip() == b"^" and blank == b"" and first_error == heading
        and frame.startswith(b"    at ") and re.search(leaf + rb":\d+:\d+\)?$", frame) is not None
        and all(line.startswith(b"    at ") for line in tail[:-2])
        and tail[-2] == b"" and tail[-1] == ("Node.js " + version).encode("ascii")
    )


def absent(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return True
    return False


def comparison(case, left, right, target, path_for=Path):
    result = node_oracle.comparison(case, left, right, target)
    differences = set(result["differences"])
    diagnostic = case.get("diagnostic")
    for role, side in (("oracle", left), ("product", right)):
        command = side["command"]
        if type(command["exit_code"]) is not int:
            differences.add(role + ":exit_code")
        limit = command["timeout_seconds"]
        if (type(limit) not in (float, int) or not 0 < limit <= TIMEOUT
                or command["timed_out"] is not False):
            differences.add(role + ":supervision")
        if diagnostic:
            stderr = Path(command["stderr_log"]).read_bytes()
            message = diagnostic["message"].encode("utf-8")
            heading = diagnostic["name"].encode("ascii") + b": " + message
            if role == "oracle":
                version = node_oracle.load(node_oracle.LOCK)["version"]
                recognized = oracle_diagnostic(stderr, case["fixture"], heading, version)
            else:
                recognized = stderr.splitlines() == [b"qaplet: code=7 " + message]
            if not recognized:
                differences.add(role + ":stderr:checkpoint-diagnostic")
        for name in case.get("files", []):
            if side["files"][name] != {"exists": False} or not absent(path_for(command["cwd"]) / name):
                differences.add(role + ":forbidden-file:" + name)
    return {"status": "mismatch" if differences else "match", "differences": sorted(differences),
            "known_difference": None}
