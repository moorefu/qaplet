# SPDX-License-Identifier: MIT
"""Strict selection of the actual ARM64 guest terminal and paired application originals."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from evidence_m3_actual64k_platform import verify_platform
from workflow_support import identity


def selected_pair(directory, lane):
    directory.mkdir()
    paths = {"manifest": directory / "manifest.json", "guest_report": directory / "guest.json"}
    for path in paths.values():
        path.write_text(json.dumps({"report_id": lane}), encoding="utf-8")
    return {key: identity(path) for key, path in paths.items()}


class Actual64kPlatformSelection(unittest.TestCase):
    def verify(self, originals, root):
        return verify_platform({"lanes": originals, "inputs": {}}, root, supply_root=root, product_source=root,
                               supply_refs={}, handoff={}, provider={}, toolchain_archive=None, oracle_root=root)

    def test_requires_sdk_tty_and_both_platform_sides(self):
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "Select SDK TTY, platform product, and platform Oracle"):
                self.verify({"status": "pass", "cases": 29}, Path(directory))

    def test_rejects_manifest_and_report_from_different_lanes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            lanes = {lane: selected_pair(root / lane, lane) for lane in ("tty", "platform-product", "platform-oracle")}
            lanes["platform-oracle"]["guest_report"] = lanes["platform-product"]["guest_report"]
            with self.assertRaisesRegex(ValueError, "from one original lane"):
                self.verify(lanes, root)

    def test_rejects_changed_selected_guest_bytes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            lanes = {lane: selected_pair(root / lane, lane) for lane in ("tty", "platform-product", "platform-oracle")}
            (root / "tty/guest.json").write_text('{"report_id": "different"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "original size mismatch"):
                self.verify(lanes, root)
