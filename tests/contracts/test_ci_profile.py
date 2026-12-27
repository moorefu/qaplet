"""CI v3 development feedback and qualification contracts."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from git_fixture import fixture_clone, isolated_git_module as setUpModule
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import ci_tiers

PREVIEW = "src/fixture_preview.js"


class Profile(unittest.TestCase):
    def test_archive_selection_depends_only_on_the_individual_lock(self):
        import installer_deps
        import verification_public_c as clients
        from verification_plan import build_semantic_plan
        plan = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="qualification"))
        keys = clients.archive_keys(plan)
        self.assertEqual(set(keys), {"cosmocc", "zig", "tls", "xz", "libarchive", "npm", "node", "typescript"})
        self.assertEqual(keys, clients.archive_keys(dict(plan, source={"commit": "f" * 40, "attempt": "2"})))
        lock = json.loads(installer_deps.LOCK.read_bytes())
        lock["xz"]["sha256"] = "1" * 64
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "installer.json"
            path.write_text(json.dumps(lock), encoding="utf-8")
            with patch.object(installer_deps, "LOCK", path):
                self.assertEqual(clients.archive_keys(plan), dict(keys, xz="1" * 64))

    def test_only_locked_archives_and_verified_base_are_shared(self):
        workflows = ROOT / ".github/workflows"
        job = json.loads((workflows / "acquire-nightly.yml").read_bytes())["jobs"]["warm"]
        self.assertIn("github.event.repository.default_branch", job["if"])
        self.assertNotIn("pull_request", job["if"])
        caches = {s["with"]["key"]: s["with"]["path"] for s in job["steps"]
                  if s.get("uses", "").startswith("actions/cache/save@") and "success()" in s.get("if", "")}
        self.assertEqual(len(caches), 11)
        for name in ("ci", "svc-scm", "svc-job", "m3-acceptance"):
            for job in json.loads((workflows / (name + ".yml")).read_bytes())["jobs"].values():
                for step in job.get("steps", []):
                    if step.get("uses", "").startswith("actions/cache"):
                        self.assertTrue(step["uses"].startswith("actions/cache/restore@"))
                        self.assertEqual(caches[step["with"]["key"]], step["with"]["path"])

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
            ("src/node_readline.c", {"terminal", "applications", "endurance"}, ["linux-x64"]),
            ("src/node_package_resolver.c", {"modules", "files"}, ["linux-x64", "win-x64"]),
            ("src/host_module.c", {"modules", "process"}, ["linux-x64", "win-x64"]),
        ):
            with self.subTest(path=path):
                value = self.select(path)
                self.assertTrue(groups <= set(value["m3_groups"].split(",")))
                self.assertTrue(value["run_fast"])
                self.assertEqual(value["m3_matrix"]["include"], [])
                self.assertEqual(value["extended_targets"], [])
                native = path.endswith((".c", ".inc"))
                self.assertEqual(value["pending_required"], ["development-full" if native else "integration"])
                self.assertEqual(value["planned_groups"], ["network", "packaging", "large-assets"])
                self.assertEqual(value["execution_status"], "not_run")
                integration = self.select(path, "pull_request")
                self.assertEqual((integration["tier"], integration["m3_mode"]), ("cross" if native else "integration", "targeted"))
                actual = [row["target"] for row in integration["m3_matrix"]["include"]]
                self.assertEqual(actual, list(ci_tiers.M3_TARGETS) if native else ["linux-x64", "win-x64"])
                self.assertTrue(set(targets) <= set(actual))
                self.assertTrue(groups <= set(integration["m3_groups"].split(",")))
                self.assertEqual(integration["qualification"], "deferred")
                self.assertEqual(integration["run_cross"], native)
                self.assertFalse(integration["run_fast"] or integration["run_full"])
        for name in ("push", "pull_request"):
            for path in ("README.md", "docs/guides/intro.md", ".scratch/demo/README.md"):
                docs = self.select(path, name)
                self.assertEqual(docs["m3_mode"], "none")
                self.assertFalse(any(docs["workflow_scope"].values()))
        self.args.changed_paths.write_text(json.dumps(["src/values.c", "tests/native/sdk_process_winchild.c"]),
                                           encoding="utf-8")
        self.args.event_name = "push"
        mixed = ci_tiers.plan(self.args)
        self.assertTrue(mixed["run_fast"] and not mixed["m3_matrix"]["include"])

    def test_development_cannot_grant_qualification(self):
        for path in ("src/modules.c", ".scratch/qaplet-m2/issues/27-strict-m2-evidence-gate.md", ".scratch/demo/issues/01-demo.md",
                     "include/qaplet.h", "scripts/ci_tiers.py", "scripts/sdk.py", "src/loop.c", "src/process.c",
                     "src/work.c", "src/new.c", "toolchains/qaplet.lock.json", "third_party/quickjs/source.lock.json",
                     "docs/development/node-files.md", "docs/plans/qaplet-release-roadmap.md",
                     "examples/SDK-README.md", "scripts/evidence_m3_native.py", "scripts/m2_process.py",
                     ".github/workflows/m0.yml", None):
            with self.subTest(path=path):
                feedback = self.select(path, ref="refs/heads/codex/m3.1-cosmocc-5.1.0")
                self.assertEqual(feedback["m3_mode"], "none")
                self.assertEqual(feedback["pending_required"], ["full-qualification"])
                self.assertFalse(feedback["run_full"])
                self.assertFalse(feedback["release_ready"])
                admission = self.select(path, "pull_request")
                self.assertTrue(admission["run_full"])
                self.assertEqual(admission["m3_mode"], "functional")
                self.assertEqual(admission["independent_replay"], "selected")
                self.assertEqual(admission["extended_targets"], [])
                self.assertEqual(admission["endurance"], "deferred")
                self.assertIn("full-qualification", admission["pending_required"])

    def test_real_diff_keeps_both_sides_of_rename_and_blocks_missing_base(self):
        directory = self.args.event_json.parent
        def git(*args):
            return subprocess.check_output(["git", "-c", "user.name=CI", "-c", "user.email=ci@localhost",
                                            *args], cwd=directory, text=True).strip()
        fixture_clone(directory)
        (directory / "contract.h").write_text("public", encoding="utf-8")
        git("add", "contract.h")
        git("commit", "-qm", "base")
        base = git("rev-parse", "HEAD")
        git("mv", "contract.h", "README.md")
        git("commit", "-qm", "rename")
        head = git("rev-parse", "HEAD")
        self.args.changed_paths = None
        self.args.ref = "refs/heads/topic"
        environment = dict(os.environ, GITHUB_ACTIONS="false")
        with patch.object(ci_tiers, "ROOT", directory), patch.object(ci_tiers, "identity", return_value={"sha256": "lock"}), \
                patch.object(os, "environ", environment):
            for name, payload in (("push", {"before": base, "after": head}),
                                  ("pull_request", {"pull_request": {"base": {"sha": base}, "head": {"sha": head}}})):
                self.args.event_name = name
                tested = head if name == "push" else "a" * 40
                environment["GITHUB_SHA"] = tested
                event = dict(payload, repository={"default_branch": "main", "token": "private"}, commits=["private"])
                if name == "pull_request":
                    event["pull_request"] = dict(payload["pull_request"], body="private")
                self.args.event_json.write_text(json.dumps(event), encoding="utf-8")
                result = ci_tiers.plan(self.args)
                self.assertEqual(result["event_inputs"], dict(payload, repository={"default_branch": "main"}))
                self.assertNotIn("private", json.dumps(result))
                self.assertEqual(result["commit"], tested)
                self.assertEqual(result["changed_paths"], ["README.md", "contract.h"])
                self.assertEqual(result["deleted_paths"], ["contract.h"])
                self.assertEqual(result["admission_tier"], "full")
                jobs = self.jobs(result)
                self.args.event_json.write_text(json.dumps(result), encoding="utf-8")
                del environment["GITHUB_SHA"]
                self.assertEqual(self.gate(jobs)["plan_id"], result["plan_id"])
                result["event_inputs"]["repository"]["default_branch"] = "other"
                self.args.event_json.write_text(json.dumps(result), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "plan_id"):
                    self.gate(jobs)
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

    def test_local_plan_replays_only_validated_dispatch_inputs(self):
        directory = self.args.event_json.parent
        retained = directory / "plan.json"
        replayed = directory / "replayed.json"
        command = [sys.executable, str(ROOT / "scripts/ci_tiers.py"), "plan", "--event-name", "workflow_dispatch",
                   "--ref", "refs/heads/main", "--event-json"]
        environment = dict(os.environ, GITHUB_ACTIONS="false", GITHUB_SHA="a" * 40)
        for inputs in ({"tier": "full"}, {"workload": "native-and-soak"}):
            event = {"inputs": dict(inputs, token="private"), "repository": {"default_branch": "main", "url": "private"}}
            self.args.event_json.write_text(json.dumps(event), encoding="utf-8")
            subprocess.run([*command, self.args.event_json, "--report", retained], env=environment, check=True,
                           capture_output=True, timeout=20)
            original = json.loads(retained.read_text(encoding="utf-8"))
            self.assertEqual(original["event_inputs"], {"inputs": inputs, "repository": {"default_branch": "main"}})
            self.assertTrue(original["write_cache"])
            self.assertNotIn("private", json.dumps(original))
            subprocess.run([*command, retained, "--commit", original["commit"], "--report", replayed],
                           env=dict(environment, GITHUB_SHA="b" * 40), check=True, capture_output=True, timeout=20)
            self.assertEqual(json.loads(replayed.read_text(encoding="utf-8"))["plan_id"], original["plan_id"])

    def test_actions_gate_requires_runner_event_even_for_a_matching_retained_plan(self):
        tested = "a" * 40
        runner_event = self.args.event_json
        self.args.changed_paths = self.args.needs_json = self.args.commit = None
        self.args.event_name, self.args.ref = "workflow_dispatch", "refs/heads/main"
        runner_event.write_text('{"inputs":{"tier":"full"}}', encoding="utf-8")
        runner = dict(os.environ, GITHUB_ACTIONS="true", GITHUB_SHA=tested, GITHUB_RUN_ID="123",
                      GITHUB_RUN_ATTEMPT="1", GITHUB_REPOSITORY="owner/project", GITHUB_REF=self.args.ref,
                      GITHUB_EVENT_NAME=self.args.event_name, GITHUB_EVENT_PATH=str(runner_event))
        with patch.object(os, "environ", runner), \
                patch.object(ci_tiers, "git_read", return_value=tested.encode()):
            original = ci_tiers.plan(self.args)
            runner["CI_JOB_RESULTS"] = json.dumps(self.jobs(original))
            retained = runner_event.with_name("plan.json")
            retained.write_text(json.dumps(original), encoding="utf-8")
            self.args.event_json = retained
            self.assertEqual(ci_tiers.m3_gate(self.args)["plan_id"], original["plan_id"])
            runner["GITHUB_EVENT_PATH"] = str(retained)
            with self.assertRaisesRegex(ValueError, "local replay"):
                ci_tiers.m3_gate(self.args)
            self.args.needs_json = runner_event.with_name("unused.json")
            for gate in (ci_tiers.m3_gate, ci_tiers.required_gate):
                with self.assertRaisesRegex(ValueError, "actual job results"):
                    gate(self.args)

    def jobs(self, selection):
        outputs = {key: ci_tiers.output_value(selection[key]) for key in ci_tiers.M3_OUTPUTS}
        jobs = {"m3-plan": {"result": "success", "outputs": outputs}}
        selected = {"none": [], "native": ["native"], "functional": ["native"],
                    "extended": ["native", "extended-endurance"]}[selection["m3_mode"]]
        if selection["independent_replay"] == "selected":
            selected.append("pr-replay")
        if selection["validation_profile"] == "full" or selection["m3_mode"] == "functional":
            selected.extend(("early-guest", "pr-replay"))
        for name in ("early-guest", "supply", "oracle-inputs", "native", "extended-endurance", "pr-replay"):
            run = name in selected or bool(selected) and name in ("supply", "oracle-inputs")
            jobs[name] = {"result": "success" if run else "skipped"}
        jobs["early-guest"]["outputs"] = {"plan_id": selection["plan_id"], "mode": selection["m3_mode"]}
        jobs["pr-replay"]["outputs"] = {"plan_id": selection["plan_id"], "mode": selection["m3_mode"]}
        for name, prefixes, start in (("supply", ("", "sdk-", "c-", "npm-"), 1), ("oracle-inputs", ("", "typescript-"), 5)):
            jobs[name]["outputs"] = {key + "artifact-id": str(index) for index, key in enumerate(prefixes, start)}
        return jobs

    def gate(self, jobs):
        self.args.needs_json.write_text(json.dumps(jobs), encoding="utf-8")
        return ci_tiers.m3_gate(self.args)

    @patch.object(ci_tiers, "CRYPTO_INPUTS", set())
    @patch.object(ci_tiers, "CRYPTO_NATIVE", set())
    def test_unregistered_infrastructure_keeps_its_risk(self):
        for path in ("src/builtins.json", "scripts/embed_builtins.py", "src/crypto_sha256.c", "src/crypto_sha256.h"):
            plan = self.select(path, "pull_request")
            self.assertFalse(plan["run_crypto"])
            self.assertEqual(plan["validation_profile"], "full" if path.endswith(".json") else "qualification")

    @patch.object(ci_tiers, "CRYPTO_INPUTS", {PREVIEW})
    @patch.object(ci_tiers, "CRYPTO_NATIVE", {"src/fixture_preview.c"})
    def test_preview_and_shared_ownership_have_distinct_requirements(self):
        for path in ci_tiers.CRYPTO_INPUTS:
            push = self.select(path, "push", "refs/heads/main")
            self.assertTrue(push["run_fast"])
            self.assertFalse(push["run_crypto"])
            plan = self.select(path, "pull_request")
            self.assertEqual(plan["m3_groups"], "buffer-stream,endurance,engine,modules")
            self.assertTrue(plan["run_crypto"])
            self.assertEqual(plan["qualification"], "deferred")
            self.assertEqual([k for k, v in plan["workflow_scope"].items() if v], ["m0"])
            self.assertEqual([r["target"] for r in plan["m3_matrix"]["include"]], ["linux-x64", "win-x64"])
        for path in ci_tiers.CRYPTO_NATIVE:
            plan = self.select(path, "pull_request")
            self.assertTrue(plan["run_crypto"] and plan["run_full"], path)
        for path in (*ci_tiers.CRYPTO_NATIVE, "src/node_resources.c", "src/runtime.c", "src/new_builtin.js",
                     "scripts/embed_builtins_other.py", ".github/workflows/m3-acceptance.yml"):
            plan = self.select(path, "pull_request")
            self.assertTrue(plan["run_full"], path)
            self.args.changed_paths.write_text(json.dumps([PREVIEW, path]), encoding="utf-8")
            mixed = ci_tiers.plan(self.args)
            self.assertTrue(mixed["run_full"] and mixed["run_crypto"])
        for path in ("src/runtime.c", "src/modules.c", "src/cli.c", "src/node_files.c"):
            self.assertFalse(self.select(path, "pull_request")["run_crypto"], path)
        self.assertTrue(self.replay_plan(PREVIEW)["run_crypto"])

    def test_installer_requires_both_consumers_and_verified_supply(self):
        for path in ("src/install_archive.c", "scripts/qjb_preview.py", "scripts/capabilities.py",
                     "scripts/installer_smoke.py", "tests/fixtures/node-fsync/data.txt",
                     "examples/onedir-bootstrap/main.mjs", "toolchains/installer-deps.lock.json"):
            plan = self.select(path, "pull_request")
            self.assertTrue(plan["run_crypto"] and plan["run_installer"], path)
            self.assertIn("engine", plan["m3_groups"].split(","))
            targets = {row["target"] for row in plan["m3_matrix"]["include"]}
            self.assertTrue({"linux-x64", "win-x64"} <= targets)
            self.assertFalse(self.select(path, "push")["run_installer"])
        for path in ("src/cli.c", "src/node_crypto.js", "README.md"):
            self.assertFalse(self.select(path, "pull_request")["run_installer"])
        plan = self.select("toolchains/installer-deps.lock.json", "pull_request")
        self.assertEqual(plan["validation_profile"], "qualification")
        jobs = self.jobs(plan)
        with self.assertRaisesRegex(ValueError, "Missing Installer supply"):
            self.gate(jobs)

    def test_gate_requires_exact_jobs_artifacts_and_plan(self):
        self.args.commit = "a" * 40
        for name, path, mode, inputs in (
                ("push", "README.md", "none", {}),
                ("push", "src/node_files_windows.inc", "none", {}),
                ("pull_request", "include/qaplet.h", "functional", {}),
                ("workflow_dispatch", None, "native", {"workload": "native"}),
                ("workflow_dispatch", None, "extended", {"workload": "native-and-soak"}),
                ("workflow_dispatch", None, "native", {"tier": "full"}),
                ("schedule", None, "native", {}),
                ("push", None, "functional", {})):
            ref = "refs/tags/v1.0-rc1" if name == "push" and not path else "refs/heads/topic"
            selection = self.select(path, name, ref, **inputs)
            self.assertEqual(selection["m3_mode"], mode)
            if name == "workflow_dispatch" and mode != "extended":
                self.assertIn("full-qualification", selection["pending_required"])
            if "workload" in inputs:
                self.assertIn("m0-full", selection["pending_required"])
            jobs = self.jobs(selection)
            result = self.gate(jobs)
            if ref.startswith("refs/tags/"):
                self.assertTrue({"early-guest", "pr-replay"} <= set(result["selected_jobs"]))
                for job in ("early-guest", "pr-replay"):
                    for outputs in ({}, {"plan_id": selection["plan_id"], "mode": "native"},
                                    {"plan_id": "wrong", "mode": mode}):
                        with patch.dict(jobs[job], outputs=outputs), self.assertRaises(ValueError):
                            self.gate(jobs)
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
                with patch.dict(jobs["supply"]["outputs"], {"sdk-artifact-id": "1"}), self.assertRaises(ValueError):
                    self.gate(jobs)
                del jobs["supply"]["outputs"]["sdk-artifact-id"]
                with self.assertRaises(ValueError):
                    self.gate(jobs)

    def replay_plan(self, path):
        self.select(path, "pull_request")
        self.args.event_json.write_text(json.dumps({"pull_request": {"labels": [{"name": "ci:full-replay"}]}}), encoding="utf-8")
        plan = ci_tiers.plan(self.args)
        self.assertTrue(plan["run_full"])
        self.assertEqual(plan["independent_replay"], "selected")
        return plan

    def test_build_rejects_successful_but_inconsistent_workflow(self):
        for path, wrong_mode in (("src/runtime.c", "extended"), ("include/qaplet.h", "native")):
            jobs = self.jobs(self.replay_plan(path))
            for mode in (None, wrong_mode):
                jobs["pr-replay"]["outputs"]["mode"] = mode
                with self.assertRaisesRegex(ValueError, "strict PR replay"):
                    self.gate(jobs)
        self.args.commit = "a" * 40
        value = self.replay_plan("include/qaplet.h")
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
        jobs.update({key: {"result": "skipped"} for key in ci_tiers.SUPPORT_JOBS})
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
