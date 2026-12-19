# SPDX-License-Identifier: MIT
"""Short localhost RFC 6455 interoperability exercise against a separate peer."""
import argparse
import base64
import hashlib
import os
from pathlib import Path
import socket
import ssl
import struct
import subprocess
import tempfile
import threading

from m4_client_test import credentials

GUID = b'258EAFA5-E914-47DA-95CA-C5AB0DC85B11'
SCRIPT = """import fs from 'node:fs';
const [url, mode] = process.argv.slice(2);
await new Promise((resolve, reject) => {
  const ws = new WebSocket(url,{ca:fs.readFileSync('issuer.pem','utf8')});
  let failed = false, received = false;
  ws.onerror = () => { failed = true; };
  ws.onmessage = event => {
    if (event.data !== 'hello') reject(new Error('Message mismatch'));
    received = true;
    ws.send('ok');
  };
  ws.onclose = event => {
    const ok = mode === 'ok' ? !failed && received && event.code === 1000
                            : failed && !received && event.code === 1006;
    if (!ok) reject(new Error('Unexpected close '+event.code));
    else resolve();
  };
});
console.log('done');
"""


def receive(stream):
    first, second = stream.read(2)
    if not first & 128 or not second & 128 or second & 127 >= 126:
        raise ValueError('Expected a short masked client frame')
    mask = stream.read(4)
    payload = stream.read(second & 127)
    return first & 15, bytes(b ^ mask[i % 4] for i, b in enumerate(payload))


def exchange(conn, mode):
    with conn.makefile('rb') as stream:
        if stream.readline(4096) != b'GET / HTTP/1.1\r\n':
            raise ValueError('Request target')
        headers = {}
        for _ in range(16):
            line = stream.readline(4096)
            if line == b'\r\n':
                break
            name, value = line.split(b':', 1)
            headers[name.lower()] = value.strip()
        key = headers[b'sec-websocket-key']
        if len(base64.b64decode(key, validate=True)) != 16:
            raise ValueError('Nonce')
        proof = base64.b64encode(hashlib.sha1(key + GUID).digest())
        conn.sendall(b'HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n'
                     b'Connection: Upgrade\r\nSec-WebSocket-Accept: ')
        conn.sendall((proof if mode != 'reject-proof' else b'invalid') + b'\r\n\r\n')
        if mode == 'ok':
            conn.sendall(b'\x01\x02he\x89\x01x\x80\x03llo')
            if receive(stream) != (10, b'x') or receive(stream) != (1, b'ok'):
                raise ValueError('Control interleaving')
            conn.sendall(b'\x88\x02\x03\xe8')
            if receive(stream) != (8, struct.pack('!H', 1000)):
                raise ValueError('Close reply')
        else:
            if mode == 'reject-mask':
                conn.sendall(b'\x81\x81abcdx')
            if stream.read(1):
                raise ValueError('Unexpected response')


def verify(root, exe, mode, secure):
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen(1)
        listener.settimeout(6)
        errors = []

        def peer():
            try:
                with listener.accept()[0] as conn:
                    conn.settimeout(6)
                    if not secure:
                        return exchange(conn, mode)
                    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                    ctx.set_alpn_protocols(['http/1.1'])
                    ctx.load_cert_chain(root / 'leaf.pem', root / 'leaf.key')
                    with ctx.wrap_socket(conn, server_side=True) as tls:
                        exchange(tls, mode)
                        tls.unwrap().close()
            except Exception as exc:
                errors.append(exc)

        thread = threading.Thread(target=peer)
        thread.start()
        url = ('wss' if secure else 'ws') + '://localhost:' + str(listener.getsockname()[1]) + '/'
        cmd = [] if os.name == 'nt' else ['/bin/bash']
        try:
            p = subprocess.run([*cmd, exe, '--timeout-ms', '9000', 'run', '--compat=node',
                                'interop.mjs', '--', url, mode], cwd=root, capture_output=True, timeout=12)
        finally:
            thread.join()
        if errors or p.returncode or p.stdout.strip() != b'done':
            raise RuntimeError((mode, secure, errors, p.returncode, p.stdout, p.stderr))
        print(mode, url, 'pass')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exe', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)
        credentials(path)
        (path / 'interop.mjs').write_text(SCRIPT, encoding='utf-8')
        for case in ('ok', 'reject-proof', 'reject-mask'):
            verify(path, args.exe.resolve(), case, False)
        verify(path, args.exe.resolve(), 'ok', True)
