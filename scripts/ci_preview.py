#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and test the opt-in Crypto and Installer previews on the Ubuntu supplier."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
INPUTS = {"src/node_crypto.js", "src/node_crypto_source.h", "scripts/embed_builtins.py",
          "src/builtins.json", "tests/contracts/test_embed_builtins.py",
          "tests/fixtures/node-crypto/hash.mjs", "tests/fixtures/node-crypto/aliases.cjs",
          "tests/fixtures/node-crypto/vectors.mjs", "tests/fixtures/node-crypto/crypto.cjs",
          "tests/fixtures/node-crypto/subset.cjs"}
NATIVE = {"src/crypto_sha256.c", "src/crypto_sha256.h", "src/node_crypto.c", "src/node_crypto.h",
          "src/builtin_factory.h", "tests/native/builtin_factory.c", "tests/oracle/crypto-factory.mjs"}
DIRECTORY = "tests/fixtures/node-crypto"
ABC = hashlib.sha256(b'abc').hexdigest()
APPS = {'hash.mjs.com': ABC, 'aliases.cjs.com': ABC,
        'vectors.mjs.com': 'sha256 TypeError TypeError', 'subset.cjs.com': 'sha256 subset'}


def installer_input(path):
    return path.startswith(("src/install_", "src/installer", "examples/onedir-bootstrap/",
                            "tests/fixtures/installer/", "tests/fixtures/node-fsync/")) or path in {
        "scripts/qjb_preview.py", "scripts/capabilities.py",
        "scripts/installer_smoke.py", "scripts/installer_deps.py", "scripts/ci_preview.py",
        "toolchains/installer-deps.lock.json", "tests/fixtures/modules/runtime-usage.mjs",
        "tests/contracts/test_installer_preview.py",
    }


def prepare_sources(cache):
    """Explicit acquisition in the CI supplier only. The builder stays offline."""
    from installer_deps import LOCK
    lock = json.loads(LOCK.read_bytes())
    for name, project in (("xz", "tukaani-project/xz"), ("libarchive", "libarchive/libarchive")):
        spec = lock[name]
        version = spec["version"]
        stem = f"{name}-{version}"
        filename = stem + ".tar.gz"
        target = cache / "sources" / stem / filename
        url = f"https://github.com/{project}/releases/download/v{version}/{filename}"
        if spec["url"] != url or not version.replace(".", "").isdigit():
            raise ValueError("Unexpected Installer source: " + name)
        def verify(archive):
            if (archive.stat().st_size != spec["size_bytes"] or
                    hashlib.sha256(archive.read_bytes()).hexdigest() != spec["sha256"]):
                raise ValueError("Installer source mismatch: " + name)

        if target.exists():
            verify(target)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            candidate = Path(tmp) / filename
            subprocess.run(["curl", "--proto", "=https", "--proto-redir", "=https", "-fsSL",
                            "--retry", "2", "--max-filesize", str(spec["size_bytes"]),
                            "-o", candidate, url], check=True, timeout=180)
            verify(candidate)
            candidate.replace(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True, choices=("targeted", "functional", "native", "extended"))
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    missing = sorted(path for path in INPUTS | NATIVE if not (ROOT / path).is_file())
    if missing:
        parser.error("Missing preview inputs: " + ", ".join(missing))

    # The complete M0 check already runs the contract suite outside targeted feedback.
    if args.mode == "targeted":
        suite = unittest.defaultTestLoader.discover(str(ROOT / "tests/contracts"), pattern="test_embed_builtins.py")
        if not suite.countTestCases() or not unittest.TextTestRunner().run(suite).wasSuccessful():
            parser.error("Embedded factory contracts failed or missing")
    installer = os.environ.get("QAPLET_INSTALLER_REQUIRED") == "true"
    if installer:
        from workflow_support import workspace
        prepare_sources(Path(workspace(ROOT)["cache_root"]))
    profile = "--installer" if installer else "--node-crypto"
    subprocess.run([sys.executable, "scripts/qjb_preview.py", "build", profile, "--check-builtins",
                    "-o", args.output], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
