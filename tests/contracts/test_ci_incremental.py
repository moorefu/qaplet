"""Real Git selection, documentation and redundant feedback regression cases."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import ci_tiers as ci

# moorefu/qaplet#14, 5d736c23 on f2b9896f. Only the locale was new.
DOCS = ["CHANGELOG.md", "README.md", "README.zh-CN.md", "docs/INDEX.md", ci.ROADMAP]
POLICY = "\n#### R1-03 M2\ncontracts\n#### R1-04 Preview\n## 11. Identity\n## 12. Acceptance\n## 13. Risks\n"


class Incremental(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=CI", "-c", "user.email=ci@localhost",
                                        "-c", "core.autocrlf=false", *args], cwd=self.root, text=True).strip()

    def save(self, path, data):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data.encode("utf-8"))
        self.git("add", path)

    def commit(self):
        self.git("commit", "-qm", "test")
        return self.git("rev-parse", "HEAD")

    def scoped(self, context):
        self.addCleanup(context.stop)
        context.start()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q")
        self.save("toolchains/qaplet.lock.json", "{}")
        self.save("src/values.c", "original")
        for path in set(DOCS) - {"README.zh-CN.md"}:
            self.save(path, "old" + (POLICY if path == ci.ROADMAP else ""))
        self.base = self.commit()
        self.git("update-ref", "refs/remotes/origin/main", self.base)
        for path in DOCS:
            self.save(path, "updated" + (POLICY if path == ci.ROADMAP else ""))
        self.head = self.commit()
        self.scoped(patch.object(ci, "ROOT", self.root))
        self.scoped(patch.object(os, "environ", dict(os.environ, GITHUB_ACTIONS="false")))
        self.args = SimpleNamespace(event_json=self.root / "event", ref="refs/heads/topic", changed_paths=None,
                                    needs_json=None, commit=None)

    def select(self, event="pull_request", **inputs):
        self.args.event_name = event
        payload = dict(repository={"default_branch": "main"}, before="0"*40, after=self.head, inputs=inputs,
                       pull_request={"head": {"sha": self.head}, "base": {"sha": self.base}})
        self.args.event_json.write_text(json.dumps(payload), encoding="utf-8")
        return ci.plan(self.args)

    def test_docs_gate_requires_planner_and_unexecuted_product_jobs(self):
        self.select("push")
        os.environ.update(GITHUB_EVENT_NAME="push", GITHUB_ACTIONS="true", GITHUB_SHA=self.head,
                          GITHUB_REF=self.args.ref, GITHUB_EVENT_PATH=str(self.args.event_json))
        plan = self.select("push")
        jobs = {name: {"result": "skipped"} for name in ("fast", "portable-build", "native-startup",
                "page-plan", "arm64-page-gaps", "startup-matrix", "full-core", "offline-rebuild")}
        outputs = {key: ci.output_value(plan[key]) for key in ci.TIER_OUTPUTS}
        jobs["tier-plan"] = {"result": "success", "outputs": outputs}
        jobs["m3"] = {"result": "success", "outputs": {"plan_id": plan["plan_id"]}}
        os.environ["CI_JOB_RESULTS"] = json.dumps(jobs)
        gate = ci.required_gate(self.args)
        self.assertEqual(gate["product_scope"], "not_applicable")
        self.assertFalse(gate["evidence_verified"])
        for name, outcome in (("fast", "success"), ("fast", "failure"), ("tier-plan", "failure"),
                              ("m3", "cancelled")):
            os.environ["CI_JOB_RESULTS"] = json.dumps(dict(jobs, **{name: dict(jobs[name], result=outcome)}))
            with self.assertRaises(ValueError):
                ci.required_gate(self.args)

    def test_pr14_and_first_push(self):
        for event in ("push", "pull_request"):
            result = self.select(event)
            self.assertEqual(result["changed_paths"], DOCS)
            self.assertEqual(result["added_paths"], ["README.zh-CN.md"])
            self.assertEqual(result["diff_base"], self.base)
            self.assertEqual(result["execution_profile"], "Docs")
            self.assertFalse(any(result["workflow_scope"].values()))
            self.assertFalse(any(row["required"] for row in result["contracts"]))
            self.assertEqual(result["m3_mode"], "none")
            self.assertTrue(result["skip_reasons"]["product"])
        self.git("update-ref", "-d", "refs/remotes/origin/main")
        self.assertEqual(self.select("push")["admission_tier"], "full")

    def test_sync_excludes_only_identical_main_changes(self):
        self.git("checkout", "-qb", "upstream", self.base)
        self.save("scripts/ci_tiers.py", "new planner")
        self.save("src/loop.c", "main change")
        main = self.commit()
        self.git("update-ref", "refs/remotes/origin/main", main)
        self.git("checkout", "-qb", "topic", self.head)
        self.save("README.md", "verify approved asset")
        self.commit()
        self.git("merge", "--no-commit", "upstream")
        before = self.head
        self.head = self.commit()
        self.select("push")
        payload = json.loads(self.args.event_json.read_text(encoding="utf-8"))
        payload.update(before=before)
        self.args.event_json.write_text(json.dumps(payload), encoding="utf-8")
        result = ci.plan(self.args)
        self.assertEqual(result["changed_paths"], ["README.md"])
        self.assertEqual(result["imported_paths"], ["scripts/ci_tiers.py", "src/loop.c"])
        self.assertEqual(result["execution_profile"], "Docs")
        self.save("src/loop.c", "different resolution")
        self.git("commit", "--amend", "--no-edit", "-q")
        payload.update(after=self.git("rev-parse", "HEAD"))
        self.args.event_json.write_text(json.dumps(payload), encoding="utf-8")
        self.assertEqual(ci.plan(self.args)["admission_tier"], "full")
        self.args.ref = "refs/heads/main"
        self.assertEqual(ci.plan(self.args)["imported_paths"], [])

    def test_mixed_policy_rename_delete_and_unknown(self):
        self.save("src/values.c", "code")
        self.head = self.commit()
        self.assertEqual(self.select()["execution_profile"], "Integration")
        for item in ("contracts", "Identity", "Acceptance"):
            self.save(ci.ROADMAP, "updated" + POLICY.replace(item, "changed"))
            self.head = self.commit()
            self.assertTrue(self.select()["run_full"])
        self.save(ci.ROADMAP, "updated" + POLICY)
        self.git("mv", "README.md", "README.de.md")
        self.head = self.commit()
        self.assertEqual(self.select()["deleted_paths"], ["README.md"])
        self.assertTrue(self.select()["run_full"])
        self.git("rm", "-q", "CHANGELOG.md")
        self.head = self.commit()
        self.assertIn("CHANGELOG.md", self.select()["deleted_paths"])
        self.assertTrue(self.select()["run_full"])
        for name in ("docs/tutorials/SDK-README.md", "docs/adr/LICENSES/MIT.md", "unknown.md", "docs/guides/LICENSE.md", "docs/releases/v1/README.md",
                     "docs/development/node-files.md", "docs/guides/NOTICE.md", "examples/SDK-README.md",
                     "README.sdk.md", "docs/plans/qaplet-ci-execution-profile-v2.md"):
            self.assertEqual(ci.classify([name])[0], 3, name)
        for name in ("README.zh-Hans.md", "README.en.md", "docs/notes/new.md"):
            self.assertTrue(ci.documentation(name))

    def test_manual_functional_full_is_not_qualification(self):
        run = self.select("workflow_dispatch", tier="functional-full")
        self.assertTrue(run["run_full"] and run["run_cli"])
        self.assertEqual((run["stage"], run["m3_mode"]), ("diagnostic", "native"))
        self.assertEqual(run["pending_required"], ["full-qualification"])
        self.assertFalse(run["release_ready"])
        self.assertEqual(self.select("workflow_dispatch", tier="full")["m3_mode"], "native")

    def test_long_workloads_are_opt_in_only(self):
        self.save("src/runtime.c", "new resource owner")
        self.head = self.commit()
        for event in ("push", "pull_request", "schedule", "workflow_dispatch"):
            result = self.select(event, tier="full")
            self.assertNotEqual(result["m3_mode"], "extended")
            self.assertEqual(result["extended_targets"], [])
            self.assertEqual(set(result["long_tests"].values()), {"deferred"})
            self.assertFalse(any(c["required"] for c in result["contracts"] if c["id"] == "runtime-soak"))
        self.args.ref = "refs/tags/v0.2.0-alpha.1"
        self.assertEqual(self.select("push")["endurance"], "deferred")
        manual = self.select("workflow_dispatch", workload="native-and-soak")
        self.assertEqual(manual["extended_targets"], ["linux-x64", "win-x64"])
        self.assertEqual(manual["long_tests"]["soak-1h"], "selected")
        self.assertEqual(manual["long_tests"]["soak-24h"], "deferred")
        self.assertFalse(manual["release_ready"])

    def test_console_integration_and_shared_ownership_escalation(self):
        # PR #19. Same nine paths and kinds of edits, in an isolated Git repository.
        files = ["docs/development/sdk.md", "src/cli.c", "src/stdio.c", "scripts/sdk_node_stdio.py",
                 "scripts/sdk_cli.py", "tests/contracts/test_sdk_cli_backpressure.py"]
        fixture = "tests/fixtures/node-stdio/windows-cli.mjs"
        regular = ".regular=value.kind==QAPLET_STDIO_FILE || sync_pipe,"
        sdk = ('# producer\nRECIPE += ("scripts/sdk_node_stdio.py",)\nRECIPE += ()\n'
               'def consume(args, report, directory):\n    pass\ndef main(): pass\n')
        self.save("src/io.c", regular)
        self.save("scripts/sdk.py", sdk)
        for path in files:
            self.save(path, "before")
        self.base = self.commit()
        self.git("update-ref", "refs/remotes/origin/main", self.base)
        for path in files + [fixture]:
            self.save(path, "after")
        self.save("src/io.c", regular.replace("sync_pipe", "(IsWindows() && value.kind==QAPLET_STDIO_OTHER) || sync_pipe"))
        revised = sdk.replace('",)', '", "scripts/node_clack_console.py")').replace('    pass', '    inspect_cli()')
        self.save("scripts/sdk.py", revised)
        self.head = self.commit()
        push = self.select("push")
        self.assertTrue(push["run_fast"] and push["m3_mode"] == "none")
        plan = self.select()
        self.assertEqual(plan["tier"], "integration")
        self.assertEqual(plan["m3_groups"], "endurance,engine,process,terminal")
        self.assertEqual([r["target"] for r in plan["m3_matrix"]["include"]], ["linux-x64", "win-x64"])
        self.assertFalse(any(plan[key] for key in ("run_fast", "run_cross", "run_full", "run_cli")))
        self.assertEqual(plan["independent_replay"], "deferred")
        self.assertEqual(plan["qualification"], "deferred")
        self.save("scripts/sdk.py", revised.replace("producer", "other"))
        self.head = self.commit()
        self.assertTrue(self.select()["run_full"])
        self.save("scripts/sdk.py", revised)
        self.save("src/io.c", "alter_shared_ownership();")
        self.head = self.commit()
        self.assertTrue(self.select()["run_full"])

    def test_only_the_reviewed_scheduling_delta_can_skip_product_builds(self):
        planner, workflow = "scripts/ci_tiers.py", ".github/workflows/m3-acceptance.yml"
        test = "tests/contracts/test_ci_profile.py"
        original = json.loads((ROOT / workflow).read_text(encoding="utf-8"))
        marker = 'POLICY_DELTA = "' + "0"*64 + '"\n'
        self.save(planner, "def decision(): return 1\n")
        self.save(workflow, json.dumps(original))
        self.save(test, "test_old_mode()")
        self.save("scripts/ci_m3_replay.py", "reader()")
        self.base = self.commit()
        self.git("update-ref", "refs/remotes/origin/main", self.base)
        reviewed = marker + "def decision(): return 2\n"
        self.save(planner, reviewed)
        self.save(test, "test_new_mode()")
        self.head = snapshot = self.commit()
        self.assertTrue(self.select()["run_full"])
        digest = ci.policy_digest(ci.raw_changes(self.base, snapshot))
        self.assertIsNotNone(digest)
        self.scoped(patch.object(ci, "POLICY_DELTA", digest))
        self.save(planner, reviewed.replace("0"*64, digest))
        self.head = snapshot = self.commit()
        for event in ("push", "pull_request"):
            plan = self.select(event)
            self.assertEqual(plan["execution_profile"], "CI Policy")
            self.assertEqual({key for key, enabled in plan["workflow_scope"].items() if enabled},
                             {"foundation", "workflow_tools"})
            self.assertEqual(plan["m3_mode"], "none")
            self.assertFalse(plan["run_cross"] or plan["run_fast"])
        for path, value in ((workflow, json.dumps(dict(original, permissions={"contents": "write"}))),
                            (workflow, json.dumps(original).replace("python scripts/", "other scripts/")),
                            (planner, reviewed + "def required_gate(): return True\n"),
                            (planner, reviewed + "def m3_gate(): return True\n"),
                            (planner, reviewed + marker),
                            (test, "test_unrelated()"),
                            ("scripts/ci_m3_replay.py", "changed()"),
                            ("src/values.c", "changed"),
                            (ci.ROADMAP, POLICY.replace("contracts", "changed"))):
            self.save(path, value)
            self.head = self.commit()
            self.assertTrue(self.select()["run_full"], path)
            self.git("restore", "--source", snapshot, "--", path)
            self.git("add", path)
        self.save("unknown", "new")
        self.head = self.commit()
        self.assertTrue(self.select()["run_full"])

    def test_push_delegation_requires_current_pr_and_gate_recheck(self):
        self.save("src/values.c", "code")
        self.head = self.commit()
        os.environ.update(GITHUB_EVENT_NAME="push", GITHUB_ACTIONS="true", GITHUB_SHA=self.head,
                          GITHUB_REF=self.args.ref, GITHUB_EVENT_PATH=str(self.args.event_json),
                          GITHUB_REPOSITORY="owner/project")
        plan = self.select("push")
        repo = {"full_name": "owner/project", "id": 42}
        pr = {"head": dict(repo=repo, sha=self.head, ref="topic"), "base": dict(repo=repo, sha=self.base, ref="main")}
        run = dict(id=17, event="pull_request", path=".github/workflows/m0.yml", head_sha=self.head,
                   head_branch="topic", repository=repo, head_repository=repo, status="in_progress",
                   conclusion=None, pull_requests=[pr])
        with patch("ci_evidence.actions_metadata") as metadata:
            for change in ({"event": "push"}, {"head_sha": self.base}, {"head_branch": "wrong"},
                           {"head_repository": {"full_name": "fork/project"}}, {"pull_requests": []},
                           {"conclusion": "cancelled"}, {"path": "other"}):
                metadata.return_value = json.dumps({"workflow_runs": [dict(run, **change)]})
                self.assertEqual(ci.push_feedback_owner(plan), "")
            from http.client import IncompleteRead
            for error in (TimeoutError(), IncompleteRead(b"partial")):
                metadata.side_effect = error
                self.assertEqual(ci.push_feedback_owner(plan), "")
            self.assertEqual(ci.push_feedback_owner(dict(plan, deleted_paths=["README.zh-CN.md"])), "")
            metadata.side_effect = None
            metadata.return_value = json.dumps({"workflow_runs": [run]})
            self.assertEqual(ci.push_feedback_owner(plan), "17")
            # A policy reversion can leave the roadmap in the cumulative PR as prose only.
            self.assertEqual(ci.push_feedback_owner(dict(plan, sensitive_paths=[ci.ROADMAP])), "")
            self.assertEqual(ci.push_feedback_owner(dict(plan, admission_tier="full")), "")
            self.assertEqual(ci.push_feedback_owner(dict(plan, sensitive_paths=["src/other.c"])), "")
            self.assertEqual(ci.push_feedback_owner(dict(plan, event="pull_request")), "")
            self.assertEqual(ci.push_feedback_owner(dict(plan, ref="refs/heads/main")), "")
            jobs = {name: {"result": "skipped"} for name in ("m3", "fast", "portable-build", "native-startup",
                    "page-plan", "arm64-page-gaps", "startup-matrix", "full-core", "offline-rebuild")}
            outputs = {key: ci.output_value(plan[key]) for key in ci.TIER_OUTPUTS}
            jobs["tier-plan"] = {"result": "success", "outputs": dict(outputs, feedback_run="17")}
            os.environ["CI_JOB_RESULTS"] = json.dumps(jobs)
            metadata.return_value = json.dumps(run)
            gate = ci.required_gate(self.args)
            self.assertEqual(gate["admission_status"], "pending_required")
            self.assertEqual(gate["selected_jobs"], [])
            self.assertFalse(gate["release_ready"] or gate["evidence_verified"])
            for change in ({"id": 18}, {"conclusion": "failure"}, {"head_sha": self.base}):
                metadata.return_value = json.dumps(dict(run, **change))
                with self.assertRaises(ValueError):
                    ci.required_gate(self.args)
            metadata.side_effect = IncompleteRead(b"partial")
            with self.assertRaises(ValueError):
                ci.required_gate(self.args)
            metadata.side_effect = None
            metadata.return_value = json.dumps(run)
            jobs["fast"]["result"] = "failure"
            os.environ["CI_JOB_RESULTS"] = json.dumps(jobs)
            with self.assertRaises(ValueError):
                ci.required_gate(self.args)
