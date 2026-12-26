#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Catalog and replay same-supply evidence for the five M3 native targets."""
import argparse
from collections import defaultdict
from copy import deepcopy
import hashlib
from io import BytesIO
import json
import math
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import shutil
import stat
import subprocess
import tarfile
from types import SimpleNamespace
import zipfile

from build_ape import BuildError
from core_gate import interval
import node_oracle
import m3_abort_c
import m3_abort_engine_c
import m3_buffer_c
import m3_builtin_capabilities
import m3_typed_capabilities
import m3_application_evidence
import m3_checkpoint_c
import m3_cjs_controlled_c
import m3_cjs_interop_c
import m3_cjs_root_metadata
import m3_child_sdk_c
import m3_commander_host
import m3_checkpoint_cli
import m3_directory_os
import m3_exception_c
import m3_exit_finish
import exit_finish
import public_c_execution
import m3_files_c
import m3_sync_files
import m3_sync_files_c
import m3_async_files_c
import module_format
import m3_format_faults_c
import m3_inherit_pipe
import public_json
import m3_module_format_cli
import m3_numeric_nan_profile
import m3_package_c
import m3_package_controlled_c
import m3_package_cache_files
import m3_module_format_os
import m3_package_cli
import m3_path_url_c
import m3_path_url_cli
import m3_path_url_engine_c
import m3_process_diagnostics
import m3_event_c
import m3_process_view_c
import m3_signals_c
import m3_signals_cli
import m3_product_cli
import m3_readline_c
import m3_readline_terminal
import m3_resource_termination_c
import m3_relocated
import m3_stdio_c
import m3_stream_budget_c
import m3_stream_c
import m3_stream_oracle
import m3_util_console_c
import m3_tty
import sdk_node_endurance
import sdk_node_example
from evidence import read_json
from input_lock import loader_inputs, InputLock, check_portable_helper, consume_scoped_identity
from node_child_process_acceptance import (CHILD_PROCESS_TEMPLATE as CHILD_PROCESS, LINUX_HELD_CASES,
                                           read_child_process_template, resolve_child_cases)
