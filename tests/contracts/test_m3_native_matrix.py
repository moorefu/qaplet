"""The native matrix preserves every mandatory target and its open routes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "scripts/m3_native_matrix.py"


class NativeM3MatrixContract(unittest.TestCase):
    def test_catalog_keeps_five_mandatory_native_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "catalog.json"
            result = subprocess.run([sys.executable, str(RUNNER), "catalog", "--report", str(report)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            catalog = json.loads(report.read_bytes())
        self.assertEqual([row["target"] for row in catalog["native"]],
                         ["linux-x64", "win-x64", "darwin-x64", "darwin-arm64", "linux-arm64"])
        self.assertTrue(all(row["status"] == "not_run" for row in catalog["native"]))
        self.assertEqual(catalog["workloads"], {"lifecycle": 1000, "mixed": 100})
        self.assertTrue(all("35-explicit-sdk-signals" in row["case_ids"] for row in catalog["native"]))
        self.assertTrue(all("35-console-sigint" not in row["case_ids"]
                            for row in catalog["native"] if row["target"] != "win-x64"))
        self.assertEqual(catalog["cases"]["14-interop-manifest"]["route"]["suite"],
                         "tests/fixtures/node-oracle/interop-suite.json")
        self.assertGreater(len(catalog["cases"]["14-interop-manifest"]["route"]["cases"]), 1)
        self.assertIn("43-same-supply-relocated", catalog["cases"])
        self.assertIn("38-resource-termination", catalog["cases"])
        self.assertIn("41-clack-app", catalog["cases"])

    def test_incomplete_selection_does_not_issue_formal_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            selection, report = root / "selection.json", root / "report.json"
            selection.write_text('{"schema":"qaplet-m3-native-selection.v1","native":{}}',
                                 encoding="utf-8")
            result = subprocess.run([sys.executable, str(RUNNER), "evaluate", "--selection",
                                     str(selection), "--report", str(report)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            evidence = json.loads(report.read_bytes())
        self.assertEqual(evidence["status"], "incomplete")
        self.assertEqual(len(evidence["native"]), 5)
        self.assertTrue(all(row["status"] == "not_run" for row in evidence["native"]))


if __name__ == "__main__":
    unittest.main()
