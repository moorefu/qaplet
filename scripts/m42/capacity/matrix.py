# SPDX-License-Identifier: MIT
"""Local A5 loopback only. Run from scratch with a new output directory."""
import argparse
import contextlib
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import socket
import statistics
import subprocess
import time

COUNTS = (1, 16, 32, 62, 63, 64, 65, 128, 256, 512, 1024, 2048, 4096)
WIN = os.name == 'nt'
NATIVE = 'wsapoll' if WIN else 'epoll'
HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cpu_us(child):
    if WIN:
        import ctypes as c
        times = (c.c_uint64 * 4)()
        if not c.windll.kernel32.GetProcessTimes(
                c.c_void_p(int(child._handle)), *(c.byref(times, i*8) for i in range(4))):
            raise c.WinError()
        return (times[2] + times[3]) // 10
    fields = Path('/proc', str(child.pid), 'stat').read_text().rsplit(')', 1)[1].split()
    return sum(map(int, fields[11:13])) * 1000000 // os.sysconf('SC_CLK_TCK')


def summary(ns):
    ordered = sorted(ns)
    return dict(p50=statistics.median(ns)/1000,
                p95=ordered[math.ceil(len(ns)*.95)-1]/1000, maximum=ordered[-1]/1000)


def exchange(row, child, listener, stack, target, rounds, cli):
    deadline = time.monotonic() + 12
    accepted = []
    while len(accepted) < target:
        if time.monotonic() >= deadline:
            raise TimeoutError('accept deadline')
        try:
            accepted.append(stack.enter_context(listener.accept()[0]))
            row['connected'] += 1
        except socket.timeout:
            if child.poll() is not None:
                return
    peer = accepted[0 if cli else 1]
    peer.settimeout(2)
    for i in range(-1, rounds):
        if time.monotonic() >= deadline or peer.recv(1) != b'q':
            raise RuntimeError('request timeout or invalid byte')
        start = time.monotonic_ns()
        if cli and i == -1:
            cpu = cpu_us(child)
            time.sleep(.180)
            row['idle_cpu_us'] = cpu_us(child) - cpu
        else:
            time.sleep(.002)
        delay = time.monotonic_ns() - start
        if cli and i == -1:
            row['idle_ns'] = delay
        peer.sendall(b'q')
        row['delay_ns'].append(delay)


