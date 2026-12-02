# SPDX-License-Identifier: MIT
from contextlib import ExitStack
import os
from pathlib import Path
import select
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import node_clack_terminal
import node_tty_pty


class ReadyMaster:
    """Model a PTY master that stays readable during the final drain."""

    def __init__(self):
        self.os_read = os.read
        self.os_write = os.write
        self.os_select = select.select
        self.draining = False
        self.borrower_started = False
        self.empty_reads = 0
        self.flood = False
        self.flood_bytes = 0
        self.short_borrower_reads = False
        self.backpressure = 0
        self.write_attempts = 0
        self.input_writes = []

    def select(self, readers, writers, exceptions, timeout):
        if readers and not writers and timeout == 0 and not self.borrower_started:
            self.draining = True
        if readers and self.draining and not self.borrower_started:
            return readers, [], []
        return self.os_select(readers, writers, exceptions, timeout)

    def read(self, fd, size):
        if self.draining and not self.borrower_started and os.isatty(fd):
            if self.flood:
                self.flood_bytes += size
                if self.flood_bytes > 2 * 65536:
                    raise AssertionError('Drained more than two terminal capture budgets')
                return b'x' * size
            self.empty_reads += 1
            if self.empty_reads > 1:
                raise AssertionError('Read the terminal again after its readable EOF')
            return b''
        if self.short_borrower_reads and self.borrower_started and os.isatty(fd):
            size = min(size, 2)
        return self.os_read(fd, size)

    def write(self, fd, output):
        if output in (b'tty:borrower\n', b'CLACK-BORROWER\n'):
            self.borrower_started = True
        elif os.isatty(fd):
            self.input_writes.append(output)
        if output == b'\x03':
            self.write_attempts += 1
            if self.backpressure:
                self.backpressure -= 1
                raise BlockingIOError('injected PTY input backpressure')
        return self.os_write(fd, output)


@unittest.skipUnless(sys.platform in ('linux', 'darwin'), 'requires a native POSIX PTY')
class PosixPtySupervisionTests(unittest.TestCase):
    def setUp(self):
        native = ReadyMaster()
        self.native = native
        resources = ExitStack()
        self.addCleanup(resources.close)
        resources.enter_context(patch.object(select, 'select', native.select))
        resources.enter_context(patch.object(os, 'read', native.read))
        resources.enter_context(patch.object(os, 'write', native.write))
        self.directory = Path(resources.enter_context(tempfile.TemporaryDirectory())).resolve()

    def test_tty_finishes_and_reuses_terminal_after_readable_eof(self):
        self.native.short_borrower_reads = True
        log = self.directory / 'terminal.log'
        result = node_tty_pty.run([sys.executable, '-c', 'print("tty:completed")'],
                                  log, 'host', cwd=self.directory)

        self.assertEqual(self.native.empty_reads, 1)
        self.assertEqual(result['status'], 'pass', result)
        self.assertEqual(log.read_bytes(), b'tty:completed\r\ntty:borrower\r\n')

    def test_clack_finishes_and_reuses_terminal_after_readable_eof(self):
        self.native.short_borrower_reads = True
        command = [sys.executable, '-c', 'print("Config label"); print("CLACK-CANCEL EOF")']
        result = node_clack_terminal.run(command, self.directory, 'eof')

        self.assertEqual(self.native.empty_reads, 1)
        self.assertEqual(result['status'], 'pass', result)
        self.assertEqual((self.directory / 'terminal.log').read_bytes(),
                         b'Config label\r\nCLACK-CANCEL EOF\r\nCLACK-BORROWER\r\n')

    def test_tty_reports_persistent_post_exit_output_as_failure(self):
        self.native.flood = True
        log = self.directory / 'terminal.log'
        result = node_tty_pty.run([sys.executable, '-c', 'print("tty:completed")'],
                                  log, 'host', cwd=self.directory)

        self.assertTrue(result['checks']['process_reaped'])
        self.assertFalse(result['checks']['borrower_usable'])
        self.assertEqual(result['status'], 'fail')
        self.assertEqual(self.native.flood_bytes, 65536)
        self.assertTrue(log.read_bytes().startswith(b'tty:completed\r\n'))

    def test_clack_reports_persistent_post_exit_output_as_failure(self):
        self.native.flood = True
        command = [sys.executable, '-c', 'print("Config label"); print("CLACK-CANCEL EOF")']
        result = node_clack_terminal.run(command, self.directory, 'eof')

        self.assertTrue(result['checks']['natural_reap'])
        self.assertFalse(result['checks']['borrower_usable'])
        self.assertEqual(result['status'], 'fail')
        self.assertEqual(self.native.flood_bytes, 65536)
        self.assertTrue((self.directory / 'terminal.log').read_bytes().startswith(b'Config label\r\n'))


    def raw_pty(self):
        log = self.directory / 'terminal.log'
        command = [sys.executable, '-c',
                   'import os, termios, tty; before = termios.tcgetattr(0); tty.setraw(0); '
                   'os.write(1, b"tty:ready\\n"); value = os.read(0, 1); '
                   'termios.tcsetattr(0, termios.TCSANOW, before); '
                   'print("tty:received" if value == bytes([3]) else "invalid input")']
        return node_tty_pty.run(command, log, 'raw', cwd=self.directory), log

    def test_tty_retries_backpressured_raw_input_under_the_watchdog(self):
        self.native.backpressure = 1
        result, log = self.raw_pty()

        self.assertEqual(result['status'], 'pass', result)
        self.assertEqual(self.native.write_attempts, 2)
        self.assertEqual(result['actions'], [{'operation': 'write PTY master', 'byte': 3, 'written': 1}])
        self.assertEqual(log.read_bytes(), b'tty:ready\ntty:received\r\ntty:borrower\r\n')

    def test_tty_keeps_partial_transcript_when_raw_input_cannot_be_written(self):
        self.native.backpressure = 10**9
        with patch.object(node_tty_pty, 'PTY_WATCHDOG_SECONDS', .5):
            result, log = self.raw_pty()

        self.assertEqual(result['status'], 'fail')
        self.assertIn('PTY input deadline expired', result['error'])
        self.assertTrue(result['checks']['process_reaped'])
        self.assertEqual(result['actions'], [])
        self.assertTrue(log.read_bytes().startswith(b'tty:ready\n'))


    def test_clack_sends_each_paste_marker_and_unicode_code_point_together(self):
        chunks = ('\x1b[200~', '中', 'e', '\u0301', '🙂', '\x1b[201~')
        encoded = [chunk.encode() for chunk in chunks]
        payload = b''.join(encoded)
        child = ('import os, termios, tty; before = termios.tcgetattr(0); tty.setraw(0); '
                 'os.write(1, b"ready"); data = bytearray(); '
                 f'\nwhile len(data) < {len(payload)}: data.extend(os.read(0, {len(payload)}))'
                 '\ntermios.tcsetattr(0, termios.TCSANOW, before); print(data.hex())')
        terminal = node_clack_terminal.PosixTerminal([sys.executable, '-c', child], self.directory, False)
        try:
            deadline = time.monotonic() + 3
            node_clack_terminal.wait_for(terminal, b'ready', deadline)
            for chunk in chunks:
                terminal.send(chunk)
            node_clack_terminal.wait_for(terminal, payload.hex().encode(), deadline)
            self.assertEqual(self.native.input_writes, encoded)
            self.assertEqual([action['byte'] for action in terminal.actions if action['operation'] == 'write PTY'],
                             list(payload))
        finally:
            terminal.finish()
