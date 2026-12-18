# SPDX-License-Identifier: MIT
"""Staged target failures stay visible in serial and isolated replay."""
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from evidence_m3_native import read_targets


class NativeReaders(unittest.TestCase):
    def test_missing_originals_do_not_pass_or_cross_target_boundaries(self):
        results = []
        for workers in (1, 2):
            with tempfile.TemporaryDirectory() as temp:
                output = Path(temp)
                args = SimpleNamespace(repo=output)
                targets = ["linux-x64", "win-x64"]
                jobs = [(args, output, {}, output, None, {}, {}, None, name, {}, {}) for name in targets]
                rows = read_targets(jobs, workers)
                results.append([(name, row["status"], legacy["status"]) for name, row, legacy, _ in rows])
                self.assertEqual(results[-1], [(name, "invalid", "invalid") for name in targets])
                self.assertTrue(all((output / (name + "-partitions.json")).is_file() for name in targets))
        self.assertEqual(*results)
        with self.assertRaises(ValueError):
            read_targets([], 3)
