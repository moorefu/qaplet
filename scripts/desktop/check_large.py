# SPDX-License-Identifier: MIT
"""Exercise Desktop response streaming over real loopback sockets. Never log a launch URL."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import ctypes
import hashlib
from http.client import HTTPConnection, IncompleteRead
import json
import os
from pathlib import Path
import re
import socket
import struct
import subprocess
import time
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
MIB = 1024 * 1024
SIZES = (0, 1, 65535, 65536, 65537, 1381552, MIB, 16 * MIB, 64 * MIB)


def check(ok, why):
    if not ok:
        raise AssertionError(why)


def peak_rss(proc):
    """Kernel high-water mark for the server process, in bytes."""
    if os.name != 'nt':
        status = Path('/proc', str(proc.pid), 'status').read_text()
        return 1024 * int(re.search(r'VmHWM:\s+(\d+)', status)[1])

    class MemoryCounters(ctypes.Structure):
        _fields_ = [('cb', ctypes.c_uint32), ('faults', ctypes.c_uint32),
                    ('peak', ctypes.c_size_t), ('rest', ctypes.c_size_t * 7)]

    counters = MemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    check(ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(int(proc._handle)),
                                                  ctypes.byref(counters), counters.cb), 'process memory')
    return counters.peak


class Client:
    def __init__(self, ticket):
        check(re.fullmatch(rb'http://127\.0\.0\.1:\d+/\?token=[a-f0-9]{32}', ticket), 'launch')
        start = urlsplit(ticket.decode('ascii'))
        self.address = (start.hostname, start.port)
        self.origin = 'http://' + start.netloc
        self.prefix = '/'
        with self.open('?' + start.query, status=303) as (_, reply):
            location = reply.getheader('location', '')
            check(re.fullmatch(r'/[a-f0-9]{32}/', location), 'handoff')
        self.get('?' + start.query, status=403)
        self.prefix = location

    @contextmanager
    def open(self, route, status=200, method='GET', body=None, **headers):
        with closing(HTTPConnection(*self.address, timeout=12)) as conn:
            conn.request(method, self.prefix + route, body, {'Origin': self.origin, **headers})
            with conn.getresponse() as reply:
                check(reply.status == status, f'expected status {status}, got {reply.status}')
                yield conn, reply

    def get(self, *args, **kwargs):
        with self.open(*args, **kwargs) as (_, reply):
            return reply.read()

    def stats(self):
        return json.loads(self.get('stats'))

    def transfer(self, framing, size, slow=False):
        started = time.monotonic()
        with self.open(f'{framing}/{size}') as (_, reply):
            fixed = framing == 'fixed'
            check(reply.getheader('content-length') == (str(size) if fixed else None), 'length')
            check(reply.getheader('transfer-encoding') == (None if fixed else 'chunked'), 'framing')
            actual, expected = hashlib.sha256(), hashlib.sha256()
            count = 0
            while block := reply.read(65536):
                actual.update(block)
                expected.update(b'A' * len(block))
                count += len(block)
                if slow:
                    time.sleep(0.003)
            check(size == count and actual.digest() == expected.digest(), 'body')
            return dict(framing=framing, status=reply.status, size=count, sha256=actual.hexdigest(),
                        milliseconds=round(1000 * (time.monotonic() - started), 2))


def policy(client):
    client.get('small', status=403, Origin='null')
    client.get('small', status=403, Host='localhost')
    with client.open('headers') as (_, reply):
        check(not reply.getheader('set-cookie') and not reply.getheader('access-control-allow-origin')
              and "default-src 'self'" in reply.getheader('content-security-policy', '')
              and reply.getheader('x-content-type-options') == 'nosniff', 'policy headers')
    body = b'A' * 512
    check(client.get('echo', method='POST', body=body) == body, 'request body')
    client.get('echo', status=413, method='POST', body=body + b'A')
    check(client.get('utf8') == b'A' * 65535 + '\u6c49\U0001f642'.encode(), 'UTF-8')
    with client.open('fixed/65537', method='HEAD') as (_, reply):
        check(reply.getheader('content-length') == '65537' and not reply.read(), 'HEAD')
    client.get('empty', status=204)
    client.get('error', status=500)
    for path in ['redirect', 'extra', 'invalid/0', 'invalid/1x', 'invalid/268435457']:
        client.get(path, status=502)
    for path in ['broken', 'invalid/2']:
        try:
            client.get(path)
        except (IncompleteRead, ConnectionResetError):
            continue
        raise AssertionError('partial response appeared complete')
    check(client.get('small') == b'A', 'recovery')


def exercise(client, proc, pool):
    initial = client.stats()
    policy(client)
    matrix = [client.transfer(f, n) for f in ('fixed', 'chunks') for n in SIZES]
    before = client.stats()
    slow = pool.submit(client.transfer, 'chunks', 16 * MIB, True)
    time.sleep(0.05)
    started = time.monotonic()
    check(client.get('small') == b'A' and not slow.done(), 'loop blocked by slow reader')
    latency = round((time.monotonic() - started) * 1000, 3)
    concurrent = client.transfer('fixed', 16 * MIB)
    check(not slow.done(), 'expected overlapping transfers')
    slow_result = slow.result(timeout=20)
    after = client.stats()
    check(after['ticks'] > before['ticks'] and after['blocked'] > before['blocked'], 'backpressure')
    for framing in ['fixed', 'chunks']:
        with client.open(f'{framing}/{64 * MIB}') as (conn, reply):
            check(len(reply.read(1024)) == 1024, 'disconnect prefix')
            fmt = 'hh' if os.name == 'nt' else 'ii'
            conn.sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack(fmt, 1, 0))
        check(client.get('small') == b'A', 'post-disconnect')
    deadline = time.monotonic() + 5
    while True:
        stats = client.stats()
        if stats['active'] == 1 and stats['sockets'] == initial['sockets'] and not stats['queue']:
            break
        check(time.monotonic() < deadline, 'socket retirement')
        time.sleep(.02)
    check(stats['aborted'] >= 2 and stats['returned'] == 2 and not stats['leaked'], 'cancellation')
    # During this two-client test even the aggregate sampled at each
    # blocked write should stay below the 1 MiB per-socket hard limit.
    check(0 < stats['queuePeak'] <= MIB, 'saturated write queue')
    rss = peak_rss(proc)
    # Leave a read pending to exercise cancellation during application shutdown.
    with closing(HTTPConnection(*client.address, timeout=5)) as pending:
        pending.request('GET', client.prefix + 'pending')
        time.sleep(.05)
        check(client.stats()['active'] == 2, 'pending read')
        client.get('close', method='POST')
        check(proc.wait(timeout=8) == 0 and not proc.stderr.read(), 'exit')
        final = json.loads(proc.stdout.readline())
        check(final['returned'] == 3 and final['aborted'] >= 3, 'shutdown cancellation')
    return dict(final=final, matrix=matrix, slow=slow_result, concurrent=concurrent, ping_ms=latency,
                baseline=initial, after=stats, peak_rss=rss)


def trial_check(client, proc, source):
    page = client.get('')
    check(page == (source / 'index.html').read_bytes() and len(page) > 1381552, 'page')
    for route in ('panel.js', 'style.css'):
        check(client.get(route) == (source / route).read_bytes(), 'asset')
    with client.open('api/samples') as (_, reply):
        check(reply.getheader('content-type') == 'application/json' and reply.chunked, 'API headers')
        data = reply.read()
    expected = page.split(b'<template id="rows">', 1)[1].split(b'</template>', 1)[0]
    check(expected == data and len(json.loads(data)) == 28800 and len(data) > 1381552, 'JSON')
    client.get('close', status=204, method='POST')
    check(proc.wait(timeout=8) == 0 and not proc.stderr.read(), 'exit')
    return {name: dict(size=len(body), sha256=hashlib.sha256(body).hexdigest())
            for name, body in [('page', page), ('json', data)]}


def run(command, cwd, trial=False):
    command = ([] if os.name == 'nt' else ['/bin/bash']) + [*command, '--private-pipe']
    with subprocess.Popen(command, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as proc, ThreadPoolExecutor(2) as pool:
        try:
            client = Client(pool.submit(proc.stdout.readline).result(timeout=8).strip())
            if trial:
                report = trial_check(client, proc, cwd / 'source')
            else:
                report = exercise(client, proc, pool)
            with socket.socket() as probe:
                probe.settimeout(1)
                check(probe.connect_ex(client.address) != 0, 'listener still open')
            return report
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)


def trial_runs(folder):
    cli = folder / 'qaplet.com'
    commands = {'source': [cli, 'run', '--compat=node', 'source/main.mjs', '--'],
                'qjb': [cli, 'run', 'harbor.qjb', '--'], 'ape': [folder / 'harbor.com']}
    return {name: run(command, folder, trial=True) for name, command in commands.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--tool', type=Path, help='Exercise the adapter in this checkout')
    mode.add_argument('--trial', type=Path, help='Check a trusted Harbor Station build')
    args = parser.parse_args()
    if args.tool:
        command = ([] if os.name == 'nt' else ['/bin/bash']) + [
            args.tool.resolve(), 'run', '--compat=node', 'tests/fixtures/network/desktop-transfer.mjs']
        regression = subprocess.run(command, cwd=ROOT, timeout=15, capture_output=True)
        check(regression.returncode == 0 and not regression.stderr, 'transfer regression')
        result = run([args.tool.resolve(), 'run', '--compat=node',
                      'tests/fixtures/network/desktop-large.mjs', '--'], ROOT)
        result['transfer'] = json.loads(regression.stdout)
    else:
        result = trial_runs(args.trial.resolve())
    print(json.dumps(result, indent=2))
