#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Risk-directed CI selection; plans are never execution evidence."""
import argparse
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import sys
from typing import NamedTuple

import ci_profiles
from arm64_guest import SDK_64K_RUN_TIMEOUT
from workflow_support import git_read, identity, now, parse_evidence_json, read_json, write_json

ROOT = Path(__file__).resolve().parents[1]
NATIVE = [
    {"runner": "ubuntu-24.04", "os": "Linux", "arch": "x86_64"},
    {"runner": "windows-2022", "os": "Windows", "arch": "x86_64"},
    {"runner": "macos-15-intel", "os": "Darwin", "arch": "x86_64"},
    {"runner": "macos-15", "os": "Darwin", "arch": "aarch64"},
    {"runner": "ubuntu-24.04-arm", "os": "Linux", "arch": "aarch64"},
]
# Darwin x86_64 remains declared in every plan. It is represented explicitly
# in evidence while its native runner is temporarily outside the required gate.
ACTIVE_NATIVE = [row for row in NATIVE if row["runner"] != "macos-15-intel"]
DISABLED_NATIVE_TARGET = "darwin-x64"
DISABLED_NATIVE_RUNNER = "macos-15-intel"
DISABLED_NATIVE_REASON = "temporarily disabled"
DISABLED_NATIVE_RESTORE_TASK = "macos-intel-native-recovery"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


class HostContract(NamedTuple):
    milestone: str
    pattern: str
    dependencies: frozenset
    required: frozenset


FAST_CONTRACTS = {
    "qjb-store": HostContract("M5", "test_qjb*.py", frozenset({"modules", "files", "applications"}), frozenset({
        "test_qjb.QjbContract.test_cli_pack_inspect_verify",
        "test_qjb.QjbContract.test_locked_package_closure",
        "test_qjb.QjbContract.test_locked_directory_matches_prepared_tree",
        "test_qjb.QjbContract.test_locked_directory_cache_alias_and_combined_limits",
        "test_qjb.QjbContract.test_locked_directory_rejects_overlap_shadowing_and_combined_budget",
        "test_qjb.QjbContract.test_portable_preflight_is_opt_in_and_checks_integrity_first",
        "test_qjb.QjbContract.test_portable_preflight_reports_declared_requirements",
        "test_qjb.QjbContract.test_locked_package_cleanup_before_publish",
        "test_qjb.QjbContract.test_locked_package_bad_metadata",
        "test_qjb.QjbContract.test_locked_package_refusals_preserve_output",
        "test_qjb.QjbContract.test_deterministic_cjs_and_nested_package",
        "test_qjb.QjbContract.test_output_directory_identities",
        "test_qjb.QjbContract.test_scan_directory_budget_is_independent_of_member_count",
        "test_qjb.QjbContract.test_total_includes_only_stored_manifest_bytes",
        "test_qjb.QjbContract.test_entry_never_accepts_archive_prefix",
        "test_qjb.QjbContract.test_sigterm_cleans_up_before_publication",
        "test_qjb.QjbContract.test_reject_bad_file_both_cli_modes",
        "test_qjb.QjbContract.test_manifest_input_and_fail_closed",
        "test_qjb.QjbContract.test_bounded_reads_and_no_extraction",
        "test_qjb.QjbContract.test_limits_and_failure_atomicity",
        "test_qjb.QjbContract.test_ambiguous_assets_root_and_reserved_metadata",
        "test_qjb.QjbContract.test_unicode_entry_on_ascii_console",
        "test_qjb.QjbContract.test_source_modified_between_passes",
        "test_qjb.QjbContract.test_source_links_rejected",
        "test_qjb.QjbRejection.test_end_and_headers",
        "test_qjb.QjbRejection.test_unsafe_names_and_collisions",
        "test_qjb.QjbRejection.test_aggregate_and_individual_limits_before_payload_reads",
        "test_qjb.QjbRejection.test_matching_but_incorrect_crc",
        "test_qjb.QjbRejection.test_invalid_build_info_with_updated_index",
        "test_qjb.QjbRejection.test_valid_crc_does_not_replace_sha256",
        "test_qjb.QjbRejection.test_invalid_manifest_with_consistent_index_and_crc",
        "test_qjb_index.QjbIndex.test_real_offsets_and_bytes",
        "test_qjb_index.QjbIndex.test_crc_on_requested_bytes_only",
        "test_qjb_index.QjbIndex.test_store_limits_are_independent_of_physical_allocation",
        "test_qjb_index.QjbIndex.test_frame_disagreements",
        "test_qjb_index.QjbIndex.test_unsafe_or_ambiguous_names",
        "test_qjb_mount.QjbMount.test_scoped_read_and_denials",
        "test_qjb_mount.QjbMount.test_bounded_range_and_whole_member_crc",
        "test_qjb_mount.QjbMount.test_range_at_store_member_limit",
        "test_qjb_embed.QjbEmbed.test_store_preserves_slices_and_resources",
        "test_qjb_embed.QjbEmbed.test_input_aliases_and_occupied_resource",
        "test_qjb_embed.QjbEmbed.test_reject_input_changed_after_verify",
        "test_qjb_embed.QjbEmbed.test_reject_damaged_host_resource",
        "test_qjb_embed.QjbEmbed.test_input_close_failure_preserves_old_output",
        "test_qjb_embed.QjbEmbed.test_probe_retains_each_invocation_across_recheck",
        "test_qjb_embed.QjbEmbed.test_distinct_valid_cwd_decoys",
        "test_qjb_embed.QjbEmbed.test_corrupt_only_named_resource_with_identical_earlier_member",
        "test_qjb_embed.QjbEmbed.test_bad_inputs_and_failed_publication_preserve_old_output",
        "test_qjb_offsets.QjbOffsets.test_inspect_embedded_without_external_package",
        "test_qjb_offsets.QjbOffsets.test_embedded_checks_both_layers_before_output",
        "test_qjb_offsets.QjbOffsets.test_physical_windows_and_local_extra",
        "test_qjb_offsets.QjbOffsets.test_member_reread_detects_late_difference",
        "test_qjb_offsets.QjbOffsets.test_reject_invalid_or_different_package",
        "test_qjb_offsets.QjbOffsets.test_reject_overlapping_host_members",
        "test_qjb_offsets.QjbOffsets.test_reject_outer_resource_and_header_mismatch",
        "test_qjb_offsets.QjbOffsets.test_reject_non_file_and_invalid_slices",
        "test_qjb_sha256.QjbDigest.test_lock_and_isolated_snapshot",
        "test_qjb_sha256.QjbDigest.test_reject_shadow_and_false_results",
        "test_qjb_sha256.QjbDigest.test_vector_coverage",
        "test_qjb_sha256.QjbDigest.test_retained_captures",
        "test_qjb_sha256.QjbDigest.test_late_changes_fail_the_combined_result",
        "test_qjb_native.NativeEvidence.test_missing_source_is_not_a_rejected_package",
        "test_qjb_native.NativeEvidence.test_retained_matrix_and_raw_bytes",
        "test_qjb_native.NativeEvidence.test_final_store_check_uses_retained_files",
    })),
}


def case_ids(suite):
    import unittest
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from case_ids(test)
        else:
            yield test.id()


def required_suite(loader, tests, pattern, *, module=None):
    """unittest load_tests hook for the selected modules in Ubuntu make check."""
    import platform
    import unittest

    if sys.platform != "linux" or platform.freedesktop_os_release().get("ID") != "ubuntu":
        return tests

    # Bind the required IDs to this actual discovery. Keep unittest -k usable
    # for focused developer diagnostics, which never grant qualification.
    ids = list(case_ids(tests))
    require(len(ids) == len(set(ids)), "Duplicate case in " + str(module))
    if module and not loader.testNamePatterns:
        mandatory = {name for contract in FAST_CONTRACTS.values() for name in contract.required
                     if name.partition(".")[0] == module}
        missing = mandatory - set(ids)
        require(not missing, "Required cases missing: " + ", ".join(sorted(missing)))

    class CheckedModule(unittest.TestSuite):
        def run(self, result, debug=False):
            # Forward the result, including class and module fixture state, to
            # the existing runner. A skipped setUpClass has no case result.
            remaining = set(ids)

            class Successes:
                def __getattr__(self, name):
                    return getattr(result, name)

                def __setattr__(self, name, value):
                    setattr(result, name, value)

                def addSuccess(self, test):
                    remaining.discard(test.id())
                    result.addSuccess(test)

            super().run(Successes(), debug)
            if remaining and result.wasSuccessful() and not debug:
                raise ValueError("Required host cases did not pass: " + ", ".join(sorted(remaining)))
            return result

    return CheckedModule(tests)


def native_targets(path):
    value = read_json(path)
    declared = value["native_matrix"]["include"]
    rows = value.get("native_execution_matrix", {"include": declared})["include"]
    require(value.get("report_kind") == "ci-tier-plan" and value.get("status") == "pass" and
            value.get("run_cross") is True and rows, "Actual selected Cross plan required")
    require(all(row.get("target") in M3_TARGETS and row.get("required") is True and
                row.get("status") == "selected" for row in rows) and
            len({row["runner"] for row in rows}) == len(rows),
            "Selected native targets must be unique declared OS/architectures")
    require(all(row.get("target") in M3_TARGETS for row in declared) and
            any(row.get("target") == DISABLED_NATIVE_TARGET and row.get("required") is False and
                row.get("status") == "not_run" for row in declared),
            "Declared native matrix must retain the disabled macOS Intel evidence row")
    require(not value["run_full"] or {row["target"] for row in declared} == set(M3_TARGETS),
            "Full cannot narrow the declared native matrix")
    return [(row["os"], row["arch"]) for row in rows]


SUPPORT_JOBS = ("foundation", "svc-job", "svc-scm")


def support_jobs(plan):
    scopes = plan["workflow_scope"]
    jobs = [name for name in SUPPORT_JOBS if scopes[name.replace("-", "_")]]
    if scopes["workflow_tools"] and not plan["run_cross"] and "foundation" not in jobs:
        jobs.append("foundation")
    return jobs


def native_plan_row(target, row):
    """Return the declared platform row and its admission/evidence state."""
    result = {"target": target, **row}
    if row["runner"] == DISABLED_NATIVE_RUNNER:
        result.update(status="not_run", required=False,
                      reason=DISABLED_NATIVE_REASON,
                      restore_task=DISABLED_NATIVE_RESTORE_TASK)
    else:
        result.update(status="selected", required=True)
    return result


def native_plan_rows(targets, *, execution=False):
    rows = [native_plan_row(target, row) for target, row in zip(M3_TARGETS, NATIVE)
            if target in targets]
    return [row for row in rows if row["required"]] if execution else rows


M3_GROUPS = ("engine", "modules", "files", "buffer-stream", "process", "terminal", "sdk",
             "applications", "endurance")
M3_TARGETS = ("linux-x64", "win-x64", "darwin-x64", "darwin-arm64", "linux-arm64")
ACTIVE_M3_TARGETS = tuple(target for target, row in zip(M3_TARGETS, NATIVE) if row in ACTIVE_NATIVE)
SDK_PLAN_ARGS = " --validation-profile \"${{ needs.tier-plan.outputs.validation_profile }}\" --plan-id \"${{ needs.tier-plan.outputs.plan_id }}\""
PROFILE_OUTPUTS = ("validation_profile", "scope", "policy_version")
M3_OUTPUTS = PROFILE_OUTPUTS + ("run_crypto", "run_installer", "plan_id", "m3_mode", "m3_matrix", "m3_groups")
TIER_OUTPUTS = PROFILE_OUTPUTS + ("m3_mode", "tier", "run_fast", "run_cross", "run_full", "run_cli", "write_cache",
                "native_matrix", "native_execution_matrix", "cache_key", "workflow_scope", "plan_id")