from sdk import check_package, digest
from workflow_support import identity, write_json


ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "compat/matrix.json"
TARGETS = node_oracle.TARGETS
native_host = node_oracle.require_native_host
WORKLOADS = {"lifecycle": 1000, "mixed": 100}
# 67740cf captured the four historical #43 workloads for the e559ef4 handoff.
HISTORICAL_DRIVER_SHA = "0e30da5858a5432ef9b988f5e6f9d83e748d67e33373dd6f7e64fe832c5ffc6f"
HISTORICAL_SOURCE = "e559ef433e78275b27721786c6f25191239d3f6b"
HISTORICAL_HANDOFF_SHA = "3508f82a089dc674586a5b30084b1f53035b0c229d11a80ea37e20c3399afc5c"
HISTORICAL_PRODUCER_SHA = "65aef981a0c5fa114332a6b526409c23ebcf45548724ce00d3c0a8ffc48503ea"
HISTORICAL_ORACLE_DRIVER_SHA = "47719ee014a8ca87a817df9bfbc76d48423d493f4b9155b1778d042412a60b35"
HISTORICAL_ORACLE_HANDOFFS = {
    "afc80e26acbf5db657cf43ac4f59bc20fc9e6e1e207265916d1854d9a4c036eb":
        "48b9423453335ac6f687aa8d0cb4355dc42f77ce",
    HISTORICAL_HANDOFF_SHA: HISTORICAL_SOURCE,
}
CI_SUPPLY = "qaplet-m3-ci-supply.v1"
PORTABLE_SUPPLY = "qaplet-public-supply.v1"
PARTIAL_SUPPLIES = (CI_SUPPLY, PORTABLE_SUPPLY)
WINDOWS_CHILD = "sdk/process-child.exe"
MODULE_FORMAT = "tests/fixtures/node-format/oracle-suite.json"
PACKAGE_RESOLUTION = "tests/fixtures/node-package/oracle-suite.json"
PATH_URL = "tests/fixtures/node-path-url/oracle-suite.json"
PERFORMANCE = "tests/fixtures/node-execution/oracle-performance-suite.json"
DIRECTORY_METADATA = "tests/fixtures/node-fs/oracle-suite.json"
DIRECTORY_MUTATIONS = "tests/fixtures/node-fs/oracle-mutation-suite.json"
TIMERS = "tests/fixtures/node-timers/oracle-suite.json"
TIMER_TIMEOUT = 10
ROOT_WAIT = "tests/fixtures/node-execution/oracle-root-wait-suite.json"
ROOT_WAIT_TIMEOUT = 60
EXCEPTION_EVENTS = "tests/fixtures/node-exceptions/oracle-suite.json"
RECIPE_BOUND_FIXTURE_SUITES = {
    MODULE_FORMAT: "Module format",
    PACKAGE_RESOLUTION: "Package resolution",
    PATH_URL: "Path/URL",
    PERFORMANCE: "Performance",
    DIRECTORY_METADATA: "Directory/metadata",
    DIRECTORY_MUTATIONS: "Filesystem mutation",
    TIMERS: "Timers",
    ROOT_WAIT: "Root wait",
    EXCEPTION_EVENTS: "Exception events",
}
# Match differential IDs to independently named formal cases.
ORACLE_CASE_ALIASES = {
    "13-conditions-cjs": (PACKAGE_RESOLUTION, "13-conditions.cjs"),
    "13-conditions-mjs": (PACKAGE_RESOLUTION, "13-conditions.mjs"),
    "13-targets-cjs": (PACKAGE_RESOLUTION, "13-targets.cjs"),
    "13-targets-mjs": (PACKAGE_RESOLUTION, "13-targets.mjs"),
    "13-create-require-mjs": (PACKAGE_RESOLUTION, "13-create-require.mjs"),
    "13-search-cjs": (PACKAGE_RESOLUTION, "13-search.cjs"),
    "13-search-mjs": (PACKAGE_RESOLUTION, "13-search.mjs"),
    "18-performance-cjs": (PERFORMANCE, "18-performance.cjs"),
    "18-performance-mjs": (PERFORMANCE, "18-performance.mjs"),
    "18-performance-shape-cjs": (PERFORMANCE, "18-performance-shape.cjs"),
}
CHECKPOINTS_ORACLE = "tests/fixtures/node-checkpoints/oracle-suite.json"
# The complete inventory before exit/finish joined native CI.
PRE_EXIT_FINISH_CI_SUITES = (
    *(f"tests/fixtures/node-oracle/{name}-suite.json" for name in (
        "bootstrap", "capabilities", "process", "current-process", "events", "abort", "cjs", "interop",
        "interop-nul-boundary", "json", "stream-composition", "fs-async", "fs-stream",
        "fs-stream-promise-hooks", "stdio", "util-console", "error-stack-capture",
    )),
    "tests/fixtures/node-duplex/suite.json",
    "tests/fixtures/node-readline/oracle-suite.json",
    CHILD_PROCESS,
    "tests/fixtures/node-oracle/buffer-suite.json",
    MODULE_FORMAT,
    PATH_URL,
    DIRECTORY_METADATA,
    DIRECTORY_MUTATIONS,
    CHECKPOINTS_ORACLE,
    PACKAGE_RESOLUTION,
    PERFORMANCE,
    TIMERS,
    ROOT_WAIT,
    EXCEPTION_EVENTS,
)
PRE_STRONG_EXIT_CI_SUITES = (*PRE_EXIT_FINISH_CI_SUITES, m3_exit_finish.SUITE)
PRE_STREAM_CI_SUITES = (*PRE_STRONG_EXIT_CI_SUITES, m3_exit_finish.STRONG_SUITE)
PRE_SYNC_FILES_CI_SUITES = (*PRE_STREAM_CI_SUITES, m3_stream_oracle.SUITE)
CURRENT_CI_SUITES = (*PRE_SYNC_FILES_CI_SUITES, m3_sync_files.SUITE)
SUITES = CURRENT_CI_SUITES
BOOTSTRAP = "tests/fixtures/node-oracle/bootstrap-suite.json"
INTEROP = "tests/fixtures/node-oracle/interop-suite.json"
PROCESS = "tests/fixtures/node-oracle/process-suite.json"
ARGUMENT_SEPARATOR_SUITES = (PROCESS, CHILD_PROCESS, EXCEPTION_EVENTS, m3_stream_oracle.SUITE)
CURRENT_PROCESS = "tests/fixtures/node-oracle/current-process-suite.json"
PROMISE_HOOKS = "tests/fixtures/node-oracle/fs-stream-promise-hooks-suite.json"
ORACLE_TIMEOUT = 30
ORACLE_OUTPUT_LIMIT = 1024 * 1024
CURRENT_CI_SCOPE = "current-ci"
HISTORICAL_CURRENT_CI_SCOPE = "historical-current-ci"
ROUND_14_CI_SOURCE = "0d8794b9b3910229064a96e6effdc0557d52c69a"
# Round 15's ZIP layout and published encoding commits share a supplier recipe and CI inventory.
ROUND_15_CI_RECIPE = "b939deb86f0e7bf1345295cc95f3f471790485ef7801df4eda35f2ff1de3d3f6"
ROUND_16_CI_SOURCE = "0cbd0bf218e120bc4e5d1357cf223921e921a511"
ROUND_20_CI_SOURCE = "c2c8543fece898ccc2a66110ab65df0c2c655b39"
HISTORICAL_CURRENT_CI_RECIPES = {
    ROUND_20_CI_SOURCE: "46af470acb668ec4ac2bbe3316e34905187ccee810a4839e278cc2f9197c16c4",
    ROUND_16_CI_SOURCE: ROUND_15_CI_RECIPE,
    ROUND_14_CI_SOURCE: "8cf2dd05a41cbb61d0edb4138ad71154141afb308b16f5a77cd05ca13800d279",
    "ecadcc72496c5a5aacc1b0b60ff8d82c0bf2c616": ROUND_15_CI_RECIPE,
    "e633d3245c17a346ed72699fb102feef290519af": ROUND_15_CI_RECIPE,
}
ROUND_24_CI_SOURCE = "3b80bd409dec5ed9e975b61bf38a52da229d0dda"
ROUND_28_CI_RECIPE = "e40f141ce1cc69ca5d20632ec79761fe59c5a6650573da58e16de9561a2f4758"
PRE_SYNC_FILES_CI_RECIPES = {
    "9127de467c2474fd472ef6fba95d60894b256a79": ROUND_28_CI_RECIPE,
}
PRE_DARWIN_SYNC_FILES_CI_SOURCE = "19052016d172e49313a62851719e93387181d129"
ROUND_38_CI_SOURCE = "9b0b7a8596f52f964fa448b4afe211c79fc0ec04"
PRE_STREAM_CI_RECIPES = {
    ROUND_24_CI_SOURCE: "978d5646ab3d01e3e4780c1eafce4c22fda78bd590598a5b84054a9fe7694060",
    "2ee7df9e880c25b17b5f377b9d8352e33b713c17": ROUND_28_CI_RECIPE,
}
PRE_READLINE_PIPE_DRIVER = {
    "sha256": "7233090b5050bc70fdee96b6901831827d75dc811e873b95e29c4472dd98641d",
    "size_bytes": 53226,
}
PRE_READLINE_PIPE_RECIPES = {
    **HISTORICAL_CURRENT_CI_RECIPES,
    ROUND_24_CI_SOURCE: PRE_STREAM_CI_RECIPES[ROUND_24_CI_SOURCE],
}
UTIL_CONSOLE = "tests/fixtures/node-oracle/util-console-suite.json"
HISTORICAL_ORACLE_SUITES = {
    UTIL_CONSOLE: {
        "sha256": "3078dd1619b3b2f2ca3409a96da875427cb4c6fde029daf375ff0fca57980173", "size_bytes": 2114,
    },
    "tests/fixtures/node-oracle/fs-stream-promise-hooks-suite.json": {
        "sha256": "b42460265395708e1beb17c19e5dc998417314ffc2ab6cbcedd000f75e08746e", "size_bytes": 402,
    },
}
RELOCATION = m3_relocated.RELOCATION
SUPPLEMENT = {
    "03-node-file-entry": ("AC-M3-01", "Explicit Node CLI file entry and application error"),
    "03-sdk-entry-boundary": ("AC-M3-01", "Public external C one-entry ownership and legacy compatibility"),
    "14-cjs-nul-boundary": ("AC-M3-02", "CommonJS static export name containing U+0000"),
    "38-resource-termination": ("AC-M3-08", "Combined native resource stop, failure, and physical retirement"),
    m3_typed_capabilities.CASE: ("AC-M3-07", "Type declarations, CLI and SDK capability projection"),
    "41-clack-app": ("AC-M3-12", "Pinned Clack graph on actual terminal including long wait and restoration"),
    m3_async_files_c.HELD: ("GX-03", "Actual Linux FIFO read during stop and write during Abort"),
    m3_async_files_c.BUDGET: ("AC-M3-06", "Actual Linux whole FIFO read at and above its data cap"),
    RELOCATION: ("GX-11", "Relocated CLI and package-external C product byte replay"),
}
BACKENDS = {
    "12-c-close-canonical": ({"win-x64"}, "Win32 CloseHandle canonical failure and retry"),
    **{f"12-c-{mode}": (set(TARGETS) - {"win-x64"}, "Owned POSIX nonblocking warning pipe")
       for mode in module_format.POSIX_PIPE_MODES},
    **{name: ({"win-x64"}, "Controlled Windows x64 NTSTATUS provider")
       for name in m3_process_diagnostics.WIN_CASES},
    "07-cwd-unc": ({"win-x64"}, "Actual Windows UNC directory and per-drive working directory"),
    m3_path_url_cli.WINDOWS: ({m3_path_url_cli.WINDOWS_TARGET}, "Actual Windows drive and localhost UNC cwd"),
    m3_sync_files.WINDOWS_FILEMAP: ({m3_sync_files.WINDOWS_TARGET}, "Actual Windows mapped file"),
    m3_sync_files.WINDOWS_FLAGS: ({m3_sync_files.WINDOWS_TARGET}, "Actual Windows file flags"),
    m3_sync_files.WINDOWS_NEGATIVE: ({m3_sync_files.WINDOWS_TARGET}, "Product refusal of Windows internal numeric flags"),
    "28-metadata-permissions": ({"linux-x64", "linux-arm64"}, "Linux filesystem DAC"),
    "28-unc-metadata-sync": ({"win-x64"}, "Actual Windows localhost UNC file"),
    "35-console-sigint": ({"win-x64"}, "Windows private Console CTRL_C_EVENT"),
    "35-posix-signals": ({"linux-x64"}, "Matrix-declared native Linux PTY and POSIX signals"),
    m3_inherit_pipe.CASE: (m3_inherit_pipe.TARGETS, "POSIX inherited pipe status flags"),
    **{case_id: ({"linux-x64", "linux-arm64"}, "Actual Linux child ignores SIGTERM")
       for case_id in LINUX_HELD_CASES},
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read(path):
    return read_json(Path(path))


def catalog():
    matrix = read(MATRIX)
    definitions = {case["id"]: case for case in matrix["cases"]}
    declarations = defaultdict(dict)
    for entry in matrix["entries"]:
        targets = TARGETS if "all" in entry["platforms"] else entry["platforms"]
        for case_id in entry["cases"]:
            require(case_id in definitions, f"Unknown case in capability matrix: {case_id}")
            for target in targets:
                if target in TARGETS:
                    declarations[case_id].setdefault(target, []).append(entry["id"])
    oracle_cases = {}
    for suite in SUITES:
        definitions_for_suite = (m3_stream_oracle.cases() if suite == m3_stream_oracle.SUITE
                                 else read(ROOT / suite)["cases"])
        for case in definitions_for_suite:
            require(case["id"] not in oracle_cases, f"Duplicate Oracle case: {case['id']}")
            oracle_cases[case["id"]] = {"suite": suite, "cases": [case["id"]]}
    for case_id in m3_sync_files.WINDOWS_FIXTURES:
        require(case_id not in oracle_cases and definitions[case_id]["source"] == m3_sync_files.windows_source(case_id),
                f"Wrong or duplicate Windows filesystem route: {case_id}")
        oracle_cases[case_id] = {"suite": m3_sync_files.SUITE, "cases": [case_id]}
    for case_id, observations in m3_module_format_cli.ROUTES.items():
        require(case_id not in oracle_cases and case_id in definitions,
                f"Unknown or duplicate supplemental module format CLI route: {case_id}")
        oracle_cases[case_id] = {"suite": MODULE_FORMAT, "cases": observations}
    for case_id, case in m3_package_cli.CASES.items():
        require(case_id not in oracle_cases and definitions[case_id]["source"] == case.source,
                f"Wrong or duplicate supplemental package CLI route: {case_id}")
        oracle_cases[case_id] = {"suite": PACKAGE_RESOLUTION, "cases": [case_id]}
    for case_id in m3_directory_os.CASES:
        require(case_id not in oracle_cases and definitions[case_id]["source"] == m3_directory_os.fixture(case_id),
                f"Wrong or duplicate directory OS route: {case_id}")
        oracle_cases[case_id] = {"suite": DIRECTORY_METADATA, "cases": [case_id]}
    for run_id, (suite, case_id) in ORACLE_CASE_ALIASES.items():
        route = oracle_cases[run_id]
        require(route["suite"] == suite and case_id not in oracle_cases,
                f"Wrong or duplicate differential route: {case_id}")
        oracle_cases[case_id] = route
    oracle_cases["14-interop-manifest"] = {
        "suite": INTEROP, "cases": [case["id"] for case in read(ROOT / INTEROP)["cases"]],
    }
    oracle_cases["03-node-file-entry"] = {
        "suite": BOOTSTRAP, "cases": [case["id"] for case in read(ROOT / BOOTSTRAP)["cases"]],
    }
    oracle_cases["04-discovery"] = oracle_cases["04-builtin-common"]
    oracle_cases["04-missing"] = oracle_cases[m3_builtin_capabilities.MISSING]
    oracle_cases["07-identity"] = oracle_cases["07-identity-current"]
    oracle_cases[m3_stream_oracle.WRITABLE] = {
        "suite": m3_stream_oracle.SUITE,
        "cases": [case["id"] for case in m3_stream_oracle.cases() if case["api"] == "Writable"],
    }
    windows_path_cases = (m3_path_url_cli.WINDOWS, *m3_path_url_cli.UNC_CASES)
    for case in windows_path_cases:
        oracle_cases[case] = {"suite": PATH_URL, "cases": [case]}
    require(definitions[m3_inherit_pipe.CASE]["source"] == m3_inherit_pipe.SOURCE and
            definitions[m3_exit_finish.UNSETTLED_CASE]["source"] == m3_exit_finish.UNSETTLED_SOURCE,
            "Native process observation fixtures differ from the capability catalog")
    oracle_cases[m3_inherit_pipe.CASE] = {"suite": CHILD_PROCESS, "cases": [m3_inherit_pipe.CASE]}
    oracle_cases[m3_exit_finish.UNSETTLED_CASE] = {
        "suite": m3_exit_finish.SUITE, "cases": [m3_exit_finish.UNSETTLED_CASE],
    }
    oracle_cases["19-exit-listeners"]["cases"] = m3_exit_finish.LISTENER_CASES
    oracle_cases["19-strong-exit"] = {
        "suite": m3_exit_finish.STRONG_SUITE,
        "cases": [case["id"] for case in read(ROOT / m3_exit_finish.STRONG_SUITE)["cases"]],
    }
    cases = {}
    for case_id, declared in sorted(declarations.items()):
        selected, reason = BACKENDS.get(case_id, (TARGETS, "Capability matrix platform selectors"))
        cases[case_id] = {
            **definitions[case_id], "declarations": declared,
            "applicable": [target for target in TARGETS if target in declared and target in selected],
            "applicability": reason, "route": oracle_cases.get(case_id),
        }
    for case_id, (acceptance, seam) in SUPPLEMENT.items():
        linux_fifo = case_id in (m3_async_files_c.HELD, m3_async_files_c.BUDGET)
        cases[case_id] = {"id": case_id, "acceptance": acceptance, "seam": seam,
                          "applicable": list(m3_async_files_c.LINUX_TARGETS if linux_fifo else TARGETS),
                          "applicability": "Actual Linux FIFO" if linux_fifo else "All native targets",
                          "route": oracle_cases.get(case_id)}
    for lane, contracts in (("builtin_capabilities", m3_builtin_capabilities.CONTRACTS),
                            ("exit_finish_c", exit_finish.CONTRACTS),
                            ("exception_c", m3_exception_c.CONTRACTS),
                            ("resource_termination_c", m3_resource_termination_c.CONTRACTS),
                            ("execution_c", public_c_execution.CONTRACTS), ("signals_c", m3_signals_c.CONTRACTS),
                            ("relocated", m3_relocated.CONTRACTS),
                            ("stream_budget_c", m3_stream_budget_c.CONTRACTS)):
        for case_id, modes in contracts.items():
            require(cases[case_id]["route"] is None, f"Overlapping public C evidence route: {case_id}")
            cases[case_id]["c_route"] = {"lane": lane, "modes": list(modes)}
    held = cases[m3_child_sdk_c.HELD]
    require(held["route"] is None and held["applicable"] == list(TARGETS),
            "Wrong or overlapping held execFile SDK route")
    held["native_route"] = {
        "lane": "child_sdk_c",
        "targets": {
            target: {"mode": m3_child_sdk_c.applicable_cases(target)[m3_child_sdk_c.HELD],
                     "source": m3_child_sdk_c.WIN_SOURCE_REPO if target == "win-x64" else m3_child_sdk_c.SOURCE,
                     "kind": m3_checkpoint_c.HELD if target == "win-x64" else m3_checkpoint_c.ORDINARY}
            for target in TARGETS
        },
    }
    for case_id, (_, _, mode, kind) in m3_abort_engine_c.CASES.items():
        require(cases[case_id]["route"] is None, f"Overlapping Abort engine evidence route: {case_id}")
        cases[case_id]["c_route"] = {"lane": "abort_engine_c", "modes": list(mode), "kind": kind}
    for case_id, (mode, _, _, kind, _) in m3_path_url_engine_c.MODES.items():
        require(cases[case_id]["route"] is None, f"Overlapping Path/URL engine evidence route: {case_id}")
        cases[case_id]["c_route"] = {"lane": "path_url_engine_c", "modes": [mode], "kind": kind}
    cases[m3_builtin_capabilities.DISCOVERY]["native_route"] = {
        "lane": "builtin_capabilities", "modes": list(m3_builtin_capabilities.DISCOVERY_CASES),
    }
    cases[m3_typed_capabilities.CASE]["native_route"] = {
        "lane": "typed_capabilities", "modes": list(m3_typed_capabilities.CHECKS),
        "projection": {"lane": "builtin_capabilities", "contracts": [m3_builtin_capabilities.DISCOVERY, "04-sdk-copy"]},
    }
    cases["04-missing"]["native_route"] = {
        "lane": "builtin_capabilities", "modes": [m3_builtin_capabilities.MISSING_OBSERVER],
    }
    cases["19-strong-exit"]["c_route"] = {"lane": "exit_finish_c", "modes": list(exit_finish.STRONG)}
    for target, (case_id, driver) in m3_signals_cli.BACKENDS.items():
        require(cases[case_id]["route"] is None and cases[case_id]["applicable"] == [target],
                f"Wrong or overlapping system signal evidence route: {case_id}")
        cases[case_id]["native_route"] = {"lane": "signals_cli", "target": target, "driver": driver}
    root_case = cases[m3_cjs_root_metadata.CASE]
    require(root_case['route'] is None and root_case['source'] == m3_cjs_root_metadata.FIXTURE,
            'CommonJS root metadata requires the original native fixture')
    root_case['native_route'] = {'lane': 'cjs_root_metadata', 'targets': list(TARGETS)}
    for case_id in m3_cjs_interop_c.CASES:
        require(cases[case_id]["route"] is None and cases[case_id]["applicable"] == list(TARGETS),
                f"Wrong or overlapping CJS/interop resource evidence route: {case_id}")
        cases[case_id]["native_route"] = {"lane": "cjs_interop_c", "targets": list(TARGETS)}
    for case_id, (_, _, kind) in m3_cjs_controlled_c.CASES.items():
        require(cases[case_id]["route"] is None and cases[case_id]["applicable"] == list(TARGETS),
                f"Wrong or overlapping controlled CJS evidence route: {case_id}")
        cases[case_id]["native_route"] = {"lane": "cjs_controlled_c", "targets": list(TARGETS), "kind": kind}
    commander_sources = {m3_commander_host.FILE_CASE: m3_commander_host.HOST_SOURCE,
                         m3_commander_host.HEAP_CASE: m3_commander_host.STACK_SOURCE,
                         m3_commander_host.LEGACY_CASE: m3_commander_host.LEGACY_SOURCE}
    for case_id, modes in m3_commander_host.CONTRACTS.items():
        case = cases[case_id]
        require(case["route"] is None and case["applicable"] == list(TARGETS)
                and case["source"] == commander_sources[case_id],
                f"Wrong or overlapping Commander Host evidence route: {case_id}")
        route = {"lane": "commander_host", "modes": list(modes)}
        if case_id == m3_commander_host.LEGACY_CASE:
            case["native_route"] = {**route, "targets": list(TARGETS)}
        else:
            if case_id == m3_commander_host.HEAP_CASE:
                route["kind"] = m3_commander_host.HEAP_KIND
            case["c_route"] = route
    for case_id in m3_sync_files.WINDOWS_FIXTURES:
        cases[case_id]["parity"] = case_id != m3_sync_files.WINDOWS_NEGATIVE
    cases[m3_sync_files.WINDOWS_FILEMAP]["native_route"] = {
        "lane": "sync_files_c", "targets": [m3_sync_files.WINDOWS_TARGET],
    }
    for case_id in m3_async_files_c.CASES:
        require(cases[case_id]["route"] is None, f"Overlapping async file evidence route: {case_id}")
        routes = [target for target in TARGETS if case_id in m3_async_files_c.cases_for(target)]
        require(routes == cases[case_id]["applicable"], f"Async file evidence route omits an applicable host: {case_id}")
        cases[case_id]["native_route"] = {"lane": "async_files_c", "targets": routes}
    for case_id in m3_tty.CASES:
        require(cases[case_id]["route"] is None and cases[case_id]["applicable"] == list(m3_tty.TARGETS),
                f"Wrong or overlapping native TTY evidence route: {case_id}")
        cases[case_id]["native_route"] = {"lane": "tty_c", "targets": list(m3_tty.TARGETS)}
    for case_id in m3_readline_terminal.CASES:
        require(cases[case_id]["route"] is None, f"Overlapping Readline terminal evidence route: {case_id}")
        cases[case_id]["native_route"] = {"lane": "readline_terminal", "targets": list(m3_readline_terminal.TARGETS)}
    for case in windows_path_cases:
        require(cases[case]["source"] == m3_path_url_cli.SOURCES[case]
                and cases[case]["applicable"] == [m3_path_url_cli.WINDOWS_TARGET],
                "Windows Path/URL or UNC route differs from the capability declaration")
    intrinsics = cases[m3_path_url_cli.INTRINSICS]
    require(intrinsics["route"] is None and intrinsics["source"] == m3_path_url_cli.SOURCES[m3_path_url_cli.INTRINSICS]
            and intrinsics["applicable"] == list(TARGETS),
            "Intrinsic Path/URL route differs from the capability declaration")
    intrinsics["native_route"] = {"lane": "path_url_intrinsics", "targets": list(TARGETS),
                                  "kind": "controlled-public-intrinsic-hardening"}
    profile = cases[m3_numeric_nan_profile.CASE]
    require(profile["route"] is None and profile["source"] == m3_numeric_nan_profile.SOURCE,
            "Wrong or overlapping numeric NaN profile evidence route")
    profile["native_route"] = {"lane": "numeric_nan_profile", "targets": list(m3_numeric_nan_profile.TARGETS)}
    package_fault = cases[m3_package_controlled_c.CASE]
    require(package_fault["route"] is None
            and package_fault["source"] == "tests/native/" + m3_package_c.SOURCE_REPO
            and package_fault["applicable"] == list(TARGETS),
            "Wrong or overlapping controlled package evidence route")
    package_fault["native_route"] = {"lane": "package_controlled_c", "targets": list(TARGETS),
                                     "kind": m3_package_controlled_c.KIND}
    for case_id in m3_package_cache_files.CASES:
        require(cases[case_id]["route"] is None, f"Overlapping package file evidence route: {case_id}")
        cases[case_id]["native_route"] = {"lane": "package_cache_files", "targets": list(TARGETS)}
    for case_id in m3_module_format_os.CASES:
        route = cases[case_id]
        require(route["route"] is None and route["source"] == m3_module_format_os.ORIGINAL,
                f"Wrong or overlapping module format OS route: {case_id}")
        route["native_route"] = {"lane": "module_format_os", "targets": list(TARGETS)}
    for case_id, route in m3_application_evidence.routes(TARGETS).items():
        require(cases[case_id]["route"] is None, f"Overlapping application evidence route: {case_id}")
        cases[case_id]["application_route"] = route
    return {
        "schema": "qaplet-m3-native-catalog.v1", "matrix": identity(MATRIX),
        "declarations": {entry["id"]: {key: entry[key] for key in ("status", "profiles", "difference")}
                         for entry in matrix["entries"]},
        "workloads": WORKLOADS, "cases": cases,
        "native": [{"target": target, "os": os_name, "arch": arch, "status": "not_run",
                    "case_ids": [case_id for case_id, case in cases.items()
                                 if target in case["applicable"]]}
                   for target, (os_name, arch) in TARGETS.items()],
    }


def same(actual, expected):
    return all(actual[key] == expected[key] for key in ("sha256", "size_bytes"))


def load_supply(path, cli):
    handoff = read(path)
    require(handoff["status"] == "pass", "Successful #42 handoff required")
    supplied_cli, = [record for record in handoff["primary_artifacts"]
                     if record["path"].replace("\\", "/").endswith("/qaplet.com")]
    require(same(identity(cli), supplied_cli), "CLI bytes differ from selected #42 supply")
    return handoff


def validate_loader(originals, target, host, handoff, loader, manifest_ref):
    require(bool(loader) == (target != "win-x64"), "Select the Windows PE route or provide the native POSIX APE loader")
    if not loader:
        require(manifest_ref is None, "Windows direct PE has no loader manifest")
        return
    originals.file(loader)
    system, arch = TARGETS[target]
    portable_arm = system == "Linux" and arch == "aarch64" and host["page_size"] == 65536
    locked = InputLock()
    if system == "Darwin" or portable_arm:
        require(manifest_ref, "The selected native loader requires the audited Ubuntu loader manifest")
    if manifest_ref:
        if handoff.get("schema") in PARTIAL_SUPPLIES:
            require(same(manifest_ref, handoff["loaders"]), "Loader manifest differs from the Ubuntu supply")
        from startup import check_native_loaders
        bundle = originals.read(manifest_ref)
        operations = {"build"} if handoff.get("schema") == CI_SUPPLY else {"build", "distribute"}
        require(bundle["schema_version"] == 1 and bundle["report_kind"] == "ape-loaders"
                and bundle["operation"] in operations and bundle["host"]["os"] == "Linux"
                and bundle["status"] == "pass" and bundle["input_lock"] == locked.identity(),
                "Audited Ubuntu ape-loaders v1 manifest required")
        portable = originals.read(handoff["supplier"])["portable_helpers"] if portable_arm else None
        if portable:
            check_portable_helper(portable, locked)
        check_native_loaders(bundle, locked, system, portable["loader"] if portable else None)
    if system == "Darwin" or portable_arm:
        expected, = [entry for entry in bundle["helpers"] if (entry["os"], entry["arch"]) == (system, arch)]
        if portable_arm:
            require(same(expected, portable["loader"]), "Linux ARM64 64 KiB loader differs from the selected SDK producer")
    else:
        expected = loader_inputs(locked.component("cosmocc"))[f"bin/ape-{arch}.elf"]
    require(same(loader, expected), "Selected native loader differs from the locked target route")
    if target in handoff["replay"]:
        require(same(loader, handoff["replay"][target]["loader"]), "Loader differs from the audited #42 native replay")


def child_path(cli, target):
    return cli.parent / (WINDOWS_CHILD if target == "win-x64" else "qaplet-host.com")


def verify_child(originals, child, cli, target, handoff, supplier):
    recipe = supplier["sdk_recipe"]
    require((supplier["report_kind"], supplier["scope"], supplier["status"], supplier["host"]["os"])
            == ("qaplet-sdk", "build", "pass", "Linux") and recipe["working_tree_dirty"] is False
            and recipe["git_commit"] == handoff["source"] and recipe["sha256"] == handoff["recipe"],
            "Native child requires the exact clean Ubuntu SDK supply")
    path_kind = PureWindowsPath if target == "win-x64" else PurePosixPath
    expected_path = child_path(path_kind(cli["path"]), target)
    local = originals.file(child)
    require(child["path"] == str(expected_path) and same_actual_leaf(
        local, child_path(originals.file(cli), target)), "Native child is outside the selected SDK artifacts")
    if target == "win-x64":
        name = WINDOWS_CHILD
        expected, = [item for item in supplier["distribution"] if item["file"] == name]
    else:
        name = expected_path.name
        expected, = [item for item in supplier["artifacts"] if item["name"] == "qaplet-host"]
    require(same(child, expected), "Native child differs from the selected Ubuntu supply")
    member, = [item for item in supplier["package"]["members"] if item["file"] == name]
    require(same(member, expected) and same(handoff["archive"], supplier["package"]),
            "Native child differs from the SDK package inventory")
    with zipfile.ZipFile(originals.file(handoff["archive"])) as package:
        require(local.read_bytes() == package.read(name), "Native child differs from the SDK ZIP member")
    return local


def child_context_paths(report, target):
    directory = report.with_name(report.stem + "-context")
    executable = "qaplet-probe.exe" if target == "win-x64" else "qaplet-probe"
    return directory / "child cwd 子" / "bin" / executable, directory / "missing-executable"


def child_suite(target, fixture_directory, child, loader, context, missing):
    template = read_child_process_template()
    entries = [entry for entry in template["cases"] if target in BACKENDS.get(entry["id"], (TARGETS, None))[0]]
    return resolve_child_cases(template, entries, fixture_directory, child, loader, context, missing)


# The Linux x64 row owns the same JavaScript fixtures and assertion IDs.
# Native stream I/O, process lifetimes, clocks and numeric profiles stay local.
CANONICAL_SUITES = frozenset({
    "tests/fixtures/node-oracle/events-suite.json",
    "tests/fixtures/node-duplex/suite.json",
    "tests/fixtures/node-oracle/stream-composition-suite.json",
    "tests/fixtures/node-oracle/buffer-suite.json",
})
PLATFORM_SCOPE = "platform-delta"


def current_ci_suites(target, inventory, suites=CURRENT_CI_SUITES, *, delta=False):
    if delta:
        require(target != "linux-x64" and CANONICAL_SUITES <= set(suites), "Invalid canonical Oracle selection")
        suites = [name for name in suites if name not in CANONICAL_SUITES]
    hooks = read(ROOT / PROMISE_HOOKS)["cases"]
    require(hooks, "Promise hook suite must have declared cases")
    applicable = any(target in inventory["cases"][case["id"]]["applicable"] for case in hooks)
    return [name for name in suites if applicable or name != PROMISE_HOOKS]


def current_process_cases():
    cases = read(ROOT / PROCESS)["cases"]
    current = [case for case in cases if case["id"] != "07-identity"]
    require(current and len(current) == len(cases) - 1, "Missing original process identity case")
    return current


def current_process_suite(cases, fixture_directory):
    return {"cases": [{**case, "fixture": str(fixture_directory / case["fixture"])} for case in cases]}


def guard_mutation_targets(report, suite):
    raw = report.with_name(report.stem + "-raw")
    require(raw.resolve() == raw and not raw.exists(), "Filesystem mutations require a fresh owned artifact root")
    for case in read(suite)["cases"]:
        for role in ("oracle", "product"):
            cwd = raw / case["id"] / role
            require(cwd.resolve() == cwd and cwd.is_relative_to(raw), "Filesystem mutation case root escaped")
            for relative in (*case["files"], *case["directories"]):
                affected = cwd / relative
                require(affected.resolve() == affected and affected.is_relative_to(cwd),
                        "Filesystem mutation target escaped its owned case root")


def mutation_tree_entries(root):
    entries = {}
    pending = [root]
    while pending:
        path = pending.pop()
        info = path.lstat()
        kind = stat.S_IFMT(info.st_mode)
        reparse = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        name = path.relative_to(root).as_posix()
        require(not reparse and kind in (stat.S_IFDIR, stat.S_IFREG), "Nonordinary filesystem mutation entry: " + name)
        if path == root:
            require(kind == stat.S_IFDIR, "Filesystem mutation root must be a directory")
        else:
            entries[name + "/" if kind == stat.S_IFDIR else name] = path
        if kind == stat.S_IFDIR:
            # Keep scan errors visible instead of treating an unreadable subtree as empty.
            with os.scandir(path) as children:
                pending.extend(path / child.name for child in children)
    return entries


def mutation_zip_bytes(entries):
    """Encode tree paths and bytes without host metadata."""
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", allowZip64=False) as tree:
        for name, contents in sorted(entries.items()):
            member = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            member.create_system = 3  # Unix permission and file type bits
            if name.endswith("/"):
                member.external_attr = ((stat.S_IFDIR | 0o755) << 16) | 0x10
            else:
                member.external_attr = (stat.S_IFREG | 0o644) << 16
            tree.writestr(member, contents, compress_type=zipfile.ZIP_STORED)
    return buffer.getvalue()


def retain_mutation_trees(report):
    for row in report["cases"]:
        trees = row["mutation_trees"] = {}
        for role in ("oracle", "product"):
            side = row[role]
            if side["status"] != "executed":
                continue
            cwd = Path(side["command"]["cwd"])
            archive = cwd.with_name(role + "-tree.zip")
            try:
                entries = mutation_tree_entries(cwd)
                # Keep empty directory observations through regular-file artifact uploads.
                contents = {name: b"" if name.endswith("/") else path.read_bytes() for name, path in entries.items()}
                data = mutation_zip_bytes(contents)
                with archive.open("xb") as stream:
                    stream.write(data)
                trees[role] = identity(archive)
            except (OSError, ValueError, zipfile.LargeZipFile) as error:
                trees[role] = {"error": str(error)}
                report["status"] = "run_failed"


def oracle_suite_schedule(suite, timeout, output_limit):
    if suite == TIMERS:
        timeout = min(timeout, TIMER_TIMEOUT)
    elif suite == ROOT_WAIT:
        timeout = max(timeout, ROOT_WAIT_TIMEOUT)
    elif suite == CHECKPOINTS_ORACLE:
        timeout = min(timeout, m3_checkpoint_cli.TIMEOUT)
    if suite == m3_stream_oracle.SUITE:
        output_limit = min(output_limit, m3_stream_oracle.LIMIT)
    return timeout, output_limit


def controlled_oracle_supply(args, host, index):
    """Use a frozen dev.py build only for a separately scoped Oracle collection."""
    workflow = read(args.handoff)
    argv = workflow["commands"][-1]["argv"]
    require(argv.count("--report") == 1 and argv[-1] != "--report", "Missing frozen SDK build report")
    original = argv[argv.index("--report") + 1]
    path = (args.handoff.parent / "sdk-build.json").resolve(strict=True)
    require(Originals(args.path_map).path(original) == path, "Workflow points to another SDK producer")
    supplier = read(path)
    directory = args.cli.resolve().parent
    archive = identity(directory / "qaplet-sdk.zip")
    local = identity(path)
    handoff = sdk_node_endurance.probe_inputs(workflow, supplier, dict(local, path=original), archive)
    require(supplier["host"]["os"] == "Linux" and args.cli.name == "qaplet.com"
            and same(identity(args.cli), handoff["primary_artifacts"][0]), "CLI differs from the controlled SDK")
    index.update(scope="controlled-runner-probe", controlled_probe=True, host=host,
                 supplier=local, archive=archive, driver=identity(Path(__file__)))
    sdk_node_endurance.verify_application_loader(index, supplier, args.loader, args.loader_manifest)
    check_package(supplier, directory)
    return dict(handoff, supplier=local)


def collect_oracle(args):
    delta = getattr(args, "platform_delta", False)
    require(not (delta and getattr(args, "current_ci", False)), "Conflicting Oracle selections")
    current_ci = getattr(args, "current_ci", False) or delta
    probe = getattr(args, "controlled_probe", False)
    require(not probe or not current_ci, "Controlled Oracle probes cannot select formal CI")
    require(probe or not getattr(args, "path_map", None), "Only probes may map a frozen workflow path")
    require(not current_ci or not args.suite, "Current CI selects the complete applicable suite inventory")
    require(not (current_ci or probe) or (args.timeout, args.max_output_bytes) == (ORACLE_TIMEOUT, ORACLE_OUTPUT_LIMIT),
            "Current CI uses the fixed Oracle invocation budgets")
    applicable = current_ci_suites(args.target, catalog(), delta=delta) if current_ci or probe else SUITES
    selected = args.suite or applicable
    require(len(selected) == len(set(selected)), "Repeated Oracle suite would overwrite previous results")
    require(not probe or set(selected) <= set(applicable), "Oracle suite is inapplicable on this host")
    host = node_oracle.measured_host()
    native_host(host, args.target)
    loader = identity(args.loader) if args.loader else None
    loader_manifest = identity(args.loader_manifest) if args.loader_manifest else None
    index_inputs = {"scope": PLATFORM_SCOPE if delta else CURRENT_CI_SCOPE} if current_ci else {}
    if probe:
        handoff = controlled_oracle_supply(args, host, index_inputs)
        originals = Originals([])
    else:
        handoff = load_supply(args.handoff, args.cli)
        maps = []
        if handoff.get("schema") in PARTIAL_SUPPLIES:
            local = args.handoff.resolve().parent
            for key, location in (("supplier", "sdk/build.json"), ("archive", "sdk/artifacts/qaplet-sdk.zip")):
                maps.append(handoff[key]["path"] + "=" + str(local / location))
        originals = Originals(maps)
        supplier = originals.read(handoff["supplier"])
        consume_scoped_identity(supplier, index_inputs, False)
        require((supplier["report_kind"], supplier["scope"], supplier["status"], supplier["host"]["os"])
                == ("qaplet-sdk", "build", "pass", "Linux"), "A passing Ubuntu SDK build is required")
        recipe = supplier["sdk_recipe"]
        require(recipe["working_tree_dirty"] is False and recipe["git_commit"] == handoff["source"]
                and recipe["sha256"] == handoff["recipe"], "Oracle SDK source or recipe differs from handoff")
        audited_cli, = (row for row in supplier["artifacts"] if row["name"] == "qaplet")
        require(audited_cli["audit"]["status"] == "pass" and same(identity(args.cli), audited_cli),
                "Oracle CLI differs from the audited SDK executable")
        validate_loader(originals, args.target, host, handoff, loader, loader_manifest)
    acquisition = identity(args.acquisition) if args.acquisition else None
    if "oracle" in handoff:
        require(acquisition and same(acquisition, handoff["oracle"]["signed_acquisition"]),
                "Oracle acquisition differs from the selected supply")
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    loader_prefix = [str(args.loader.resolve())] if args.loader else []
    product_command = [*loader_prefix, str(args.cli.resolve()), "run", "--compat=node", "{fixture}"]
    executions, statuses = {}, {}
    if args.target in m3_exit_finish.UNSETTLED_TARGETS and m3_exit_finish.SUITE in selected:
        index_inputs["unsettled_acceptance_policy"] = identity(ROOT / m3_exit_finish.UNSETTLED_POLICY)
    for name in selected:
        suite = ROOT / name
        filename = name if name == m3_stream_oracle.SUITE else suite.parent.name + "-" + suite.stem
        report = output_dir / (filename + ".json")
        command = [*product_command, "--"] if name in ARGUMENT_SEPARATOR_SUITES else product_command
        result = dict(schema="qaplet.node-oracle.v1", action="run", started_at=node_oracle.now())
        if probe:
            result["scope"] = "controlled-runner-probe"
        try:
            if name == m3_stream_oracle.SUITE:
                suite = m3_stream_oracle.collect_suite(report)
            if name == m3_sync_files.SUITE and TARGETS[args.target][0] == "Darwin":
                suite = m3_sync_files.collect_darwin_suite(ROOT, report)
            if name in m3_exit_finish.NATIVE_SUITES:
                cases = m3_exit_finish.native_cases(read(suite), args.target,
                                                     include_unsettled=name == m3_exit_finish.SUITE)
                suite = report.with_name(report.stem + "-resolved.json")
                write_json(suite, m3_exit_finish.resolved_suite(cases, ROOT))
            if (current_ci or probe) and name == PROCESS:
                suite = report.with_name(report.stem + "-current-ci.json")
                write_json(suite, current_process_suite(current_process_cases(), (ROOT / PROCESS).parent))
            if name == CHILD_PROCESS:
                cli = identity(args.cli)
                child = identity(child_path(args.cli.resolve(), args.target))
                supplier = originals.read(handoff["supplier"])
                native = verify_child(originals, child, cli, args.target, handoff, supplier)
                context, missing = child_context_paths(report, args.target)
                context.parent.mkdir(parents=True)
                shutil.copy2(args.loader or native, context)
                index_inputs.update(child=child, context_child=identity(context))
                suite = report.with_name(report.stem + "-suite.json")
                write_json(suite, child_suite(args.target, (ROOT / CHILD_PROCESS).parent, child["path"],
                                              loader["path"] if loader else None, context, missing))
            if name == DIRECTORY_MUTATIONS:
                guard_mutation_targets(report, suite)
            timeout, output_limit = oracle_suite_schedule(name, args.timeout, args.max_output_bytes)
            differential = m3_checkpoint_cli.differential if name == CHECKPOINTS_ORACLE else node_oracle.differential
            differential(SimpleNamespace(
                controlled_probe=probe, controlled_proc_root=None, suite=suite, target=args.target,
                product_command=command, product_inputs=args.handoff,
                acquisition_report=args.acquisition, report=report, cache=args.cache,
                timeout=timeout, max_output_bytes=output_limit,
            ), result)
            if name == CHILD_PROCESS and args.target in m3_inherit_pipe.TARGETS and result["status"] in ("pass", "mismatch"):
                directory = report.with_name(report.stem + "-inherit-pipe")
                supplement = m3_inherit_pipe.collect(directory, product_command[:-1], loader["path"], child["path"])
                result["inherit_pipe"] = supplement
                if supplement["command"]["exit_code"] != 0 or supplement["command"]["supervisor_reason"]:
                    result["status"] = "mismatch"
            if name == DIRECTORY_MUTATIONS:
                retain_mutation_trees(result)
            if name == m3_stream_oracle.SUITE:
                m3_stream_oracle.finish_collection(result, m3_stream_oracle.cases(), args.target)
            if (name == PATH_URL and args.target == m3_path_url_cli.WINDOWS_TARGET
                    and result["status"] in ("pass", "mismatch")):
                executable = result["oracle"]["executable"]["path"]
                try:
                    m3_path_url_cli.collect_windows(result, report.with_name(report.stem + "-windows"),
                                                    [executable, *result["flags"]], command[:-1])
                except m3_path_url_cli.WindowsBackendUnavailable as error:
                    unavailable = {"status": "not_run", "reason": str(error)}
                    result.update(path_url_windows=unavailable, windows_unc_cases=unavailable)
                    if current_ci or probe:
                        result["status"] = "mismatch"
            if (name == m3_sync_files.SUITE and args.target == m3_sync_files.WINDOWS_TARGET
                    and result["status"] in ("pass", "mismatch")):
                executable = result["oracle"]["executable"]["path"]
                m3_sync_files.collect_windows(result, report.with_name(report.stem + "-windows"), ROOT,
                                              [executable, *result["flags"]], command[:-1])
            if name == DIRECTORY_METADATA and result["status"] in ("pass", "mismatch"):
                executable = result["oracle"]["executable"]["path"]
                m3_directory_os.collect(result, report.with_name(report.stem + "-directory-os"),
                                        [executable, *result["flags"]], command[:-1], args.target,
                                        timeout, args.max_output_bytes)
            if name == MODULE_FORMAT and result["status"] in ("pass", "mismatch"):
                executable = result["oracle"]["executable"]["path"]
                m3_module_format_cli.collect(result, report.with_name(report.stem + "-module-format-cli"),
                                             [executable, *result["flags"]], command[:-1], args.target,
                                             timeout, args.max_output_bytes)
            if name == PACKAGE_RESOLUTION and result["status"] in ("pass", "mismatch"):
                executable = result["oracle"]["executable"]["path"]
                m3_package_cli.collect(result, report.with_name(report.stem + "-package-cli"),
                                       [executable, *result["flags"]], command[:-1], timeout, args.max_output_bytes)
            if name in m3_exit_finish.NATIVE_SUITES:
                comparison_logs = Originals([])
                for case, row in zip(cases, result["cases"], strict=True):
                    if row["status"] in ("match", "mismatch"):
                        row.update(m3_exit_finish.comparison(case, row["oracle"], row["product"], args.target,
                                                             comparison_logs.file))
                if result["status"] in ("pass", "mismatch"):
                    states = {row["status"] for row in result["cases"]}
                    result["status"] = next((state for state in ("run_failed", "mismatch", "not_run") if state in states),
                                            "pass")
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
            result.update(status="run_failed", error=str(error))
        result["finished_at"] = node_oracle.now()
        write_json(report, result)
        executions[name] = identity(report)
        statuses[name] = result["status"]
        print(args.target, name, result["status"], flush=True)
    write_json(output_dir / "index.json", {"target": args.target, "host": host,
               "handoff": identity(args.handoff), "cli": identity(args.cli),
               "loader": loader, "loader_manifest": loader_manifest, "acquisition": acquisition, "suites": executions,
               "suite_statuses": statuses, **index_inputs})
    return int(any(status != "pass" for status in statuses.values()))


class Originals:
    def __init__(self, maps, *, product_checkout=None):
        self.frozen_product_checkout = product_checkout is not None
        self.product_checkout = product_checkout if self.frozen_product_checkout else ROOT
        self.maps = []
        for mapping in maps:
            source, separator, destination = mapping.partition("=")
            require(separator and source and destination, "Path maps must be FROM=TO")
            self.maps.append((source.replace("\\", "/").rstrip("/"), destination.rstrip("/\\")))
        self.maps.sort(key=lambda pair: len(pair[0]), reverse=True)
        self.cache = {}
        self.archive_members = {}

    def path(self, original):
        normalized = original.replace("\\", "/")
        for source, destination in self.maps:
            if normalized == source or normalized.startswith(source + "/"):
                return Path(destination + normalized[len(source):]).resolve(strict=True)
        return Path(original).resolve(strict=True)

    def file(self, record):
        path = self.path(record["path"])
        key = str(path)
        if key not in self.cache:
            self.cache[key] = identity(path)
        require(same(self.cache[key], record), f"Original digest or length changed: {path}")
        return path

    def read(self, record):
        return read(self.file(record))

    def oracle_executable(self, archive_record, executable, locked):
        archive = self.file(archive_record)
        self.file(executable)
        filename = locked["archive"]
        prefix = filename.removesuffix(".tar.xz").removesuffix(".zip")
        member = f"{prefix}/{locked['binary']}"
        key = str(archive), member
        if key not in self.archive_members:
            digest = hashlib.sha256()
            size = 0
            if filename.endswith(".zip"):
                package = zipfile.ZipFile(archive)
                open_member = package.open
            else:
                package = tarfile.open(archive, "r:xz")
                open_member = package.extractfile
            with package, open_member(member) as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
                    size += len(block)
            self.archive_members[key] = {"sha256": digest.hexdigest(), "size_bytes": size}
        require(same(self.archive_members[key], executable), "Node executable differs from the locked archive member")


def check_command(originals, command, *, passed):
    for stream in ("stdout", "stderr"):
        log = command["logs"][stream]
        require(command[stream + "_log"] == log["path"], f"{stream} raw path differs")
        originals.file(log)
    if command["stdin"]:
        originals.file(command["stdin"])
    group = (command.get("supervisor_cleanup") or {}).get("darwin_group")
    if group:
        for phase in ("before", "after"):
            for log in group[phase]["logs"].values():
                originals.file(log)
    if passed:
        require(command["timed_out"] is False and command["supervisor_reason"] is None
                and command["capture"]["truncated"] is False, "Execution timed out or required the supervisor")


def recorded_path(path):
    return PurePosixPath(str(path).replace("\\", "/"))


def distinct_file_ids(paths):
    stats = [path.stat() for path in paths]
    physical = {(info.st_dev, info.st_ino) for info in stats}
    require(len(physical) == len(stats), "Distinct observations reference the same physical case file")
    return physical


def same_actual_leaf(actual, expected):
    # WindowsPath equality folds case even in a case-sensitive directory.
    return actual == expected and actual.samefile(expected)


CASE_REPLAY_ERRORS = (AttributeError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError)
DARWIN_CLEANUP_LOG_LIMIT = 1 << 20  # Independent of a child command's stdio budget.


def owned_directory(originals, root, local, directory):
    for part in directory.relative_to(root).parts:
        root /= part
        local /= part
        info = local.lstat()
        require(stat.S_ISDIR(info.st_mode)
                and not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                and same_actual_leaf(originals.path(str(root)), local),
                f"Evidence directory was redirected: {root}")
    return local


def case_capture_paths(cwd, target):
    capture = cwd.with_name(cwd.name + "-capture")
    yield from (capture / name for name in module_format.STREAMS.values())
    if TARGETS[target][0] == "Darwin":
        for phase in ("before", "after"):
            for stream in ("stdout", "stderr"):
                yield capture / f"group-{phase}.{stream}.log"


def case_file_ids(originals, root, local, paths):
    """Find surviving regular originals from the fixed layout without reading a receipt."""
    for path in paths:
        try:
            parent = owned_directory(originals, root, local, path.parent)
            info = (parent / path.name).lstat()
        except (OSError, RuntimeError, ValueError):
            # The row preflight separately checks which originals must be present.
            continue
        if stat.S_ISREG(info.st_mode) and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            yield info.st_dev, info.st_ino


def case_file(originals, ref, expected, local, *, limit, single_link=False):
    """Check the claimed path and physical length before any content read."""
    require(recorded_path(ref["path"]) == expected, f"Unexpected original path: {ref['path']}")
    path, info = m3_checkpoint_c.bound_leaf(originals, ref["path"], expected)
    require(same_actual_leaf(path, local), f"Evidence file was redirected: {expected}")
    if single_link:
        require(info.st_nlink == 1, f"Original has multiple physical links: {expected}")
    require(m3_checkpoint_c.fingerprint(ref)["size_bytes"] == info.st_size <= limit,
            f"Original exceeds its byte limit or differs in length: {expected}")
    return path


def case_preflights(cases, inventory, check):
    prepared, errors, owners = {}, {}, {}
    for name in cases:
        for physical in inventory(name):
            owners.setdefault(physical, []).append(name)
    for names in owners.values():
        if len(names) > 1:
            for name in names:
                errors[name] = "Distinct observations alias the same physical case file"
    for name in cases:
        if name in errors:
            continue
        try:
            prepared[name] = check(name)
        except CASE_REPLAY_ERRORS as error:
            errors[name] = str(error)
    return prepared, errors


def preflight_complete_capture(command):
    capture = command["capture"]
    budget = command["max_output_bytes"]
    retained = capture["retained_budget_bytes"]
    reported = capture["observed_temporary_bytes"]
    sizes = {stream: command["logs"][stream]["size_bytes"] for stream in ("stdout", "stderr")}
    overshoot = capture["observed_overshoot_bytes"]
    require(type(budget) is int and type(retained) is int and retained == budget
            and isinstance(reported, dict) and reported.keys() == sizes.keys()
            and all(type(size) is int and size >= 0 for size in reported.values())
            and reported == sizes and sum(reported.values()) <= budget
            and type(overshoot) is int and overshoot == 0 and capture["truncated"] is False,
            "Completed capture counters differ from the retained stdout, stderr or budget")


def preflight_regular_capture(originals, directory, local, cwd, command, target, limit, *, complete=True):
    capture = cwd.with_name(cwd.name + "-capture")
    physical_capture = owned_directory(originals, directory, local, capture)
    require(set(command["logs"]) == {"stdout", "stderr"}, "Expected exactly stdout and stderr captures")
    paths = [case_file(originals, command["stdin"], capture / "stdin.bin", physical_capture / "stdin.bin",
                       limit=0, single_link=True)]
    for stream, ref in command["logs"].items():
        filename = stream + ".log"
        require(command[stream + "_log"] == ref["path"], "Raw capture path differs")
        paths.append(case_file(originals, ref, capture / filename, physical_capture / filename,
                               limit=limit, single_link=True))
    preflight_case_cleanup(originals, command, target, capture, physical_capture, complete=complete, single_link=True)
    return paths


def preflight_successful_capture(command):
    if (command["exit_code"] == 0 and command["timed_out"] is False
            and command["supervisor_reason"] is None and command["capture"]["truncated"] is False):
        preflight_complete_capture(command)


def preflight_case_cleanup(originals, command, target, capture, local, *, complete=True, single_link=False):
    group = (command.get("supervisor_cleanup") or {}).get("darwin_group")
    if TARGETS[target][0] != "Darwin":
        require(group is None, "Unexpected Darwin cleanup observations on " + target)
    elif group is None:
        require(not complete, "Darwin process-group cleanup requires before and after observations")
    else:
        require(set(group) == {"runner_pid", "before", "after"}, "Unexpected Darwin cleanup observations")
        for phase in ("before", "after"):
            logs = group[phase]["logs"]
            require(logs.keys() == {"stdout", "stderr"}, "Darwin observation requires exactly stdout and stderr")
            for stream, ref in logs.items():
                name = f"group-{phase}.{stream}.log"
                case_file(originals, ref, capture / name, local / name,
                          limit=DARWIN_CLEANUP_LOG_LIMIT, single_link=single_link)


def preflight_native_c_cleanup(originals, command, target, capture, local_capture, streams, case_names):
    """Bind Darwin cleanup logs and their physical identities before any capture read."""
    cleanup = command["supervisor_cleanup"]
    if TARGETS[target][0] != "Darwin":
        require("darwin_group" not in cleanup, "Unexpected Darwin cleanup observations on " + target)
        return set()
    group = cleanup.get("darwin_group")
    require(isinstance(group, dict), "Darwin process-group cleanup requires before and after observations")
    samples = {}
    for phase in ("before", "after"):
        logs = group[phase]["logs"]
        require(isinstance(logs, dict) and logs.keys() == {"stdout", "stderr"},
                "Darwin process-group observation requires exactly stdout and stderr")
        for stream in ("stdout", "stderr"):
            name = f"group-{phase}.{stream}.log"
            ref = logs[stream]
            expected = capture / name
            require(recorded_path(ref["path"]) == expected, "Darwin process-group raw capture path differs")
            path, info = m3_checkpoint_c.bound_leaf(originals, ref["path"], expected)
            require(same_actual_leaf(path, local_capture / name), "Darwin process-group raw capture was redirected")
            require(m3_checkpoint_c.fingerprint(ref)["size_bytes"] == info.st_size,
                    "Darwin process-group raw capture byte length differs")
            samples[name] = (info.st_dev, info.st_ino)
    sample_ids = set(samples.values())
    physical = distinct_file_ids(streams)
    require(len(sample_ids) == len(samples) and physical.isdisjoint(sample_ids),
            "Distinct observations reference the same physical case file")
    physical.update(sample_ids)
    for case_name in case_names:
        other = local_capture.with_name(case_name + "-capture")
        if other == local_capture:
            continue
        for name in (*module_format.STREAMS.values(), *samples):
            try:
                info = (other / name).lstat()
            except (FileNotFoundError, NotADirectoryError):
                continue
            require((info.st_dev, info.st_ino) not in physical, "Darwin raw capture aliases another case")
    return sample_ids


def verify_suite_capture_uniqueness(originals, commands):
    captures = []
    for command in commands:
        stdin = (command.get("stdin") or {}).get("path")
        logs = command.get("logs", {})
        streams = [command.get(name + "_log") or logs.get(name, {}).get("path") for name in ("stdout", "stderr")]
        group = (command.get("supervisor_cleanup") or {}).get("darwin_group", {})
        samples = [record["path"] for phase in ("before", "after")
                   for record in group.get(phase, {}).get("logs", {}).values()]
        for path in (stdin, *streams, *samples):
            if path:
                try:
                    captures.append(originals.path(path))
                except FileNotFoundError:
                    # The case-level replay diagnoses absent originals itself.
                    continue
    distinct_file_ids(captures)


def verify_capture_paths(originals, command, cwd):
    cwd = recorded_path(cwd)
    require(recorded_path(command["cwd"]) == cwd, "Actual working directory differs from the fixture directory")
    capture = cwd.with_name(cwd.name + "-capture")
    actual_cwd = originals.path(str(cwd))
    actual_capture = actual_cwd.with_name(actual_cwd.name + "-capture")
    require(same_actual_leaf(originals.path(str(capture)), actual_capture), "Capture directory is outside the actual case directory")
    stdin = command["stdin"]
    children = []
    for name, path in (("stdin.bin", stdin["path"]), ("stdout.log", command["stdout_log"]),
                       ("stderr.log", command["stderr_log"])):
        resolved = originals.path(path)
        require(recorded_path(path) == capture / name and same_actual_leaf(resolved, actual_capture / name),
                "Wrong " + name.split('.')[0] + " capture identity")
        children.append(resolved)
    distinct_file_ids(children)
    return stdin


def check_invocation(originals, command, case, target, cwd):
    stdin = verify_capture_paths(originals, command, cwd)
    check_stdio_cleanup(originals, command, case, target, cwd, stdin)


def check_parent_regular_stdio(command):
    descriptors = command.get("parent_fstat_regular")
    require(isinstance(descriptors, list) and len(descriptors) == 3 and all(value is True for value in descriptors),
            "Three measured regular stdio files are required")


def check_stdio_cleanup(originals, command, case, target, cwd, stdin, *, capture_dir=None):
    expected = bytes(case.get("stdin_bytes", []))
    require(originals.file(stdin).read_bytes() == expected, "Actual stdin bytes differ from the fixture")
    profile = case.get("stdio", "pipes")
    pipes = {
        "pipes": ("pipe", "pipe"), "fed-pipe": ("pipe", "pipe"), "slow-pipes": ("slow pipe", "pipe"),
        "regular-files": ("regular file", "regular file"),
        "broken-output-pipe": ("pipe with reader closed before start", "regular file"),
        **dict.fromkeys(node_oracle.SDK_PIPE_INPUT, ("pipe", "pipe")),
    }
    stdout, stderr = pipes[profile]
    input_kind = "prefilled pipe" if profile == "fed-pipe" else "regular file" if expected else "empty regular file"
    if profile in node_oracle.SDK_PIPE_INPUT:
        system = TARGETS[target][0]
        input_kind = node_oracle.sdk_pipe_description(profile, system)
        observed = command["parent_input_pipe"]
        held = profile == "sdk-held-pipe"
        mode = "overlapped_read_handle" if system == "Windows" else "nonblocking_read_fd"
        require(set(observed) == {mode, "writer_open_at_leader_exit"}
                and (not held or not expected) and observed[mode] is True
                and observed["writer_open_at_leader_exit"] is held,
                "Expected a supported SDK stdin pipe and a measured writer state through leader exit")
        limit = command["timeout_seconds"]
        # The exit poll can be late. A live observation past the watchdog deadline is a failure.
        require(type(limit) in (int, float) and 0 < limit < math.inf and observed_leader_running_time(command) <= limit,
                "SDK stdin pipe leader did not complete within bounded supervision")
    require(command["stdio"] == {"stdin": input_kind, "stdout": stdout, "stderr": stderr},
            "Actual stdio profile differs from the fixture")
    if profile == "regular-files":
        check_parent_regular_stdio(command)
    cleanup = command["supervisor_cleanup"]
    retained = cleanup["retained_processes_before_cleanup"]
    require(cleanup["complete"] is True and type(retained) is int and retained == 0,
            "Complete supervisor cleanup without retained processes is required")
    if target == "win-x64":
        require(cleanup["scope"] == "owned non-breakaway Job" and cleanup["leader_pid"] == command["pid"]
                and cleanup["created_suspended"] is True and cleanup["assigned_before_resume"] is True
                and cleanup["terminate_owned_job"] is True and cleanup["live_job_members_before_cleanup"] == []
                and type(cleanup["active_processes"]) is int and cleanup["active_processes"] == 0,
                "Complete Windows Job cleanup is required")
    elif TARGETS[target][0] == "Darwin":
        group = cleanup.get("darwin_group")
        require(group and cleanup["scope"] == "owned POSIX process group"
                and cleanup["group_sigkill_sent"] is False and cleanup["group_signal_errno"] is None
                and cleanup["escaped_sessions_claimed"] is False and cleanup["descendants_reaped_by_runner"] is False
                and type(group["runner_pid"]) is int and group["runner_pid"] > 0
                and type(command["pid"]) is int and command["pid"] > 0
                and type(cleanup["live_group_members_after"]) is int and cleanup["live_group_members_after"] == 0,
                "Complete Darwin process-group cleanup with raw observations is required")
        cwd_path = recorded_path(cwd)
        capture = capture_dir if capture_dir is not None else cwd_path.with_name(cwd_path.name + "-capture")
        for phase in ("before", "after"):
            observation = group[phase]
            require(type(observation["exit_code"]) is int and observation["exit_code"] == 0
                    and observation["argv"] == list(node_oracle.DARWIN_PS),
                    "Darwin process-group observation failed")
            data = {}
            for stream in ("stdout", "stderr"):
                original = observation["logs"][stream]
                name = f"group-{phase}.{stream}.log"
                path = originals.file(original)
                require(recorded_path(original["path"]) == capture / name and
                        same_actual_leaf(path, originals.path(str(capture)) / name),
                        "Darwin process-group raw capture path differs")
                data[stream] = path.read_bytes()
            require(not data["stderr"] and node_oracle.darwin_group_state(
                data["stdout"], command["pid"], group["runner_pid"]) == (True, 0),
                "Darwin process-group raw observation did not establish retirement")
    else:
        require(cleanup["scope"] == "owned POSIX process group" and cleanup["group_sigkill_sent"] is True
                and cleanup["escaped_sessions_claimed"] is False and cleanup["descendants_reaped_by_runner"] is False
                and type(cleanup["live_group_members_after"]) is int and cleanup["live_group_members_after"] == 0,
                "Complete POSIX process-group cleanup is required")


def verify_case_files(originals, side, fixture_directory, cwd):
    cwd = recorded_path(cwd)
    local = originals.path(str(cwd))
    fixture_directory = recorded_path(fixture_directory)

    def observed(record, relative):
        destination = cwd / relative
        if record == {"exists": False}:
            require(not (local / relative).is_file(), "Case file declared absent is present: " + relative)
        else:
            require(recorded_path(record["path"]) == destination and
                    same_actual_leaf(originals.file(record), local / relative),
                    "Case observation differs from its declared path: " + relative)

    for relative, item in side["inputs"].items():
        source_path = fixture_directory / relative
        require(recorded_path(item["source"]["path"]) == source_path and
                same(item["before"], item["source"]), "Companion source differs from the declared path: " + relative)
        originals.file(item["source"])
        # The original copy can have changed or been removed during this case.
        require(recorded_path(item["before"]["path"]) == cwd / relative,
                "Companion copy differs from its declared path: " + relative)
        observed(item["after"], relative)
    for relative, item in side["files"].items():
        observed(item, relative)


def verify_distinct_case_files(originals, left, right):
    roots = [originals.path(side["command"]["cwd"]) for side in (left, right)]
    require(not roots[0].samefile(roots[1]), "Oracle and product case directories must be distinct")
    def file_ids(side):
        command = side["command"]
        files = side["files"]
        # A declared output can report the final state of a copied companion.
        companions = [item["after"] for name, item in side["inputs"].items() if name not in files]
        records = [command["stdin"], *command["logs"].values(), side["fixture"], *files.values(), *companions]
        return distinct_file_ids(originals.path(item["path"]) for item in records if item.get("exists") is not False)

    require(file_ids(left).isdisjoint(file_ids(right)), "Oracle and product reference the same physical case file")


def verify_profile_probe(originals, oracle, lock, target, cwd):
    # Fixed by configured_oracle() in the reviewed, byte-bound node_oracle.py.
    expression = ('JSON.stringify({version:process.version,moduleSync:process.features.require_module,'
                  "condition:require('qaplet-oracle-profile').default,platform:process.platform,arch:process.arch})")
    probe = oracle["probe"]
    require(probe["argv"] == [oracle["executable"]["path"], *lock["flags"], "-p", expression], "Wrong Oracle profile argv")
    cwd = recorded_path(cwd)
    package = cwd / "node_modules/qaplet-oracle-profile"
    newline = "\r\n" if target == "win-x64" else "\n"
    files = {"addons.cjs": "module.exports = 'node-addons';" + newline,
             "fallback.cjs": "module.exports = 'fallback';" + newline,
             "sync.mjs": "export default 'module-sync';" + newline,
             "package.json": json.dumps({"name": "qaplet-oracle-profile", "exports": {
                 "node-addons": "./addons.cjs", "module-sync": "./sync.mjs", "default": "./fallback.cjs"}})}
    inputs = {recorded_path(item["path"]): item for item in oracle["profile_inputs"]}
    require(len(inputs) == len(oracle["profile_inputs"]) and set(inputs) == {package / name for name in files},
            "Wrong Oracle profile input inventory")
    expected_directory = originals.path(str(cwd)) / 'node_modules' / 'qaplet-oracle-profile'
    require(same_actual_leaf(originals.path(str(package)), expected_directory), "Oracle package is outside the actual probe directory")
    require({path.name for path in expected_directory.iterdir()} == set(files),
            "Unexpected files in the Oracle profile package")
    for name, expected in files.items():
        actual = originals.file(inputs[package / name])
        require(same_actual_leaf(actual, expected_directory / name), "Oracle profile input is outside the actual probe directory: " + name)
        require(actual.read_bytes() == expected.encode(),
                "Wrong Oracle profile input bytes: " + name)
    check_invocation(originals, probe, {"stdio": "regular-files"}, target, cwd)
    check_command(originals, probe, passed=True)
    require(type(probe["exit_code"]) is int and probe["exit_code"] == 0
            and probe["logs"]["stderr"]["size_bytes"] == 0, "Oracle runtime profile replay failed")
    os_name, arch = target.split("-")
    expected = {"version": lock["version"], "moduleSync": True, "condition": "module-sync",
                "platform": "win32" if os_name == "win" else os_name, "arch": arch}
    runtime = originals.read(probe["logs"]["stdout"])
    require(all(result == expected and result["moduleSync"] is True for result in (runtime, oracle["runtime"])),
            "Oracle runtime profile replay failed")


def verify_case_fixture(originals, fixture, cwd, name):
    cwd = recorded_path(cwd)
    require(recorded_path(fixture["path"]) == cwd / name and
            same_actual_leaf(originals.file(fixture), originals.path(str(cwd)) / name),
            "Fixture is outside its actual case directory")


def verify_arguments(side, case, launcher, suffix):
    argv = side["command"]["argv"]
    require(launcher == argv[:len(launcher)], "Launcher/flags differ from selected route")
    require(argv[len(launcher):] == [side["fixture"]["path"], *suffix, *case.get("arguments", [])],
            "Actual command did not select the declared fixture and arguments")


def raw_side(originals, side, case, expected, original_fixture, launcher, suffix, target, cwd):
    require(side["status"] == "executed", "Both public fixtures must actually execute")
    command = side["command"]
    check_invocation(originals, command, case, target, cwd)
    check_command(originals, command, passed=True)
    require(side["pid"] == command["pid"] and type(side["pid"]) is int and side["pid"] > 0,
            "Missing measured fixture process")
    verify_arguments(side, case, launcher, suffix)
    require(side["fixture"]["path"] == side["fixture_after"]["path"], "Fixture path changed during execution")
    require(same(side["fixture"], expected) and same(side["fixture_after"], expected),
            "Executed fixture differs from the catalog")
    verify_case_fixture(originals, side["fixture"], cwd, recorded_path(expected["path"]).name)
    require(set(side["inputs"]) == set(case.get("inputs", [])), "Companion input catalog differs")
    require(set(side["files"]) == set(case.get("files", [])), "Side-effect file catalog differs")
    fixture_directory = Path(expected["path"]).parent
    for relative, item in side["inputs"].items():
        require(same(item["source"], identity(fixture_directory / relative)), "Companion bytes differ from the fixed input")
    verify_case_files(originals, side, recorded_path(original_fixture["path"]).parent, cwd)
    output = deepcopy(side)
    for stream in ("stdout", "stderr"):
        output["command"][stream + "_log"] = str(originals.file(command["logs"][stream]))
    return output


def verify_signed_acquisition(originals, acquisition_ref, receipt, lock, target, historical):
    acquisition = originals.read(acquisition_ref)
    signature = acquisition["signature"]
    require((acquisition["schema"], acquisition["action"], acquisition["status"], acquisition["version"])
            == ("qaplet.node-oracle.v1", "acquire", "pass", lock["version"])
            and same(acquisition["lock"], receipt["lock"])
            and signature["obtained"] is True and signature["verification"] == "verified"
            and signature == receipt["acquisition"]["signature"], "Signed Oracle acquisition required")
    require(signature["signing_fingerprints"]
            and set(signature["signing_fingerprints"]) <= set(lock["signature_primary_fingerprints"]),
            "Oracle acquisition used an unpinned signing identity")
    require(acquisition["checksums"]["source"] == lock["checksums_source"]
            and signature["source"] == lock["source"] + "SHASUMS256.txt.sig",
            "Oracle acquisition used different checksum/signature sources")
    sums = originals.file(acquisition["checksums"])
    originals.file(signature["original"])
    archive = acquisition["targets"][target]
    entry = lock["targets"][target]
    require(archive["status"] == "verified" and archive["sha256"] == entry["sha256"]
            and archive["source"] == lock["source"] + entry["archive"]
            and node_oracle.checksum_records(sums).get(entry["archive"]) == entry["sha256"],
            "Signed acquisition does not bind the selected target archive")
    if not historical:
        command = signature["command"]
        require(command["exit_code"] == 0 and command["timed_out"] is False, "Oracle signature check did not complete")
        keyring = signature["keyring"]
        originals.file(keyring)
        require(command["argv"] == ["gpgv", "--status-fd=1", "--keyring", keyring["path"],
                                       signature["original"]["path"], acquisition["checksums"]["path"]],
                "Oracle signature command differs from the selected originals")
        actual = {}
        for stream, log in command["logs"].items():
            require(command[stream + "_log"] == log["path"], "Oracle signature log path differs")
            actual[stream] = originals.file(log)
        distinct_file_ids(actual.values())
        require(set(actual) == {"stdout", "stderr"} and
                node_oracle.signing_fingerprints(actual["stdout"].read_text(encoding="utf-8"))
                == signature["signing_fingerprints"], "Oracle signature status differs from the raw output")
    return archive


def replay_child_suite(originals, report_record, receipt, target, handoff, index, supplier):
    path_kind = PureWindowsPath if target == "win-x64" else PurePosixPath
    report = path_kind(report_record["path"])
    suite = report.with_name(report.stem + "-suite.json")
    local_report = originals.file(report_record)
    local_suite = local_report.with_name(suite.name)
    require(receipt["suite"]["path"] == str(suite) and
            same_actual_leaf(originals.file(receipt["suite"]), local_suite), "Wrong resolved child-process suite")

    child = index["child"]
    loader = index["loader"]
    native = verify_child(originals, child, index["cli"], target, handoff, supplier)
    context, missing = child_context_paths(report, target)
    local_context, local_missing = child_context_paths(local_report, target)
    context_child = index["context_child"]
    require(context_child["path"] == str(context) and same(context_child, loader or child)
            and same_actual_leaf(originals.file(context_child), local_context),
            "Unicode PATH fixture differs from the selected executable")
    distinct_file_ids([local_context, originals.file(loader) if loader else native])
    require({entry.name for entry in local_missing.parent.iterdir()} == {local_context.parent.parent.name},
            "Deliberately missing child executable is not absent from its fixture directory")

    fixture_directory = path_kind(receipt["supervisor_inputs"][0]["path"]).parent.parent / Path(CHILD_PROCESS).parent.as_posix()
    expected = child_suite(target, fixture_directory, child["path"], loader["path"] if loader else None, context, missing)
    require(originals.read(receipt["suite"]) == expected, "Resolved child-process cases differ from the checked-in catalog")
    return expected["cases"]


def replay_current_process_suite(originals, report_record, receipt, target):
    path_kind = PureWindowsPath if target == "win-x64" else PurePosixPath
    report = path_kind(report_record["path"])
    suite = report.with_name(report.stem + "-current-ci.json")
    local_suite = originals.file(report_record).with_name(suite.name)
    require(receipt["suite"]["path"] == str(suite) and
            same_actual_leaf(originals.file(receipt["suite"]), local_suite), "Wrong current CI process suite")

    cases = current_process_cases()
    checkout = path_kind(receipt["supervisor_inputs"][0]["path"]).parent.parent
    fixture_directory = checkout / Path(PROCESS).parent.as_posix()
    require(originals.read(receipt["suite"]) == current_process_suite(cases, fixture_directory),
            "Current CI process suite differs from the checked-in cases")
    return cases


def replay_exit_finish_suite(originals, report_record, receipt, target, frozen_files, suite_name):
    path_kind = PureWindowsPath if target == "win-x64" else PurePosixPath
    report = path_kind(report_record["path"])
    suite = report.with_name(report.stem + "-resolved.json")
    local_suite = originals.file(report_record).with_name(suite.name)
    require(receipt["suite"]["path"] == str(suite) and
            same_actual_leaf(originals.file(receipt["suite"]), local_suite), "Wrong resolved exit/finish suite")
    checkout = path_kind(receipt["supervisor_inputs"][0]["path"]).parent.parent
    template = read(ROOT / suite_name)
    includes_unsettled = any(row["id"] == m3_exit_finish.UNSETTLED_CASE for row in receipt["cases"])
    require(not includes_unsettled or suite_name == m3_exit_finish.SUITE, "Wrong custom unsettled suite")
    cases = m3_exit_finish.native_cases(template, target, include_unsettled=includes_unsettled)
    expected = m3_exit_finish.resolved_suite(cases, checkout)
    require(originals.read(receipt["suite"]) == expected, "Exit/finish suite differs from the fixed native cases")
    sources = set(m3_exit_finish.DRIVERS)
    for case in cases:
        fixture = PurePosixPath(m3_exit_finish.FIXTURE_ROOT) / case["fixture"]
        sources.add(fixture.as_posix())
        sources.update((fixture.parent / name).as_posix() for name in case.get("inputs", []))
    if includes_unsettled:
        sources.add(MATRIX.relative_to(ROOT).as_posix())
    for source in sources:
        frozen = frozen_files.get(source)
        require(frozen and same(identity(ROOT / source), frozen),
                "Exit/finish input differs from the supplied SDK recipe: " + source)
        originals.file({**frozen, "path": str(checkout / source)})
    fixtures = {case["id"]: case["fixture"] for case in expected["cases"]}
    require(all(row["fixture"]["path"] == fixtures[row["id"]] for row in receipt["cases"]),
            "Exit/finish differential used a different fixture path")
    return cases


def verify_pre_readline_pipe_driver(originals, handoff, supplier, source, frozen_files):
    expected_recipe = PRE_READLINE_PIPE_RECIPES.get(handoff["source"])
    if (handoff.get("schema") != CI_SUPPLY or expected_recipe is None or expected_recipe != handoff["recipe"]
            or not same(source, PRE_READLINE_PIPE_DRIVER)):
        return False
    recipe = supplier["sdk_recipe"]
    contents = {key: value for key, value in recipe.items()
                if key not in ("git_commit", "working_tree_dirty", "sha256")}
    require(recipe["git_commit"] == handoff["source"] and recipe["working_tree_dirty"] is False
            and recipe["sha256"] == digest(contents) == expected_recipe
            and same(frozen_files["scripts/node_oracle.py"], source), "Pre-Readline Oracle driver recipe differs")
    path = recorded_path(source["path"])
    expected = path.parent.parent / "scripts/node_oracle.py"
    m3_checkpoint_c.selected_file(originals, source, expected)
    return True


def oracle_suite(originals, report_record, suite_name, target, handoff_ref, handoff, index, selected_acquisition,
                 *, historical_current_ci=False):
    receipt = originals.read(report_record)
    require((receipt["schema"], receipt["action"], receipt["scope"], receipt["target"])
            == ("qaplet.node-oracle.v1", "run", "public-cli-differential", target),
            "Public native differential receipt required")
    native_host(receipt["host"], target)
    require(receipt["host"] == index["host"], "Oracle and product suite host differs from selected host")
    require(same(receipt["product_inputs"], handoff_ref), "Differential ran against a different supply")
    originals.file(receipt["product_inputs"])
    suite = ROOT / suite_name
    is_child = suite_name == CHILD_PROCESS
    lock_path = node_oracle.LOCK
    require(same(receipt["lock"], identity(lock_path)), "Oracle lock differs from the catalog")
    if "oracle" in handoff:
        require(same(receipt["lock"], handoff["oracle"]["lock"]), "Oracle lock differs from the supply")
    originals.file(receipt["lock"])
    lock = read(lock_path)
    require(receipt["flags"] == lock["flags"] and receipt["profile"] == lock["profile"], "Wrong Oracle profile")
    acquisition_ref = receipt["acquisition"]["report"]
    require(same(acquisition_ref, selected_acquisition), "Wrong signature acquiring receipt")
    supervisors = ["node_oracle.py"]
    if target == "win-x64":
        supervisors += ["oracle_windows_process.py", "svc_job_windows.py"]
    require(len(receipt["supervisor_inputs"]) == len(supervisors), "Exact supervisor inputs required")
    historical = (target in ("linux-x64", "win-x64") and
                  HISTORICAL_ORACLE_HANDOFFS.get(handoff_ref["sha256"]) == handoff["source"] and
                  receipt["supervisor_inputs"][0]["sha256"] == HISTORICAL_ORACLE_DRIVER_SHA)
    supplier = originals.read(handoff["supplier"])
    frozen_files = {item["path"]: item for item in supplier["sdk_recipe"]["files"]}
    for source, filename in zip(receipt["supervisor_inputs"], supervisors):
        if filename == "node_oracle.py" and (historical or
                verify_pre_readline_pipe_driver(originals, handoff, supplier, source, frozen_files)):
            originals.file(source)
            continue
        require(same(source, identity(originals.product_checkout / "scripts" / filename)),
                "Supervisor differs from the frozen product source")
        originals.file(source)
    if not historical:
        require(same(frozen_files["scripts/node_oracle.py"], receipt["supervisor_inputs"][0]),
                "Oracle supervisor differs from the supplied SDK recipe")
    sync_files = suite_name == m3_sync_files.SUITE
    darwin_sync = sync_files and TARGETS[target][0] == "Darwin"
    report_path = recorded_path(report_record["path"])
    derived_fixtures = {}
    if is_child:
        require(receipt["product_inputs"]["path"] == index["handoff"]["path"] and
                receipt["product_pagesize_claim"] == "none; Oracle host facts do not establish product 64K coverage",
                "Child-process differential used a different product scope or supply")
        declared_cases = replay_child_suite(originals, report_record, receipt, target, handoff, index, supplier)
    elif suite_name == PROCESS and index.get("scope") in (CURRENT_CI_SCOPE, PLATFORM_SCOPE):
        require(not historical, "Current CI process suite requires the current supervisor")
        declared_cases = replay_current_process_suite(originals, report_record, receipt, target)
    elif suite_name in m3_exit_finish.NATIVE_SUITES:
        require(not historical, "Exit/finish suite requires the current supervisor")
        declared_cases = replay_exit_finish_suite(originals, report_record, receipt, target, frozen_files, suite_name)
        if suite_name == m3_exit_finish.SUITE and "unsettled_acceptance_policy" in index:
            source = m3_exit_finish.UNSETTLED_POLICY
            policy = index["unsettled_acceptance_policy"]
            checkout = recorded_path(receipt["supervisor_inputs"][0]["path"]).parent.parent
            frozen = identity(originals.product_checkout / source)
            require(recorded_path(policy["path"]) == checkout / source
                    and same(policy, frozen) and same(policy, identity(ROOT / source)),
                    "Custom unsettled acceptance policy differs from the frozen source")
            originals.file(policy)
    elif suite_name == m3_stream_oracle.SUITE:
        require(not historical, "Stream contracts require the current supervisor")
        checkout = recorded_path(receipt["supervisor_inputs"][0]["path"]).parent.parent
        declared_cases = m3_stream_oracle.replay_suite(
            originals, receipt, recorded_path(report_record["path"]), checkout, frozen_files, MATRIX, target)
    else:
        historical_suite = HISTORICAL_ORACLE_SUITES.get(suite_name) if historical else None
        expected_suite = historical_suite or identity(suite)
        if not historical and suite_name == UTIL_CONSOLE:
            require(same(frozen_files[suite_name], expected_suite), "Console suite differs from the supplied SDK recipe")
        if suite_name == CHECKPOINTS_ORACLE:
            frozen_suite = frozen_files[suite_name]
            original_suite = historical_current_ci and same(frozen_suite, m3_checkpoint_cli.ORIGINAL_SUITE)
            require(original_suite or same(frozen_suite, expected_suite),
                    "Checkpoint suite differs from the supplied SDK recipe")
            expected_suite = frozen_suite
            if not original_suite:
                driver = receipt["checkpoint_driver"]
                checkout = recorded_path(receipt["supervisor_inputs"][0]["path"]).parent.parent
                require(recorded_path(driver["path"]) == checkout / m3_checkpoint_cli.DRIVER
                        and same(driver, identity(ROOT / m3_checkpoint_cli.DRIVER))
                        and same(driver, frozen_files[m3_checkpoint_cli.DRIVER]),
                        "Checkpoint CLI driver differs from the supplied SDK recipe")
                originals.file(driver)
                require(receipt["checkpoint_environment"] == m3_checkpoint_cli.ENVIRONMENT
                        and receipt["removed_oracle_environment_keys"] == list(m3_checkpoint_cli.SENTINELS),
                        "Checkpoint CLI environment differs from the fixed sentinel inputs")
        if darwin_sync:
            template = read(suite)
            declared_cases = template["cases"]
        else:
            require(same(receipt["suite"], expected_suite), "Oracle suite differs from checked-in catalog")
            declared_cases = originals.read(receipt["suite"])["cases"]
        if sync_files:
            require(not historical and same(identity(MATRIX), frozen_files["compat/matrix.json"]),
                    "Synchronous filesystem capability catalog differs from the supplied SDK recipe")
            checkout = recorded_path(receipt["supervisor_inputs"][0]["path"]).parent.parent
            if not darwin_sync:
                require(recorded_path(receipt["suite"]["path"]) == checkout / suite_name,
                        "Synchronous filesystem suite used a different checkout")
            for case in declared_cases:
                fixture = (suite.parent / case["fixture"]).resolve()
                relative = fixture.relative_to(ROOT).as_posix()
                require(same(identity(fixture), frozen_files[relative]),
                        "Synchronous filesystem fixture differs from the sealed SDK recipe: " + relative)
            if darwin_sync:
                archived_darwin_sync = (index.get("scope") in (CURRENT_CI_SCOPE, PLATFORM_SCOPE)
                                        and handoff.get("source") == ROUND_38_CI_SOURCE
                                        and handoff.get("recipe") == ROUND_28_CI_RECIPE)
                if archived_darwin_sync:
                    verify_archived_ci_supplier(originals, handoff, ROUND_28_CI_RECIPE)
                derived_fixtures = m3_sync_files.replay_darwin_suite(
                    originals, receipt, ROOT, checkout, report_path, template, archived=archived_darwin_sync)
        binding = RECIPE_BOUND_FIXTURE_SUITES.get(suite_name)
        if binding:
            sources = {suite}
            if suite_name in (PACKAGE_RESOLUTION, PATH_URL, PERFORMANCE, DIRECTORY_METADATA, DIRECTORY_MUTATIONS,
                              TIMERS, ROOT_WAIT, EXCEPTION_EVENTS):
                sources.add(MATRIX)
            for case in declared_cases:
                fixture = (suite.parent / case["fixture"]).resolve()
                sources.add(fixture)
                sources.update(fixture.parent / name for name in case.get("inputs", []))
            for source in sorted(sources):
                relative = source.relative_to(ROOT).as_posix()
                require(relative in frozen_files and same(identity(source), frozen_files[relative]),
                        f"{binding} input differs from the supplied SDK recipe: {relative}")
        if any(case.get("expected_difference") for case in declared_cases):
            require(suite_name in frozen_files and same(receipt["suite"], frozen_files[suite_name]),
                    "Expected-difference suite differs from the supplied SDK recipe")
            require(same(identity(MATRIX), frozen_files["compat/matrix.json"]),
                    "Expected-difference capability differs from the supplied SDK recipe")
    archive = verify_signed_acquisition(originals, acquisition_ref, receipt, lock, target, historical)
    oracle = receipt["oracle"]
    require(same(oracle["archive"], archive), "Wrong fixed Node archive")
    originals.oracle_executable(oracle["archive"], oracle["executable"], lock["targets"][target])
    raw = report_path.with_name(report_path.stem + "-raw")
    rows = receipt["cases"]
    if index.get("scope") in (CURRENT_CI_SCOPE, PLATFORM_SCOPE) and not historical_current_ci:
        # The workflow supplies the default budgets. Check them before supplements read their neighbors.
        timeout, output_limit = oracle_suite_schedule(suite_name, ORACLE_TIMEOUT, ORACLE_OUTPUT_LIMIT)
        for row in rows:
            for side in ("oracle", "product"):
                if "command" in row[side]:
                    command = row[side]["command"]
                    seconds, limit = command["timeout_seconds"], command["max_output_bytes"]
                    require(type(seconds) in (int, float) and seconds == timeout
                            and type(limit) is int and limit == output_limit,
                            f"Current CI Oracle command budgets differ from the scheduled invocation for {row['id']}/{side}")
    expected_cases = {case["id"]: case for case in declared_cases}
    errors, outcomes = {}, {}
    historical_builtin = historical or historical_current_ci
    strict_builtin = suite_name == m3_builtin_capabilities.SUITE and not historical_builtin
    if strict_builtin:
        observed = {row["id"]: row for row in rows}
        missing = m3_builtin_capabilities.MISSING
        require(len(observed) == len(rows) and observed.keys() <= expected_cases.keys()
                and set(expected_cases) - observed.keys() <= {missing},
                "Known unique builtin differential responses required")
        if missing not in observed:
            outcomes[missing] = {"status": "not_run"}
        else:
            try:
                row = observed[missing]
                frozen = frozen_files[m3_builtin_capabilities.MISSING_FIXTURE]
                checkout = recorded_path(receipt["supervisor_inputs"][0]["path"]).parent.parent
                m3_builtin_capabilities.preflight_missing(originals, row, expected_cases[missing], target,
                                                         raw, checkout, frozen)
            except CASE_REPLAY_ERRORS as error:
                errors[missing] = str(error)
    elif suite_name == m3_stream_oracle.SUITE:
        observed = {row["id"]: row for row in rows}
        require(len(observed) == len(rows) and observed.keys() <= expected_cases.keys(),
                "Known unique Stream suite responses required")
        errors = m3_stream_oracle.preflight_rows(originals, report_path, raw, target, oracle, observed, expected_cases)
        outcomes = {name: {"status": "not_run"} for name in expected_cases if name not in observed}
    else:
        require(sorted(row["id"] for row in rows) == sorted(expected_cases),
                "Complete unique differential suite responses required")
    if sync_files:
        local_raw = m3_sync_files.owned_directory(originals, raw, originals.path(str(report_path.parent)) / raw.name)
        m3_sync_files.preflight_profile(originals, oracle, target, raw, local_raw)
    elif suite_name != m3_stream_oracle.SUITE:
        commands = [row[side]["command"] for row in rows
                    if not strict_builtin or row["id"] != m3_builtin_capabilities.MISSING
                    for side in ("oracle", "product") if "command" in row[side]]
        verify_suite_capture_uniqueness(originals, [oracle["probe"], *commands])
    route = [index["loader"]["path"]] if index["loader"] else []
    route.extend([index["cli"]["path"], "run", "--compat=node"])
    suffix = ["--"] if suite_name in ARGUMENT_SEPARATOR_SUITES else []
    require(same(receipt["product_launcher"], index["loader"] or index["cli"])
            and receipt["product_command"] == [*route, "{fixture}", *suffix],
            "CLI or loader differs from selected route")
    originals.file(receipt["product_launcher"])
    oracle_route = [oracle["executable"]["path"], *lock["flags"]]
    directory_outcomes = {}
    if suite_name == DIRECTORY_METADATA and "directory_os" in receipt:
        ordinary = [raw / "oracle-profile-capture",
                    *(raw / case["id"] / (role + "-capture")
                      for case in declared_cases for role in ("oracle", "product"))]
        directory = report_path.with_name(report_path.stem + "-directory-os")
        try:
            local_archive = (index.get("scope") is None
                             and handoff["source"] == "240d7f025a3b0c5cfde5821866b7cac7923ddde9"
                             and handoff["recipe"] == ROUND_28_CI_RECIPE)
            directory_outcomes = m3_directory_os.replay(originals, receipt, frozen_files, directory, target,
                                                       oracle_route, route, ordinary, local_archive=local_archive)
        except m3_directory_os.REPLAY_ERRORS as error:
            directory_outcomes = {case: {"status": "invalid", "reason": str(error)}
                                  for case in m3_directory_os.applicable(target)}
    verify_profile_probe(originals, oracle, lock, target, raw / "oracle-profile")
    for row in rows:
        name = row["id"]
        if name in errors:
            outcomes[name] = {"status": "invalid", "reason": errors[name]}
        else:
            outcomes[name] = replay_oracle_case(originals, row, expected_cases[name], suite, oracle_route, route,
                                                suffix, target, raw / name, frozen_files,
                                                profile=lock["profile"] if is_child else None,
                                                strict_builtin=strict_builtin and name == m3_builtin_capabilities.MISSING,
                                                derived_fixture=derived_fixtures.get(name))
            if historical_builtin and suite_name == m3_builtin_capabilities.SUITE:
                outcomes[name]["historical_builtin"] = True
    outcomes.update(directory_outcomes)
    if is_child and "inherit_pipe" in receipt:
        try:
            checkout = recorded_path(receipt["supervisor_inputs"][0]["path"]).parent.parent
            directory = report_path.with_name(report_path.stem + "-inherit-pipe")
            require(same_actual_leaf(originals.file(index["handoff"]), originals.file(handoff_ref)),
                    "Inherited pipe used a different selected supply")
            cli = m3_checkpoint_c.selected_file(
                originals, index["cli"], recorded_path(index["handoff"]["path"]).parent / "sdk/artifacts/qaplet.com")
            require(cli.samefile(originals.file(handoff["primary_artifacts"][0])),
                    "Inherited pipe used a different sealed product")
            outcomes[m3_inherit_pipe.CASE] = m3_inherit_pipe.replay(
                originals, receipt["inherit_pipe"], directory, target, checkout, frozen_files,
                route, index["loader"]["path"], index["child"]["path"], [oracle["probe"], *commands])
        except CASE_REPLAY_ERRORS as error:
            outcomes[m3_inherit_pipe.CASE] = {"status": "invalid", "reason": str(error)}
    if sync_files and "windows_sync_files" in receipt:
        try:
            require(same_actual_leaf(originals.file(index["handoff"]), originals.file(handoff_ref)),
                    "Windows filesystem observations used a different selected supply")
            selected_cli = m3_checkpoint_c.selected_file(
                originals, index["cli"], recorded_path(index["handoff"]["path"]).parent / m3_sync_files.WINDOWS_CLI)
            require(selected_cli.samefile(originals.file(handoff["primary_artifacts"][0])),
                    "Windows filesystem observations used a different sealed product")
            directory = report_path.with_name(report_path.stem + "-windows")
            outcomes.update(m3_sync_files.replay_windows(
                originals, receipt, supplier, handoff["archive"], directory, ROOT, target, oracle_route, route))
        except CASE_REPLAY_ERRORS + (BuildError, zipfile.BadZipFile) as error:
            if target != m3_sync_files.WINDOWS_TARGET:
                raise ValueError(str(error)) from error
            outcomes.update({name: {"status": "invalid", "reason": str(error)}
                             for name in m3_sync_files.WINDOWS_FIXTURES})
    if suite_name == PATH_URL and "path_url_windows" in receipt:
        directory = report_path.with_name(report_path.stem + "-windows")
        try:
            require(same_actual_leaf(originals.file(index["handoff"]), originals.file(handoff_ref)),
                    "Windows Path/URL used a different selected supply")
            cli = m3_checkpoint_c.selected_file(
                originals, index["cli"], recorded_path(index["handoff"]["path"]).parent / m3_path_url_cli.CLI)
            require(cli.samefile(originals.file(handoff["primary_artifacts"][0])),
                    "Windows Path/URL used a different sealed product")
            outcomes[m3_path_url_cli.WINDOWS] = m3_path_url_cli.replay_windows(
                originals, receipt, handoff, supplier, directory, target, oracle_route, route,
                [oracle["probe"], *commands])
        except CASE_REPLAY_ERRORS + (BuildError,) as error:
            outcomes[m3_path_url_cli.WINDOWS] = {"status": "invalid", "reason": str(error)}
    if suite_name == PATH_URL and "windows_unc_cases" in receipt:
        directory = report_path.with_name(report_path.stem + "-windows")
        try:
            require(same_actual_leaf(originals.file(index["handoff"]), originals.file(handoff_ref)),
                    "Windows UNC used a different selected supply")
            cli = m3_checkpoint_c.selected_file(
                originals, index["cli"], recorded_path(index["handoff"]["path"]).parent / m3_path_url_cli.CLI)
            require(cli.samefile(originals.file(handoff["primary_artifacts"][0])),
                    "Windows UNC used a different sealed product")
            outcomes.update(m3_path_url_cli.replay_windows_unc(
                originals, receipt, handoff, supplier, directory, target, oracle_route, route,
                [oracle["probe"], *commands]))
        except CASE_REPLAY_ERRORS + (BuildError, zipfile.BadZipFile) as error:
            if target != m3_path_url_cli.WINDOWS_TARGET:
                raise ValueError(str(error)) from error
            outcomes.update({name: {"status": "invalid", "reason": str(error)}
                             for name in m3_path_url_cli.UNC_CASES})
    if suite_name == MODULE_FORMAT and "module_format_cli" in receipt:
        directory = report_path.with_name(report_path.stem + "-module-format-cli")
        try:
            supplement = m3_module_format_cli.replay(originals, receipt, frozen_files, directory, target,
                                                     oracle_route, route, [oracle["probe"], *commands])
        except CASE_REPLAY_ERRORS as error:
            supplement = {name: {"status": "invalid", "reason": str(error)}
                          for name in m3_module_format_cli.applicable(target)}
        outcomes.update(supplement)
    if suite_name == PACKAGE_RESOLUTION and "package_cli" in receipt:
        directory = report_path.with_name(report_path.stem + "-package-cli")
        try:
            supplement = m3_package_cli.replay(originals, receipt, frozen_files, directory, target,
                                               oracle_route, route, [oracle["probe"], *commands])
        except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError) as error:
            supplement = {case_id: {"status": "invalid", "reason": str(error)} for case_id in m3_package_cli.CASES}
        outcomes.update(supplement)
    return outcomes


