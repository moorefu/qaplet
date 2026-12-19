# SPDX-License-Identifier: MIT
"""Local process-tree contracts for the network consumer."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from network_process import capture, run_child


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

    def test_child_preserves_cwd_streams_and_status(self):
        script = r"""
from pathlib import Path
import os, sys
os.write(1, Path('input').read_bytes() * 131072)
os.write(2, b'\xfe' * 131072)
sys.exit(7)
"""
        command = [Path(sys.executable), '-c', script]
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'input').write_bytes(b'\xff')
            proc = run_child(command, cwd=tmp, timeout=5)
        self.assertIsInstance(proc, subprocess.CompletedProcess)
        self.assertEqual((proc.args, proc.returncode), (command, 7))
        self.assertEqual(proc.stdout, b'\xff' * 131072)
        self.assertEqual(proc.stderr, b'\xfe' * 131072)

    def test_nested_child_at_combined_limit(self):
        script = """
import subprocess, sys
sys.path.insert(0, 'scripts')
from network_process import run_child
child = ("import os, sys; os.write(1, b'x' * 131072); "
         "os.write(2, b'y' * 131072); sys.exit(7)")
try:
    run_child([sys.executable, '-c', child], cwd='.', timeout=4, check=True)
except subprocess.CalledProcessError as error:
    print(error.returncode, error.stdout == b'x' * 131072, error.stderr == b'y' * 131072)
"""
        result = capture([sys.executable, '-c', script], timeout=7)
        self.assertEqual(result['exit'], 0, result['output'])
        self.assertEqual(result['output'].strip(), '7 True True')

    @unittest.skipUnless(sys.platform == 'linux', 'Linux nested child reaping')
    def test_nested_deadline_reaps_child_after_pipe_eof(self):
        script = """
import os, subprocess, sys
sys.path.insert(0, 'scripts')
from network_process import run_child
child = "import os, time; os.close(1); os.close(2); time.sleep(10)"
try:
    run_child([sys.executable, '-c', child], cwd='.', timeout=1)
except subprocess.TimeoutExpired:
    try:
        os.waitpid(-1, os.WNOHANG)
    except ChildProcessError:
        print('reaped')
"""
        result = capture([sys.executable, '-c', script], timeout=5)
        self.assertEqual(result['exit'], 0, result['output'])
        self.assertEqual(result['output'].strip(), 'reaped')

    def test_nested_child_exceeds_combined_limit_before_exit(self):
        # Keep the outer probe quiet so only the inner supervisor can catch this.
        script = """
import sys
sys.path.insert(0, 'scripts')
from network_process import run_child
child = ("import os, time; os.write(1, b'x' * 131072); "
         "os.write(2, b'y' * 135168); time.sleep(10)")
try:
    run_child([sys.executable, '-c', child], cwd='.', timeout=4)
except ValueError as error:
    print(error)
"""
        result = capture([sys.executable, '-c', script], timeout=7)
        self.assertEqual(result['exit'], 0, result['output'])
        self.assertEqual(result['output'].strip(), 'Excessive probe output')

    def test_unconfirmed_cleanup_precedes_output_handling(self):
        for metadata in ({}, {'supervisor_cleanup': None}, {'supervisor_cleanup': False},
                         {'supervisor_cleanup': {}}, {'supervisor_cleanup': {'complete': None}},
                         {'supervisor_cleanup': {'complete': False}}):
            result = dict(metadata, supervisor_reason=None, exit_code=0)
            with self.subTest(metadata=metadata), patch('node_oracle.supervised', return_value=result):
                with self.assertRaisesRegex(RuntimeError, 'shutdown unconfirmed'):
                    capture([sys.executable, '-c', 'pass'])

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

    def test_outer_deadline_stops_nested_worker(self):
        suite = """
import os, sys
sys.path.insert(0, 'scripts')
from network_process import run_child
run_child([sys.executable, '-c', os.environ['PROBE_WORKER']], cwd='.', timeout=10)
"""
        self.assert_worker_stopped([sys.executable, '-c', suite], 1)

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
