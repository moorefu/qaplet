# SPDX-License-Identifier: MIT
"""Check a portable Installer builder compiled without --app-modes."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def verify(cli):
    shell = [] if os.name == "nt" else ["bash"]
    tool = [*shell, cli.resolve(strict=True)]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "app").mkdir()
        (root / "app/main.mjs").write_text("console.log('ok')", encoding="ascii")
        (root / "input").write_bytes(b"inside")
        (root / "--mode").write_bytes(b"outside")

        def run(*args):
            return subprocess.run([*tool, *args], cwd=root, timeout=30, capture_output=True)

        before = set(root.iterdir())
        for verb, options in [
            ("compile", ["missing", "--mode", "gui"]),
            ("compile", ["input", "--mode", "service"]),
            ("compile", ["input", "--entry", "main.mjs", "--mode", "cli"]),
            ("compile", ["input", "--external", "--mode", "--entry", "main.mjs", "--mode", "gui"]),
            ("compile", ["input", "--mode"]),
            ("pack", ["input", "--mode", "gui"]),
        ]:
            result = run(verb, "app", "--store", *options, "-o", "out.qjb")
            if (result.returncode != 2 or result.stdout or result.stderr.splitlines() != [b"qaplet: INVALID_ARGUMENT"]
                    or set(root.iterdir()) != before):
                raise ValueError((verb, options, result.returncode, result.stderr[:250]))

        # Keep child errors as STORE errors and accept literal file names in value positions.
        invalid = run("compile", "app", "--store", "input", "--entry", "-bad", "-o", "bad.com")
        if invalid.returncode != 1 or b"INVALID_ARGUMENT" not in invalid.stderr or set(root.iterdir()) != before:
            raise ValueError("Unexpected delegated pack result")
        run("compile", "app", "--store", "--mode", "-o", "app.com").check_returncode()
        run("verify", "app.com", "--assets").check_returncode()


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
    print("PASS ordinary builder mode rejection, delegated failures and literal STORE paths")
