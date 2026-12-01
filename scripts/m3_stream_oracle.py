#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fixed stream fixture graphs and comparison for the native matrix."""
import json
from pathlib import Path, PureWindowsPath
import re

from m3_checkpoint_c import bound_leaf, selected_file
from workflow_support import identity, write_json


ROOT = Path(__file__).resolve().parents[1]
SUITE = "stream-contracts"
IDENTITY = "22-stream-identity"
WRITABLE = "22-writable-oracle"
WRITABLE_ROOT = "tests/fixtures/node-writable"
READABLE_ROOT = "tests/fixtures/node-readable"
ORIGINALS = (
    f"{WRITABLE_ROOT}/identity.mjs", f"{WRITABLE_ROOT}/writable.cjs",
    f"{READABLE_ROOT}/readable.cjs", f"{READABLE_ROOT}/lifecycle.cjs",
)
GROUPS = (
    "defaults", "sync-hwm", "async-drain", "object-mode", "construct", "writev",
    "encoding", "invalid-encoding", "end-callbacks", "destroy-late", "write-error",
    "final-error", "destroy-error", "close-options", "abort", "invalid-and-after",
)
LIMIT = 1 << 20


def cases():
    def case(case_id, api, option, fixture, arguments, inputs=()):
        return {
            "id": case_id, "api": api, "option": option, "fixture": fixture,
            "arguments": arguments, "inputs": list(inputs), "files": [arguments[-1]],
            "stdio": "regular-files",
            "contract": {"exit_code": 0, "stdout": "empty", "stderr": "empty"},
        }

    yield case(IDENTITY, "Stream", "Builtin registration, alias identity and legacy base pipe",
               "identity.mjs", ["result.txt"])
    for group in GROUPS:
        for module_format in ("cjs", "mjs"):
            yield case(f"22-writable-{group}-{module_format}", "Writable", f"{group} via {module_format}",
                       f"driver.{module_format}", [group, "result.json"], [f"writable.{module_format}"])
    yield case("23-readable-oracle", "Readable", "Partial reads, decoding, EOF and object iteration",
               "readable.cjs", ["result.json"])
    yield case("23-readable-lifecycle", "Readable", "Construction, flow, terminal outcomes and decoding",
               "lifecycle.cjs", ["result.json"])


def fixture_graph(sources):
    identity_source, core, readable, lifecycle = sources
    prelude = b"'use strict';\nconst {Writable}=require('node:stream');\n"
    export = b"module.exports=async function"
    if (not core.startswith(prelude) or core.count(export) != 1
            or identity_source.count(b"writeSync(1,") != 1 or identity_source.count(b"writeSync") != 2):
        raise ValueError("Unexpected shape of the fixed Stream fixture")
    # Reproduce the existing #22 logical-file adapter for both actual module formats.
    envelope = b'''const write = result => writeFileSync(process.argv[3], JSON.stringify({
  marker: 'QAPLET22_PUBLIC_WRITABLE', platform: process.platform, arch: process.arch,
  ambient: Object.fromEntries(['NODE_OPTIONS', 'NODE_PATH', 'NODE_EXTRA_CA_CERTS', 'NODE_ICU_DATA'].map(
    key => [key, Object.hasOwn(process.env, key)])),
  result
}), 'utf8');
'''
    return {
        "identity.mjs": identity_source.replace(b"writeSync", b"writeFileSync").replace(
            b"writeFileSync(1,", b"writeFileSync(process.argv[2],"),
        "writable.cjs": core,
        "writable.mjs": b"import {Writable} from 'node:stream';\n" + core[len(prelude):].replace(
            export, b"export default async function", 1),
        "driver.cjs": b"const {writeFileSync}=require('node:fs');const run=require('./writable.cjs');\n"
                      + envelope + b"run(process.argv[2]).then(write);\n",
        "driver.mjs": b"import {writeFileSync} from 'node:fs';import run from './writable.mjs';\n"
                      + envelope + b"write(await run(process.argv[2]));\n",
        "readable.cjs": readable,
        "lifecycle.cjs": lifecycle,
    }


def resolved_suite(directory):
    return {"cases": [dict(case, fixture=str(directory / case["fixture"])) for case in cases()]}


def collect_suite(report):
    directory = report.with_name(report.stem + "-fixtures")
    directory.mkdir()
    source_paths = [ROOT / source for source in ORIGINALS]
    for name, body in fixture_graph(path.read_bytes() for path in source_paths).items():
        (directory / name).write_bytes(body)
    suite = directory / "suite.json"
    write_json(suite, resolved_suite(directory))
    return suite


