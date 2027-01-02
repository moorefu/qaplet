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
                             {"ci": {"push", "pull_request", "schedule"}, "m0": {"push"},
                              "acquire-nightly": {"push"}}.get(path.stem, set()), path)
            if path.stem == "acquire-nightly":
                push = workflow["on"]["push"]
                self.assertEqual(push["branches"], ["main"])
                self.assertTrue(push["paths"] and all(p.endswith(".lock.json") or p in {
                    "guests/ci-inputs.json", "scripts/m3_typed_capabilities.py",
                    "scripts/arm64_guest.py", "scripts/verification_qualification.py",
                    ".github/workflows/acquire-nightly.yml"} for p in push["paths"]))
                self.assertEqual(workflow["permissions"], {"contents": "read"})
                self.assertIn("github.event_name == 'workflow_dispatch'", workflow["jobs"]["download"]["if"])
            if path.stem == "ci":
                trigger = workflow["on"]["pull_request"]
                self.assertCountEqual(trigger["types"], ("opened", "synchronize", "reopened"))
                self.assertIn("workflow_dispatch", workflow["on"])
                self.assertNotIn("paths", trigger)
                gate = workflow["jobs"]["build"]
                self.assertEqual(set(gate["needs"]), set(workflow["jobs"]) - {"build"})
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

    def test_draft_transitions_do_not_change_the_pr_selection(self):
        from verification_plan import build_semantic_plan

        self.args.event_name = "pull_request"
        for path in ("README.md", "src/network_http.js", "src/runtime.c"):
            self.args.changed_paths.write_text(json.dumps([path]), encoding="utf-8")
            plans = []
            for action, draft in (("opened", True), ("ready_for_review", False),
                                  ("converted_to_draft", True), ("synchronize", False),
                                  ("reopened", False)):
                event = {"action": action, "pull_request": {"draft": draft}}
                self.args.event_json.write_text(json.dumps(event), encoding="utf-8")
                plans.append(build_semantic_plan(tiers.plan(self.args)))
            for other in plans[1:]:
                self.assertEqual(plans[0], other, path)

    def test_manifest_exit_requires_the_requested_profile_after_validation(self):
        args = ["ci_tiers.py", "manifest", "--collection-report", "collection.json",
                "--commit", self.args.commit, "--report", str(self.args.event_json)]
        for digest in (None, "", "ab" * 32):
            command = args if digest is None else [*args, "--page-variant-digest", digest]
            expected = "full" if digest is None else "full-page-variant"
            with patch.object(sys, "argv", command), patch("ci_full.manifest") as create:
                for profile in ("full", "full-page-variant"):
                    create.return_value = dict(profile=profile)
                    self.assertEqual(tiers.main(), int(profile != expected))
                create.side_effect = ValueError("missing original")
                self.assertEqual(tiers.main(), 1)

    def test_probe_must_run_only_for_its_actual_scope(self):
        for paths, selected in ((["src/cli.c"], []), (["README.md"], []),
                                (["apps/svc/probes/job_probe.c"], ["svc-job"]),
                                (["scripts/svc_scm.py"], ["svc-scm"]),
                                (["tests/contracts/test_foundation.py"], ["foundation"])):
            result = self.select(*paths)
            self.assertEqual(tiers.support_jobs(result), selected)

        result = self.select(manual="full")
        jobs = {name: {"result": "success"} for name in (
            "portable-build", "native-startup", "page-plan", "arm64-page-gaps", "startup-matrix",
            "full-core", "offline-rebuild", "m3", *tiers.SUPPORT_JOBS)}
        jobs["tier-plan"] = {"result": "success", "outputs": {k: tiers.output_value(result[k]) for k in tiers.TIER_OUTPUTS}}
        jobs["page-plan"]["outputs"] = {"needs_guest": "true"}
        jobs["m3"]["outputs"] = {"plan_id": result["plan_id"]}

        def gate():
            self.args.needs_json.write_text(json.dumps(jobs), encoding="utf-8")
            return tiers.required_gate(self.args)

        self.assertCountEqual(gate()["support_jobs"], tiers.SUPPORT_JOBS)
        for name in jobs:
            for status in ("skipped", "cancelled", "failure"):
                with self.subTest(job=name, status=status), patch.dict(jobs[name], result=status), self.assertRaises(ValueError):
                    gate()
        del jobs["foundation"]
        with self.assertRaisesRegex(ValueError, "Complete"):
            gate()

    def test_impact_closure(self):
        for profile, paths in (
            # A file list provides no modes or Git base. The matching real delta is tested in test_ci_docs_routing.
            ("scoped", ["README.zh-CN.md", "CHANGELOG.md"]),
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
                                 {"scoped": 0, "integration": 2}.get(profile, 5))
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
        for name in ("full", "functional-full", "qualification"):
            value = self.select(manual=name)
            self.assertEqual(value["validation_profile"], "qualification")
            self.assertEqual(value["samples"], {"lifecycle": 1000, "mixed": 100})
            self.assertTrue(value["run_full"])
        for name in ("almost-full", "fast", "integration", "development-full"):
            with self.assertRaises(ValueError):
                self.select(manual=name)
        with self.assertRaises(ValueError):
            ci_profiles.workloads("legacy")
        self.assertTrue(self.select("src/loop.c", manual="cross")["run_full"])
