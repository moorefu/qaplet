# SPDX-License-Identifier: MIT
"""Contracts for product-only acceptance and its raw result requirements."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from m3_native_matrix import Originals, catalog, identity
from m3_product_cli import CASES, selected_cases, verify_result


class ProductCliContract(unittest.TestCase):
    def test_product_cases_match_the_native_catalog_without_oracle_credit(self):
        inventory = catalog()
        expected = {'05-shape', '17-timer-shape', '18-performance-missing.mjs',
                    '21-unsupported-exception-modes', '23-readable-default-limits', '29-file-stream-unsupported'}
        self.assertEqual(set(CASES), expected)
        x64 = {'linux-x64', 'win-x64'}
        native = {row['target'] for row in inventory['native']}
        performance_absence = '18-performance-missing.mjs'
        for name, contract in CASES.items():
            with self.subTest(name=name):
                capability = inventory['cases'][name]
                self.assertEqual(capability['source'], contract.source)
                self.assertEqual(set(capability['applicable']), x64 if name == performance_absence else native)
                self.assertIsNone(capability['route'])
        for target in native:
            self.assertEqual(set(selected_cases(target)), expected if target in x64 else expected - {performance_absence})

    def test_actual_product_result_requires_typed_exit_empty_streams_and_expected_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stdout, stderr, marker = (root / name for name in ('stdout.log', 'stderr.log', 'budget.trace'))
            stdout.touch()
            stderr.touch()
            marker.write_bytes(b'budget pass\n')
            expected = {'budget.trace': b'budget pass\n', 'must-not-open.txt': None}
            result = {'command': {'cwd': '/recorded/case', 'exit_code': 0, 'started_at': '2026-12-01T00:00:00Z',
                                  'finished_at': '2026-12-01T00:00:31Z', 'timeout_seconds': 30,
                                  'stdout_log': str(stdout), 'stderr_log': str(stderr)},
                      'files': {'budget.trace': identity(marker), 'must-not-open.txt': {'exists': False}}}
            originals = Originals([f'/recorded/case={root}'])
            verify_result(originals, result, expected)
            for code in (False, 0.0, 1):
                with self.subTest(code=code):
                    result['command']['exit_code'] = code
                    with self.assertRaises(ValueError):
                        verify_result(originals, result, expected)
            result['command']['exit_code'] = 0
            stdout.write_bytes(b'not a silent success')
            with self.assertRaises(ValueError):
                verify_result(originals, result, expected)
            stdout.write_bytes(b'')
            marker.write_bytes(b'rehashed wrong marker\n')
            result['files']['budget.trace'] = identity(marker)
            with self.assertRaises(ValueError):
                verify_result(originals, result, expected)
            marker.write_bytes(expected['budget.trace'])
            result['files']['budget.trace'] = identity(marker)
            forbidden = root / 'must-not-open.txt'
            forbidden.touch()
            result['files']['must-not-open.txt'] = identity(forbidden)
            with self.assertRaises(ValueError):
                verify_result(originals, result, expected)
            forbidden.unlink()
            forbidden.mkdir()
            result['files']['must-not-open.txt'] = {'exists': False}
            with self.assertRaisesRegex(ValueError, 'Unexpected product side-effect file'):
                verify_result(originals, result, expected)
