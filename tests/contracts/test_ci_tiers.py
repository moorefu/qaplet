"""Tier decisions and workflow transport through the shared public CLI."""
import json
import hashlib
import os
import shlex
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "scripts/ci_tiers.py"


APPROVAL = {"QAPLET_VALIDATION_LOCK_SHA256", "QAPLET_VALIDATION_REF"}


def offline_transport(line):
    sudo = shlex.split(line)
    names = sudo[1].removeprefix("--preserve-env=").split(",")
    required = APPROVAL | {"GITHUB_ACTIONS", "GITHUB_REF", "GITHUB_EVENT_NAME"}
    if (not sudo[1].startswith("--preserve-env=") or not required.issubset(names)
            or not all(name.isidentifier() for name in names)
            or any(line.count(key) != 1 or key in " ".join(sudo[2:]) for key in APPROVAL)):
        raise ValueError("Candidate approval may appear only in sudo's preserved environment list")
    return sudo[sudo.index("scripts/offline_integrity.py") + 1]


class CITiersContract(unittest.TestCase):
    def test_workflows_transport_but_never_grant_candidate_validation(self):
        # A local candidate never grants CI an approval. InputLock owns the
        # exact digest, ref and event checks, including subprocesses under sudo.
        transports = []
        for name in ("ci", "foundation", "acquire-nightly", "m0", "m3-acceptance",
                     "svc-scm", "svc-job", "portable-preview", "release"):
            workflow = json.loads((ROOT / ".github/workflows" / (name + ".yml")).read_bytes())
            with self.subTest(workflow=name):
                self.assertFalse(APPROVAL.intersection(workflow.get("env", {})))
                for job in workflow["jobs"].values():
                    self.assertFalse(APPROVAL.intersection(job.get("env", {})))
                    for step in job.get("steps", []):
                        self.assertFalse(APPROVAL.intersection(step.get("env", {})))
                        for line in step.get("run", "").splitlines():
                            if line.startswith("sudo ") and "scripts/offline_integrity.py " in line:
                                transports.append((name, offline_transport(line)))
                            else:
                                for key in APPROVAL:
                                    self.assertNotIn(key, line)
        self.assertCountEqual(transports, [("m0", "run"), ("ci", "produce"), ("ci", "sdk-repeat"), ("ci", "run")])

    def test_sudo_cannot_reassign_candidate_approval(self):
        workflow = json.loads((ROOT / ".github/workflows/m0.yml").read_bytes())
        steps = workflow["jobs"]["offline-rebuild"]["steps"]
        command = next(line for step in steps for line in step.get("run", "").splitlines()
                       if line.startswith("sudo ") and "scripts/offline_integrity.py run" in line)
        self.assertEqual(offline_transport(command), "run")
        for key in APPROVAL:
            for changed in (command.replace(" python ", f" {key}=invalid python ", 1),
                           command + f" && export {key}=invalid",
                           command.replace("--preserve-env=", f"--preserve-env={key}=invalid,", 1)):
                with self.subTest(command=changed), self.assertRaisesRegex(ValueError, "Candidate approval"):
                    offline_transport(changed)

    def test_only_intel_native_startup_gets_the_longer_job_allowance(self):
        original = (ROOT / ".github/workflows/m0.yml").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory(prefix="qaplet-native-startup-watchdog-") as temp:
            work = Path(temp)
            for timeout in (10, 25, "${{ matrix.os == 'Darwin' && 25 || 10 }}"):
                with self.subTest(timeout=timeout):
                    workflow = json.loads(original)
                    workflow["jobs"]["native-startup"]["timeout-minutes"] = timeout
                    path = work / "workflow.json"
                    path.write_text(json.dumps(workflow), encoding="utf-8")
                    checked = subprocess.run([sys.executable, str(ROOT / "scripts/build_ape.py"), "check-ci",
                        "--workflow", str(path), "--report", str(work / "report.json")],
                        capture_output=True, text=True, timeout=20)
                    self.assertEqual(checked.returncode, 1, checked.stdout + checked.stderr)
                    self.assertIn("Only Intel macOS native startup", checked.stdout + checked.stderr)

    def test_sdk_64k_watchdog_and_required_import_cannot_be_weakened(self):
        original = (ROOT / ".github/workflows/m0.yml").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory(prefix="qaplet-sdk-64k-watchdog-") as temp:
            work = Path(temp)
            for mode in ("missing-profile", "previous-run", "longer-run", "shorter-job", "optional-import"):
                with self.subTest(mode=mode):
                    workflow = json.loads(original)
                    job = workflow["jobs"]["arm64-page-gaps"]
                    run = next(step for step in job["steps"] if "/sdk/payload.json --timeout" in step.get("run", ""))
                    if mode == "missing-profile":
                        run["run"] = run["run"].replace(" --sdk-64k", "")
                    elif mode in ("previous-run", "longer-run"):
                        timeout = 1800 if mode == "previous-run" else 2401
                        run["run"] = run["run"].replace("--timeout 2400", f"--timeout {timeout}")
                    elif mode == "shorter-job":
                        job["timeout-minutes"] = 35
                    else:
                        import_step = next(step for step in job["steps"] if "scripts/sdk_guest.py import" in step.get("run", ""))
                        import_step["continue-on-error"] = True
                    path = work / (mode + ".json")
                    path.write_text(json.dumps(workflow), encoding="utf-8")
                    checked = subprocess.run([sys.executable, str(ROOT / "scripts/build_ape.py"), "check-ci",
                        "--workflow", str(path), "--report", str(work / (mode + "-report.json"))],
                        capture_output=True, text=True, timeout=20)
                    self.assertEqual(checked.returncode, 1, checked.stdout + checked.stderr)

    def test_fixed_guest_supply_must_precede_the_original_fetch_without_write_credentials(self):
        original = json.loads((ROOT / ".github/workflows/m0.yml").read_text(encoding="utf-8"))
        steps = original["jobs"]["arm64-page-gaps"]["steps"]
        # Removing the explicit import must fail even when ordinary fetch/run
        # commands remain. Mutations then bind the read-only transport boundary.
        candidates = []
        removed = json.loads(json.dumps(original))
        removed["jobs"]["arm64-page-gaps"]["steps"] = [step for step in steps if "scripts/guest_inputs.py" not in step.get("run", "")]
        candidates.append(("missing-import", removed))
        for mode in ("branch-ref", "external-repository", "credentials", "unverified-copy"):
            value = json.loads(json.dumps(original))
            for step in value["jobs"]["arm64-page-gaps"]["steps"]:
                if step.get("id") == "guest-input-checkout":
                    key, replacement = {"branch-ref": ("ref", "codex/m2-locked-guest-inputs"),
                                        "external-repository": ("repository", "other/repository"),
                                        "credentials": ("persist-credentials", True)}.get(mode, (None, None))
                    if key:
                        step["with"][key] = replacement
                if mode == "unverified-copy" and "scripts/guest_inputs.py import" in step.get("run", ""):
                    step["run"] = "cp .cache/guests/supplied/inputs/* .cache/guests/inputs/"
            candidates.append((mode, value))
        with tempfile.TemporaryDirectory(prefix="qaplet-guest-supply-ci-") as temp:
            work = Path(temp)
            for mode, value in candidates:
                with self.subTest(mode=mode):
                    workflow = work / (mode + ".json")
                    workflow.write_text(json.dumps(value), encoding="utf-8")
                    process = subprocess.run([sys.executable, str(ROOT / "scripts/build_ape.py"), "check-ci",
                        "--workflow", str(workflow), "--report", str(work / (mode + "-report.json"))],
                        capture_output=True, text=True, timeout=30)
                    self.assertEqual(process.returncode, 1, process.stdout + process.stderr)

    def test_creation_fault_fixture_is_required_separately_from_normal_sdk(self):
        value = json.loads((ROOT / ".github/workflows/m0.yml").read_text(encoding="utf-8"))
        steps = value["jobs"]["portable-build"]["steps"]
        value["jobs"]["portable-build"]["steps"] = [step for step in steps
            if "scripts/sdk.py fault-consume" not in step.get("run", "")]
        with tempfile.TemporaryDirectory(prefix="qaplet-creation-fault-ci-") as temp:
            work = Path(temp)
            path = work / "workflow.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            checked = subprocess.run([sys.executable, str(ROOT / "scripts/build_ape.py"), "check-ci",
                "--workflow", str(path), "--report", str(work / "report.json")],
                capture_output=True, text=True, timeout=20)
            self.assertEqual(checked.returncode, 1, checked.stdout + checked.stderr)

    def test_m2_probes_require_distributed_native_and_guest_execution(self):
        original = json.loads((ROOT / ".github/workflows/m0.yml").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory(prefix="qaplet-m2-ci-") as temp:
            work = Path(temp)
            mutations = []
            for script in ("m2_waker.py", "m2_stdio.py", "m2_process.py", "m2_tty.py"):
                for job in ("portable-build", "native-startup", "arm64-page-gaps"):
                    value = json.loads(json.dumps(original))
                    value["jobs"][job]["steps"] = [step for step in value["jobs"][job]["steps"]
                        if script not in step.get("run", "")]
                    mutations.append((script + ":" + job, value))
                value = json.loads(json.dumps(original))
                value["jobs"]["native-startup"]["steps"].append({"run": "python scripts/" + script + " build"})
                mutations.append((script + ":consumer-build", value))
            for label, value in mutations:
                with self.subTest(label=label):
                    path = work / "workflow.json"
                    path.write_text(json.dumps(value), encoding="utf-8")
                    checked = subprocess.run([sys.executable, str(ROOT / "scripts/build_ape.py"), "check-ci",
                        "--workflow", str(path), "--report", str(work / "report.json")],
                        capture_output=True, text=True, timeout=20)
                    self.assertEqual(checked.returncode, 1, checked.stdout + checked.stderr)

    def test_required_sdk_fast_and_native_distribution_cannot_be_removed(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-sdk-ci-") as temp:
            work = Path(temp)
            value = json.loads((ROOT / ".github/workflows/m0.yml").read_text(encoding="utf-8"))
            # This removes the SDK increment while preserving every original M0 job.
            for job in value["jobs"].values():
                if "steps" in job:
                    job["steps"] = [step for step in job["steps"] if "scripts/sdk.py" not in step.get("run", "")]
            path = work / "workflow.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            result = subprocess.run([sys.executable, str(ROOT / "scripts/build_ape.py"), "check-ci",
                "--workflow", str(path), "--report", str(work / "result.json")], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_native_sdk_evidence_requires_an_upload_artifact_action(self):
        workflow = json.loads((ROOT / ".github/workflows/m0.yml").read_text(encoding="utf-8"))
        upload = next(step for step in workflow["jobs"]["native-startup"]["steps"]
                      if step.get("with", {}).get("name") == "m1-sdk-native-${{ matrix.runner }}-${{ github.sha }}")
        invalid_uses = {
            "wrong-action": "actions/download-artifact@v8",
            "null": None,
            "number": 7,
            "empty-ref": "actions/upload-artifact@",
            "blank-ref": "actions/upload-artifact@ ",
        }
        with tempfile.TemporaryDirectory(prefix="qaplet-native-sdk-upload-") as temp:
            work = Path(temp)
            path = work / "workflow.json"
            for label, uses in invalid_uses.items():
                with self.subTest(uses=uses):
                    upload["uses"] = uses
                    path.write_text(json.dumps(workflow), encoding="utf-8")
                    report = work / (label + ".json")
                    result = subprocess.run([sys.executable, str(ROOT / "scripts/build_ape.py"), "check-ci",
                        "--workflow", str(path), "--report", str(report)], capture_output=True, text=True, timeout=20)
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertTrue(report.is_file(), result.stdout + result.stderr)
                    checked = json.loads(report.read_text(encoding="utf-8"))
                    self.assertEqual(checked["status"], "fail")
                    self.assertEqual(checked["reason"], "Native SDK failures, raw logs and hidden fixtures must be uploaded")

    @unittest.skipUnless(sys.platform == "linux" and os.environ.get("QAPLET_CI_POSIX_UID"), "Explicit Ubuntu root controller and nonroot namespace fixture required")
    def test_runner_can_write_transport_receipt_after_privileged_offline_setup(self):
        self.assertEqual(os.geteuid(), 0, "Only the controlled namespace fixture setup needs root")
        uid, gid = int(os.environ["QAPLET_CI_POSIX_UID"]), int(os.environ["QAPLET_CI_POSIX_GID"])
        self.assertGreater(uid, 0)
        self.assertGreater(gid, 0)
        runner = ["setpriv", "--reuid=" + str(uid), "--regid=" + str(gid), "--init-groups"]
        work = Path(tempfile.mkdtemp(prefix="qaplet-ci-owner-", dir="/tmp"))
        os.chown(work, uid, gid)
        try:
            workflow = json.loads((ROOT / ".github/workflows/m0.yml").read_text(encoding="utf-8"))
            command = next(step["run"] for step in workflow["jobs"]["offline-rebuild"]["steps"] if "scripts/offline_integrity.py run" in step.get("run", ""))
            first, *_, rebuild = command.splitlines()
            if first.startswith("mkdir -p "):
                setup = subprocess.run([*runner, "sh", "-ec", first], cwd=work, capture_output=True, text=True, timeout=10)
                self.assertEqual(setup.returncode, 0, setup.stdout + setup.stderr)
            arguments = shlex.split(rebuild)
            report = work / arguments[arguments.index("--report") + 1]
            produced = subprocess.run([sys.executable, str(ROOT / "scripts/offline_integrity.py"), "preflight",
                "--uid", str(uid), "--gid", str(gid), "--report", str(report)], cwd=ROOT, capture_output=True, text=True, timeout=90)
            self.assertEqual(produced.returncode, 0, produced.stdout + produced.stderr)
            event = work / "event.json"
            event.write_text("{}", encoding="utf-8")
            written = subprocess.run([*runner, sys.executable, str(CLI), "plan", "--event-name", "workflow_dispatch", "--event-json",
                str(event), "--report", str(report.parent / "transport-receipt.json")], capture_output=True, text=True, timeout=20)
            self.assertEqual(written.returncode, 0, written.stdout + written.stderr)
            self.assertEqual(report.parent.stat().st_uid, uid)
            self.assertEqual(report.stat().st_uid, 0)
            self.assertEqual(json.loads(report.read_text(encoding="utf-8"))["m0_core_status"], "not_run")
        finally:
            # Only this fresh POSIX fixture is removed by root; never repository/cache permissions.
            self.assertEqual(work.parent, Path("/tmp"))
            self.assertTrue(work.name.startswith("qaplet-ci-owner-"))
            shutil.rmtree(work)

    @unittest.skipUnless(sys.platform == "linux" and os.environ.get("QAPLET_CI_OFFLINE_REPORT"), "Explicit actual current Ubuntu offline pair required")
    def test_actual_offline_pair_seals_original_helpers_and_passes_recipe_consumer(self):
        source = Path(os.environ["QAPLET_CI_OFFLINE_REPORT"])
        original = source.read_bytes()
        with tempfile.TemporaryDirectory(prefix="qaplet-seal-offline-") as temp:
            work = Path(temp)
            result = subprocess.run([sys.executable, str(CLI), "seal-offline", "--offline-report", str(source),
                "--report", str(work / "seal.json")], capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(source.read_bytes(), original)
            mappings = json.loads((source.parent / "extra-path-mappings.json").read_text(encoding="utf-8"))
            self.assertEqual(len(mappings), 4)
            for entry in mappings:
                copied = source.parent.parent / entry["relative"]
                self.assertEqual(hashlib.sha256(copied.read_bytes()).digest(), hashlib.sha256(Path(entry["source"]).read_bytes()).digest())
            checked = subprocess.run([sys.executable, str(ROOT / "scripts/dev.py"), "preflight", "--recipe-receipt",
                str(source.parent / "recipe-comparison.json"), "--report", str(work / "preflight.json")], capture_output=True, text=True, timeout=120)
            self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
            self.assertEqual(json.loads((work / "preflight.json").read_text(encoding="utf-8"))["preflight"]["recipe_scope"], "identical")

    def test_full_manifest_refuses_empty_or_other_commit_collections(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-full-manifest-") as temp:
            work = Path(temp)
            source, report = work / "collection.json", work / "result.json"
            source.write_text(json.dumps({"status": "pass", "artifacts": []}), encoding="utf-8")
            result = subprocess.run([sys.executable, str(CLI), "manifest", "--collection-report", str(source),
                "--commit", "1234567890abcdef1234567890abcdef12345678", "--report", str(report)], capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("nonempty", json.loads(report.read_text(encoding="utf-8"))["reason"])
            source.write_text(json.dumps({"status": "pass", "artifacts": [{"id": 17, "name": "m0-build-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}]}), encoding="utf-8")
            result = subprocess.run([sys.executable, str(CLI), "manifest", "--collection-report", str(source),
                "--commit", "1234567890abcdef1234567890abcdef12345678", "--report", str(report)], capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("another commit", json.loads(report.read_text(encoding="utf-8"))["reason"])

    def test_required_full_jobs_and_probes_cannot_be_skipped_or_tolerated(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-full-contract-") as temp:
            work = Path(temp)
            original = json.loads((ROOT / ".github/workflows/m0.yml").read_text(encoding="utf-8"))
            for mutation in ("missing_core", "disabled_build", "skipped_compile", "tolerated_probe", "empty_native", "missing_native", "duplicate_native", "skip_seal", "skip_core_consumer", "missing_runner_parent"):
                value = json.loads(json.dumps(original))
                if mutation == "missing_core":
                    del value["jobs"]["full-core"]
                elif mutation == "disabled_build":
                    value["jobs"]["portable-build"]["if"] = "${{ false }}"
                elif mutation == "skipped_compile":
                    next(step for step in value["jobs"]["portable-build"]["steps"] if step.get("run") == "make build-ape OUT=out/m0")["if"] = "${{ false }}"
                elif mutation == "tolerated_probe":
                    next(step for step in value["jobs"]["arm64-page-gaps"]["steps"] if "scripts/arm64_guest.py run" in step.get("run", ""))["continue-on-error"] = True
                elif mutation == "empty_native":
                    value["jobs"]["native-startup"]["strategy"]["matrix"] = {"include": []}
                elif mutation == "missing_native":
                    value["jobs"]["native-startup"]["strategy"]["matrix"] = {"include": [{"runner": "windows-2022"}]}
                elif mutation == "duplicate_native":
                    value["jobs"]["native-startup"]["strategy"]["matrix"] = {"include": [{"runner": "windows-2022"}] * 5}
                elif mutation == "skip_seal":
                    next(step for step in value["jobs"]["offline-rebuild"]["steps"] if "scripts/ci_tiers.py seal-offline" in step.get("run", ""))["if"] = "${{ false }}"
                elif mutation == "skip_core_consumer":
                    next(step for step in value["jobs"]["full-core"]["steps"] if "scripts/core_gate.py evaluate" in step.get("run", ""))["if"] = "${{ false }}"
                else:
                    step = next(step for step in value["jobs"]["offline-rebuild"]["steps"] if "scripts/offline_integrity.py run" in step.get("run", ""))
                    step["run"] = step["run"].removeprefix("mkdir -p out/full-offline/offline\n")
                path = work / "workflow.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                result = subprocess.run([sys.executable, str(ROOT / "scripts/build_ape.py"), "check-ci", "--workflow", str(path),
                    "--report", str(work / "check.json")], capture_output=True, text=True, timeout=20)
                self.assertEqual(result.returncode, 1, mutation + ": " + result.stdout + result.stderr)

    def test_full_requires_native_toolchain_preparation_between_extraction_and_disconnect(self):
        original = json.loads((ROOT / ".github/workflows/m0.yml").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory(prefix="qaplet-full-inputs-") as temp:
            work = Path(temp)
            for mutation in ("missing", "skipped", "before_extraction", "after_disconnect"):
                with self.subTest(mutation=mutation):
                    value = json.loads(json.dumps(original))
                    steps = value["jobs"]["offline-rebuild"]["steps"]
                    preparation = next(step for step in steps if "scripts/build_ape.py prepare-toolchain" in step.get("run", ""))
                    if mutation == "skipped":
                        preparation["if"] = "${{ false }}"
                    else:
                        steps.remove(preparation)
                    if mutation == "before_extraction":
                        steps.insert(next(i for i, step in enumerate(steps)
                                          if "make quickjs-fetch toolchain-fetch" in step.get("run", "")), preparation)
                    elif mutation == "after_disconnect":
                        steps.insert(next(i for i, step in enumerate(steps)
                                          if "scripts/offline_integrity.py run" in step.get("run", "")) + 1, preparation)
                    path = work / "workflow.json"
                    path.write_text(json.dumps(value), encoding="utf-8")
                    result = subprocess.run([sys.executable, str(ROOT / "scripts/build_ape.py"), "check-ci", "--workflow", str(path),
                        "--report", str(work / "check.json")], capture_output=True, text=True, timeout=20)
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertIn("native compiler view", json.loads(result.stdout)["reason"])

    def test_native_catalog_schedules_each_required_os_and_architecture_once(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-native-catalog-") as temp:
            work = Path(temp)
            event, report = work / "event.json", work / "plan.json"
            event.write_text("{}", encoding="utf-8")
            paths = work / "paths.json"
            paths.write_text('["src/cli.c"]', encoding="utf-8")
            result = subprocess.run([sys.executable, str(CLI), "plan", "--event-name", "push",
                "--event-json", str(event), "--changed-paths", str(paths),
                "--report", str(report)], capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            rows = json.loads(report.read_text(encoding="utf-8"))["native_matrix"]["include"]
            self.assertEqual(len(rows), 5)
            self.assertEqual({(row["runner"], row["os"], row["arch"]) for row in rows}, {
                ("ubuntu-24.04", "Linux", "x86_64"), ("windows-2022", "Windows", "x86_64"),
                ("macos-15-intel", "Darwin", "x86_64"), ("macos-15", "Darwin", "aarch64"),
                ("ubuntu-24.04-arm", "Linux", "aarch64"),
            })

    def test_replay_catalog_and_cache_trust_are_explicit(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-replay-") as temp:
            work = Path(temp)
            event, report = work / "event.json", work / "plan.json"
            for name, ref, inputs, expected, save in (
                ("workflow_dispatch", "refs/heads/main", {"tier": "cross"}, "cross", True),
                ("workflow_dispatch", "refs/heads/topic", {"tier": "full"}, "full", False),
                ("schedule", "refs/heads/main", {}, "full", True),
                ("push", "refs/tags/v1.0-rc1", {}, "full", False),
                ("push", "refs/heads/codex/m2-integration", {}, "fast", False),
                ("push", "refs/heads/codex/m2-02-waker", {}, "fast", False),
                ("workflow_dispatch", "refs/heads/main", {"tier": "invalid"}, None, False),
            ):
                event.write_text(json.dumps({"inputs": inputs, "repository": {"default_branch": "main"}}), encoding="utf-8")
                paths = work / "paths.json"
                paths.write_text('["src/cli.c"]', encoding="utf-8")
                result = subprocess.run([sys.executable, str(CLI), "plan", "--event-name", name,
                    "--event-json", str(event), "--changed-paths", str(paths), "--ref", ref, "--report", str(report)], capture_output=True, text=True, timeout=20)
                value = json.loads(report.read_text(encoding="utf-8"))
                self.assertEqual(result.returncode, 0 if expected else 1, result.stdout + result.stderr)
                if expected:
                    self.assertEqual(value["tier"], expected)
                    self.assertEqual(value["write_cache"], save)
                    catalog = {item["id"]: item for item in value["contracts"]}
                    self.assertEqual(catalog["node-compatibility"]["state"], "implemented")
                    self.assertEqual(catalog["runtime-soak"]["state"], "implemented")
                    self.assertEqual(catalog["original-archive-retention"]["state"], "missing_resource")
                    self.assertFalse(value["release_ready"])

    def test_workflow_rejects_cache_bypass_and_untrusted_save(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-cache-ci-") as temp:
            work = Path(temp)
            original = json.loads((ROOT / ".github/workflows/m0.yml").read_text(encoding="utf-8"))
            def check(value):
                path = work / "workflow.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                process = subprocess.run([sys.executable, str(ROOT / "scripts/build_ape.py"), "check-ci",
                    "--workflow", str(path), "--report", str(work / "report.json")], capture_output=True, text=True, timeout=20)
                return process.returncode, json.loads((work / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(check(original)[0], 0)
            bypass = json.loads(json.dumps(original))
            verify = next(step for step in bypass["jobs"]["portable-build"]["steps"] if "fetch_locked_toolchain.py" in step.get("run", ""))
            verify["if"] = "${{ steps.cache.outputs.cache-hit != 'true' }}"
            code, result = check(bypass)
            self.assertEqual(code, 1)
            self.assertIn("cache", result["reason"].lower())
            save = json.loads(json.dumps(original))
            step = next(step for step in save["jobs"]["portable-build"]["steps"] if step.get("uses", "").startswith("actions/cache/save@"))
            step["if"] = "${{ always() }}"
            code, result = check(save)
            self.assertEqual(code, 1)
            self.assertIn("trusted", result["reason"].lower())

    def test_engine_push_is_fast_and_integration_pull_request_is_targeted(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-tiers-") as temp:
            work = Path(temp)
            event = work / "event.json"
            changed = work / "paths.json"
            report = work / "plan.json"
            event.write_text("{}", encoding="utf-8")
            changed.write_text('["src/cli.c"]', encoding="utf-8")
            def plan(name):
                result = subprocess.run([sys.executable, str(CLI), "plan", "--event-name", name,
                    "--event-json", str(event), "--changed-paths", str(changed),
                    "--ref", "refs/heads/topic", "--report", str(report)], capture_output=True, text=True, timeout=20)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return json.loads(report.read_text(encoding="utf-8"))
            pushed = plan("push")
            self.assertEqual(pushed["tier"], "fast")
            self.assertFalse(pushed["run_cross"])
            elevated = plan("pull_request")
            self.assertEqual(elevated["tier"], "integration")
            self.assertFalse(elevated["run_full"])
            self.assertFalse(elevated["run_cross"])
            self.assertEqual(elevated["m3_mode"], "targeted")
            self.assertFalse(elevated["write_cache"])
            self.assertEqual(elevated["sensitive_paths"], ["src/cli.c"])
