#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fixed stream fixture graphs and comparison for the native matrix."""
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
from urllib.parse import unquote_to_bytes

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
PROFILE_LIMIT = 8 << 20
PROFILE_INPUTS = {"addons.cjs", "fallback.cjs", "sync.mjs", "package.json"}
IDENTITY_STDERR_LIMIT = 16 << 10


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
    from m3_native_matrix import case_file, owned_directory

    parent = originals.path(str(report_path.parent))
    local = owned_directory(originals, report_path.parent, parent, directory)
    case_file(originals, receipt["suite"], directory / "suite.json", local / "suite.json", limit=LIMIT)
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


def preflight_command(originals, command, target, cwd, capture, local_capture, *,
                      limit, complete):
    from m3_native_matrix import case_file, preflight_case_cleanup, recorded_path, require

    require(recorded_path(command["cwd"]) == cwd, "Stream command directory differs from its declared case")
    require(command["logs"].keys() == {"stdout", "stderr"}, "Stream raw output inventory differs")
    budget = command["max_output_bytes"]
    require(type(budget) is int and 0 < budget <= limit, "Stream command exceeds its fixed capture budget")
    capture_report = command["capture"]
    retained = capture_report["retained_budget_bytes"]
    reported = capture_report["observed_temporary_bytes"]
    require(type(retained) is int and retained == budget and reported.keys() == {"stdout", "stderr"}
            and all(type(size) is int and size >= 0 for size in reported.values()),
            "Stream capture counters differ from their bounded capture budget")
    total = sum(reported.values())
    overshoot = capture_report["observed_overshoot_bytes"]
    truncated = capture_report["truncated"]
    require(type(overshoot) is int and overshoot == max(0, total - budget)
            and type(truncated) is bool and (total <= budget or truncated)
            and (not complete or not truncated),
            "Stream capture counters disagree about truncation")
    refs = {"stdin": command["stdin"], **command["logs"]}
    remaining = budget
    for name, filename in (("stdin", "stdin.bin"), ("stdout", "stdout.log"), ("stderr", "stderr.log")):
        ref = refs[name]
        size = 0 if name == "stdin" else min(remaining, reported[name])
        require(name == "stdin" or command[name + "_log"] == ref["path"], "Stream raw output path differs")
        case_file(originals, ref, capture / filename, local_capture / filename, limit=size)
        require(ref["size_bytes"] == size, "Stream raw length differs from its capture counters")
        remaining -= size
    preflight_case_cleanup(originals, command, target, capture, local_capture, complete=complete)


