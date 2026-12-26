# SPDX-License-Identifier: MIT
"""Compare HTTP Upgrade and the locked ws round trip on Node and a supplied Network CLI."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests/fixtures/network"
sys.path.insert(0, str(ROOT / "scripts/m43/npm"))
from inputs import materialize


def run(label, command, cwd, entry, expected):
    print(label, entry, flush=True)
    result = subprocess.run([*command, entry], cwd=cwd, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=15)
    if result.returncode or result.stdout.strip() != expected:
        raise RuntimeError(f"{label} {entry} exit={result.returncode} "
                           f"stdout={result.stdout!r} stderr={result.stderr!r}")
    print(expected.decode(), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True, help="offline M4.3 npm archive directory")
    parser.add_argument("--temp-root", type=Path, required=True)
    parser.add_argument("--node", default="node")
    parser.add_argument("--cli", type=Path, help="also run the supplied Network CLI")
    args = parser.parse_args()
    commands = [("Node", [args.node, "--no-addons"])]
    if args.cli:
        loader = [] if os.name == "nt" else ["/bin/bash"]
        commands.append(("Qaplet", [*loader, str(args.cli.resolve()), "run", "--compat=node"]))
    with tempfile.TemporaryDirectory(dir=args.temp_root, prefix="upgrade-") as tmp:
        cwd = Path(tmp) / "source"
        packages = materialize(args.cache, cwd, "ws")
        print("Offline packages", packages, flush=True)
        checks = [("upgrade.mjs", b"HTTP upgrade ownership passed"),
                  ("upgrade-ws.mjs", b"ws upgrade round trip passed")]
        for entry, _ in checks:
            shutil.copyfile(FIXTURES / entry, cwd / entry)
        for label, command in commands:
            for entry, expected in checks:
                run(label, command, cwd, entry, expected)


if __name__ == "__main__":
    main()
