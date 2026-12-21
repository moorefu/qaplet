# SPDX-License-Identifier: MIT
"""Consume a local Ubuntu build on native Windows x64."""
import hashlib
import os
from pathlib import Path
import platform
import subprocess
import sys

root = Path(sys.argv[1]).resolve()
exe = root / "tls.com"
if os.name != "nt" or platform.machine().upper() != "AMD64":
    raise SystemExit(77)
digest = hashlib.sha256(exe.read_bytes()).hexdigest()
if (root / "binaries.sha256").read_text().strip() != digest + "  tls.com":
    raise SystemExit("APE digest mismatch")
print(platform.platform(), platform.machine(), digest, flush=True)
for args, marker in [([], "PASS TLS IOCP cancel and final drain"),
                     (["--wrong-host"], "PASS hostname rejection")]:
    result = subprocess.run([str(exe), *args], cwd=root, timeout=10, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(result.stdout, end="", flush=True)
    if result.returncode or not result.stdout.rstrip().endswith(marker):
        raise SystemExit(f"failed {args} status={result.returncode}")
if hashlib.sha256(exe.read_bytes()).hexdigest() != digest:
    raise SystemExit("APE changed during execution")
