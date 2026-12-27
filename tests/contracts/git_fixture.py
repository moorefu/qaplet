# SPDX-License-Identifier: MIT
"""Git-writing contracts run only against an independent temporary clone."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


def isolated_git_module():
    """Cover Git invoked indirectly by the code under test and restore the parent afterwards."""
    clean = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    clean.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
    scope = patch.dict(os.environ, clean, clear=True)
    scope.start()
    unittest.addModuleCleanup(scope.stop)


def verify_clone(target):
    root = target.resolve(strict=True)
    git_dir = root / ".git"
    if not git_dir.is_dir() or git_dir.is_symlink() or (git_dir / "objects/info/alternates").exists():
        raise ValueError("Git fixture must own its metadata and objects")
    observed = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "--path-format=absolute", "--show-toplevel",
         "--absolute-git-dir", "--git-common-dir", "--git-path", "index", "--git-path", "objects"],
        text=True, timeout=15)
    paths = [Path(line).resolve() for line in observed.splitlines()]
    if paths != [root, git_dir, git_dir, git_dir / "index", git_dir / "objects"]:
        raise ValueError("Git fixture paths escaped the temporary checkout")


def fixture_clone(target):
    """Use an empty local seed even when a test has written files before Git setup."""
    settings = {k.upper(): v for k, v in os.environ.items() if k.upper().startswith("GIT_")}
    if settings != {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}:
        raise ValueError("Git fixture environment has not been isolated")
    target.mkdir(parents=True, exist_ok=True)
    if target.is_symlink() or (target / ".git").exists():
        raise ValueError("Git fixture requires a new directory")
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        seed = Path(tmp) / "empty"
        clone = Path(tmp) / "clone"
        for args in (["init", "-q", "--bare", "-b", "master", str(seed)],
                     ["clone", "--no-local", "--quiet", "--no-checkout", str(seed), str(clone)],
                     ["-C", str(clone), "remote", "remove", "origin"]):
            subprocess.run(["git", *args], check=True, capture_output=True, timeout=15)
        (clone / ".git").rename(target / ".git")
    verify_clone(target)
