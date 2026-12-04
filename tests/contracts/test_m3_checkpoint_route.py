"""Public matrix routes for conclusive checkpoint comparisons."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SUITE = "tests/fixtures/node-checkpoints/oracle-suite.json"
CLEAN_CASE_IDS = {
    "16-root-order-cjs", "16-root-order-mjs", "16-manual-abort-cjs",
    "16-manual-abort-mjs", "16-abort-callback-mjs", "16-cjs-promise-export",
    "16-cjs-handled-export",
}


ERROR_CASE_IDS = {
    "16-callback-error-mjs", "16-cjs-rejected-export", "16-microtask-error-mjs",
    "16-uncaught-microtask-mjs", "16-uncaught-tick-mjs",
}
CASE_IDS = CLEAN_CASE_IDS | ERROR_CASE_IDS | {"16-validation-mjs"}


class NativeCheckpointRoute(unittest.TestCase):
    def test_catalog_binds_only_ordinary_checkpoint_contracts(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "catalog.json"
            subprocess.run(
                [sys.executable, str(ROOT / "scripts/m3_native_matrix.py"),
                 "catalog", "--report", str(report)],
                cwd=ROOT, check=True, capture_output=True,
            )
            cases = json.loads(report.read_bytes())["cases"]
        routed = {name for name, row in cases.items()
                  if row["route"] and row["route"]["suite"] == SUITE}
        self.assertEqual(routed, CASE_IDS)
        suite = json.loads((ROOT / SUITE).read_bytes())
        for case in suite["cases"]:
            name = case["id"]
            with self.subTest(name=name):
                self.assertEqual(cases[name]["route"]["cases"], [name])
                self.assertEqual(cases[name]["source"], "tests/fixtures/node-checkpoints/" + case["fixture"])
                self.assertEqual(set(cases[name]["applicable"]), {
                    "linux-x64", "linux-arm64", "win-x64", "darwin-x64", "darwin-arm64",
                })
                self.assertEqual(case["stdio"], "regular-files")
                if name in ERROR_CASE_IDS:
                    self.assertEqual(case["contract"]["exit_code"], 1)
                    self.assertEqual(case["contract"]["stdout"], "empty")
                else:
                    self.assertEqual(case["contract"], {"exit_code": 0, "stdout": "empty", "stderr": "empty"})
