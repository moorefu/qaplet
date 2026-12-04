# SPDX-License-Identifier: MIT
"""Contract tests for the sealed, non-parity NaN representation profile."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[2]
CASE = '10-numeric-nan-profile'

sys.path.insert(0, str(ROOT / 'scripts'))

from m3_native_matrix import CI_SUPPLY, Originals, replay_public_cases
from m3_numeric_nan_profile import CLI, FIXTURE, LIMIT, MEMBER, SOURCE, TIMEOUT
from m3_signals_cli import ORACLE_PROBE_LIMIT, ORACLE_PROBE_TIMEOUT
from workflow_support import identity, write_json


class NaNProfileContract(unittest.TestCase):
    def test_native_catalog_routes_every_target_to_the_profile(self):
        with tempfile.TemporaryDirectory() as temporary:
            report = Path(temporary) / 'catalog.json'
            result = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/m3_native_matrix.py'),
                                     'catalog', '--report', str(report)], capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            catalog = json.loads(report.read_bytes())

        contract = catalog['cases'][CASE]
        self.assertIsNone(contract['route'])
        self.assertEqual(contract['native_route']['lane'], 'numeric_nan_profile')
        self.assertEqual(set(contract['native_route']['targets']),
                         {'linux-x64', 'win-x64', 'linux-arm64', 'darwin-x64', 'darwin-arm64'})
        for target in catalog['native']:
            self.assertIn(CASE, target['case_ids'])
        for declarations in contract['declarations'].values():
            for name in declarations:
                self.assertEqual(catalog['declarations'][name]['status'], 'partial')

    def test_ci_runs_the_profile_on_every_target_with_signed_oracle(self):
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
            "steps.download-oracle.outcome == 'success' }}"
        ))


class NaNProfileReplay(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.handoff = {'schema': CI_SUPPLY, 'source': '0123456789abcdef0123456789abcdef01234567', 'recipe': 'recipe', 'sdk': 'sdk'}
        product = self.root / CLI
        product.parent.mkdir(parents=True)
        product.write_bytes(b'audited product CLI')
        self.handoff['primary_artifacts'] = [identity(product)]
        lineage = self.root / 'lineage.json'
        write_json(lineage, self.handoff)
        self.lineage = identity(lineage)
        time = '2026-12-02T00:00:01+00:00'
        self.ci = dict(commit=self.handoff['source'], run_id='101', run_attempt='1', workflow='M3',
                       runner_name='runner', runner_os='Linux', runner_arch='X64',
                       image_os='ubuntu24', image_version='1')
        self.archive = product.parent / 'qaplet-sdk.zip'
        with ZipFile(self.archive, 'w') as archive:
            archive.writestr(MEMBER, (ROOT / SOURCE).read_bytes())
        self.producer = {'ci': self.ci,
                         'sdk_recipe': {'files': [{**FIXTURE, 'path': SOURCE},
                                                  {**identity(ROOT / 'scripts/node_oracle.py'),
                                                   'path': 'scripts/node_oracle.py'}]},
                         'package': {'members': [{**FIXTURE, 'file': MEMBER}]},
                         'artifacts': [{**identity(product), 'name': 'qaplet', 'audit': {'status': 'pass'}}]}
        self.acquisition = self.root / 'signed-original' / 'acquisition.json'
        self.acquisition.parent.mkdir()
        write_json(self.acquisition, {'ci': self.ci})
        self.staged = self.root / 'oracle' / 'acquisition.json'
        self.staged.parent.mkdir()
        self.staged.write_bytes(self.acquisition.read_bytes())
        self.launch = {'product': [str(product), 'run', '--compat=node'], 'oracle': ['signed-node.exe']}
        self.lane = dict(self.handoff, schema='qaplet-m3-ci-lane.v1', scope='numeric-nan-profile', target='win-x64',
                         formal_m3=False, lineage=self.lineage, status='pass', evidence_directory=str(self.root),
                         workspace=str(self.root), ci={**self.ci, 'runner_os': 'Windows'}, commands=[], host_logs={},
                         host=dict(os='Windows', cpu='x86_64', execution_arch='x86_64', execution_mode='native',
                                   kernel='10', page_size=4096),
                         loader={'status': 'not_applicable', 'route': 'Windows PE CreateProcess'},
                         product=identity(product), cases={},
                         oracle={'acquisition': identity(self.staged)})
        self.probe = self.lane['oracle']['probe'] = {
            'started_at': time, 'finished_at': time, 'pid': 3, 'exit_code': 0,
            'product_cleanup_claimed': False,
            'timed_out': False, 'supervisor_reason': None, 'timeout_seconds': ORACLE_PROBE_TIMEOUT,
            'max_output_bytes': ORACLE_PROBE_LIMIT,
            'leader_observation': {'running_at_seconds': 0.01, 'exited_by_seconds': 0.02},
            'logs': {'stdout': {'size_bytes': 137}, 'stderr': {'size_bytes': 0}},
            'capture': {'truncated': False, 'retained_budget_bytes': ORACLE_PROBE_LIMIT,
                        'observed_temporary_bytes': {'stdout': 137, 'stderr': 0}, 'observed_overshoot_bytes': 0},
        }
        profile = self.staged.parent / 'profile'
        package = profile / 'node_modules/qaplet-oracle-profile'
        package.mkdir(parents=True)
        manifest = package / 'package.json'
        manifest.write_bytes(b'{}')
        self.lane['oracle']['profile_inputs'] = [identity(manifest)]
        raw_profile = self.staged.parent / 'profile-capture'
        raw_profile.mkdir()
        for stream, filename, data in (('stdin', 'stdin.bin', b''), ('stdout', 'stdout.log', b'x' * 137),
                                       ('stderr', 'stderr.log', b'')):
            path = raw_profile / filename
            path.write_bytes(data)
            if stream == 'stdin':
                self.probe['stdin'] = identity(path)
            else:
                self.probe['logs'][stream] = identity(path)
                self.probe[stream + '_log'] = str(path)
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
                       'max_output_bytes': LIMIT, 'supervisor_reason': None,
                       'leader_observation': {'running_at_seconds': 0.01, 'exited_by_seconds': 0.02},
                       'capture': {'truncated': False, 'retained_budget_bytes': LIMIT,
                                   'observed_temporary_bytes': {'stdout': 0, 'stderr': 0},
                                   'observed_overshoot_bytes': 0},
                       'stdin': raw['stdin'], 'logs': {stream: raw[stream] for stream in ('stdout', 'stderr')},
                       'stdout_log': raw['stdout']['path'], 'stderr_log': raw['stderr']['path'],
                       'stdio': {'stdin': 'empty regular file', 'stdout': 'regular file', 'stderr': 'regular file'},
                       'parent_fstat_regular': [True, True, True], 'supervisor_cleanup': cleanup}
            self.lane['cases'][side] = dict(status='executed', pid=pid, inputs={}, files={}, fixture=identity(fixture),
                                            fixture_after=identity(fixture), command=command)

    def read_profile(self, *, acquisition=None, verify_oracle=None):
        receipt = self.root / 'lane.json'
        write_json(receipt, self.lane)
        row = {'cases': {'pass': [], 'not_run': [CASE], 'nonpassing': {}}}
        with (patch('m3_numeric_nan_profile.checked_sdk', return_value=(self.producer, self.archive)),
              patch('m3_numeric_nan_profile.verify_oracle', return_value=self.launch['oracle'],
                    side_effect=verify_oracle)):
            replay_public_cases(Originals([]), {'numeric_nan_profile': identity(receipt)}, self.lane['target'],
                                self.lineage, self.handoff, row,
                                oracle_acquisition=acquisition or identity(self.acquisition))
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

    def test_arm64_replay_requires_the_loader_for_its_measured_page_size(self):
        self.lane.update(target='linux-arm64', ci={**self.ci, 'runner_arch': 'ARM64'})
        self.lane['host'].update(os='Linux', cpu='aarch64', execution_arch='aarch64')
        for side in self.lane['cases'].values():
            side['command']['supervisor_cleanup'] = dict(
                complete=True, retained_processes_before_cleanup=0, scope='owned POSIX process group',
                group_sigkill_sent=True, escaped_sessions_claimed=False, descendants_reaped_by_runner=False,
                live_group_members_after=0)
        bundle = self.root / 'loaders'
        bundle.mkdir()
        helpers = bundle / 'helpers.json'
        helpers.write_bytes(b'{}')
        self.lane['loader_manifest'] = identity(helpers)
        official = self.root / 'official-arm64'
        official.mkdir()
        portable = bundle / 'ape-aarch64.elf'
        locked = official / 'ape-aarch64.elf'
        for binary in (locked, portable):
            binary.write_bytes(b'loader')
        product = self.lane['cases']['product']['command']
        original_argv = product['argv']
        for size, accepted, refused in ((4096, locked, portable), (65536, portable, locked)):
            with self.subTest(page_size=size), patch('m3_native_matrix.validate_loader') as validate_loader:
                self.lane['host']['page_size'] = size
                loader = {**identity(accepted), 'os': 'Linux', 'arch': 'aarch64'}
                self.lane['loader'] = loader
                product['argv'] = [loader['path'], *original_argv]
                self.assertEqual(self.read_profile()['cases']['pass'], [CASE])
                self.assertEqual(validate_loader.call_args.args[1:], (
                    'linux-arm64', self.lane['host'], self.handoff, loader, self.lane['loader_manifest']))

                self.lane['loader'] = {**loader, **identity(refused)}
                product['argv'][0] = str(refused)
                row = self.read_profile()
                self.assertEqual(row['cases']['pass'], [])
                self.assertIn('Unexpected checkpoint original path', row['numeric_nan_profile']['error'])
                validate_loader.assert_called_once()

    def test_late_exit_poll_alone_does_not_establish_a_watchdog_overrun(self):
        command = self.lane['cases']['product']['command']
        command['leader_observation'] = {'running_at_seconds': 29, 'exited_by_seconds': 60}
        self.assertEqual(self.read_profile()['cases']['pass'], [CASE])

    def test_other_execution_run_cannot_supply_the_same_source(self):
        self.producer['ci'] = {**self.ci, 'run_id': '102'}
        row = self.read_profile()
        self.assertEqual(row['cases']['pass'], [])
        self.assertIn('workflow supply', row['numeric_nan_profile']['error'])

    def test_other_acquisition_run_cannot_supply_the_same_source(self):
        write_json(self.acquisition, {'ci': {**self.ci, 'run_id': '102'}})
        self.staged.write_bytes(self.acquisition.read_bytes())
        self.lane['oracle']['acquisition'] = identity(self.staged)
        row = self.read_profile()
        self.assertEqual(row['cases']['pass'], [])
        self.assertIn('workflow acquisition', row['numeric_nan_profile']['error'])

    def test_matrix_requires_the_independently_selected_acquisition(self):
        different = self.acquisition.with_name('different-acquisition.json')
        write_json(different, {'ci': self.ci, 'other_signed_input': True})
        row = self.read_profile(acquisition=identity(different))
        self.assertEqual(row['cases']['pass'], [])
        self.assertIn('independently selected', row['numeric_nan_profile']['error'])

    def test_missing_signed_provider_original_rejects_the_staged_copy(self):
        original = self.acquisition.with_name('SHASUMS256.txt')
        original.write_bytes(b'signed checksum bytes')
        staged = self.staged.with_name(original.name)
        staged.write_bytes(original.read_bytes())
        write_json(self.acquisition, {'ci': self.ci, 'checksums': identity(original)})
        self.staged.write_bytes(self.acquisition.read_bytes())
        self.lane['oracle']['acquisition'] = identity(self.staged)

        def verify(originals, oracle, directory, target, *, independent_acquisition=None):
            if independent_acquisition:
                originals.file(originals.read(independent_acquisition)['checksums'])
            else:
                self.assertEqual(originals.path(str(directory / original.name)).read_bytes(), b'signed checksum bytes')
            return self.launch['oracle']

        self.assertEqual(self.read_profile(verify_oracle=verify)['cases']['pass'], [CASE])
        original.unlink()
        self.assertEqual(staged.read_bytes(), b'signed checksum bytes')
        row = self.read_profile(verify_oracle=verify)
        self.assertEqual(row['cases']['pass'], [])
        self.assertIn(original.name, row['numeric_nan_profile']['error'])

    def test_native_acquisition_cannot_satisfy_the_independent_selection(self):
        row = self.read_profile(acquisition=identity(self.staged))
        self.assertEqual(row['cases']['pass'], [])
        self.assertIn('independently selected', row['numeric_nan_profile']['error'])

    def test_hardlink_cannot_satisfy_the_independent_selection(self):
        alias = self.acquisition.with_name('acquisition-alias.json')
        alias.hardlink_to(self.staged)
        row = self.read_profile(acquisition=identity(alias))
        self.assertEqual(row['cases']['pass'], [])
        self.assertIn('independently selected', row['numeric_nan_profile']['error'])

    def test_oracle_profile_probe_requires_a_positive_pid_and_fixed_budgets(self):
        for field, value in (('pid', 0), ('timeout_seconds', TIMEOUT + 1), ('max_output_bytes', LIMIT)):
            with self.subTest(field=field):
                original = self.probe[field]
                self.probe[field] = value
                row = self.read_profile()
                self.assertEqual(row['cases']['pass'], [])
                self.assertIn('probe PID or finite budget', row['numeric_nan_profile']['error'])
                self.probe[field] = original

    def test_oracle_profile_probe_requires_successful_bounded_observation(self):
        self.probe['leader_observation'] = {'running_at_seconds': 29, 'exited_by_seconds': 60}
        self.assertEqual(self.read_profile()['cases']['pass'], [CASE])
        self.probe['leader_observation']['running_at_seconds'] = 31
        row = self.read_profile()
        self.assertEqual(row['cases']['pass'], [])
        self.assertIn('profile probe ran outside the watchdog bound', row['numeric_nan_profile']['error'])

    def test_oracle_profile_probe_requires_complete_capture(self):
        self.probe['capture']['observed_overshoot_bytes'] = 1
        row = self.read_profile()
        self.assertEqual(row['cases']['pass'], [])
        self.assertIn('capture counters', row['numeric_nan_profile']['error'])

    def test_oracle_profile_rejects_byte_identical_hardlinked_originals(self):
        self.assertEqual(self.read_profile()['cases']['pass'], [CASE])
        originals = [self.probe['stdin'], *self.probe['logs'].values(), *self.lane['oracle']['profile_inputs']]
        for original in originals:
            path = Path(original['path'])
            with self.subTest(path=path.name):
                donor = self.root / ('other-run-' + path.name)
                donor.write_bytes(path.read_bytes())
                path.unlink()
                path.hardlink_to(donor)
                self.assertTrue(path.samefile(donor))
                self.assertEqual(path.stat().st_nlink, 2)
                row = self.read_profile()
                self.assertEqual(row['cases']['pass'], [])
                self.assertIn('multiple physical links', row['numeric_nan_profile']['error'])
                path.unlink()
                path.write_bytes(donor.read_bytes())
        self.assertEqual(self.read_profile()['cases']['pass'], [CASE])

    def test_nan_profile_rejects_unexpected_darwin_capture_on_windows(self):
        reference = self.probe['logs']['stderr']
        observation = {'logs': {'stdout': reference, 'stderr': reference}}
        group = {'before': observation, 'after': observation}
        for label, command in (('profile', self.probe), ('fixture', self.lane['cases']['product']['command'])):
            with self.subTest(command=label):
                cleanup = command.setdefault('supervisor_cleanup', {})
                cleanup['darwin_group'] = group
                row = self.read_profile()
                self.assertEqual(row['cases']['pass'], [])
                self.assertIn('Unexpected Darwin cleanup observations', row['numeric_nan_profile']['error'])
                del cleanup['darwin_group']

    def test_zero_pid_is_not_a_supervised_execution(self):
        observed = self.lane['cases']['oracle']
        observed['pid'] = observed['command']['pid'] = observed['command']['supervisor_cleanup']['leader_pid'] = 0
        row = self.read_profile()
        self.assertEqual(row['cases']['pass'], [])
        self.assertIn('command, exit or finite budget', row['numeric_nan_profile']['error'])

    def test_observed_leader_must_exit_within_the_watchdog(self):
        command = self.lane['cases']['product']['command']
        command['leader_observation'] = {'running_at_seconds': 31, 'exited_by_seconds': 60}
        row = self.read_profile()
        self.assertEqual(row['cases']['pass'], [])
        self.assertIn('watchdog', row['numeric_nan_profile']['error'])

    def test_completed_capture_requires_raw_counters_within_budget(self):
        capture = self.lane['cases']['product']['command']['capture']
        for overshoot in (None, LIMIT + 1):
            with self.subTest(overshoot=overshoot):
                capture['observed_overshoot_bytes'] = overshoot
                row = self.read_profile()
                self.assertEqual(row['cases']['pass'], [])
                self.assertIn('capture counters', row['numeric_nan_profile']['error'])
        del capture['observed_temporary_bytes']
        row = self.read_profile()
        self.assertEqual(row['cases']['pass'], [])

    def test_rehashed_stdout_cannot_supply_the_profile(self):
        command = self.lane['cases']['oracle']['command']
        path = Path(command['stdout_log'])
        path.write_bytes(b'substitute\n')
        command['logs']['stdout'] = identity(path)
        command['capture']['observed_temporary_bytes']['stdout'] = path.stat().st_size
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
