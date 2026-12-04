#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fixed Node exit and natural finish contracts for the ordinary native matrix."""
from pathlib import Path, PurePosixPath
import re

import node_oracle
from node_exit_acceptance import CASES as EXIT_FIXTURES
from node_finish_acceptance import CASES as FINISH_FIXTURES, EXIT_ERRORS, OBSERVED_DIFFERENCE, TAGGED_EXITS


SUITE = "tests/fixtures/node-oracle/exit-finish-suite.json"
STRONG_SUITE = "tests/fixtures/node-oracle/strong-exit-suite.json"
NATIVE_SUITES = (SUITE, STRONG_SUITE)
FIXTURE_ROOT = "tests/fixtures"
UNSETTLED_CASE = "20-unsettled-custom"
UNSETTLED_FIXTURE = "node-finish/" + OBSERVED_DIFFERENCE
UNSETTLED_SOURCE = f"{FIXTURE_ROOT}/{UNSETTLED_FIXTURE}"
UNSETTLED_DECLARATION = "20-node-process-unsettled-custom-diagnostic"
UNSETTLED_TARGETS = ("linux-x64", "win-x64")
UNSETTLED_POLICY = "scripts/m3_exit_finish.py"
DRIVERS = ("scripts/node_exit_acceptance.py", "scripts/node_finish_acceptance.py")
LISTENER_CASES = ["19-exit-listeners", "19-listener-order", "19-listener-nested", "19-listener-code"]
WARNING = {
    "oracle": b"Warning: Detected unsettled top-level await at ",
    "product": b"qaplet: UNSETTLED_ENTRY",
}
TAGGED = {"oracle": b"Error [ERR_UNKNOWN_BUILTIN_MODULE]:", "product": b"qaplet: code=6 UNSUPPORTED"}
NODE_ERROR_HEADING = re.compile(rb"[A-Za-z]*Error(?: \[[^\]]+\])?:")


def native_cases(template, target, *, include_unsettled=False):
    entries = list(template["cases"])
    if include_unsettled and target in UNSETTLED_TARGETS:
        entries.append({"id": UNSETTLED_CASE, "api": "process", "option": "unsettled root with explicit negative code",
                        "fixture": UNSETTLED_FIXTURE})
    cases = []
    for entry in entries:
        case = dict(entry, stdio="regular-files")
        fixture = PurePosixPath(case["fixture"])
        if fixture.parent.as_posix() == "node-exit" and fixture.name in EXIT_FIXTURES:
            signed = entry["application_code"]
            diagnostics = False
        elif fixture.parent.as_posix() == "node-finish" and (
                fixture.name != OBSERVED_DIFFERENCE or case["id"] == UNSETTLED_CASE):
            name = fixture.name
            trace, signed, warning = FINISH_FIXTURES[name]
            trace_file = "events.log" if name in TAGGED_EXITS or name == "unsettled-throw.mjs" else name + ".trace"
            case.update(application_code=signed, files=[trace_file], trace=trace)
            diagnostics = warning or name in EXIT_ERRORS or name in TAGGED_EXITS
        else:
            raise ValueError("Exit/finish fixture must belong to the ordinary canonical drivers")
        case["contract"] = {"exit_code": signed & (0xffffffff if target == "win-x64" else 0xff),
                            "stdout": "empty", "stderr": "present" if diagnostics else "empty"}
        if case["id"] == UNSETTLED_CASE:
            declaration, = (entry for entry in node_oracle.load(node_oracle.ROOT / "compat/matrix.json")["entries"]
                            if entry["id"] == UNSETTLED_DECLARATION)
            if (declaration["module"] != "node:process" or
                    declaration["path"] != "exitCode.unsettledNonzeroDiagnostic" or
                    declaration["profiles"] != ["qaplet-node-initial"] or
                    declaration["platforms"] != list(UNSETTLED_TARGETS) or
                    declaration["cases"] != [UNSETTLED_CASE] or
                    (declaration["status"], declaration["execution"]) != ("partial", "fail")):
                raise ValueError("Custom unsettled difference differs from the registered capability")
            case["contract"]["stderr"] = "raw"
            case["known_difference"] = declaration["difference"]
        cases.append(case)
    return cases


