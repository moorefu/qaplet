# SPDX-License-Identifier: MIT
"""Local TLS fixture. Generate throwaway test credentials with OpenSSL on Ubuntu."""
from pathlib import Path
import argparse
import os
import socket
import ssl
import subprocess
import tempfile
import threading
import time

REQUEST = b"GET /hello HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n"
BODY = b'{"message":"hello, Qaplet"}'
REPLY = b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % len(BODY) + BODY


def credentials(root):
    def run(*args):
        subprocess.run(["openssl", *args], cwd=root, check=True, capture_output=True)
    key = ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes"]
    for name in ["issuer", "untrusted"]:
        run("req", "-x509", *key, "-keyout", name + ".key", "-out", name + ".pem",
            "-days", "1", "-subj", "/CN=Qaplet test " + name,
            "-addext", "basicConstraints=critical,CA:TRUE", "-addext", "keyUsage=critical,keyCertSign")
    run("req", "-new", *key, "-keyout", "leaf.key", "-out", "leaf.csr", "-subj", "/CN=localhost")
    (root / "ext").write_text("subjectAltName=DNS:localhost\nextendedKeyUsage=serverAuth\n")
    run("x509", "-req", "-in", "leaf.csr", "-CA", "issuer.pem", "-CAkey", "issuer.key",
        "-set_serial", "1", "-out", "leaf.pem", "-days", "1", "-extfile", "ext")


def exercise(root, exe, version, mode, name="localhost", issuer="issuer", chacha=False):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ctx.maximum_version = version
    ctx.load_cert_chain(root / "leaf.pem", root / "leaf.key")
    if chacha:
        ctx.set_ciphers("ECDHE-ECDSA-CHACHA20-POLY1305")
    ctx.set_alpn_protocols(["http/1.1"] if mode != "alpn" else ["h2"])
    names = []
    ctx.set_servername_callback(lambda conn, host, sslctx: names.append(host))
    received = []
    errors = []

    def serve():
        try:
            conn, _ = listener.accept()
            with conn:
                conn.settimeout(4)
                if mode in ("cancel", "deadline"):
                    time.sleep(0.6)
                    return
                with ctx.wrap_socket(conn, server_side=True) as tls:
                    if mode == "alpn":
                        received.append(tls.recv(256))
                        return
                    data = b""
                    while len(data) < len(REQUEST):
                        block = tls.recv(256)
                        if not block:
                            break
                        data += block
                    received.append(data)
                    if data != REQUEST or tls.selected_alpn_protocol() != "http/1.1":
                        return
                    tls.sendall(REPLY[:7])
                    tls.sendall(REPLY[7:])
                    if mode == "ok":
                        tls.unwrap().close()
        except OSError as error:
            errors.append(str(error))

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(5)
        thread = threading.Thread(target=serve)
        thread.start()
        cmd = [str(exe)] if os.name == "nt" else ["/bin/bash", str(exe)]
        proc = subprocess.run([*cmd, str(listener.getsockname()[1]), issuer + ".pem", name, mode],
                              cwd=root, capture_output=True, timeout=10)
        thread.join(6)
    print(version.name, mode, name, issuer, proc.stdout.split(b"\n")[0], flush=True)
    if proc.returncode or thread.is_alive():
        raise RuntimeError((proc.returncode, proc.stderr, errors))
    if mode not in ("deadline", "cancel") and names != [name]:
        raise RuntimeError(("SNI mismatch", names))
    if mode in ("cert", "alpn") and any(received):
        raise RuntimeError("Client sent application data without accepted identity and ALPN")
    if mode in ("ok", "limit", "truncated") and received != [REQUEST]:
        raise RuntimeError(("request mismatch", received))
    if chacha and b"CHACHA20-POLY1305" not in proc.stdout:
        raise RuntimeError("ChaCha20-Poly1305 was not negotiated")
    if mode == "ok" and (not proc.stdout.endswith(REPLY) or errors):
        raise RuntimeError(("stream mismatch", errors))


def suite(root, exe):
    for version in (ssl.TLSVersion.TLSv1_2, ssl.TLSVersion.TLSv1_3):
        exercise(root, exe, version, "ok")
        exercise(root, exe, version, "cert", name="wrong.invalid")
        exercise(root, exe, version, "cert", issuer="untrusted")
    exercise(root, exe, ssl.TLSVersion.TLSv1_2, "ok", chacha=True)
    for mode in ("alpn", "limit", "truncated", "deadline", "cancel"):
        exercise(root, exe, ssl.TLSVersion.TLSv1_3, mode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    opts = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        credentials(path)
        suite(path, opts.exe.resolve())
