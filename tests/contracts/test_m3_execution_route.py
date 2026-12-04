"""Native evidence routes for the ordinary public performance contracts."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SUITE = "tests/fixtures/node-execution/oracle-performance-suite.json"
CASE_IDS = {
    "18-performance-cjs": "18-performance.cjs",
    "18-performance-mjs": "18-performance.mjs",
    "18-performance-shape-cjs": "18-performance-shape.cjs",
}


class NativePerformanceRoute(unittest.TestCase):
    def test_catalog_binds_only_ordinary_matching_performance_fixtures(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "catalog.json"
            subprocess.run(
                [sys.executable, str(ROOT / "scripts/m3_native_matrix.py"),
                 "catalog", "--report", str(report)],
                cwd=ROOT, check=True, capture_output=True,
            )
            catalog = json.loads(report.read_bytes())
        cases = catalog["cases"]
        routed = {name for name, row in cases.items()
                  if row["route"] and row["route"]["suite"] == SUITE}
        self.assertEqual(routed, set(CASE_IDS.values()))
        suite = json.loads((ROOT / SUITE).read_bytes())
        self.assertEqual({item["id"] for item in suite["cases"]}, set(CASE_IDS))
        for item in suite["cases"]:
            with self.subTest(case=item["id"]):
                case = cases[CASE_IDS[item["id"]]]
                self.assertEqual(case["route"]["cases"], [item["id"]])
                self.assertEqual(case["source"], "tests/fixtures/node-execution/" + item["fixture"])
                self.assertEqual(set(case["applicable"]), {target["target"] for target in catalog["native"]})
                self.assertEqual(item["contract"], {"exit_code": 0, "stdout": "empty", "stderr": "empty"})