def verify_package_tree(originals, cwd, fixture, companions):
    root = originals.path(cwd)
    # WindowsPath equality folds case even in case-sensitive directories.
    files = [Path(name) for name in (fixture, *companions)]
    directories = {parent.as_posix() for path in files for parent in path.parents if parent.parts}
    expected = {path.as_posix() for path in files} | directories
    actual = {path.relative_to(root).as_posix() for path in root.rglob("*")}
    parents = (root / name for name in directories)
    require(actual == expected and all(path.resolve().as_posix() == path.as_posix() for path in parents),
            "Package resolution case tree differs from the fixed graph")


def verify_mutation_trees(originals, case, reports, directory, fixture):
    expected_contents = {case["fixture"]: fixture.read_bytes(),
                         **{name: contents.encode("utf-8") for name, contents in case["retained_files"].items()}}
    expected_directories = {name + "/" for name in case["directories"]}
    verify_retained_trees(originals, reports, directory, expected_contents, expected_directories)


def verify_retained_trees(originals, reports, directory, expected_contents, expected_directories,
                          subject="Filesystem mutation"):
    directory = recorded_path(directory)
    expected = {**expected_contents, **dict.fromkeys(expected_directories, b"")}
    canonical = mutation_zip_bytes(expected)
    parent = originals.path(str(directory))
    archives = {}
    loose_files = []
    for role in ("oracle", "product"):
        local = parent / role
        require(same_actual_leaf(originals.path(str(directory / role)), local),
                "Filesystem mutation case root differs from its retained directory")
        record = reports[role]
        require(isinstance(record, dict), "Invalid filesystem mutation tree identity")
        require("path" in record, record.get("error", "Missing filesystem mutation tree archive"))
        filename = role + "-tree.zip"
        expected_archive = directory / filename
        require(recorded_path(record["path"]) == expected_archive,
                subject + " tree archive is outside its case")
        archive, info = m3_checkpoint_c.bound_leaf(originals, record["path"], expected_archive)
        require(same_actual_leaf(archive, parent / filename), subject + " tree archive is outside its case")
        require(m3_checkpoint_c.fingerprint(record)["size_bytes"] == info.st_size == len(canonical),
                subject + " archive differs from the canonical tree")
        archives[archive] = record
        # The loose artifact may elide empty directories. The independently retained
        # tree must list every directory and agree with every actual loose file.
        loose = mutation_tree_entries(local)
        require(expected_contents.keys() <= loose.keys() <= expected.keys(),
                "Loose " + subject.lower() + " tree differs from the fixed graph")
        for name, contents in expected_contents.items():
            expected_file = directory / role / name
            path, info = m3_checkpoint_c.bound_leaf(originals, str(expected_file), expected_file)
            require(same_actual_leaf(path, loose[name]) and info.st_size == len(contents),
                    subject + " file differs from the fixed contents: " + name)
            loose_files.append((name, path, contents))
    distinct_file_ids([*archives, *(path for _, path, _ in loose_files)])
    for record in archives.values():
        require(originals.file(record).read_bytes() == canonical, subject + " archive differs from the canonical tree")
    for name, path, contents in loose_files:
        require(path.read_bytes() == contents, subject + " file differs from the fixed contents: " + name)


