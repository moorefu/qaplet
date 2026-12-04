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

from evidence_m3_local_useful_cli import guard_outputs, selection, verify_file_timeout
from m3_native_matrix import Originals
from workflow_support import identity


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


    def test_physical_filesystem_root_retains_its_anchor(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary).resolve()
            manifest = directory / 'selection.json'
            targets = dict.fromkeys(('linux-x64', 'win-x64'), {'commander': {}, 'clack': {}})
            manifest.write_text(json.dumps({
                'schema_version': 1, 'targets': targets,
                'path_mappings': [{'source': '/recorded', 'root': Path(directory.anchor).as_posix()}],
            }), encoding='utf-8')
            _, _, mappings = selection(manifest)
            self.assertEqual(mappings['/recorded'], Path(directory.anchor))


class LocalUsefulCLITimeoutContract(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.cwd = Path(temporary.name).resolve() / 'product'
        self.cwd.mkdir()
        capture = self.cwd.with_name('product-capture')
        capture.mkdir()
        stdin = capture / 'stdin.bin'
        stdin.touch()
        logs = {}
        for stream in ('stdout', 'stderr'):
            path = capture / (stream + '.log')
            path.touch()
            logs[stream] = identity(path)
        self.command = {
            'cwd': str(self.cwd), 'pid': 1, 'exit_code': 1, 'timed_out': True,
            'started_at': '2026-01-01T00:00:00Z', 'finished_at': '2026-01-01T00:00:31Z',
            'timeout_seconds': 30, 'max_output_bytes': 1048576, 'stdin': identity(stdin), 'logs': logs,
            'stdout_log': logs['stdout']['path'], 'stderr_log': logs['stderr']['path'],
            'supervisor_reason': 'timeout',
            'stdio': {'stdin': 'empty regular file', 'stdout': 'regular file', 'stderr': 'regular file'},
            'parent_fstat_regular': [True, True, True],
            'capture': {'truncated': False, 'retained_budget_bytes': 1048576, 'observed_overshoot_bytes': 0,
                        'observed_temporary_bytes': {'stdout': 0, 'stderr': 0}},
            'supervisor_cleanup': {
                'scope': 'owned non-breakaway Job', 'created_suspended': True, 'assigned_before_resume': True,
                'terminate_owned_job': True, 'complete': True, 'active_processes': 0,
                'retained_processes_before_cleanup': 0,
            },
        }

    def replay(self):
        return verify_file_timeout(Originals([]), self.command, self.cwd, 'regular-files')

    def test_historical_timeout_keeps_its_cleanup_ownership_unverified(self):
        self.assertEqual(self.replay(), 'unverified')

    def test_job_cleanup_belongs_to_the_exact_timed_out_process(self):
        cleanup = self.command['supervisor_cleanup']
        cleanup.update(job_process_ids_before_cleanup=[], live_job_members_before_cleanup=[])
        for invalid in (2, None, True, 1.0):
            cleanup['leader_pid'] = invalid
            with self.subTest(leader_pid=invalid), self.assertRaisesRegex(ValueError, 'Job leader PID'):
                self.replay()
        cleanup['leader_pid'] = 1
        self.assertEqual(self.replay(), 'verified')

    def test_partial_job_membership_cannot_verify_cleanup_ownership(self):
        cleanup = self.command['supervisor_cleanup']
        membership = {'leader_pid': 1, 'job_process_ids_before_cleanup': [], 'live_job_members_before_cleanup': []}
        cleanup.update(membership)
        for field, value in membership.items():
            del cleanup[field]
            with self.subTest(missing=field), self.assertRaisesRegex(ValueError, 'Job membership evidence'):
                self.replay()
            cleanup[field] = value
        for field in membership:
            del cleanup[field]
        cleanup['retained_processes_before_cleanup'] = 1
        with self.assertRaisesRegex(ValueError, 'Job membership evidence'):
            self.replay()

    def test_job_membership_matches_retained_live_processes(self):
        cleanup = self.command['supervisor_cleanup']
        live = [{'pid': 2, 'image': None}, {'pid': 3, 'image': 'worker.exe'}]
        cleanup.update(leader_pid=1, job_process_ids_before_cleanup=[2, 3, 4],
                       live_job_members_before_cleanup=live, retained_processes_before_cleanup=2)
        self.assertEqual(self.replay(), 'verified')
        for field, invalid in (
            ('job_process_ids_before_cleanup', None),
            ('job_process_ids_before_cleanup', [True, 2, 3]),
            ('job_process_ids_before_cleanup', [2, 2, 3]),
            ('job_process_ids_before_cleanup', [2]),
            ('live_job_members_before_cleanup', None),
            ('live_job_members_before_cleanup', [{'pid': 2, 'image': None}] * 2),
            ('live_job_members_before_cleanup', [live[0], {'pid': 1, 'image': None}]),
            ('live_job_members_before_cleanup', [live[0], {'pid': 3.0, 'image': None}]),
            ('live_job_members_before_cleanup', [live[0], {'pid': 3, 'image': 5}]),
            ('live_job_members_before_cleanup', [live[0], {'pid': 3}]),
            ('retained_processes_before_cleanup', 1),
        ):
            original = cleanup[field]
            cleanup[field] = invalid
            with self.subTest(field=field, invalid=invalid), self.assertRaisesRegex(ValueError, 'Job membership evidence'):
                self.replay()
            cleanup[field] = original

    def test_denied_destination_requires_typed_regular_file_observations(self):
        for invalid in ([True, True], [True, False, True], [1, True, True], {'stdin': True}, None):
            self.command['parent_fstat_regular'] = invalid
            with self.subTest(fstat=invalid), self.assertRaisesRegex(ValueError, 'Three measured regular stdio files'):
                self.replay()

    def test_timeout_counters_must_agree_with_the_retained_empty_logs(self):
        observed = self.command['capture']['observed_temporary_bytes']
        for invalid in (17, False, 0.0, None):
            observed['stdout'] = invalid
            with self.subTest(stdout_bytes=invalid), self.assertRaisesRegex(ValueError, 'capture counters differ'):
                self.replay()
