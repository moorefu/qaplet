# SPDX-License-Identifier: MIT
"""Strict selection contracts for separate actual 64 KiB endurance originals."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from evidence_m3_actual64k import verify_endurance
from workflow_support import identity


def fixture(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")
    return identity(path)


class Actual64kEnduranceSelection(unittest.TestCase):
    def verify(self, selection, root):
        return verify_endurance(selection, root, supply_root=root, product_source=root,
                                supply_refs={}, handoff={}, provider={}, toolchain_archive=None)

    def test_requires_separate_lifecycle_and_mixed_originals(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "Select single-lifecycle and mixed originals"):
                self.verify({"status": "pass", "lifecycle": 1000, "mixed": 100}, Path(directory))


    def test_same_original_directory_cannot_supply_both_lanes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pair = {"manifest": fixture(root / "manifest.json", {}),
                    "guest_report": fixture(root / "guest.json", {})}
            with self.assertRaisesRegex(ValueError, "Duplicate actual 64 KiB lane directory"):
                self.verify({"single-lifecycle": pair, "mixed": pair}, root)

    def test_two_different_reports_cannot_claim_the_same_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            selection = {}
            for lane in ("single-lifecycle", "mixed"):
                manifest = fixture(root / lane / "manifest.json", {"lane": lane})
                guest = fixture(root / lane / "guest.json", {"report_id": "same-execution", "lane": lane})
                selection[lane] = {"manifest": manifest, "guest_report": guest}
            with self.assertRaisesRegex(ValueError, "Duplicate or conflicting actual 64 KiB originals"):
                self.verify(selection, root)

    def test_changed_manifest_is_rejected_before_raw_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            selection = {}
            for lane in ("single-lifecycle", "mixed"):
                manifest = fixture(root / lane / "manifest.json", {"lane": lane, "page_size": 65536})
                guest = fixture(root / lane / "guest.json", {"report_id": lane})
                selection[lane] = {"manifest": manifest, "guest_report": guest}
            fixture(root / "mixed" / "manifest.json", {"lane": "mixed", "page_size": 40960})
            with self.assertRaisesRegex(ValueError, "original SHA-256/size mismatch"):
                self.verify(selection, root)
