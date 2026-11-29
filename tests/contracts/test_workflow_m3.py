# SPDX-License-Identifier: MIT
"""Guard the M3 workflow's same-run artifact exchange and execution boundaries."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import m3_ci
from ci_tiers import NATIVE


class M3WorkflowContract(unittest.TestCase):
    def test_five_native_targets_consume_an_exact_ubuntu_artifact(self):
        workflow = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())
        self.assertEqual(workflow['on']['push']['branches'], ['codex/m3-acceptance'])
        self.assertEqual(workflow['permissions'], {'contents': 'read'})
        self.assertEqual(workflow['env']['GIT_CONFIG_VALUE_0'], 'false')
        jobs = workflow['jobs']
        self.assertEqual(jobs['supply']['runs-on'], 'ubuntu-24.04')
        self.assertEqual(jobs['supply']['outputs']['artifact-id'], '${{ steps.upload-supply.outputs.artifact-id }}')
        supply_upload = next(step for step in jobs['supply']['steps'] if step.get('id') == 'upload-supply')
        self.assertIs(supply_upload['with']['include-hidden-files'], True)
        native = jobs['native']
        matrix = native['strategy']['matrix']['include']
        targets = {row['target']: row['runner'] for row in matrix}
        self.assertEqual(len(matrix), len(targets))
        self.assertEqual(set(targets), set(m3_ci.TARGETS))
        self.assertEqual({m3_ci.TARGETS[target]: runner for target, runner in targets.items()},
                         {(row['os'], row['arch']): row['runner'] for row in NATIVE})
        for name in ('native', 'extended-endurance'):
            steps = jobs[name]['steps']
            transport = next(step for step in steps if step.get('id') == 'download-supply')
            self.assertEqual(transport['with']['artifact-ids'], '${{ needs.supply.outputs.artifact-id }}')
            self.assertNotIn('name', transport['with'])
            self.assertTrue(steps[-1]['uses'].startswith('actions/upload-artifact@'))
            self.assertEqual(steps[-1]['if'], '${{ always() }}')
            self.assertTrue(all('continue-on-error' not in step for step in steps))
            self.assertTrue(all(step['run'].startswith('python scripts/m3_ci.py run ') for step in steps if 'run' in step))
        self.assertEqual(workflow['on']['workflow_dispatch']['inputs']['workload']['default'], 'native')
        self.assertIn("inputs.workload == 'native-and-soak'", jobs['extended-endurance']['if'])

    def test_zero_child_exit_without_raw_receipt_cannot_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            area = Path(directory)
            args = SimpleNamespace(output=area / 'result', lane='startup', target='linux-x64', runner='ubuntu-24.04',
                                   oracle_cache=None, oracle_receipt=None)
            with patch.object(m3_ci, 'native_supply', return_value=(area, {}, [])), \
                    patch.object(m3_ci, 'invoke', return_value=0):
                self.assertEqual(m3_ci.run(args), 1)
            report = json.loads((args.output / 'lane.json').read_bytes())
            self.assertEqual(report['status'], 'fail')
            self.assertIs(report['formal_m3'], False)
            self.assertIn('startup.json', report['reason'])


if __name__ == '__main__':
    unittest.main()
