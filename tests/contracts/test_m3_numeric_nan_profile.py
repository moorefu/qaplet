# SPDX-License-Identifier: MIT
"""Contract tests for the sealed, non-parity NaN representation profile."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
CASE = '10-numeric-nan-profile'

sys.path.insert(0, str(ROOT / 'scripts'))

from m3_native_matrix import CI_SUPPLY, Originals, replay_public_cases
from m3_numeric_nan_profile import FIXTURE, LIMIT, MEMBER, SOURCE, TIMEOUT
from workflow_support import identity, write_json


class NaNProfileContract(unittest.TestCase):
    def test_native_catalog_selects_the_profile_only_on_the_documented_pair(self):
        with tempfile.TemporaryDirectory() as temporary:
            report = Path(temporary) / 'catalog.json'
            result = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/m3_native_matrix.py'),
                                     'catalog', '--report', str(report)], capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            catalog = json.loads(report.read_bytes())

        contract = catalog['cases'][CASE]
        self.assertIsNone(contract['route'])
        self.assertEqual(contract['native_route'], {'lane': 'numeric_nan_profile', 'targets': ['linux-x64', 'win-x64']})
        for target in catalog['native']:
            self.assertIn(CASE, target['case_ids'])
        for declarations in contract['declarations'].values():
            for name in declarations:
                self.assertEqual(catalog['declarations'][name]['status'], 'partial')

    def test_ci_runs_the_profile_only_with_the_signed_oracle_on_the_documented_pair(self):
        workflow = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())
        steps = workflow['jobs']['native']['steps']
        step_index, = (index for index, step in enumerate(steps)
                       if ' --lane numeric-nan-profile ' in step.get('run', ''))
        step = steps[step_index]
        self.assertLess(next(index for index, entry in enumerate(steps) if entry.get('id') == 'download-oracle'),
                        step_index)
        self.assertIn('--oracle-receipt out/m3-ci/oracle/acquisition.json', step['run'])
        self.assertIn('--output out/m3-ci/results/numeric-nan-profile', step['run'])
        self.assertEqual(step['if'], (
            "${{ !cancelled() && steps.download-supply.outcome == 'success' && "
            "steps.download-oracle.outcome == 'success' && (matrix.target == 'linux-x64' || "
            "matrix.target == 'win-x64') }}"
        ))


class NaNProfileReplay(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.handoff = {'schema': CI_SUPPLY, 'source': 'source', 'recipe': 'recipe', 'sdk': 'sdk'}
        lineage = self.root / 'lineage.json'
        write_json(lineage, self.handoff)
        self.lineage = identity(lineage)
        time = '2026-12-02T00:00:01+00:00'
        self.launch = {'product': ['qaplet.com', 'run', '--compat=node'], 'oracle': ['signed-node.exe']}
        self.lane = dict(self.handoff, schema='qaplet-m3-ci-lane.v1', scope='numeric-nan-profile', target='win-x64',
                         formal_m3=False, lineage=self.lineage, status='pass', evidence_directory=str(self.root),
                         workspace=str(self.root), ci=None, commands=[], host_logs={},
                         host=dict(os='Windows', cpu='x86_64', execution_arch='x86_64', execution_mode='native',
                                   kernel='10', page_size=4096),
                         loader={'status': 'not_applicable', 'route': 'Windows PE CreateProcess'},
                         product={'path': 'qaplet.com'}, cases={},
                         oracle={'probe': {'started_at': time, 'finished_at': time}})
        for pid, (side, argv) in enumerate(self.launch.items(), 1):
            here = self.root / 'cases' / side
            here.mkdir(parents=True)
            fixture = here / Path(MEMBER).name
            fixture.write_bytes((ROOT / SOURCE).read_bytes())
            capture = here.with_name(side + '-capture')
            capture.mkdir()
            raw = {}
            for stream in ('stdin', 'stdout', 'stderr'):
                path = capture / ('stdin.bin' if stream == 'stdin' else stream + '.log')
                path.write_bytes(b'')
                raw[stream] = identity(path)
            cleanup = {'complete': True, 'retained_processes_before_cleanup': 0, 'scope': 'owned non-breakaway Job',
                       'leader_pid': pid, 'created_suspended': True, 'assigned_before_resume': True,
                       'terminate_owned_job': True, 'live_job_members_before_cleanup': [], 'active_processes': 0}
            command = {'argv': [*argv, str(fixture)], 'cwd': str(here), 'pid': pid, 'exit_code': 0,
                       'started_at': time, 'finished_at': time, 'timed_out': False, 'timeout_seconds': TIMEOUT,
                       'max_output_bytes': LIMIT, 'supervisor_reason': None, 'capture': {'truncated': False},
                       'stdin': raw['stdin'], 'logs': {stream: raw[stream] for stream in ('stdout', 'stderr')},
                       'stdout_log': raw['stdout']['path'], 'stderr_log': raw['stderr']['path'],
                       'stdio': {'stdin': 'empty regular file', 'stdout': 'regular file', 'stderr': 'regular file'},
                       'parent_fstat_regular': [True, True, True], 'supervisor_cleanup': cleanup}
            self.lane['cases'][side] = dict(status='executed', pid=pid, inputs={}, files={}, fixture=identity(fixture),
                                            fixture_after=identity(fixture), command=command)

    def read_profile(self):
        receipt = self.root / 'lane.json'
        write_json(receipt, self.lane)
        row = {'cases': {'pass': [], 'not_run': [CASE], 'nonpassing': {}}}
        with (patch('m3_numeric_nan_profile.verified_supply', return_value=(self.root, None)),
              patch('m3_numeric_nan_profile.verify_oracle', return_value=self.launch['oracle']),
              patch('m3_native_matrix.verify_profile_probe')):
            replay_public_cases(Originals([]), {'numeric_nan_profile': identity(receipt)}, 'win-x64',
                                self.lineage, self.handoff, row)
        return row

    def test_verified_case_records_all_eight_expected_differences(self):
        row = self.read_profile()
        self.assertEqual(row['cases']['pass'], [CASE])
        proof = row['numeric_nan_profile']['ordinary'][CASE]
        self.assertEqual(proof['comparison_status'], 'expected_difference')
        self.assertIs(proof['parity'], False)
        self.assertEqual(len(proof['profiles']), 8)
        self.assertEqual(proof['profiles'][-1], {'method': 'DoubleBE', 'input': 'fff8000000000001',
                                                 'oracle': 'fff8000000000001', 'product': '7ff8000000000000'})

    def test_rehashed_stdout_cannot_supply_the_profile(self):
        command = self.lane['cases']['oracle']['command']
        path = Path(command['stdout_log'])
        path.write_bytes(b'substitute\n')
        command['logs']['stdout'] = identity(path)
        row = self.read_profile()
        self.assertEqual(row['cases']['pass'], [])
        self.assertIn('oracle stdout is not empty', row['numeric_nan_profile']['error'])

    def test_rehashed_fixture_cannot_supply_the_profile(self):
        oracle = self.lane['cases']['oracle']
        path = Path(oracle['fixture']['path'])
        path.write_bytes(b' ' * FIXTURE['size_bytes'])
        oracle['fixture'] = oracle['fixture_after'] = identity(path)
        row = self.read_profile()
        self.assertEqual(row['cases']['pass'], [])
        self.assertIn('fixture or companions differ', row['numeric_nan_profile']['error'])
