# SPDX-License-Identifier: MIT
from contextlib import ExitStack
import errno
import os
from pathlib import Path
import select
import signal
import socket
import subprocess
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
        if readers and not isinstance(readers[0], int):
            return self.os_select(readers, writers, exceptions, timeout)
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


SESSION_PROBE = ('import os; from pathlib import Path; '
                 'terminal = os.open("/dev/tty", os.O_RDWR); '
                 'Path("session.pending").write_text("%d %d %d %d" % '
                 '(os.getpid(), os.getsid(0), os.getpgrp(), os.tcgetpgrp(terminal)), encoding="utf-8"); '
                 'os.replace("session.pending", "session.txt"); ')


@unittest.skipUnless(sys.platform in ('linux', 'darwin'), 'requires a native POSIX PTY')
class PtySessionRetirementTests(unittest.TestCase):
    def setUp(self):
        resources = ExitStack()
        self.addCleanup(resources.close)
        self.directory = Path(resources.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.session = self.directory / 'session.txt'

    def observe_readline(self):
        payload = node_tty_pty.READLINE_PAYLOAD[:-1]
        script = fr"""
import fcntl, os, select, struct, termios, tty
before = termios.tcgetattr(0)
tty.setraw(0)
os.write(1, b'tty:ready\n')
assert not select.select([0], [], [], .15)[0], 'input preceded the resize result'
dimensions = fcntl.ioctl(0, termios.TIOCGWINSZ, bytes(8))
assert struct.unpack('HHHH', dimensions)[:2] == (33, 100), dimensions
os.write(1, b'tty:resized 100x33\n')
received = bytearray()
while len(received) < {len(payload)}:
    received.extend(os.read(0, {len(payload)} - len(received)))
assert received == {payload!r}, received
assert not select.select([0], [], [], .15)[0], 'interrupt preceded the line result'
os.write(1, {node_tty_pty.READLINE_OUTPUT!r} + b'\n')
assert os.read(0, 1) == bytes([3])
os.write(1, b'readline:raw-ctrl-c\n')
termios.tcsetattr(0, termios.TCSANOW, before)
os.write(1, b'readline:restored\n')
"""
        log = self.directory / 'terminal.log'
        fixture = self.directory / 'readline.py'
        fixture.write_text(script, encoding='utf-8')
        result = node_tty_pty.run([sys.executable, str(fixture)], log, 'readline', cwd=self.directory)
        return result, log.read_bytes()

    def test_readline_waits_for_resize_and_line_before_sending_followup_input(self):
        result, display = self.observe_readline()
        self.assertEqual(result['status'], 'pass', (result, display))
        if sys.platform == 'linux':
            self.assertEqual(result['actions'][2:], [
                {'operation': 'write PTY master', 'byte': byte, 'written': 1}
                for byte in node_tty_pty.READLINE_PAYLOAD
            ])

    def test_darwin_readline_writes_escape_tokens_together_and_splits_unicode(self):
        native_write = os.write
        writes = []

        def observe_write(fd, data):
            if os.isatty(fd) and data != b'tty:borrower\n':
                writes.append(data)
            return native_write(fd, data)

        with patch.object(sys, 'platform', 'darwin'), patch.object(os, 'write', observe_write):
            result, display = self.observe_readline()

        self.assertEqual(result['status'], 'pass', (result, display))
        text = [bytes((byte,)) for byte in '\u4e2de\u0301\U0001f642'.encode()]
        self.assertEqual(writes, [*text, b'\x1b[D', b'Z', b'\x1b[200~', *text, b'\x1b[201~', b'\x1b[C', b'\r', b'\x03'])
        self.assertEqual([action['bytes'] for action in result['actions'] if 'bytes' in action],
                         ['1b5b44', '1b5b3230307e', '1b5b3230317e', '1b5b43'])

    def test_darwin_readline_records_and_stops_after_a_short_escape_write(self):
        native_write = os.write
        for accepted, expected in (
            (b'\x1b', {'operation': 'write PTY master', 'bytes': '1b', 'written': 1}),
            (b'\x1b[', {'operation': 'write PTY master', 'bytes': '1b5b', 'written': 2}),
        ):
            with self.subTest(accepted=accepted):
                writes = []

                def short_write(fd, data):
                    if os.isatty(fd) and data != b'tty:borrower\n':
                        writes.append(data)
                    return native_write(fd, accepted if data == b'\x1b[D' else data)

                with patch.object(sys, 'platform', 'darwin'), patch.object(os, 'write', short_write):
                    result, display = self.observe_readline()

                self.assertEqual(result['status'], 'fail', (result, display))
                self.assertEqual(result['error'], 'PTY master accepted a partial Readline escape token')
                self.assertEqual(result['actions'][-1], expected)
                self.assertEqual(writes[-1], b'\x1b[D')
                self.assertTrue(result['checks']['process_reaped'])

    def session_ids(self):
        return tuple(map(int, self.session.read_text(encoding='utf-8').split()))

    def assert_retired(self, *pids):
        for pid in set(pids):
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)

    def observe(self, route, *, revoke=False, hold=True):
        import termios

        get_mode = termios.tcgetattr
        after_reap = []

        def read_mode(fd):
            if self.session.exists():
                pid, sid, _, _ = self.session_ids()
                try:
                    os.kill(pid, 0)
                except ProcessLookupError:
                    try:
                        os.kill(sid, 0)
                    except ProcessLookupError:
                        holder_alive = False
                    else:
                        holder_alive = True
                    after_reap.append(holder_alive)
                    if revoke or not holder_alive:
                        raise termios.error(errno.ENOTTY, os.strerror(errno.ENOTTY))
            return get_mode(fd)

        program = (SESSION_PROBE +
                   ('assert os.read(0, 1) == b""; ' if route == 'clack' else '') +
                   'print("Config label\\nCLACK-CANCEL EOF")')
        command = [sys.executable, '-c', program]
        log = self.directory / 'terminal.log'
        with patch.object(node_tty_pty, 'PTY_SESSION_HOLDER', hold, create=True), \
                patch.object(termios, 'tcgetattr', read_mode):
            result = (node_tty_pty.run(command, log, 'host', cwd=self.directory) if route == 'tty'
                      else node_clack_terminal.run(command, self.directory, 'eof'))
        return result, log.read_bytes(), after_reap

    def test_tty_observes_modes_and_borrower_after_application_reap_with_session_alive(self):
        result, log, after_reap = self.observe('tty')
        self.assertEqual(result['status'], 'pass', result)
        self.assertEqual(after_reap, [True])
        self.assertTrue(log.endswith(b'tty:borrower\r\n'))
        pid, sid, pgid, foreground = self.session_ids()
        self.assertEqual(sid, pgid)
        self.assertEqual(sid, foreground)
        self.assertNotEqual(pid, sid)
        self.assert_retired(pid, sid)

    def test_clack_observes_the_same_pty_after_the_eof_child_is_reaped(self):
        result, log, after_reap = self.observe('clack')
        self.assertEqual(result['status'], 'pass', result)
        self.assertEqual(after_reap, [True])
        self.assertEqual(log, b'Config label\r\nCLACK-CANCEL EOF\r\nCLACK-BORROWER\r\n')
        pid, sid, pgid, foreground = self.session_ids()
        self.assertEqual(sid, pgid)
        self.assertEqual(sid, foreground)
        self.assertNotEqual(pid, sid)
        self.assert_retired(pid, sid)

    def test_revoke_after_session_leader_exit_keeps_tty_failure_and_output(self):
        result, log, after_reap = self.observe('tty', hold=False)
        self.assertEqual(result['status'], 'fail')
        self.assertIn(os.strerror(errno.ENOTTY), result['error'])
        self.assertTrue(result['checks']['process_reaped'])
        self.assertFalse(result['checks']['borrower_usable'])
        self.assertEqual(after_reap, [False])
        self.assertEqual(log, b'Config label\r\nCLACK-CANCEL EOF\r\n')

    def test_unexpected_clack_revoke_keeps_natural_exit_and_output_as_failure(self):
        result, log, after_reap = self.observe('clack', revoke=True)
        self.assertEqual(result['status'], 'fail')
        self.assertEqual(result['exit_code'], 0)
        self.assertIn(os.strerror(errno.ENOTTY), result['error'])
        self.assertTrue(result['checks']['natural_reap'])
        self.assertFalse(result['checks']['borrower_usable'])
        self.assertEqual(after_reap, [True])
        self.assertEqual(log, b'Config label\r\nCLACK-CANCEL EOF\r\n')
        pid, sid, _, _ = self.session_ids()
        self.assert_retired(pid, sid)

    def test_resize_reaches_the_actual_foreground_application(self):
        log = self.directory / 'terminal.log'
        program = (SESSION_PROBE + 'import signal, time; size = []; '
                   'signal.signal(signal.SIGWINCH, lambda *_: size.append(os.get_terminal_size(terminal))); '
                   'print("tty:ready", flush=True)\n'
                   'while not size or size[-1] != (100, 33): time.sleep(.01)\n'
                   'print("tty:resized %dx%d" % size[-1])')
        with patch.object(node_tty_pty, 'PTY_SESSION_HOLDER', True):
            result = node_tty_pty.run([sys.executable, '-c', program], log, 'resize', cwd=self.directory)

        self.assertEqual(result['status'], 'pass', result)
        self.assertIn(b'tty:resized 100x33\r\n', log.read_bytes())
        pid, sid, pgid, foreground = self.session_ids()
        self.assertEqual(sid, pgid)
        self.assertEqual(sid, foreground)
        self.assertNotEqual(pid, sid)
        self.assert_retired(pid, sid)

    def test_os_signal_and_exit_status_belong_to_the_application_pid(self):
        log = self.directory / 'terminal.log'
        program = (SESSION_PROBE + 'import signal; print("signals:ready", flush=True); signal.pause()')
        with patch.object(node_tty_pty, 'PTY_SESSION_HOLDER', True):
            result = node_tty_pty.run([sys.executable, '-c', program], log, 'signal-default', cwd=self.directory)

        self.assertEqual(result['status'], 'pass', result)
        pid, sid, _, _ = self.session_ids()
        self.assertEqual(result['actions'], [{'operation': 'kill', 'pid': pid, 'signal': 'SIGTERM', 'result': 0}])
        self.assertEqual(result['exit_code'], -signal.SIGTERM)
        self.assert_retired(pid, sid)

    def test_watchdog_kills_and_reaps_blocked_application_then_holder(self):
        log = self.directory / 'terminal.log'
        program = (SESSION_PROBE + 'import signal; print("waiting", flush=True); signal.pause()')
        with patch.object(node_tty_pty, 'PTY_SESSION_HOLDER', True), \
                patch.object(node_tty_pty, 'PTY_WATCHDOG_SECONDS', .5):
            result = node_tty_pty.run([sys.executable, '-c', program], log, 'host', cwd=self.directory)

        self.assertEqual(result['status'], 'fail')
        self.assertTrue(result['timed_out_and_killed'])
        self.assertTrue(result['checks']['process_reaped'])
        self.assertEqual(result['exit_code'], -signal.SIGKILL)
        self.assertIn(b'waiting\r\n', log.read_bytes())
        pid, sid, _, _ = self.session_ids()
        self.assert_retired(pid, sid)


    def test_holder_deadline_reports_the_direct_wait_status_and_group_action(self):
        program = (SESSION_PROBE + 'import signal; print("waiting", flush=True); signal.pause()')
        with patch.object(node_tty_pty, 'PTY_SESSION_HOLDER', True), \
                patch.object(node_tty_pty, 'PTY_REAP_SECONDS', .5):
            terminal = node_clack_terminal.PosixTerminal([sys.executable, '-c', program], self.directory, False,
                                                       budget=.5)
        try:
            node_clack_terminal.wait_for(terminal, b'waiting', time.monotonic() + 3)
            self.assertEqual(terminal.child.wait(timeout=3), -signal.SIGKILL)
        finally:
            cleanup = terminal.finish()
        pid, sid, _, _ = self.session_ids()
        self.assertTrue(cleanup['process_reaped'])
        self.assertTrue(cleanup['supervisor_killed'])
        self.assertIn('holder watchdog expired', cleanup['error'])
        self.assertEqual(cleanup['forced_group_actions'],
                         [{'operation': 'killpg', 'pgid': sid, 'signal': 'SIGKILL', 'result': 0}])
        self.assert_retired(pid, sid)

    @unittest.skipUnless(hasattr(os, 'pidfd_open'), 'requires a Linux pidfd for stable orphan observation')
    def test_watchdog_retires_same_group_descendant_ignoring_hangup(self):
        log = self.directory / 'terminal.log'
        program = (SESSION_PROBE + 'import signal, socket\n'
                   'if os.fork() == 0:\n'
                   '    signal.signal(signal.SIGHUP, signal.SIG_IGN)\n'
                   '    with socket.socket(socket.AF_UNIX) as peer:\n'
                   '        peer.connect("descendant.sock")\n'
                   '        endpoint = os.pidfd_open(os.getpid())\n'
                   '        socket.send_fds(peer, [b"ready"], [endpoint])\n'
                   '        os.close(endpoint)\n'
                   '    signal.pause()\n'
                   'signal.pause()\n')
        with socket.socket(socket.AF_UNIX) as listener:
            listener.bind(str(self.directory / 'descendant.sock'))
            listener.listen()
            listener.settimeout(3)
            with patch.object(node_tty_pty, 'PTY_SESSION_HOLDER', True), \
                    patch.object(node_tty_pty, 'PTY_WATCHDOG_SECONDS', .75):
                result = node_tty_pty.run([sys.executable, '-c', program], log, 'host', cwd=self.directory)
            peer, _ = listener.accept()
            with peer:
                peer.settimeout(3)
                ready, endpoints, _, _ = socket.recv_fds(peer, 5, 1)
            with ExitStack() as resources:
                for endpoint in endpoints:
                    resources.callback(os.close, endpoint)
                self.assertEqual(ready, b'ready')
                endpoint, = endpoints
                try:
                    self.assertTrue(select.select([endpoint], [], [], 2)[0], 'same-group descendant survived watchdog')
                finally:
                    if not select.select([endpoint], [], [], 0)[0]:
                        signal.pidfd_send_signal(endpoint, signal.SIGKILL)

        pid, sid, _, _ = self.session_ids()
        self.assertTrue(result['checks']['process_reaped'])
        self.assertEqual(result['exit_code'], -signal.SIGKILL)
        self.assertEqual(result['forced_group_actions'],
                         [{'operation': 'killpg', 'pgid': sid, 'signal': 'SIGKILL', 'result': 0}])
        self.assert_retired(pid, sid)

    def test_closing_the_observer_endpoint_reaps_a_still_blocked_application(self):
        import pty

        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        program = SESSION_PROBE + 'import signal; signal.pause()'
        with patch.object(node_tty_pty, 'PTY_SESSION_HOLDER', True):
            child = node_tty_pty.launch_pty([sys.executable, '-c', program], cwd=self.directory,
                                           slave=slave, env=os.environ, budget=5)
        try:
            deadline = time.monotonic() + 3
            while not self.session.exists() and time.monotonic() < deadline:
                time.sleep(.01)
            pid, sid, _, _ = self.session_ids()
            self.assertEqual(child.pid, pid)
            self.assertIsNone(child.poll())
        finally:
            child.close()
        self.assertEqual(child.returncode, -signal.SIGKILL)
        self.assertEqual(child.forced_group_actions,
                         [{'operation': 'killpg', 'pgid': sid, 'signal': 'SIGKILL', 'result': 0}])
        self.assert_retired(pid, sid)

    @unittest.skipUnless(hasattr(os, 'pidfd_open'), 'requires a Linux pidfd for stable orphan observation')
    def test_killed_holder_retires_application_that_ignores_hangup(self):
        program = (SESSION_PROBE + 'import signal; signal.signal(signal.SIGHUP, signal.SIG_IGN); '
                   'print("holding", flush=True); signal.pause()')
        with patch.object(node_tty_pty, 'PTY_SESSION_HOLDER', True):
            terminal = node_clack_terminal.PosixTerminal([sys.executable, '-c', program], self.directory, False)
        node_clack_terminal.wait_for(terminal, b'holding', time.monotonic() + 3)
        pid, sid, _, _ = self.session_ids()
        with ExitStack() as resources:
            app = os.pidfd_open(pid)
            resources.callback(os.close, app)

            def retire_if_alive():
                if not select.select([app], [], [], 0)[0]:
                    signal.pidfd_send_signal(app, signal.SIGKILL)

            resources.callback(retire_if_alive)
            os.kill(sid, signal.SIGKILL)
            cleanup = terminal.finish()
            self.assertTrue(select.select([app], [], [], 2)[0], 'application survived the holder')
            self.assertIn('holder', cleanup['error'])
            self.assertIsNone(terminal.child.returncode)
            self.assertFalse(cleanup['process_reaped'])
            self.assertTrue(cleanup['supervisor_killed'])
            self.assertEqual(cleanup['forced_group_actions'],
                             [{'operation': 'killpg', 'pgid': sid, 'signal': 'SIGKILL', 'result': 0}])
            self.assert_retired(sid)


    @unittest.skipUnless(hasattr(os, 'pidfd_open'), 'requires Linux pidfds for stable process observation')
    def test_observer_process_death_closes_the_channel_and_retires_the_blocked_application(self):
        program = (SESSION_PROBE + 'import signal; signal.signal(signal.SIGHUP, signal.SIG_IGN); '
                   'signal.pause()')
        observer = (
            'import os, pty, sys, time; from pathlib import Path; import node_tty_pty; '
            'node_tty_pty.PTY_SESSION_HOLDER = True; master, slave = pty.openpty(); '
            'child = node_tty_pty.launch_pty([sys.executable, "-c", sys.argv[1]], cwd=Path.cwd(), '
            'slave=slave, budget=15, env=os.environ); print(child.pid, flush=True); time.sleep(20)'
        )
        with subprocess.Popen([sys.executable, '-B', '-c', observer, program], cwd=self.directory,
                              env={**os.environ, 'PYTHONPATH': str(Path(node_tty_pty.__file__).resolve().parent)},
                              stdout=subprocess.PIPE) as process, ExitStack() as resources:
            resources.callback(lambda: process.kill() if process.returncode is None else None)
            self.assertTrue(select.select([process.stdout], [], [], 3)[0], 'observer did not launch')
            launched = int(process.stdout.readline())
            deadline = time.monotonic() + 3
            while not self.session.is_file() and time.monotonic() < deadline:
                time.sleep(.01)
            pid, sid, _, _ = self.session_ids()
            self.assertEqual(launched, pid)
            app, holder = os.pidfd_open(pid), os.pidfd_open(sid)
            resources.callback(os.close, app)
            resources.callback(os.close, holder)
            process.kill()
            self.assertEqual(process.wait(timeout=3), -signal.SIGKILL)
            self.assertTrue(select.select([app], [], [], 3)[0], 'application did not retire')
            self.assertTrue(select.select([holder], [], [], 3)[0], 'holder did not retire')

    def test_terminal_interrupt_reaches_application_while_holder_keeps_the_terminal(self):
        program = ('import signal; print("holding", flush=True); signal.pause()')
        with patch.object(node_tty_pty, 'PTY_SESSION_HOLDER', True):
            terminal = node_clack_terminal.PosixTerminal([sys.executable, '-c', program], self.directory, False)
        try:
            node_clack_terminal.wait_for(terminal, b'holding', time.monotonic() + 3)
            terminal.send('\x03')
            self.assertEqual(terminal.child.wait(timeout=3), -signal.SIGINT)
        finally:
            cleanup = terminal.finish()
        self.assertTrue(cleanup['borrower_usable'], cleanup)
        self.assertNotIn('error', cleanup)

    def test_signaling_a_reaped_application_gets_no_delivery_acknowledgment(self):
        import pty

        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        with patch.object(node_tty_pty, 'PTY_SESSION_HOLDER', True):
            child = node_tty_pty.launch_pty([sys.executable, '-c', 'raise SystemExit(17)'], cwd=self.directory,
                                           slave=slave, env=os.environ, budget=5)
        try:
            self.assertEqual(child.wait(timeout=3), 17)
            with patch.object(os, 'kill', side_effect=AssertionError('observer signaled the cached application PID')):
                with self.assertRaises(ProcessLookupError):
                    child.send_signal(signal.SIGTERM)
        finally:
            child.close()

    def assert_startup_failure(self, stage, marker):
        for route in ('tty', 'clack'):
            with self.subTest(route=route):
                directory = self.directory / route
                directory.mkdir()
                log = directory / 'terminal.log'
                command = [str(directory / 'missing-application')]
                with patch.object(node_tty_pty, 'PTY_SESSION_HOLDER', True):
                    result = (node_tty_pty.run(command, log, 'host', cwd=directory) if route == 'tty'
                              else node_clack_terminal.run(command, directory, 'host-stop'))
                self.assertEqual(result['status'], 'fail', result)
                self.assertIn(stage, result['error'])
                self.assertIsNone(result['exit_code'])
                self.assertEqual(result['argv'][:1], command)
                self.assertIn(marker, log.read_bytes())
                self.assertEqual(result['transcript']['size_bytes'], log.stat().st_size)
                self.assertFalse(result['checks']['borrower_usable'])
                if route == 'tty':
                    self.assertFalse(result['checks']['process_reaped'])
                    self.assertFalse(result['timed_out_and_killed'])
                else:
                    self.assertFalse(result['checks']['natural_reap'])
                    self.assertFalse(result['cleanup']['supervisor_killed'])

    def test_exec_failure_keeps_its_pty_diagnostic_and_failed_report(self):
        self.assert_startup_failure('exec application', b'missing-application')

    def test_controlling_terminal_setup_failure_keeps_its_pty_diagnostic_and_failed_report(self):
        import pty

        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        # A different live session owns this same slave. TIOCSCTTY must refuse it.
        program = ('import fcntl, signal, termios; fcntl.ioctl(0, termios.TIOCSCTTY, 0); '
                   'print("ready", flush=True); signal.pause()')
        with subprocess.Popen([sys.executable, '-c', program], stdin=slave, stdout=subprocess.PIPE,
                              start_new_session=True) as owner:
            try:
                self.assertTrue(select.select([owner.stdout], [], [], 3)[0], 'terminal owner did not launch')
                self.assertEqual(owner.stdout.readline(), b'ready\n')
                with patch.object(pty, 'openpty', side_effect=lambda: (os.dup(master), os.dup(slave))):
                    self.assert_startup_failure('acquire controlling terminal', b'controlling terminal: [Errno')
            finally:
                owner.kill()
