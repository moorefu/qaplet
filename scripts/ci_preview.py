#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and test the opt-in Node crypto preview on the Ubuntu supplier."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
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
    subprocess.run([sys.executable, "scripts/qjb_preview.py", "build", "--node-crypto", "--check-builtins",
                    "-o", args.output], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
