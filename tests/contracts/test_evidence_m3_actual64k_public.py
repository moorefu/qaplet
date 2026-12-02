# SPDX-License-Identifier: MIT
"""Strict selections for the actual ARM64 64 KiB public contract replay."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from evidence_m3_actual64k_public import verify_public_contracts
from workflow_support import identity


def original(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")
    return identity(path)


class Actual64kPublicSelection(unittest.TestCase):
    def verify(self, selection, root):
        return verify_public_contracts(selection, root, supply_root=root, product_source=root,
                                       supply_refs={}, handoff={}, provider={}, toolchain_archive=None)

    def test_receipts_cannot_substitute_for_three_explicit_original_pairs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            selection = {lane: {"status": "pass", "verified": "verified.json"}
                         for lane in ("public", "checkpoint", "mixed-c")}
            with self.assertRaisesRegex(ValueError, "Select a manifest and guest report for public"):
                self.verify(selection, root)

    def test_selected_guest_report_digest_is_remeasured(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            selection = {lane: {"manifest": original(root / lane / "manifest.json", {"lane": lane}),
                                "guest_report": original(root / lane / "guest.json", {"report_id": str(uuid4())})}
                         for lane in ("public", "checkpoint", "mixed-c")}
            original(root / "mixed-c" / "guest.json", {"report_id": str(uuid4())})
            with self.assertRaisesRegex(ValueError, "original SHA-256/size mismatch: guest.json"):
                self.verify(selection, root)