def preflight_rows(originals, report_path, raw, target, oracle, rows, cases):
    from m3_native_matrix import (case_capture_paths, case_file, case_file_ids, case_preflights,
                                  owned_directory, recorded_path, require, require_absent_leaf)

    root = report_path.parent
    local = originals.path(str(root))
    owned_directory(originals, root, local, raw)
    profile = "oracle-profile"
    package = raw / profile / "node_modules/qaplet-oracle-profile"

    def expected_paths(name):
        if name == profile:
            yield from case_capture_paths(raw / profile, target)
            yield from (package / filename for filename in PROFILE_INPUTS)
            return
        case = cases[name]
        fixture = recorded_path(case["fixture"]).name
        for role in ("oracle", "product"):
            cwd = raw / name / role
            yield from case_capture_paths(cwd, target)
            yield from (cwd / filename for filename in (fixture, *case["inputs"], *case["files"]))

    def inventory(name):
        return case_file_ids(originals, root, local, expected_paths(name))

    def command_at(name, role, command, *, limit, complete):
        cwd = raw / name / role if role else raw / name
        capture = cwd.with_name(cwd.name + "-capture")
        local_cwd = owned_directory(originals, root, local, cwd)
        local_capture = owned_directory(originals, root, local, capture)
        preflight_command(originals, command, target, cwd, capture, local_capture, limit=limit, complete=complete)
        return cwd, local_cwd

    def check(name):
        if name == profile:
            probe = oracle["probe"]
            cwd, local_cwd = command_at(name, None, probe, limit=PROFILE_LIMIT, complete=True)
            require(probe["max_output_bytes"] == PROFILE_LIMIT and probe["logs"]["stderr"]["size_bytes"] == 0
                    and 0 < probe["logs"]["stdout"]["size_bytes"] <= 512, "Stream profile capture differs")
            local_package = owned_directory(originals, cwd, local_cwd, package)
            by_name = {recorded_path(ref["path"]).name: ref for ref in oracle["profile_inputs"]}
            require(len(oracle["profile_inputs"]) == len(PROFILE_INPUTS) and by_name.keys() == PROFILE_INPUTS,
                    "Unexpected Stream profile inputs")
            for filename, ref in by_name.items():
                case_file(originals, ref, package / filename, local_package / filename, limit=512)
            return

        if name not in rows:
            return
        row, case = rows[name], cases[name]
        complete = row["status"] not in ("run_failed", "not_run")
        for role in ("oracle", "product"):
            side = row[role]
            if "command" not in side and not complete:
                continue
            command = side["command"]
            cwd, local_cwd = command_at(name, role, command, limit=LIMIT, complete=complete)
            if row["status"] in ("match", "expected_difference"):
                stderr_limit = IDENTITY_STDERR_LIMIT if name == IDENTITY and role == "oracle" else 0
                require(command["logs"]["stdout"]["size_bytes"] == 0
                        and command["logs"]["stderr"]["size_bytes"] <= stderr_limit,
                        "Stream raw stdio differs from the declared contract")
            fixture = recorded_path(case["fixture"]).name
            case_file(originals, side["fixture"], cwd / fixture, local_cwd / fixture, limit=LIMIT)
            for key, mapping in (("inputs", {item: value["after"] for item, value in side["inputs"].items()}),
                                 ("files", side["files"])):
                require(mapping.keys() == set(case[key]), "Stream file inventory differs")
                for filename, ref in mapping.items():
                    if ref == {"exists": False}:
                        require_absent_leaf(local_cwd / filename, ref, "Absent Stream result or input exists")
                    else:
                        case_file(originals, ref, cwd / filename, local_cwd / filename, limit=LIMIT)

    _, errors = case_preflights([profile, *cases], inventory, check)
    require(profile not in errors, errors.get(profile))
    return errors


NODE_PIPE_ERROR = b"Error: legacy base pipe stays absent"
CHECK_SOURCE = b"const check = (condition, property) => { if (!condition) throw Error(property); };"
IDENTITY_DIFFERENCE = "The legacy base pipe is absent from Qaplet Stream.prototype"


def identity_diagnostic(side, target):
    from node_oracle import LOCK, load

    path = Path(side["command"]["stderr_log"])
    with path.open("rb") as stream:
        data = stream.read(IDENTITY_STDERR_LIMIT + 1)
    if len(data) > IDENTITY_STDERR_LIMIT:
        return False
    path_type = PureWindowsPath if target == "win-x64" else PurePosixPath
    uri = path_type(side["fixture"]["path"]).as_uri().encode("ascii")
    version = load(LOCK)["version"].encode("ascii")
    # Bind the fixed assertion and its local file URL. The locked Node release
    # supplies the finite ESM stack, with no additional logged diagnostic lines.
    lines = data.replace(b"\r\n", b"\n").split(b"\n")
    expected = [
        uri + b":8", CHECK_SOURCE, b" " * 63 + b"^", b"", NODE_PIPE_ERROR,
        b"    at check (" + uri + b":8:64)", b"    at " + uri + b":16:1",
        b"    at ModuleJob.run (node:internal/modules/esm/module_job:561:25)",
        b"    at async node:internal/modules/esm/loader:647:26",
        b"    at async asyncRunEntryPointWithESMLoader (node:internal/modules/run_main:101:5)",
        b"", b"Node.js " + version, b"",
    ]
    if len(lines) != len(expected):
        return False
    for i in (0, 5, 6):
        lines[i] = unquote_to_bytes(lines[i])
        expected[i] = unquote_to_bytes(expected[i])
    return lines == expected


def comparison(case, left, right, target, read_file):
    from node_oracle import compare

    if case["id"] == IDENTITY:
        oracle = left["command"]
        product = right["command"]
        result_file = "result.txt"
        if (type(oracle["exit_code"]) is int and oracle["exit_code"] == 1
                and type(product["exit_code"]) is int and product["exit_code"] == 0
                and identity_diagnostic(left, target)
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
