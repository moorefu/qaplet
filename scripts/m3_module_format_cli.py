#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Collect and replay the original rejecting, warning and owned URL CLI fixtures."""
import math
from pathlib import Path, PurePosixPath, PureWindowsPath

import node_oracle
from node_buffer_acceptance import node_environment
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = "tests/fixtures/node-format"
ORIGINAL_RUNNER = "scripts/node_format_acceptance.py"
# The previous collectors retained the same raw diagnostics and command records.
PREVIOUS_DRIVERS = (
    {"sha256": "1ae0cda9ba6f2a9c69248f5156983f4fc9ccc178640b15a2ae4dce9f4f4676ff", "size_bytes": 11796},
    {"sha256": "859088cc2cdf09ae873c8a8eaeee8a6ea52419efaea655e260d0d5f5e6d8d4a7", "size_bytes": 12182},
    {"sha256": "51bc5a2c716f5012e71fb4b2d7834541c7e63c7f6e0460ae417908f9915aff9d", "size_bytes": 12768},
)
LIMIT = 16 * 1024
CONTROLLED_TARGETS = ("linux-x64", "win-x64")
BODY = "12-body-boundary"
OBSERVER = "12-body-boundary-observed"
UNHANDLED = "12-unhandled-evaluation"
TYPELESS_WARNING = "12-default-format-typeless"
COMMONJS_WARNING = "12-default-format-commonjs"
CAPTURED = "12-captured-url-service"
ROUTES = {
    BODY: [BODY, OBSERVER],
    UNHANDLED: [UNHANDLED],
    "12-default-format-warnings": [TYPELESS_WARNING, COMMONJS_WARNING],
    CAPTURED: [CAPTURED],
}
CASES = {
    BODY: {"fixture": "body-boundary.cjs"},
    OBSERVER: {"fixture": "body-boundary-observer.cjs", "inputs": ["body-boundary.cjs"]},
    UNHANDLED: {"fixture": "unhandled-evaluation.mjs", "inputs": ["support-evaluation.mjs"]},
    TYPELESS_WARNING: {"fixture": "warning-plain/a.js", "inputs": ["package.json"]},
    COMMONJS_WARNING: {"fixture": "warning-common/bad.cjs", "inputs": ["package.json"]},
    CAPTURED: {"fixture": "captured-url-service.mjs", "inputs": ["support-identity.mjs"]},
}
STDIO = {"stdio": "regular-files"}
WARNING_HINT = b"(Use `node --trace-warnings ...`"
WARNING_CODE = b"[MODULE_TYPELESS_PACKAGE_JSON] Warning:"
CONTROLLED_DIFFERENCE = "Controlled loader href mutation completes on Qaplet and throws on Node"


def applicable(target):
    return tuple(name for name in CASES if name != CAPTURED or target in CONTROLLED_TARGETS)


def exit_code(name, role):
    return int(name in (BODY, UNHANDLED, COMMONJS_WARNING) or (name == CAPTURED and role == "oracle"))


def product_error(line, detail):
    return line.startswith(b"qaplet: code=7 ") and detail in line[len(b"qaplet: code=7 "):]


def warning_line(line, prefix):
    return line.startswith(prefix + b" ") and bool(line[len(prefix) + 1:].strip())


def node_error(lines, location, marker):
    stack = lines[5:-2]
    return (len(lines) > 7 and lines[0].startswith(location + b":")
            and lines[1] and lines[2].lstrip().startswith(b"^")
            and lines[3:5] == [b"", marker]
            and all(line.startswith(b"    at ") for line in stack)
            and lines[-2:] == [b"", b"Node.js " + node_oracle.load(node_oracle.LOCK)["version"].encode()])