def verify_differential_execution(command):
    require(type(command.get("exit_code")) is int, "Differential command requires an integer exit code")
    require(all(isinstance(command.get(key), str) for key in ("started_at", "finished_at")),
            "Differential command requires start and finish timestamps")
    start, finish = interval(command)
    return (finish - start).total_seconds()


def observed_leader_running_time(command):
    verify_differential_execution(command)
    observation = command.get("leader_observation")
    require(isinstance(observation, dict), "Missing monotonic leader observations")
    running = observation.get("running_at_seconds")
    exited = observation.get("exited_by_seconds")
    require(type(running) in (int, float) and type(exited) in (int, float) and
            0 <= running <= exited < math.inf, "Malformed monotonic leader observations")
    return running


def verify_bounded_leader_exit(command, subject="Command leader"):
    limit = command.get("timeout_seconds")
    # The first exit poll can be late if the supervisor was descheduled.
    require(type(limit) in (int, float) and 0 < limit < math.inf
            and observed_leader_running_time(command) <= limit
            and command["leader_observation"]["exited_by_seconds"] > 0,
            f"{subject} ran outside the watchdog bound or lacks a positive exit observation")
    require(command.get("product_cleanup_claimed") is False,
            "Supervisor cleanup cannot establish product cleanup")


def verify_timer_wait(command):
    limit = command.get("timeout_seconds")
    # A poll can observe exit after the cap if the supervisor was descheduled.
    # Only a live observation past the deadline establishes that it overran.
    require(type(limit) in (int, float) and 0 < limit <= TIMER_TIMEOUT and
            observed_leader_running_time(command) <= limit,
            "Timer command did not complete within bounded supervision")


