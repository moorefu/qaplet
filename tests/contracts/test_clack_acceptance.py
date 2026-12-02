# SPDX-License-Identifier: MIT
"""Read native PTY observations through Clack case replay."""

import errno
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from clack_acceptance import replay_case
from m3_native_matrix import Originals
from workflow_support import identity


class ClackPTYReplayContract(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name).resolve()
        self.host = dict(os='Linux', cpu='x86_64', execution_arch='x86_64', kernel='Linux',
                         page_size=4096, execution_mode='native', measurement='test')
        self.launch = ['node', 'cli.mjs']
        self.checks = dict.fromkeys(('exit_status', 'prompt_observed', 'config_absent', 'cancellation',
                                     'staged_file_absent', 'terminal_restored', 'borrower_usable', 'natural_reap'), True)
        mode = [1280, 5, 191, 35387, 15, 15, [0] * 32]
        self.result = {
            'argv': [*self.launch, str(self.path / 'config.json')],
            'status': 'pass', 'case': 'eof', 'error': None, 'host': self.host, 'exit_code': 0,
            'actions': [{'operation': 'TIOCSWINSZ', 'columns': 80, 'rows': 24},
                        {'operation': 'stdin redirected to zero-byte file'}],
            'cleanup': {'modes_before_raw_after': [mode, None, mode], 'flags_before_after': [2, 2],
                        'terminal_restored': True, 'borrower_usable': True, 'supervisor_killed': False,
                        'process_reaped': True, 'forced_group_actions': []},
            'transcript': self.raw_file('terminal.log', b'Config label CLACK-CANCEL EOF CLACK-BORROWER'),
            'config': None, 'checks': self.checks,
        }
        self.raw_file('empty-input')
        self.observation = {'status': 'pass', 'runner_exit': 0, 'exit_code': 0, 'checks': self.checks,
                            'runner_stdout': self.raw_file('runner-stdout.bin'),
                            'runner_stderr': self.raw_file('runner-stderr.bin')}

    def raw_file(self, name, data=b''):
        path = self.path / name
        path.write_bytes(data)
        return identity(path)

    def replay(self, *, report_bytes=None, **kwargs):
        if report_bytes is None:
            report_bytes = json.dumps(self.result).encode()
        self.observation['report'] = self.raw_file('report.json', report_bytes)
        return replay_case(Originals([]), self.observation, self.path, self.path, 'eof', self.launch,
                           self.host, 'linux-x64', [], **kwargs)

    def test_natural_pty_reap_requires_explicit_raw_reap(self):
        cleanup = self.result['cleanup']
        self.assertEqual(self.replay(), self.checks)
        for reaped in (False, None, 1, 1.0):
            cleanup['process_reaped'] = reaped
            with self.subTest(process_reaped=reaped), self.assertRaisesRegex(ValueError, 'PTY child reap'):
                self.replay()
        del cleanup['process_reaped']
        with self.assertRaisesRegex(ValueError, 'PTY child reap'):
            self.replay()

    def test_cleanup_error_contradicts_natural_reap(self):
        cleanup = self.result['cleanup']
        for legacy in (False, True):
            if legacy:
                del cleanup['process_reaped'], cleanup['forced_group_actions']
            self.assertEqual(self.replay(legacy_posix_cleanup=legacy), self.checks)
            cleanup['error'] = 'PTY retirement failed'
            with self.subTest(legacy=legacy), self.assertRaisesRegex(ValueError, 'PTY cleanup error'):
                self.replay(legacy_posix_cleanup=legacy)
            del cleanup['error']

    def test_successful_forced_group_signal_contradicts_natural_reap(self):
        cleanup = self.result['cleanup']
        action = {'operation': 'killpg', 'pgid': 42, 'signal': 'SIGKILL', 'result': errno.ESRCH}
        cleanup['forced_group_actions'] = [action]
        self.assertEqual(self.replay(), self.checks)
        for result in (0, False, None):
            action['result'] = result
            with self.subTest(result=result), self.assertRaisesRegex(ValueError, 'PTY forced group'):
                self.replay()

    def test_rehashed_report_cannot_hide_a_conflicting_process_reap(self):
        report = json.dumps(self.result).encode()
        conflicting = report.replace(b'"process_reaped": true', b'"process_reaped": false, "process_reaped": true')
        with self.assertRaisesRegex(ValueError, 'Duplicate JSON key: process_reaped'):
            self.replay(report_bytes=conflicting)
