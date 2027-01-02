# SPDX-License-Identifier: MIT
"""Real Git deltas through the semantic workflow, without network or repository history."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from git_fixture import fixture_clone, isolated_git_module as setUpModule

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import ci_tiers as ci
import verification_evidence as evidence
import verification_plan as planner
from ci_doc_impact import SKILLS
from ci_docs import check

POLICY = "\n#### R1-03 Inputs\nrequired\n#### R1-04 Next\n## 11. Identity\n## 12. Policy\n## 13. Risks\n"
GUIDE = "docs/notes/guide.md"


class DocumentationRouting(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        fixture_clone(self.root)
        for module in (ci, planner):
            context = patch.object(module, "ROOT", self.root)
            context.start()
            self.addCleanup(context.stop)
        env = patch.dict(os.environ, GITHUB_ACTIONS="false", GITHUB_STEP_SUMMARY=str(self.root / "summary"),
                         GITHUB_OUTPUT=str(self.root / "outputs"))
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("GITHUB_SHA", None)
        self.write("toolchains/qaplet.lock.json", "{}")
        self.write(".github/workflows/ci.yml", "{}")
        self.write(ci.ROADMAP, "Plan" + POLICY)
        self.write(GUIDE, "# Guide\n")
        self.base = self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=CI", "-c", "user.email=ci@localhost",
                                        "-c", "core.autocrlf=false", *args], cwd=self.root, encoding="utf-8").strip()

    def write(self, path, text):
        dest = self.root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(text.encode())
        self.git("add", "--", path)

    def commit(self):
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def event(self, push=False, replay=False):
        head = self.git("rev-parse", "HEAD")
        event = self.root / "event.json"
        payload = dict(repository={"default_branch": "main"}, before=self.base, after=head,
                       pull_request=dict(base=dict(sha=self.base), head=dict(sha=head),
                                         labels=[{"name": "ci:full-replay"}] if replay else []))
        event.write_text(json.dumps(payload), encoding="utf-8")
        return SimpleNamespace(event_name="push" if push else "pull_request", event_json=event,
                               ref="refs/heads/main" if push else "refs/pull/1/merge",
                               commit=head, changed_paths=None, conservative_diff=True, semantic=True)

    def select(self, **kwargs):
        change = ci.plan(self.event(**kwargs))
        return change, planner.build_semantic_plan(change)

    def assert_light(self):
        for push in (False, True):
            change, plan = self.select(push=push)
            self.assertEqual((change["execution_profile"], change["sensitive_paths"]), ("Docs", []))
            self.assertEqual((plan["change_scope"], plan["verification_level"]), (["docs"], "smoke"))
            self.assertEqual([c["id"] for c in plan["contracts"] if c["required"]],
                             ["planner.plan_generation", "input.lock_integrity"])
            self.assertEqual(plan["artifacts"], [])
            rows = planner.matrix(plan)
            self.assertEqual((rows["include"], rows["variants"]), ([], []))

    def assert_heavy(self, **kwargs):
        change, plan = self.select(**kwargs)
        self.assertEqual(change["admission_tier"], "full")
        self.assertEqual(plan["verification_level"], "qualification")
        self.assertEqual(plan["platform_scope"], "product")
        self.assertTrue({"offline_rebuild", "sdk_comparison", "evidence_bundle"} <= set(plan["artifacts"]))
        self.assertEqual(len(planner.matrix(plan)["variants"]), 2)
        if not kwargs:
            _, main = self.select(push=True)
            self.assertEqual(main["verification_level"], "targeted")
            self.assertTrue(planner.matrix(main)["include"])

    def test_add_and_edit_independent_explanations(self):
        for path in ("README.zh-CN.md", "CHANGELOG.md", "docs/architecture.md", "docs/development.md",
                     "docs/development/ci.md", "docs/development/ci-history.md",
                     "docs/plans/qaplet-release-history.md", *SKILLS):
            for body in ("# Added\n", "# Modified\n"):
                with self.subTest(path=path, body=body):
                    self.write(path, body)
                    self.commit()
                    self.assert_light()
                    self.base = self.git("rev-parse", "HEAD")
        self.write(ci.ROADMAP, "New introduction" + POLICY)
        self.commit()
        self.assert_light()
        self.assert_heavy(replay=True)

    def test_locale_and_changelog_require_a_proven_delta(self):
        paths = ["README.zh-CN.md", "CHANGELOG.md"]
        a = self.event()
        a.changed_paths = self.root / "paths.json"
        a.changed_paths.write_text(json.dumps(paths), encoding="utf-8")
        unverified = planner.build_semantic_plan(ci.plan(a))
        self.assertTrue(unverified["artifacts"])
        self.assertTrue(planner.matrix(unverified)["include"])
        for path in paths:
            self.write(path, "# Updated\n")
        self.commit()
        self.assert_light()
        change, _ = self.select()
        self.assertEqual((change["policy_version"], change["validation_profile"]), (3, "docs"))
        self.assertFalse(change["release_ready"])
        self.assertFalse(change["run_full"])
        self.assertEqual(change["m3_matrix"]["include"], [])
        for workload in ("mixed-10000", "soak-1h", "benchmark"):
            self.assertEqual(change["scheduled_workloads"][workload], "not_run")

    def test_policy_markers_and_bodies_must_survive(self):
        for policy in (POLICY.replace("required", "optional"), POLICY.replace("Policy", "New"),
                       POLICY.replace("## 13. ", ""), POLICY + "## 11. Again\n",
                       POLICY + "Prose\r## 11. Duplicate\n",
                       POLICY + "## 12. Duplicate\n", POLICY.replace("## 12. ", ""),
                       POLICY + "  ## 11. Indented\n", POLICY + "####\tR1-03 Another\n",
                       "\n~~~markdown" + POLICY + "~~~\n",
                       "\n<!--" + POLICY.replace("Next", "Next\n-->"),
                       "\n<pre>" + POLICY.replace("Next", "Next\n</pre>"),
                       POLICY.replace("R1-03", "R1-04").replace("R1-04 Next", "R1-03 Next")):
            with self.subTest(policy=policy):
                self.write(ci.ROADMAP, "Plan" + policy)
                self.commit()
                self.assert_heavy()

    def test_untrusted_paths(self):
        for path in ("docs/adr/0025-application-modes.md", "docs/development/node-files.md",
                     "docs/notes/release.md", "docs/guides/code.py.md", "README.py.md", "LICENSE", "SBOM.json",
                     "docs/unreviewed.md", "docs/guides/other/SKILL.md", ".agents/skills/other/SKILL.md",
                     ".agents/skills/project-goals/run.py", "scripts/ci_doc_impact.py",
                     "scripts/ci_tiers.py", "scripts/verification_plan.py", ".github/workflows/ci.yml",
                     "toolchains/qaplet.lock.json", "scripts/catalog/contracts.json", "src/runtime.c",
                     "include/qaplet.h", "examples/SDK-README.md", "src/node_events_source.h"):
            with self.subTest(path=path):
                self.write(path, "new input\n")
                self.commit()
                self.assert_heavy()
                self.git("read-tree", self.base)

    def test_mixed_changes_retain_product_obligations(self):
        for path in ("src/events.c", "src/runtime.c", "scripts/sdk.py", "src/tcp_transport.c",
                     "src/node_files_windows.inc", "scripts/arm64_guest.py", "examples/app.js"):
            self.write(path, "old\n")
            self.base = self.commit()
            self.write(path, "new\n")
            self.commit()
            original = [self.select(push=push)[1] for push in (False, True)]
            self.write(GUIDE, f"# About {path}\n")
            self.commit()
            for push, product in zip((False, True), original):
                with self.subTest(path=path, push=push):
                    _, mixed = self.select(push=push)
                    for key in ("contracts", "targets", "workloads", "artifacts", "gate_scope",
                                "verification_level", "pending_requirements"):
                        self.assertEqual(mixed[key], product[key], key)
                    for key in ("include", "variants"):
                        self.assertEqual(planner.matrix(mixed)[key], planner.matrix(product)[key])
        self.write("docs/architecture.md", "# Design\n")
        self.commit()
        self.assert_heavy()

    def test_full_replay_retains_support_jobs_for_new_documentation_classes(self):
        for path in ("docs/development.md", *SKILLS):
            self.write(path, "# Original\n")
            self.base = self.commit()
            self.write(path, "# Changed\n")
            self.commit()
            change, plan = self.select(replay=True)
            self.assertCountEqual(ci.support_jobs(change), ci.SUPPORT_JOBS)
            self.assertEqual(plan["verification_level"], "qualification")
            self.assertIn("sdk_comparison", plan["artifacts"])

    def test_topic_runtime_supply_ignores_verified_roadmap_prose(self):
        self.write("src/events.c", "old\n")
        self.base = self.commit()
        self.write("src/events.c", "new\n")
        self.commit()

        def topic_plan():
            a = self.event(push=True)
            a.ref = "refs/heads/topic"
            return planner.build_semantic_plan(ci.plan(a))

        product = topic_plan()
        self.write(ci.ROADMAP, "Only prose" + POLICY)
        self.commit()
        combined = topic_plan()
        self.assertEqual(combined["artifacts"], product["artifacts"])
        self.assertEqual(combined["contracts"], product["contracts"])
        self.assertEqual(planner.matrix(combined)["include"], planner.matrix(product)["include"])

    def test_only_verified_deltas_get_new_exemptions(self):
        a = self.event()
        a.changed_paths = self.root / "list.json"
        a.changed_paths.write_text(json.dumps(["docs/development.md"]), encoding="utf-8")
        plan = planner.build_semantic_plan(ci.plan(a))
        self.assertEqual(plan["verification_level"], "qualification")
        a.changed_paths.write_text(json.dumps(["README.md"]), encoding="utf-8")
        unverified = ci.plan(a)
        self.assertNotEqual(unverified["execution_profile"], "Docs")
        self.assertEqual(planner.build_semantic_plan(unverified)["change_scope"], ["unknown"])
        with patch.dict(os.environ, GITHUB_ACTIONS="true", GITHUB_EVENT_PATH=str(a.event_json)):
            with self.assertRaisesRegex(ValueError, "original Git diff"):
                ci.plan(a)
        self.write("docs/notes/more.md", "# More\n")
        self.commit()
        invalid = self.event(push=True)
        invalid.ref = "refs/unknown"
        self.assertNotEqual(planner.build_semantic_plan(ci.plan(invalid))["change_scope"], ["docs"])
        push = ci.plan(self.event(push=True))
        with patch("ci_evidence.actions_metadata") as fetch:
            self.assertFalse(planner.feedback_owner(push, planner.build_semantic_plan(push)))
            fetch.assert_not_called()

    def test_missing_diff_and_unsafe_file_transitions(self):
        self.assert_heavy()
        self.write(GUIDE, "# Changed\n")
        self.commit()
        with patch.object(ci, "raw_changes", side_effect=ValueError("Incomplete Git diff")):
            self.assert_heavy()
        self.git("update-index", "--chmod=+x", GUIDE)
        self.commit()
        self.assert_heavy()
        oid = self.git("rev-parse", "HEAD:" + GUIDE)
        self.git("update-index", "--cacheinfo", "120000," + oid + "," + GUIDE)
        self.commit()
        self.assert_heavy()
        self.git("update-index", "--force-remove", GUIDE)
        self.commit()
        self.assert_heavy()
        self.write("docs/notes/moved.md", "# Guide\n")
        self.commit()
        self.assert_heavy()

    def cli(self, *args, ok=True, module=planner):
        report = self.root / "report.json"
        with patch.object(sys, "argv", ["cli", *map(str, args), "--report", str(report)]), redirect_stdout(io.StringIO()):
            status = module.main()
        result = json.loads(report.read_bytes())
        self.assertEqual(status, 0 if ok else 1, result)
        return result

    def plan(self, ok=True):
        a = self.event()
        return self.cli("plan", "--event-name", a.event_name, "--ref", a.ref, "--event-json", a.event_json,
                        "--github-output", self.root / "outputs", ok=ok)

    def test_formal_plan_rejects_links_examples_and_version_drift(self):
        for bad in ("missing.md", "#absent"):
            self.write(GUIDE, f"[link]({bad})\n")
            self.commit()
            self.assertIn(GUIDE, self.plan(False)["reason"])
        self.write(GUIDE, "[go](#ghost)\n<!--\n## Ghost\n-->\n")
        self.commit()
        self.assertIn("missing anchor", self.plan(False)["reason"])
        self.write(GUIDE, "[go](#ghost)\n<pre>\n## Ghost\n</pre>\n")
        self.commit()
        self.assertIn("missing anchor", self.plan(False)["reason"])
        self.write(GUIDE, "# Valid\n")
        for name in ("README.md", "README.zh-CN.md", "docs/guides/portable-applications.md",
                     "docs/releases/v0.3.0-alpha.1.md", "docs/releases/v0.2.0-alpha.3/RELEASE-NOTES.md",
                     "docs/development/installer.md", "examples/onedir-bootstrap/README.md",
                     "docs/releases/v0.2.0-alpha.1/RELEASE-NOTES.md", "toolchains/cosmocc.acquisition.json",
                     "docs/guides/desktop-starter.md", "docs/guides/data-explorer.md", "examples/SDK-README.md",
                     "docs/specifications/qjb-v1.md", "docs/INDEX.md", "docs/development.md", "CHANGELOG.md", "LICENSE"):
            self.write(name, (ROOT / name).read_text(encoding="utf-8"))
        self.write("VERSION", "4.2.1-rc.7+driver\n")
        self.base = self.commit()
        zh = (self.root / "README.zh-CN.md").read_text(encoding="utf-8")
        self.write("README.zh-CN.md", zh + "\n")
        self.commit()
        self.plan()
        history = (self.root / "CHANGELOG.md").read_text(encoding="utf-8")
        row = next(line for line in history.splitlines() if "(docs/guides/portable-applications.md)" in line)
        self.write("CHANGELOG.md", row + "\n" + history.replace(row, ""))
        self.commit()
        self.assertIn("published CHANGELOG", self.plan(False)["reason"])
        self.write("CHANGELOG.md", history.replace("[Portable Application Runtime]", ""))
        self.commit()
        self.assertIn("published CHANGELOG", self.plan(False)["reason"])
        definition = "|".join(row.split("|")[:3]) + "| [Portable]: docs/guides/portable-applications.md |"
        self.write("CHANGELOG.md", history.replace(row, definition))
        self.commit()
        self.assertIn("published CHANGELOG", self.plan(False)["reason"])
        bad = "https://github.com/moorefu/qaplet/releases/tag/v9.9.9"
        for extra in (f"[bad]: {bad}", f"![bad]({bad})", f"<!-- [bad]({bad}) -->"):
            with self.subTest(extra=extra):
                self.write("CHANGELOG.md", history + f"\n{extra}\n")
                self.commit()
                self.assertIn("unexpected preview URL", self.plan(False)["reason"])
        guide = "docs/guides/portable-applications.md"
        referenced = row.replace(f"({guide})", "[guide]")
        self.assertNotEqual(row, referenced)
        self.write("CHANGELOG.md", history.replace(row, referenced) + f"\n[guide]: {guide}\n")
        self.commit()
        self.plan()
        self.write("CHANGELOG.md", history)
        hidden = zh.replace("```powershell", "<!--\n```powershell").replace("\n```\n", "\n```\n-->\n", 1)
        self.write("README.zh-CN.md", hidden)
        self.commit()
        self.assertIn("Quick start", self.plan(False)["reason"])
        self.write("README.zh-CN.md", zh.replace("pack pulse", "pack other"))
        self.commit()
        self.assertIn("Quick start", self.plan(False)["reason"])
        self.write("README.zh-CN.md", zh.replace("/releases/tag/v", "/releases/tag/v9"))
        self.commit()
        self.assertIn("inconsistent", self.plan(False)["reason"])
        for version, reason in (("01.2.3", "SemVer"), ("9.9.9", "published CHANGELOG")):
            for name in ("README.md", "README.zh-CN.md"):
                text = (ROOT / name).read_text(encoding="utf-8")
                tag = text.split("/releases/tag/v")[1].split(")")[0]
                self.write(name, text.replace(tag, version))
            self.commit()
            self.assertIn(reason, self.plan(False)["reason"])

    def test_formal_skill_checks_are_static_and_require_routes(self):
        self.assertEqual(set(check(ROOT, ["AGENTS.md"], related=True)["files"]), {"AGENTS.md", *SKILLS})
        for name in ("VERSION", "GLOSSARY.md", "docs/architecture.md", "docs/development.md",
                     "docs/development/ci.md", "docs/agents/review.md", "docs/agents/issue-tracker.md",
                     "docs/agents/triage-labels.md", "docs/agents/domain.md", "docs/adr/0014-embedded-builtins.md",
                     "docs/adr/0018-network-buffer-lifetime.md", "docs/adr/0015-ci-verification-scope.md",
                     "scripts/verification_plan.py", "scripts/catalog/contracts.json", ci.ROADMAP):
            self.write(name, (ROOT / name).read_text(encoding="utf-8"))
        self.base = self.commit()
        for name in ("AGENTS.md", *SKILLS):
            self.write(name, (ROOT / name).read_text(encoding="utf-8"))
        self.commit()
        self.plan()
        path = next(iter(SKILLS))
        text = (self.root / path).read_text(encoding="utf-8")
        for field in ("name:", "description:"):
            self.write(path, text.replace(field, "other:"))
            self.commit()
            self.assertIn("skill metadata", self.plan(False)["reason"])
        for invalid in ("null", "[]", '"unfinished', "false", " "):
            self.write(path, text.replace(text.splitlines()[2], "description: " + invalid))
            self.commit()
            self.assertIn("skill metadata" if invalid.strip() else "trailing whitespace", self.plan(False)["reason"])
        self.write(path, text.replace("../../../AGENTS.md", "../../../missing.md"))
        self.commit()
        self.assertIn("AGENTS.md", self.plan(False)["reason"])
        ref = "[项目约束](../../../AGENTS.md)"
        for invalid in ("![项目约束][policy]", "[ ][policy]", "unused"):
            with self.subTest(invalid=invalid):
                self.write(path, text.replace(ref, invalid) + "\n[policy]: ../../../AGENTS.md\n")
                self.commit()
                self.assertIn("AGENTS.md", self.plan(False)["reason"])
        for definition in ("policy", " "):
            with self.subTest(definition=definition):
                self.write(path, text.replace(ref, "[项目约束][ ]") + f"\n[{definition}]: ../../../AGENTS.md\n")
                self.commit()
                self.assertIn("blank link", self.plan(False)["reason"])
        for label, definition in (("policy", "policy"), ("", "项目约束")):
            with self.subTest(label=label):
                self.write(path, text.replace(ref, f"[项目约束][{label}]") + f"\n[{definition}]: ../../../AGENTS.md\n")
                self.commit()
                self.plan()
        self.write(path, text)
        agents = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        route = next(line for line in agents.splitlines() if path in line)
        self.write("AGENTS.md", agents.replace(route, "<!-- " + route + " -->"))
        self.commit()
        self.assertIn("route", self.plan(False)["reason"])
        self.write("AGENTS.md", agents.replace(route, route.replace("[", "![", 1)))
        self.commit()
        self.assertIn("route", self.plan(False)["reason"])
        self.write("AGENTS.md", agents.replace(route, "<pre>\n" + route + "\n</pre>"))
        self.commit()
        self.assertIn("route", self.plan(False)["reason"])
        self.write("AGENTS.md", "No routes\n")
        self.commit()
        self.assertIn("route", self.plan(False)["reason"])

    def test_plan_recomputation_and_required_workflow_results(self):
        self.write(GUIDE, "# Valid\n")
        self.commit()
        plan = self.plan()
        plan_file = self.root / "plan.json"
        plan_file.write_text(json.dumps(plan), encoding="utf-8")
        self.assertIn("needs_producer=false", (self.root / "outputs").read_text(encoding="utf-8").splitlines())
        matrix = self.cli("matrix", "--plan", plan_file)
        self.assertEqual((matrix["include"], matrix["variants"]), ([], []))
        self.assertEqual(self.plan(), plan)
        jobs = {k: {"result": "skipped"} for k in ("producer", "consumers", "variant-consumers", "offline-rebuild")}
        jobs.update(plan={"result": "success", "outputs": {"plan_id": plan["plan_id"]}}, checks={"result": "success"})

        def gate(ok, recomputed="success"):
            with patch.dict(os.environ, PLAN_RECOMPUTED=recomputed, CI_JOB_RESULTS=json.dumps(jobs)):
                return self.cli("gate", "--workflow", "--plan", plan_file, "--results", self.root / "results",
                                ok=ok, module=evidence)

        self.assertEqual(gate(True)["conclusion"], "no_product_execution_selected")
        for edits in ({"contracts": plan["contracts"][:1]}, {"artifacts": ["portable_supply"]},
                      {"targets": ["win-x64"]}, {"workloads": ["qualification_standard"]}):
            plan_file.write_text(json.dumps(dict(plan, **edits)), encoding="utf-8")
            self.assertEqual([r["reason"] for r in gate(False)["required_failures"]],
                             ["inconsistent documentation plan"])
        plan_file.write_text(json.dumps(plan), encoding="utf-8")
        gate(False, "failure")
        del jobs["checks"]
        gate(False)
        jobs["checks"] = {"result": "failure"}
        gate(False)
        jobs["checks"] = {"result": "success"}
        self.write("src/runtime.c", "changed")
        self.commit()
        product = self.plan()
        self.assertNotEqual(plan["plan_id"], product["plan_id"])
        plan_file.write_text(json.dumps(product), encoding="utf-8")
        jobs["plan"]["outputs"]["plan_id"] = product["plan_id"]
        gate(False)
        product.update(change_scope=["docs"], verification_level="smoke", gate_scope="core")
        plan_file.write_text(json.dumps(product), encoding="utf-8")
        gate(False)