def trial(root, binary, mode, n, rounds, kind):
    cli = kind != 'probe'
    row = dict(count=n, mode=mode, binary=binary.name, status='failed',
               connected=0, delay_ns=[])
    with contextlib.ExitStack() as stack:
        listener = stack.enter_context(socket.socket())
        listener.bind(('127.0.0.1', 0))
        listener.listen(128)
        listener.settimeout(.25)
        port = str(listener.getsockname()[1])
        cmd = ([] if WIN else ['/bin/bash']) + [str(binary)]
        if cli:
            cmd += ['--timeout-ms', '8000', 'run', '--compat=node', 'tail.mjs',
                    '--', port, str(n), str(rounds)]
        else:
            cmd += [str(n), port, str(rounds)]
        env = dict(os.environ, HOME=str(root), TMPDIR=str(root), XDG_CACHE_HOME=str(root))
        env.pop('QAPLET_NET_BACKEND', None)
        if mode != 'default':
            env['QAPLET_NET_BACKEND'] = mode
        target = n if cli else n+1
        with subprocess.Popen(cmd, cwd=root, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE) as child:
            try:
                exchange(row, child, listener, stack, target, rounds, cli)
                out, err = child.communicate(timeout=3)
            except Exception as exc:
                row['error'] = repr(exc)
                if child.poll() is None:
                    child.kill()
                out, err = child.communicate(timeout=3)
            row.update(exit=child.returncode, stderr=err.decode(errors='replace'),
                       stdout=out.decode(errors='replace'))
    # Windows APE reports the wait status (3 << 8). Require matching errno too.
    if (not cli and row['exit'] in ((3, 768) if WIN else (3,)) and
            row['connected'] < target and 'error' not in row and
            row['stderr'].startswith(f"connected={row['connected']} errno=24 ")):
        row['status'] = 'EMFILE'
        return row
    if row['exit'] or 'error' in row:
        return row
    if cli:
        data = json.loads(out)
        usage = data['usage']
        if kind == 'candidate' or 'networkSockets' in usage:
            if type(usage['networkSockets']) is not int or usage['networkSockets'] != n:
                raise ValueError('wrong network socket census')
        if (type(data['count']) is not int or data['count'] != n or
                (n == 64 and 'socket limit' not in data['limit'])):
            raise ValueError('CLI count or rejection mismatch')
        row.update(limit=data['limit'], usage=data['usage'])
        rtts = data['samples']
    else:
        idle, *lines = out.decode().splitlines()
        label, wall, cpu, calls = idle.split(',')
        if label != 'idle':
            raise ValueError('missing idle')
        row.update(idle_ns=int(wall), idle_cpu_us=int(cpu), idle_calls=int(calls))
        ids, rtts, calls, flags = zip(*(map(int, line.split(',')) for line in lines))
        if list(ids) != list(range(-1, rounds)):
            raise ValueError('round mismatch')
        row['calls'] = calls
        row['flags'] = flags
    if len(rtts) != rounds+1 or len(row['delay_ns']) != rounds+1 or row['idle_ns'] < 180000000:
        raise ValueError('incomplete measurements')
    residual = [r-d for r, d in zip(rtts, row['delay_ns'])]
    row.update(rtt_ns=rtts, residual_ns=residual, rtt_us=summary(rtts[1:]),
               residual_us=summary(residual[1:]), status='pass')
    return row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('kind', choices=['probe', 'baseline', 'candidate'])
    p.add_argument('input', type=Path, help='probe build directory or CLI APE')
    p.add_argument('output', type=Path)
    p.add_argument('--rounds', type=int, choices=range(5, 51), default=21)
    p.add_argument('--counts', type=int, nargs='+', choices=COUNTS, default=COUNTS)
    args = p.parse_args()
    root = args.output.resolve()
    root.mkdir()
    cli = args.kind != 'probe'
    if cli:
        shutil.copyfile(HERE/'tail.mjs', root/'tail.mjs')
        inputs = [args.input]
        modes = ['default'] if args.kind == 'baseline' else ['poll', 'default', NATIVE]
    else:
        inputs = [args.input/f'wait-{limit}.com' for limit in (64, 4096)]
        expected = dict(line.split()[::-1] for line in (args.input/'probe.sha256').read_text().splitlines())
        if any(digest(f) != expected[f.name] for f in inputs):
            raise ValueError('probe identity mismatch')
        modes = ['poll', NATIVE]
    files = {f.name: digest(f) for f in inputs}
    for f in inputs:
        shutil.copyfile(f, root/f.name)
    report = dict(platform=platform.platform(), python=platform.python_version(),
                  kind=args.kind, rounds=args.rounds, sha256=files,
                  scripts={f.name:digest(f) for f in [Path(__file__), HERE/'tail.mjs']},
                  cases=[])
    if not WIN:
        import resource
        report['nofile'] = resource.getrlimit(resource.RLIMIT_NOFILE)
    blocked = {}
    for i, n in enumerate(sorted(set(args.counts))):
        for mode in (modes if i%2 == 0 else modes[::-1]):
            binary = root/(inputs[0] if n <= 64 or cli else inputs[1]).name
            if digest(binary) != files[binary.name]:
                raise ValueError('changed APE')
            if cli and n > 64:
                row = dict(count=n, mode=mode, status='skip', reason='64 runtime cap')
            elif mode in blocked:
                row = dict(count=n, mode=mode, status='skip', reason=blocked[mode])
            else:
                row = trial(root, binary, mode, n, args.rounds, args.kind)
                if row['status'] == 'EMFILE':
                    blocked[mode] = f"EMFILE at {n}, connected {row['connected']} including waker"
                if row['status'] == 'failed':
                    blocked[mode] = f'failed at {n}'
            print(n, mode, row['status'], row.get('residual_us', row.get('stderr','')[:180]), flush=True)
            report['cases'].append(row)
            (root/'summary.json').write_text(json.dumps(report, indent=2))
    if any(digest(root/name) != sha for name,sha in files.items()):
        raise ValueError('changed APE')
    raise SystemExit(int(any(r['status']=='failed' for r in report['cases'])))


if __name__ == '__main__':
    main()