def require_absent_leaf(path, observed, reason):
    require(observed == {"exists": False}, reason)
    try:
        path.lstat()
    except FileNotFoundError:
        return
    raise ValueError(reason)

def verify_exception_events(originals, case, sides):
    trace = case["trace"]
    name = trace["file"]
    events = trace["events"]
    if name == "events.log":
        expected = "".join(json.dumps(event, separators=(",", ":")) + "\n" for event in events)
    else:
        expected = json.dumps(events, separators=(",", ":"))
    expected_bytes = expected.encode("utf-8")
    for side in sides:
        observed = side["files"][name]
        require(observed.get("exists") is not False, "Missing required exception trace: " + name)
        raw = originals.file(observed)
        require(raw.stat().st_size == len(expected_bytes) and raw.read_bytes() == expected_bytes,
                "Exception trace differs from the fixed event contract: " + name)
        cwd = originals.path(side["command"]["cwd"])
        for relative in case.get("absent_files", []):
            require_absent_leaf(cwd / relative, side["files"][relative],
                                "Expected absent exception input: " + relative)


def verify_root_wait(command):
    limit = command.get("timeout_seconds")
    require(type(limit) in (int, float) and ROOT_WAIT_TIMEOUT <= limit < math.inf,
            "Root wait requires at least 60 seconds of outer supervision")
    require(30 < observed_leader_running_time(command) <= limit,
            "Raw command did not sustain the required root wait")


