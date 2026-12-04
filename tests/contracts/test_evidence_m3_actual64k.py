# SPDX-License-Identifier: MIT
"""Strict selection contracts for separate actual 64 KiB endurance originals."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from evidence_m3_actual64k import LaneOriginals, read_lanes, verify_endurance
from m3_guest_node import replay_transport
from workflow_support import identity


def fixture(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")
    return identity(path)


class Actual64kEnduranceSelection(unittest.TestCase):
    def test_semantic_transport_rejects_originals_replaced_after_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "manifest.json"
            guest_report = root / "guest.json"
            replacement = {"schema_version": 1, "page_size": 65536, "files": [], "commands": []}
            replacement_ref = fixture(manifest, replacement)
            for swapped, reason in (("guest", "Evidence SHA-256/size mismatch: .*guest.json"),
                                    ("manifest", "Guest ran a different input manifest")):
                with self.subTest(swapped=swapped):
                    manifest_ref = fixture(manifest, {})
                    guest = {"schema_version": 1, "report_kind": "arm64-guest", "status": "pass", "report_id": str(uuid4()),
                             "started_at": "2026-12-01T00:00:00+00:00", "finished_at": "2026-12-01T00:00:01+00:00",
                             "guest": {"page_size": 65536}, "manifest": replacement_ref if swapped == "manifest" else manifest_ref,
                             "qemu": {"protocol": {"version": 2}}}
                    selection = {"lane": {"manifest": manifest_ref, "guest_report": fixture(guest_report, guest)}}
                    selected_manifest, selected_guest, _, _ = read_lanes(selection, root, ("lane",), "one lane")["lane"]
                    evidence = LaneOriginals(root)
                    evidence.bind_selected(manifest, selected_manifest)
                    evidence.bind_selected(guest_report, selected_guest)
                    if swapped == "manifest":
                        fixture(manifest, replacement)
                    else:
                        fixture(guest_report, {**guest, "finished_at": "2026-12-01T00:00:02+00:00"})
                    with self.assertRaisesRegex(ValueError, reason):
                        replay_transport(evidence, {}, guest_report, manifest, [], [], selections={})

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
            report_id = str(uuid4())
            for lane in ("single-lifecycle", "mixed"):
                manifest = fixture(root / lane / "manifest.json", {"lane": lane})
                guest = fixture(root / lane / "guest.json", {"report_id": report_id, "lane": lane})
                selection[lane] = {"manifest": manifest, "guest_report": guest}
            with self.assertRaisesRegex(ValueError, "Duplicate or conflicting actual 64 KiB originals"):
                self.verify(selection, root)

    def test_changed_manifest_is_rejected_before_raw_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            selection = {}
            for lane in ("single-lifecycle", "mixed"):
                manifest = fixture(root / lane / "manifest.json", {"lane": lane, "page_size": 65536})
                guest = fixture(root / lane / "guest.json", {"report_id": str(uuid4())})
                selection[lane] = {"manifest": manifest, "guest_report": guest}
            fixture(root / "mixed" / "manifest.json", {"lane": "mixed", "page_size": 40960})
            with self.assertRaisesRegex(ValueError, "original SHA-256/size mismatch"):
                self.verify(selection, root)
