# SPDX-License-Identifier: MIT
"""A real loopback sender can burst beyond one peer's bounded reply queue."""
import base64
import hashlib
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile

from m4_ws_test import GUID


SERVER = """
const server = WebSocket.createServer(peer => {
  peer.onmessage = event => peer.send(event.data);
  peer.onclose = event => { console.log(event.wasClean ? 'clean' : 'unclean'); server.close(); };
});
server.listen(0, '127.0.0.1', () => console.log(server.address().port));
"""


def burst(port):
    key = base64.b64encode(os.urandom(16))
    proof = base64.b64encode(hashlib.sha1(key + GUID).digest())
    with socket.create_connection(("127.0.0.1", port), timeout=6) as conn, conn.makefile("rb") as stream:
        conn.sendall(b"GET / HTTP/1.1\r\nHost: localhost\r\nConnection: Upgrade\r\n"
                     b"Upgrade: websocket\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: " + key + b"\r\n\r\n")
        lines = [stream.readline(512) for _ in range(5)]
        if not lines[0].startswith(b"HTTP/1.1 101 ") or proof not in b"".join(lines) or lines[-1] != b"\r\n":
            raise ValueError("Upgrade failed")
        block = 65528
        header = b"\x82\x7e" + struct.pack(">H", block)
        wire = bytearray()
        for i in range(10):
            mask = os.urandom(4)
            wire += b"\x82\xfe" + header[2:] + mask + bytes(v ^ i for v in mask) * (block // 4)
        conn.sendall(wire)
        for i in range(10):
            if stream.read(4) != header or stream.read(block) != bytes([i]) * block:
                raise ValueError(f"wrong echo {i}")
        # Thousands of messages can share one receive even after pause().
        small = bytearray()
        expected = bytearray()
        for i in range(2049):
            mask = os.urandom(4)
            small += b"\x82\x81" + mask + bytes([(i & 255) ^ mask[0]])
            expected += bytes([130, 1, i & 255])
        mask = os.urandom(4)
        close = b"\x88\x82" + mask + bytes(a ^ b for a, b in zip(mask, b"\x03\xe8"))
        conn.sendall(small + close)
        if stream.read(len(expected)) != expected:
            raise ValueError("small frame burst")
        if stream.read(4) != b"\x88\x02\x03\xe8":
            raise ValueError("missing close reply")
        conn.shutdown(socket.SHUT_WR)


def main(tool):
    cmd = ([] if os.name == "nt" else ["/bin/bash"]) + [tool, "--timeout-ms", "9000",
                                                        "run", "--compat=node", "echo.mjs"]
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "echo.mjs").write_text(SERVER)
        with subprocess.Popen(cmd, cwd=tmp, stdout=subprocess.PIPE) as server:
            try:
                burst(int(server.stdout.readline()))
                if server.wait(timeout=6) or server.stdout.read().strip() != b"clean":
                    raise ValueError("echo server failed")
            finally:
                if server.poll() is None:
                    server.kill()
    print("ten 65528-byte binary frames, 2049 short frames and close passed")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
