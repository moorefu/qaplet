# SPDX-License-Identifier: MIT
"""The opt-in installer must use verified sources and a sealed tool."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import ci_preview
import installer_deps
import installer_smoke


class InstallerPreview(unittest.TestCase):
    def test_cached_source_is_not_implicitly_trusted(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(ci_preview.subprocess, "run") as acquire:
            cache = Path(tmp)
            spec = json.loads(installer_deps.LOCK.read_bytes())["xz"]
            stem = "xz-" + spec["version"]
            archive = cache / "sources" / stem / (stem + ".tar.gz")
            archive.parent.mkdir(parents=True)
            archive.write_bytes(bytes(spec["size_bytes"]))
            with self.assertRaisesRegex(ValueError, "source mismatch"):
                ci_preview.prepare_sources(cache)
            acquire.assert_not_called()

    def test_partial_fetch_does_not_poison_the_cache(self):
        def partial(command, **kwargs):
            Path(command[-2]).write_bytes(b"partial")
            raise TimeoutError()

        with tempfile.TemporaryDirectory() as tmp, patch.object(ci_preview.subprocess, "run", partial):
            cache = Path(tmp)
            with self.assertRaises(TimeoutError):
                ci_preview.prepare_sources(cache)
            self.assertFalse(any(p.is_file() for p in cache.rglob("*")))

    def test_wrong_or_missing_tool_cannot_reach_execution(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(installer_smoke, "run") as execute:
            supply = Path(tmp)
            expected = hashlib.sha256(b"original").hexdigest()
            with self.assertRaises(FileNotFoundError):
                installer_smoke.consume(supply, expected)
            (supply / "installer.com").write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                installer_smoke.consume(supply, expected)
            execute.assert_not_called()
