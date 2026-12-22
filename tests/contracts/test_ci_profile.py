"""CI v3 development feedback and qualification contracts."""
import hashlib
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
import ci_tiers
import ci_targeted
import m3_ci
import startup
from workflow_support import identity, write_json

PREVIEW = "src/fixture_preview.js"
APP = "fixture.mjs.com"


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
        selected = {"none": [], "native": ["native"], "functional": ["native"], "targeted": ["targeted"],
                    "extended": ["native", "extended-endurance"]}[selection["m3_mode"]]
        if selection["independent_replay"] == "selected":
            selected.append("pr-replay")
        if selection["validation_profile"] == "full" or selection["m3_mode"] == "functional":
            selected.extend(("early-guest", "pr-replay"))
        for name in ("early-guest", "supply", "oracle-inputs", "targeted", "native",
                     "native-deferred", "extended-endurance", "pr-replay"):
            run = name in selected or bool(selected) and name in ("supply", "oracle-inputs")
            jobs[name] = {"result": "success" if run else "skipped"}
        if any(row.get("target") == ci_tiers.DISABLED_NATIVE_TARGET and not row.get("required", True)
               for row in selection["m3_matrix"]["include"]):
            jobs["native-deferred"]["result"] = "success"
        jobs["early-guest"]["outputs"] = {"plan_id": selection["plan_id"], "mode": selection["m3_mode"]}
        jobs["pr-replay"]["outputs"] = {"plan_id": selection["plan_id"], "mode": selection["m3_mode"]}
        for name, prefixes, start in (("supply", ("", "sdk-", "c-", "npm-"), 1), ("oracle-inputs", ("", "typescript-"), 5)):
            jobs[name]["outputs"] = {key + "artifact-id": str(index) for index, key in enumerate(prefixes, start)}
        return jobs

    def gate(self, jobs):
        self.args.needs_json.write_text(json.dumps(jobs), encoding="utf-8")
        # Path-only fixtures have no hosted run. Supply its independently fixed
        # context at the provider boundary after the ordinary plan checks.
        verify = ci_targeted.verify

        def with_context(results, selection, replay):
            return verify(results, dict(selection, run_context=self.run_context), replay)

        with patch.object(ci_targeted, "verify", with_context):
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

    def targeted_evidence(self, plan, jobs):
        directory = self.args.event_json.parent / plan["plan_id"][:12]
        self.args.needs_json = directory / "jobs.json"
        self.run_context = dict(GITHUB_RUN_ID="10", GITHUB_RUN_ATTEMPT="2", GITHUB_REPOSITORY="owner/repo",
                                repository_id=91, head_repository_id=91, head_branch="topic")
        environment = patch.dict(os.environ, GITHUB_RUN_ID="10", GITHUB_RUN_ATTEMPT="2",
                                 GITHUB_REPOSITORY="owner/repo", GITHUB_REPOSITORY_ID="91")
        environment.start()
        self.addCleanup(environment.stop)
        suffix = "-" + plan["commit"] + "-2"
        rows = []

        def archive(name, number):
            rows.append(dict(name=name, id=int(number), expired=False, size_in_bytes=123,
                             digest="sha256:" + "f" * 64, workflow_run=dict(id=10, head_sha=plan["commit"],
                             repository_id=91, head_repository_id=91, head_branch="topic")))

        for name, number in ci_targeted.inputs(jobs).items():
            archive(name + suffix, number)
        for index, host in enumerate(plan["m3_matrix"]["include"], 7):
            target = host["target"]
            root = directory / target
            # Gate tests model the provider boundary. The host tests below
            # construct originals and call summarize directly.
            jobs["supply"]["outputs"]["lineage-sha256"] = "b" * 64
            binding = ci_targeted.binding(jobs, plan["commit"], **host)
            lanes = {key: hashlib.sha256(key.encode()).hexdigest() for key in ci_targeted.lanes(binding)}
            result = dict(binding, lanes=lanes, report="e" * 64, archive_id=str(index), archive_sha256="f" * 64)
            archive("m3-targeted-" + target + suffix, index)
            summary = root / "summary.json"
            write_json(summary, result)
            name = "m3-summary-" + target + suffix + "-" + identity(summary)["sha256"]
            archive(name, index + 10)
            write_json(directory / "m3-summaries" / name / "summary.json", result)
        write_json(directory / "artifacts.json", dict(total_count=len(rows), artifacts=rows))
        return directory

    def test_successful_matrix_cannot_hide_missing_or_mismatched_targeted_results(self):
        self.args.commit = "a" * 40
        plan = self.select("src/node_stream.js", "pull_request")
        jobs = self.jobs(plan)
        root = self.targeted_evidence(plan, jobs)
        summaries = root / "m3-summaries"
        self.assertEqual(set(self.gate(jobs)["targeted_summaries"]), {"linux-x64", "win-x64"})
        with patch.dict(os.environ):
            os.environ.pop("GITHUB_REPOSITORY", None)
            os.environ.pop("GITHUB_REPOSITORY_ID", None)
            self.assertEqual(set(self.gate(jobs)["targeted_summaries"]), {"linux-x64", "win-x64"})
        folder, = summaries.glob("m3-summary-win-*")
        path = folder / "summary.json"
        original = path.read_bytes()
        receipt = json.loads(original)
        catalog = root / "artifacts.json"
        rows = json.loads(catalog.read_bytes())["artifacts"]

        def reject(label):
            with self.subTest(fault=label), self.assertRaises((ValueError, OSError)):
                self.gate(jobs)

        for field, wrong in (("GITHUB_RUN_ATTEMPT", "1"), ("GITHUB_RUN_ID", "9")):
            with patch.dict(self.run_context, {field: wrong}):
                reject(field)
        for field, wrong in (("repository_id", 1), ("head_repository_id", 92), ("head_branch", "wrong")):
            with patch.dict(rows[0]["workflow_run"], {field: wrong}):
                write_json(catalog, dict(total_count=len(rows), artifacts=rows))
                reject(field)
        write_json(catalog, dict(total_count=len(rows), artifacts=rows))
        folder.rename(root / "missing")
        reject("missing Windows result")
        (root / "missing").rename(folder)
        duplicate = folder / "copy.json"
        duplicate.write_bytes(original)
        reject("duplicate result")
        duplicate.unlink()
        for data in (b"{", b'{"target":1,"target":2}', original + b" "):
            path.write_bytes(data)
            reject("corrupt, repeated key or wrong summary digest")
        path.write_bytes(original)
        for name in ("m3-ubuntu-sdk", "m3-targeted-win", "m3-summary-linux"):
            kept = [row for row in rows if not row["name"].startswith(name)]
            write_json(catalog, dict(total_count=len(kept), artifacts=kept))
            reject("missing archive " + name)
        # A prior attempt can have unrelated same-name artifacts.
        extra = [dict(rows[0], id=i, name="old") for i in (30, 31)]
        write_json(catalog, dict(total_count=len(rows) + 2, artifacts=rows + extra))
        self.assertEqual(self.gate(jobs)["m3_mode"], "targeted")
        write_json(catalog, dict(total_count=len(rows) + 1, artifacts=rows + [dict(rows[0], id=30)]))
        reject("duplicate current supply")
        raw = next(row for row in rows if row["id"] == 8)
        for change in (dict(expired=True), dict(id=7), dict(digest="sha256:" + "0" * 64),
                       dict(workflow_run={"id": 9, "head_sha": plan["commit"]}),
                       dict(workflow_run={"id": 10, "head_sha": "e" * 40}), dict(run_attempt=1), dict(size_in_bytes=0)):
            with patch.dict(raw, change):
                write_json(catalog, dict(total_count=len(rows), artifacts=rows))
                reject(str(change))

        # Recompute the file digest and update the catalog too. A valid transport
        # must not make an incomplete or stale execution result admissible.
        entry = next(row for row in rows if row["name"] == folder.name)
        changes = [dict(target="linux-x64"), dict(runner="ubuntu-24.04"), dict(source="b" * 40),
                   dict(plan_id="e" * 64), dict(run_attempt="1"), dict(run_id="9"), dict(inputs={}),
                   dict(lineage="e" * 64), dict(archive_id="7"), dict(report="bad"), dict(lanes={})]
        for state in ("fail", "skipped", "cancelled", "not_run"):
            changes.append(dict(groups=dict(receipt["groups"], engine=state)))
        for change in changes:
            write_json(path, dict(receipt, **change))
            name = folder.name.rsplit("-", 1)[0] + "-" + identity(path)["sha256"]
            moved = folder.rename(summaries / name)
            with patch.dict(entry, name=name):
                write_json(catalog, dict(total_count=len(rows), artifacts=rows))
                reject(str(change))
            moved.rename(folder)

    def test_targeted_actions_catalog_binds_pr_head_and_tested_merge(self):
        self.args.commit = "a" * 40
        plan = self.select("src/node_stream.js", "pull_request")
        plan["event_inputs"]["pull_request"] = {"head": {"sha": "e" * 40}}
        jobs = self.jobs(plan)
        root = self.targeted_evidence(plan, jobs)
        catalog = json.loads((root / "artifacts.json").read_bytes())
        for row in catalog["artifacts"]:
            row["workflow_run"]["head_sha"] = "e" * 40
        with patch.dict(os.environ, GITHUB_REPOSITORY="owner/repo", GITHUB_TOKEN="fixture"), \
                patch.object(ci_targeted, "Path", return_value=root), \
                patch("ci_m3_replay.api_bytes", return_value=json.dumps(catalog).encode()) as request:
            self.assertEqual(set(ci_targeted.verify(jobs, dict(plan, run_context=self.run_context), None)), {"linux-x64", "win-x64"})
            self.assertEqual(request.call_count, 1)
            self.assertTrue(request.call_args.args[0].endswith("/actions/runs/10/artifacts?per_page=100&page=1"))

    def startup_fixture(self, plan, jobs):
        root = self.args.event_json.parent / "linux-x64"
        supply = root / "supply"
        output = root / "results/engine/startup"
        raw = output / "evidence/startup"
        raw.mkdir(parents=True)
        loader = supply / "loaders/ape-x86_64.elf"
        loader.parent.mkdir(parents=True)
        loader.write_bytes(b"fixture")
        manifest = loader.parent / "helpers.json"
        helper = dict(identity(loader), os="Linux", arch="x86_64", file=loader.name)
        write_json(manifest, dict(schema_version=1, report_kind="ape-loaders", status="pass", helpers=[helper]))
        artifacts = supply / "startup/artifacts"
        artifacts.mkdir(parents=True)
        binaries = {}
        for name in startup.NAMES:
            path = artifacts / (name + ".com")
            path.write_bytes(name.encode())
            binaries[name] = dict(identity(path), name=name, sha256_after=identity(path)["sha256"])
        build = supply / m3_ci.BOOTSTRAP
        write_json(build, dict(artifacts=list(binaries.values())))
        lineage = supply / "lineage.json"
        common = dict(status="pass", source=plan["commit"], sdk="b" * 64, recipe="d" * 64)
        write_json(lineage, dict(common, schema="qaplet-m3-ci-supply.v1", loaders=identity(manifest),
                                 bootstrap=identity(build), supplier={"path": "/ubuntu/supply/sdk/build.json"}))
        jobs["supply"]["outputs"]["lineage-sha256"] = identity(lineage)["sha256"]
        env = patch.dict(os.environ, GITHUB_RUN_ID="10", GITHUB_RUN_ATTEMPT="2", GITHUB_ACTIONS="true",
                         GITHUB_SHA=plan["commit"], RUNNER_OS="Linux", RUNNER_ARCH="X64")
        env.start()
        self.addCleanup(env.stop)
        host = dict(os="Linux", execution_arch="x86_64", cpu="x86_64", kernel="test", page_size=4096,
                    execution_mode="native", runner_label="ubuntu-24.04")
        common.update(validation_profile=plan["validation_profile"], policy_version=3, plan_scope=plan["scope"],
                      plan_id=plan["plan_id"], lineage=identity(lineage), target="linux-x64", ci=ci_targeted.ci_facts(),
                      formal_m3=False, host=host)
        cases = []
        for case_id, name, arguments, kind in startup.CASES:
            stdout = startup.EXPECTED_STDOUT.get(kind, "")
            if kind == "facts":
                stdout = json.dumps(dict(probe=name, arch="x86_64", page_size=4096))
            stderr = "" if stdout else kind
            cmd = dict(argv=[str(loader), binaries[name]["path"], *arguments], exit_code=int(bool(stderr)),
                       started_at="2026-12-18T01:00:00Z", finished_at="2026-12-18T01:00:01Z", timed_out=False)
            for stream, text in (("stdout", stdout), ("stderr", stderr)):
                log = raw / f"{case_id}.{stream}.log"
                log.write_bytes(text.encode())
                cmd[stream + "_log"] = str(log)
            cases.append(startup.evaluate_case(case_id, name, kind, host, cmd, stdout, stderr, binaries[name]))
        result = output / "startup.json"
        write_json(result, dict(schema_version=1, report_kind="ape-startup", status="pass", controlled_probe=False,
                               host=host, ci=common["ci"], qemu={"status": "not_applicable"}, evidence_directory=str(raw),
                               loader=dict(helper, sha256_after=helper["sha256"]), artifacts=list(binaries.values()),
                               producer_report=identity(build), cases=cases))
        argv = [sys.executable, str(ROOT / "scripts/startup.py"), "run", "--expected-os", host["os"],
                "--expected-arch", host["execution_arch"], "--runner-label", host["runner_label"],
                "--loader-dir", str(loader.parent), "--build-report", str(build), "--artifact-dir", str(artifacts), "--report", str(result)]
        record = dict(common, schema="qaplet-m3-ci-lane.v1", scope="startup", feedback_group="engine",
                      exit_code=0, invocations=[dict(argv=argv, exit_code=0)], result=identity(result), loader=helper)
        if plan["run_crypto"]:
            checks = record["crypto_preview"] = {"app-host.com": dict(sha256="1" * 64)}
            for number, (app, expected) in enumerate(m3_ci.CRYPTO_APPS.items(), 2):
                stdout, stderr = (output / (app + suffix) for suffix in (".stdout.log", ".stderr.log"))
                stdout.write_bytes(expected.encode())
                stderr.touch()
                command = dict(argv=[str(loader), app], cwd=str(output), exit_code=0, timed_out=False,
                               timeout_seconds=30, stdout_log=str(stdout), stderr_log=str(stderr))
                checks[app] = dict(path=app, sha256=str(number) * 64, command=command)
            manifest = supply / "crypto.sha256"
            manifest.write_bytes("".join(f"{v['sha256']}  {k}\n" for k, v in checks.items()).encode())
            jobs["supply"]["outputs"]["crypto-sha256"] = identity(manifest)["sha256"]
        lane = output / "lane.json"
        write_json(lane, record)
        row = dict(group="engine", lane="startup", status="pass", exit_code=0, receipt=identity(lane))
        write_json(root / "results/groups.json", dict(common, schema="qaplet-m3-ci-groups.v1", provided_inputs={},
                   scope="targeted-feedback", runner=host["runner_label"], selected_groups=["engine"],
                   group_statuses={"engine": "pass"}, missing_lanes=[], failed_lanes=[], lanes={"engine/startup": row}))
        return root

    @patch.object(ci_targeted, "target_lanes", lambda *args: {"engine": ("startup",)})
    def test_host_cannot_summarize_wrong_or_incomplete_lane_receipts(self):
        self.args.commit = "a" * 40
        plan = self.select("src/node_stream.js", "pull_request")
        jobs = self.jobs(plan)
        root = self.startup_fixture(plan, jobs)
        groups = root / "results/groups.json"
        report = json.loads(groups.read_bytes())
        lane = root / "results/engine/startup/lane.json"
        receipt = json.loads(lane.read_bytes())

        def summarize():
            return ci_targeted.summarize(root, jobs, "linux-x64", "ubuntu-24.04", "7", "f" * 64)

        with patch.dict(os.environ, GITHUB_ACTIONS="true", GITHUB_SHA=plan["commit"], RUNNER_OS="Linux", RUNNER_ARCH="X64"):
            self.assertEqual(summarize()["report"], identity(groups)["sha256"])
            for change in (dict(status="fail"), dict(failed_lanes=["engine/startup"]), dict(lanes={}),
                           dict(group_statuses={}), dict(selected_groups=[]), dict(source="b" * 40)):
                write_json(groups, dict(report, **change))
                with self.assertRaises(ValueError):
                    summarize()
            write_json(groups, report)
            lane.write_bytes(lane.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                summarize()
            command, = receipt["invocations"]
            argv = command["argv"]
            for change in (dict(invocations=[dict(command, argv=argv[:3] + argv[5:])]),
                           dict(invocations=[dict(command, argv=argv + ["--controlled-probe"])]),
                           dict(invocations=[dict(command, argv=argv[:10] + ["other"] + argv[11:])]),
                           dict(invocations=[]), dict(result={}), dict(exit_code=1),
                           dict(invocations=[dict(receipt["invocations"][0], exit_code=1)]),
                           dict(invocations=[dict(receipt["invocations"][0], argv=["python", "other", "run"])]),
                           dict(status="skipped"), dict(target="win-x64"), dict(recipe="a" * 64),
                           dict(sdk="e" * 64), dict(ci=dict(receipt["ci"], run_attempt="1"))):
                write_json(lane, dict(receipt, **change))
                report["lanes"]["engine/startup"]["receipt"] = identity(lane)
                write_json(groups, report)
                with self.assertRaises(ValueError):
                    summarize()
            write_json(lane, {k: v for k, v in receipt.items() if k not in ("result", "exit_code", "invocations")})
            report["lanes"]["engine/startup"]["receipt"] = identity(lane)
            write_json(groups, report)
            with self.assertRaisesRegex(ValueError, "driver"):
                summarize()
            write_json(lane, receipt)
            report["lanes"]["engine/startup"]["receipt"] = identity(lane)
            write_json(groups, report)
            log = lane.parent / "evidence/startup/quickjs-eval.value.stdout.log"
            log.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "startup output"):
                summarize()
            log.unlink()
            with self.assertRaises(OSError):
                summarize()
            lane.unlink()
            with self.assertRaises(OSError):
                summarize()

    @patch.object(ci_tiers, "CRYPTO_INPUTS", {PREVIEW})
    @patch.dict(m3_ci.CRYPTO_APPS, {APP: "preview passed"}, clear=True)
    @patch.object(ci_targeted, "target_lanes", lambda *args: {"engine": ("startup",)})
    def test_missing_or_failed_crypto_execution_cannot_be_summarized(self):
        self.args.commit = "a" * 40
        plan = self.select(PREVIEW, "pull_request")
        jobs = self.jobs(plan)
        root = self.startup_fixture(plan, jobs)
        groups = root / "results/groups.json"
        report = json.loads(groups.read_bytes())
        lane = root / "results/engine/startup/lane.json"
        receipt = json.loads(lane.read_bytes())
        checks = receipt["crypto_preview"]
        app = checks[APP]
        with patch.dict(os.environ, GITHUB_ACTIONS="true", GITHUB_SHA=plan["commit"], RUNNER_OS="Linux", RUNNER_ARCH="X64"):
            self.assertTrue(ci_targeted.summarize(root, jobs, "linux-x64", "ubuntu-24.04", "7", "f" * 64))
            cases = [{}, {**checks, APP: dict(app, sha256="0" * 64)}]
            for fields in (dict(exit_code=1), dict(argv=["other-program", app["path"]]), dict(cwd="other"),
                           dict(stdout_log="other"), dict(stderr_log="other"), dict(timed_out=True)):
                cases.append({**checks, APP: dict(app, command=dict(app["command"], **fields))})
            for change in cases:
                write_json(lane, dict(receipt, crypto_preview=change))
                report["lanes"]["engine/startup"]["receipt"] = identity(lane)
                write_json(groups, report)
                with self.assertRaisesRegex(ValueError, "Crypto"):
                    ci_targeted.summarize(root, jobs, "linux-x64", "ubuntu-24.04", "7", "f" * 64)
            replacement = root / "other-program"
            replacement.write_bytes(b"fixture")
            receipt["loader"].update(identity(replacement))
            for item in checks.values():
                if "command" in item:
                    item["command"]["argv"][0] = str(replacement.resolve())
            write_json(lane, receipt)
            report["lanes"]["engine/startup"]["receipt"] = identity(lane)
            write_json(groups, report)
            with self.assertRaisesRegex(ValueError, "Crypto loader identity"):
                ci_targeted.summarize(root, jobs, "linux-x64", "ubuntu-24.04", "7", "f" * 64)

    @patch.object(ci_tiers, "CRYPTO_INPUTS", {PREVIEW})
    @patch.dict(m3_ci.CRYPTO_APPS, {APP: "preview passed"}, clear=True)
    def test_targeted_gate_checks_required_inputs_platforms_and_duplicate_results(self):
        self.args.commit = "a" * 40
        for path, required in ((PREVIEW, set()), ("src/node_files_windows.inc", {"typescript-artifact-id", "npm-artifact-id"}),
                               ("src/node_readline.js", {"npm-artifact-id"})):
            plan = self.select(path, "pull_request")
            jobs = self.jobs(plan)
            inputs = jobs["oracle-inputs"]["outputs"]
            def provider(key):
                return jobs["supply"]["outputs"] if key == "npm-artifact-id" else inputs
            for key in {"npm-artifact-id", "typescript-artifact-id"} - required:
                del provider(key)[key]
            if plan["run_crypto"]:
                with self.assertRaisesRegex(ValueError, "crypto supply"):
                    self.gate(jobs)
                jobs["supply"]["outputs"]["crypto-sha256"] = "c" * 64
            self.targeted_evidence(plan, jobs)
            self.assertEqual(self.gate(jobs)["m3_mode"], "targeted")
            for key in required | {"artifact-id"}:
                value = provider(key).pop(key)
                with self.assertRaisesRegex(ValueError, "artifact"):
                    self.gate(jobs)
                provider(key)[key] = value
            inputs["artifact-id"] = jobs["supply"]["outputs"]["artifact-id"]
            with self.assertRaisesRegex(ValueError, "repeated"):
                self.gate(jobs)
            inputs["artifact-id"] = "4"
            plan["m3_matrix"]["include"].pop()
            jobs["m3-plan"]["outputs"]["m3_matrix"] = ci_tiers.output_value(plan["m3_matrix"])
            with self.assertRaisesRegex(ValueError, "m3_matrix"):
                self.gate(jobs)
        for data in ('{"targeted":{},"targeted":{}}', '{"targeted":'):
            self.args.needs_json.write_text(data, encoding="utf-8")
            with self.assertRaises(ValueError):
                ci_tiers.job_results(self.args)

    def test_gate_requires_exact_jobs_artifacts_and_plan(self):
        self.args.commit = "a" * 40
        for name, path, mode, inputs in (
                ("push", "README.md", "none", {}),
                ("push", "src/node_files_windows.inc", "none", {}),
                ("pull_request", "src/node_stream.js", "targeted", {}),
                ("pull_request", "include/qaplet.h", "functional", {}),
                ("workflow_dispatch", None, "native", {"workload": "native"}),
                ("workflow_dispatch", None, "targeted", {"tier": "fast"}),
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
            if mode == "targeted":
                self.targeted_evidence(selection, jobs)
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
        jobs["fast"] = {"result": "skipped"}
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