def replay_oracle_case(originals, row, case, suite, oracle, cli, suffix, target, directory, frozen_files, *,
                       profile=None, strict_builtin=False, derived_fixture=None):
    try:
        require(row["platform"] == target, "Case platform differs")
        if profile is not None:
            fields = {"api": case["api"], "option": case["option"], "profile": profile, "contract": case["contract"]}
            fields.update({key: case.get(key, []) for key in ("normalizations", "ranges", "allowed",
                                                             "event_orders", "stream_orders", "stream_json")})
            require(all(row[key] == value for key, value in fields.items()), "Child-process case contract differs")
            require(row["fixture"]["path"] == case["fixture"], "Child-process case used a different fixture path")
        fixture = recorded_path(case["fixture"]).name if profile is not None else case["fixture"]
        exit_finish = suite.relative_to(ROOT).as_posix() in m3_exit_finish.NATIVE_SUITES
        stream_contract = suite == ROOT / m3_stream_oracle.SUITE
        checkpoint_cli = suite == ROOT / CHECKPOINTS_ORACLE and m3_checkpoint_cli.extended_case(case)
        custom_unsettled = exit_finish and case["id"] == m3_exit_finish.UNSETTLED_CASE
        if custom_unsettled or checkpoint_cli:
            require(all(row[key] == case[key] for key in ("api", "option", "contract")),
                    "CLI receipt differs from the fixed case contract")
        if custom_unsettled:
            locked_profile = read(node_oracle.LOCK)["profile"]
            observed_profile = row["profile"]
            require(target in m3_exit_finish.UNSETTLED_TARGETS and suite == ROOT / m3_exit_finish.SUITE
                    and row["id"] == m3_exit_finish.UNSETTLED_CASE
                    and type(row["contract"]["exit_code"]) is int
                    and observed_profile == locked_profile
                    and all(type(observed_profile[key]) is type(value) for key, value in locked_profile.items()),
                    "Custom unsettled case requires the registered case, target and Oracle profile")
            require(all(row[key] == [] for key in ("normalizations", "ranges", "allowed", "event_orders",
                                                   "stream_orders", "stream_json")),
                    "Custom unsettled case requires exact raw comparisons")
        if derived_fixture is not None:
            path = originals.path(derived_fixture["path"])
            frozen = None
        elif stream_contract:
            require(all(row[key] == case[key] for key in ("api", "option", "contract"))
                    and recorded_path(row["fixture"]["path"]) == recorded_path(fixture),
                    "Stream receipt differs from the resolved fixture and contract")
            path = originals.path(fixture)
            frozen = None
        else:
            fixture_base = ROOT / m3_exit_finish.FIXTURE_ROOT if exit_finish else suite.parent
            path = (fixture_base / fixture).resolve()
            frozen = frozen_files.get(path.relative_to(ROOT).as_posix())
        require(profile is None or frozen, "Child-process fixture is absent from the SDK recipe")
        require(not case.get("expected_difference") or frozen,
                "Expected-difference fixture is absent from the distinct supplied SDK recipe")
        if case.get("contract", {}).get("stderr") == node_oracle.CONSOLE_PIPE_TRACE:
            require(frozen, "Console pressure fixture is absent from the SDK recipe")
        if suite == ROOT / CHECKPOINTS_ORACLE:
            require(frozen and same(frozen, identity(path)), "Checkpoint fixture differs from the supplied SDK recipe")
        if suite == ROOT / m3_sync_files.SUITE:
            require(all(row[key] == case[key] for key in ("api", "option", "contract")),
                    "Synchronous filesystem case differs from its fixed contract")
            try:
                m3_sync_files.preflight_case(originals, row, case, target, directory, path)
            except (AttributeError, IndexError, RuntimeError) as error:
                raise ValueError("Invalid synchronous filesystem raw capture: " + str(error)) from error
        expected = derived_fixture or ({**frozen, "path": str(path)} if frozen else identity(path))
        require(same(row["fixture"], expected), "Wrong original fixture")
        originals.file(row["fixture"])
        if row["status"] in ("not_run", "run_failed"):
            for side_name in ("oracle", "product"):
                observed = row[side_name]
                if "command" in observed:
                    stdin = verify_capture_paths(originals, observed["command"], directory / side_name)
                    check_command(originals, observed["command"], passed=False)
                    if profile is not None or stream_contract or derived_fixture is not None:
                        launcher, separator = (oracle, []) if side_name == "oracle" else (cli, suffix)
                        verify_arguments(observed, case, launcher, separator)
                        require(originals.file(stdin).read_bytes() == bytes(case.get("stdin_bytes", [])),
                                "Actual stdin bytes differ from the fixture")
                        require(same(observed["fixture"], expected), "Executed fixture differs from the catalog")
                        verify_case_fixture(originals, observed["fixture"], directory / side_name, path.name)
            return {"status": row["status"], "observations": {
                side: row[side].get("error") or row[side].get("command", {}).get("supervisor_reason")
                for side in ("oracle", "product")}}
        verify_distinct_case_files(originals, row["oracle"], row["product"])
        left = raw_side(originals, row["oracle"], case, expected, row["fixture"], oracle, [], target, directory / "oracle")
        right = raw_side(originals, row["product"], case, expected, row["fixture"], cli, suffix, target, directory / "product")
        binding = ("Exit/finish" if exit_finish else "Stream" if stream_contract else
                   RECIPE_BOUND_FIXTURE_SUITES.get(suite.relative_to(ROOT).as_posix()))
        if binding:
            require(all("sha256" in item["after"] and same(item["source"], item["after"])
                        for side in (left, right) for item in side["inputs"].values()),
                    binding + " companion changed during execution")
        if exit_finish or stream_contract or checkpoint_cli or suite in (ROOT / DIRECTORY_METADATA, ROOT / DIRECTORY_MUTATIONS,
                                    ROOT / PERFORMANCE, ROOT / EXCEPTION_EVENTS):
            for side in (left, right):
                if custom_unsettled:
                    command = side["command"]
                    verify_bounded_leader_exit(command, "Custom unsettled case")
                    if target == "win-x64":
                        pids = command["supervisor_cleanup"]["job_process_ids_before_cleanup"]
                        pid = command["pid"]
                        # A signalled leader can still appear in the Job's membership snapshot.
                        require(type(pid) is int and type(pids) is list
                                and (not pids or (len(pids) == 1 and type(pids[0]) is int and pids[0] == pid)),
                                "Custom unsettled case retained Windows Job members")
                else:
                    verify_differential_execution(side["command"])
        if strict_builtin:
            m3_builtin_capabilities.verify_missing_diagnostics(left, right)
        if suite == ROOT / TIMERS:
            for side in (left, right):
                verify_timer_wait(side["command"])
        if suite == ROOT / DIRECTORY_METADATA:
            require(all(item.get("exists") is not False for side in (left, right) for item in side["files"].values()),
                    "Missing required directory/metadata side effect")
        if suite == ROOT / DIRECTORY_MUTATIONS:
            verify_mutation_trees(originals, case, row["mutation_trees"], directory, path)
        if suite == ROOT / EXCEPTION_EVENTS:
            verify_exception_events(originals, case, (left, right))
        if suite == ROOT / ROOT_WAIT:
            for side in (left, right):
                verify_root_wait(side["command"])
        if suite == ROOT / PACKAGE_RESOLUTION:
            for side in (left, right):
                verify_package_tree(originals, side["command"]["cwd"], path.name, case["inputs"])
        try:
            if exit_finish:
                result = m3_exit_finish.comparison(case, left, right, target, originals.file)
            elif checkpoint_cli:
                result = m3_checkpoint_cli.comparison(case, left, right, target, originals.path)
            elif stream_contract:
                result = m3_stream_oracle.comparison(case, left, right, target, originals.file)
            else:
                result = node_oracle.comparison(case, left, right, target)
        except (ValueError, KeyError, TypeError) as error:
            result = {"status": "mismatch", "differences": ["observation:" + str(error)],
                      "known_difference": case.get("known_difference")}
        status = result["status"]
        require(status == row["status"] and result["differences"] == row["differences"],
                "Raw differential result changed")
        require(row["known_difference"] == result["known_difference"]
                and row.get("expected_difference") == result.get("expected_difference"),
                "Known difference differs from fixed case")
        require(row.get("console_pipe_orders") == result.get("console_pipe_orders"),
                "Reported Console pipe orders differ from verified observations")
        result["status"] = "pass" if status in ("match", "expected_difference") else "fail"
        if custom_unsettled:
            result.update(status="expected_difference" if status == "expected_difference" else "fail",
                          comparison="mismatch", execution="fail")
            require(row.get("signed_application_code") == result.get("signed_application_code")
                    and (status != "expected_difference" or type(row["signed_application_code"]) is int)
                    and row.get("parity") is result.get("parity")
                    and row.get("comparison", "mismatch") == "mismatch"
                    and row.get("execution", "fail") == "fail",
                    "Reported custom unsettled comparison, execution, parity or signed code differs")
            result["raw"] = {role: {"exit_code": row[role]["command"]["exit_code"],
                                    "trace": row[role]["files"][case["files"][0]],
                                    **row[role]["command"]["logs"]}
                             for role in ("oracle", "product")}
        if strict_builtin:
            result["raw"] = {role: {"stdin": row[role]["command"]["stdin"], **row[role]["command"]["logs"]}
                             for role in ("oracle", "product")}
        if status == "expected_difference":
            result["comparison_status"] = status
        return result
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {"status": "invalid", "reason": str(error)}


