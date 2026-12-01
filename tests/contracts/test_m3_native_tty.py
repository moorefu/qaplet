# SPDX-License-Identifier: MIT
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from m3_native_matrix import Originals, catalog
from m3_tty import PTY_LOG, RAW, RAW_LIMITS, UNICODE, preflight, record_path, source_fixture
from workflow_support import identity


class NativeTtyTests(unittest.TestCase):
    def test_raw_requires_the_controlling_linux_pty_from_the_catalog(self):
        cases = catalog()['cases']
        self.assertEqual(set(cases[RAW]['applicable']), {'linux-x64', 'linux-arm64'})
        self.assertIn('win-x64', cases[UNICODE]['applicable'])

    def test_preflight_rejects_oversize_and_omitted_alias_without_reading(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cases = {}
            rows = cases[RAW] = {}
            for side in ('product', 'oracle'):
                here = root / 'cases' / RAW / side
                here.mkdir(parents=True)
                raw = here / PTY_LOG
                raw.write_bytes(b'fixture output')
                fixture = here / source_fixture(RAW).name
                fixture.write_bytes(b'fixture')
                rows[side] = {'fixture': identity(fixture), 'raw': {PTY_LOG: identity(raw)}}
            originals = Originals([])
            directory = record_path(root)
            original = root / 'cases' / RAW / 'product' / PTY_LOG
            original.write_bytes(b'.' * (RAW_LIMITS[PTY_LOG] + 1))
            rows['product']['raw'][PTY_LOG] = identity(original)
            with patch.object(originals, 'file', side_effect=AssertionError('raw file read before preflight')):
                _, errors = preflight(originals, directory, cases, 'linux-x64')
                self.assertIn('exceeds its byte limit', errors[RAW])

                omitted = root / 'cases' / UNICODE / 'product'
                omitted.mkdir(parents=True)
                os.link(original, omitted / PTY_LOG)
                _, errors = preflight(originals, directory, cases, 'linux-x64')
                self.assertIn('alias the same physical', errors[RAW])
