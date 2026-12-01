# SPDX-License-Identifier: MIT
"""The native catalog routes the original synchronous filesystem contracts."""
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from m3_native_matrix import TARGETS, catalog


class SyncFileCatalog(unittest.TestCase):
    def test_fixed_oracle_routes_use_original_fixtures(self):
        cases = catalog()['cases']
        for case_id, stem in {'26-sync-files': 'basic', '26-options': 'options',
                              '26-spans': 'spans', '26-numeric-flags': 'numeric-flags'}.items():
            with self.subTest(case_id=case_id):
                case = cases[case_id]
                self.assertEqual(case['source'], f'tests/fixtures/node-fs/{stem}.mjs')
                self.assertEqual(case['route']['cases'], [case_id])
                self.assertEqual(set(case['applicable']), set(TARGETS))


if __name__ == '__main__':
    unittest.main()
