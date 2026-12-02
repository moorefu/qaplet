# SPDX-License-Identifier: MIT
from contextlib import ExitStack
import os
from pathlib import Path
import select
import sys
import tempfile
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

    def select(self, readers, writers, exceptions, timeout):
        if readers and timeout == 0 and not self.borrower_started:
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
        return self.os_read(fd, size)

    def write(self, fd, output):
        if output in (b'tty:borrower\n', b'CLACK-BORROWER\n'):
            self.borrower_started = True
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
        log = self.directory / 'terminal.log'
        result = node_tty_pty.run([sys.executable, '-c', 'print("tty:completed")'],
                                  log, 'host', cwd=self.directory)

        self.assertEqual(self.native.empty_reads, 1)
        self.assertEqual(result['status'], 'pass', result)
        self.assertEqual(log.read_bytes(), b'tty:completed\r\ntty:borrower\r\n')

    def test_clack_finishes_and_reuses_terminal_after_readable_eof(self):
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
        self.assertTrue(log.read_bytes().startswith(b'tty:completed\r\n'))

    def test_clack_reports_persistent_post_exit_output_as_failure(self):
        self.native.flood = True
        command = [sys.executable, '-c', 'print("Config label"); print("CLACK-CANCEL EOF")']
        result = node_clack_terminal.run(command, self.directory, 'eof')

        self.assertTrue(result['checks']['natural_reap'])
        self.assertFalse(result['checks']['borrower_usable'])
        self.assertEqual(result['status'], 'fail')
        self.assertTrue((self.directory / 'terminal.log').read_bytes().startswith(b'Config label\r\n'))
