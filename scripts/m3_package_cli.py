#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Collect and replay package resolver cases with their exact directory graphs."""
from dataclasses import dataclass
from pathlib import Path
import re

import node_oracle
from m3_checkpoint_c import bound_leaf, fingerprint
from node_buffer_acceptance import node_environment
from node_package_review_regression import CASE_DRIVERS, inputs_for
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = "tests/fixtures/node-package"
LEGACY_RUNNER = "scripts/node_package_acceptance.py"
REVIEW_RUNNER = "scripts/node_package_review_regression.py"
STDIO = {"stdio": "regular-files"}
# The first R25 receipts recorded the collector and verifier in this same file.
ORIGINAL_DRIVER = {"sha256": "47b76859d667cb19d821f30323765735bba34065598bcbabf3dc456d4f5beee5",
                   "size_bytes": 9624}


@dataclass(frozen=True)
class PackageCase:
    driver: str
    companions: tuple[str, ...] = ()
    warning: str | None = None
    warning_packages: tuple[str, ...] = ()

    @property
    def source(self):
        return f"{FIXTURES}/{self.driver}"

    @property
    def entry(self):
        return CASE_DRIVERS.get(Path(self.driver).stem, self.driver)

    def tree(self):
        graph = (inputs_for(Path(self.driver).stem) if Path(self.driver).stem in CASE_DRIVERS else
                 {name: (ROOT / FIXTURES / name).read_bytes() for name in self.companions})
        return {**graph, self.entry: (ROOT / self.source).read_bytes()}


CASES = {
    "13-bare-fallback": PackageCase("bare-fallback.cjs"),
    "13-colon-imports": PackageCase("colon-imports.mjs"),
    "13-encoded-subpath": PackageCase("encoded-subpath.mjs"),
    "13-legacy.cjs": PackageCase(
        "legacy.cjs",
        ("package.json", "node_modules/legacy-broken/index.js", "node_modules/legacy-broken/package.json",
         "node_modules/legacy-directory/lib/index.js", "node_modules/legacy-directory/package.json",
         "node_modules/legacy-extension/answer.js", "node_modules/legacy-extension/package.json",
         "node_modules/legacy-index/index.js", "node_modules/legacy-index/package.json"),
        "DEP0128", ("legacy-broken/package.json",)),
    "13-legacy.mjs": PackageCase(
        "legacy.mjs",
        ("package.json", "node_modules/legacy-esm/answer.mjs", "node_modules/legacy-esm/package.json",
         "node_modules/legacy-esm-extension/answer.js", "node_modules/legacy-esm-extension/package.json",
         "node_modules/legacy-esm-index/index.js", "node_modules/legacy-esm-index/package.json"),
        "DEP0151", ("legacy-esm-extension/", "legacy-esm-index/")),
}
WARNING_HEADING = re.compile(rb"(?:\(node:(\d+)\) )?\[([A-Z]+\d+)\] DeprecationWarning: (.+)")
PRODUCT_WARNING_DETAIL = b"Legacy package main resolution is deprecated"
NODE_WARNING_NOTES = (
    b"(Use `node --trace-deprecation ...",
    b"Automatic extension resolution of ",
    b'Default "index" lookups ',
)


def matches_warning(case, role, stderr, pid):
    if case.warning is None:
        return stderr == b""
    headings = []
    for line in stderr.splitlines():
        match = WARNING_HEADING.fullmatch(line)
        if match:
            owner, code, detail = match.groups()
            if owner != (str(pid).encode() if role == "oracle" else None) or code != case.warning.encode():
                return False
            if role == "product" and detail != PRODUCT_WARNING_DETAIL:
                return False
            headings.append(detail.replace(b"\\", b"/"))
        elif role != "oracle" or not headings or not line.lstrip().startswith(NODE_WARNING_NOTES):
            return False
    return (len(headings) == len(case.warning_packages) and
            (role == "product" or all(b"/" + name.encode() in detail
                                      for name, detail in zip(case.warning_packages, headings))))


def public_result(case, role, command, read_file):
    return (type(command["exit_code"]) is int and command["exit_code"] == 0 and
            command["supervisor_reason"] is None and not read_file(command["logs"]["stdout"]) and
            matches_warning(case, role, read_file(command["logs"]["stderr"]), command["pid"]))


def collect(report, raw, oracle, product, timeout, max_output):
    from m3_native_matrix import retain_mutation_trees

    result = {"driver": identity(__file__), "status": "pass", "cases": []}
    report["package_cli"] = result
    environment = node_environment()
    for case_id, case in CASES.items():
        row = {"id": case_id, "status": "match"}
        result["cases"].append(row)
        graph = case.tree()
        for role, argv in (("oracle", oracle), ("product", product)):
            cwd = raw / case_id / role
            cwd.mkdir(parents=True)
            for name, content in graph.items():
                path = cwd / name
                path.parent.mkdir(parents=True, exist_ok=True)
                if content is None:
                    path.mkdir()
                else:
                    path.write_bytes(content)
            # These fixtures include an entry under sub/ and a deliberately empty nearer package.
            command = node_oracle.supervised([*argv, str(cwd / case.entry)], cwd, timeout, environment,
                                             max_output, STDIO["stdio"])
            status = "run_failed" if command["supervisor_reason"] or command["exit_code"] is None else "executed"
            row[role] = {"command": command, "status": status}
            if status == "run_failed":
                row["status"] = "run_failed"
            elif row["status"] == "match" and not public_result(
                    case, role, command, lambda log: Path(log["path"]).read_bytes()):
                row["status"] = "mismatch"
    statuses = {row["status"] for row in result["cases"]}
    result["status"] = next((status for status in ("run_failed", "mismatch") if status in statuses), "pass")
    retain_mutation_trees(result)
    if result["status"] == "run_failed" or report["status"] == "pass":
        report["status"] = result["status"]


