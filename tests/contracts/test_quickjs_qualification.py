# SPDX-License-Identifier: MIT
"""Exercise the one-off qualification branch without contacting Actions or granting a real run."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import quickjs_qualification as q


class Authorization(unittest.TestCase):
    def setUp(self):
        self.commit = "a" * 40
        ref = q.PREFIX + q.CANDIDATE + "-" + q.LOCK_SHA + "-" + self.commit
        self.env = dict(GITHUB_ACTIONS="true", GITHUB_REPOSITORY=q.REPO, GITHUB_REPOSITORY_ID=str(q.REPO_ID),
                        GITHUB_REPOSITORY_OWNER_ID=str(q.ACTOR), GITHUB_ACTOR=q.OWNER, GITHUB_ACTOR_ID=str(q.ACTOR),
                        GITHUB_TRIGGERING_ACTOR=q.OWNER, GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_JOB="plan",
                        GITHUB_REF=ref, GITHUB_SHA=self.commit, GITHUB_WORKFLOW_REF=q.REPO + "/" + q.WORKFLOW + "@" + ref,
                        GITHUB_WORKFLOW_SHA=self.commit, GITHUB_RUN_ATTEMPT="1", RUNNER_ENVIRONMENT="github-hosted",
                        RUNNER_OS="Linux", RUNNER_ARCH="X64", GITHUB_RUN_ID="21")
        self.event = dict(repository=dict(id=q.REPO_ID, full_name=q.REPO, private=False),
                          sender=dict(id=q.ACTOR, login=q.OWNER), ref=ref, inputs=dict(q.INPUTS))
        self.grant = q.authorize(self.env, self.event, self.commit)

    def test_only_the_selected_ref_actor_scope_and_single_attempt(self):
        for key in self.env:
            with self.subTest(key=key), self.assertRaises(ValueError):
                q.authorize({**self.env, key: ""}, self.event, self.commit)
        for key, bad in (("GITHUB_EVENT_NAME", "push"), ("GITHUB_EVENT_NAME", "pull_request"),
                         ("GITHUB_RUN_ATTEMPT", "2"), ("QAPLET_VALIDATION_LOCK_SHA256", q.LOCK_SHA),
                         ("QAPLET_VALIDATION_REF", self.event["ref"]), ("RUNNER_ENVIRONMENT", "self-hosted")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                q.authorize({**self.env, key: bad}, self.event, self.commit)
        for token in (q.CANDIDATE, q.LOCK_SHA, self.commit):
            ref = self.event["ref"].replace(token, "0" * len(token))
            env = dict(self.env, GITHUB_REF=ref, GITHUB_WORKFLOW_REF=q.REPO + "/" + q.WORKFLOW + "@" + ref)
            with self.assertRaises(ValueError):
                q.authorize(env, dict(self.event, ref=ref), self.commit)
        for group in ("inputs", "sender", "repository"):
            for key in self.event[group]:
                payload = copy.deepcopy(self.event)
                payload[group][key] = "release_candidate"
                with self.assertRaises(ValueError):
                    q.authorize(self.env, payload, self.commit)
        with self.assertRaises(ValueError):
            q.authorize(self.env, self.event, q.CANDIDATE)
        for job, system, arch in (("consumers", "Windows", "X64"), ("consumers", "macOS", "ARM64"),
                                  ("consumers", "macOS", "X64"), ("consumers", "Linux", "ARM64"),
                                  ("variant-consumers", "Windows", "X64")):
            env = dict(self.env, GITHUB_JOB=job, RUNNER_OS=system, RUNNER_ARCH=arch)
            self.assertEqual(q.authorize(env, self.event, self.commit), self.grant)

    def test_reject_repeated_or_unrelated_workflow_runs(self):
        run = dict(id=21, run_attempt=1, workflow_id=q.WORKFLOW_ID, event="workflow_dispatch", path=q.WORKFLOW,
                   head_sha=self.commit, head_branch=self.event["ref"].removeprefix("refs/heads/"),
                   actor=dict(id=q.ACTOR), triggering_actor=dict(id=q.ACTOR),
                   repository=dict(id=q.REPO_ID), head_repository=dict(id=q.REPO_ID))
        q.confirm_run(self.grant, dict(total_count=1, workflow_runs=[run]))
        for n in (0, 2):
            with self.assertRaises(ValueError):
                q.confirm_run(self.grant, dict(total_count=n, workflow_runs=[run] * n))
        for key in run:
            other = {**run, key: {"id": 0} if isinstance(run[key], dict) else "wrong"}
            with self.subTest(key=key), self.assertRaises(ValueError):
                q.confirm_run(self.grant, dict(total_count=1, workflow_runs=[other]))

    def test_missing_or_substituted_plan_cannot_pass_an_approval_to_child_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = dict(GITHUB_ENV=str(root / "environment"), GITHUB_OUTPUT=str(root / "outputs"),
                         GITHUB_EVENT_PATH=str(root / "event"))
            (root / "event").write_text(json.dumps(self.event), encoding="utf-8")
            with patch.object(q, "ROOT", root), patch.object(q, "active_dispatch") as confirm, \
                    patch.object(q, "inspect_source", return_value={}), \
                    patch.object(q.subprocess, "check_output", return_value=self.commit.encode()):
                with patch.dict(os.environ, {**self.env, **files}, clear=True):
                    q.main()
                confirm.assert_called_once_with(self.grant)
                raw = (root / "out/verification/c2-admission.json").read_bytes()
                self.assertEqual((root / "outputs").read_text(encoding="utf-8"), "receipt=" + q.digest(raw) + "\n")
                for job in q.JOBS - {"plan"}:
                    for receipt in ("", "0" * 64, q.digest(raw)):
                        target = root / (job + receipt)
                        env = {**self.env, **files, "GITHUB_JOB": job, "C2_RECEIPT": receipt, "GITHUB_ENV": str(target)}
                        with patch.dict(os.environ, env, clear=True):
                            if receipt != q.digest(raw):
                                with self.assertRaisesRegex(ValueError, "plan receipt"):
                                    q.main()
                                self.assertFalse(target.exists())
                            else:
                                q.main()
                                self.assertEqual(target.read_text(encoding="utf-8").splitlines(),
                                                 ["QAPLET_VALIDATION_REF=" + self.event["ref"],
                                                  "QAPLET_VALIDATION_LOCK_SHA256=" + q.LOCK_SHA])

    def test_qualification_retains_every_existing_job_and_contract(self):
        workflow = json.loads((ROOT / q.WORKFLOW).read_bytes())
        self.assertEqual(set(workflow["jobs"]), q.JOBS)
        self.assertEqual(workflow["on"]["push"]["branches"], ["**"])
        plan = workflow["jobs"]["plan"]
        self.assertEqual(plan["outputs"].pop("c2_preflight"), "$" + "{{ steps.c2_push.outputs.preflight_only }}")
        self.assertEqual(plan["outputs"]["feedback_owner"], "$" + "{{ steps.plan.outputs.feedback_owner }}")
        preflight, = [step for step in plan["steps"] if step.get("id") == "c2_push"]
        self.assertEqual(preflight["run"], "python -I -B scripts/quickjs_qualification.py route-push")
        check = plan["steps"][plan["steps"].index(preflight) + 1]
        self.assertEqual(check, {"name": "Verify the QuickJS C2 Push without product approval",
                                 "if": "steps.c2_push.outputs.preflight_only == 'true'",
                                 "run": "python -I -B scripts/quickjs_qualification.py preflight"})
        self.assertNotIn("continue-on-error", preflight)
        plan["steps"].remove(check)
        self.assertEqual(preflight["if"], "github.event_name == 'push' && github.repository == 'moorefu/qaplet' "
                         "&& github.actor == 'moorefu' && github.ref == format('" + q.PREFIX + q.CANDIDATE + "-"
                         + q.LOCK_SHA + "-{0}', github.sha)")
        self.assertNotIn("env", preflight)
        plan["steps"].remove(preflight)
        for step in plan["steps"]:
            if step.get("id") in {"plan", "matrix"}:
                self.assertEqual(step.pop("if"), "steps.c2_push.outputs.preflight_only != 'true'")
        guard = "!(github.event_name == 'push' && needs.plan.outputs.c2_preflight == 'true') && "
        for job, spec in workflow["jobs"].items():
            if job != "plan":
                self.assertTrue(spec["if"].startswith("$" + "{{ " + guard))
                spec["if"] = spec["if"].replace(guard, "", 1)
        self.assertEqual(workflow["jobs"]["plan"]["outputs"].pop("c2_receipt"), "$" + "{{ steps.c2.outputs.receipt }}")
        for job, spec in workflow["jobs"].items():
            steps = spec["steps"]
            auth, = [step for step in steps if step.get("id") == "c2"]
            self.assertEqual(auth["run"], "python -I -B scripts/quickjs_qualification.py")
            self.assertEqual(auth["if"], "github.event_name == 'workflow_dispatch' && startsWith(github.ref, '"
                             + q.PREFIX + "')")
            expected = ({"GITHUB_TOKEN": "$" + "{{ github.token }}"} if job == "plan"
                        else {"C2_RECEIPT": "$" + "{{ needs.plan.outputs.c2_receipt }}"})
            self.assertEqual(auth["env"], expected)
            steps.remove(auth)
            if steps[0]["with"]["fetch-depth"] == 3:
                del steps[0]["with"]["fetch-depth"]
        # Canonical digest of the unmodified public semantic CI on the approved product commit.
        self.assertEqual(q.digest(json.dumps(workflow, sort_keys=True, separators=(",", ":")).encode()),
                         "e28d4f9dbac6acb7633fab48ecc786dc51706108373eff3d2e4c58656237a2c9")

    def test_untrusted_git_delta_and_mutated_lock_are_refused(self):
        candidate_lock = (ROOT / q.LOCK).read_bytes()
        paths = {("show", self.commit + ":" + q.LOCK): candidate_lock,
                 ("show", self.commit + ":toolchains/quickjs-05ea3cca-c2.lock.json"): candidate_lock,
                 ("show", self.commit + ":third_party/quickjs/patches.json"):
                     (ROOT / "third_party/quickjs/patches.json").read_bytes(),
                 ("show", self.commit + ":" + q.WORKFLOW): (ROOT / q.WORKFLOW).read_bytes(),
                 ("show", q.BASE + ":" + q.LOCK): b"baseline fixture",
                 ("show", "-s", "--format=%T %P", self.commit): ("a" * 40 + " " + q.CANDIDATE).encode(),
                 ("show", "-s", "--format=%T %P", q.CANDIDATE): (q.PRODUCT_TREE + " " + q.BASE).encode(),
                 ("diff", "--no-renames", "--name-only", q.CANDIDATE, self.commit): "\n".join(q.DELTA).encode(),
                 ("status", "--porcelain", "--untracked-files=no"): b""}
        with patch.object(q, "ROLLBACK", q.digest(b"baseline fixture")):
            q.inspect_source(lambda *args: paths[args], self.commit)
            for key in paths:
                if key[-1].endswith(q.WORKFLOW):
                    continue
                invalid = dict(paths)
                invalid[key] = b"substituted"
                with self.subTest(field=key), self.assertRaises(ValueError):
                    q.inspect_source(lambda *args: invalid[args], self.commit)

    def test_sudo_boundaries_transport_all_dispatch_context(self):
        from test_ci_tiers import offline_transport
        workflow = json.loads((ROOT / q.WORKFLOW).read_bytes())
        transports = [offline_transport(line) for job in workflow["jobs"].values() for step in job["steps"]
                      for line in step.get("run", "").splitlines()
                      if line.startswith("sudo ") and "scripts/offline_integrity.py " in line]
        self.assertCountEqual(transports, ["produce", "sdk-repeat", "run"])
        import ast
        source = ast.parse((ROOT / "scripts/verification_runner.py").read_bytes())
        preserved, = [node.value for node in ast.walk(source) if isinstance(node, ast.Constant)
                      and isinstance(node.value, str) and node.value.startswith("--preserve-env=")]
        self.assertEqual(offline_transport("sudo " + preserved +
                                           " python scripts/offline_integrity.py external-sdk"), "external-sdk")

    def test_push_requires_exact_source_and_has_no_grant(self):
        env = dict(self.env, GITHUB_EVENT_NAME="push")
        event = dict(self.event, after=self.commit)
        self.assertTrue(q.preflight_target(env, event, self.commit))
        with self.assertRaises(ValueError):
            q.authorize(env, event, self.commit)
        for ref in ("refs/heads/main", "refs/heads/feature", "refs/tags/v1", "refs/pull/1/merge",
                    event["ref"].upper(), event["ref"] + "-extra", event["ref"][:-1],
                    event["ref"].replace(q.CANDIDATE, "0" * 40),
                    event["ref"].replace(q.LOCK_SHA, "1" * 64), event["ref"].replace(self.commit, "b" * 40)):
            with self.subTest(ref=ref):
                other = dict(env, GITHUB_REF=ref, GITHUB_WORKFLOW_REF=q.REPO + "/" + q.WORKFLOW + "@" + ref)
                self.assertFalse(q.preflight_target(other, dict(event, ref=ref), self.commit))
        for name in ("GITHUB_ACTOR", "GITHUB_ACTOR_ID", "GITHUB_REF", "GITHUB_SHA", "GITHUB_WORKFLOW_SHA",
                     "GITHUB_REPOSITORY", "GITHUB_REPOSITORY_ID", "GITHUB_EVENT_NAME"):
            self.assertFalse(q.preflight_target({**env, name: "other"}, event, self.commit))
        for name in ("ref", "after", "sender", "repository"):
            self.assertFalse(q.preflight_target(env, {**event, name: {}}, self.commit))

    def test_collaborator_rerun_stays_on_push_route_but_fails_preflight(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            event = root / "event"
            event.write_text(json.dumps(dict(self.event, after=self.commit)), encoding="utf-8")
            env = dict(self.env, GITHUB_EVENT_NAME="push", GITHUB_EVENT_PATH=str(event),
                       GITHUB_TRIGGERING_ACTOR="collaborator", GITHUB_RUN_ATTEMPT="2",
                       GITHUB_OUTPUT=str(root / "route"), GITHUB_ENV=str(root / "env"))
            with patch.dict(os.environ, env, clear=True), patch.object(q, "ROOT", root), \
                    patch.object(q, "git", return_value=self.commit.encode()), patch.object(q, "inspect_source") as inspect:
                q.route_push()
                self.assertEqual((root / "route").read_text(encoding="utf-8"), "preflight_only=true\n")
                os.environ["GITHUB_OUTPUT"] = str(root / "check")
                for attempt in ("2", "1"):
                    os.environ["GITHUB_RUN_ATTEMPT"] = attempt
                    with self.subTest(attempt=attempt), self.assertRaisesRegex(ValueError, "triggering actor"):
                        q.preflight()
                inspect.assert_not_called()
            self.assertFalse((root / "env").exists())
            self.assertFalse((root / "check").exists())

    def test_preflight_never_exports_approval_or_another_runs_feedback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            events = root / "event"
            events.write_text(json.dumps(dict(self.event, after=self.commit)), encoding="utf-8")
            env = dict(self.env, GITHUB_EVENT_NAME="push", GITHUB_EVENT_PATH=str(events),
                       GITHUB_ENV=str(root / "environment"), GITHUB_OUTPUT=str(root / "output"))

            def execute(args, **kwargs):
                if "--report" in args:
                    path = Path(args[-1])
                    path.write_text(json.dumps({"status": "fail", "reason":
                        "selected_pending_validation requires an explicit probe or exact validation lock SHA-256"}),
                        encoding="utf-8")
                    return q.subprocess.CompletedProcess(args, 1)
                return q.subprocess.CompletedProcess(args, 0)

            with patch.dict(os.environ, env, clear=True), patch.object(q, "ROOT", root), \
                    patch.object(q, "git", return_value=self.commit.encode()), \
                    patch.object(q, "inspect_source", return_value={}), \
                    patch.object(q.subprocess, "run", side_effect=execute):
                q.route_push()
                q.preflight()
            self.assertFalse((root / "environment").exists())
            self.assertEqual((root / "output").read_text(encoding="utf-8"), "preflight_only=true\n")
            result = json.loads((root / "out/verification/c2-preflight.json").read_bytes())
            self.assertIs(result["authorization"], False)
            self.assertEqual(result["product_verification"], "not_run")
            self.assertEqual((result["run_id"], result["attempt"]), ("21", 1))

    def test_failed_push_checks_keep_the_successful_routing_output(self):
        cases = [("GITHUB_RUN_ID", x) for x in (None, "", "-1", "0", "01", "9x")]
        cases += [("GITHUB_RUN_ATTEMPT", x) for x in (None, "", "0", "2", "01")]
        cases += [("failure", "source"), ("failure", "refusal"), ("failure", "contract")]
        for key, value in cases:
            with self.subTest(key=key, value=value), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                event = root / "event"
                event.write_text(json.dumps(dict(self.event, after=self.commit)), encoding="utf-8")
                env = dict(self.env, GITHUB_EVENT_NAME="push", GITHUB_EVENT_PATH=str(event),
                           GITHUB_ENV=str(root / "env"), GITHUB_OUTPUT=str(root / "route"))
                if value is None:
                    del env[key]
                elif key != "failure":
                    env[key] = value

                def execute(args, **kwargs):
                    if "--report" in args:
                        reason = "selected_pending_validation requires an explicit probe or exact validation lock SHA-256"
                        Path(args[-1]).write_text(json.dumps({"status": "fail", "reason": reason}), encoding="utf-8")
                        return q.subprocess.CompletedProcess(args, 0 if value == "refusal" else 1)
                    self.assertTrue(kwargs["check"])
                    raise q.subprocess.CalledProcessError(1, args)

                with patch.dict(os.environ, env, clear=True), patch.object(q, "ROOT", root), \
                        patch.object(q, "git", return_value=self.commit.encode()), \
                        patch.object(q, "inspect_source", return_value={}) as inspect, \
                        patch.object(q.subprocess, "run", side_effect=execute) as invoked:
                    q.route_push()
                    os.environ["GITHUB_OUTPUT"] = str(root / "check")
                    if value == "source":
                        inspect.side_effect = ValueError("source refused")
                    error = q.subprocess.CalledProcessError if value == "contract" else ValueError
                    with self.assertRaises(error):
                        q.preflight()
                    self.assertEqual(invoked.call_count, {"contract": 2, "refusal": 1}.get(value, 0))
                self.assertEqual((root / "route").read_text(encoding="utf-8"), "preflight_only=true\n")
                for name in ("env", "check", "out/verification/c2-preflight.json", "out/verification/plan.json"):
                    self.assertFalse((root / name).exists(), name)