def replay_workload(originals, record, mode, target, supply_ref, handoff, producer_ref, driver):
    source = originals.file(record)
    run = read(source)
    require(run["scope"] == "platform" and run["mode"] == mode
            and type(run["requested"]) is int and run["requested"] >= WORKLOADS[mode],
            "Wrong workload mode, scope, or minimum")
    native_host(run["host"], target)
    require(same(run["handoff"], supply_ref) and same(run["driver"], driver),
            "Workload did not use the selected handoff and recorded driver")
    historical = driver["sha256"] == HISTORICAL_DRIVER_SHA
    if historical:
        require(target in ("linux-x64", "win-x64") and handoff["source"] == HISTORICAL_SOURCE
                and supply_ref["sha256"] == HISTORICAL_HANDOFF_SHA
                and producer_ref["sha256"] == HISTORICAL_PRODUCER_SHA,
                "Historical endurance driver is scoped to the e559ef4 Linux and Windows x64 platform runs")
    require(same(run["producer"], producer_ref), "Workload did not use the shared Ubuntu Host and fixtures")
    if target == "win-x64":
        require(run["loader"] is None, "Windows must execute portable PE bytes natively")
    elif target in handoff["replay"]:
        require(same(run["loader"], handoff["replay"][target]["loader"]), "Native workload loader differs")
    else:
        require(run["loader"], "A matching native POSIX loader is required")
    result = sdk_node_endurance.inspect_run(source, originals.path, expected_source=handoff["source"],
                                            expected_handoff=supply_ref["sha256"],
                                            historical_driver=run["driver"] if historical else None)
    require(result["status"] == "pass" and result["final"]["completed"] == run["requested"],
            "Workload replay did not establish actual completion")
    return {"status": "pass", "completed": result["final"]["completed"], "host": run["host"],
            "elapsed_ms": result["final"]["elapsed_ms"], "receipt": record,
            "resource_baseline": result["resource_baseline"], "outcomes_including_warmup": result["workloads"]}


def replay_relocated(originals, record, target, handoff, supplier):
    audited = handoff["replay"].get(target)
    require(target in ("linux-x64", "win-x64") and audited and audited["status"] == "local_complete"
            and same(record, audited["receipt"]), "Select the relocation original bound by this Ubuntu handoff")
    report = originals.read(record)
    require(report["scope"] == "relocated-node-sdk" and report["status"] == "pass"
            and report["execution_directory_removed"] is True and report["host"] == audited["host"]
            and report["relocated"]["cwd_distinct_from_artifact_and_source"] is True,
            "Relocation did not establish a clean, native suite run")
    native_host(report["host"], target)
    require(all(report[key] == handoff[key] for key in ("source", "recipe", "sdk")) and
            same(report["supplier"], handoff["supplier"]) and same(report["archive"], handoff["archive"]) and
            same(report["archive"], supplier["package"]),
            "Relocation used a different SDK supplier")
    for field, expected in (("host_supplier", handoff["host_compile_receipt"]),
                            ("original_host", handoff["host_artifact"]),
                            ("consumer_source", handoff["relocated_consumer_source"]["entrypoint"])):
        require(same(report[field], expected), f"Relocation {field} differs from the handoff")
        originals.file(report[field])
    compiled = originals.read(report["host_supplier"])
    host, = [item for item in compiled["artifacts"] if item["name"] == "qaplet-node-example"]
    require(compiled["status"] == "pass" and compiled["scope"] == "node-example-consume" and
            compiled["host"]["os"] == "Linux" and compiled["package"] == supplier["package"] and
            same(compiled["producer_report"], handoff["supplier"]) and
            host["audit"]["status"] == "pass" and same(host, report["original_host"]),
            "Relocation Host was not compiled and audited against the selected package")
    require(same(report["consumer_source"], identity(sdk_node_example.__file__)),
            "Relocation observer differs from the selected original")
    package_reader, = [item for item in supplier["sdk_recipe"]["files"] if item["path"] == "scripts/sdk.py"]
    require(same(report["package_reader_source"], package_reader), "Relocation package reader differs from the recipe")
    originals.file(report["package_reader_source"])
    loader = report["loader"] if target == "linux-x64" else None
    require(report["loader"] == audited["loader"], "Relocation switched the recorded launch route")
    if target == "linux-x64":
        validate_loader(originals, target, report["host"], handoff, loader, None)
    else:
        require(report["loader"] == {"status": "not_applicable", "route": "Windows PE CreateProcess"},
                "Relocation must execute the Windows PE natively")
    return {"status": "pass", "receipt": record, "source": handoff["source"],
            "cases": replay_relocation_cases(originals, record, report, target, handoff, supplier, host, loader,
                                              audited["cases"])}


def replay_relocation_cases(originals, record, report, target, handoff, supplier, host, loader, case_ids,
                            *, current=False):
    windows = target == "win-x64"

    def launch_path(path):
        return str(path).replace("\\", "/") if windows else str(path)

    root = PurePosixPath(launch_path(report["execution_directory"]))
    names = {"host": sdk_node_example.HOST, "cli": "qaplet.com", "fixture": sdk_node_example.ENTRY,
             "matrix": sdk_node_example.MATRIX}
    archive_members = {name: names[name] for name in ("cli", "fixture", "matrix")}
    expected = sdk_node_example.selected_inputs(supplier["package"], host, loader)
    if loader:
        basename = PurePosixPath(launch_path(loader["path"])).name
        names["loader"], packaged = (m3_relocated.launcher_destination(supplier["package"], basename)
                                     if current else (basename, None))
        if packaged is not None:
            archive_members["package launcher"] = basename
            expected["package launcher"] = packaged
    for name, relative in names.items():
        for phase in ("relocated", "relocated_after"):
            relocated = report[phase][name]
            require(same(relocated, expected[name]) and launch_path(relocated["path"]) == str(root / relative),
                    f"Relocated path or bytes differ before or after execution: {name}")
    with zipfile.ZipFile(originals.file(handoff["archive"])) as archive:
        for name, member in archive_members.items():
            data = archive.read(member)
            require(len(data) == expected[name]["size_bytes"] and hashlib.sha256(data).hexdigest() == expected[name]["sha256"],
                    f"Relocation {name} differs from the sealed archive member")
            if name == "matrix":
                matrix = {**json.loads(data), "matrix_sha256": expected[name]["sha256"]}
    report_dir = originals.path(record["path"]).parent
    missing_name = "missing import.mjs"
    missing_record = report["missing_import_fixture"]
    missing = originals.file(missing_record)
    require(recorded_path(missing_record["path"]).name == missing_name
            and same_actual_leaf(missing, report_dir / missing_name), "Wrong missing import fixture path")
    require(missing.read_bytes() == b"import './absent dependency.mjs';\n", "Wrong missing import fixture")
    modes = m3_relocated.MODES
    failed_cli = ("cli-missing-entry", "cli-missing-import")
    cases = [*("host-" + mode for mode in modes), "cli-capabilities", *failed_cli]
    rows, commands = report["cases"], report["commands"]
    require([row["case_id"] for row in rows] == list(case_ids) == cases and len(commands) == len(cases),
            "Relocation requires each original host and CLI case exactly once")
    verify_suite_capture_uniqueness(originals, commands)
    launcher = [str(root / names["loader"])] if loader else []
    for name, row, command in zip(cases, rows, commands):
        mode = name.removeprefix("host-") if name.startswith("host-") else None
        cwd = root / "application data" / name
        capture = report_dir / (name + "-capture")
        if mode:
            argv = [str(root / names["host"]), str(root / names["fixture"]), mode]
            path_args = (0, 1)
        elif name == "cli-capabilities":
            argv = [str(root / names["cli"]), "capabilities", "--json"]
            path_args = (0,)
        else:
            file = "absent entry.mjs" if name == "cli-missing-entry" else missing_name
            argv = [str(root / names["cli"]), "run", "--compat=node", str(root / file)]
            path_args = (0, 3)
        recorded_argv = command.get("argv")
        require(isinstance(recorded_argv, list) and all(isinstance(part, str) for part in recorded_argv),
                "Malformed relocated argument vector")
        if windows:
            recorded_argv = [launch_path(part) if index in path_args else part for index, part in enumerate(recorded_argv)]
        require(row["status"] == "pass" and row["required"] is True and row["commands"] == [command] and
                row["platform_scope"] == report["host"]["os"] and
                isinstance(command["cwd"], str) and launch_path(command["cwd"]) == str(cwd) and
                recorded_argv == launcher + argv and
                command["exit_code"] == int(name in failed_cli), "Unexpected relocated command or result")
        stdin = sdk_node_example.DATA if mode else b""
        if current:
            expected_argv = launcher + argv
            if windows:
                expected_argv = [str(PureWindowsPath(part)) if index in path_args else part
                                 for index, part in enumerate(expected_argv)]
            recorded_dir = recorded_path(record["path"]).parent
            expected_cwd = str(PureWindowsPath(str(cwd))) if windows else str(cwd)
            stdout, stderr = m3_relocated.verify_capture(originals, command, recorded_dir, name, expected_cwd,
                                                          target, expected_argv, int(name in failed_cli), stdin)
        else:
            m3_relocated.verify_environment(command, target, command["cwd"])
            require(command["product_cleanup_claimed"] is False, "Relocation requires independent cleanup observations")
            for field, path in (("stdin.bin", command["stdin"]["path"]), ("stdout.log", command["stdout_log"]),
                                ("stderr.log", command["stderr_log"])):
                require(same_actual_leaf(originals.path(path), capture / field),
                        "Relocation raw capture is outside its case directory")
            check_command(originals, command, passed=True)
            stdio = {"stdio": "pipes" if mode == "unsafe" else "regular-files", "stdin_bytes": stdin}
            check_stdio_cleanup(originals, command, stdio, target, cwd, command["stdin"])
            stdout, stderr = [originals.file(command["logs"][stream]).read_bytes() for stream in ("stdout", "stderr")]
        if mode:
            sidecars = report_dir / (name + "-files")
            if current:
                m3_relocated.verify_sidecars(originals, row, name, recorded_dir)
            paths = [originals.file(item) for item in row["local_files"]]
            expected_files = {"host.jsonl", "instance-closed.json"}
            if mode in ("stdout", "stderr", "stop"):
                expected_files.update(("instance-open.json", "static.json"))
            require(len(paths) == len(expected_files) and {path.name for path in paths} == expected_files and
                    all(same_actual_leaf(path, sidecars / path.name) for path in paths),
                    "Missing, wrong-directory or duplicate relocated Host sidecar")
            trace = sdk_node_example.host_observation(mode, sidecars, stdout, stderr, matrix)
            require(trace == row["trace"], "Relocated Host trace differs from the retained observations")
        elif name == "cli-capabilities":
            require(not current or row["local_files"] == [], "Unexpected relocated CLI sidecar")
            require(json.loads(stdout) == matrix and not stderr, "Relocated CLI capability projection differs")
        else:
            require(not current or row["local_files"] == [], "Unexpected relocated CLI sidecar")
            require(not stdout and stderr.startswith(b"qaplet: code=14 "), "Expected the module resolution refusal")
    return cases


def evaluate(args, *, originals=None):
    require(not args.report.exists(), "Refusing to overwrite an existing report")
    local_driver = identity(sdk_node_endurance.__file__)
    driver = identity(args.endurance_driver.resolve(strict=True)) if args.endurance_driver else local_driver
    require(same(driver, local_driver) or driver["sha256"] == HISTORICAL_DRIVER_SHA, "Unreviewed endurance driver")
    selection = read(args.selection)
    require(selection["schema"] == "qaplet-m3-native-selection.v1", "Unknown native selection schema")
    require(set(selection["native"]) <= TARGETS.keys(), "Unknown mandatory native target")
    if originals is None:
        originals = Originals(args.path_map)
    inventory = catalog()
    supply_ref = selection.get("handoff")
    producer_ref = selection.get("endurance_producer")
    evidence = dict(schema="qaplet-m3-native-evidence.v1", status="incomplete",
                    selection=identity(args.selection), catalog=inventory["matrix"], handoff=supply_ref,
                    endurance_producer=producer_ref, reader=identity(__file__), endurance_reader=local_driver,
                    selected_collection_driver=driver, native=[])
    handoff = None
    partial_ci = False
    selected_acquisition = None
    try:
        if supply_ref:
            handoff = originals.read(supply_ref)
            partial_ci = handoff.get("schema") in PARTIAL_SUPPLIES
            if partial_ci:
                evidence["scope"] = "ci-partial"
            require(handoff["status"] == "pass", "Successful Ubuntu supply required")
            for name in ("supplier", "archive"):
                originals.file(handoff[name])
            require(same(identity(ROOT / "toolchains/qaplet.lock.json"), handoff["input_lock"]),
                    "Toolchain lock differs from selected supply")
            supplier = originals.read(handoff["supplier"])
            consume_scoped_identity(supplier, evidence, False)
            require(supplier["status"] == "pass"
                    and supplier["sdk_recipe"]["git_commit"] == handoff["source"]
                    and supplier["sdk_recipe"]["sha256"] == handoff["recipe"],
                    "SDK supplier status, source, or recipe differs from selected handoff")
            supplied_matrix, = [item for item in supplier["sdk_recipe"]["files"]
                                if item["path"] == "compat/matrix.json"]
            require(same(supplied_matrix, inventory["matrix"]),
                    "Capability matrix differs from the supplied product source")
            if partial_ci:
                selected_acquisition = selection.get("oracle_acquisition")
                if any(row.get("oracle") for row in selection["native"].values()):
                    require(selected_acquisition, "Select the independent CI Oracle acquisition originals")
                    originals.file(selected_acquisition)
            else:
                originals.file(handoff["provider_zip"])
                originals.file(handoff["npm"]["lock"])
                for package in handoff["npm"]["archives"].values():
                    originals.file(package)
                selected_acquisition = handoff["oracle"]["signed_acquisition"]
        require(handoff or not selection["native"], "Required #42 handoff reference missing")
    except (OSError, ValueError, KeyError, TypeError) as error:
        evidence["error"] = str(error)
        handoff = None
    application_inputs = None
    application_error = None
    if handoff and any(lane in provided for lane in m3_application_evidence.LANES
                       for provided in selection["native"].values()):
        evidence["npm_acquisition"] = selection.get("npm_acquisition")
        evidence["oracle_acquisition"] = selection.get("oracle_acquisition")
        try:
            application_inputs = m3_application_evidence.read_inputs(originals, selection, handoff, supplier)
        except m3_application_evidence.REPLAY_ERRORS as error:
            application_error = str(error)
    for slot in inventory["native"]:
        target = slot["target"]
        provided = selection["native"].get(target)
        row = {key: slot[key] for key in ("target", "os", "arch", "status")}
        row["workloads"] = {mode: {"status": "not_run", "minimum": minimum}
                            for mode, minimum in WORKLOADS.items()}
        row["cases"] = {"not_run": slot["case_ids"], "pass": [], "nonpassing": {}}
        evidence["native"].append(row)
        if not provided or not handoff:
            row["reason"] = "No native receipt selected" if not provided else "Selected supply is unavailable"
            continue
        row["status"] = "incomplete"
        for mode, record in provided.get("workloads", {}).items():
            require(mode in WORKLOADS, "Unknown platform workload")
            try:
                require(producer_ref, "Missing common Ubuntu Host producer receipt")
                row["workloads"][mode] = replay_workload(originals, record, mode, target, supply_ref, handoff,
                                                           producer_ref, driver)
            except (OSError, ValueError, KeyError, TypeError) as error:
                row["workloads"][mode] = {"status": "invalid", "reason": str(error), "receipt": record}
        if provided.get("oracle"):
            try:
                replay_target_oracle(originals, provided["oracle"], target, supply_ref, handoff, inventory, row,
                                     selected_acquisition, builtin_selected="builtin_capabilities" in provided,
                                     expected_lock=evidence["input_lock"])
            except (OSError, ValueError, KeyError, TypeError) as error:
                row["oracle_error"] = str(error)
        replay_public_cases(originals, provided, target, supply_ref, handoff, row,
                            oracle_acquisition=selected_acquisition,
                            typescript_inputs={key: selection.get(key) for key in
                                               ("typescript_acquisition", "typescript_archive")})
        m3_typed_capabilities.score(row)
        m3_builtin_capabilities.score_discovery(row)
        m3_builtin_capabilities.score_missing(row, inventory["cases"]["04-missing"])
        exit_finish.score_strong_exit(row, inventory["cases"]["19-strong-exit"])
        m3_sync_files.score_windows_filemap(row)
        replay_application_cases(originals, provided, target, selection, handoff, supplier, inventory, row,
                                 application_inputs, application_error)
        if provided.get("relocated") and partial_ci:
            reference = provided["relocated"]
            result = row["relocated"] = {"receipt": reference}
            try:
                lane = originals.read(reference)
                expected = recorded_path(lane["evidence_directory"]) / "lane.json"
                m3_checkpoint_c.bound_file(originals, reference, expected)
                result.update(m3_relocated.replay(originals, lane, supply_ref, handoff, target))
            except CASE_REPLAY_ERRORS + (BuildError, zipfile.BadZipFile) as error:
                result["contracts"] = {case_id: {"status": "invalid", "reason": str(error)}
                                       for case_id in m3_relocated.CONTRACTS}
            for case_id, outcome in result["contracts"].items():
                row["cases"]["not_run"].remove(case_id)
                if outcome["status"] == "pass":
                    row["cases"]["pass"].append(case_id)
                else:
                    row["cases"]["nonpassing"][case_id] = outcome
        elif provided.get("relocated"):
            row["cases"]["not_run"].remove(RELOCATION)
            try:
                row["relocated"] = replay_relocated(originals, provided["relocated"], target, handoff, supplier)
                row["cases"]["pass"].append(RELOCATION)
            except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as error:
                row["cases"]["nonpassing"][RELOCATION] = {"status": "invalid", "reason": str(error)}
        if not row["cases"]["not_run"] and not row["cases"]["nonpassing"] and all(
                item["status"] == "pass" for item in row["workloads"].values()):
            row["status"] = "pass"
    if not partial_ci and all(row["status"] == "pass" for row in evidence["native"]):
        evidence["status"] = "pass"
    write_json(args.report, evidence)
    return evidence["status"] != "pass"


def replay_application_cases(originals, provided, target, selection, supply, producer, inventory, row, inputs, input_error):
    required = row["cases"]
    for lane in m3_application_evidence.LANES:
        if lane not in provided:
            continue
        reference = provided[lane]
        try:
            routes = {case_id: route["cases"][target] for case_id in required["not_run"]
                      if (route := inventory["cases"][case_id].get("application_route"))
                      and route["lane"] == lane and target in route["cases"]}
            require(routes, f"No collected {lane} application backend for {target}")
            require(inputs, input_error)
            report = m3_application_evidence.replay(originals, reference, lane, target, selection, supply,
                                                    producer, inputs)
            verified = set(report["verified_cases"])
            require(all(set(variants) <= verified for variants in routes.values()),
                    "Application replay did not verify all formal case variants")
            row[lane] = {"receipt": reference, **report}
            for case_id in routes:
                required["not_run"].remove(case_id)
                required["pass"].append(case_id)
        except m3_application_evidence.REPLAY_ERRORS as error:
            row[lane] = {"receipt": reference, "status": "invalid", "reason": str(error)}


