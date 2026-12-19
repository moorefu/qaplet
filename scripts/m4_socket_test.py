# SPDX-License-Identifier: MIT
"""N4-08 public TCP and DNS checks for the optional M4 tool."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import select
import socket

from m4_client_test import ROOT, invoke

FIXTURE = ROOT / 'tests/fixtures/network/socket.mjs'
EXPECTED = b'queued:' + bytes(range(256)) * 512 + b':after-drain'


def echo(listener):
    connection, _ = listener.accept()
    with connection:
        connection.settimeout(10)
        received = bytearray()
        while block := connection.recv(16384):
            received.extend(block)
            if len(received) > len(EXPECTED):
                raise RuntimeError('Unexpected extra TCP bytes')
        # Only reply after FIN. A full close instead of a half-close loses this echo.
        if received != EXPECTED:
            raise RuntimeError(f'Wrong TCP payload at EOF ({len(received)} bytes)')
        connection.sendall(received)
        connection.shutdown(socket.SHUT_WR)


def suite(tool):
    for family, host in [(socket.AF_INET, '127.0.0.1'), (socket.AF_INET6, '::1')]:
        with socket.socket(family, socket.SOCK_STREAM) as listener:
            listener.bind((host, 0))
            listener.listen(1)
            listener.settimeout(10)
            port = listener.getsockname()[1]
            with ThreadPoolExecutor(max_workers=1) as pool:
                peer = pool.submit(echo, listener)
                output = invoke(ROOT, tool, 'run', '--compat=node', FIXTURE, '--', host, str(port))
                peer.result()
            if select.select([listener], [], [], 0)[0]:
                raise RuntimeError('Unexpected connection after DNS cancellation')
            if output.strip() != f'echo {host} {len(EXPECTED)}'.encode():
                raise RuntimeError(f'Missing or incorrect TCP receipt for {host}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tool', type=Path)
    suite(parser.parse_args().tool.resolve())
