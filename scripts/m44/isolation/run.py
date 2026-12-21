# SPDX-License-Identifier: MIT
"""Run short isolation checks against supplied Ubuntu-built artifacts."""
import argparse
import hashlib
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from m4_client_test import invoke


def check(exe, receipt, *args):
    print(exe, hashlib.sha256(exe.read_bytes()).hexdigest(), flush=True)
    if invoke(ROOT, exe, *args, timeout=20).strip() != receipt:
        raise RuntimeError(f'Missing or unexpected receipt for {exe}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kit', type=Path, help='Network preview directory with native probes')
    parser.add_argument('host', type=Path, help='isolation.com linked against the supplied SDK')
    args = parser.parse_args()
    kit = args.kit.resolve()
    check(args.host.resolve(),
          b'M4.4 concurrent SDK owners, GC, heap limit, cancellation and late retirement: pass',
          (HERE / 'owners.mjs').relative_to(ROOT))
    check(kit / 'probes/test-dns_work.com', b'M4 DNS WorkPool and Loop: pass')
    tool = kit / 'qaplet-one.com'
    check(tool, b'read ownership ok', 'run', '--compat=node',
          'tests/fixtures/network/read-ownership.mjs')
    check(tool, b'pending cancellation ok', 'run', '--compat=node', (HERE / 'cancel.mjs').relative_to(ROOT))


if __name__ == '__main__':
    main()
