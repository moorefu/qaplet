"""Explicit CI archive bootstrap never exposes credentials or rolls Nightly."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "scripts/fetch_locked_toolchain.py"
sys.path.insert(0, str(ROOT / "scripts"))
from fetch_locked_toolchain import download_request, main as fetch
from input_lock import loader_inputs
from nightly_toolchain import extraction_policy, validate_lock, release_source, write_json
sys.path.pop(0)


class LockedArchiveContract(unittest.TestCase):
    def test_reissue_preserves_archive_modes_and_checks_aliased_arm_loader_bytes(self):
        lock = json.loads((ROOT / "toolchains/cosmocc.lock.json").read_bytes())
        validate_lock(lock)
        self.assertEqual(lock["extraction"], {"execute_bit_policy": "archive-unix-modes-v1",
                                             "normalized_executable_paths": []})
        raw = {item["path"]: item for item in lock["files"]}
        name, target = "bin/ape-aarch64.elf", "bin/ape-arm64.elf"
        self.assertEqual(loader_inputs(lock)[name], {**raw[target], "path": name})
        self.assertEqual(raw[name]["size_bytes"], 13)
        self.assertEqual(raw[target]["size_bytes"], 9072)
        for record, changes in [(name, {"target": "../ape-arm64.elf"}), (name, {"sha256": "11" * 32}),
                                (target, {"kind": "symlink"}), (target, {"executable": False})]:
            with self.subTest(changes=changes), patch.dict(raw[record], changes), self.assertRaises(ValueError):
                loader_inputs(lock)
        with self.assertRaises(ValueError):
            loader_inputs({"files": [raw[name]]})

    def test_execute_bit_repair_is_bound_to_exact_original_and_reviewed_paths(self):
        lock = json.loads((ROOT / "toolchains/history/m31-877709509-cosmocc.lock.json").read_bytes())
        validate_lock(lock)
        self.assertEqual(loader_inputs(lock)["bin/ape-aarch64.elf"]["size_bytes"], 9032)
        paths = lock["extraction"]["normalized_executable_paths"]
        self.assertEqual(len(set(paths)), 44)
        self.assertIn("libexec/gcc/aarch64-linux-cosmo/16.2.0/ld", paths)
        self.assertNotIn("bin/ape-m1.c", paths)
        for override in ({"sha256": "12" * 32}, {"size_bytes": 443714884}):
            self.assertEqual(extraction_policy({**lock["archive"], **override})["normalized_executable_paths"], [])
        for changed in (paths[:-1], paths + ["bin/ape-m1.c"], paths + paths[:1]):
            lock["extraction"]["normalized_executable_paths"] = changed
            with self.assertRaisesRegex(ValueError, "execute-bit policy"):
                validate_lock(lock)

    def test_apple_silicon_loader_requires_all_four_tls_hooks(self):
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            from startup_loaders import BuildError, verify_syslib
        recipe = json.loads((ROOT / "toolchains/startup-loaders.lock.json").read_bytes())["recipe"]
        source = "#define SYSLIB_VERSION 11\nM->lib.version = SYSLIB_VERSION;\n"
        for name in recipe["pthread_tls"]:
            source += f"int (*{name})(void);\nM->lib.{name} = {name};\n"
        verify_syslib(source, recipe)
        for old in ["VERSION 11", *(f"M->lib.{name}" for name in recipe["pthread_tls"])]:
            with self.assertRaises(BuildError):
                verify_syslib(source.replace(old, "VERSION 10"), recipe)

    def test_verify_does_not_replace_release_selection_evidence(self):
        with tempfile.TemporaryDirectory() as work:
            report = Path(work) / "retained.json"
            for item in ({"operation": "select-release"}, {"kind": "cosmocc-release"}):
                data = json.dumps(item).encode()
                report.write_bytes(data)
                result = subprocess.run([sys.executable, str(CLI.with_name("nightly_toolchain.py")), "verify",
                                         "--lock", str(Path(work) / "absent.lock.json"), "--report", str(report)],
                                        capture_output=True, timeout=30)
                self.assertIn(b"Existing Release selection", result.stderr)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(report.read_bytes(), data)

    def test_release_retry_cannot_overwrite_an_earlier_report_or_lock(self):
        (ROOT / "out").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "out") as work:
            original = b'{"status":"pass"}\n'
            selected = Path(work) / "selected.lock.json"
            selected.write_bytes(original)
            for name in ("report.json", "other.lock.json"):
                previous = Path(work) / name
                previous.write_bytes(original)
                result = subprocess.run([sys.executable, str(CLI.with_name("nightly_toolchain.py")),
                                         "select-release", "--lock", str(selected),
                                         "--report", str(previous)], capture_output=True, timeout=30)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(b"new separate physical report", result.stderr)
                self.assertEqual(previous.read_bytes(), original)
                self.assertEqual(selected.read_bytes(), original)

    def test_release_publication_does_not_replace_an_existing_selection(self):
        with tempfile.TemporaryDirectory() as work:
            destination = Path(work) / "selected.json"
            write_json(destination, {"winner": 1}, exclusive=True)
            with self.assertRaises(FileExistsError):
                write_json(destination, {"winner": 2}, exclusive=True)
            self.assertEqual(json.loads(destination.read_bytes()), {"winner": 1})
            self.assertEqual(list(destination.parent.iterdir()), [destination])

    def test_historical_nightly_still_requires_authentication(self):
        lock = json.loads((ROOT / "toolchains/history/m3-998e8a41-cosmocc.lock.json").read_bytes())
        validate_lock(lock)
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(PermissionError, "GH_TOKEN"):
                download_request(lock["source"])
        self.assertEqual(lock["source"]["github"]["artifact_id"], 13031425078)

    def test_public_asset_request_omits_token_and_checks_actual_metadata(self):
        lock = json.loads((ROOT / "toolchains/cosmocc.lock.json").read_bytes())
        source = release_source(ROOT / "toolchains/cosmocc.acquisition.json", lock["archive"])
        self.assertEqual(source, lock["source"])
        with patch.dict(os.environ, GH_TOKEN="must-not-leave-process"):
            self.assertEqual(download_request(source),
                ("https://api.github.com/repos/jart/cosmopolitan/releases/assets/880037446",
                 b"Accept: application/octet-stream\n", None))

    def test_tag_and_asset_must_match_the_same_release(self):
        original = (ROOT / "toolchains/cosmocc.acquisition.json").read_bytes()
        for field, value in (("draft", True), ("prerelease", True), ("id", 1), ("tag_name", "latest"),
                             ("asset.id", True), ("asset.size", 443714884), ("asset.digest", None),
                             ("asset.browser_download_url", "https://example.org/other.zip"),
                             ("ref.ref", "refs/heads/master"), ("ref.url", "https://example.org/refs/tags/5.1.0")):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as temp:
                data = json.loads(original)
                release = data["github_release"]
                parent = {"ref": data["github_ref"], "asset": release["assets"][0]}.get(field.split(".")[0], release)
                parent[field.split(".")[-1]] = value
                receipt = Path(temp) / "receipt.json"
                receipt.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(ValueError):
                    release_source(receipt, data["downloaded_archive"])

    def test_public_http_error_can_retry_locked_url_but_bad_bytes_are_final(self):
        for first, attempts in [(22, 2), (0, 1), (28, 1)]:
            with self.subTest(first=first), tempfile.TemporaryDirectory() as temp:
                archive, report = Path(temp) / "archive.zip", Path(temp) / "fetch.json"
                calls = []
                def transfer(argv, **kwargs):
                    self.assertEqual(kwargs["input"], b"Accept: application/octet-stream\n")
                    calls.append(argv[-1])
                    Path(argv[argv.index("--output") + 1]).write_bytes(b"untrusted")
                    return subprocess.CompletedProcess(argv, first if len(calls) == 1 else 0, b"", b"")
                with patch.object(sys, "argv", [str(CLI), "--archive", str(archive), "--report", str(report)]), \
                        patch("fetch_locked_toolchain.shutil.which", return_value="curl"), \
                        patch("fetch_locked_toolchain.host_facts", return_value={}), \
                        patch("fetch_locked_toolchain.subprocess.run", side_effect=transfer):
                    self.assertEqual(fetch(), 1)
                self.assertEqual(calls, ["https://api.github.com/repos/jart/cosmopolitan/releases/assets/880037446",
                                         "https://github.com/jart/cosmopolitan/releases/download/5.1.0/cosmocc-5.1.0.zip"][:attempts])
                self.assertFalse(archive.exists())
                self.assertEqual(len(json.loads(report.read_bytes())["commands"]), attempts)

    def test_release_refuses_mixed_actions_fields_and_unsupported_claims(self):
        original = (ROOT / "toolchains/cosmocc.lock.json").read_bytes()
        for field, value in (("asset_id", False), ("run_id", 41169443573), ("tag_commit", "0" * 40),
                             ("repository", "other/cosmopolitan"), ("asset_name", "other.zip"),
                             ("asset_size_bytes", 1), ("tag", "5.0.1")):
            with self.subTest(field=field):
                lock = json.loads(original)
                lock["source"]["github"][field] = value
                with self.assertRaises(ValueError):
                    validate_lock(lock)

    def test_existing_bad_archive_rejected_without_network_or_overwrite(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-locked-download-") as temp:
            work = Path(temp)
            lock = ROOT / "toolchains/cosmocc.lock.json"
            before = lock.read_bytes()
            (work / "archive.zip").write_bytes(b"broken")
            environment = dict(os.environ)
            environment.pop("GH_TOKEN", None)
            result = subprocess.run([sys.executable, str(CLI), "--archive", str(work / "archive.zip"),
                                     "--report", str(work / "fetch.json")], env=environment,
                                    capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            report = json.loads((work / "fetch.json").read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "fail")
            self.assertIn("refusing overwrite", report["reason"])
            self.assertEqual(report["commands"], [])
            self.assertEqual((work / "archive.zip").read_bytes(), b"broken")
            self.assertEqual(before, lock.read_bytes())

    def test_report_cannot_replace_even_an_invalid_retained_archive(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-locked-report-") as directory:
            archive = Path(directory) / "original.zip"
            archive.write_bytes(b"preserve the rejected original")
            result = subprocess.run([sys.executable, CLI, "--archive", archive, "--report", archive],
                                    capture_output=True, text=True, timeout=20)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(archive.read_bytes(), b"preserve the rejected original")


if __name__ == "__main__":
    unittest.main()
