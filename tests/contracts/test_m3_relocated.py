# SPDX-License-Identifier: MIT
"""Check the same-supply native routes for relocation and public C entry."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from m3_native_matrix import TARGETS, catalog


class RelocationWorkflow(unittest.TestCase):
    def test_each_native_job_replays_one_ubuntu_built_package_example(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply, native = jobs['supply'], jobs['native']
        build, = [step for step in supply['steps'] if ' build-relocated ' in step.get('run', '')]
        seal, = [step for step in supply['steps'] if step.get('id') == 'seal']
        upload, = [step for step in supply['steps'] if step.get('id') == 'upload-supply']
        self.assertEqual(supply['runs-on'], 'ubuntu-24.04')
        self.assertLess(supply['steps'].index(seal), supply['steps'].index(build))
        self.assertLess(supply['steps'].index(build), supply['steps'].index(upload))
        self.assertEqual(build['if'], "${{ !cancelled() && steps.seal.outcome == 'success' }}")
        self.assertEqual({row['target'] for row in native['strategy']['matrix']['include']}, set(TARGETS))
        run, = [step for step in native['steps'] if ' --lane relocated ' in step.get('run', '')]
        self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")

    def test_entry_and_relocation_have_separate_native_results(self):
        cases = catalog()['cases']
        entry = cases['03-sdk-entry-boundary']
        relocated = cases['43-same-supply-relocated']
        self.assertEqual(entry['c_route'], {'lane': 'relocated', 'modes': ['entry-boundary']})
        self.assertEqual(relocated['c_route']['lane'], 'relocated')
        self.assertNotIn('entry-boundary', relocated['c_route']['modes'])
        for case in (entry, relocated):
            self.assertEqual(set(case['applicable']), set(TARGETS))
            self.assertIsNone(case['route'])
