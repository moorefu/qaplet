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
from fetch_locked_toolchain import download_request
from nightly_toolchain import validate_lock, release_source
sys.path.pop(0)


class LockedArchiveContract(unittest.TestCase):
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
                ("https://api.github.com/repos/jart/cosmopolitan/releases/assets/862763877",
                 b"Accept: application/octet-stream\n", None))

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


if __name__ == "__main__":
    unittest.main()
