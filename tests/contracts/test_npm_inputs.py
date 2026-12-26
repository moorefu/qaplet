"""Original npm closure through the public offline input CLI."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "scripts/npm_inputs.py"
LOCK = ROOT / "toolchains/npm-m3.lock.json"
sys.path.insert(0, str(CLI.parent))
import npm_inputs


class CLIHelper:
    def invoke(self, work, command="verify", cache=None, *extra):
        report = work / "report.json"
        result = subprocess.run([sys.executable, str(CLI), command,
            "--cache", str(cache or work / "cache"), "--report", str(report), *extra],
            capture_output=True, text=True, timeout=30)
        if os.environ.get("QAPLET_NPM_TEST_REPORT_DIR"):
            self.invocations = getattr(self, "invocations", 0) + 1
            target = Path(os.environ["QAPLET_NPM_TEST_REPORT_DIR"]) / (self._testMethodName + "-" + str(self.invocations))
            shutil.copytree(work, target)
            (target / "stdout.txt").write_text(result.stdout, encoding="utf-8")
            (target / "stderr.txt").write_text(result.stderr, encoding="utf-8")
            (target / "command.json").write_text(json.dumps({"argv": result.args, "exit_code": result.returncode,
                "original_directory": str(work)}, indent=2), encoding="utf-8")
        return result, json.loads(report.read_text(encoding="utf-8"))


class NpmInputCLI(CLIHelper, unittest.TestCase):
    def test_missing_originals_are_failure_without_fetch_or_cache_population(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            result, report = self.invoke(work)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertEqual(report["status"], "fail")
            self.assertEqual(report["error"]["code"], "missing_resource")
            self.assertFalse((work / "cache").exists())

    def test_report_and_materialization_paths_cannot_overwrite_or_create_each_other(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            protected = work / "cache/original.json"
            protected.parent.mkdir()
            protected.write_text("original sentinel", encoding="utf-8")
            for report, target in [(protected, work / "app"), (work / "app/report.json", work / "app")]:
                result = subprocess.run([sys.executable, str(CLI), "materialize", "--cache", str(protected.parent),
                    "--report", str(report), "--output", str(target)], capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertEqual(json.loads(result.stdout)["error"]["code"], "output_collision")
                self.assertEqual(protected.read_text(encoding="utf-8"), "original sentinel")
                self.assertFalse((work / "app").exists())


@unittest.skipUnless(os.environ.get("QAPLET_NPM_INPUT_CACHE"), "Seven original npm tarballs required")
class OriginalNpmClosure(CLIHelper, unittest.TestCase):
    def copy_originals(self, work):
        cache = work / "cache"
        cache.mkdir()
        for source in Path(os.environ["QAPLET_NPM_INPUT_CACHE"]).iterdir():
            if source.suffix in (".json", ".tgz"):
                shutil.copyfile(source, cache / source.name)
        return cache

    def test_partial_cache_only_publishes_verified_missing_input(self):
        with tempfile.TemporaryDirectory() as temporary:
            cache = self.copy_originals(Path(temporary))
            lock = npm_inputs.read_lock(LOCK)
            spec = lock["packages"]["commander"]["archive"]
            target = cache / spec["file"]
            raw = target.read_bytes()
            target.unlink()

            def transfer(url, staged, limit, *, redirects):
                self.assertEqual((url, limit, redirects), (spec["url"], len(raw), False))
                staged.write_bytes(payload)

            with patch("workflow_support.download_archive", side_effect=transfer) as calls:
                payload = raw[:-1]
                with self.assertRaises(npm_inputs.InputError):
                    npm_inputs.fetch(lock, cache, {})
                self.assertFalse(target.exists())
                payload = raw
                npm_inputs.fetch(lock, cache, {})
                self.assertEqual(target.read_bytes(), raw)
                npm_inputs.fetch(lock, cache, {})
                self.assertEqual(calls.call_count, 2)

    def test_missing_leaf_tamper_and_registry_contradiction_reject_without_materialization(self):
        for kind, expected in [("missing_leaf", "missing_resource"), ("tamper", "digest_mismatch"),
                               ("metadata", "metadata_contradiction")]:
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temporary:
                work = Path(temporary)
                cache = self.copy_originals(work)
                if kind == "missing_leaf":
                    (cache / "fast-string-truncated-width-3.0.2.tgz").unlink()
                elif kind == "tamper":
                    path = cache / "sisteransi-1.0.5.tgz"
                    path.write_bytes(path.read_bytes() + b"corrupt")
                else:
                    path = cache / "commander-15.0.0.json"
                    metadata = json.loads(path.read_text(encoding="utf-8"))
                    metadata["dependencies"] = {"undeclared": "1.0.0"}
                    path.write_text(json.dumps(metadata), encoding="utf-8")
                before = {p.name: p.read_bytes() for p in cache.iterdir()}
                result, report = self.invoke(work, "materialize", cache, "--output", str(work / "application"))
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertEqual(report["error"]["code"], expected)
                self.assertFalse((work / "application").exists())
                self.assertEqual(before, {p.name: p.read_bytes() for p in cache.iterdir()})

    def test_fetch_never_repairs_a_preexisting_corrupt_original_or_contacts_network(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            cache = self.copy_originals(work)
            path = cache / "commander-15.0.0.tgz"
            path.write_bytes(b"preexisting corrupt original")
            result, report = self.invoke(work, "fetch", cache)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertEqual(report["error"]["code"], "digest_mismatch")
            self.assertEqual(report["downloads"], [])
            self.assertEqual(path.read_bytes(), b"preexisting corrupt original")

    def test_archive_traversal_links_collisions_and_expansion_limits_are_rejected(self):
        cases = [("../escape", None, "unsafe_archive"), ("package/../escape", None, "unsafe_archive"),
                 ("package/drive:C", None, "unsafe_archive"), ("package/symlink", tarfile.SYMTYPE, "unsafe_archive"),
                 ("package/hardlink", tarfile.LNKTYPE, "unsafe_archive"),
                 ("package/src/index.js", None, "unsafe_archive"),
                 ("package/SRC/INDEX.JS", None, "unsafe_archive"),
                 ("package/oversize", "expanded", "archive_budget"),
                 ("package/member", "count", "archive_budget")]
        for member_name, kind, expected in cases:
            with self.subTest(member=member_name), tempfile.TemporaryDirectory() as temporary:
                work = Path(temporary)
                cache = self.copy_originals(work)
                path = cache / "sisteransi-1.0.5.tgz"
                buffer = io.BytesIO()
                with tarfile.open(path) as original, tarfile.open(fileobj=buffer, mode="w:gz") as modified:
                    for member in original:
                        modified.addfile(member, original.extractfile(member) if member.isfile() else None)
                    for i in range(1025 if kind == "count" else 1):
                        member = tarfile.TarInfo(member_name + (str(i) if kind == "count" else ""))
                        data = b"x" * (8388609 if kind == "expanded" else 1)
                        if kind in (tarfile.SYMTYPE, tarfile.LNKTYPE):
                            member.type, member.linkname = kind, "../../escape"
                            modified.addfile(member)
                        else:
                            member.size = len(data)
                            modified.addfile(member, io.BytesIO(data))
                data = buffer.getvalue()
                path.write_bytes(data)
                lock = json.loads(LOCK.read_text(encoding="utf-8"))
                entry = lock["packages"]["sisteransi"]["archive"]
                entry.update(size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                    integrity="sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode(),
                    sha1=hashlib.sha1(data).hexdigest())
                modified_lock = work / "controlled-archive-lock.json"
                modified_lock.write_text(json.dumps(lock), encoding="utf-8")
                result, report = self.invoke(work, "materialize", cache, "--output", str(work / "application"),
                                             "--lock", str(modified_lock))
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertEqual(report["error"]["code"], expected)
                self.assertFalse((work / "application").exists())
                self.assertFalse((work / "escape").exists())

    def test_seven_originals_verify_the_exact_selected_dependency_graph(self):
        with tempfile.TemporaryDirectory() as temporary:
            result, report = self.invoke(Path(temporary), cache=Path(os.environ["QAPLET_NPM_INPUT_CACHE"]))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(report["status"], "pass")
            self.assertEqual(report["graph"], {
                "commander": {},
                "@clack/prompts": {"@clack/core": "1.5.1", "sisteransi": "1.0.5",
                    "fast-wrap-ansi": "0.2.0", "fast-string-width": "3.0.2"},
                "@clack/core": {"sisteransi": "1.0.5", "fast-wrap-ansi": "0.2.0"},
                "sisteransi": {}, "fast-wrap-ansi": {"fast-string-width": "3.0.2"},
                "fast-string-width": {"fast-string-truncated-width": "3.0.2"},
                "fast-string-truncated-width": {}})
            self.assertEqual(len(report["packages"]), 7)
            self.assertEqual(report["product_compatibility"], "not_run")
            self.assertEqual(report["network"], "disabled")

    def test_originals_materialize_as_unchanged_real_node_modules_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            result, report = self.invoke(work, "materialize", Path(os.environ["QAPLET_NPM_INPUT_CACHE"]),
                                         "--output", str(work / "application"))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(report["status"], "pass")
            node_modules = work / "application/node_modules"
            self.assertEqual(json.loads((node_modules / "@clack/prompts/package.json").read_text(encoding="utf-8"))["version"], "1.8.1")
            self.assertIn("export", (node_modules / "commander/index.js").read_text(encoding="utf-8"))
            replay = subprocess.run([sys.executable, str(CLI), "verify", "--cache",
                os.environ["QAPLET_NPM_INPUT_CACHE"], "--materialized", str(work / "application"),
                "--report", str(work / "replay.json")], capture_output=True, text=True, timeout=30)
            self.assertEqual(replay.returncode, 0, replay.stdout + replay.stderr)
            (node_modules / "unexpected").mkdir()
            extra = subprocess.run([sys.executable, str(CLI), "verify", "--cache",
                os.environ["QAPLET_NPM_INPUT_CACHE"], "--materialized", str(work / "application"),
                "--report", str(work / "extra.json")], capture_output=True, text=True, timeout=30)
            self.assertEqual(extra.returncode, 1, extra.stdout + extra.stderr)
            self.assertEqual(json.loads((work / "extra.json").read_text(encoding="utf-8"))["error"]["code"], "materialized_mismatch")
            (node_modules / "unexpected").rmdir()
            (node_modules / "sisteransi/src/index.js").write_text("tampered", encoding="utf-8")
            bad = subprocess.run([sys.executable, str(CLI), "verify", "--cache",
                os.environ["QAPLET_NPM_INPUT_CACHE"], "--materialized", str(work / "application"),
                "--report", str(work / "tamper.json")], capture_output=True, text=True, timeout=30)
            self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
            self.assertEqual(json.loads((work / "tamper.json").read_text(encoding="utf-8"))["error"]["code"], "materialized_mismatch")


if __name__ == "__main__":
    unittest.main()
