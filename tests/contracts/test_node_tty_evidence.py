"""Reject malformed or contradictory terminal quota readbacks."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import m3_tty
import node_tty_console
from m3_checkpoint_c import record_path
from m3_native_matrix import Originals
from node_tty_evidence import native_handle_limit_proven
from workflow_support import identity


class NativeHandleLimit(unittest.TestCase):
    def valid(self, windows):
        readback = ({'console': [503, 7, 7], 'codepages': [437, 1252]} if windows else
                    {'flags': [2, 2, 2], 'termios': [1280, 5, 191, 35387, 15, 15, 0]})
        return {'native_handle_limit': 5 if windows else 4, 'retry_handles': 6 if windows else 5,
                'registration_limit': 16, 'retry_registrations': 4, 'refusal': 24, 'rollback': 1,
                **{stage: copy.deepcopy(readback) for stage in ('before', 'after_refusal', 'after_retry')}}

    def test_accepts_matching_native_readback_for_each_host(self):
        for windows in (False, True):
            with self.subTest(windows=windows):
                self.assertTrue(native_handle_limit_proven(self.valid(windows), windows=windows))

    def test_rejects_missing_and_contradictory_evidence(self):
        self.assertFalse(native_handle_limit_proven({}, windows=False))
        for fields in ({'retry_handles': 4}, {'registration_limit': 4}, {'retry_registrations': 0},
                       {'refusal': 30}, {'rollback': True}, {'after_retry': {'flags': [0, 0, 0]}}):
            with self.subTest(fields=fields):
                self.assertFalse(native_handle_limit_proven(self.valid(False) | fields, windows=False))
        changed = self.valid(True)
        changed['after_refusal']['codepages'][1] = 65001
        self.assertFalse(native_handle_limit_proven(changed, windows=True))

    def test_linux_native_replay_requires_full_handle_rollback_snapshots(self):
        host = dict(os='Linux', cpu='x86_64', execution_arch='x86_64', execution_mode='native',
                    kernel='test', page_size=4096)
        terminal = [1280, 5, 191, 35387, 15, 15, [0] * 32]
        routes = {'natural': (0, 6), 'exception': (7, 2), 'exit': (0, 5), 'stop': (23, 3),
                  'failed': (18, 4), 'close': (0, 1), 'stream-close': (0, 6), 'limits': (0, 6)}
        modes = dict(flags=[2, 2, 2], termios=[0] * 26)
        active = dict(flags=[2, 2, 2], termios=[1] * 26)
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary).resolve()
            paths = {name: directory / name for name in (m3_tty.PTY_LOG, m3_tty.MODE_LOG, m3_tty.HANDLE_LOG)}
            paths[m3_tty.PTY_LOG].write_bytes((''.join(f'tty:sdk:restored {name} code={code} reason={reason}\n'
                                                       for name, (code, reason) in routes.items())
                                               + 'tty:borrower\n').encode())
            paths[m3_tty.MODE_LOG].write_bytes(''.join(
                json.dumps(dict(route=route, before=modes, raw=active, after=modes)) + '\n'
                for route in routes).encode())
            command = dict(argv=['host.com'], cwd=str(directory), case='host', host=host, inputs=[], actions=[],
                           started_at='2026-12-01T00:00:00+00:00', finished_at='2026-12-01T00:00:01+00:00',
                           terminal_mode_before_raw_after=[terminal, None, terminal], flags_before_after=[2, 2],
                           checks={'process_reaped': True, 'flags_restored': True}, exit_hook=None, busy_gate=None, exit_code=0,
                           timed_out_and_killed=False, profile={'term': 'xterm-256color', 'columns': 80, 'rows': 24})

            def replay(snapshots):
                paths[m3_tty.HANDLE_LOG].write_bytes(json.dumps(snapshots).encode())
                raw = {name: identity(path) for name, path in paths.items()}
                m3_tty.verify_terminal(Originals([]), command, m3_tty.HOST_CASE, 'product', 'linux-x64', host,
                                       record_path(str(directory)), command['argv'], raw, paths, None)

            complete, truncated = self.valid(False), self.valid(False)
            for stage in ('before', 'after_refusal', 'after_retry'):
                complete[stage]['termios'].extend([0] * 19)
            replay(complete)
            with self.assertRaisesRegex(ValueError, 'Native SDK handle limit rejection'):
                replay(truncated)


class NativeConsoleGate(unittest.TestCase):
    def test_requires_producer_to_declare_handle_readback(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            producer = directory / 'producer.json'
            producer.write_text(json.dumps({'status': 'pass', 'scope': 'node-tty-consume',
                                            'artifacts': [{}], 'terminal_consumer': {'fixture': {}}}),
                                encoding='utf-8')
            command = ['node_tty_console.py', '--case', 'host', '--report', str(directory / 'report.json'),
                       '--producer', str(producer), '--', 'host.com', 'fixture.mjs']
            with patch.object(sys, 'argv', command), patch.object(node_tty_console, 'conpty') as launch:
                with self.assertRaisesRegex(ValueError, 'must declare the native handle limit readback'):
                    node_tty_console.main()
                launch.assert_not_called()

    def test_otherwise_successful_host_requires_actual_handle_readback(self):
        def launch(command, directory, timeout, *, node_input):
            routes = ('natural', 'exception', 'exit', 'stop', 'failed', 'close', 'stream-close', 'limits',
                      'console-records', 'console-resize')
            rows = [dict(route=route, before=[503, 7, 7], raw=[504, 7, 7], after=[503, 7, 7]) for route in routes]
            (directory / 'tty-sdk-modes.ndjson').write_text(''.join(json.dumps(row) + '\n' for row in rows),
                                                            encoding='utf-8')
            return (dict(error=None, timed_out=False, exit_code=0, cleanup={'process_reaped': True}),
                    'tty:sdk:restored\ntty:text=中e\u0301🙂\ntty:resized 100x33\n'.encode())

        with tempfile.TemporaryDirectory() as temporary:
            report = Path(temporary) / 'report.json'
            command = ['node_tty_console.py', '--case', 'host', '--report', str(report), '--', 'host.com']
            with patch.object(sys, 'argv', command), patch.object(node_tty_console, 'conpty', launch):
                self.assertTrue(node_tty_console.main())
            self.assertEqual(json.loads(report.read_text(encoding='utf-8'))['status'], 'fail')


if __name__ == '__main__':
    unittest.main()
