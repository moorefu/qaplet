# SPDX-License-Identifier: MIT
"""Bounded, ordered network probe output under the oracle process supervisor."""
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 256 * 1024


def run_child(command, *, cwd, timeout, env=None, check=False):
    """Capture separate byte streams under one shared limit before reading either log."""
    from node_oracle import supervised

    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError('Expected a finite positive probe timeout')
    argv = list(map(os.fspath, command))
    # The Windows supervisor uses CreateProcessW with an explicit application path.
    if os.name == 'nt' and not os.path.dirname(argv[0]):
        argv[0] = shutil.which(argv[0]) or argv[0]
    with tempfile.TemporaryDirectory(prefix='network-probe-') as tmp:
        result = supervised(argv, Path(tmp) / 'probe', timeout,
                            os.environ if env is None else env, LIMIT, cwd=cwd)
        reason = result['supervisor_reason']
        cleanup = result.get('supervisor_cleanup')
        if not isinstance(cleanup, dict) or cleanup.get('complete') is not True:
            raise RuntimeError(f"Probe shutdown unconfirmed: {result.get('error', reason)}")
        if reason == 'timeout':
            raise subprocess.TimeoutExpired(command, timeout)
        if reason == 'output_limit':
            raise ValueError('Excessive probe output')
        if reason or result['exit_code'] is None:
            raise ValueError(f'Probe supervision failed: {reason}')
        proc = subprocess.CompletedProcess(command, result['exit_code'],
                                           Path(result['stdout_log']).read_bytes(),
                                           Path(result['stderr_log']).read_bytes())
        if check:
            proc.check_returncode()
        return proc


def capture(command, timeout=150, env=None):
    # Merge at the writer. Concatenating the two oracle logs loses write order.
    argv = [sys.executable, '-I', '-S', __file__, *map(os.fspath, command)]
    try:
        proc = run_child(argv, cwd=ROOT, timeout=timeout, env=env)
    except subprocess.TimeoutExpired as error:
        raise ValueError('Probe timed out') from error
    if proc.stderr:
        raise ValueError(proc.stderr.decode('utf-8', errors='replace'))
    return dict(exit=proc.returncode, output=proc.stdout.decode('utf-8', errors='replace'))


if __name__ == '__main__':
    # Run inside the owned Job or process group. Keep launcher errors separate.
    if os.name == 'nt':
        code = subprocess.call(sys.argv[1:], stderr=subprocess.STDOUT)
        sys.exit(code if code < 2**31 else code - 2**32)
    error_fd = os.dup(2)
    os.dup2(1, 2)
    try:
        os.execvp(sys.argv[1], sys.argv[1:])
    except OSError:
        os.dup2(error_fd, 2)
        raise
