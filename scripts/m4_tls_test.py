# SPDX-License-Identifier: MIT
"""Local TLS fixture. Generate throwaway test credentials with OpenSSL on Ubuntu."""
from pathlib import Path
import argparse
import base64
import hashlib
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


def exercise(root, exe, version, mode, name="localhost", issuer="issuer", chacha=False,
             reply=REPLY, digest=None, expected=0):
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
                    while len(data) < len(request):
                        block = tls.recv(256)
                        if not block:
                            break
                        data += block
                    received.append(data)
                    if data != request or tls.selected_alpn_protocol() != "http/1.1":
                        return
                    tls.sendall(reply[:7])
                    tls.sendall(reply[7:])
                    if mode in ("ok", "archive"):
                        tls.unwrap().close()
        except OSError as error:
            errors.append(str(error))

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        request = REQUEST if mode != "archive" else (
            b"GET /commander/-/commander-15.0.0.tgz HTTP/1.1\r\n"
            b"Host: localhost:%d\r\nConnection: close\r\n\r\n" % port)
        listener.listen(1)
        listener.settimeout(5)
        thread = threading.Thread(target=serve)
        thread.start()
        cmd = [str(exe)] if os.name == "nt" else ["/bin/bash", str(exe)]
        proc = subprocess.run([*cmd, str(port), issuer + ".pem", name, mode,
                               *([digest] if digest else [])],
                              cwd=root, capture_output=True, timeout=10)
        thread.join(6)
    print(version.name, mode, name, issuer, proc.stdout.split(b"\n")[0], flush=True)
    # This private APE uses the Cosmopolitan CRT directly. On Windows the
    # process returns a wait status, unlike the public CLI's WinMain wrapper.
    expected_status = expected << 8 if os.name == "nt" else expected
    if proc.returncode != expected_status or thread.is_alive():
        raise RuntimeError((proc.returncode, proc.stderr, errors))
    if mode not in ("deadline", "cancel") and names != [name]:
        raise RuntimeError(("SNI mismatch", names))
    if mode in ("cert", "alpn") and any(received):
        raise RuntimeError("Client sent application data without accepted identity and ALPN")
    if mode in ("ok", "limit", "truncated", "archive") and received != [request]:
        raise RuntimeError(("request mismatch", received))
    if chacha and b"CHACHA20-POLY1305" not in proc.stdout:
        raise RuntimeError("ChaCha20-Poly1305 was not negotiated")
    if mode == "ok" and (not proc.stdout.endswith(REPLY) or errors):
        raise RuntimeError(("stream mismatch", errors))

    if mode == "archive":
        status, nl, body = proc.stdout.partition(b"\n")
        if errors or not nl or not status.startswith(b"status=0 tls=0 verify=0 ") or (expected and body):
            raise RuntimeError(("archive transfer mismatch", errors))
        return body


def commander(root, exe, cache, output):
    import npm_inputs
    record = npm_inputs.read_lock(npm_inputs.LOCK)["packages"]["commander"]["archive"]
    data = npm_inputs.original(cache / record["file"], record["size_bytes"])
    digest = base64.b64decode(record["integrity"].removeprefix("sha512-"), validate=True).hex()
    if hashlib.sha512(data).hexdigest() != digest or hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise RuntimeError("Commander fixture differs from lock")
    header = b"HTTP/1.1 200 OK\r\nContent-Type: application/octet-stream\r\n"
    length = b"Content-Length: %d\r\n" % len(data)
    reply = header + length + b"\r\n" + data

    def get(message, code):
        return exercise(root, exe, ssl.TLSVersion.TLSv1_3, "archive",
                        reply=message, digest=digest, expected=code)

    for bad in (reply[:-1], reply + b"x", reply.replace(b"200 OK", b"404 Missing", 1),
                header + b"\r\n" + data, header + length + length.lower() + b"\r\n" + data,
                header + b"Transfer-Encoding: chunked\r\n" + length + b"\r\n" + data,
                header + b"Content-Length: 9999999999999999999999999999\r\n\r\n"):
        get(bad, 41)
    get(reply[:-1] + bytes([reply[-1] ^ 1]), 42)
    fetched = get(reply, 0)
    if fetched != data:
        raise RuntimeError("Commander body mismatch")
    output.mkdir()
    with (output / record["file"]).open("xb") as stream:
        stream.write(fetched)
    print("Verified local HTTPS", record["file"], len(fetched), record["sha256"])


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
    parser.add_argument("--commander-cache", type=Path, help="Serve locked input over loopback TLS")
    parser.add_argument("--received", type=Path, help="New directory for the verified archive")
    opts = parser.parse_args()
    if bool(opts.commander_cache) != bool(opts.received):
        parser.error("pass both --commander-cache and --received")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        credentials(path)
        if opts.commander_cache:
            commander(path, opts.exe.resolve(), opts.commander_cache, opts.received)
        else:
            suite(path, opts.exe.resolve())
