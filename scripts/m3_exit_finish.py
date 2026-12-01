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
DRIVERS = ("scripts/node_exit_acceptance.py", "scripts/node_finish_acceptance.py")
LISTENER_CASES = ["19-exit-listeners", "19-listener-order", "19-listener-nested", "19-listener-code"]
WARNING = {
    "oracle": b"Warning: Detected unsettled top-level await at ",
    "product": b"qaplet: UNSETTLED_ENTRY",
}
TAGGED = {"oracle": b"Error [ERR_UNKNOWN_BUILTIN_MODULE]:", "product": b"qaplet: code=6 UNSUPPORTED"}
NODE_ERROR_HEADING = re.compile(rb"[A-Za-z]*Error(?: \[[^\]]+\])?:")


def native_cases(template, target):
    cases = []
    for entry in template["cases"]:
        case = dict(entry, stdio="regular-files")
        fixture = PurePosixPath(case["fixture"])
        if fixture.parent.as_posix() == "node-exit" and fixture.name in EXIT_FIXTURES:
            signed = entry["application_code"]
            diagnostics = False
        elif fixture.parent.as_posix() == "node-finish" and fixture.name != OBSERVED_DIFFERENCE:
            name = fixture.name
            trace, signed, warning = FINISH_FIXTURES[name]
            trace_file = "events.log" if name in TAGGED_EXITS or name == "unsettled-throw.mjs" else name + ".trace"
            case.update(application_code=signed, files=[trace_file], trace=trace)
            diagnostics = warning or name in EXIT_ERRORS or name in TAGGED_EXITS
        else:
            raise ValueError("Exit/finish fixture must belong to the ordinary canonical drivers")
        case["contract"] = {"exit_code": signed & (0xffffffff if target == "win-x64" else 0xff),
                            "stdout": "empty", "stderr": "present" if diagnostics else "empty"}
        cases.append(case)
    return cases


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
            if not diagnostics_match(name, role, Path(command["stderr_log"]).read_bytes()):
                differences.add(role + ":stderr:exit-diagnostic")
    if differences:
        result.update(status="mismatch", differences=sorted(differences))
    return result
