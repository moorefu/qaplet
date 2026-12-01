#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fixed Node exit and natural finish contracts for the ordinary native matrix."""
from pathlib import Path, PurePosixPath

import node_oracle
from node_exit_acceptance import CASES as EXIT_FIXTURES
from node_finish_acceptance import CASES as FINISH_FIXTURES, EXIT_ERRORS, OBSERVED_DIFFERENCE, TAGGED_EXITS


SUITE = "tests/fixtures/node-oracle/exit-finish-suite.json"
FIXTURE_ROOT = "tests/fixtures"
DRIVERS = ("scripts/node_exit_acceptance.py", "scripts/node_finish_acceptance.py")
LISTENER_CASES = ["19-exit-listeners", "19-listener-order", "19-listener-nested", "19-listener-code"]
WARNING = {
    "oracle": b"Warning: Detected unsettled top-level await at ",
    "product": b"qaplet: UNSETTLED_ENTRY",
}
TAGGED = {"oracle": b"Error [ERR_UNKNOWN_BUILTIN_MODULE]:", "product": b"qaplet: code=6 UNSUPPORTED"}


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
    lines = stderr.splitlines()
    warning = (WARNING[role] in lines if role == "product" else
               any(line.startswith(WARNING[role]) for line in lines))
    if warning != FINISH_FIXTURES[name][2]:
        return False
    if name in TAGGED_EXITS:
        return (TAGGED[role] in lines if role == "product" else
                any(line.startswith(TAGGED[role]) for line in lines))
    if name in EXIT_ERRORS:
        field = b"qaplet: code=7 " if role == "product" else b"Error: "
        return any(line.startswith(field + EXIT_ERRORS[name]) for line in lines)
    return True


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
