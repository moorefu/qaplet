# SPDX-License-Identifier: MIT
"""Keep historical release and current-main matrix identities separate."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
HISTORICAL_SHA256 = "5bb058d1af8fb98486888d7837697f8334b914d6f67f28264179b2a158ffef87"
HISTORICAL = ROOT / "tests/fixtures/runtime-preview-alpha1/compat/matrix.json"
CURRENT = ROOT / "compat/matrix.json"
class MatrixIdentityContract(unittest.TestCase):
    # Keep the historical release and current-main contracts independently
    # observable when CI selects affected tests from the push range.
    def test_historical_release_identity_is_immutable(self):
        raw = HISTORICAL.read_bytes()
        if hashlib.sha256(raw).hexdigest() != HISTORICAL_SHA256:
            self.fail("historical release identity mismatch")
        matrix = json.loads(raw)
        self.assertEqual(matrix["identity"]["version"], "0.1.0-alpha.1")

    def test_current_main_matrix_is_valid_and_distinct(self):
        raw = CURRENT.read_bytes()
        if hashlib.sha256(raw).hexdigest() == HISTORICAL_SHA256:
            self.fail("current main matrix mismatch")
        matrix = json.loads(raw)
        self.assertNotEqual(matrix["identity"]["version"], "0.1.0-alpha.1")
        schema = json.loads((ROOT / "compat/matrix.schema.json").read_bytes())
        self.assertEqual(matrix["schema"], schema["properties"]["schema"]["const"])
        lock = json.loads((ROOT / "toolchains/node-oracle.lock.json").read_bytes())
        self.assertEqual(matrix["oracle"], {key: lock[key] for key in ("version", "flags", "profile")})
        quickjs = json.loads((ROOT / "third_party/quickjs/source.lock.json").read_bytes())
        self.assertEqual(matrix["identity"]["engine_commit"], quickjs["commit"])
        self.assertTrue(matrix["builtins"] and matrix["cases"] and matrix["entries"])


if __name__ == "__main__":
    unittest.main()

# CI rerun marker after rebase onto current main.
