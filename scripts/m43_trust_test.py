# SPDX-License-Identifier: MIT
"""Manual Network CLI check with throwaway CAs and a loopback HTTPS server."""
import argparse
from pathlib import Path
import ssl
import tempfile

from m4_client_test import ROOT, invoke, server
from m4_tls_test import credentials


def suite(tool, work):
    credentials(work)
    fixture = ROOT / 'tests/fixtures/network/trust.mjs'
    with server(work, ssl.TLSVersion.TLSv1_3) as base:
        output = invoke(work, tool, 'run', '--compat=node', fixture, '--', base)
        if output.strip() != b'TLS trust checks passed':
            raise RuntimeError('Missing TLS trust receipt')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tool', type=Path)
    parser.add_argument('--temp-root', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='m43-trust-', dir=args.temp_root) as tmp:
        suite(args.tool.resolve(), Path(tmp))
