"""Replay original native package file executions and their Oracle source."""
from copy import deepcopy
import errno
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import m3_module_format_os as module_format
import m3_package_cache_files as package
import m3_typed_capabilities as typed
from m3_native_matrix import CI_SUPPLY, Originals, recorded_path, replay_public_cases
from node_oracle import supervised
from workflow_support import identity, write_json


class NativePackageOracleSelection(unittest.TestCase):
    def test_package_lane_binds_collectors_to_the_selected_frozen_checkout(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            frozen = root / 'frozen'
            scripts = frozen / 'scripts'
            scripts.mkdir(parents=True)
            lane_root = root / 'lane'
            lane_root.mkdir()
            provider, staged = root / 'acquisition.json', lane_root / 'acquisition.json'
            write_json(provider, {'ci': None})
            staged.write_bytes(provider.read_bytes())
            lineage = root / 'lineage.json'
            lineage.touch()
            product = lane_root / 'qaplet.com'
            product.write_bytes(b'not the audited image')
            supply = root / package.CLI
            supply.parent.mkdir(parents=True)
            supply.touch()
            handoff = {'source': 'a' * 40, 'recipe': 'recipe', 'sdk': 'sdk',
                       'primary_artifacts': [identity(supply)],
                       'supplier': {'path': str(supply.parent.parent / 'build.json')}}
            receipt = dict(handoff, schema='qaplet-m3-ci-lane.v1', scope=package.SCOPE, target='win-x64',
                           formal_m3=False, lineage=identity(lineage), ci=None,
                           consumer={'commit': handoff['source'], 'working_tree_dirty': False},
                           oracle={'acquisition': identity(staged)}, evidence_directory=str(lane_root),
                           workspace=str(root), host={}, product=identity(product))
            for key, module in (('collector', package), ('os_collector', package.m3_package_os)):
                path = lane_root / Path(module.__file__).name
                path.write_bytes(b'frozen ' + key.encode())
                (scripts / path.name).write_bytes(path.read_bytes())
                receipt[key] = identity(path)
            producer = {'ci': None, 'artifacts': [{'name': 'qaplet', 'audit': {'status': 'pass'}, **identity(supply)}],
                        'package': {'members': [{'file': 'qaplet.com', **identity(supply)}]}}

            def replay():
                package.replay(Originals([], product_checkout=frozen), receipt, identity(lineage), handoff,
                               'win-x64', acquisition=identity(provider))

            with (patch.object(package, 'checked_sdk', return_value=(producer, None)),
                  patch.object(package, 'verify_host'), patch.object(package, 'verify_staged_oracle_host')):
                with self.assertRaisesRegex(ValueError, 'Executed product differs from the audited package CLI'):
                    replay()
                collector = Path(receipt['collector']['path'])
                collector.write_bytes(Path(package.__file__).read_bytes())
                receipt['collector'] = identity(collector)
                with self.assertRaisesRegex(ValueError, 'Package file collector differs: collector'):
                    replay()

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



class NativeDarwinOracleSelection(unittest.TestCase):
    def test_native_oracle_lane_replay_requires_both_darwin_host_observations(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            provider, staged = root / 'provider.json', root / 'acquisition.json'
            write_json(provider, {'ci': None})
            staged.write_bytes(provider.read_bytes())
            acquisition = identity(provider)
            supply_file = root / 'supply.json'
            source = 'a' * 40
            handoff = {'schema': CI_SUPPLY, 'source': source, 'recipe': 'recipe', 'sdk': 'sdk'}
            write_json(supply_file, handoff)
            supply = identity(supply_file)
            lane_file = root / 'lane.json'
            typescript = {}
            for key in ('typescript_acquisition', 'typescript_archive'):
                path = root / key
                path.touch()
                typescript[key] = identity(path)
            for target, arch, page_size in (('darwin-arm64', 'aarch64', 16384), ('darwin-x64', 'x86_64', 4096)):
                facts = dict(os='Darwin', cpu=arch, execution_arch=arch, execution_mode='native',
                             kernel='24.6.0', page_size=page_size)
                startup, measured, commands, logs = {}, {}, [], {}
                for key, value in (('sysctl.proc_translated', 0), ('hw.optional.arm64', 1)):
                    intel = target == 'darwin-x64'
                    stdout = '' if intel else f'{value}\n'
                    stderr = f"sysctl: unknown oid '{key}'\n" if intel else ''
                    command = dict(argv=['/usr/sbin/sysctl', '-n', key], cwd=root.as_posix(), timed_out=False,
                                   exit_code=int(intel), timeout_seconds=30,
                                   started_at='2026-12-01T00:00:00+00:00', finished_at='2026-12-01T00:00:01+00:00')
                    for stream, raw in (('stdout', stdout), ('stderr', stderr)):
                        path = root / f'{key}.{stream}.log'
                        path.write_bytes(raw.encode())
                        ref = logs[path.name] = identity(path)
                        command[stream + '_log'] = ref['path']
                    startup[key] = dict(exit_code=int(intel), stdout=stdout, stderr=stderr)
                    measured[key] = (dict(errno=errno.ENOENT, size_bytes=None, value=None) if intel else
                                     dict(errno=0, size_bytes=4, value=value))
                    commands.append(command)
                host = dict(facts, translation=measured)
                key = 'sysctl.proc_translated'
                lanes = (('package_cache_files', package), ('module_format_os', module_format),
                         ('typed_capabilities', typed))
                for lane_key, consumer in lanes:
                    original = dict(handoff, schema='qaplet-m3-ci-lane.v1', scope=consumer.SCOPE, target=target,
                                    formal_m3=False, lineage=supply, ci=None,
                                    consumer={'commit': source, 'working_tree_dirty': False},
                                    evidence_directory=str(root), workspace=str(root), host_logs=logs, commands=commands,
                                    host=dict(facts, translation=startup),
                                    oracle={'acquisition': identity(staged), 'host': host},
                                    collector={'path': 'foreign-collector.py'}, **typescript)
                    next_check = ("'probe'" if consumer is typed else
                                  'Unexpected checkpoint original path: foreign-collector.py')
                    for name, observation, reason in (
                        ('native', host, next_check),
                        ('absent', None, 'Missing in-process Darwin Oracle host evidence'),
                        ('subprocess representation', original['host'], 'native Apple CPU and translation readback'),
                        ('foreign', dict(host, kernel='25.0.0'), 'Oracle host differs from the selected lane'),
                        ('missing probe', dict(host, translation={}), 'native Apple CPU and translation readback'),
                        ('non-integer errno', dict(host, translation={**measured, key:
                            {**measured[key], 'errno': float(measured[key]['errno'])}}),
                         'in-process and startup sysctl evidence differ' if intel else
                         'native Apple CPU and translation readback'),
                        ('non-integer startup status', host, 'in-process and startup sysctl evidence differ'),
                        ('translated', dict(host, translation={**measured, key: dict(errno=0, size_bytes=4, value=1)}),
                         'native Apple CPU and translation readback'),
                        ('inconsistent', dict(host, translation={**measured, key:
                            (dict(errno=0, size_bytes=4, value=0) if intel else
                             dict(errno=errno.ENOENT, size_bytes=None, value=None))}),
                         'in-process and startup sysctl evidence differ'),
                        ('incorrect raw claim', host, 'Checkpoint Darwin host observation differs'),
                        ('rehash translated raw', host, 'Missing native Darwin checkpoint host observation'),
                    ):
                        with self.subTest(target=target, lane=lane_key, name=name):
                            receipt = deepcopy(original)
                            receipt['oracle']['host'] = observation
                            if name == 'non-integer startup status':
                                status = receipt['host']['translation'][key]['exit_code']
                                receipt['host']['translation'][key]['exit_code'] = bool(status)
                            raw = root / (key + '.stdout.log')
                            if name in ('incorrect raw claim', 'rehash translated raw'):
                                raw.write_bytes(b'1\n')
                                receipt['host_logs'][raw.name] = identity(raw)
                            if name == 'rehash translated raw':
                                receipt['host']['translation'][key]['stdout'] = '1\n'
                            write_json(lane_file, receipt)
                            cases = [typed.CASE] if consumer is typed else list(consumer.CASES)
                            row = {'cases': {'pass': [], 'not_run': cases, 'nonpassing': {}}}
                            with patch.object(consumer, 'checked_sdk', return_value=({'ci': None}, None)):
                                replay_public_cases(Originals([]), {lane_key: identity(lane_file)}, target,
                                                    supply, handoff, row, oracle_acquisition=acquisition,
                                                    typescript_inputs=typescript)
                            raw.write_bytes(startup[key]['stdout'].encode())
                            self.assertIn(reason, row[lane_key]['error'])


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
