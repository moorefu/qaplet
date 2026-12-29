"""Unified input selection through the public CLI, using copied metadata only."""
import json
import copy
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "scripts/input_lock.py"
HISTORY = ROOT / "toolchains/history"
C2_PINNED = HISTORY / "quickjs-c2-qaplet.lock.json"
C2_PINNED_SHA256 = "74217a958f7b7129f0d505eb0fa9e2478c5d226b6535ff49da3ef345e3d10c6c"
WEAK_SELECTED = ROOT / "toolchains/quickjs-05ea3cca-weak-keys.lock.json"
WEAK_SHA256 = "00e8db8120a9a81f303a2a138d04e25b006d0d1edf61404e5d725ff661eef936"
C2_SHA256 = "35cceacc486d6a292d39d3f9f17dc1ec6cb4861f91d6c97565773a693d7238cb"


class InputLockContract(unittest.TestCase):
    def test_full_validation_is_explicit_digest_bound_and_distinct_from_probe(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-validation-") as temp, patch.dict(os.environ):
            # This copied candidate first models local approval. Test hosted contexts
            # separately so the parent job cannot grant or deny the fixture's approval.
            for variable in ("GITHUB_ACTIONS", "GITHUB_EVENT_NAME", "GITHUB_REF", "QAPLET_VALIDATION_REF"):
                os.environ.pop(variable, None)
            repo = Path(temp)
            self.copied_repo(repo)
            path = repo / "toolchains/qaplet.lock.json"
            data = json.loads(path.read_bytes())
            data["lock_state"] = "selected_pending_validation"
            path.write_bytes(json.dumps(data).encode())
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            key = "QAPLET_VALIDATION_LOCK_SHA256"
            for invalid in ("", "true", "1" * 64, digest.upper()):
                with patch.dict(os.environ, {key: invalid}):
                    self.assertNotEqual(self.run_cli("--lock", path)[0].returncode, 0)
            with patch.dict(os.environ, {key: digest}):
                result, checked = self.run_cli("--lock", path)
                self.assertEqual(result.returncode, 0, checked)
                self.assertEqual(checked["input_lock"]["lock_state"], "selected_pending_validation")
                self.assertEqual(checked["input_lock"]["validation_scope"], "candidate")
                self.assertFalse(checked["release_ready"])
                ref = "refs/heads/codex/approved"
                with patch.dict(os.environ, GITHUB_ACTIONS="true", GITHUB_REF=ref, GITHUB_EVENT_NAME="push"):
                    result, refused = self.run_cli("--lock", path)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("exact approved branch and event", refused["reason"])
                for actual, event, success in ((ref, "push", True), (ref, "workflow_dispatch", True),
                                               (ref.upper(), "push", False), ("", "push", False),
                                               (ref, "pull_request", False), ("refs/pull/7/merge", "pull_request", False)):
                    with self.subTest(actual=actual, event=event), patch.dict(
                            os.environ, GITHUB_ACTIONS="true", QAPLET_VALIDATION_REF=ref,
                            GITHUB_REF=actual, GITHUB_EVENT_NAME=event):
                        process, decision = self.run_cli("--lock", path)
                        self.assertEqual(process.returncode == 0, success, decision.get("reason"))
                _, probe = self.run_cli("--lock", path, "--purpose", "probe")
                self.assertNotEqual(checked["input_lock"], probe["input_lock"])
                other = path.with_name("alternate.json")
                shutil.copyfile(path, other)
                self.assertNotEqual(self.run_cli("--lock", other)[0].returncode, 0)
                path.write_bytes(path.read_bytes() + b"\n")
                self.assertNotEqual(self.run_cli("--lock", path)[0].returncode, 0)
                os.environ[key] = hashlib.sha256(path.read_bytes()).hexdigest()
                (repo / "scripts/build_ape.py").write_bytes(b"changed")
                result, refused = self.run_cli("--lock", path)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("recipe conflict", refused["reason"])

    def copied_repo(self, destination):
        for name in ("scripts", "toolchains", "third_party", "tests/native"):
            shutil.copytree(ROOT / name, destination / name,
                            ignore=shutil.ignore_patterns("evidence", "__pycache__"))
        shutil.copyfile(ROOT / "Makefile", destination / "Makefile")

    def run_cli(self, *options):
        with tempfile.TemporaryDirectory(prefix="qaplet-input-report-") as temp:
            report = Path(temp) / "report.json"
            result = subprocess.run([sys.executable, str(CLI), "resolve", *map(str, options),
                                     "--report", str(report)], cwd=ROOT, capture_output=True,
                                    text=True, timeout=30)
            self.assertTrue(report.is_file(), result.stdout + result.stderr)
            return result, json.loads(report.read_text(encoding="utf-8"))

    def copy_c2(self, repo):
        # Use the frozen C2 manifests in the isolated copy. A C2 lock must not
        # be able to authenticate a source tree with the extra patch.
        self.copied_repo(repo)
        for name in ("source.lock.json", "patches.json"):
            shutil.copyfile(HISTORY / ("quickjs-c2-" + name), repo / "third_party/quickjs" / name)
        path = repo / "toolchains/qaplet.lock.json"
        shutil.copyfile(C2_PINNED, path)
        return path

    def check_c2_promotion(self, raw):
        candidate = (ROOT / "toolchains/quickjs-05ea3cca-c2.lock.json").read_bytes()
        self.assertEqual(hashlib.sha256(candidate).hexdigest(), C2_SHA256)
        expected = json.loads(candidate)
        self.assertEqual(expected["lock_state"], "selected_pending_validation")
        expected["lock_state"] = "pinned"
        expected["selection"]["promotion"] = {
            "product_source": "82f50a93f6bd11da6335287102e7c337bf737713",
            "qualification_source": "30f4fcfeab6cfd74e2559e659e601a4357a538c7",
            "qualification_run_id": 52112863312,
            "qualification_attempt": 1,
            "evidence_bundle_sha256": "c1f0022242a1389363d2069363a4942d530860a0e0dd7678ccb38163e7a7d105",
            "candidate_lock_sha256": C2_SHA256,
            "previous_lock_sha256": "fc4572c56a308ed9577bf9415067e56971ae8081fc78eec9d6df86adf0a5f5af",
        }
        self.assertEqual(raw, (json.dumps(expected, indent=2) + "\n").encode())

    def test_c2_promotion_rejects_changed_provenance_even_with_valid_recipes(self):
        pinned = json.loads(C2_PINNED.read_bytes())
        for mutate in (
            lambda v: v.update(lock_state="selected_pending_validation"),
            lambda v: v["selection"].pop("promotion"),
            lambda v: v["selection"]["promotion"].update(qualification_attempt=True),
            lambda v: v["selection"]["promotion"].update(qualification_run_id=52112863312.0),
            lambda v: v["selection"]["promotion"].update(product_source="0" * 40),
            lambda v: v["selection"]["promotion"].update(evidence_bundle_sha256="0" * 64),
        ):
            other = copy.deepcopy(pinned)
            mutate(other)
            with self.assertRaises(AssertionError):
                self.check_c2_promotion((json.dumps(other, indent=2) + "\n").encode())

    def test_historical_c2_promotion_keeps_qualified_selection(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-c2-pinned-") as temp:
            path = self.copy_c2(Path(temp))
            self.check_c2_promotion(path.read_bytes())
            self.check_pinned_build(path, C2_PINNED_SHA256,
                                    "23a0518b80490acad93a67c0f9052f55ce2c7a4ae7b7acb12ba26cccc8ffcbb3")

    def check_pinned_build(self, path, digest, input_id):
        raw = path.read_bytes()
        result, report = self.run_cli("--lock", path)
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual(report["selection"], json.loads(raw)["selection"])
        current = report["input_lock"]
        self.assertEqual(current["lock_state"], "pinned")
        self.assertEqual(current["sha256"], digest)
        self.assertEqual(current["input_id"], input_id)
        self.assertNotIn("validation_scope", current)
        self.assertFalse(report["release_ready"])
        for digest in (C2_SHA256, WEAK_SHA256, current["sha256"], "1" * 64):
            with self.subTest(digest=digest), patch.dict(os.environ, QAPLET_VALIDATION_LOCK_SHA256=digest):
                result, refused = self.run_cli("--lock", path)
                self.assertEqual(result.returncode, 1, refused)
                self.assertIn("conflicts with a pinned input", refused["reason"])

    def test_preserved_c2_candidate_still_requires_its_own_approval(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-c2-") as temp, patch.dict(os.environ):
            repo = Path(temp)
            path = self.copy_c2(repo)
            shutil.copyfile(repo / "toolchains/quickjs-05ea3cca-c2.lock.json", path)
            key = "QAPLET_VALIDATION_LOCK_SHA256"
            for variable in (key, "QAPLET_VALIDATION_REF", "GITHUB_ACTIONS", "GITHUB_REF", "GITHUB_EVENT_NAME"):
                os.environ.pop(variable, None)
            result, refused = self.run_cli("--lock", path)
            self.assertEqual(result.returncode, 1, refused)
            self.assertIn("selected_pending_validation", refused["reason"])
            os.environ[key] = C2_SHA256
            result, checked = self.run_cli("--lock", path)
            self.assertEqual(result.returncode, 0, checked)
            self.assertEqual(checked["input_lock"]["lock_state"], "selected_pending_validation")
            self.assertEqual(checked["input_lock"]["validation_scope"], "candidate")
            self.assertEqual(checked["input_lock"]["input_id"],
                             "fb84bf2e5c518492773bc043ab96d6f675651791665f87652e87fefe0ed3add4")
            self.assertFalse(checked["release_ready"])
            os.environ.update(GITHUB_ACTIONS="true", GITHUB_EVENT_NAME="push",
                              GITHUB_REF="refs/heads/codex/m3.1-cosmocc-5.1.0")
            result, refused = self.run_cli("--lock", path)
            self.assertEqual(result.returncode, 1, refused)
            self.assertIn("exact approved branch and event", refused["reason"])

    def test_c2_and_weak_keys_do_not_share_validation_authority_or_manifests(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-weak-keys-") as temp, patch.dict(os.environ):
            for name in ("QAPLET_VALIDATION_REF", "GITHUB_ACTIONS", "GITHUB_REF", "GITHUB_EVENT_NAME"):
                os.environ.pop(name, None)
            repo = Path(temp)
            self.copied_repo(repo)
            path = repo / "toolchains/qaplet.lock.json"
            key = "QAPLET_VALIDATION_LOCK_SHA256"
            shutil.copyfile(WEAK_SELECTED, path)
            for incorrect in ("", C2_SHA256, C2_PINNED_SHA256):
                os.environ[key] = incorrect
                result, refused = self.run_cli("--lock", path)
                self.assertEqual(result.returncode, 1, refused)
                self.assertIn("selected_pending_validation", refused["reason"])
            os.environ[key] = WEAK_SHA256
            result, checked = self.run_cli("--lock", path)
            self.assertEqual(result.returncode, 0, checked)
            self.assertEqual(checked["input_lock"]["validation_scope"], "candidate")
            self.assertEqual(checked["input_lock"]["input_id"],
                             "75f0ec223728f77536acfb0f96481da37b8e3462ca57c47fa7b8c53c11365e6d")
            self.assertFalse(checked["release_ready"])
            shutil.copyfile(repo / "toolchains/quickjs-05ea3cca-c2.lock.json", path)
            os.environ[key] = C2_SHA256
            result, refused = self.run_cli("--lock", path)
            self.assertEqual(result.returncode, 1, refused)
            self.assertIn("manifest/recipe conflict: third_party/quickjs/source.lock.json", refused["reason"])

    def test_weak_key_promotion_and_ordinary_build(self):
        path = ROOT / "toolchains/qaplet.lock.json"
        candidate = WEAK_SELECTED.read_bytes()
        self.assertEqual(hashlib.sha256(candidate).hexdigest(), WEAK_SHA256)
        expected = json.loads(candidate)
        self.assertEqual(expected["lock_state"], "selected_pending_validation")
        self.assertNotIn("promotion", expected["selection"])
        expected["lock_state"] = "pinned"
        expected["selection"]["promotion"] = {
            "product_source": "34fcf1b6a589eb9184456ae5edd8fc9d1dfe8ab0",
            "candidate_lock_sha256": WEAK_SHA256,
            "previous_lock_sha256": C2_PINNED_SHA256,
            "local_validation_sha256": "34cb766712ff5d449ef2fbb80d5bc48be0596ed2516601cf8807dfcb71eea6c9",
        }
        self.assertEqual(path.read_bytes(), (json.dumps(expected, indent=2) + "\n").encode())
        self.check_pinned_build(path, "5c2c2e112a8d55ee3bd27960427e9b51fa50bcb7215b79a1a2ee10776708f59e",
                                "269269160965251d3e5df9371b1d5111b4ef6f9ef67b5ad8f4d59bf5d49f2df6")

    def test_current_target_resolves_exact_identities_without_touching_cache(self):
        result, report = self.run_cli("--purpose", "probe")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(report["selection"]["quickjs"]["commit"],
                         "05ea3cca30c3219fa6fa279ddddad37bb1b6c40f")
        self.assertEqual(report["selection"]["cosmocc"]["archive"]["sha256"],
                         "5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69")
        cosmocc = report["selection"]["cosmocc"]
        self.assertNotIn("run", cosmocc)
        self.assertEqual(cosmocc["release"]["release_id"], 481086811)
        self.assertEqual(cosmocc["release"]["asset_id"], 880037446)
        self.assertEqual(cosmocc["release"]["tag_commit"], "3b5cef4ad7a0c6b5e7517491d97eaeae9565278c")
        self.assertFalse(cosmocc["signed_attestation"])
        self.assertEqual(cosmocc["libc_source"]["status"], "unproven")
        self.assertEqual(report["selection"]["quickjs"]["git_tree_oid"],
                         "7baf1d9afa32d709ef6b3b01aca0af750cdcea69")
        self.assertFalse(report["release_ready"])
        self.assertEqual(report["commands"], [])

    def test_all_consumers_refuse_a_conflicting_legacy_manifest_before_using_tools(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-input-conflict-") as temp:
            repo = Path(temp)
            self.copied_repo(repo)
            path = repo / "toolchains/cosmocc.lock.json"
            value = json.loads(path.read_text(encoding="utf-8"))
            value["archive"]["sha256"] = "1234567890abcdef" * 4
            path.write_text(json.dumps(value), encoding="utf-8")
            # Exercise the actual component guard under ordinary pinned resolution.
            ordinary = dict(os.environ)
            for variable in ("QAPLET_VALIDATION_LOCK_SHA256", "QAPLET_VALIDATION_REF"):
                ordinary.pop(variable, None)
            commands = [("quickjs_source.py", "verify"), ("nightly_toolchain.py", "verify"),
                        ("ape_helpers.py", "verify"), ("startup_loaders.py", "verify"),
                        ("build_ape.py", "build"), ("native_io.py", "build"),
                        ("pages64k.py", "build")]
            for script, operation in commands:
                with self.subTest(script=script):
                    report = repo / "out" / (script + ".json")
                    result = subprocess.run([sys.executable, str(repo / "scripts" / script), operation,
                                             "--report", str(report)], cwd=repo, env=ordinary, capture_output=True,
                                            text=True, timeout=30)
                    actual = json.loads(report.read_text(encoding="utf-8"))
                    blockers = {"native_io.py": "Native I/O artifacts are built on Ubuntu only",
                                "pages64k.py": "Probe builds require Ubuntu"}
                    if sys.platform == "win32" and script in blockers:
                        self.assertEqual((result.returncode, actual["status"], actual["reason"]),
                                         (2, "blocked", blockers[script]))
                        self.assertEqual(actual["commands"], [])
                        # Exercise the same input guard independently of the OS build prerequisite.
                        result = subprocess.run([sys.executable, "scripts/input_lock.py", "resolve",
                                                 "--report", str(report.with_suffix(".lock.json"))], cwd=repo,
                                                env=ordinary, capture_output=True, text=True, timeout=30)
                        actual = json.loads(report.with_suffix(".lock.json").read_bytes())
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertIn("conflict", actual["reason"].lower())
                    self.assertEqual(actual["commands"], [])

    def test_audit_rejects_new_legacy_authority_even_through_a_path_variable(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-input-audit-") as temp:
            repo = Path(temp)
            self.copied_repo(repo)
            (repo / "scripts/unmigrated.py").write_text(
                'from evidence import read_json\nfrom foundation import ROOT\n'
                'old_lock = ROOT / "toolchains/cosmocc.lock.json"\nvalue = read_json(old_lock)\n', encoding="utf-8")
            report = repo / "out/audit.json"
            result = subprocess.run([sys.executable, str(repo / "scripts/input_lock.py"), "audit", "--purpose", "probe",
                                     "--report", str(report)], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("unmigrated.py", json.loads(report.read_text(encoding="utf-8"))["reason"])

    def test_bad_schema_fields_manifests_helpers_and_selected_builds_fail_closed(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-input-negative-") as temp:
            repo = Path(temp)
            self.copied_repo(repo)
            path = repo / "toolchains/qaplet.lock.json"
            original = json.loads(path.read_text(encoding="utf-8"))
            changes = [lambda v: v.update(schema=""), lambda v: v.update(schema="qaplet.toolchain-lock.v99"),
                       lambda v: v.update(lock_state="unknown"),
                       lambda v: v.update(lock_state="selected_pending_validation"),
                       lambda v: v["selection"]["quickjs"].update(commit="1234567890abcdef" * 2 + "12345678"),
                       lambda v: v["selection"]["quickjs"].update(git_tree_oid=None),
                       lambda v: v["selection"]["quickjs"].update(patchset_sha256="0" * 64),
                       lambda v: v["selection"]["cosmocc"].update(component_manifest_sha256="0" * 64),
                       lambda v: v["manifests"].pop("ape_helpers"),
                       lambda v: v["recipes"].pop(), lambda v: v["metadata"].pop()]
            for change in changes:
                value = copy.deepcopy(original)
                change(value)
                path.write_text(json.dumps(value), encoding="utf-8")
                result, report = self.run_cli("--lock", path)
                self.assertEqual(result.returncode, 1, report)
                self.assertEqual(report["commands"], [])
            value = copy.deepcopy(original)
            value["lock_state"] = "selected_pending_validation"
            path.write_text(json.dumps(value), encoding="utf-8")
            for purpose in ("fetch", "probe"):
                result, report = self.run_cli("--lock", path, "--purpose", purpose)
                self.assertEqual(result.returncode, 0, report)
                self.assertEqual(report["input_lock"]["lock_state"], "selected_pending_validation")

    def test_migration_stages_a_candidate_without_replacing_metadata_or_existing_output(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-input-migration-") as temp:
            repo = Path(temp)
            self.copied_repo(repo)
            candidate = repo / "toolchains/candidate.json"
            report = repo / "out/migration.json"
            argv = [sys.executable, str(repo / "scripts/input_lock.py"), "migrate", "--source-cache",
                    str(ROOT / ".cache/quickjs"), "--output", str(candidate), "--report", str(report)]
            if not (ROOT / ".cache/quickjs").is_dir():
                self.skipTest("Actual source cache required for migration replay")
            before = (repo / "toolchains/qaplet.lock.json").read_bytes()
            result = subprocess.run(argv, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(json.loads(candidate.read_text(encoding="utf-8"))["lock_state"], "selected_pending_validation")
            published = candidate.read_bytes()
            # Migration reconstructs selected inputs, never a previous promotion.
            self.assertEqual(hashlib.sha256(WEAK_SELECTED.read_bytes()).hexdigest(), WEAK_SHA256)
            self.assertEqual(json.loads(published), json.loads(WEAK_SELECTED.read_bytes()))
            result = subprocess.run(argv, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(candidate.read_bytes(), published)
            self.assertEqual((repo / "toolchains/qaplet.lock.json").read_bytes(), before)
            self.assertFalse(list(candidate.parent.glob("*.tmp")))

    def test_fixture_flags_cannot_rewrite_production_manifests(self):
        for script, lock in (("quickjs_source.py", "third_party/quickjs/source.lock.json"),
                             ("nightly_toolchain.py", "toolchains/cosmocc.lock.json")):
            with tempfile.TemporaryDirectory(prefix="qaplet-fixture-guard-") as temp:
                report = Path(temp) / "report.json"
                before = (ROOT / lock).read_bytes()
                result = subprocess.run([sys.executable, str(ROOT / "scripts" / script), "bump",
                                         "--fixture-lock", "--report", str(report)],
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("Fixture mode", json.loads(report.read_text(encoding="utf-8"))["reason"])
                self.assertEqual((ROOT / lock).read_bytes(), before)

    def test_fixture_mode_cannot_target_another_production_manifest_or_source_directory(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-fixture-target-") as temp:
            repo = Path(temp)
            self.copied_repo(repo)
            for target in ("toolchains/qaplet.lock.json", "toolchains/cosmocc.lock.json",
                           "third_party/quickjs/candidate.json", "scripts/bad.json"):
                report = repo / "out/refusal.json"
                result = subprocess.run([sys.executable, str(repo / "scripts/quickjs_source.py"), "bump",
                                         "--fixture-lock", "--lock", str(repo / target),
                                         "--repository", str(repo / "absent-upstream"), "--report", str(report)],
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                actual = json.loads(report.read_text(encoding="utf-8"))
                self.assertIn("Fixture mode", actual["reason"])
                self.assertEqual(actual["commands"], [])

    def test_non_object_lock_replaces_a_previous_pass_with_structured_failure(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-input-shape-") as temp:
            work = Path(temp)
            for value in (None, [], "unknown"):
                (work / "toolchains").mkdir(exist_ok=True)
                (work / "out").mkdir(exist_ok=True)
                lock, report = work / "toolchains/bad-lock.json", work / "out/refusal.json"
                lock.write_text(json.dumps(value), encoding="utf-8")
                report.write_text('{"status":"pass","old_report":true}', encoding="utf-8")
                result = subprocess.run([sys.executable, str(CLI), "resolve", "--lock", str(lock),
                                         "--report", str(report)], capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 1)
                actual = json.loads(report.read_text(encoding="utf-8"))
                self.assertEqual(actual["status"], "fail", result.stderr)
                self.assertNotIn("old_report", actual)

    def test_report_aliases_cannot_replace_original_inputs_or_a_migration_candidate(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-input-output-") as temp:
            repo = Path(temp)
            self.copied_repo(repo)
            targets = [repo / "toolchains/qaplet.lock.json", repo / "toolchains/cosmocc.lock.json",
                       repo / "scripts/input_lock.py", repo / ".cache/archive.zip",
                       repo / "toolchains/candidate.json"]
            targets[3].parent.mkdir()
            targets[3].write_bytes(b"only archive copy")
            for target in targets:
                with self.subTest(target=target):
                    before = target.read_bytes() if target.exists() else None
                    result = subprocess.run([sys.executable, str(repo / "scripts/input_lock.py"), "migrate",
                                             "--source-cache", str(repo / ".cache/absent"),
                                             "--output", str(target), "--report", str(target)],
                                            capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, 1)
                    if before is None:
                        self.assertFalse(target.exists(), result.stdout + result.stderr)
                    else:
                        self.assertEqual(target.read_bytes(), before)

    def test_migration_supplier_error_preserves_originals_and_writes_failure(self):
        if not (ROOT / ".cache/quickjs").is_dir():
            self.skipTest("Actual source cache required for migration refusal replay")
        with tempfile.TemporaryDirectory(prefix="qaplet-input-migration-error-") as temp:
            repo = Path(temp)
            self.copied_repo(repo)
            lock = json.loads((ROOT / "third_party/quickjs/source.lock.json").read_text(encoding="utf-8"))
            name = lock["commit"] + "-" + lock["patch_manifest_sha256"][:16]
            source = repo / ".cache/quickjs" / name / "source"
            shutil.copytree(ROOT / ".cache/quickjs" / name / "source", source, symlinks=True)
            try:
                (source / "refused-link").symlink_to(source / "VERSION")
            except OSError:
                self.skipTest("Requires symlink permission for the source refusal fixture")
            report, output = repo / "out/refusal.json", repo / "toolchains/candidate.json"
            report.parent.mkdir()
            report.write_text('{"status":"pass"}', encoding="utf-8")
            before = (repo / "toolchains/qaplet.lock.json").read_bytes()
            result = subprocess.run([sys.executable, str(repo / "scripts/input_lock.py"), "migrate",
                                     "--output", str(output), "--report", str(report)],
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            actual = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(actual["status"], "fail")
            self.assertIn("symlink", actual["reason"])
            self.assertFalse(output.exists())
            self.assertEqual((repo / "toolchains/qaplet.lock.json").read_bytes(), before)

    def test_report_cannot_overwrite_an_explicit_source_cache_outside_checkout(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-external-cache-") as temp:
            work = Path(temp)
            repo, cache = work / "repo", work / "external-cache"
            self.copied_repo(repo)
            target = cache / "pin/source/VERSION"
            target.parent.mkdir(parents=True)
            target.write_bytes(b"2026-06-04\n")
            result = subprocess.run([sys.executable, str(repo / "scripts/input_lock.py"), "migrate",
                                     "--source-cache", str(cache), "--output", str(repo / "toolchains/qaplet.lock.json"),
                                     "--report", str(target)], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(target.read_bytes(), b"2026-06-04\n")
            self.assertFalse(json.loads(result.stdout)["report_written"])

    def test_missing_version_becomes_a_fresh_supplier_cli_failure(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-missing-version-") as temp:
            repo = Path(temp)
            self.copied_repo(repo)
            source_path, unified_path = repo / "third_party/quickjs/source.lock.json", repo / "toolchains/qaplet.lock.json"
            source, unified = json.loads(source_path.read_text(encoding="utf-8")), json.loads(unified_path.read_text(encoding="utf-8"))
            source["upstream"]["files"] = [entry for entry in source["upstream"]["files"] if entry["path"] != "VERSION"]
            source["upstream"]["sha256"] = hashlib.sha256(json.dumps(source["upstream"]["files"],
                sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            raw = json.dumps(source).encode()
            source_path.write_bytes(raw)
            unified["manifests"]["quickjs"].update(sha256=hashlib.sha256(raw).hexdigest(), size_bytes=len(raw))
            unified["selection"]["quickjs"]["upstream_sha256"] = source["upstream"]["sha256"]
            unified_path.write_text(json.dumps(unified), encoding="utf-8")
            report = repo / "out/refusal.json"
            report.parent.mkdir()
            for script in ("quickjs_source.py", "nightly_toolchain.py", "build_ape.py"):
                report.write_text('{"status":"pass","old_report":true}', encoding="utf-8")
                operation = "build" if script == "build_ape.py" else "verify"
                result = subprocess.run([sys.executable, str(repo / "scripts" / script), operation,
                                         "--controlled-probe", "--report", str(report)], capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 1)
                actual = json.loads(report.read_text(encoding="utf-8"))
                self.assertEqual(actual["status"], "fail", result.stderr)
                self.assertIn("VERSION", actual["reason"])
                self.assertEqual(actual["commands"], [])

    def test_helper_build_refuses_other_inputs_and_wrong_source_before_using_zig(self):
        _, resolved = self.run_cli("--purpose", "probe")
        with tempfile.TemporaryDirectory(prefix="qaplet-helper-identity-") as temp:
            work = Path(temp)
            for wrong_source in (False, True):
                producer = {"report_kind": "ape-build", "status": "pass", "input_lock": copy.deepcopy(resolved["input_lock"]),
                            "portable_helpers": {"source": {"commit": "wrong-helper-source"}}}
                if not wrong_source:
                    producer["input_lock"]["input_id"] = "bad-identity"
                path, report = work / "producer.json", work / "refusal.json"
                path.write_text(json.dumps(producer), encoding="utf-8")
                result = subprocess.run([sys.executable, str(ROOT / "scripts/startup_loaders.py"), "build",
                                         "--controlled-probe", "--producer-report", str(path), "--zig-cache", str(work / "absent"),
                                         "--output-dir", str(work / "loaders"), "--report", str(report)],
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                actual = json.loads(report.read_text(encoding="utf-8"))
                self.assertEqual(actual["commands"], [])
                self.assertFalse((work / "loaders").exists())

    def test_unidentified_producer_cannot_be_relabelled_with_current_inputs(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-unidentified-producer-") as temp:
            work = Path(temp)
            artifacts = []
            for name in ("hello", "quickjs-eval"):
                raw = b"old, unrelated executable bytes"
                (work / (name + ".com")).write_bytes(raw)
                artifacts.append(dict(name=name, sha256=hashlib.sha256(raw).hexdigest(), size_bytes=len(raw)))
            producer = {"schema_version": 1, "report_kind": "ape-build", "status": "pass", "source": {"commit": "old"},
                        "toolchain": {}, "build": {}, "artifacts": artifacts}
            path, report = work / "producer.json", work / "refusal.json"
            path.write_text(json.dumps(producer), encoding="utf-8")
            result = subprocess.run([sys.executable, str(ROOT / "scripts/startup.py"), "run", "--controlled-probe", "--build-report", str(path),
                                     "--artifact-dir", str(work), "--report", str(report)], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 1)
            actual = json.loads(report.read_text(encoding="utf-8"))
            self.assertIn("unified", actual["reason"])
            self.assertEqual(actual["commands"], [])

    def test_non_toolchains_external_lock_cannot_overwrite_its_component(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-lock-layout-") as temp:
            repo = Path(temp)
            self.copied_repo(repo)
            (repo / "locks").mkdir()
            lock = repo / "locks/candidate.json"
            shutil.copyfile(repo / "toolchains/qaplet.lock.json", lock)
            target = repo / "third_party/quickjs/source.lock.json"
            before = target.read_bytes()
            result = subprocess.run([sys.executable, str(CLI), "resolve", "--lock", str(lock), "--report", str(target)],
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(target.read_bytes(), before)

    def test_derived_helper_with_omitted_source_is_rejected_before_artifact_use(self):
        _, resolved = self.run_cli("--purpose", "probe")
        with tempfile.TemporaryDirectory(prefix="qaplet-helper-source-omission-") as temp:
            work = Path(temp)
            producer = {"schema_version": 1, "report_kind": "ape-build", "status": "pass", "input_lock": resolved["input_lock"],
                        "source": {}, "toolchain": {}, "build": {}, "artifacts": []}
            path = work / "producer.json"
            path.write_text(json.dumps(producer), encoding="utf-8")
            entries = [dict(os=system, arch=arch, file=name, sha256=hashlib.sha256(name.encode()).hexdigest(), size_bytes=42)
                       for system, arch, name in (("Linux", "aarch64", "ape-aarch64.elf"), ("Linux", "x86_64", "ape-x86_64.elf"),
                                                  ("Darwin", "x86_64", "ape-x86_64.macho"), ("Darwin", "aarch64", "ape-aarch64.macho"))]
            (work / "helpers.json").write_text(json.dumps({"schema_version": 1, "report_kind": "ape-loaders", "status": "pass",
                "input_lock": resolved["input_lock"], "helpers": entries}), encoding="utf-8")
            result = subprocess.run([sys.executable, str(ROOT / "scripts/startup.py"), "run", "--controlled-probe", "--build-report", str(path),
                                     "--artifact-dir", str(work), "--loader-dir", str(work), "--report", str(work / "refusal.json")],
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 1)
            actual = json.loads((work / "refusal.json").read_text(encoding="utf-8"))
            # Windows launches the PE directly. Validate the malformed loader
            # inventory on every OS, even where the CLI does not consult it.
            with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
                from input_lock import check_loader_bundle, consume_identity
                bundle = json.loads((work / "helpers.json").read_bytes())
                locked = consume_identity(bundle, {}, "probe")
                with self.assertRaisesRegex(ValueError, "helper source"):
                    check_loader_bundle(bundle, locked)
            if sys.platform == "win32":
                self.assertEqual(actual["reason"], "Producer must identify exactly Hello and eval")
            else:
                self.assertIn("helper source", actual["reason"])
            self.assertEqual(actual["commands"], [])


if __name__ == "__main__":
    unittest.main()