def unsettled_acceptance(target, result):
    if (target in UNSETTLED_TARGETS and isinstance(result, dict)
            and (result.get("status"), result.get("comparison_status"), result.get("comparison"),
                 result.get("execution")) == ("expected_difference", "expected_difference", "mismatch", "fail")
            and result.get("parity") is False and result.get("differences") == ["stderr"]
            and type(result.get("signed_application_code")) is int and result["signed_application_code"] == -1):
        raw = result.get("raw")
        exit_code = 0xffffffff if target == "win-x64" else 0xff
        if isinstance(raw, dict) and raw.keys() == {"oracle", "product"} and all(
                isinstance(side, dict) and side.keys() == {"exit_code", "trace", "stdout", "stderr"}
                and type(side["exit_code"]) is int and side["exit_code"] == exit_code
                and all(isinstance(side[leaf], dict) and {"path", "sha256", "size_bytes"} <= side[leaf].keys()
                        for leaf in ("trace", "stdout", "stderr"))
                for side in raw.values()):
            return {"status": "accepted_difference", "declaration": UNSETTLED_DECLARATION}
    return None


def resolved_suite(cases, checkout):
    return {"cases": [dict(case, fixture=str(checkout / FIXTURE_ROOT / case["fixture"])) for case in cases]}


def diagnostics_match(name, role, stderr):
    warning, tagged = WARNING[role], TAGGED[role]
    expected = [warning] if FINISH_FIXTURES[name][2] else []
    if name in TAGGED_EXITS:
        expected.append(tagged)
    if name in EXIT_ERRORS:
        prefix = b"qaplet: code=7 " if role == "product" else b"Error: "
        expected.append(prefix + EXIT_ERRORS[name])

    lines = stderr.splitlines()
    if role == "product":
        return sorted(lines) == sorted(expected)

    # Node also prints source excerpts, paths and stack frames around these headings.
    headings = []
    for line in lines:
        if line.startswith(warning):
            headings.append(warning)
        elif line.startswith(tagged):
            headings.append(tagged)
        elif line.startswith((b"Warning:", b"qaplet:")) or NODE_ERROR_HEADING.match(line):
            headings.append(line)
    return sorted(headings) == sorted(expected)


def comparison(case, oracle, product, target, read_file):
    result = node_oracle.comparison(case, oracle, product, target)
    differences = set(result["differences"])
    unsettled = case["id"] == UNSETTLED_CASE
    for role, side in (("oracle", oracle), ("product", product)):
        command = side["command"]
        if type(command["exit_code"]) is not int:
            differences.add(role + ":exit_code")
        if "trace" in case:
            trace_file, = case["files"]
            trace = side["files"][trace_file]
            expected = case["trace"].encode("utf-8")
            if trace.get("size_bytes") != len(expected) or read_file(trace).read_bytes() != expected:
                differences.add(role + ":trace:" + trace_file)
            name = PurePosixPath(case["fixture"]).name
            stderr = Path(command["stderr_log"]).read_bytes()
            if unsettled:
                expected_stderr = WARNING["product"] + b"\n" if role == "product" else b""
                diagnostic_matches = stderr == expected_stderr
            else:
                diagnostic_matches = diagnostics_match(name, role, stderr)
            if not diagnostic_matches:
                differences.add(role + ":stderr:exit-diagnostic")
    if unsettled and differences == {"stderr"}:
        return dict(result, status="expected_difference", parity=False, signed_application_code=case["application_code"])
    if differences:
        result.update(status="mismatch", differences=sorted(differences))
    return result
