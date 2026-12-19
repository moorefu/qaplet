# SPDX-License-Identifier: MIT
"""Local process-tree contracts for the network consumer."""
import os
from pathlib import Path
import socket
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from network_process import capture


# Publishing the port proves the worker ran. Rebinding immediately after the
# watchdog returns checks shutdown even if a reader simply abandoned the pipe.
WORKER = """
import os, socket, time
from pathlib import Path
listener = socket.socket()
listener.bind(('127.0.0.1', 0))
listener.listen()
Path(os.environ['PROBE_PORT']).write_text(str(listener.getsockname()[1]), encoding='ascii')
time.sleep(7)
"""


class NetworkProcessTests(unittest.TestCase):
    def test_ordered_output_environment_and_exit(self):
        script = """
import os, sys
os.write(2, os.environ['PROBE_VALUE'].encode())
os.write(1, sys.argv[1].encode())
os.write(2, b'!')
sys.exit(7)
"""
        result = capture([Path(sys.executable), '-c', script, ' space'],
                         env=dict(os.environ, PROBE_VALUE='first'))
        self.assertEqual(result, dict(exit=7, output='first space!'))

    def test_shared_byte_limit(self):
        script = r"import os; os.write(1, b'\xc3\xa9' * 65536); os.write(2, b'y' * 131072)"
        result = capture([sys.executable, '-c', script])
        self.assertEqual(result, dict(exit=0, output='\u00e9' * 65536 + 'y' * 131072))
        with self.assertRaisesRegex(ValueError, 'Excessive probe output'):
            capture([sys.executable, '-c', script + "; os.write(2, b'!')"])

    def test_invalid_deadlines_are_rejected(self):
        for timeout in (0, -1, float('inf'), float('nan')):
            with self.subTest(timeout=timeout), self.assertRaisesRegex(ValueError, 'timeout'):
                capture([sys.executable, '-c', 'pass'], timeout=timeout)

    def assert_worker_stopped(self, command, timeout):
        with tempfile.TemporaryDirectory() as tmp:
            port = Path(tmp) / 'port'
            env = dict(os.environ, PROBE_PORT=str(port), PROBE_PYTHON=sys.executable, PROBE_WORKER=WORKER)
            start = time.monotonic()
            with self.assertRaisesRegex(ValueError, 'Probe timed out'):
                capture(command, timeout=timeout, env=env)
            self.assertLess(time.monotonic() - start, timeout + 3)
            with socket.socket() as listener:
                listener.bind(('127.0.0.1', int(port.read_text(encoding='ascii'))))

    def test_exited_parent_leaves_inherited_pipe(self):
        leader = ("import os, subprocess, sys; "
                  "subprocess.Popen([sys.executable, '-c', os.environ['PROBE_WORKER']])")
        self.assert_worker_stopped([sys.executable, '-c', leader], 1)

    @unittest.skipUnless(os.name == 'nt', 'Windows trial supervisor')
    def test_pwsh_outer_deadline_waits_for_worker_shutdown(self):
        self.assert_worker_stopped(['pwsh', '-NoProfile', '-NonInteractive', '-Command',
                                    '& $env:PROBE_PYTHON -c $env:PROBE_WORKER'], 3)


if __name__ == '__main__':
    unittest.main()