def matches_stderr(name, role, target, side, stderr):
    if name == OBSERVER or (name == CAPTURED and role == "product"):
        return stderr == b""
    lines = stderr.splitlines()
    if role == "product":
        if name == TYPELESS_WARNING:
            return len(lines) == 1 and warning_line(lines[0], WARNING_CODE)
        if name == COMMONJS_WARNING:
            return (len(lines) == 2 and warning_line(lines[0], b"Warning:")
                    and product_error(lines[1], b"export"))
        detail = b"'}'" if name == BODY else b"intentional evaluation failure"
        return len(lines) == 1 and product_error(lines[0], detail)

    command = side["command"]
    path = (PureWindowsPath if target == "win-x64" else PurePosixPath)(side["fixture"]["path"])
    pid = f"(node:{command['pid']}) ".encode()
    if name == TYPELESS_WARNING:
        package = str(path.with_name("package.json")).encode()
        return (len(lines) == 4
                and lines[0].startswith(pid + WARNING_CODE + b" Module type of " + path.as_uri().encode() + b" ")
                and lines[1].startswith(b"Reparsing as ES module because module syntax was detected.")
                and lines[2].startswith(b'To eliminate this warning, add "type": "module" to ')
                and lines[2].removeprefix(b'To eliminate this warning, add "type": "module" to ')
                    .removeprefix(b"\\\\?\\") == package + b"."
                and lines[3].startswith(WARNING_HINT))
    if name == COMMONJS_WARNING:
        return (len(lines) > 2
                and lines[0].startswith(pid + b"Warning: Failed to load the ES module: " + str(path).encode() + b". ")
                and lines[1].startswith(WARNING_HINT)
                and lines[2] == str(path).encode() + b":1"
                and node_error(lines[2:], str(path).encode(), b"SyntaxError: Unexpected token 'export'"))
    if name == BODY:
        return node_error(lines, str(path).encode(), b"SyntaxError: Unexpected token '}'")
    if name == UNHANDLED:
        location = path.with_name("support-evaluation.mjs").as_uri().encode()
        return node_error(lines, location, b"Error: intentional evaluation failure")
    return (node_error(lines, path.as_uri().encode(), b"Error: mutable public URL getter")
            and lines[5].startswith(b"    at URL.get [as href] ("))


def comparison(name, target, row, read_file):
    differences = []
    for role in ("oracle", "product"):
        side = row[role]
        if side["status"] != "executed":
            return {"status": "run_failed"}
        command = side["command"]
        if type(command["exit_code"]) is not int or command["exit_code"] != exit_code(name, role):
            differences.append(role + ":exit_code")
        if read_file(command["logs"]["stdout"]):
            differences.append(role + ":stdout")
        if not matches_stderr(name, role, target, side, read_file(command["logs"]["stderr"])):
            differences.append(role + ":stderr")
    if differences:
        return {"status": "mismatch", "differences": differences}
    if name == CAPTURED:
        return {"status": "expected_difference", "scope": "controlled-owned-loader-url",
                "difference": CONTROLLED_DIFFERENCE, "exit_codes": {"oracle": 1, "product": 0}}
    if name in (TYPELESS_WARNING, COMMONJS_WARNING):
        warning = "MODULE_TYPELESS_PACKAGE_JSON" if name == TYPELESS_WARNING else None
        return {"status": "match", "warning": {"code": warning, "count": 1,
                "difference": "Node adds process and file context. Qaplet prints a generic diagnostic."}}
    return {"status": "match"}


def collect(report, raw, oracle, product, target, timeout, max_output):
    raw.mkdir()
    result = {"driver": identity(__file__), "cases": []}
    report["module_format_cli"] = result
    environment = node_environment()
    for name in applicable(target):
        case = CASES[name]
        fixture = ROOT / FIXTURES / case["fixture"]
        directory = raw / name
        directory.mkdir()
        row = {"id": name, "fixture": identity(fixture)}
        result["cases"].append(row)
        for role, argv in (("oracle", oracle), ("product", product)):
            row[role] = node_oracle.observe([*argv, "{fixture}"], fixture, {**case, **STDIO}, directory / role,
                                            timeout, environment, min(max_output, LIMIT))
        row["comparison"] = comparison(name, target, row, lambda ref: Path(ref["path"]).read_bytes())
    statuses = {row["comparison"]["status"] for row in result["cases"]}
    result["status"] = next((status for status in ("run_failed", "mismatch") if status in statuses), "pass")
    if report["status"] == "pass" or result["status"] == "run_failed":
        report["status"] = result["status"]


def execution_source_ids(originals, rows):
    for row in rows:
        for role in ("oracle", "product"):
            side = row[role]
            copies = [side.get("fixture", {}), *(item["after"] for item in side.get("inputs", {}).values())]
            for record in copies:
                if "path" in record:
                    try:
                        info = originals.path(record["path"]).stat()
                    except OSError:
                        # The row replay separately diagnoses missing retained files.
                        continue
                    yield info.st_dev, info.st_ino


