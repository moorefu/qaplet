# SPDX-License-Identifier: MIT
"""Short manual capacity measurements, one real CLI process per count."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from m42.capacity import matrix

JS = HERE / 'hold.mjs'
COUNTS = {64: (64,), 256: (128, 256), 512: (512,), 4096: (1024, 4096)}


def measure(row, proc, listener, stack):
    deadline = time.monotonic() + 30
    while row['accepted'] < row['count']:
        if time.monotonic() > deadline:
            raise TimeoutError('accept deadline')
        try:
            peer = stack.enter_context(listener.accept()[0])
            row['accepted'] += 1
        except socket.timeout:
            if proc.poll() is not None:
                raise RuntimeError('CLI exited before hold')
    peer.settimeout(4)
    peer.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    if peer.recv(1) != b'!':
        raise ValueError('missing hold barrier')
    time.sleep(.08)
    start = time.perf_counter_ns()
    cpu = matrix.cpu_us(proc)
    time.sleep(.5)
    row['idle_cpu_us'] = matrix.cpu_us(proc) - cpu
    row['idle_ns'] = time.perf_counter_ns() - start
    rtt = []
    for i in range(24):
        time.sleep(.004 + .001 * (i % 9))
        byte = bytes([65 + i])
        start = time.perf_counter_ns()
        peer.sendall(byte)
        if peer.recv(1) != byte:
            raise ValueError('echo mismatch')
        rtt.append(time.perf_counter_ns() - start)
    row.update(warmup_ns=rtt[:3], rtt_ns=rtt[3:], rtt_us=matrix.summary(rtt[3:]))
    peer.sendall(b'.')


def trial(tool, root, cap, n, mode):
    row = dict(cap=cap, count=n, mode=mode, accepted=0, status='failed')
    with ExitStack() as stack:
        listener = stack.enter_context(socket.socket())
        listener.bind(('127.0.0.1', 0))
        listener.listen(128)
        listener.settimeout(.25)
        cmd = ([] if matrix.WIN else ['/bin/bash']) + [
            str(tool), '--timeout-ms', '35000', 'run', '--compat=node', str(JS),
            '--', str(listener.getsockname()[1]), str(n), str(cap)]
        env = dict(os.environ, QAPLET_NET_BACKEND=mode, HOME=str(root),
                   TMPDIR=str(root), XDG_CACHE_HOME=str(root))
        with subprocess.Popen(cmd, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              env=env) as proc:
            try:
                measure(row, proc, listener, stack)
                out, err = proc.communicate(timeout=6)
            except Exception as exc:
                row['error'] = repr(exc)
                if proc.poll() is None:
                    proc.kill()
                out, err = proc.communicate(timeout=3)
            row.update(exit=proc.returncode, stderr=err.decode(errors='replace'),
                       stdout=out.decode(errors='replace'))
    if row['exit'] or row['stderr'] or 'error' in row:
        return row
    data = json.loads(out)
    if (data['before']['networkSockets'] == data['after']['networkSockets'] == 0
            and data['held']['networkSockets'] == row['accepted'] == n
            and data['after']['socketQueuedBytes'] == 0
            and data['rejection'] == ('RangeError: socket limit' if n == cap else '')
            and data['rejectionCause'] == ('unproven' if n == cap else None)):
        row.update(status='pass', usage=data)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tool', type=Path)
    parser.add_argument('cap', type=int, choices=COUNTS)
    parser.add_argument('output', type=Path)
    parser.add_argument('--mode', choices=['auto', 'poll', matrix.NATIVE], default='auto')
    args = parser.parse_args()
    if matrix.WIN and args.cap > 512:
        parser.error('large profiles are Linux only')
    tool = args.tool.resolve(strict=True)
    root = args.output.resolve()
    root.mkdir()
    report = dict(platform=platform.platform(), python=platform.python_version(),
                  sha256=matrix.digest(tool), cases=[],
                  scripts={p.name: matrix.digest(p) for p in [JS, Path(__file__), Path(matrix.__file__)]})
    if not matrix.WIN:
        import resource
        report['nofile'] = resource.getrlimit(resource.RLIMIT_NOFILE)
    for count in COUNTS[args.cap]:
        if matrix.digest(tool) != report['sha256']:
            raise ValueError('changed APE')
        row = trial(tool, root, args.cap, count, args.mode)
        report['cases'].append(row)
        (root / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
        print(count, row['status'], row.get('rtt_us', row), flush=True)
        if row['status'] != 'pass' or matrix.digest(tool) != report['sha256']:
            raise SystemExit(1)


if __name__ == '__main__':
    main()
