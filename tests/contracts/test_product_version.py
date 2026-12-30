# SPDX-License-Identifier: MIT
"""The editable product version and the identities it must not replace."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import capabilities
import qjb_manifest
import qjb_preview
import sdk
import version


class ProductVersion(unittest.TestCase):
    def test_semver(self):
        for text, kind in (("1.0.0", "stable"), ("0.3.0-alpha.3", "alpha"),
                           ("0.3.0-beta.1", "beta"), ("1.2.3-rc.1+build.001", "rc"),
                           ("10.20.30-0a.0", "0a")):
            with self.subTest(text=text), patch.object(version, "product_version",
                                                      return_value=version.parse_version(text)):
                self.assertEqual(version.prerelease_type(), kind)
                self.assertEqual(version.tag(), "v" + text)
                self.assertEqual(version.archive_name("desktop-starter"), f"desktop-starter-{text}.zip")
        for bad in ("", "v1.2.3", "1.2", "1.02.3", "01.0.0", "1.0.00", "1.2.3-00",
                    "1.2.3-rc.01", "1.2.3-", "1.2.3+", "1.2.3+x..y", "1.2.3\n", "1.2.3-β"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                version.parse_version(bad)

    def test_file_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                version.product_version(root)
            for raw in (b"", b"\n", b"1.0.0\n\n", b"1.0.0\r\n", b" 1.0.0", b"\xff", b"1.0.0\n2.0.0"):
                (root / "VERSION").write_bytes(raw)
                with self.subTest(raw=raw), self.assertRaises(ValueError):
                    version.product_version(root)

    def test_cli_in_unrelated_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "VERSION").write_bytes(b"9.8.7\n")

            def invoke(*args):
                return subprocess.run([sys.executable, "-B", ROOT / "scripts/version.py", *args], cwd=tmp,
                                      capture_output=True, timeout=15)

            current = version.product_version()
            self.assertEqual(invoke().stdout.decode().strip(), current)
            self.assertEqual(json.loads(invoke("--json").stdout)["tag"], "v" + current)
            self.assertEqual(invoke("--check-tag", version.tag()).returncode, 0)
            self.assertEqual(invoke("--check-version", current).returncode, 0)
            for args in (("--check-tag", current), ("--check-version", version.tag()),
                         ("--check-tag", "wrong", "--check-tag", version.tag()),
                         ("--check-version", "wrong", "--check-version", current),
                         ("--archive", "../download")):
                self.assertNotEqual(invoke(*args).returncode, 0)

    def test_all_profiles_keep_product_identity(self):
        current = version.product_version()
        self.assertEqual(sdk.runtime_identity()["version"], current)
        self.assertTrue(set(sdk.VERSION_INPUTS).issubset(sdk.RECIPE))
        self.assertEqual(sdk.RUNTIME_METADATA["abi_version"], 1)
        application = qjb_manifest.default_manifest("main.mjs")
        self.assertEqual(application["schema"], "qaplet.app.v1")
        self.assertEqual(application["version"], "0.0.0")
        self.assertEqual(application["integrity"]["manifestVersion"], 1)
        with tempfile.TemporaryDirectory() as tmp:
            for network in (False, True):
                for installer, large in ((False, False), (True, False), (True, True)):
                    qjb_preview.crypto_headers(Path(tmp), m4=network, installer=installer, large_archives=large)
                    matrix = json.loads((Path(tmp) / "matrix.json").read_bytes())
                    self.assertEqual(matrix["identity"]["version"], current)
                    self.assertIn(f'"{current}"', (Path(tmp) / "version_generated.h").read_text(encoding="ascii"))

    def test_dirty_matrix_cannot_drive_an_sdk(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "VERSION").write_bytes(b"1.0.0\n")
            (root / "compat").mkdir()
            (root / sdk.MATRIX_SOURCE).write_text('{"identity":{"version":"2.0.0"}}', encoding="ascii")
            with self.assertRaisesRegex(ValueError, "VERSION"):
                capabilities.generate(check=True, root=root)
            with patch.object(sdk, "ROOT", root), self.assertRaisesRegex(ValueError, "VERSION"):
                sdk.runtime_identity()
