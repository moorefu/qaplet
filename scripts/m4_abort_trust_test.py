# SPDX-License-Identifier: MIT
"""Check resistant cancellation and mutable trust inputs with a supplied Network CLI."""
import http.server
from pathlib import Path
import ssl
import sys
import tempfile
import threading

from m4_client_test import ROOT, invoke, server
from m4_tls_test import credentials


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(302 if self.path == '/to' else 200)
        if self.path == '/to':
            self.send_header('Location', '/')
        data = b'ok'
        if self.path == '/events':
            self.send_header('Content-Type', 'text/event-stream')
            data = b'data: ok\n\n'
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(data)


def suite(tool, work):
    credentials(work)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(work / 'leaf.pem', work / 'leaf.key')
    context.set_alpn_protocols(['http/1.1'])
    fixture = ROOT / 'tests/fixtures/network/abort-trust.mjs'
    with server(work) as base, http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler) as srv:
        srv.socket = context.wrap_socket(srv.socket, server_side=True)
        thread = threading.Thread(target=srv.serve_forever, args=(.05,))
        thread.start()
        try:
            secure = 'https://localhost:' + str(srv.server_port)
            result = invoke(work, tool, 'run', '--compat=node', fixture, '--', base, secure)
            if result.strip() != b'abort and trust passed':
                raise RuntimeError('Missing abort and trust receipt')
        finally:
            srv.shutdown()
            thread.join()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='abort-trust-') as tmp:
        suite(Path(sys.argv[1]).resolve(), Path(tmp))
