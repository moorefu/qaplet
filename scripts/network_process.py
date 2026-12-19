# SPDX-License-Identifier: MIT
"""Bounded, ordered network probe output under the oracle process supervisor."""
import math
import os
from pathlib import Path
import selectors
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 256 * 1024
GROUP_MARKER = '_QAPLET_NETWORK_PROBE_PGID'


def run_child(command, *, cwd, timeout, env=None, check=False):
    """Capture separate byte streams under one shared limit."""
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError('Expected a finite positive probe timeout')
    if (sys.platform == 'linux' and os.environ.get(GROUP_MARKER) == str(os.getpgrp())
            and os.getpgrp() == os.getsid(0)):
        proc = _run_nested(command, cwd, timeout, env)
    else:
        proc = _run_supervised(command, cwd, timeout, env)
    if check:
        proc.check_returncode()
    return proc


def _run_nested(command, cwd, timeout, env):
    # A new session would leave this child outside the outer watchdog's killpg.
    # The outer supervisor owns the group. Only reap our direct child here.
    deadline = time.monotonic() + timeout
    stdout, stderr = bytearray(), bytearray()
    remaining = LIMIT
    child = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        with child.stdout, child.stderr, selectors.DefaultSelector() as pipes:
            pipes.register(child.stdout, selectors.EVENT_READ, stdout)
            pipes.register(child.stderr, selectors.EVENT_READ, stderr)
            while pipes.get_map():
                delay = deadline - time.monotonic()
                if delay <= 0:
                    raise subprocess.TimeoutExpired(command, timeout)
                for key, _ in pipes.select(delay):
                    block = os.read(key.fd, min(65536, remaining + 1))
                    if not block:
                        pipes.unregister(key.fd)
                        continue
                    if len(block) > remaining:
                        raise ValueError('Excessive probe output')
                    key.data.extend(block)
                    remaining -= len(block)
        try:
            code = child.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired as error:
            raise subprocess.TimeoutExpired(command, timeout) from error
        return subprocess.CompletedProcess(command, code, bytes(stdout), bytes(stderr))
    finally:
        if child.returncode is None:
            child.kill()
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired as error:
                raise RuntimeError('Probe shutdown unconfirmed: nested child') from error


def _run_supervised(command, cwd, timeout, env):
    from node_oracle import supervised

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
    if sys.platform == 'linux' and os.getsid(0) == os.getpid():
        os.environ[GROUP_MARKER] = str(os.getpgrp())
    error_fd = os.dup(2)
    os.dup2(1, 2)
    try:
        os.execvp(sys.argv[1], sys.argv[1:])
    except OSError:
        os.dup2(error_fd, 2)
        raise