def preflight_capture(originals, command, root, local_root, role, target):
    from m3_native_matrix import preflight_native_c_cleanup, recorded_path, require, same_actual_leaf

    cwd = root / role
    capture = root / (role + "-capture")
    local_capture = local_root / capture.name
    require(recorded_path(command["cwd"]) == cwd
            and same_actual_leaf(originals.path(str(cwd)), local_root / role)
            and same_actual_leaf(originals.path(str(capture)), local_capture),
            "Package CLI case or capture directory was redirected")
    budget = command["max_output_bytes"]
    retained_budget = command["capture"]["retained_budget_bytes"]
    require(type(budget) is int and budget > 0 and type(retained_budget) is int and budget == retained_budget,
            "Package CLI capture budget differs from the configured budget")
    require(isinstance(command["logs"], dict) and command["logs"].keys() == {"stdout", "stderr"},
            "Package CLI raw stream inventory differs")
    paths = []
    output_bytes = 0
    for stream, name in (("stdin", "stdin.bin"), ("stdout", "stdout.log"), ("stderr", "stderr.log")):
        ref = command["stdin"] if stream == "stdin" else command["logs"][stream]
        expected = capture / name
        require(recorded_path(ref["path"]) == expected
                and (stream == "stdin" or command[stream + "_log"] == ref["path"]),
                "Package CLI raw stream path differs")
        path, info = bound_leaf(originals, ref["path"], expected)
        require(same_actual_leaf(path, local_capture / name), "Package CLI raw stream was redirected")
        require(fingerprint(ref)["size_bytes"] == info.st_size and (stream != "stdin" or info.st_size == 0),
                "Package CLI raw stream byte length differs")
        paths.append(path)
        output_bytes += info.st_size
    require(output_bytes <= budget, "Package CLI raw output exceeds the configured capture budget")
    preflight_native_c_cleanup(originals, command, target, capture, local_capture, paths, ("oracle", "product"),
                               output_budget=budget)


def replay(originals, receipt, frozen, directory, target, oracle, product, ordinary_commands):
    from m3_native_matrix import (check_command, check_invocation, recorded_path, require, same,
                                  verify_differential_execution, verify_retained_trees,
                                  verify_suite_capture_uniqueness)

    extra = receipt["package_cli"]
    checkout = recorded_path(receipt["supervisor_inputs"][0]["path"]).parent.parent
    driver = Path(__file__).resolve()
    require(recorded_path(extra["driver"]["path"]) == checkout / driver.relative_to(ROOT).as_posix() and
            (same(extra["driver"], identity(driver)) or same(extra["driver"], ORIGINAL_DRIVER)),
            "Package CLI driver differs from the reviewed source")
    originals.file(extra["driver"])
    required = {LEGACY_RUNNER, REVIEW_RUNNER, *(case.source for case in CASES.values()),
                *(f"{FIXTURES}/{name}" for case in CASES.values() for name in case.companions)}
    for relative in sorted(required):
        reference = frozen.get(relative)
        require(reference and same(reference, identity(ROOT / relative)),
                "Package CLI input differs from the supplied SDK recipe: " + relative)
        originals.file({**reference, "path": str(checkout / relative)})
    rows = extra["cases"]
    require(isinstance(rows, list), "Supplemental package CLI cases must be a list")
    case_ids = {row["id"] for row in rows}
    require(len(case_ids) == len(rows) and case_ids <= CASES.keys(),
            "Unexpected or duplicate supplemental package CLI cases")
    if not rows:
        return {}
    commands = [row[role]["command"] for row in rows for role in ("oracle", "product")]
    verify_suite_capture_uniqueness(originals, [*ordinary_commands, *commands])
    directory = recorded_path(directory)
    parent = originals.path(str(directory))
    outcomes = {}
    for row in rows:
        case_id = row["id"]
        case = CASES[case_id]
        root = directory / case_id
        try:
            mismatches = []
            for role in ("oracle", "product"):
                preflight_capture(originals, row[role]["command"], root, parent / case_id, role, target)
            for role, argv in (("oracle", oracle), ("product", product)):
                side = row[role]
                command = side["command"]
                cwd = root / role
                require(command["argv"][:-1] == argv and recorded_path(command["argv"][-1]) == cwd / case.entry,
                        "Package CLI argv differs from the selected launcher and fixture")
                check_invocation(originals, command, STDIO, target, cwd)
                check_command(originals, command, passed=True)
                verify_differential_execution(command)
                require(side["status"] == "executed" and type(command["pid"]) is int and command["pid"] > 0,
                        "Missing native package CLI execution")
                if not public_result(case, role, command, lambda log: originals.file(log).read_bytes()):
                    mismatches.append(role)
            graph = case.tree()
            files = {name: contents for name, contents in graph.items() if contents is not None}
            directories = {name + "/" for name, contents in graph.items() if contents is None}
            directories.update(parent.as_posix() + "/" for name in graph
                               for parent in Path(name).parents if parent.parts)
            verify_retained_trees(originals, row["mutation_trees"], root, files, directories, subject="Package CLI")
            require(row["status"] == ("mismatch" if mismatches else "match"),
                    "Package CLI raw result changed")
            if mismatches:
                outcomes[case_id] = {"status": "fail", "differences": mismatches}
                continue
            outcomes[case_id] = {"status": "pass"}
            if case.warning:
                outcomes[case_id]["warning"] = {
                    "code": case.warning, "count": len(case.warning_packages),
                    "difference": "Node includes process and package context, while Qaplet prints its generic diagnostic",
                }
        except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError) as error:
            outcomes[case_id] = {"status": "invalid", "reason": str(error)}
    return outcomes
