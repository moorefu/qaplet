"""Reject malformed or contradictory terminal quota readbacks."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from node_tty_evidence import native_handle_limit_proven
import node_tty_console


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
