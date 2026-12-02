"""Replay original native package file executions and their Oracle source."""
from copy import deepcopy
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import m3_package_cache_files as package
from m3_native_matrix import CI_SUPPLY, Originals, recorded_path, replay_public_cases
from node_oracle import supervised
from workflow_support import identity, write_json


class NativePackageOracleSelection(unittest.TestCase):
    def test_matrix_binds_the_selected_original_to_the_supply_and_execution(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            staged = root / 'oracle/acquisition.json'
            staged.parent.mkdir()
            selected = root / 'acquisition.json'
            same_leaf = root / 'alias.json'
            staged.touch()
            same_leaf.hardlink_to(staged)
            lane_file = root / 'lane.json'
            supply_file = root / 'lineage.json'
            source = 'a' * 40
            handoff = {'schema': CI_SUPPLY, 'source': source, 'recipe': 'recipe', 'sdk': 'sdk'}
            write_json(supply_file, handoff)
            supply_ref = identity(supply_file)
            ci = dict(commit=source, workflow='M3', run_id='1', run_attempt='1', runner_name='runner',
                      runner_os='Linux', runner_arch='X64', image_os='ubuntu24', image_version='1')
            for name, local, changes, selection, failure in (
                ('ci', False, {}, selected, None),
                ('local', True, {}, selected, None),
                ('missing', False, {}, None, 'independently selected'),
                ('staged', False, {}, staged, 'independently selected'),
                ('hardlink', False, {}, same_leaf, 'independently selected'),
                ('different bytes', False, {}, selected, 'independently selected'),
                ('different run', False, {'run_id': '2'}, selected, 'different workflow acquisition'),
                ('different workflow', False, {'workflow': 'other'}, selected, 'different workflow acquisition'),
                ('different commit', False, {'commit': 'b' * 40}, selected, 'CI consumer commit differs'),
                ('bad CI shape', False, {'image_os': None}, selected, 'requires complete'),
                ('unmatched local', True, {'run_id': '1'}, selected, 'requires complete'),
            ):
                with self.subTest(name=name):
                    write_json(selected, {'ci': ({**ci, **changes} if not local or changes else None)})
                    staged.write_bytes(selected.read_bytes())
                    if name == 'different bytes':
                        write_json(selected, {'ci': ci, 'different': True})
                    receipt = dict(handoff, schema='qaplet-m3-ci-lane.v1', scope=package.SCOPE,
                                   target='win-x64', formal_m3=False, lineage=supply_ref, ci=None if local else ci,
                                   consumer={'commit': source, 'working_tree_dirty': False},
                                   oracle={'acquisition': identity(staged)}, evidence_directory=str(root),
                                   workspace=str(root))
                    write_json(lane_file, receipt)
                    row = {'cases': {'pass': [], 'not_run': list(package.CASES), 'nonpassing': {}}}
                    with (patch.object(package, 'checked_sdk', return_value=({'ci': receipt['ci']}, None)),
                          patch.object(package, 'verify_host', side_effect=ValueError('reached host replay'))):
                        replay_public_cases(Originals([]), {'package_cache_files': identity(lane_file)}, 'win-x64',
                                            supply_ref, handoff, row,
                                            oracle_acquisition=identity(selection) if selection else None)
                    self.assertIn(failure or 'reached host replay', row['package_cache_files']['error'])


class NativePackageCommandCapture(unittest.TestCase):
    def test_capture_matches_raw_streams_and_observed_deadline(self):
        target = 'win-x64' if os.name == 'nt' else 'darwin-x64' if sys.platform == 'darwin' else 'linux-x64'
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            for case in package.CASES:
                cwd = root / case / 'product'
                cwd.mkdir(parents=True)
                argv = [sys.executable, '-c', 'print("raw output")']
                original = supervised(argv, cwd, package.TIMEOUT, os.environ.copy(), package.LIMIT, 'regular-files')
                observations = (
                    ('honest', {}, (b'raw output\r\n' if os.name == 'nt' else b'raw output\n', b'')),
                    ('late exit sample', {'leader_observation': {'running_at_seconds': 29, 'exited_by_seconds': 35}},
                     (b'raw output\r\n' if os.name == 'nt' else b'raw output\n', b'')),
                    ('live after deadline', {'leader_observation': {'running_at_seconds': 35, 'exited_by_seconds': 36}},
                     'outside the fixed watchdog bound'),
                    ('zero PID', {'pid': 0}, 'did not exit successfully'),
                    ('positive overshoot', {'capture': {**original['capture'], 'observed_overshoot_bytes': 1}},
                     'capture counters'),
                    ('wrong stream count', {'capture': {**original['capture'],
                                                       'observed_temporary_bytes': {'stdout': 0, 'stderr': 0}}},
                     'capture counters'),
                )
                for name, changes, expected in observations:
                    with self.subTest(case=case, name=name):
                        command = deepcopy(original)
                        command.update(changes)
                        args = (Originals([]), command, recorded_path(root), recorded_path(cwd), target, argv, set())
                        if isinstance(expected, str):
                            with self.assertRaisesRegex(ValueError, expected):
                                package.replay_command(*args)
                        else:
                            self.assertEqual(package.replay_command(*args), expected)


if __name__ == '__main__':
    unittest.main()
