# SPDX-License-Identifier: MIT
"""Real client checks using disposable local roots and loopback-only listeners."""
import argparse
import contextlib
import gzip
import hashlib
import http.server
import os
from pathlib import Path
import shutil
import ssl
import tempfile
import threading
import time

from m4_tls_test import credentials, BODY
from network_process import run_child
from network_observations import edge_receipt

ROOT = Path(__file__).resolve().parents[1]
RAW_PRESSURE_SIZE = 64 * 1024
RAW_PRESSURE_BLOCK = bytes(RAW_PRESSURE_SIZE)


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def handle(self):
        try:
            super().handle()
        except (ConnectionAbortedError, ConnectionResetError):
            # The pressure and ALPN refusal cases deliberately drop the loopback peer.
            self.close_connection = True

    def parse_request(self):
        # edges.mjs also uses this listener for a raw TCP write followed by
        # destroy on drain. Only the exact NUL block is a sink. Replying HTTP
        # 400 after the peer FIN races EPIPE in the HTTP server thread.
        if self.raw_requestline == RAW_PRESSURE_BLOCK:
            self.close_connection = True
            return False
        return super().parse_request()

    def log_message(self, *args):
        pass

    def do_POST(self):
        data = bytearray()
        if self.headers.get('Transfer-Encoding') == 'chunked':
            while True:
                n = int(self.rfile.readline(64), 16)
                data.extend(self.rfile.read(n))
                if self.rfile.read(2) != b'\r\n':
                    raise ValueError('bad delimiter')
                if not n:
                    break
        else:
            data.extend(self.rfile.read(int(self.headers.get('Content-Length', '0'))))
        self.send_response(200)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_PATCH = do_DELETE = do_PUT = do_POST

    def do_HEAD(self):
        self.send_response(200)
        self.send_header('Content-Length', '123')
        self.end_headers()

    def do_GET(self):
        path = self.server.files.get(self.path)
        if self.path == '/trickle':
            self.send_response(200)
            self.send_header('Content-Length', '30')
            self.end_headers()
            try:
                for _ in range(30):
                    self.wfile.write(b'x')
                    time.sleep(.025)
            except OSError:
                pass  # The client aborts after its absolute deadline.
            return
        if self.path == '/slow':
            time.sleep(.4)
            return
        if self.path == '/invalid':
            self.wfile.write(b'HTTP/1.1 200 OK\r\nContent-Length: 1\r\nContent-Length: 2\r\n\r\nxx')
            self.close_connection = True
            return
        if self.path == '/tiny':
            self.wfile.write(b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n'
                             + b'1\r\ny\r\n' * 9000 + b'0\r\n\r\n')
            self.close_connection = True
            return
        if self.path == '/chunk':
            self.wfile.write(b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n')
            for b in BODY:
                self.wfile.write(b'1\r\n' + bytes([b]) + b'\r\n')
            self.wfile.write(b'0\r\n\r\n')
            self.close_connection = True
            return
        data = BODY
        self.send_response(302 if self.path == '/to' else 200)
        if self.path == '/to':
            self.send_header('Location', '/hello')
            data = b''
        if self.path in ('/gzip', '/gzip-large'):
            if self.path == '/gzip-large':
                data = b'a' * (2 * 1024 * 1024)
            self.send_header('Content-Encoding', 'gzip')
            data = gzip.compress(data)
        self.send_header('Content-Length', str(path.stat().st_size if path else len(data)))
        if self.path != '/pool':
            self.send_header('Connection', 'close')
        self.send_header('X-Client-Port', str(self.client_address[1]))
        self.end_headers()
        if path:
            with path.open('rb') as source:
                shutil.copyfileobj(source, self.wfile)
        else:
            self.wfile.write(data)


@contextlib.contextmanager
def server(work, version=None, files=None, *, leaf='leaf.pem', protocol='http/1.1'):
    with http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler) as srv:
        srv.files = files or {}
        names = []
        if version:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.minimum_version = ctx.maximum_version = version
            ctx.load_cert_chain(work / leaf, work / 'leaf.key')
            ctx.set_alpn_protocols([protocol])
            ctx.set_servername_callback(lambda conn, host, sslctx: names.append(host))
            srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
        thread = threading.Thread(target=srv.serve_forever, args=(.05,))
        thread.start()
        try:
            yield ('https://localhost' if version else 'http://127.0.0.1') + ':' + str(srv.server_port)
            if version and 'localhost' not in names:
                raise RuntimeError('Missing expected SNI')
        finally:
            srv.shutdown()
            thread.join()


