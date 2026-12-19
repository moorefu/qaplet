# SPDX-License-Identifier: MIT
"""Manual owner wake RTT, loopback only. No setup or process startup in samples."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import platform
import socket
import statistics
import subprocess
import tempfile
import time


def cpu(process):
    if os.name != 'nt':
        fields = Path('/proc', str(process.pid), 'stat').read_text().rsplit(')', 1)[1].split()
        return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")
    import ctypes as c
    stamps = [c.c_uint64() for _ in range(4)]
    ok = c.windll.kernel32.GetProcessTimes(c.c_void_p(int(process._handle)), *map(c.byref, stamps))
    if not ok:
        raise c.WinError()
    return (stamps[2].value + stamps[3].value) / 1e7


def run(tool, backend, count, legacy):
    with ExitStack() as resources:
        server = resources.enter_context(socket.socket())
        server.bind(('127.0.0.1', 0))
        server.listen(count)
        server.settimeout(8)
        cwd = resources.enter_context(tempfile.TemporaryDirectory())
        js = Path(__file__).with_suffix('.mjs').resolve()
        cmd = ([] if os.name == 'nt' else ['/bin/bash']) + [
            str(tool), '--timeout-ms', '16000', 'run', '--compat=node', str(js),
            '--', str(server.getsockname()[1]), str(count)]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd,
                             env=dict(os.environ, QAPLET_NET_BACKEND=backend))
        try:
            for _ in range(count):
                peer = resources.enter_context(server.accept()[0])
                peer.settimeout(4)
                peer.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            if peer.recv(1) != b'!':
                raise ValueError('missing readiness barrier')
            time.sleep(.08)
            start = cpu(p)
            time.sleep(.5)
            idle = cpu(p) - start
            times = []
            for i in range(33):
                time.sleep(.004 + .001 * (i % 9))
                byte = bytes([65 + i])
                begin = time.perf_counter_ns()
                peer.sendall(byte)
                if peer.recv(1) != byte:
                    raise ValueError('echo mismatch')
                times.append((time.perf_counter_ns() - begin) / 1e6)
            peer.sendall(b'.')
            stdout, stderr = p.communicate(timeout=6)
            if p.returncode or stderr:
                raise RuntimeError((p.returncode, stdout, stderr))
            usage = json.loads(stdout)
            if legacy:
                if usage['networkSockets'] is not None or usage['after'] is not None:
                    raise ValueError("legacy timing requires an uninstrumented baseline")
                usage['retirement'] = 'not-measured'
            else:
                if (type(usage['networkSockets']) is not int or usage['networkSockets'] != count or
                        type(usage['after']) is not int or usage['after'] != 0):
                    raise ValueError(usage)
                usage['retirement'] = 'verified'
            return dict(count=count, backend=backend, warmup_ms=times[:3], echo_ms=times[3:],
                        idle_cpu_s=idle, median_ms=statistics.median(times[3:]), usage=usage)
        except BaseException:
            if p.poll() is None:
                p.kill()
            print(p.communicate())
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tool', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--counts', nargs='+', type=int, default=[62, 63, 64])
    parser.add_argument('--backends', nargs='+', default=['poll', 'auto'])
    parser.add_argument('--legacy-timing-only', action='store_true')
    args = parser.parse_args()
    if args.legacy_timing_only and args.backends != ['poll']:
        parser.error('legacy runtimes support only --backends poll')
    if not all(1 <= n <= 64 for n in args.counts):
        parser.error('only production counts 1..64')
    tool = args.tool.resolve()
    digest = hashlib.sha256(tool.read_bytes()).hexdigest()
    with args.output.open('x') as out:
        for n in args.counts:
            for mode in args.backends:
                result = run(tool, mode, n, args.legacy_timing_only)
                print(n, mode, result['median_ms'], result['idle_cpu_s'], flush=True)
                print(json.dumps(dict(platform=platform.platform(), sha256=digest, **result)),
                      file=out, flush=True)


if __name__ == '__main__':
    main()
