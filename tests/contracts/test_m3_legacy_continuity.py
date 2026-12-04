# SPDX-License-Identifier: MIT
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from evidence_m3_legacy_continuity import verify_target
from evidence_m3_native import StagedOriginals
from workflow_support import identity


class TestLegacyContinuity(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.originals = StagedOriginals({"/runner": self.root}, self.root)
        self.provider = {"source_commit": "1" * 40, "run_id": 2, "attempt": 1}
        self.handoff = {"source": self.provider["source_commit"]}
        self.lane = {
            "schema": "qaplet-m3-ci-lane.v1", "scope": "legacy", "target": "linux-x64",
            "status": "pass", "formal_m3": False,
            "ci": {"commit": self.provider["source_commit"], "run_id": "2", "run_attempt": "1"},
        }

    def replay(self):
        lane = self.root / "out/m3-ci/results/legacy/lane.json"
        lane.parent.mkdir(parents=True, exist_ok=True)
        lane.write_text(json.dumps(self.lane), encoding="utf-8")
        return verify_target(self.originals, "/runner", "linux-x64", self.provider, self.handoff)

    def test_legacy_lane_cannot_be_joined_to_another_source_run_or_attempt(self):
        for field, wrong in (("commit", "9" * 40), ("run_id", "3"), ("run_attempt", "2")):
            with self.subTest(field=field):
                original = self.lane["ci"][field]
                self.lane["ci"][field] = wrong
                with self.assertRaisesRegex(ValueError, "another provider run or attempt"):
                    self.replay()
                self.lane["ci"][field] = original

    def test_legacy_lane_requires_the_declared_original_lineage(self):
        self.lane["lineage"] = None
        with self.assertRaisesRegex(ValueError, "Unbound original"):
            self.replay()

    def test_legacy_lane_rejects_changed_lineage_bytes(self):
        relative = "out/m3-ci/supply/lineage.json"
        lineage = self.root / relative
        lineage.parent.mkdir(parents=True)
        lineage.write_text(json.dumps(self.handoff), encoding="utf-8")
        self.lane["lineage"] = {**identity(lineage), "path": "/runner/" + relative}
        lineage.write_text(json.dumps({"source": "9" * 40}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Evidence SHA-256/size mismatch"):
            self.replay()


if __name__ == "__main__":
    unittest.main()