def replay(originals, receipt, frozen, directory, target, oracle, product, ordinary_commands):
    from m3_native_matrix import (CASE_REPLAY_ERRORS, case_file, owned_directory, preflight_complete_capture,
                                  preflight_regular_capture, raw_side, recorded_path, require, same,
                                  verify_bounded_leader_exit, verify_distinct_case_files, verify_package_tree,
                                  verify_suite_capture_uniqueness)

    extra = receipt["module_format_cli"]
    checkout = recorded_path(receipt["supervisor_inputs"][0]["path"]).parent.parent
    local_checkout = originals.path(str(checkout))
    driver = Path(__file__).resolve()
    driver_path = checkout / driver.relative_to(ROOT).as_posix()
    require(any(same(extra["driver"], expected) for expected in (identity(driver), *PREVIOUS_DRIVERS)),
            "Module format CLI driver differs from the reviewed source")

    def checked_source(record, expected):
        parent = owned_directory(originals, checkout, local_checkout, expected.parent)
        path = case_file(originals, record, expected, parent / expected.name, limit=record["size_bytes"])
        originals.file(record)
        return path

    sources = [checked_source(extra["driver"], driver_path)]
    required = {ORIGINAL_RUNNER}
    for name in applicable(target):
        case = CASES[name]
        fixture = PurePosixPath(FIXTURES) / case["fixture"]
        required.add(fixture.as_posix())
        required.update((fixture.parent / path).as_posix() for path in case.get("inputs", []))
    for relative in sorted(required):
        reference = frozen.get(relative)
        require(reference and same(reference, identity(ROOT / relative)),
                "Module format CLI input differs from the supplied SDK recipe: " + relative)
        expected = checkout / relative
        sources.append(checked_source({**reference, "path": str(expected)}, expected))

    rows = extra["cases"]
    require(isinstance(rows, list) and tuple(row["id"] for row in rows) == applicable(target),
            "Complete unique module format CLI observations required")
    source_ids = {(info.st_dev, info.st_ino) for info in (path.stat() for path in sources)}
    require(source_ids.isdisjoint(execution_source_ids(originals, [*receipt["cases"], *rows])),
            "A frozen module format CLI source aliases a retained execution copy")
    commands = [row[role]["command"] for row in rows for role in ("oracle", "product")]
    verify_suite_capture_uniqueness(originals, [*ordinary_commands, *commands])
    # The supplement shares the main suite's invocation schedule, with a smaller capture cap.
    scheduled = [(row[role]["command"]["timeout_seconds"], row[role]["command"]["max_output_bytes"])
                 for row in receipt["cases"] for role in ("oracle", "product") if "command" in row[role]]
    require(scheduled and all(type(seconds) in (int, float) and 0 < seconds < math.inf
                              and type(limit) is int and limit > 0 for seconds, limit in scheduled)
            and len(set(scheduled)) == 1, "Module format suite lacks a common finite invocation schedule")
    timeout, budget = scheduled[0]
    capture_limit = min(budget, LIMIT)
    directory = recorded_path(directory)
    parent = owned_directory(originals, directory.parent, originals.path(str(directory.parent)), directory)
    outcomes = {}
    for row in rows:
        name = row["id"]
        case = CASES[name]
        root = directory / name
        source = PurePosixPath(FIXTURES) / case["fixture"]
        expected = {**frozen[source.as_posix()], "path": str(ROOT / source)}
        try:
            require(same(row["fixture"], expected), "Module format CLI fixture source differs")
            checked_source(row["fixture"], checkout / source)
            verify_distinct_case_files(originals, row["oracle"], row["product"])
            for role, argv in (("oracle", oracle), ("product", product)):
                side = row[role]
                command = side["command"]
                require(type(command["timeout_seconds"]) in (int, float) and command["timeout_seconds"] == timeout
                        and type(command["max_output_bytes"]) is int and command["max_output_bytes"] == capture_limit,
                        "Module format command budgets differ from the scheduled invocation")
                verify_bounded_leader_exit(command)
                cwd = root / role
                preflight_regular_capture(originals, directory, parent, cwd, command, target, capture_limit)
                preflight_complete_capture(command)
                owned_directory(originals, directory, parent, cwd)
                for relative in case.get("inputs", []):
                    checked_source(side["inputs"][relative]["source"], checkout / source.parent / relative)
                raw_side(originals, side, {**case, **STDIO}, expected, row["fixture"], argv, [], target, cwd)
                require(all(same(item["source"], item["after"]) for item in side["inputs"].values()),
                        "Module format CLI companion changed during execution")
                verify_package_tree(originals, str(cwd), source.name, case.get("inputs", []))
            result = comparison(name, target, row, lambda ref: originals.file(ref).read_bytes())
            require(row["comparison"] == result, "Module format CLI raw result changed")
            status = result.pop("status")
            if status == "expected_difference":
                result["comparison_status"] = status
            outcomes[name] = {**result, "status": "pass" if status in ("match", "expected_difference") else "fail"}
        except CASE_REPLAY_ERRORS as error:
            outcomes[name] = {"status": "invalid", "reason": str(error)}
    return outcomes
