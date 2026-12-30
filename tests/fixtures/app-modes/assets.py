# SPDX-License-Identifier: MIT
"""Check --assets on both ordinary and mode-enabled Installer builders."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile


def verify(cli):
    shell = [] if os.name == "nt" else ["bash"]
    tool = [*shell, cli.resolve(strict=True)]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "file").write_bytes(b"test")
        (root / "app").mkdir()
        (root / "app/main.mjs").write_text("console.log(1)", encoding="ascii")
        before = set(root.iterdir())

        def check(args, status, error):
            result = subprocess.run([*tool, *args], cwd=root, timeout=30, capture_output=True)
            if (result.returncode != status or result.stdout or result.stderr != error
                    or set(root.iterdir()) != before):
                raise ValueError((args, result.returncode, result.stderr[:250]))

        for args in [
            ["pack", "file", "--assets", "--mode", "gui", "-o", "assets.qap"],
            ["pack", "file", "--assets", "-o", "assets.qap", "--mode", "gui"],
            ["inspect", "name", "--assets", "--mode", "gui"],
            ["inspect", "name", "--assets", "--json", "--mode", "cli"],
            ["verify", "name", "--assets", "--mode", "gui"],
            ["verify", "name", "--assets", "--portable", "--mode", "service"],
        ]:
            check(args, 2, b"qaplet: INVALID_ARGUMENT\n")

        # Preserve the original worker's error bytes, including delegated failures.
        delegated = b"qaplet: qaplet: INVALID_ARGUMENT\n\n"
        check(["verify", "-bad.qjb", "--assets"], 1, delegated)
        check(["pack", "app", "--store", "file", "--entry", "-bad", "-o", "out.qjb"], 1, delegated)
        check(["pack", "-bad", "--assets", "-o", "assets.qap"], 1, b"qaplet: File operation failed\n")
        check(["pack", "file", "--assets", "-o", "--mode"], 1, b"qaplet: Expected output name assets.qap\n")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
    print("PASS standalone mode rejection, output values and prior non-mode errors")
