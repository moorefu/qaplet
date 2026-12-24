# SPDX-License-Identifier: MIT
"""Profile dispatch and development evidence must remain separate from qualification."""
from pathlib import Path
import json
import os
from unittest.mock import patch
import sys
import tempfile
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import ci_profiles
import ci_tiers as tiers


class Policy(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        root = Path(work.name)
        self.args = SimpleNamespace(ref="refs/heads/topic", event_json=root / "event.json",
                                    changed_paths=root / "files.json", commit="ab" * 20,
                                    needs_json=root / "needs.json")

    def select(self, *paths, manual=None):
        self.args.event_name = "pull_request" if manual is None else "workflow_dispatch"
        self.args.event_json.write_text(json.dumps({"inputs": {"tier": manual}}), encoding="utf-8")
        self.args.changed_paths.write_text(json.dumps(paths), encoding="utf-8")
        return tiers.plan(self.args)

    def test_only_the_caller_starts_on_pr_or_push(self):
        directory = Path(__file__).resolve().parents[2] / ".github/workflows"
        for path in directory.glob("*.yml"):
            workflow = json.loads(path.read_bytes())
            self.assertIn("workflow_dispatch", workflow["on"])
            self.assertEqual(set(workflow["on"]) & {"push", "pull_request", "schedule", "pull_request_target"},
                             {"ci": {"push", "pull_request", "schedule"}, "m0": {"push"}}.get(path.stem, set()), path)
            if path.stem == "ci":
                trigger = workflow["on"]["pull_request"]
                self.assertTrue({"opened", "synchronize", "reopened", "ready_for_review"} <= set(trigger["types"]))
                self.assertNotIn("paths", trigger)
                gate = workflow["jobs"]["core-evidence-gate"]
                self.assertEqual(set(gate["needs"]), set(workflow["jobs"]) - {"core-evidence-gate"})
                self.assertIn("github.event_name == 'pull_request' && 'build'", gate["name"])
                self.assertIn("always()", gate["if"])
                self.assertTrue(any("verification_evidence.py gate --workflow" in step.get("run", "")
                                    for step in gate["steps"]))
            if path.stem == "m0":
                tiers.check_tier_transport(workflow)
                guest, = [step for step in workflow["jobs"]["startup-matrix"]["steps"]
                          if step.get("with", {}).get("pattern", "").startswith("m0-page-gap-")]
                with patch.dict(guest, {"if": "${{ always() }}"}), self.assertRaisesRegex(ValueError, "native-only"):
                    tiers.check_tier_transport(workflow)
                del workflow["jobs"]["svc-scm"]
                with self.assertRaises(ValueError):
                    tiers.check_tier_transport(workflow)

    def test_probe_must_run_only_for_its_actual_scope(self):
        for paths, selected in ((["src/cli.c"], []), (["README.md"], []),
                                (["apps/svc/probes/job_probe.c"], ["svc-job"]),
                                (["scripts/svc_scm.py"], ["svc-scm"]),
                                (["tests/contracts/test_foundation.py"], ["foundation"])):
            result = self.select(*paths)
            self.assertEqual(tiers.support_jobs(result), selected)
        jobs = {name: {"result": "skipped"} for name in (
            "fast", "portable-build", "native-startup", "page-plan", "arm64-page-gaps", "startup-matrix",
            "full-core", "offline-rebuild", "m3", *tiers.SUPPORT_JOBS)}
        jobs["tier-plan"] = {"result": "success", "outputs": {k: tiers.output_value(result[k]) for k in tiers.TIER_OUTPUTS}}
        for outcome in ("skipped", "cancelled", "failure", "success"):
            jobs["foundation"]["result"] = outcome
            self.args.needs_json.write_text(json.dumps(jobs), encoding="utf-8")
            if outcome == "success":
                self.assertEqual(tiers.required_gate(self.args)["support_jobs"], selected)
            else:
                with self.assertRaisesRegex(ValueError, "foundation"):
                    tiers.required_gate(self.args)
        del jobs["foundation"]
        self.args.needs_json.write_text(json.dumps(jobs), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Complete"):
            tiers.required_gate(self.args)

    def test_impact_closure(self):
        for profile, paths in (
            ("docs", ["README.zh-CN.md", "CHANGELOG.md"]),
            ("integration", ["src/cli.c"]), ("integration", ["src/node_files.js", "src/node_files_source.h"]),
            ("full", ["src/node_files.js", "src/node_buffer.js"]),
            ("full", ["src/node_files_windows.inc"]), ("full", ["src/builtins.json"]),
            ("qualification", ["src/node_files.js", "src/runtime.c"]),
            ("qualification", ["include/qaplet.h"]), ("qualification", ["toolchains/qaplet.lock.json"]),
            ("qualification", [".github/workflows/m0.yml"]), ("qualification", ["scripts/ci_profiles.py"]),
            ("qualification", ["unknown/path"])):
            with self.subTest(paths=paths):
                plan = self.select(*paths)
                self.assertEqual((plan["policy_version"], plan["validation_profile"]), (3, profile))
                self.assertFalse(plan["release_ready"])
                self.assertEqual(plan["run_full"], profile == "qualification")
                self.assertEqual(len(plan["m3_matrix"]["include"]),
                                 {"docs": 0, "integration": 2}.get(profile, 5))
                self.assertEqual(plan["scheduled_workloads"]["mixed-10000"], "not_run")
                self.assertEqual(plan["scheduled_workloads"]["soak-1h"], "not_run")
                self.assertEqual(plan["scheduled_workloads"]["benchmark"], "not_run")

    def test_hosted_gate_replay_requires_the_original_tree_and_attempt(self):
        event = self.args.event_json
        event.write_text('{"inputs":{"tier":"qualification"}}', encoding="utf-8")
        self.args.changed_paths = None
        self.args.event_name = "workflow_dispatch"
        tree = "56" * 20

        def revision(root, cmd, name):
            return (tree if name == "HEAD^{tree}" else self.args.commit).encode()

        with patch.object(tiers, "git_read", side_effect=revision):
            with patch.dict(os.environ, GITHUB_EVENT_PATH=str(event), GITHUB_ACTIONS="true",
                            GITHUB_RUN_ID="147", GITHUB_RUN_ATTEMPT="2", GITHUB_SHA=self.args.commit,
                            GITHUB_REPOSITORY="owner/project"):
                hosted = tiers.plan(self.args)
            with patch.dict(os.environ, GITHUB_ACTIONS="false"):
                self.assertNotEqual(tiers.plan(self.args)["plan_id"], hosted["plan_id"])
                event.write_text(json.dumps(hosted), encoding="utf-8")
                self.assertEqual(tiers.plan(self.args, allow_replay=True)["plan_id"], hosted["plan_id"])
                for key in ("tree", "GITHUB_RUN_ATTEMPT"):
                    altered = dict(hosted["run_context"], **{key: "1"})
                    event.write_text(json.dumps(dict(hosted, run_context=altered)), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        tiers.plan(self.args, allow_replay=True)

    def test_full_is_never_reinterpreted(self):
        for name, profile, counts in (("fast", "fast", (3, 3)), ("integration", "integration", (5, 6)),
                                      ("development-full", "full", (10, 12)), ("full", "qualification", (1000, 100)),
                                      ("functional-full", "qualification", (1000, 100)),
                                      ("qualification", "qualification", (1000, 100))):
            value = self.select(manual=name)
            self.assertEqual(value["validation_profile"], profile)
            self.assertEqual(value["samples"], dict(zip(("lifecycle", "mixed"), counts)))
            self.assertEqual(value["run_full"], profile == "qualification")
        with self.assertRaises(ValueError):
            self.select(manual="almost-full")
        with self.assertRaises(ValueError):
            ci_profiles.workloads("legacy")
        self.assertTrue(self.select("src/loop.c", manual="development-full")["run_full"])

    def test_development_full_still_requires_selected_guest_and_all_platforms(self):
        result = self.select("src/node_stream.js", "src/node_events.js")
        jobs = {name: {"result": "success"} for name in
                ("tier-plan", "m3", "portable-build", "native-startup", "page-plan", "arm64-page-gaps", "startup-matrix")}
        jobs.update({name: {"result": "skipped"} for name in ("fast", "full-core", "offline-rebuild", *tiers.SUPPORT_JOBS)})
        jobs["tier-plan"]["outputs"] = {k: tiers.output_value(result[k]) for k in tiers.TIER_OUTPUTS}
        jobs["m3"]["outputs"] = {"plan_id": result["plan_id"]}
        jobs["page-plan"]["outputs"] = {"needs_guest": "true"}

        jobs["arm64-page-gaps"]["outputs"] = {"sdk_plan_id": result["plan_id"]}

        def gate():
            self.args.needs_json.write_text(json.dumps(jobs), encoding="utf-8")
            return tiers.required_gate(self.args)

        actual = gate()
        self.assertEqual(actual["qualification"], "deferred")
        self.assertFalse(actual["release_ready"])
        for name in ("arm64-page-gaps", "native-startup", "m3", "startup-matrix"):
            for status in ("failed", "cancelled", "skipped"):
                jobs[name]["result"] = status
                with self.assertRaises(ValueError):
                    gate()
            jobs[name]["result"] = "success"
        jobs["page-plan"]["outputs"]["needs_guest"] = "false"
        with self.assertRaisesRegex(ValueError, "64 KiB"):
            gate()
        jobs["page-plan"]["outputs"]["needs_guest"] = "true"
        jobs["arm64-page-gaps"]["outputs"]["sdk_plan_id"] = "a different plan"
        with self.assertRaisesRegex(ValueError, "64 KiB"):
            gate()
        jobs["tier-plan"]["outputs"]["validation_profile"] = "qualification"
        with self.assertRaises(ValueError):
            gate()
