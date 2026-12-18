# SPDX-License-Identifier: MIT
"""Profile dispatch and development evidence must remain separate from qualification."""
from pathlib import Path
import json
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
        jobs.update({name: {"result": "skipped"} for name in ("fast", "full-core", "offline-rebuild")})
        jobs["tier-plan"]["outputs"] = {k: tiers.output_value(result[k]) for k in tiers.TIER_OUTPUTS}
        jobs["m3"]["outputs"] = {"plan_id": result["plan_id"]}
        jobs["page-plan"]["outputs"] = {"needs_guest": "true"}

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
        jobs["tier-plan"]["outputs"]["validation_profile"] = "qualification"
        with self.assertRaises(ValueError):
            gate()
