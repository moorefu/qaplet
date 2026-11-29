"""Public historical SDK case selection for native consumers."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]


class SDKLegacyContract(unittest.TestCase):
    def test_catalog_matches_the_historical_m2_native_reports(self):
        for host in ("Linux", "Windows", "Darwin"):
            with self.subTest(host=host):
                result = subprocess.run([sys.executable, str(ROOT / "scripts/sdk_legacy.py"),
                    "catalog", "--expected-os", host], capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)
                cases = json.loads(result.stdout)
                ids = [case["case_id"] for case in cases]
                self.assertEqual(len(set(ids)), len(ids))
                self.assertEqual(len(ids), 229)
                # Sorted case IDs from the independently retained M2 SKU4 native runs.
                actual = hashlib.sha256(("\n".join(sorted(ids)) + "\n").encode()).hexdigest()
                self.assertEqual(actual, "2d58eac5833240736de50de6b565ab52b59b2f7a20439b1e8c619a5271c08412")
                self.assertEqual([case["case_id"] for case in cases if not case["required"]],
                                 ["qaplet-host.module-symlinks"] if host == "Windows" else [])
