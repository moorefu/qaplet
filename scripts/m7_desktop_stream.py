# SPDX-License-Identifier: MIT
"""Export ten wide Data Explorer records over a real loopback connection."""
from contextlib import contextmanager
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlsplit

from m7_explorer import require
from m7_test import snapshot


@contextmanager
def session(exe, report, *flags):
    shell = [] if os.name == 'nt' else ['bash']
    with subprocess.Popen([*shell, exe, '--mode=headless', *flags], cwd=exe.parent, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as app:
        timeout = threading.Timer(90, app.kill)
        timeout.start()
        try:
            ticket = urlsplit(app.stdout.readline().decode().strip())
            require(ticket.scheme == 'http' and ticket.hostname == '127.0.0.1', 'No loopback session')
            base = 'http://' + ticket.netloc
            report.update(pid=app.pid, before=snapshot(app, exe.parent / 'assets.qap'))
            prefix = ''

            @contextmanager
            def request(path, body=None, status=200, slow=False):
                client = http.client.HTTPConnection(ticket.hostname, ticket.port, timeout=8)
                try:
                    if slow:
                        client.connect()
                        client.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 32768)
                    client.request('GET' if body is None else 'POST', prefix + path, body, {'Origin': base})
                    with client.getresponse() as res:
                        require(res.status == status, (path if prefix else 'launch', res.status))
                        yield res
                finally:
                    client.close()

            with request(ticket.path + '?' + ticket.query, status=303) as res:
                prefix = res.getheader('Location')
                require(prefix and prefix.startswith('/') and prefix.endswith('/'), 'No private path')

            def close():
                report['after'] = snapshot(app, exe.parent / 'assets.qap')
                with request('close', b'') as res:
                    res.read()
                report.update(exit=app.wait(timeout=10), stderr=app.stderr.read().decode())
                require(not report['exit'] and not report['stderr'], 'App did not shut down cleanly')
                with socket.socket() as peer:
                    peer.settimeout(2)
                    require(peer.connect_ex((ticket.hostname, ticket.port)) != 0, 'Server still listening')
                report['released'] = True

            yield request, close
            require(report.get('released'), 'Missing close')
        finally:
            timeout.cancel()
            timeout.join()
            if app.poll() is None:
                app.kill()
                app.wait()


def page(request):
    with request('search', b'{"start":0,"filter":""}') as res:
        data = json.loads(res.read())
    for _ in range(100):
        if data['state'] != 'reading':
            break
        time.sleep(.01)
        with request('status') as res:
            data = json.loads(res.read())
    require(data['state'] == 'ready' and len(data['rows']) == 10, 'Missing page')
    with request('export/' + str(data['id'])) as res:
        exported = res.read()
    require(exported == ''.join(line + '\n' for line in data['rows']).encode(), 'Incomplete export')
    return data, exported


def wide_page(exe):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'wide.jsonl'
        # At byte 65535 a three-byte character crosses the HTTP write boundary.
        row = b'{"field":"wide"}'.ljust(8192)
        split = b'{"wide":"' + b'x' * 8175 + '茶'.encode() + b'"}'
        expected = b'\n'.join([row] * 7 + [split.ljust(8192), row, row]) + b'\n'
        path.write_bytes(expected)
        report = {}
        with session(exe, report, '--file=' + str(path)) as (request, close):
            _, exported = page(request)
            require(expected == exported, 'Wide records changed')
            report.update(wide_bytes=len(exported), sha256=sha256(exported).hexdigest())
            close()
        return report


if __name__ == '__main__':
    exe = Path(sys.argv[1]).resolve(strict=True)
    print(json.dumps({'host': platform.platform(), 'wide': wide_page(exe)}), flush=True)