NATIVE_PUBLIC_CASES = (
    ("builtin_capabilities", m3_builtin_capabilities),
    ("typed_capabilities", m3_typed_capabilities),
    ("process_view_c", m3_process_view_c),
    ("process_diagnostics", m3_process_diagnostics),
    ("event_listeners_c", m3_event_c.SDK_LISTENERS),
    ("event_warning_retirement", m3_event_c.WARNING_RETIREMENT),
    ("checkpoint_c", m3_checkpoint_c), ("path_url_c", m3_path_url_c),
    ("path_url_engine_c", m3_path_url_engine_c),
    ("path_url_intrinsics", m3_path_url_cli),
    ("exit_finish_c", exit_finish), ("exception_c", m3_exception_c),
    ("resource_termination_c", m3_resource_termination_c),
    ("format_c", module_format),
    ("format_faults_c", m3_format_faults_c), ("abort_c", m3_abort_c),
    ("abort_engine_c", m3_abort_engine_c),
    ("package_c", m3_package_c),
    ("package_controlled_c", m3_package_controlled_c),
    ("package_cache_files", m3_package_cache_files),
    ("module_format_os", m3_module_format_os),
    ("json_c", public_json), ("files_c", m3_files_c), ("sync_files_c", m3_sync_files_c),
    ("async_files_c", m3_async_files_c), ("cjs_interop_c", m3_cjs_interop_c),
    ("cjs_controlled_c", m3_cjs_controlled_c), ("cjs_root_metadata", m3_cjs_root_metadata),
    ("commander_host", m3_commander_host),
    ("buffer_c", m3_buffer_c), ("numeric_nan_profile", m3_numeric_nan_profile),
    ("stream_c", m3_stream_c), ("stream_budget_c", m3_stream_budget_c),
    ("product_cli", m3_product_cli),
    ("readline_c", m3_readline_c), ("readline_terminal", m3_readline_terminal),
    ("tty_c", m3_tty), ("stdio_c", m3_stdio_c),
    ("util_console_c", m3_util_console_c), ("execution_c", public_c_execution),
    ("signals_c", m3_signals_c), ("signals_cli", m3_signals_cli),
    ("child_sdk_c", m3_child_sdk_c),
)


def replay_public_cases(originals, provided, target, supply_ref, handoff, row, *,
                        oracle_acquisition=None, typescript_inputs=None):
    for key, consumer in NATIVE_PUBLIC_CASES:
        receipt = provided.get(key)
        if not receipt and not (consumer in (m3_builtin_capabilities, m3_typed_capabilities) and key in provided):
            continue
        result = row[key] = {"receipt": receipt}
        try:
            require(handoff.get("schema") == CI_SUPPLY, "Public case lane requires its matching Ubuntu CI supply")
            if consumer is m3_signals_cli:
                require(target in m3_signals_cli.BACKENDS, "No declared system signal route on this target")
            if consumer in (public_c_execution, m3_stream_budget_c):
                result["capture_preflight"] = consumer.preflight_lane(originals, receipt, target)
                lane = consumer.read_lane(originals, receipt)
                expected_receipt = recorded_path(lane["evidence_directory"]) / "lane.json"
                m3_checkpoint_c.bound_leaf(originals, receipt["path"], expected_receipt)
                outcomes = consumer.replay(originals, lane, supply_ref, handoff, target, result["capture_preflight"])
            elif consumer is m3_typed_capabilities:
                lane = consumer.read_lane(originals, receipt)
                expected = recorded_path(lane["evidence_directory"]) / "lane.json"
                m3_checkpoint_c.bound_file(originals, receipt, expected)
                result.update(consumer.replay(originals, lane, supply_ref, handoff, target,
                                              acquisition=oracle_acquisition, **(typescript_inputs or {})))
                continue
            elif consumer is m3_child_sdk_c:
                lane = consumer.read_lane(originals, receipt)
                outcomes = consumer.replay(originals, lane, supply_ref, handoff, target)
            else:
                lane = (consumer.read_lane(originals, receipt)
                        if consumer in (m3_builtin_capabilities, m3_package_cache_files,
                                        m3_module_format_os, m3_cjs_root_metadata)
                        else originals.read(receipt))
                expected_receipt = recorded_path(lane["evidence_directory"]) / "lane.json"
                m3_checkpoint_c.bound_file(originals, receipt, expected_receipt)
                inputs = ({"acquisition": oracle_acquisition}
                          if consumer in (m3_process_diagnostics, m3_numeric_nan_profile, m3_package_cache_files,
                                          m3_module_format_os, m3_cjs_root_metadata)
                          else {})
                outcomes = consumer.replay(originals, lane, supply_ref, handoff, target, **inputs)
            if consumer is m3_builtin_capabilities:
                result["ci"] = lane.get("ci")
            if consumer is module_format:
                result["cases"] = outcomes
            elif consumer in (m3_checkpoint_c, m3_async_files_c, m3_child_sdk_c):
                result.update(outcomes)
                outcomes = outcomes["ordinary"] | outcomes["controlled"]
            else:
                result.update(outcomes)
                group = ("contracts" if consumer in (m3_builtin_capabilities, exit_finish, m3_readline_c,
                                                     m3_stdio_c, m3_util_console_c, m3_process_diagnostics,
                                                     m3_readline_terminal, public_c_execution, m3_exception_c,
                                                     m3_resource_termination_c, m3_commander_host,
                                                     m3_event_c.SDK_LISTENERS, m3_event_c.WARNING_RETIREMENT)
                         else "controlled" if consumer in (m3_format_faults_c, m3_abort_engine_c,
                                                           m3_path_url_engine_c, m3_path_url_cli,
                                                           m3_cjs_controlled_c, m3_package_controlled_c)
                         else "ordinary")
                outcomes = outcomes[group]
            required = row["cases"]
            for case_id, outcome in outcomes.items():
                if (case_id in (m3_builtin_capabilities.DISCOVERY, m3_sync_files.WINDOWS_FILEMAP)
                        or case_id not in required["not_run"]
                        or outcome["status"] == "not_run"):
                    continue
                required["not_run"].remove(case_id)
                if outcome["status"] == "pass":
                    required["pass"].append(case_id)
                else:
                    required["nonpassing"][case_id] = outcome
        except (AttributeError, BuildError, IndexError, KeyError, OSError, RuntimeError,
                TypeError, ValueError, zipfile.BadZipFile) as error:
            result["error"] = str(error)


def verify_archived_ci_supplier(originals, handoff, recipe_sha):
    producer = originals.read(handoff["supplier"])
    recipe = producer["sdk_recipe"]
    recipe_contents = {key: value for key, value in recipe.items()
                       if key not in ("git_commit", "working_tree_dirty", "sha256")}
    require(handoff["schema"] == CI_SUPPLY
            and (producer["report_kind"], producer["scope"], producer["status"], producer["host"]["os"])
            == ("qaplet-sdk", "build", "pass", "Linux")
            and recipe["git_commit"] == handoff["source"] and recipe["working_tree_dirty"] is False
            and digest(recipe_contents) == recipe["sha256"] == handoff["recipe"] == producer["sdk"]["recipe_id"]
            == recipe_sha and producer["sdk"]["sha256"] == handoff["sdk"]
            and same(producer["package"], handoff["archive"]),
            "Invalid historical current CI Oracle supplier")


def historical_current_ci_suites(originals, handoff, target, inventory, recipe_sha):
    verify_archived_ci_supplier(originals, handoff, recipe_sha)
    historical = (PRE_STRONG_EXIT_CI_SUITES if handoff["source"] in (ROUND_16_CI_SOURCE, ROUND_20_CI_SOURCE)
                  else PRE_EXIT_FINISH_CI_SUITES)
    suites = set(current_ci_suites(target, inventory, historical))
    if handoff["source"] == ROUND_14_CI_SOURCE:
        suites.remove(DIRECTORY_MUTATIONS)
    return suites


def replay_target_oracle(originals, index_ref, target, supply_ref, handoff, inventory, row, selected_acquisition,
                         *, builtin_selected=False, expected_lock=None):
    index = originals.read(index_ref)
    require(not index.get("controlled_probe") and index.get("scope") != "controlled-runner-probe",
            "Controlled Oracle probes cannot enter formal replay")
    # Only verified historical CI recipes predate the Oracle index lock.
    legacy_index = (expected_lock is not None and expected_lock.get("lock_state") == "pinned"
                    and "input_lock" not in index)
    if expected_lock is not None and not legacy_index:
        require(index.get("input_lock") == expected_lock, "Oracle index differs from the selected SDK input lock")
    require(index["target"] == target and same(index["handoff"], supply_ref), "Oracle index target/supply differs")
    native_host(index["host"], target)
    load_supply(originals.file(index["handoff"]), originals.file(index["cli"]))
    validate_loader(originals, target, index["host"], handoff, index["loader"], index.get("loader_manifest"))
    if handoff.get("schema") in PARTIAL_SUPPLIES:
        require(same(index["acquisition"], selected_acquisition), "CI Oracle index used a different acquisition")
    scope = index.get("scope")
    require(scope in (None, CURRENT_CI_SCOPE, PLATFORM_SCOPE), "Unknown native Oracle selection scope")
    requires_directory_os = False
    archived_discovery = False
    if scope == PLATFORM_SCOPE:
        require(set(index["suites"]) == set(current_ci_suites(target, inventory, delta=True)),
                "Incomplete or unexpected platform Oracle suites")
        requires_directory_os = True
    elif scope == CURRENT_CI_SCOPE:
        recipe_sha = HISTORICAL_CURRENT_CI_RECIPES.get(handoff.get("source"))
        if recipe_sha:
            expected_suites = historical_current_ci_suites(originals, handoff, target, inventory, recipe_sha)
            scope = HISTORICAL_CURRENT_CI_SCOPE
        else:
            archived_recipe = PRE_STREAM_CI_RECIPES.get(handoff.get("source"))
            if archived_recipe and handoff.get("recipe") == archived_recipe:
                verify_archived_ci_supplier(originals, handoff, archived_recipe)
                archived_discovery = True
                expected_suites = set(current_ci_suites(target, inventory, PRE_STREAM_CI_SUITES))
            elif (archived_recipe := PRE_SYNC_FILES_CI_RECIPES.get(handoff.get("source"))) and handoff.get("recipe") == archived_recipe:
                verify_archived_ci_supplier(originals, handoff, archived_recipe)
                archived_discovery = True
                expected_suites = set(current_ci_suites(target, inventory, PRE_SYNC_FILES_CI_SUITES))
            else:
                expected_suites = set(current_ci_suites(target, inventory))
                source = handoff.get("source")
                if (source in (PRE_DARWIN_SYNC_FILES_CI_SOURCE, ROUND_38_CI_SOURCE)
                        and handoff.get("recipe") == ROUND_28_CI_RECIPE):
                    verify_archived_ci_supplier(originals, handoff, ROUND_28_CI_RECIPE)
                    archived_discovery = True
                    if source == PRE_DARWIN_SYNC_FILES_CI_SOURCE and TARGETS[target][0] == "Darwin":
                        expected_suites.remove(m3_sync_files.SUITE)
                requires_directory_os = True
        require(set(index["suites"]) == expected_suites, "Incomplete or unexpected current CI Oracle suites")
    else:
        require(set(index["suites"]) <= set(SUITES), "Unexpected Oracle suite in index")
    if legacy_index:
        require(archived_discovery or scope == HISTORICAL_CURRENT_CI_SCOPE,
                "Oracle index differs from the selected SDK input lock")
    has_unsettled_policy = "unsettled_acceptance_policy" in index
    require(not has_unsettled_policy or (target in m3_exit_finish.UNSETTLED_TARGETS
            and m3_exit_finish.SUITE in index["suites"] and scope != HISTORICAL_CURRENT_CI_SCOPE),
            "Custom unsettled acceptance policy is outside its registered Oracle selection")
    row["oracle"] = {"receipt": index_ref, "host": index["host"], "errors": {}, "extra_cases": {}}
    if scope:
        row["oracle"]["scope"] = scope
    suites = {}
    for suite_name, report in index["suites"].items():
        try:
            if (suite_name == m3_builtin_capabilities.SUITE and handoff.get("schema") in PARTIAL_SUPPLIES
                    and scope != HISTORICAL_CURRENT_CI_SCOPE):
                m3_builtin_capabilities.preflight_oracle_report(originals, index_ref, report)
            if suite_name == m3_sync_files.SUITE:
                index_path = recorded_path(index_ref["path"])
                report_path = recorded_path(report["path"])
                filename = "node-oracle-fs-sync-suite.json"
                require(index_path.name == "index.json" and report_path.name == filename,
                        "Filesystem suite name or selected index differs")
                local_index, _ = m3_checkpoint_c.bound_leaf(originals, index_ref["path"], index_path)
                m3_sync_files.preflight_file(originals, report, report_path, local_index.parent / filename,
                                             m3_sync_files.OUTPUT_LIMIT)
            suites[suite_name] = oracle_suite(originals, report, suite_name, target, supply_ref, handoff, index,
                                              selected_acquisition,
                                              historical_current_ci=scope == HISTORICAL_CURRENT_CI_SCOPE)
            if requires_directory_os and suite_name == DIRECTORY_METADATA:
                for case in m3_directory_os.applicable(target):
                    suites[suite_name].setdefault(case, {"status": "not_run", "reason": "Missing Directory OS original"})
        except (OSError, ValueError, KeyError, TypeError, tarfile.TarError, zipfile.BadZipFile) as error:
            row["oracle"]["errors"][suite_name] = str(error)
    builtin = suites.get(m3_builtin_capabilities.SUITE, {})
    discovery = builtin.get("04-builtin-common")
    frozen_discovery = discovery and (archived_discovery or discovery.get("historical_builtin"))
    if frozen_discovery and builtin_selected:
        row["oracle"]["builtin_discovery"] = {**discovery, "historical_builtin": True}
    elif discovery and not frozen_discovery:
        row["oracle"]["builtin_discovery"] = discovery
    missing = builtin.get(m3_builtin_capabilities.MISSING)
    if missing and not missing.get("historical_builtin"):
        row["oracle"]["builtin_missing"] = missing
    filesystem = suites.get(m3_sync_files.SUITE, {})
    if m3_sync_files.WINDOWS_FILEMAP in filesystem:
        row["oracle"]["windows_filemap"] = filesystem[m3_sync_files.WINDOWS_FILEMAP]
    required = row["cases"]
    for case_id in required["not_run"][:]:
        contract = inventory["cases"][case_id]
        route = contract["route"]
        historical_discovery = case_id == m3_builtin_capabilities.DISCOVERY and frozen_discovery and not builtin_selected
        if (not route or route["suite"] not in suites or contract.get("c_route")
                or contract.get("native_route") and not historical_discovery):
            continue
        cases = suites[route["suite"]]
        if case_id in (m3_exit_finish.UNSETTLED_CASE, m3_inherit_pipe.CASE) and case_id not in cases:
            # Archived suites precede the two targeted native observations.
            continue
        if route["suite"] == CHECKPOINTS_ORACLE and case_id not in cases:
            # The byte-bound original seven-case suite cannot attest the additions.
            continue
        if (case_id in m3_package_cli.CASES or case_id in m3_directory_os.CASES
                or case_id in m3_sync_files.WINDOWS_FIXTURES
                or case_id in (m3_path_url_cli.WINDOWS, *m3_path_url_cli.UNC_CASES)) and case_id not in cases:
            # Historical or partial receipts can lack these supplemental executions.
            continue
        if case_id in m3_module_format_cli.ROUTES and all(name not in cases for name in route["cases"]):
            # Historical receipts attest their original module format cases.
            continue
        results = {name: cases[name] for name in route["cases"]}
        statuses = {item["status"] for item in results.values()}
        if (route["suite"] == m3_stream_oracle.SUITE or case_id in m3_directory_os.CASES) and (
                "not_run" in statuses and statuses <= {"pass", "not_run"}):
            continue
        required["not_run"].remove(case_id)
        if has_unsettled_policy and case_id == m3_exit_finish.UNSETTLED_CASE and route == {
                "suite": m3_exit_finish.SUITE, "cases": [case_id]}:
            acceptance = m3_exit_finish.unsettled_acceptance(target, results[case_id])
            if acceptance:
                required.setdefault("accepted_differences", {})[case_id] = acceptance
                row["oracle"]["unsettled_acceptance_policy"] = index["unsettled_acceptance_policy"]
                continue
        if statuses == {"pass"} and case_id != m3_exit_finish.UNSETTLED_CASE:
            required["pass"].append(case_id)
        else:
            required["nonpassing"][case_id] = results
    mapped = {case_id for case in inventory["cases"].values() if case["route"] for case_id in case["route"]["cases"]}
    row["oracle"]["extra_cases"] = {name: {key: value for key, value in item.items() if key != "historical_builtin"}
                                    for cases in suites.values() for name, item in cases.items()
                                    if name not in mapped or (name == m3_builtin_capabilities.MISSING and item.get("historical_builtin"))}
    inherited_pipe = suites.get(CHILD_PROCESS, {}).get(m3_inherit_pipe.CASE)
    if inherited_pipe:
        row["oracle"]["inherit_pipe"] = inherited_pipe
    package_warnings = {name: item["warning"] for name, item in suites.get(PACKAGE_RESOLUTION, {}).items()
                        if "warning" in item}
    if package_warnings:
        row["oracle"]["package_warnings"] = package_warnings
    format_warnings = {name: item["warning"] for name, item in suites.get(MODULE_FORMAT, {}).items()
                       if "warning" in item}
    if format_warnings:
        row["oracle"]["module_format_warnings"] = format_warnings
    expected_differences = {name: item for cases in suites.values() for name, item in cases.items()
                            if item.get("comparison_status") == "expected_difference"}
    if expected_differences:
        row["oracle"]["expected_differences"] = expected_differences
    row["oracle"]["replayed_suites"] = {suite: {name: item["status"] for name, item in cases.items()}
                                        for suite, cases in suites.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    inventory = sub.add_parser("catalog")
    inventory.add_argument("--report", required=True, type=Path)
    oracle = sub.add_parser("oracle", aliases=["run-oracle"])
    oracle.add_argument("--target", required=True, choices=TARGETS)
    for name in ("handoff", "cli", "cache", "acquisition", "output-dir"):
        oracle.add_argument("--" + name, required=True, type=Path)
    oracle.add_argument("--loader", type=Path)
    oracle.add_argument("--loader-manifest", type=Path)
    oracle.add_argument("--suite", action="append", choices=SUITES)
    oracle.add_argument("--platform-delta", action="store_true")
    oracle.add_argument("--current-ci", action="store_true", help="Run the complete current native CI selection")
    oracle.add_argument("--controlled-probe", action="store_true",
                        help="Use a frozen dev.py workflow.json as --handoff, never formal CI evidence")
    oracle.add_argument("--path-map", action="append", default=[], help="Probe only, map producer paths FROM=TO")
    oracle.add_argument("--timeout", type=float, default=ORACLE_TIMEOUT)
    oracle.add_argument("--max-output-bytes", type=int, default=ORACLE_OUTPUT_LIMIT)
    replay = sub.add_parser("evaluate")
    replay.add_argument("--selection", required=True, type=Path,
                        help="Native receipt selection. Commander and Clack require their lane.json plus "
                             "independent oracle_acquisition and npm_acquisition references.")
    replay.add_argument("--report", required=True, type=Path)
    replay.add_argument("--path-map", action="append", default=[])
    replay.add_argument("--endurance-driver", type=Path, help="Select a reviewed original collection driver")
    args = parser.parse_args()
    try:
        if args.action == "catalog":
            require(not args.report.exists(), "Catalog output already exists")
            write_json(args.report, catalog())
            return 0
        if args.action == "evaluate":
            return evaluate(args)
        require(math.isfinite(args.timeout) and args.timeout > 0 and args.max_output_bytes > 0,
                "Execution and output budgets must be positive")
        return collect_oracle(args)
    except (OSError, ValueError, KeyError, TypeError, IndexError, BuildError, zipfile.BadZipFile) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