def invoke(root, exe, *args, ok=True, timeout=20):
    cmd = [] if os.name == 'nt' else ['/bin/bash']
    start = time.monotonic()
    p = run_child([*cmd, str(exe), *args], cwd=root, timeout=timeout)
    record = [exe.name, *args, p.returncode, round(time.monotonic()-start, 3)]
    stdout = p.stdout.decode(errors='replace').strip()
    stderr = p.stderr.decode(errors='replace').strip()
    if stdout:
        record.append(stdout)
    if stderr:
        record.append(stderr)
    print(*record, flush=True)
    if (ok and p.returncode) or (not ok and p.returncode != 1):
        raise RuntimeError('Unexpected client exit ' + str(p.returncode))
    if not ok and (b"TLS handshake or certificate verification failed" not in p.stderr or
                   b"hello, Qaplet" in p.stdout):
        raise RuntimeError("Wrong TLS failure")
    return p.stdout


def expired_leaf(root):
    # Some OpenSSL versions reject negative -days. Sign the same CSR with an
    # explicit past interval and check that expiration is the actual rejection.
    (root / 'serial').write_text('02\n', encoding='ascii')
    (root / 'index').touch()
    (root / 'issuer.cnf').write_text(
        '[ca]\ndefault_ca=test\n[test]\ncertificate=issuer.pem\nprivate_key=issuer.key\n'
        'database=index\nserial=serial\nnew_certs_dir=.\ndefault_md=sha256\n'
        'policy=local\n[local]\ncommonName=supplied\n', encoding='ascii')
    run_child(['openssl', 'ca', '-batch', '-config', 'issuer.cnf', '-notext',
               '-in', 'leaf.csr', '-out', 'expired.pem', '-extfile', 'ext',
               '-startdate', '200101000000Z', '-enddate', '200102000000Z'],
              cwd=root, check=True, timeout=20)
    verify = ['openssl', 'verify', '-CAfile', 'issuer.pem', '-purpose', 'sslserver',
              '-verify_hostname', 'localhost']
    result = run_child([*verify, 'expired.pem'], cwd=root, timeout=20)
    if not result.returncode or b'error 10 at 0 depth' not in result.stdout + result.stderr:
        raise RuntimeError('Expected an expired localhost leaf')


def suite(tool, root):
    credentials(root)
    expired_leaf(root)
    fixtures = ROOT / 'tests/fixtures/network'
    for name, receipt in [('read-ownership', b'read ownership ok'), ('clone-event', b'request and event ok')]:
        result = invoke(root, tool, 'run', '--compat=node', fixtures / (name + '.mjs'))
        if result.strip() != receipt:
            raise RuntimeError('Missing receipt for ' + name)
    for version in [None, ssl.TLSVersion.TLSv1_2, ssl.TLSVersion.TLSv1_3]:
        with server(root, version) as base:
            print('Transport', version.name if version else 'plain', flush=True)
            ca = ['issuer.pem'] if version else []
            args = ['run', '--compat=node', fixtures / 'client.mjs', '--', base]
            data = invoke(root, tool, *args, *ca)
            if b'hello, Qaplet' not in data or hashlib.sha512(b'abc').hexdigest().encode() not in data:
                raise RuntimeError('Wrong JSON or SHA-512')
            if version:
                invoke(root, tool, *args, 'untrusted.pem', ok=False)
                invoke(root, tool, *args[:-1], base.replace('localhost','127.0.0.1'), *ca, ok=False)
            invoke(root, tool, 'run', '--compat=node', ROOT / 'examples/http-client.mjs', '--', base+'/hello', *ca)
            edge_output = invoke(root, tool, 'run', '--compat=node', fixtures / 'edges.mjs', '--', base, *ca)
            expected_edges = edge_receipt(bool(ca))
            observed_edges = edge_output.decode(errors='replace').replace('\r\n', '\n')
            if observed_edges.endswith('\n'):
                observed_edges = observed_edges[:-1]
            if observed_edges != expected_edges:
                raise RuntimeError('Unexpected complete edge receipt')
            invoke(root, tool, 'run', '--compat=node', fixtures / 'agent.mjs', '--', base, *ca)

    for change in [{'leaf':'expired.pem'}, {'protocol':'h2'}]:
        with server(root, ssl.TLSVersion.TLSv1_3, **change) as base:
            print('Rejecting', change, flush=True)
            invoke(root, tool, 'run', '--compat=node', fixtures / 'client.mjs', '--', base, 'issuer.pem', ok=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tool', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        suite(args.tool.resolve(), Path(tmp))
