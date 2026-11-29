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
from m3_native_matrix import evaluate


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
        failure_upload, = [step for step in jobs['supply']['steps']
                            if step.get('with', {}).get('name', '').startswith('m3-ubuntu-failed-')]
        self.assertEqual(failure_upload['if'], '${{ failure() }}')
        native = jobs['native']
        self.assertIn('/executables/${{ matrix.target }}/', native['steps'][-1]['with']['path'])
        self.assertIs(native['steps'][-1]['with']['include-hidden-files'], True)
        self.assertEqual(m3_ci.ORACLE_SUITES, tuple(m3_ci.SUITES))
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
            other = [step for step in steps if 'run' in step and not step['run'].startswith('python scripts/m3_ci.py run ')]
            if name == 'native':
                control, = other
                self.assertEqual(control['run'],
                                 'python -B -m unittest discover -s tests/contracts -p test_node_oracle.py -k darwin_process_group')
                self.assertIn("matrix.target == 'darwin-x64' || matrix.target == 'darwin-arm64'", control['if'])
            else:
                self.assertEqual(other, [])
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

    def test_linux_64k_endurance_uses_explicit_loader_without_darwin_bundle_flag(self):
        with tempfile.TemporaryDirectory() as directory:
            area = Path(directory)
            args = SimpleNamespace(output=area / 'result', lane='lifecycle', target='linux-arm64',
                                   runner='ubuntu-24.04-arm', commit='a' * 40, oracle_cache=None, oracle_receipt=None)

            def seal_native(_, report, __):
                report['host'].update(os='Linux', execution_arch='aarch64', page_size=65536)
                report['lineage'] = {'sha256': 'b' * 64}
                return area, {'supplier': {'path': '/producer/sdk/build.json'}}, ['/supplied/ape-aarch64.elf']

            with patch.object(m3_ci, 'native_supply', side_effect=seal_native), \
                    patch.object(m3_ci, 'invoke', return_value=1) as invoke:
                self.assertEqual(m3_ci.run(args), 1)
            argv = invoke.call_args.args[0]
            self.assertEqual(argv[argv.index('--loader') + 1], '/supplied/ape-aarch64.elf')
            self.assertNotIn('--loader-manifest', argv)

    def test_incomplete_oracle_replay_must_cover_all_selected_cases(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'oracle'
            output.mkdir()
            for item in (root / 'acquisition.json', root / m3_ci.LINEAGE, root / 'index.json'):
                item.write_text('{}', encoding='utf-8')
            args = SimpleNamespace(target='linux-x64', oracle_receipt=root / 'acquisition.json')
            acquired = {'lock': {'path': '/producer/toolchains/node-oracle.lock.json'}}
            lineage = {'workspace': '/producer'}
            suite = m3_ci.ORACLE_SUITES[0]
            catalog = {'cases': {'required': {'applicable': ['linux-x64'], 'route': {'suite': suite}}}}
            row = {'target': args.target, 'oracle': {'errors': {}, 'replayed_suites': {}},
                   'cases': {'pass': [], 'nonpassing': {}}}
            replay = {'status': 'incomplete', 'scope': 'ci-partial', 'native': [row]}

            def write_replay(argv, _):
                selection = Path(argv[argv.index('--selection') + 1])
                schema_check = Path(argv[argv.index('--report') + 1]).with_name('schema-check.json')
                self.assertEqual(evaluate(SimpleNamespace(selection=selection, report=schema_check, path_map=[],
                                                          endurance_driver=None)), 1)
                self.assertEqual(json.loads(schema_check.read_bytes())['status'], 'incomplete')
                Path(argv[argv.index('--report') + 1]).write_text(json.dumps(replay), encoding='utf-8')
                return 1

            with patch.object(m3_ci, 'invoke', side_effect=write_replay), patch.object(m3_ci, 'catalog', return_value=catalog):
                with self.assertRaisesRegex(ValueError, 'all selected public contracts'):
                    m3_ci.verify_oracle_lane(args, output, root, lineage, acquired, root / 'index.json', {})
                row['cases']['pass'] = ['required']
                row['oracle']['replayed_suites'] = {name: {'raw': 'pass'} for name in m3_ci.ORACLE_SUITES}
                row['oracle']['replayed_suites'][suite]['unmapped-raw-case'] = 'invalid'
                second = root / 'invalid-unmapped-case'
                second.mkdir()
                with self.assertRaisesRegex(ValueError, 'every suite case'):
                    m3_ci.verify_oracle_lane(args, second, root, lineage, acquired, root / 'index.json', {})


if __name__ == '__main__':
    unittest.main()