WINDOWS_PATHS = {"tests/native/sdk_process_winchild.c", "scripts/m2_process_pe.py",
                 "src/node_files_windows.inc", "src/node_file_remove_windows.inc"}
DOCUMENTATION = {"README.md", "CHANGELOG.md", "docs/INDEX.md", "GLOSSARY.md", "AGENTS.md"}
ROADMAP = "docs/plans/qaplet-release-roadmap.md"


def documentation(path):
    if re.search(r"(?:^|[./_-])(?:licen[cs](?:es?|ing)|copyright|copying|notices?|third.party|sbom|security|sdk|"
                 r"contracts?|manifests?|releases?|recipes?|build|abi|attestations?|executable)(?:[./_-]|$)", path, re.I):
        return False
    return (path in DOCUMENTATION or
            re.fullmatch(r"README\.[a-z]{2}(?:-[A-Za-z0-9]{2,8})*\.md", path) is not None or
            re.fullmatch(r"\.scratch/[^/]+/(?:README|map)\.md", path) is not None or
            path.startswith(("docs/guides/", "docs/notes/", "docs/tutorials/", "docs/adr/")) and path.endswith(".md"))


def event_inputs(args, payload):
    def revision(value):
        require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value),
                "Actual diff unavailable; refuse to downgrade unknown risk")
        return value

    event = {}
    default = payload.get("repository", {}).get("default_branch")
    if default is not None:
        require(isinstance(default, str), "Invalid repository default branch")
        event["repository"] = {"default_branch": default}
    if args.event_name == "workflow_dispatch":
        inputs = payload.get("inputs", {})
        require(isinstance(inputs, dict), "Invalid workflow inputs")
        require(inputs.get("workload") in (None, "native", "native-and-soak"), "Unknown M3 workload")
        require(inputs.get("tier", "cross") in ci_profiles.MANUAL, "Unknown manual tier")
        event["inputs"] = {key: inputs[key] for key in ("tier", "workload") if inputs.get(key) is not None}
    elif not args.changed_paths and args.event_name == "pull_request":
        event["pull_request"] = {side: {"sha": revision(payload["pull_request"][side]["sha"])}
                                 for side in ("base", "head")}
    elif not args.changed_paths and args.event_name == "push":
        if not args.ref.startswith("refs/tags/") or "before" in payload or "after" in payload:
            event.update({key: revision(payload.get(key)) for key in ("before", "after")})
    if args.event_name == "pull_request":
        labels = payload.get("pull_request", {}).get("labels", [])
        if any(label["name"].lower() == "ci:full-replay" for label in labels):
            event.setdefault("pull_request", {})["labels"] = [{"name": "ci:full-replay"}]
    return event


def branch_base(event, ref, after):
    default = event.get("repository", {}).get("default_branch")
    if default and ref.startswith("refs/heads/") and ref != "refs/heads/" + default:
        try:
            base = git_read(ROOT, "merge-base", "--all", "refs/remotes/origin/" + default, after).decode().strip()
            if re.fullmatch("[0-9a-f]{40}", base):
                return base
        except ValueError:
            pass
    return "0" * 40  # No unique fork point. Retain the conservative whole-tree selection.


def narrative_roadmap(base, after):
    # Release identity, manifest example and qualification policy are protected together.
    def policy(revision):
        text = git_read(ROOT, "show", revision + ":" + ROADMAP).decode()
        start, end = "\n## 11. ", "\n## 13. "
        m2, preview = "\n#### R1-03 ", "\n#### R1-04 "
        if all(text.count(mark) == 1 for mark in (m2, preview, start, end)) and (
                text.index(m2) < text.index(preview) < text.index(start) < text.index(end)):
            return text[text.index(m2):text.index(preview)], text[text.index(start):text.index(end)]
    original = policy(base)
    return original is not None and original == policy(after)


def raw_changes(base, after):
    data = git_read(ROOT, "diff", "--no-renames", "--raw", "--no-abbrev", "-z", base, after, "--")
    fields = data.decode().split("\0")[:-1]
    require((not data or data.endswith(b"\0")) and len(fields) % 2 == 0, "Incomplete Git diff")
    return dict(zip(fields[1::2], fields[::2]))


def imported_changes(before, after, ref, event):
    """Exclude only exact main deltas brought into an existing topic by a two-parent sync."""
    default = event.get("repository", {}).get("default_branch")
    if not default or not ref.startswith("refs/heads/") or ref == "refs/heads/" + default:
        return {}
    try:
        parents = git_read(ROOT, "rev-list", "--parents", "-n1", after).decode().split()[1:]
        if len(parents) == 2:
            topic, upstream = parents
            git_read(ROOT, "merge-base", "--is-ancestor", before, topic)
            git_read(ROOT, "merge-base", "--is-ancestor", upstream, "refs/remotes/origin/" + default)
            fork = git_read(ROOT, "merge-base", "--all", before, upstream).decode().strip()
            if re.fullmatch("[0-9a-f]{40}", fork):
                return raw_changes(fork, upstream)
    except ValueError:
        pass
    return {}


def changed_paths(args, event, retained_base=None):
    imported = []
    base = None
    narrative = False
    deleted = []
    added = []
    if args.changed_paths:
        paths = read_json(args.changed_paths)
    elif args.event_name == "pull_request" or (args.event_name == "push" and not args.ref.startswith("refs/tags/")):
        pull = args.event_name == "pull_request"
        if pull:
            before, after = (event["pull_request"][side]["sha"] for side in ("base", "head"))
        else:
            before, after = event["before"], event["after"]
        if not pull and before == "0" * 40:
            before = retained_base or branch_base(event, args.ref, after)
            require(re.fullmatch("[0-9a-f]{40}", before), "Invalid replay base")
        base = git_read(ROOT, "merge-base", before, after).decode().strip() if pull else before
        if base == "0" * 40:
            paths = git_read(ROOT, "ls-tree", "-r", "--name-only", "-z", after).decode().split("\0")
            added = [path for path in paths if path]
        else:
            changes = raw_changes(base, after)
            upstream = {} if pull or event["before"] == "0" * 40 else imported_changes(base, after, args.ref, event)
            paths = []
            for path, header in changes.items():
                old, new, _, _, status = header.split()
                if (old in (":000000", ":100644") and new == "100644" and status in ("A", "M")
                        and upstream.get(path) == header):
                    imported.append(path)
                    continue
                paths.append(path)
                if status == "A":
                    added.append(path)
                if status not in ("A", "M") or new != "100644" or old not in (":000000", ":100644"):
                    deleted.append(path)  # Includes type and executable-mode changes.
                elif path == ROADMAP and status == "M":
                    narrative = narrative_roadmap(base, after)
    else:
        paths = []
    require(isinstance(paths, list) and all(isinstance(path, str) for path in paths), "Changed paths must be a JSON string array")
    paths = sorted(set(path for path in paths if path))
    require(all(not path.startswith(("/", "\\")) and ".." not in path.replace("\\", "/").split("/") for path in paths), "Invalid changed path")
    return paths, sorted(deleted), sorted(added), base, narrative, sorted(imported)


def node_groups(path):
    if path.startswith(("src/node_path", "src/node_url", "src/node_file")):
        return {"files", "modules", "buffer-stream", "endurance"}
    if path.startswith(("src/node_buffer", "src/node_stream", "src/node_child_process", "src/node_process")):
        return {"buffer-stream", "process", "terminal", "endurance"}
    if path.startswith(("src/node_readline", "src/cli_console")):
        return {"terminal", "process", "buffer-stream", "applications", "endurance"}
    if path.startswith(("src/node_module", "src/node_package", "src/cjs", "tests/fixtures/modules/")):
        return {"modules", "files", "applications"}
    if path.startswith(("src/node_events", "src/node_abort", "src/node_exit", "src/node_timers", "src/node_util")):
        return {"engine", "process", "terminal", "endurance"}
    return set()


from ci_preview import INPUTS as CRYPTO_INPUTS, NATIVE as CRYPTO_NATIVE, installer_input


def classify(paths):
    """Admission risk is independent of the requested feedback workload."""
    groups = set()
    scopes = dict.fromkeys(("m0", "foundation", "svc_scm", "svc_job", "workflow_tools"), False)
    rank, reasons, windows_only = 0, [], bool(paths)
    shared = {"scripts/build_ape.py", "scripts/ape_helpers.py", "scripts/native_toolchain.py",
              "scripts/input_lock.py", "scripts/nightly_toolchain.py", "scripts/fetch_locked_toolchain.py",
              "scripts/workflow_support.py", "scripts/evidence.py", "scripts/foundation.py", "scripts/startup.py"}
    private_scm = {"apps/svc/probes/scm_main.c", "apps/svc/probes/scm_callbacks.c", "apps/svc/probes/scm_abi.h",
                   "scripts/svc_scm.py", "scripts/svc_scm_windows.py", "tests/contracts/test_svc_scm.py"}
    private_job = {"apps/svc/probes/job_probe.c", "scripts/svc_job.py", "scripts/svc_job_windows.py",
                   "tests/contracts/test_svc_job.py", "tests/contracts/fixtures/svc-job-missing-export.json"}
    native_sources = {"src/" + name for name in ("work.c", "values.c", "timers.c", "runtime_internal.h", "runtime.c",
        "process.c", "loop.c", "io_internal.h", "io.c", "host_module.c", "execution.c", "events.c", "cli.c")}
    for path in paths:
        if documentation(path):
            continue
        windows_only &= path in WINDOWS_PATHS
        affected = node_groups(path)
        if path.startswith(".github/") or path in shared or path in ("examples/SDK-README.md", "scripts/ci_tiers.py", "Makefile") or path.startswith(
                ("toolchains/", "patches/", "guests/", "third_party/")):
            scopes = dict.fromkeys(scopes, True)
            rank = max(rank, 3)
            reasons.append("toolchain/build/ABI dependency")
            groups.update(("engine", "sdk"))
        elif path in CRYPTO_INPUTS or path in ("src/builtins.json", "scripts/embed_builtins.py"):
            scopes["m0"] = True
            groups.update(("engine", "modules", "buffer-stream"))
            rank = max(rank, 3 if path == "scripts/embed_builtins.py" else 2 if path == "src/builtins.json" else 1)
            reasons.append("registered optional application or builtin infrastructure")
        elif path in CRYPTO_NATIVE or path in ("src/crypto_sha256.c", "src/crypto_sha256.h", "src/modules.c"):
            scopes["m0"] = True
            rank = 3
            groups.update(("engine", "modules", "sdk", "endurance"))
            reasons.append("native hash ownership or shared module registration")
        elif path in private_scm:
            scopes["svc_scm"] = True
        elif path in private_job:
            scopes["svc_job"] = True
        elif path == "tests/contracts/test_foundation.py":
            scopes["foundation"] = True
        elif path.startswith(("tests/native/", "tests/fixtures/modules/")):
            # Individual native probes and module cases can require the full CLI consumer.
            # A targeted group with a similar name does not prove fixture execution.
            scopes["m0"] = True
            rank = 3
            groups.update(("process", "sdk", "modules", "applications"))
            reasons.append("native or SDK fixture requires its original consumer")
        elif affected and (ROOT / path).is_file() and path.endswith((".js", ".inc", ".c", ".h")):
            scopes["m0"] = True
            groups.update(affected)
            rank = max(rank, 2 if path.endswith((".inc", ".c")) or path.endswith(".h") and not path.endswith("_source.h") else 1)
            reasons.append("Node capability dependencies")
        elif path in ("src/execution.c", "src/values.c"):
            scopes["m0"] = True
            groups.update(("engine", "sdk"))
            reasons.append("shared execution or value ownership")
            rank = 3
        elif path.startswith("include/"):
            scopes["m0"] = True
            rank = max(rank, 3)
            reasons.append("public SDK header: ABI safety requires Full")
            groups.update(("engine", "sdk"))
        elif path in ("src/process.c", "src/work.c", "src/loop.c", "src/runtime.c", "src/runtime_internal.h",
                      "src/io_internal.h", "src/io.c", "src/node_resources.c", "src/node_resources.h"):
            scopes["m0"] = True
            groups.update(("process", "sdk", "endurance"))
            rank = 3
            reasons.append("shared native resource ownership")
        elif path in ("src/cli.c", "tests/fixtures/node-stdio/windows-cli.mjs"):
            scopes["m0"] = True
            groups.update(("engine", "process", "terminal", "endurance"))
            rank = max(rank, 1)
            reasons.append("CLI console and child I/O")
        elif path in native_sources:
            scopes["m0"] = True
            rank = max(rank, 2)
            reasons.append("native OS behavior")
            groups.update(("process", "sdk", "endurance"))
            if path == "src/host_module.c":
                groups.update(("modules", "files", "applications"))
        elif path.startswith("examples/"):
            scopes["m0"] = True
            groups.update(("modules", "applications"))
            rank = max(rank, 1)
        elif path.startswith(("scripts/", "tests/contracts/", ".github/workflows/")) or path in ("Makefile", ".gitignore"):
            scopes["workflow_tools"] = True
            scopes["m0"] = True
            rank = max(rank, 3)
            reasons.append("verification/tooling contract")
            groups.update(("engine", "sdk", "files"))
        else:
            scopes = dict.fromkeys(scopes, True)
            rank = 3
            reasons.append("unknown change risk")
            groups.update(("engine", "sdk"))
    modules = {path.removesuffix(".js").removesuffix("_source.h") for path in paths
               if path.startswith("src/") and path.endswith((".js", "_source.h"))}
    if len(modules) > 1:
        rank = max(rank, 2)
        reasons.append("multiple embedded modules")
    return rank, scopes, sorted(set(reasons)), windows_only, groups