def replay_suite(originals, receipt, report_path, checkout, frozen_files, matrix, target):
    from m3_native_matrix import require, same

    directory = report_path.with_name(report_path.stem + "-fixtures")
    suite = selected_file(originals, receipt["suite"], directory / "suite.json")
    recorded_directory = PureWindowsPath(str(directory)) if target == "win-x64" else directory
    declared = resolved_suite(recorded_directory)
    require(json.loads(suite.read_bytes()) == declared, "Stream suite differs from the declared case and argument inventory")
    relative_matrix = matrix.relative_to(ROOT).as_posix()
    require(same(frozen_files[relative_matrix], identity(matrix)),
            "Stream capability matrix differs from the supplied SDK recipe")
    paths = []
    for source in ORIGINALS:
        frozen = frozen_files[source]
        require(same(frozen, identity(ROOT / source)), "Stream fixture differs from the supplied SDK recipe: " + source)
        paths.append(originals.file({**frozen, "path": str(checkout / source)}))
    graph = fixture_graph(path.read_bytes() for path in paths)
    for name, body in graph.items():
        expected = directory / name
        path, info = bound_leaf(originals, str(expected), expected)
        require(info.st_size == len(body) and path.read_bytes() == body,
                "Stream adapter differs from the fixed source graph: " + name)
    return declared["cases"]


def verify_result_files(originals, case, row, directory):
    from m3_native_matrix import recorded_path, require, require_absent_leaf

    name, = case["files"]
    for role in ("oracle", "product"):
        cwd = directory / role
        ref = row[role]["files"][name]
        if case["id"] == IDENTITY and role == "oracle" and ref == {"exists": False}:
            require_absent_leaf(originals.path(str(cwd)) / name, ref, "Expected Node identity trace to be absent")
        elif ref != {"exists": False}:
            expected = cwd / name
            require(recorded_path(ref["path"]) == expected, "Raw stream result differs from the selected file")
            _, info = bound_leaf(originals, ref["path"], expected)
            require(type(ref["size_bytes"]) is int and ref["size_bytes"] == info.st_size <= LIMIT,
                    "Raw stream result exceeds its fixed byte limit or differs in length")


NODE_PIPE_ERROR = b"Error: legacy base pipe stays absent"
NODE_ERROR_HEADING = re.compile(rb"[A-Za-z]*Error(?: \[[^\]]+\])?:")
IDENTITY_DIFFERENCE = "The legacy base pipe is absent from Qaplet Stream.prototype"


def comparison(case, left, right, target, read_file):
    from node_oracle import compare

    if case["id"] == IDENTITY:
        oracle = left["command"]
        product = right["command"]
        result_file = "result.txt"
        stderr = Path(oracle["stderr_log"]).read_bytes().splitlines()
        if (type(oracle["exit_code"]) is int and oracle["exit_code"] == 1
                and type(product["exit_code"]) is int and product["exit_code"] == 0
                and [line for line in stderr if NODE_ERROR_HEADING.match(line)] == [NODE_PIPE_ERROR]
                and left["files"][result_file] == {"exists": False}
                and not any(Path(command[name]).read_bytes() for command, name in (
                    (oracle, "stdout_log"), (product, "stdout_log"), (product, "stderr_log")))
                and read_file(right["files"][result_file]).read_bytes() == b"22-stream-identity\n"):
            return {
                "status": "expected_difference", "differences": ["Stream.prototype.pipe"],
                "known_difference": IDENTITY_DIFFERENCE,
                "expected_difference": {"oracle": "defined", "product": "undefined"},
            }
        return {"status": "mismatch", "differences": ["stream-identity:public-assertion"], "known_difference": None}

    differences = set(compare(case, left, right, target=target))
    group = case["arguments"][0] if case["inputs"] else None
    for role, side in (("oracle", left), ("product", right)):
        if type(side["command"]["exit_code"]) is not int:
            differences.add(role + ":exit_code")
        trace = side["files"]["result.json"]
        size = trace.get("size_bytes")
        if type(size) is not int or not 0 < size <= LIMIT:
            differences.add(role + ":file:result.json")
            continue
        try:
            value = json.loads(read_file(trace).read_bytes())
            if group:
                host_os, arch = target.split("-")
                platform = "win32" if host_os == "win" else host_os
                data = value["result"]
                ambient = dict.fromkeys(("NODE_OPTIONS", "NODE_PATH", "NODE_EXTRA_CA_CERTS", "NODE_ICU_DATA"), False)
                valid = (value["marker"] == "QAPLET22_PUBLIC_WRITABLE" and value["platform"] == platform
                         and value["arch"] == arch and value["ambient"] == ambient
                         and data["group"] == group and isinstance(data["cases"], list) and bool(data["cases"]))
            else:
                valid = isinstance(value, list) and bool(value)
        except (KeyError, TypeError, ValueError):
            valid = False
        if not valid:
            differences.add(role + ":trace:result.json")
    return {"status": "mismatch" if differences else "match", "differences": sorted(differences),
            "known_difference": None}


def finish_collection(report, selected, target):
    def read_file(item):
        return Path(item["path"])

    by_id = {case["id"]: case for case in selected}
    for row in report["cases"]:
        if row["status"] in ("match", "mismatch"):
            try:
                row.update(comparison(by_id[row["id"]], row["oracle"], row["product"], target, read_file))
            except (KeyError, TypeError, ValueError) as error:
                row.update(status="mismatch", differences=["observation:" + str(error)], known_difference=None)
    statuses = {row["status"] for row in report["cases"]}
    report["status"] = next((state for state in ("run_failed", "mismatch", "not_run") if state in statuses), "pass")
