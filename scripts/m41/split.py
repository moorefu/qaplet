# SPDX-License-Identifier: MIT
"""Measure request to delayed reply including a separate local sender."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import socket
import statistics
import subprocess
import time
from readiness import COUNTS


def trial(binary, count, rounds, samples):
    with contextlib.ExitStack() as stack:
        listener = stack.enter_context(socket.socket())
        listener.bind(('127.0.0.1', 0))
        listener.listen(128)
        listener.settimeout(1)
        cmd = (['/bin/bash'] if os.name != 'nt' else []) + [
            str(binary), str(count), str(listener.getsockname()[1]), str(rounds)]
        child = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        accepted = []
        delays = []
        try:
            deadline = time.monotonic()+45
            while len(accepted) < count:
                try:
                    accepted.append(stack.enter_context(listener.accept()[0]))
                except socket.timeout:
                    if child.poll() is not None:
                        break
                    if time.monotonic() > deadline:
                        raise
            if len(accepted) == count:
                peer = accepted[-1]
                peer.settimeout(5)
                for _ in range(rounds+1):
                    if peer.recv(1) != b'q':
                        break
                    start = time.monotonic_ns()
                    time.sleep(.002)
                    delays.append(time.monotonic_ns()-start)
                    peer.sendall(b'q')
            out, err = child.communicate(timeout=10)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
        result = dict(count=count, accepted=len(accepted), exit=child.returncode,
                      stderr=err.decode(errors='replace'), status='failed')
        if child.returncode:
            return result
        rows = [list(map(int, r.split(','))) for r in out.decode().splitlines()]
        if len(rows) != rounds+1 or len(delays) != len(rows):
            raise RuntimeError('incomplete round')
        adjusted = []
        for i, ((n, j, rtt), delay) in enumerate(zip(rows, delays)):
            if j != i-1 or n != count:
                raise RuntimeError('out of order')
            residual = rtt-delay
            samples.write(f'{count},{j},{rtt},{delay},{residual}\n')
            if j >= 0:
                adjusted.append(residual)
        return dict(result, status='pass', median_residual_us=statistics.median(adjusted)/1000)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--repeat', type=int, default=11)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    report = dict(sha256=hashlib.sha256(args.binary.read_bytes()).hexdigest(), cases=[])
    with (args.out/'samples.csv').open('w') as fp:
        fp.write('count,round,rtt_ns,peer_delay_ns,residual_ns\n')
        for count in COUNTS:
            result = trial(args.binary.resolve(), count, args.repeat, fp)
            print(count, result['status'], result.get('median_residual_us'), flush=True)
            report['cases'].append(result)
            (args.out/'summary.json').write_text(json.dumps(report, indent=2))
    raise SystemExit(int(any(c['status'] != 'pass' for c in report['cases'])))
