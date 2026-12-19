# SPDX-License-Identifier: MIT
"""Bounded, ordered network probe output under the oracle process supervisor."""
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 256 * 1024


def capture(command, timeout=150, env=None):
    from node_oracle import supervised

    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError('Expected a finite positive probe timeout')
    # Merge at the writer. Concatenating the two oracle logs loses write order.
    argv = [sys.executable, '-I', '-S', __file__, *map(os.fspath, command)]
    with tempfile.TemporaryDirectory(prefix='network-probe-') as tmp:
        result = supervised(argv, Path(tmp) / 'probe', timeout,
                            os.environ if env is None else env, LIMIT, cwd=ROOT)
        reason = result['supervisor_reason']
        if result.get('supervisor_cleanup', {}).get('complete') is not True:
            raise RuntimeError(f"Probe shutdown unconfirmed: {result.get('error', reason)}")
        if reason == 'timeout':
            raise ValueError('Probe timed out')
        if reason == 'output_limit':
            raise ValueError('Excessive probe output')
        if reason or result['exit_code'] is None:
            raise ValueError(f'Probe supervision failed: {reason}')
        if result['logs']['stderr']['size_bytes']:
            raise ValueError(Path(result['stderr_log']).read_text(encoding='utf-8', errors='replace'))
        data = Path(result['stdout_log']).read_bytes()
        return dict(exit=result['exit_code'], output=data.decode('utf-8', errors='replace'))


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
