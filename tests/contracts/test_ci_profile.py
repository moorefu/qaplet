"""Execution Profile V2: feedback is not a candidate qualification."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import ci_tiers


class Profile(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        directory = Path(temp.name)
        self.args = SimpleNamespace(event_json=directory / "event.json", changed_paths=directory / "paths.json",
                                    needs_json=directory / "jobs.json")

    def select(self, path, name="push", ref="refs/heads/topic", **inputs):
        self.args.event_name, self.args.ref = name, ref
        self.args.event_json.write_text(json.dumps({"inputs": inputs}), encoding="utf-8")
        self.args.changed_paths.write_text(json.dumps([path] if path else []), encoding="utf-8")
        return ci_tiers.plan(self.args)

    def test_scope_and_dependencies(self):
        for path, groups, targets in (
            ("src/node_path_prelude.js", {"files", "modules"}, ["linux-x64", "win-x64"]),
            ("src/node_files_windows.inc", {"files", "modules", "endurance"}, ["win-x64"]),
            ("src/node_stream.js", {"buffer-stream", "process"}, ["linux-x64"]),
            ("src/node_readline.c", {"terminal", "applications"}, ["linux-x64"]),
            ("src/node_package_resolver.c", {"modules", "files"}, ["linux-x64", "win-x64"]),
        ):
            with self.subTest(path=path):
                value = self.select(path)
                self.assertTrue(groups <= set(value["m3_groups"].split(",")))
                self.assertEqual([row["target"] for row in value["m3_matrix"]["include"]], targets)
                self.assertEqual(value["extended_targets"], [])
                self.assertEqual(value["pending_required"], ["integration"])
                self.assertEqual(value["planned_groups"], ["network", "packaging", "large-assets"])
                self.assertEqual(value["execution_status"], "not_run")
                integration = self.select(path, "pull_request")
                self.assertEqual((integration["tier"], integration["m3_mode"]), ("cross", "native"))
                self.assertEqual(len(integration["m3_matrix"]["include"]), 5)
        for name in ("push", "pull_request"):
            for path in ("README.md", "docs/guides/intro.md", ".scratch/demo/issues/01-demo.md"):
                docs = self.select(path, name)
                self.assertEqual(docs["m3_mode"], "none")
                self.assertFalse(any(docs["workflow_scope"].values()))
        self.args.changed_paths.write_text(json.dumps(["src/values.c", "tests/native/sdk_process_winchild.c"]),
                                           encoding="utf-8")
        self.args.event_name = "push"
        mixed = ci_tiers.plan(self.args)
        self.assertEqual([row["target"] for row in mixed["m3_matrix"]["include"]], ["linux-x64", "win-x64"])

    def test_development_cannot_grant_qualification(self):
        for path in ("include/qaplet.h", "scripts/ci_tiers.py", "scripts/sdk.py", "src/loop.c", "src/process.c",
                     "src/work.c", "src/new.c", "toolchains/qaplet.lock.json", "third_party/quickjs/source.lock.json",
                     "docs/development/node-files.md", "docs/plans/qaplet-release-roadmap.md",
                     "examples/SDK-README.md", "scripts/evidence_m3_native.py", "scripts/m2_process.py",
                     ".github/workflows/m0.yml", None):
            with self.subTest(path=path):
                feedback = self.select(path, ref="refs/heads/codex/m3.1-cosmocc-5.1.0")
                self.assertEqual(feedback["m3_mode"], "targeted")
                self.assertEqual(feedback["pending_required"], ["full-qualification"])
                self.assertFalse(feedback["run_full"])
                self.assertFalse(feedback["release_ready"])
                admission = self.select(path, "pull_request")
                self.assertTrue(admission["run_full"])
                self.assertEqual(admission["m3_mode"], "extended")
                self.assertEqual(admission["extended_targets"], ["linux-x64", "win-x64"])

    def test_real_diff_keeps_both_sides_of_rename_and_blocks_missing_base(self):
        directory = self.args.event_json.parent
        def git(*args):
            return subprocess.check_output(["git", "-c", "user.name=CI", "-c", "user.email=ci@localhost",
                                            *args], cwd=directory, text=True).strip()
        git("init", "-q")
        (directory / "contract.h").write_text("public", encoding="utf-8")
        git("add", "contract.h")
        git("commit", "-qm", "base")
        base = git("rev-parse", "HEAD")
        git("mv", "contract.h", "README.md")
        git("commit", "-qm", "rename")
        head = git("rev-parse", "HEAD")
        self.args.changed_paths = None
        self.args.ref = "refs/heads/topic"
        with patch.object(ci_tiers, "ROOT", directory), patch.object(ci_tiers, "identity", return_value={"sha256": "lock"}):
            for name, payload in (("push", {"before": base, "after": head}),
                                  ("pull_request", {"pull_request": {"base": {"sha": base}, "head": {"sha": head}}})):
                self.args.event_name = name
                self.args.event_json.write_text(json.dumps(payload), encoding="utf-8")
                result = ci_tiers.plan(self.args)
                self.assertEqual(result["changed_paths"], ["README.md", "contract.h"])
                self.assertEqual(result["deleted_paths"], ["contract.h"])
                self.assertEqual(result["admission_tier"], "full")
            self.args.event_name = "push"
            (directory / "src").mkdir()
            (directory / "src/node_stream_new.c").write_text("new", encoding="utf-8")
            git("add", "src/node_stream_new.c")
            git("commit", "-qm", "add")
            self.args.event_json.write_text(json.dumps({"before": head, "after": git("rev-parse", "HEAD")}),
                                            encoding="utf-8")
            added = ci_tiers.plan(self.args)
            self.assertEqual(added["added_paths"], ["src/node_stream_new.c"])
            self.assertEqual(added["admission_tier"], "full")
            for invalid in (None, "1" * 40, "--stat"):
                self.args.event_json.write_text(json.dumps({"before": invalid, "after": head}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    ci_tiers.plan(self.args)

    def jobs(self, selection):
        outputs = {key: ci_tiers.output_value(selection[key]) for key in ci_tiers.M3_OUTPUTS}
        jobs = {"m3-plan": {"result": "success", "outputs": outputs}}
        selected = {"none": [], "native": ["native"], "targeted": ["targeted"],
                    "extended": ["native", "extended-endurance"]}[selection["m3_mode"]]
        if selection["stage"] == "integration" and selection["m3_mode"] == "extended":
            selected.append("pr-replay")
        for name in ("supply", "oracle-inputs", "targeted", "native", "extended-endurance", "pr-replay"):
            run = name in selected or bool(selected) and name in ("supply", "oracle-inputs")
            jobs[name] = {"result": "success" if run else "skipped"}
        jobs["pr-replay"]["outputs"] = {"plan_id": selection["plan_id"]}
        for name, prefixes, start in (("supply", ("", "sdk-", "c-"), 1), ("oracle-inputs", ("", "npm-", "typescript-"), 4)):
            jobs[name]["outputs"] = {key + "artifact-id": str(index) for index, key in enumerate(prefixes, start)}
        return jobs

    def gate(self, jobs):
        self.args.needs_json.write_text(json.dumps(jobs), encoding="utf-8")
        return ci_tiers.m3_gate(self.args)

    def test_gate_requires_exact_jobs_artifacts_and_plan(self):
        for name, path, mode, inputs in (
                ("push", "README.md", "none", {}),
                ("push", "src/node_files_windows.inc", "targeted", {}),
                ("pull_request", "src/node_stream.js", "native", {}),
                ("pull_request", "include/qaplet.h", "extended", {}),
                ("workflow_dispatch", None, "native", {"workload": "native"}),
                ("workflow_dispatch", None, "targeted", {"tier": "fast"}),
                ("workflow_dispatch", None, "extended", {"workload": "native-and-soak"}),
                ("workflow_dispatch", None, "extended", {"tier": "full"}),
                ("push", None, "extended", {})):
            ref = "refs/tags/v1.0-rc1" if name == "push" and not path else "refs/heads/topic"
            selection = self.select(path, name, ref, **inputs)
            self.assertEqual(selection["m3_mode"], mode)
            if name == "workflow_dispatch" and mode != "extended":
                self.assertIn("full-qualification", selection["pending_required"])
            if "workload" in inputs:
                self.assertIn("m0-full", selection["pending_required"])
            result = self.gate(self.jobs(selection))
            self.assertFalse(result["release_ready"])
            for job in result["selected_jobs"]:
                for state in ("cancelled", "failure", "skipped", "timed_out", "not_run", None):
                    jobs = self.jobs(selection)
                    jobs[job]["result"] = state
                    with self.assertRaises(ValueError):
                        self.gate(jobs)
            for key in ci_tiers.M3_OUTPUTS:
                jobs = self.jobs(selection)
                jobs["m3-plan"]["outputs"][key] = "forged"
                with self.assertRaises(ValueError):
                    self.gate(jobs)
            jobs = self.jobs(selection)
            del jobs["extended-endurance"]
            with self.assertRaises(ValueError):
                self.gate(jobs)
            if mode != "none":
                jobs = self.jobs(selection)
                del jobs["supply"]["outputs"]["sdk-artifact-id"]
                with self.assertRaises(ValueError):
                    self.gate(jobs)

    def test_build_rejects_successful_but_inconsistent_workflow(self):
        self.args.commit = "a" * 40
        value = self.select("include/qaplet.h", "pull_request")
        jobs = self.jobs(value)
        self.assertEqual(self.gate(jobs)["plan_id"], value["plan_id"])
        jobs["pr-replay"]["outputs"]["plan_id"] = "forged"
        with self.assertRaisesRegex(ValueError, "strict PR replay"):
            self.gate(jobs)
        self.args.commit = "b" * 40
        with self.assertRaisesRegex(ValueError, "plan_id"):
            self.gate(self.jobs(value))
        self.args.commit = value["commit"]
        outputs = {key: ci_tiers.output_value(value[key]) for key in ci_tiers.TIER_OUTPUTS}
        jobs = {name: {"result": "success"} for name in
                ("tier-plan", "m3", "portable-build", "native-startup", "startup-matrix", "full-core",
                 "page-plan", "arm64-page-gaps", "offline-rebuild")}
        jobs["fast"] = {"result": "skipped"}
        jobs["tier-plan"]["outputs"] = outputs
        jobs["page-plan"]["outputs"] = {"needs_guest": "true"}
        jobs["m3"]["outputs"] = {"plan_id": value["plan_id"]}
        self.args.needs_json.write_text(json.dumps(jobs), encoding="utf-8")
        self.assertFalse(ci_tiers.required_gate(self.args)["evidence_verified"])
        for job, key in (("m3", "plan_id"), ("tier-plan", "native_matrix"), ("tier-plan", "run_full")):
            previous = jobs[job]["outputs"].pop(key)
            self.args.needs_json.write_text(json.dumps(jobs), encoding="utf-8")
            with self.assertRaises(ValueError):
                ci_tiers.required_gate(self.args)
            jobs[job]["outputs"][key] = previous
        jobs["m3"]["result"] = "skipped"
        self.args.needs_json.write_text(json.dumps(jobs), encoding="utf-8")
        with self.assertRaises(ValueError):
            ci_tiers.required_gate(self.args)
