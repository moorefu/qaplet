# SPDX-License-Identifier: MIT
"""Verify the complete host contract even when a module's load_tests hook is lost."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from ci_tiers import FAST_CONTRACTS, case_ids


class QjbDiscovery(unittest.TestCase):
    def test_required_cases_are_discoverable(self):
        # Discover only. The outer runner executes each case once.
        contract = FAST_CONTRACTS["qjb-store"]
        suite = unittest.TestLoader().discover(str(HERE), pattern=contract.pattern)
        ids = list(case_ids(suite))
        self.assertEqual(len(ids), len(set(ids)))
        missing = contract.required - set(ids)
        self.assertFalse(missing, "Missing required QJB tests: " + ", ".join(sorted(missing)))