def plan(args, *, allow_replay=False):
    name, ref = args.event_name, args.ref
    commit = getattr(args, "commit", None) or os.environ.get("GITHUB_SHA")
    source = read_json(args.event_json)
    retained = source.get("report_kind") == "ci-tier-plan"
    if retained:
        require(allow_replay and os.environ.get("GITHUB_ACTIONS") != "true",
                "Retained plans are only valid for local replay")
        require(source.get("status") == "pass" and source.get("event") == name and source.get("ref") == ref
                and isinstance(source.get("event_inputs"), dict), "Matching original plan with event inputs required")
        commit = commit or source["commit"]
        require(commit == source["commit"], "Retained plan commit mismatch")
    require(commit is None or isinstance(commit, str) and re.fullmatch("[0-9a-f]{40}", commit), "Invalid tested commit")
    event = event_inputs(args, source["event_inputs"] if retained else source)
    result = decision(args, event, commit, source.get("diff_base") if retained else None)
    if (os.environ.get("GITHUB_ACTIONS") == "true" and not args.changed_paths
            and str(args.event_json) == os.environ.get("GITHUB_EVENT_PATH")):
        require(commit and commit == os.environ.get("GITHUB_SHA"), "Wrong event revision")
        context = {k: os.environ.get(k) for k in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_REPOSITORY")}
        require(all(context.values()), "Missing run identity")
        require(git_read(ROOT, "rev-parse", "HEAD").decode().strip() == commit, "Wrong CI checkout")
        if name == "pull_request":
            parents = git_read(ROOT, "show", "-s", "--format=%P", commit).decode().split()
            require(parents == [event["pull_request"][k]["sha"] for k in ("base", "head")], "Unexpected PR parents")
        if name == "push" and event.get("after"):
            require(commit == event["after"], "Wrong push checkout")
        if result["m3_mode"] == "targeted":
            repo_id = source["repository"]["id"]
            head = source.get("pull_request", {}).get("head")
            require(str(repo_id) == os.environ["GITHUB_REPOSITORY_ID"]
                    and source["repository"]["full_name"] == context["GITHUB_REPOSITORY"],
                    "Targeted event repository differs from runner")
            context.update(repository_id=repo_id, head_repository_id=head["repo"]["id"] if head else repo_id,
                           head_branch=head["ref"] if head else re.sub("^refs/(heads|tags)/", "", ref))
        result["run_context"] = dict(context, tree=git_read(ROOT, "rev-parse", "HEAD^{tree}").decode().strip())
    elif retained and "run_context" in source:
        context = source["run_context"]
        require(isinstance(context, dict) and commit and git_read(
            ROOT, "rev-parse", "HEAD").decode().strip() == commit and
            context.get("tree") == git_read(ROOT, "rev-parse", "HEAD^{tree}").decode().strip(),
            "Retained plan requires its exact tested checkout and tree")
        require(all(re.fullmatch("[1-9][0-9]*", context.get(k, "")) for k in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"))
                and context.get("GITHUB_REPOSITORY"), "Missing retained run identity")
        result["run_context"] = context
    result["plan_id"] = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
    if retained:
        require(result["plan_id"] == source.get("plan_id"), "Recomputed plan_id differs from retained plan")
    result["planned_at"] = now()
    return result


def decision(args, event, commit, retained_base=None):
    name, ref = args.event_name, args.ref
    paths, deleted, added, base, narrative, imported = changed_paths(args, event, retained_base)
    sensitive = [path for path in paths if not documentation(path) and not (narrative and path == ROADMAP)]
    risk, scopes, risks, windows_only, groups = classify(sensitive)
    replay = name == "pull_request" and any(label["name"].lower() == "ci:full-replay"
                                            for label in event.get("pull_request", {}).get("labels", []))
    manual = name == "workflow_dispatch"
    tag = name == "push" and ref.startswith("refs/tags/")
    if base == "0" * 40 or deleted or set(added).intersection(sensitive) or (not paths and name in ("push", "pull_request") and not tag):
        risk, scopes, windows_only = 3, dict.fromkeys(scopes, True), False
        risks.append("added, deleted, renamed, type changed or empty diff")
        groups.update(("sdk", "engine"))
    installer = (name == "pull_request" and any(map(installer_input, sensitive))) or (
        manual and event["inputs"].get("tier") == "qualification")
    if installer:
        scopes["m0"] = True
        groups.update(("engine", "applications"))
        windows_only = False
    if replay:
        scopes["m0"] = True
        risk, windows_only = 3, False
        risks.append("explicit full PR replay")
    admission = ("full" if risk == 3 else "development-full" if risk == 2 else
                 "cross" if scopes["m0"] else "none")
    reason = ", ".join(risks) or "ordinary scoped change"
    if tag or name == "schedule":
        stage = "release" if tag else "scheduled"
        tier = admission = "full"
        reason = "scheduled or release candidate Full"
        scopes["m0"] = True
        windows_only = False
        mode = "functional" if tag else "native"
    elif name == "pull_request":
        stage = "integration"
        tier = {3: "full", 2: "cross"}.get(risk, "integration") if scopes["m0"] else "fast"
        mode = "functional" if risk == 3 else "targeted"
        if tier == "integration":
            admission = "integration"
            groups.update(("engine", "endurance"))
    elif name == "push":
        stage = "development"
        tier = "fast"
        mode = "none"  # Push runs Fast only. The PR owns the supplied M3 matrix.
    elif manual:
        inputs = event["inputs"]
        workload = inputs.get("workload")
        requested = inputs.get("tier", "cross")
        candidate = workload == "native-and-soak"
        stage = "candidate" if candidate else "diagnostic"
        tier = ("full" if candidate or risk == 3 or requested in ("functional-full", "qualification") else
                "cross" if requested == "development-full" else requested)
        admission = "full"
        mode = "extended" if candidate else "targeted" if tier != "full" and requested in ("fast", "integration", "development-full") else "native"
        if requested == "qualification" and not candidate:
            mode = "functional"
        reason = "explicit qualification" if candidate else "diagnostic only; no proven admission diff"
        scopes = dict.fromkeys(scopes, True)
        groups.update(("engine", "sdk"))
        windows_only = False
    else:
        raise ValueError("Unsupported CI event: " + name)
    docs = bool(not replay and base != "0" * 40 and paths and not sensitive and not deleted and (name == "pull_request" or name == "push" and not tag))
    if docs:
        reason = "Documentation only: no product inputs or protected policy changes"
    dev_full = tier == "cross" and mode == "targeted"
    if not scopes["m0"]:
        mode = "none"
    elif manual and mode == "targeted":
        groups.update(("engine", "endurance"))
    if dev_full:
        groups = set(M3_GROUPS)
        windows_only = False
    all_native = mode in ("native", "functional", "extended")
    if all_native:
        groups = set(M3_GROUPS)
    targets = list(M3_TARGETS) if all_native or dev_full else []
    if tier == "integration":
        targets = ["linux-x64", "win-x64"]
    elif mode == "targeted" and not dev_full:
        targets = [] if windows_only else ["linux-x64"]
        if WINDOWS_PATHS.intersection(paths) or "files" in groups:
            targets.append("win-x64")
    pending = []
    if admission != "none" and (stage in ("development", "diagnostic") or mode != "extended" and admission == "full"):
        pending.append("full-qualification" if admission == "full" else "development-full" if admission == "development-full" else "integration")
    if stage == "release":
        pending.append("independent-release-decision")
    if manual and workload:
        pending.append("m0-full")
    if mode == "extended" and stage != "integration":
        pending.append("independent-strict-replay")
    default = event.get("repository", {}).get("default_branch")
    trusted = name in ("push", "schedule", "workflow_dispatch") and bool(default) and ref == "refs/heads/" + default
    contracts = [{"id": "linux-engine", "state": "implemented", "stage": "M0-A", "required": scopes["m0"]},
                 {"id": "native-startup-io", "state": "implemented", "stage": "M0-B", "required": scopes["m0"] and tier in ("cross", "full")},
                 {"id": "arm64-page-gaps-deep-abi", "state": "implemented", "stage": "M0-B/C", "required": scopes["m0"] and tier == "full"},
                 {"id": "offline-rebuild-refusals", "state": "implemented", "stage": "M0", "required": scopes["m0"] and tier == "full"},
                 {"id": "node-compatibility", "state": "implemented", "stage": "M3", "required": mode != "none"},
                 {"id": "runtime-soak", "state": "implemented", "stage": "M3", "required": mode == "extended"},
                 {"id": "network-tls-security", "state": "not_implemented", "stage": "M4", "required": False},
                 {"id": "original-archive-retention", "state": "missing_resource", "stage": "release/06", "required": False, "required_for_release": True}]
    if dev_full:
        contracts.append({"id": "sdk-and-node-64k-samples", "state": "implemented", "stage": "M0/M3", "required": True})
    matrix = [row for row in NATIVE if not windows_only or tier == "full" or row["os"] == "Windows"]
    matrix_targets = [target for target, row in zip(M3_TARGETS, NATIVE) if row in matrix]
    cli_paths = any(path.startswith(('src/', 'include/', 'examples/', 'scripts/sdk', 'scripts/m2_cli',
                                     'tests/native/sdk_cli', 'tests/fixtures/modules/')) or path in ('scripts/m2_process_pe.py', 'tests/native/sdk_process_winchild.c')
                    for path in paths)
    run_cli = scopes['m0'] and tier in ('cross', 'full') and (tier == 'full' or cli_paths)
    if tier == "integration":
        matrix = []  # No second M0 producer or duplicate SDK startup matrix.
    profile = ("Docs" if docs else "Scoped" if not scopes["m0"] else "Full" if dev_full else
               "Qualification" if all_native else "Integration" if tier == "integration" else "Fast")
    policy = ci_profiles.describe(profile.lower(), mode != "none" and "endurance" in groups)
    workflows = [".github/workflows/m0.yml", ".github/workflows/m3-acceptance.yml"]
    lock_digest = identity(ROOT / "toolchains/qaplet.lock.json")["sha256"]
    result = {**policy,
            "inputs_sha256": {"toolchains/qaplet.lock.json": lock_digest,
                              **{path: identity(ROOT / path)["sha256"] for path in workflows if (ROOT / path).is_file()}}, "schema_version": 1, "report_kind": "ci-tier-plan", "status": "pass",
            "run_installer": installer,
            "run_crypto": installer or (name == "pull_request" and bool((CRYPTO_INPUTS | CRYPTO_NATIVE).intersection(paths))),
            "diff_base": base, "imported_paths": imported, "execution_profile": profile,
            "validation_level": ("Release" if tag or mode == "extended" else "Qualification" if all_native
                                 else "Integration" if tier == "integration" else "Development"),
            "qualification": "selected" if tier == "full" else "deferred",
            "independent_replay": "selected" if replay or mode == "functional" else "deferred",
            "endurance": "extended" if mode == "extended" else "not-run" if mode == "none" else "deferred",
            "long_tests": {"mixed-10000": "selected" if mode == "extended" else "deferred",
                           "soak-1h": "selected" if mode == "extended" else "deferred",
                           "soak-24h": "deferred", "benchmark": "deferred"},
            "scheduled_workloads": {"standard": "required" if all_native else "not_run",
                                    "mixed-10000": "required" if mode == "extended" else "not_run",
                                    "soak-1h": "required" if mode == "extended" else "not_run",
                                    "benchmark": "not_run"},
            "skip_reasons": {"qualification": "Development Full uses representative platform and 64 KiB samples.",
                             "endurance": "Only development samples selected."} if dev_full else
                {"product": reason, "endurance": reason} if docs else
                ({"qualification": "Integration consumes the M3 supply on two x64 hosts. Full and replay deferred.",
                  "endurance": "Short samples only."} if tier == "integration" else
                 {"m3": "Push runs Fast only. Use PR integration for native M3."} if stage == "development" else
                 {} if mode == "extended" else {"endurance": "Manual native-and-soak only. Stable qualification remains separate."}),
            "stage": stage, "admission_tier": admission, "pending_required": pending,
            "deleted_paths": deleted, "added_paths": added, "m3_mode": mode, "m3_groups": ",".join(sorted(groups)),
            "m3_matrix": {"include": native_plan_rows(targets)},
            "planned_groups": ["network", "packaging", "large-assets"],
            "unselected_groups": sorted(set(M3_GROUPS) - groups),
            "extended_targets": ["linux-x64", "win-x64"] if mode == "extended" else [],
            "evidence_verified": False, "tier": tier, "reason": reason, "event": name, "ref": ref,
            "commit": commit, "event_inputs": event, "changed_paths": paths, "sensitive_paths": sensitive,
            "run_fast": scopes["m0"] and tier == "fast",
            "run_cross": scopes["m0"] and tier in ("cross", "full"), "run_full": scopes["m0"] and tier == "full", "write_cache": trusted,
            "run_cli": run_cli,
            "workflow_scope": scopes, "risk_reasons": risks,
            "native_matrix": {"include": native_plan_rows(matrix_targets)},
            "native_execution_matrix": {"include": native_plan_rows(matrix_targets, execution=True)},
            "contracts": contracts,
            "release_ready": False, "execution_status": "not_run",
            "cache_key": "locked-inputs-v1-" + lock_digest}
    return result


def check_workflow(workflow):
    runner = workflow["jobs"]["portable-build"]["runs-on"]
    if not isinstance(runner, str) or not runner.startswith("ubuntu-"):
        raise ValueError("M0 product builds require an Ubuntu runner")
    if workflow.get("permissions") != {"contents": "read", "actions": "read"}:
        raise ValueError("M0 workflow must use read-only contents/actions permissions")
    steps = workflow["jobs"]["portable-build"]["steps"]
    runs = [step["run"] for step in steps if "run" in step]
    expected = ["make check OUT=out/m0/check",
                "python scripts/fetch_locked_toolchain.py --archive .cache/downloads/cosmocc.zip --report out/m0/acquisition.json",
                "make quickjs-fetch toolchain-fetch TOOLCHAIN_ARCHIVE=.cache/downloads/cosmocc.zip OUT=out/m0/inputs",
                "python scripts/ape_helpers.py fetch --report out/m0/inputs/ape-helpers.json",
                "make build-ape OUT=out/m0",
                "python scripts/native_io.py build --output-dir out/m0/io/artifacts --report out/m0/io/build-info.json",
                "python scripts/pages64k.py build --output-dir out/m0/pages64k/artifacts --report out/m0/pages64k/build-info.json",
                "python scripts/startup_loaders.py fetch --report out/m0/inputs/startup-loaders.json",
                "python scripts/startup_loaders.py build --producer-report out/m0/build-info.json --output-dir out/m0/loaders --report out/m0/loaders/helpers.json"]
    if runs[:9] != expected:
        raise ValueError("M0 build must check, explicitly populate locked inputs, then invoke the shared offline recipe")
    if not any(step.get("uses", "").startswith("actions/upload-artifact@") and
               step.get("if") == "${{ always() }}" and step.get("with", {}).get("path") == "out/m0/" and
               step["with"].get("if-no-files-found") == "error" for step in steps):
        raise ValueError("M0 must distribute original artifacts and failure evidence")
    for name, job in workflow["jobs"].items():
        if name in ("build", "portable-build", "tier-plan", "fast", "offline-rebuild"):
            continue
        for step in job.get("steps", []):
            if re.search(r"build-ape|(?:build_ape|native_io|pages64k|startup_loaders|m2_waker|m2_stdio|m2_process|m2_tty)\.py\s+build|cosmocc", step.get("run", "")):
                raise ValueError("Test job must consume distributed bytes without recompilation: " + name)
    native = workflow["jobs"].get("native-startup", {})
    if native.get("strategy", {}).get("matrix") != "${{ fromJSON(needs.tier-plan.outputs.native_execution_matrix) }}":
        raise ValueError("Native startup must consume the required execution matrix; disabled platforms remain in the plan evidence")
    if native.get("needs") != ["tier-plan", "portable-build"] or native.get("strategy", {}).get("fail-fast") is not False:
        raise ValueError("Native startup requires one distributed build and must retain every host result")
    native_steps = native.get("steps", [])
    sdk_uploads = [step for step in native_steps
                   if step.get("with", {}).get("name") == "m1-sdk-native-${{ matrix.runner }}-${{ github.sha }}"]
    sdk_upload = sdk_uploads[0] if len(sdk_uploads) == 1 else {}
    uses = sdk_upload.get("uses")
    upload_prefix = "actions/upload-artifact@"
    require(isinstance(uses, str) and uses.startswith(upload_prefix) and uses[len(upload_prefix):].strip() and
            sdk_upload.get("if") == "${{ always() }}" and
            sdk_upload["with"].get("path") == "out/sdk-native/${{ matrix.runner }}/" and
            sdk_upload["with"].get("include-hidden-files") is True,
            "Native SDK failures, raw logs and hidden fixtures must be uploaded")
    if not any(step.get("uses", "").startswith("actions/download-artifact@") and step.get("with", {}).get("name") == "m0-build-${{ github.sha }}" for step in native_steps):
        raise ValueError("Native startup must download the same producer artifact")
    if not any("scripts/startup.py run" in step.get("run", "") and "--expected-arch" in step["run"] and "--expected-os" in step["run"] for step in native_steps):
        raise ValueError("Native startup must use the shared runner and verify measured OS/architecture")
    if not any(step.get("uses", "").startswith("actions/upload-artifact@") and step.get("if") == "${{ always() }}" for step in native_steps):
        raise ValueError("Native startup must retain failures and raw logs")
    io = [step for step in native_steps if "scripts/native_io.py run" in step.get("run", "")]
    if len(io) != 1 or io[0].get("if") != "${{ !cancelled() }}" or not all(arg in io[0]["run"] for arg in
        ("--build-report out/m0/io/build-info.json", "--artifact out/m0/io/artifacts/native-io.com",
         "--loader-dir out/m0/loaders", "--expected-os ${{ matrix.os }}", "--expected-arch ${{ matrix.arch }}",
         "--runner-label ${{ matrix.runner }}")):
        raise ValueError("Native I/O must consume the producer artifact and helpers on every measured native host, including startup failures")
    if not any(step.get("uses", "").startswith("actions/upload-artifact@") and step.get("if") == "${{ always() }}" and
               step.get("with", {}).get("path") == "out/io/${{ matrix.runner }}/" for step in native_steps):
        raise ValueError("Native I/O must retain every failure and cleanup log")
    planning = workflow["jobs"].get("page-plan", {})
    plan_steps = planning.get("steps", [])
    plans = [step for step in plan_steps if "scripts/startup.py page-gaps" in step.get("run", "")]
    if len(plans) != 1 or "--input-report out/native-arm64/startup.json" not in plans[0]["run"] or "--github-output" not in plans[0]["run"]:
        raise ValueError("ARM64 page gaps must be computed from the actual native startup report")
    gaps = workflow["jobs"].get("arm64-page-gaps", {})
    if gaps.get("strategy", {}).get("matrix") != "${{ fromJSON(needs.page-plan.outputs.matrix) }}" or "needs.page-plan.outputs.needs_guest == 'true'" not in gaps.get("if", ""):
        raise ValueError("QEMU must schedule only measured missing ARM64 page configurations")
    gap_steps = gaps.get("steps", [])
    for cli in ("scripts/arm64_guest.py fetch", "scripts/arm64_guest.py prepare", "scripts/startup.py guest-manifest",
                "scripts/native_io.py guest-manifest", "scripts/arm64_guest.py merge-manifests", "scripts/arm64_guest.py run"):
        if not any(cli in step.get("run", "") for step in gap_steps):
            raise ValueError("Missing shared full-system page-gap command: " + cli)
    for cli in ("scripts/startup.py import-guest", "scripts/native_io.py import-guest", "scripts/pages64k.py verify-guest"):
        if not any(cli in step.get("run", "") and "!cancelled()" in step.get("if", "") for step in gap_steps):
            raise ValueError("Guest semantic validators must retain failures: " + cli)
    if not any(step.get("uses", "").startswith("actions/upload-artifact@") and step.get("if") == "${{ always() }}" for step in gap_steps):
        raise ValueError("QEMU page gaps must retain failures and raw serial logs")
    aggregation = workflow["jobs"].get("startup-matrix", {})
    if "always()" not in aggregation.get("if", "") or not any("scripts/startup.py matrix" in step.get("run", "") and
            "--input-dir" in step["run"] for step in aggregation.get("steps", [])):
        raise ValueError("Six-target startup aggregation must run even when a consumer fails")
    check_m2_probe_transport(workflow)
    check_guest_input_supply(workflow)
    check_tier_transport(workflow)


def check_guest_input_supply(workflow):
    steps = workflow["jobs"]["arm64-page-gaps"]["steps"]
    expected = [
        {"id": "guest-input-plan", "if": "${{ matrix.page_size == 65536 }}",
         "run": 'python scripts/guest_inputs.py plan --config guests/ci-inputs.json --github-output "$GITHUB_OUTPUT" --report out/page-gaps/${{ matrix.page_size }}/supply-plan.json'},
        {"id": "guest-input-checkout", "if": "${{ matrix.page_size == 65536 }}", "uses": "actions/checkout@v7",
         "with": {"repository": "${{ github.repository }}", "ref": "${{ steps.guest-input-plan.outputs.source_commit }}",
                  "path": ".cache/guests/supplied", "persist-credentials": False}},
        {"if": "${{ !cancelled() && matrix.page_size == 65536 }}",
         "env": {"CI_GUEST_INPUT_COMMIT": "${{ steps.guest-input-plan.outputs.source_commit }}"},
         "run": 'python scripts/guest_inputs.py import --source-dir .cache/guests/supplied --source-commit "$CI_GUEST_INPUT_COMMIT" --cache .cache/guests --page-size 65536 --report out/page-gaps/${{ matrix.page_size }}/supply-import.json'},
    ]
    positions = []
    for required in expected:
        matches = [index for index, step in enumerate(steps) if {key: value for key, value in step.items() if key != "name"} == required]
        require(len(matches) == 1, "Guest input supply requires fixed same-repository read-only checkout and explicit verification")
        positions.append(matches[0])
    fetches = [index for index, step in enumerate(steps) if "scripts/arm64_guest.py fetch" in step.get("run", "")]
    require(len(fetches) == 1 and positions == sorted(positions) and positions[-1] < fetches[0],
            "Complete guest input verification/import must precede the unchanged explicit fetch")
    config = read_json(ROOT / "guests/ci-inputs.json")
    lock = identity(ROOT / "guests/arm64.lock.json")
    require(config.get("schema_version") == 1 and config.get("page_size") == 65536 and
            isinstance(config.get("source_commit"), str) and re.fullmatch(r"[0-9a-f]{40}", config["source_commit"]) and
            config.get("guest_lock") == {key: lock[key] for key in ("sha256", "size_bytes")},
            "Guest input supply configuration must pin a complete commit and the unchanged current guest lock")


def check_m2_probe_transport(workflow):
    """New backend facts keep their own suppliers, host logs and 64K semantics."""
    jobs = workflow["jobs"]
    build = jobs["portable-build"]["steps"]
    native = jobs["native-startup"]["steps"]
    guest = jobs["arm64-page-gaps"]["steps"]
    supplier = "m2-probes-build-${{ github.sha }}"
    require(any(step.get("if") == "${{ always() }}" and
                step.get("uses", "").startswith("actions/upload-artifact@") and
                step.get("with", {}).get("name") == supplier and
                step["with"].get("path") == "out/m2-probes/" and
                step["with"].get("if-no-files-found") == "error" for step in build),
            "M2 probes must distribute original supplier bytes and Fast failure logs")
    require(any(step.get("uses", "").startswith("actions/download-artifact@") and
                step.get("with") == {"name": supplier, "path": "out/m2-probes"} for step in native),
            "Every M2 native host must consume the same Ubuntu supplier")
    require(any(step.get("if") == "${{ always() }}" and
                step.get("uses", "").startswith("actions/upload-artifact@") and
                step.get("with", {}).get("name") == "m2-probes-native-${{ matrix.runner }}-${{ github.sha }}" and
                step["with"].get("path") == "out/m2-probes-native/${{ matrix.runner }}/" and
                step["with"].get("if-no-files-found") == "error" for step in native),
            "M2 native failures and cleanup observations must be retained")
    guest_if = "${{ !cancelled() && matrix.page_size == 65536 }}"
    require(any(step.get("if") == guest_if and step.get("with") ==
                {"name": supplier, "path": "out/m2-probes"} for step in guest),
            "Missing 64K validation must download the same M2 supplier")
    for name in ("waker", "stdio", "process", "tty"):
        prefix = "python scripts/m2_" + name + ".py "
        base = "out/m2-probes/" + name
        inputs = " --build-report " + base + "/build-info.json --artifact " + base + "/artifacts/m2-" + name + ".com"
        expected = {
            "build": prefix + "build --output-dir " + base + "/artifacts --report " + base + "/build-info.json",
            "fast": prefix + "run" + inputs + " --loader-dir out/m0/loaders --expected-os Linux --expected-arch x86_64 --runner-label ubuntu-24.04 --report out/m2-probes/fast/" + name + ".json",
            "native": prefix + "run" + inputs + " --loader-dir out/m0/loaders --expected-os ${{ matrix.os }} --expected-arch ${{ matrix.arch }} --runner-label ${{ matrix.runner }} --report out/m2-probes-native/${{ matrix.runner }}/" + name + ".json",
            "export": prefix + "guest-manifest" + inputs + " --loader " + base + "/artifacts/ape-aarch64.elf --page-size 65536 --manifest out/page-gaps/65536/m2/" + name + "-payload.json --report out/page-gaps/65536/m2/" + name + "-export.json",
            "import": prefix + "import-guest" + inputs + " --guest-report out/page-gaps/65536/m2/guest.json --report out/page-gaps/65536/m2/" + name + ".json",
        }
        for key, steps, condition in (("build", build, None), ("fast", build, None),
                ("native", native, "${{ !cancelled() }}"), ("export", guest, guest_if), ("import", guest, guest_if)):
            matches = [step for step in steps if step.get("run") == expected[key]]
            require(len(matches) == 1 and matches[0].get("if") == condition,
                    "Required M2 " + name + " " + key + " command is missing or may be skipped")
    merged = [step for step in guest if "scripts/arm64_guest.py merge-manifests" in step.get("run", "") and
              "--manifest out/page-gaps/65536/m2/payload.json" in step["run"]]
    require(len(merged) == 1 and merged[0].get("if") == guest_if and all(
                "--input-manifest out/page-gaps/65536/m2/" + name + "-payload.json" in merged[0]["run"]
                for name in ("waker", "stdio", "process", "tty")), "64K must execute every independent M2 probe payload")
    require(any(step.get("if") == guest_if and step.get("run") ==
                "python scripts/arm64_guest.py run --cache .cache/guests --page-size 65536 --manifest out/page-gaps/65536/m2/payload.json --timeout 300 --command-timeout 60 --report out/page-gaps/65536/m2/guest.json"
                for step in guest), "M2 probes need actual full-system 64K execution before semantic import")


def check_tier_transport(workflow):
    triggers = workflow.get("on", {})
    require(set(triggers) == {"push", "pull_request", "workflow_dispatch"}, "Use manual Full outside PRs and RC tags")
    require(triggers["push"] == {"branches": ["**"], "tags": ["v*rc*", "v*RC*"]}, "Fast every push and Full RC tags must remain scheduled")
    require(triggers["workflow_dispatch"]["inputs"]["tier"] == {
        "description": "Replay a tier on this exact ref", "type": "choice", "required": True,
        "default": "cross", "options": list(ci_profiles.MANUAL)}, "Manual replay must select an explicit tier")
    jobs = workflow["jobs"]
    required = {"tier-plan", "fast", "build", "portable-build", "offline-rebuild", "native-startup", "page-plan", "arm64-page-gaps", "startup-matrix", "full-core"}
    require(required <= jobs.keys(), "Missing required tier job")
    require(jobs.get("m3") == {"uses": "./.github/workflows/m3-acceptance.yml", "needs": "tier-plan",
                               "if": "${{ !needs.tier-plan.outputs.feedback_run && needs.tier-plan.outputs.m3_mode != 'none' }}"},
            "Run M3 only when the shared plan selects work")
    for name in SUPPORT_JOBS:
        selector = "fromJSON(needs.tier-plan.outputs.workflow_scope)." + name.replace("-", "_")
        if name == "foundation":
            selector = "(" + selector + " || (fromJSON(needs.tier-plan.outputs.workflow_scope).workflow_tools && needs.tier-plan.outputs.run_cross != 'true'))"
        call = {"uses": "./.github/workflows/" + name + ".yml", "needs": "tier-plan",
                "if": "${{ !needs.tier-plan.outputs.feedback_run && " + selector + " }}"}
        if name == "foundation":
            call["with"] = {"portable": "${{ needs.tier-plan.outputs.run_cross == 'true' }}"}
        require(jobs.get(name) == call, "Missing or misrouted support checks: " + name)
    gate = jobs["build"]
    require(gate.get("if") == "${{ always() }}" and gate.get("runs-on") == "ubuntu-24.04" and
            set(gate.get("needs", [])) == (required - {"build"}) | {"m3"} | set(SUPPORT_JOBS) and "name" not in gate and
            any(step.get("uses", "").startswith("actions/checkout@") and step.get("with", {}).get("fetch-depth") == 0
                for step in gate["steps"]) and
            [step.get("run") for step in gate["steps"] if "run" in step] ==
            ["python scripts/ci_tiers.py gate --report out/required-gate/result.json"] and
            [step.get("env") for step in gate["steps"] if "run" in step] == [{"CI_JOB_RESULTS": "${{ toJSON(needs) }}", "GITHUB_TOKEN": "${{ github.token }}"}] and
            all("if" not in step for step in gate["steps"] if "run" in step),
            "Existing build required check must always propagate every selected product failure on Ubuntu")
    require(jobs["portable-build"].get("needs") == "tier-plan" and jobs["portable-build"].get("if") == "${{ !needs.tier-plan.outputs.feedback_run && needs.tier-plan.outputs.run_cross == 'true' }}", "Only Cross/Full require the complete portable supplier")
    require(jobs["fast"].get("if") == "${{ !needs.tier-plan.outputs.feedback_run && needs.tier-plan.outputs.run_fast == 'true' }}" and
            jobs["fast"].get("needs") == "tier-plan" and jobs["fast"].get("runs-on") == "ubuntu-24.04", "Fast requires its real Ubuntu product job")
    fast_runs = [step["run"] for step in jobs["fast"]["steps"] if "run" in step]
    reuse_condition = "${{ steps.reuse.outputs.reused != 'true' }}"
    fast_steps = jobs["fast"]["steps"]
    reuse_steps = [step for step in fast_steps if step.get("id") == "reuse"]
    require(len(reuse_steps) == 1 and "if" not in reuse_steps[0] and reuse_steps[0].get("run") ==
            'python scripts/local_check.py --profile all --reuse-only --reuse-actions --output-dir out/fast --report out/fast/reuse-check.json --github-output "$GITHUB_OUTPUT"' and
            reuse_steps[0].get("env") == {"GITHUB_TOKEN": "${{ github.token }}"},
            "Fast must strictly verify original same-SHA successful evidence before execution")
    require(fast_steps.index(reuse_steps[0]) < next(i for i, step in enumerate(fast_steps) if "fetch_locked_toolchain" in step.get("run", "")) and
            all(step.get("if") == reuse_condition for step in fast_steps if "run" in step and step.get("id") != "reuse"),
            "Only verified reuse may skip Fast acquisition/compilation/execution; miss must execute")
    require(fast_runs[-1] == "python scripts/local_check.py --profile all --output-dir out/fast --report out/fast/check.json" and
            not any("offline_integrity" in run or "make check " in run or "m2_" in run or "build-ape" in run for run in fast_runs),
            "Fast must compile/run current SDK behavior without historical apps, offline pair or guest")
    require(any(step.get("with", {}).get("path") == "out/fast/\nout/m0/\n.cache/build/local-check/\n!.cache/build/local-check/**/objects/**" and
                step["with"].get("include-hidden-files") is True and step.get("if") == "${{ always() }}"
                for step in jobs["fast"]["steps"]), "Fast must retain original supplier SDK/report/logs, including ARM archive, without build objects")
    selected = {
        "native-startup": "${{ !needs.tier-plan.outputs.feedback_run && needs.tier-plan.outputs.run_cross == 'true' }}",
        "page-plan": "${{ always() && (needs.tier-plan.outputs.run_full == 'true' || needs.tier-plan.outputs.validation_profile == 'full') && needs.portable-build.result == 'success' }}",
        "arm64-page-gaps": "${{ always() && (needs.tier-plan.outputs.run_full == 'true' || needs.tier-plan.outputs.validation_profile == 'full') && needs.portable-build.result == 'success' && needs.page-plan.outputs.needs_guest == 'true' }}",
        "startup-matrix": "${{ always() && needs.tier-plan.outputs.run_cross == 'true' && needs.portable-build.result == 'success' }}",
        "full-core": "${{ always() && needs.tier-plan.outputs.run_full == 'true' && needs.portable-build.result == 'success' }}",
    }
    for name, condition in selected.items():
        require(jobs[name].get("if") == condition and "tier-plan" in jobs[name].get("needs", []), "Required tier condition/dependency differs: " + name)
    planning = jobs["tier-plan"]
    require(planning.get("runs-on") == "ubuntu-24.04" and "if" not in planning, "Tier planner must always run on Ubuntu")
    calls = [step for step in planning["steps"] if "run" in step]
    require(len(calls) == 2 and calls[1].get("if") ==
            "${{ !steps.plan.outputs.feedback_run && (steps.plan.outputs.foundation == 'true' || steps.plan.outputs.workflow_tools == 'true' || steps.plan.outputs.run_cross == 'true') }}"
            and calls[1]["run"] == "python scripts/dev.py preflight --report out/tier/preflight.json",
            "Selected preflight must run once after planning")
    require(calls[0].get("id") == "plan" and calls[0]["run"] ==
        'python scripts/ci_tiers.py plan --event-name "$CI_EVENT_NAME" --event-json "$GITHUB_EVENT_PATH" --ref "$CI_REF" --github-output "$GITHUB_OUTPUT" --report out/tier/plan.json', "Workflow must call the shared tier planner")
    require("if" not in calls[0] and calls[0].get("env", {}).get("CI_VALIDATE_DOCS") == "true",
            "The required tier planner and documentation check cannot be skipped")
    require(planning["outputs"].get("feedback_run") == "${{ steps.plan.outputs.feedback_run }}" and
            calls[0]["env"].get("GITHUB_TOKEN") == "${{ github.token }}", "Missing Push feedback ownership")
    for key in TIER_OUTPUTS:
        require(planning.get("outputs", {}).get(key) == "${{ steps.plan.outputs." + key + " }}", "Required shared planner output missing: " + key)
    cache_paths = ".cache/downloads/cosmocc.zip\n.cache/quickjs\n.cache/toolchains/cosmocc\n.cache/sources/ape-loader\n.cache/tools/zig/0.15.2"
    for name, job in jobs.items():
        require(name == "ci-efficiency" or not job.get("continue-on-error"), "Required product jobs cannot tolerate failures: " + name)
        for step in job.get("steps", []):
            run, uses = step.get("run", ""), step.get("uses", "")
            require(not step.get("continue-on-error") or uses.startswith("actions/download-artifact@"), "Required probe cannot tolerate failures: " + name)
            require("secrets." not in json.dumps(step), "Tiered CI must not require third-party secrets, including fork PRs")
            if uses.startswith("actions/checkout@"):
                require(step.get("with", {}).get("persist-credentials") is False, "Checkout cannot retain credentials")
            if uses.startswith("actions/cache/"):
                require(name in ("portable-build", "fast", "offline-rebuild") and step.get("with", {}) == {"path": cache_paths, "key": "${{ needs.tier-plan.outputs.cache_key }}"}, "Cache must bind exact locked input bytes")
                if uses.startswith("actions/cache/save@"):
                    expected_save = "${{ success() && (github.event_name == 'push' || github.event_name == 'schedule' || github.event_name == 'workflow_dispatch') && github.ref == format('refs/heads/{0}', github.event.repository.default_branch) && needs.tier-plan.outputs.write_cache == 'true' }}"
                    if name == "fast":
                        expected_save = expected_save.replace("${{ success()", "${{ steps.reuse.outputs.reused != 'true' && success()")
                    require(step.get("if") == expected_save, "Only verified trusted default-branch events may save caches")
                else:
                    require(uses.startswith("actions/cache/restore@") and (step.get("if") == reuse_condition if name == "fast" else "if" not in step), "Only split cache restore/save is permitted")
            elif "actions/cache@" in uses:
                raise ValueError("Trusted cache policy requires separate restore/save")
            if any(command in run for command in ("fetch_locked_toolchain.py", "make quickjs-fetch", "scripts/ape_helpers.py fetch", "scripts/startup_loaders.py fetch")):
                require(step.get("if") == reuse_condition if name == "fast" else "if" not in step, "Restored cache inputs must always be verified; cache-hit bypass refused")
    build = jobs["portable-build"]["steps"]
    require(all("if" not in step for step in build if "run" in step and not any(command in step["run"] for command in
                ("sudo apt-get", "scripts/offline_integrity.py run", "scripts/ci_tiers.py seal-offline", "scripts/sdk.py cli-consume"))), "Required Fast input/compiler/probe commands cannot be skipped")
    require(sum(step.get("uses", "").startswith("actions/cache/restore@") for step in build) == 1 and
            sum(step.get("uses", "").startswith("actions/cache/save@") for step in build) == 1, "Build requires split trusted cache restore/save")
    restore = next(i for i, step in enumerate(build) if step.get("uses", "").startswith("actions/cache/restore@"))
    verify = next(i for i, step in enumerate(build) if "fetch_locked_toolchain.py" in step.get("run", ""))
    require(restore < verify, "Cache verification must follow restore")
    save = next(i for i, step in enumerate(build) if step.get("uses", "").startswith("actions/cache/save@"))
    last_input = max(i for i, step in enumerate(build) if "scripts/startup_loaders.py build" in step.get("run", ""))
    require(save > last_input, "Trusted cache save must follow complete restored-input verification")
    full_steps = jobs["offline-rebuild"]["steps"]
    require(jobs["offline-rebuild"].get("if") == "${{ needs.tier-plan.outputs.run_full == 'true' }}" and
            jobs["offline-rebuild"].get("needs") == ["tier-plan", "portable-build"] and
            jobs["offline-rebuild"].get("runs-on") == "ubuntu-24.04", "Offline evidence must be a separate Ubuntu Full-only supplier")
    offline = [step for step in full_steps if "scripts/offline_integrity.py run" in step.get("run", "")]
    require(len(offline) == 1 and "if" not in offline[0] and
            offline[0]["run"].startswith("mkdir -p out/full-offline/offline\nsudo ") and
            '--cache-root "$PWD/.cache"' in offline[0]["run"] and '--uid "$(id -u)"' in offline[0]["run"], "Full requires runner-owned report directory before actual disconnected nonroot rebuild/refusals")
    extraction = [step for step in full_steps if step.get("run") ==
                  "make quickjs-fetch toolchain-fetch TOOLCHAIN_ARCHIVE=.cache/downloads/cosmocc.zip OUT=out/full-offline/inputs"]
    native_preparation = [step for step in full_steps if "scripts/build_ape.py prepare-toolchain" in step.get("run", "")]
    require(len(extraction) == 1 and len(native_preparation) == 1 and "if" not in native_preparation[0] and
            native_preparation[0]["run"] == "python scripts/build_ape.py prepare-toolchain --report out/full-offline/inputs/native-toolchain.json" and
            full_steps.index(extraction[0]) < full_steps.index(native_preparation[0]) < full_steps.index(offline[0]),
            "Full must prepare the verified native compiler view after locked extraction and before the disconnected rebuild")
    sealing = [step for step in full_steps if "scripts/ci_tiers.py seal-offline" in step.get("run", "")]
    require(len(sealing) == 1 and "if" not in sealing[0] and
            sealing[0]["run"] == "python scripts/ci_tiers.py seal-offline --offline-report out/full-offline/offline/offline-integrity.json --report out/full-offline/offline/transport-receipt.json", "Full must retain actual offline helper bytes and recipe receipt")
    sdk_fast = [
        "python scripts/sdk.py build --output-dir out/sdk/artifacts --report out/sdk/build.json",
        "python scripts/sdk.py run --build-report out/sdk/build.json --artifact out/sdk/artifacts/qaplet-host.com --loader-dir out/m0/loaders --expected-os Linux --expected-arch x86_64 --runner-label ubuntu-24.04 --report out/sdk/fast/run.json" + SDK_PLAN_ARGS,
        "python scripts/sdk.py package-consume --build-report out/sdk/build.json --artifact out/sdk/artifacts/qaplet-host.com --output-dir out/sdk/external --loader-dir out/m0/loaders --report out/sdk/package-consume.json" + SDK_PLAN_ARGS,
        "python scripts/sdk.py fault-consume --build-report out/sdk/build.json --artifact out/sdk/artifacts/qaplet-host.com --output-dir out/sdk/fault-artifacts --loader-dir out/m0/loaders --report out/sdk/fault-consume.json",
        "python scripts/sdk.py matrix --profile fast --build-report out/sdk/build.json --artifact out/sdk/artifacts/qaplet-host.com --loader-dir out/m0/loaders --input-report out/sdk/fast/run.json --report out/sdk/fast-matrix.json" + SDK_PLAN_ARGS,
        "python scripts/sdk.py cli-consume --build-report out/sdk/build.json --artifact out/sdk/artifacts/qaplet-host.com --loader-dir out/m0/loaders --output-dir out/sdk/cli/artifacts --report out/sdk/cli/consumer.json",
    ]
    require([step["run"] for step in build if "scripts/sdk.py" in step.get("run", "")] == sdk_fast,
            "Fast must build, execute, externally consume and verify the complete SDK lifecycle contract")
    uploads = [step for step in build if step.get("with", {}).get("name") == "m1-sdk-build-${{ github.sha }}"]
    require(len(uploads) == 1 and uploads[0].get("if") == "${{ always() }}" and
            uploads[0]["with"].get("path") == "out/sdk/" and uploads[0]["with"].get("include-hidden-files") is True and
            uploads[0]["with"].get("if-no-files-found") == "error", "SDK upload must preserve hidden ARM64 archive and all failure evidence")
    native_job = jobs["native-startup"]
    require(native_job.get("timeout-minutes") == "${{ matrix.runner == 'macos-15-intel' && 25 || 10 }}",
            "Only Intel macOS native startup requires the longer SDK job allowance")
    native = native_job["steps"]
    require(any(step.get("with", {}) == {"name": "m1-sdk-build-${{ github.sha }}", "path": "out/sdk"} for step in native),
            "Native jobs must download the same SDK producer bytes")
    sdk_native = [step for step in native if "scripts/sdk.py" in step.get("run", "")]
    require(len(sdk_native) == 1 and sdk_native[0].get("if") == "${{ !cancelled() }}" and sdk_native[0]["run"] ==
            "python scripts/sdk.py run --build-report out/sdk/build.json --artifact out/sdk/artifacts/qaplet-host.com --loader-dir out/m0/loaders --expected-os ${{ matrix.os }} --expected-arch ${{ matrix.arch }} --runner-label ${{ matrix.runner }} --report out/sdk-native/${{ matrix.runner }}/run.json" + SDK_PLAN_ARGS,
            "Five existing native jobs must execute supplied SDK contracts on their measured host")
    check_cli_transport(workflow)
    sdk_matrix = [step for step in jobs["startup-matrix"]["steps"] if "scripts/sdk.py matrix" in step.get("run", "")]
    require(len(sdk_matrix) == 1 and sdk_matrix[0].get("if") == "${{ !cancelled() }}" and sdk_matrix[0]["run"] ==
            "python scripts/sdk.py matrix --profile cross --build-report out/sdk/build.json --artifact out/sdk/artifacts/qaplet-host.com --loader-dir out/m0/loaders --input-dir out/sdk-native --report out/sdk-matrix/matrix.json --target-plan out/tier/plan.json" + SDK_PLAN_ARGS,
            "Cross must retain missing/failed SDK targets through the shared native matrix CLI")
    page_gaps = jobs["arm64-page-gaps"]
    require(page_gaps.get("timeout-minutes") == "${{ matrix.page_size == 65536 && 60 || 35 }}",
            "Only the 64 KiB page-gap job requires the longer SDK suite allowance")
    sdk_guest = [step for step in page_gaps["steps"] if "scripts/sdk_guest.py" in step.get("run", "") or
                 "/sdk/payload.json --timeout" in step.get("run", "")]
    require([step["run"] for step in sdk_guest] == [
        "python scripts/sdk_guest.py export --build-report out/sdk/build.json --distribution out/sdk/artifacts --manifest out/page-gaps/${{ matrix.page_size }}/sdk/payload.json --selection out/page-gaps/${{ matrix.page_size }}/sdk/selection.json --report out/page-gaps/${{ matrix.page_size }}/sdk/export.json" + SDK_PLAN_ARGS,
        "python scripts/arm64_guest.py run --sdk-64k --cache .cache/guests --page-size 65536 --manifest out/page-gaps/${{ matrix.page_size }}/sdk/payload.json"
        f" --timeout {SDK_64K_RUN_TIMEOUT} --command-timeout 60 --report out/page-gaps/${{{{ matrix.page_size }}}}/sdk/guest.json",
        "python scripts/arm64_guest.py run --cache .cache/guests --page-size 65536 --manifest out/page-gaps/${{ matrix.page_size }}/sdk/payload.json --timeout 600 --command-timeout 30 --report out/page-gaps/${{ matrix.page_size }}/sdk/guest.json",
        "python scripts/sdk_guest.py import --selection out/page-gaps/${{ matrix.page_size }}/sdk/selection.json --guest-report out/page-gaps/${{ matrix.page_size }}/sdk/guest.json --report out/page-gaps/${{ matrix.page_size }}/sdk/import.json" + SDK_PLAN_ARGS + ' --github-output "$GITHUB_OUTPUT"'],
        "Full must execute and independently import the actual changed SDK on the missing locked 64K kernel")
    require([step.get("if") for step in sdk_guest] == [
        "${{ !cancelled() && matrix.page_size == 65536 }}",
        "${{ !cancelled() && matrix.page_size == 65536 && needs.tier-plan.outputs.validation_profile == 'qualification' }}",
        "${{ !cancelled() && matrix.page_size == 65536 && needs.tier-plan.outputs.validation_profile == 'full' }}",
        "${{ !cancelled() && matrix.page_size == 65536 }}"],
            "SDK guest execution must preserve native-first missing-64K selection and retain failures")
    require(page_gaps.get("outputs") == {"sdk_plan_id": "${{ steps.sdk-import.outputs.sdk_plan_id }}"}
            and sdk_guest[-1].get("id") == "sdk-import"
            and any(step.get("run") == "python scripts/startup.py page-gaps --input-report out/native-arm64/startup.json --github-output \"$GITHUB_OUTPUT\" --report out/page-plan/plan.json --sdk-scope \"${{ needs.tier-plan.outputs.validation_profile }}\""
                    for step in jobs["page-plan"]["steps"]), "The mandatory SDK sample must reach build")
    core = jobs["full-core"]
    require(core.get("needs") == ["tier-plan", "portable-build", "native-startup", "arm64-page-gaps", "startup-matrix", "offline-rebuild"] and core.get("runs-on") == "ubuntu-24.04", "Full Core must await all selected same-commit jobs including offline evidence")
    require([step["run"] for step in core["steps"] if "run" in step] == [
        'python scripts/ci_tiers.py collect-actions --commit "$CI_COMMIT" --output-dir out/full/archives --report out/full/acquisition.json',
        'python scripts/ci_tiers.py manifest --collection-report out/full/collection.json --commit "$CI_COMMIT" --report out/full/manifest.json',
        'python scripts/core_gate.py evaluate --input-manifest out/full/manifest.json --report out/full/core.json'], "Full requires original ZIP verification, explicit same-commit selection and existing Core consumer")
    require(all("if" not in step for step in core["steps"] if "run" in step), "Required Full collection/selection/Core consumer cannot be skipped")
    startup_downloads = [step for step in jobs["startup-matrix"]["steps"]
                         if step.get("with", {}).get("path") == "out/startup-results"]
    require([(s.get("with", {}).get("pattern"), s.get("if")) for s in startup_downloads] == [
        ("m0-startup-*-${{ github.sha }}", None),
        ("m0-page-gap-*-${{ github.sha }}", "${{ needs.tier-plan.outputs.run_full == 'true' }}")],
        "Cross requires a native-only matrix. Include guest startup originals for Qualification only")
    matrix = [step for step in jobs["startup-matrix"]["steps"] if "scripts/startup.py matrix" in step.get("run", "")]
    require(len(matrix) == 1 and '--profile "$CI_TIER"' in matrix[0]["run"] and matrix[0].get("env") == {"CI_TIER": "${{ needs.tier-plan.outputs.tier }}"}, "Cross and Full must use matching aggregate profiles")
    for name in required:
        require(any(step.get("uses", "").startswith("actions/upload-artifact@") and step.get("if") == "${{ always() }}" and
                    step.get("with", {}).get("if-no-files-found") == "error" for step in jobs[name]["steps"]), "Failure evidence retention missing: " + name)
    require("concurrency" not in workflow and all("concurrency" not in job for name, job in jobs.items()
                                                 if name != "ci-efficiency"),
            "M0 must preserve coverage from independent runs")
    measured = jobs.get("ci-efficiency", {})
    require(measured.get("if") == "${{ always() }}" and measured.get("continue-on-error") is True and
            measured.get("concurrency", {}).get("cancel-in-progress") is False and
            any("scripts/ci_evidence.py efficiency-actions" in step.get("run", "") for step in measured.get("steps", [])),
            "Every M0 run must retain an efficiency observation without cancelling evidence")


def check_cli_transport(workflow):
    jobs = workflow['jobs']
    producer = [step for step in jobs['portable-build']['steps'] if 'scripts/sdk.py cli-consume' in step.get('run', '')]
    steps = jobs['native-startup']['steps']
    consumers = [step for step in steps if 'scripts/sdk_cli.py ' in step.get('run', '')]
    require(len(producer) == 1 and producer[0].get('if') == "${{ needs.tier-plan.outputs.run_cli == 'true' }}" and
            not producer[0].get('continue-on-error'), 'CLI-selected Cross/Full requires Ubuntu CLI consumer production')
    inputs = ('--producer out/sdk/build.json --consumer out/sdk/cli/consumer.json '
                '--supplied-host out/sdk/artifacts/qaplet-host.com --artifact-dir out/sdk/cli/artifacts '
                '--expected-os ${{ matrix.os }} --expected-arch ${{ matrix.arch }} --runner-label ${{ matrix.runner }}')
    routes = (('', 'sdk-cli-native', 'm2-cli-native'),
              ('run --m3-windows-diagnostics ', 'sdk-cli-windows-diagnostics', 'm3-cli-windows-diagnostics'))
    require(len(consumers) == len(routes), 'Windows requires both supplied CLI execution scopes')
    for consumer, (options, directory, artifact) in zip(consumers, routes):
        output = f'out/{directory}/' + '${{ matrix.runner }}/'
        require(consumer.get('run') == f'python scripts/sdk_cli.py {options}{inputs} --report {output}run.json' and
                consumer.get('if') == "${{ !cancelled() && needs.tier-plan.outputs.run_cli == 'true' && matrix.os == 'Windows' }}" and
                not consumer.get('continue-on-error'), 'Windows must consume the same Ubuntu CLI artifacts without compilation')
        artifact_name = artifact + '-${{ matrix.runner }}-${{ github.sha }}'
        uploads = [step for step in steps if step.get('with', {}).get('name') == artifact_name]
        require(len(uploads) == 1 and steps.index(consumer) < steps.index(uploads[0]) and
                uploads[0].get('if') == "${{ always() && needs.tier-plan.outputs.run_cli == 'true' && matrix.os == 'Windows' }}" and
                not uploads[0].get('continue-on-error') and uploads[0].get('uses', '').startswith('actions/upload-artifact@') and
                uploads[0]['with'].get('path') == output and
                uploads[0]['with'].get('if-no-files-found') == 'error', 'Windows CLI failures and controlled raw traces must be retained')


def output_value(value):
    return value if isinstance(value, str) else json.dumps(value, separators=(",", ":"))


def job_results(args):
    if args.needs_json:
        require("CI_JOB_RESULTS" not in os.environ, "Actions gate requires actual job results")
        return parse_evidence_json(args.needs_json.read_bytes())
    return parse_evidence_json(os.environ.get("CI_JOB_RESULTS", "null"))


def selected_plan(args, results, job, keys):
    require(results[job].get("result") == "success", "Selection failed: " + job)
    if not args.needs_json:
        args.event_name = os.environ["GITHUB_EVENT_NAME"]
        args.event_json = Path(os.environ["GITHUB_EVENT_PATH"])
        args.ref = os.environ["GITHUB_REF"]
        require(not args.changed_paths and not args.commit and os.environ["GITHUB_SHA"] == git_read(ROOT, "rev-parse", "HEAD").decode().strip(),
                "Gate requires the actual event and exact checked-out commit")
    require(args.event_name and args.event_json, "Gate replay requires the event used for selection")
    expected = plan(args, allow_replay=bool(args.needs_json))
    outputs = results[job].get("outputs", {})
    for key in keys:
        if key == "m3_groups" and expected["m3_mode"] == "none" and key not in outputs:
            continue
        require(outputs.get(key) == output_value(expected[key]), "Plan output missing or inconsistent: " + key)
    return expected


def m3_gate(args):
    import ci_targeted

    results = job_results(args)
    expected = {"early-guest", "m3-plan", "supply", "oracle-inputs", "targeted", "native",
                "native-deferred", "extended-endurance", "pr-replay"}
    require(isinstance(results, dict) and set(results) == expected, "Incomplete M3 job results")
    selection = selected_plan(args, results, "m3-plan", M3_OUTPUTS)
    mode = selection["m3_mode"]
    selected = {"m3-plan"}
    if mode != "none":
        selected.update(("supply", "oracle-inputs", "targeted" if mode == "targeted" else "native"))
        if any(row.get("target") == DISABLED_NATIVE_TARGET and not row.get("required", True)
               for row in selection["m3_matrix"].get("include", [])):
            selected.add("native-deferred")
        if mode == "extended":
            selected.add("extended-endurance")
        if selection["validation_profile"] == "full" or mode == "functional":
            selected.add("early-guest")
            guest = results["early-guest"].get("outputs", {})
            require(guest.get("plan_id") == selection["plan_id"] and guest.get("mode") == mode,
                    "Missing actual Guest for the selected plan")
        if selection["independent_replay"] == "selected" or selection["validation_profile"] == "full":
            selected.add("pr-replay")
            replay = results["pr-replay"].get("outputs", {})
            require(replay.get("plan_id") == selection["plan_id"] and replay.get("mode") == mode,
                    "Missing strict PR replay for this plan and mode")
        if selection["run_installer"]:
            require(selection["run_crypto"] and re.fullmatch(
                "[0-9a-f]{64}", results["supply"].get("outputs", {}).get("installer-sha256", "")),
                "Missing Installer supply")
        if selection["run_crypto"]:
            require(re.fullmatch("[0-9a-f]{64}", results["supply"].get("outputs", {}).get("crypto-sha256", "")),
                    "Missing opt-in crypto supply")
        if mode != "targeted":
            ci_targeted.inputs(results)
    for job in expected:
        required = "success" if job in selected else "skipped"
        require(results[job].get("result") == required, f"M3 job {job} must be {required}")
    summaries = ci_targeted.verify(results, selection, args.needs_json) if mode == "targeted" else {}
    return {"status": "pass", "scope": "m3-selected-jobs", "plan_id": selection["plan_id"],
            "targeted_summaries": summaries,
            "m3_mode": mode, "selected_jobs": sorted(selected), "job_results": results,
            "long_tests": selection["long_tests"], "pending_required": selection["pending_required"], "evidence_verified": False, "release_ready": False}


def push_feedback_owner(selection, expected=None, observation=None):
    """A live same-repo PR may own feedback. Never use its result to grant admission."""
    default = selection["event_inputs"].get("repository", {}).get("default_branch")
    sha, ref = selection["commit"], selection["ref"]
    if not (selection["event"] == "push" and selection["stage"] == "development"
            and selection["run_fast"] and not selection["deleted_paths"] and default and ref.startswith("refs/heads/")
            and ref != "refs/heads/" + default and sha and sha == selection["event_inputs"].get("after")
            and os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("GITHUB_EVENT_NAME") == "push"
            and os.environ.get("GITHUB_SHA") == sha and os.environ.get("GITHUB_REF") == ref):
        return ""
    from ci_evidence import actions_metadata
    try:
        repo = os.environ["GITHUB_REPOSITORY"]
        if observation is not None:
            observation["feedback_metadata_requests"] += 1
        if expected:
            require(re.fullmatch("[1-9][0-9]*", expected), "Invalid PR run")
            runs = [json.loads(actions_metadata(repo, "runs/" + expected, timeout=5))]
        else:
            endpoint = "workflows/m0.yml/runs?event=pull_request&per_page=5&head_sha=" + sha
            runs = json.loads(actions_metadata(repo, endpoint, timeout=5))["workflow_runs"]
        for run in runs:
            if not (run["event"] == "pull_request" and run["path"] == ".github/workflows/m0.yml"
                    and run["head_sha"] == sha and "refs/heads/" + run["head_branch"] == ref
                    and run["repository"]["full_name"] == run["head_repository"]["full_name"] == repo
                    and run["status"] in ("queued", "in_progress", "completed")
                    and run["conclusion"] in (None, "success") and len(run["pull_requests"]) == 1
                    and type(run["id"]) is int and run["id"] > 0):
                continue
            pr = run["pull_requests"][0]
            base, head = pr["base"], pr["head"]
            if not (base["repo"]["id"] == head["repo"]["id"] == run["repository"]["id"]
                    and base["ref"] == default and head["sha"] == sha and head["ref"] == run["head_branch"]
                    and re.fullmatch("[0-9a-f]{40}", base["sha"])):
                continue
            # A cumulative PR diff can omit reverted or already merged changes.
            args = argparse.Namespace(event_name="pull_request", ref="refs/pull/merge", changed_paths=None)
            coverage = decision(args, {"pull_request": pr}, None)
            if ((coverage["run_cross"] and coverage["m3_mode"] in ("native", "functional", "targeted") or coverage["tier"] == "integration")
                    and (selection["admission_tier"] != "full" or coverage["run_full"])
                    and (selection["admission_tier"] != "development-full" or coverage["run_cross"])
                    and selection["sensitive_paths"]
                    and set(selection["sensitive_paths"]) <= set(coverage["sensitive_paths"])):
                return str(run["id"])
    except (HTTPException, OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        pass  # Missing or ambiguous ownership keeps normal feedback. Gate rechecks fail closed.
    return ""


def required_gate(args):
    results = job_results(args)
    expected = {"tier-plan", "m3", "fast", "portable-build", "native-startup", "page-plan", "arm64-page-gaps",
                "startup-matrix", "full-core", "offline-rebuild"}
    require(isinstance(results, dict) and set(results) == expected | set(SUPPORT_JOBS), "Complete actual job results required")
    selection = selected_plan(args, results, "tier-plan", TIER_OUTPUTS)
    owner = results["tier-plan"]["outputs"].get("feedback_run")
    if owner:
        require(not args.needs_json and push_feedback_owner(selection, owner) == owner and
                all(row.get("result") == "skipped" for key, row in results.items() if key != "tier-plan"),
                "Only verified redundant Push feedback may be deferred to PR")
        return {"status": "pass", "scope": "ci-required-gate", "selected_jobs": [], "job_results": results,
                "feedback_metadata_requests": 1,
                "plan_id": selection["plan_id"], "feedback_run": owner, "product_scope": "deferred",
                "admission_status": "pending_required", "long_tests": selection["long_tests"], "pending_required": selection["pending_required"],
                "reason": "Push feedback owned by exact PR run; no product result claimed",
                "evidence_verified": False, "release_ready": False}
    support = support_jobs(selection)
    for name in SUPPORT_JOBS:
        expected_result = "success" if name in support else "skipped"
        require(results[name].get("result") == expected_result, f"{name} must report {expected_result}")
    m3 = results["m3"]
    if selection["m3_mode"] == "none":
        require(m3.get("result") == "skipped", "Unselected M3 must be skipped")
    else:
        require(m3.get("result") == "success" and m3.get("outputs", {}).get("plan_id") == selection["plan_id"],
                "M3 must complete the same plan before build can succeed")
    if selection["tier"] == "integration":
        require(selection["m3_mode"] == "targeted" and all(
            row.get("result") == "skipped" for key, row in results.items() if key not in ("tier-plan", "m3", *SUPPORT_JOBS)),
            "Integration requires only the shared M3 supply and its selected consumers")
    if selection["execution_profile"] == "Docs":
        # Legacy path-only replays can include surplus successes. Live gates require actual skips.
        allowed = ("skipped", "success") if args.needs_json and args.changed_paths else ("skipped",)
        require(all(row.get("result") in allowed for key, row in results.items()
                    if key not in ("tier-plan", "m3")), "Scoped plans cannot hide unexpected product jobs")
    outputs = results["tier-plan"].get("outputs", {})
    flags = [outputs.get(key) for key in ("run_fast", "run_cross", "run_full", "run_cli")]
    require(all(value in ("true", "false") for value in flags) and
            not (flags[0] == flags[1] == "true") and not (flags[2] == "true" and flags[1] != "true") and
            not (flags[3] == 'true' and flags[1] != 'true') and not (flags[2] == 'true' and flags[3] != 'true'), "Invalid selected tier outputs")
    selected = ["fast"] if flags[0] == "true" else []
    if flags[1] == "true": selected += ["portable-build", "native-startup", "startup-matrix"]
    if flags[2] == "true":
        selected += ["offline-rebuild", "full-core"]
    if flags[2] == "true" or selection["validation_profile"] == "full":
        selected.append("page-plan")
        needs_guest = results["page-plan"].get("outputs", {}).get("needs_guest")
        require(needs_guest in ("true", "false"), "Actual Full page-gap selection required")
        if selection["validation_profile"] == "full":
            require(needs_guest == "true" and results["arm64-page-gaps"].get("outputs", {}).get(
                "sdk_plan_id") == selection["plan_id"], "Missing independently verified development SDK 64 KiB evidence")
        if needs_guest == "true":
            selected.append("arm64-page-gaps")
    failed = [name for name in selected if results[name].get("result") != "success"]
    require(not failed, "Required selected jobs failed, cancelled or were skipped: " + ", ".join(failed))
    if selection["m3_mode"] != "none":
        selected.append("m3")
    return {"status": "pass", "scope": "ci-required-gate", "selected_jobs": selected, "support_jobs": support,
            "validation_profile": selection["validation_profile"], "policy_version": selection["policy_version"],
            "qualification": selection["qualification"], "validation_level": selection["validation_level"],
            "stage": selection["stage"], "plan_id": selection["plan_id"], "m3_mode": selection["m3_mode"],
            "admission_tier": selection["admission_tier"], "long_tests": selection["long_tests"], "pending_required": selection["pending_required"],
            "admission_status": "development_full_passed" if selection["validation_profile"] == "full" else
                                "integration_passed" if selection["tier"] == "integration" else
                                "pending_required" if selection["pending_required"] else "not_assessed",
            "job_results": results, "product_scope": "selected" if selected or selection["tier"] == "integration" else "not_applicable",
            "evidence_verified": False, "release_ready": False,
            "reason": "Selected jobs succeeded. Product evidence remains in original reports" if selected or selection["tier"] == "integration" else
                      "Scope only: no product execution selected or claimed"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("plan", "gate", "m3-gate", "seal-offline", "manifest", "collect-actions"))
    parser.add_argument("--needs-json", type=Path, help="Retained needs context for local gate replay; Actions uses CI_JOB_RESULTS")
    parser.add_argument("--event-name")
    parser.add_argument("--event-json", type=Path)
    parser.add_argument("--changed-paths", type=Path, help="explicit JSON path list for local replay")
    parser.add_argument("--ref", default="")
    parser.add_argument("--github-output", type=Path)
    parser.add_argument("--offline-report", type=Path)
    parser.add_argument("--collection-report", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--commit")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.operation == "plan":
            require(args.event_name and args.event_json, "Tier plan requires event name and payload")
            result = plan(args, allow_replay=not args.github_output)
            if os.environ.get("CI_VALIDATE_DOCS") == "true" and result["execution_profile"] == "Docs":
                from ci_docs import check
                receipt = args.report.with_name("docs.json")
                try:
                    docs = check(ROOT, result["changed_paths"], preview=(ROOT / "README.zh-CN.md").is_file())
                except (OSError, ValueError) as error:
                    write_json(receipt, {"status": "fail", "plan_id": result["plan_id"], "reason": str(error)})
                    raise
                write_json(receipt, dict(docs, plan_id=result["plan_id"]))
        elif args.operation == "gate":
            result = required_gate(args)
        elif args.operation == "m3-gate":
            result = m3_gate(args)
            if args.github_output and not args.needs_json:
                with args.github_output.open("a", encoding="utf-8") as output:
                    output.write("plan_id=" + result["plan_id"] + "\n")
        else:
            from ci_full import collect_actions, manifest, seal_offline
            if args.operation == "seal-offline":
                require(args.offline_report, "Offline transport requires actual report")
                result = seal_offline(args.offline_report.resolve())
            elif args.operation == "manifest":
                require(args.collection_report, "Full manifest requires verified collection report")
                result = manifest(args.collection_report, args.commit)
            else:
                require(args.output_dir, "Actions collection needs an output directory")
                result = collect_actions(args.output_dir.resolve(), args.commit)
        if args.operation == "plan" and args.github_output:
            with args.github_output.open("a", encoding="utf-8") as output:
                if os.environ.get("CI_VALIDATE_DOCS") == "true":
                    feedback = {"plan_id": result["plan_id"], "feedback_metadata_requests": 0}
                    owner = push_feedback_owner(result, observation=feedback)
                    write_json(args.report.with_name("feedback.json"), dict(feedback, pr_run=owner or None))
                    if owner:
                        output.write("feedback_run=" + owner + "\n")
                        print("Push feedback deferred to PR run", owner, "(no admission claimed)")
                for key in dict.fromkeys(TIER_OUTPUTS + M3_OUTPUTS):
                    output.write(key + "=" + output_value(result[key]) + "\n")
                for key, value in result["workflow_scope"].items():
                    output.write(key + "=" + json.dumps(value) + "\n")
            if os.environ.get("GITHUB_STEP_SUMMARY"):
                with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
                    summary.write(f"Profile: {result['execution_profile']} / {result['endurance']}. {result['reason']}\n")
                    summary.write("Scope plan (no product execution): " + json.dumps(result["workflow_scope"]) + "\n")
                    summary.write(f"Stage: {result['stage']}; M3: {result['m3_mode']} {result['m3_groups']}; "
                                  f"admission: {result['admission_tier']}; pending: {result['pending_required']}\n")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        result = {"status": "fail", "reason": str(error), "evidence_verified": False}
        if args.operation in ("gate", "m3-gate"):
            result["release_ready"] = False
            try:
                result["job_results"] = job_results(args)
            except (OSError, ValueError):
                result["job_results"] = None
    write_json(args.report, result)
    print(json.dumps({key: result.get(key) for key in ("status", "tier", "reason")}))
    return 0 if result.get("status") == "pass" or result.get("profile") == "full" else 1


if __name__ == "__main__":
    sys.exit(main())

