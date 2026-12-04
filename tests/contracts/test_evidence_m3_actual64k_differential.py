# SPDX-License-Identifier: MIT
"""Strict selections for paired actual ARM64 64 KiB public CLI and Node Oracle."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from evidence_m3_actual64k_differential import verify_differential
from workflow_support import identity


def original(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content), encoding="utf-8")
    return identity(path)


class Actual64kDifferentialSelection(unittest.TestCase):
    def verify(self, selection, root):
        return verify_differential(selection, root, supply_root=root, product_source=root,
                                   supply_refs={}, handoff={}, provider={}, toolchain_archive=None, oracle_root=root)

    def test_cached_differential_receipt_cannot_substitute_for_two_guest_pairs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            selection = {"status": "pass", "verified": "verified.json"}
            with self.assertRaisesRegex(ValueError, "Select actual ARM64 differential lanes and locked inputs"):
                self.verify(selection, root)

    def test_remeasures_selected_signed_node_guest_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lanes = {lane: {"manifest": original(root / lane / "manifest.json", {"lane": lane}),
                            "guest_report": original(root / lane / "guest.json", {"report_id": str(uuid4())})}
                     for lane in ("public", "signed-node")}
            original(root / "signed-node/guest.json", {"report_id": str(uuid4())})
            with self.assertRaisesRegex(ValueError, "original SHA-256/size mismatch: guest.json"):
                self.verify({"lanes": lanes, "inputs": {}}, root)

    def test_rejects_selection_without_explicit_signed_input_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lanes = {lane: {"manifest": original(root / lane / "manifest.json", {"lane": lane}),
                            "guest_report": original(root / lane / "guest.json", {"report_id": str(uuid4())})}
                     for lane in ("public", "signed-node")}
            inputs = {"oracle_libraries": "libraries.json", "oracle_library_cache": "lib", "guest_input_cache": "inputs"}
            with self.assertRaisesRegex(ValueError, "Select all locked differential inputs explicitly"):
                self.verify({"lanes": lanes, "inputs": inputs}, root)
