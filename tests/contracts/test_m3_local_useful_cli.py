# SPDX-License-Identifier: MIT
"""Protect the selected local application originals before reporting progress."""

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from evidence_m3_local_useful_cli import guard_outputs


class LocalUsefulCLIOutputContract(unittest.TestCase):
    def test_broad_mapping_allows_siblings_and_protects_resolvable_inputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary).resolve()
            destination = directory / 'originals'
            raw = destination / 'win-x64/commander-raw'
            raw.mkdir(parents=True)
            report = raw.parent / 'commander.json'
            oracle = destination / 'node/original.zip'
            oracle.parent.mkdir()
            oracle.write_bytes(b'original Node archive')
            report.write_text(json.dumps({
                'oracle': {'archive': {'path': '/recorded/node/original.zip'}},
            }), encoding='utf-8')
            selection = directory / 'selection.json'
            selection.write_text(json.dumps({
                'schema_version': 1,
                'path_mappings': [None, {'source': '/recorded', 'root': 'originals'}],
                'targets': {'win-x64': {'commander': {'path': '/recorded/win-x64/commander.json'}}},
            }), encoding='utf-8')
            guard_outputs(selection, destination / 'unrelated.json')
            guard_outputs(selection, report.parent / 'different-run.json')
            alias = directory / 'archive-alias.zip'
            os.link(oracle, alias)
            for output in (selection, report, raw / 'unread.json', oracle, alias):
                with self.subTest(output=output), self.assertRaisesRegex(ValueError, 'Output may not'):
                    guard_outputs(selection, output)
