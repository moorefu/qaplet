# SPDX-License-Identifier: MIT
"""Git-writing contracts run only against an independent temporary clone."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from dev_execution import verify_private_clone


def isolated_git_module():
    """Cover Git invoked indirectly by the code under test and restore the parent afterwards."""
    clean = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    clean.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
    scope = patch.dict(os.environ, clean, clear=True)
    scope.start()
    unittest.addModuleCleanup(scope.stop)


def verify_clone(target):
    require_isolation()
    verify_private_clone(target, os.environ)


def require_isolation():
    settings = {k.upper(): v for k, v in os.environ.items() if k.upper().startswith("GIT_")}
    if settings != {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}:
        raise ValueError("Git fixture environment has not been isolated")


def fixture_clone(target):
    """Use an empty local seed even when a test has written files before Git setup."""
    require_isolation()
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


def modified_file_change(path, event):
    from types import SimpleNamespace
    from ci_tiers import decision
    # Model raw Git plumbing here. test_ci_docs_routing exercises real temporary repositories.
    pull = event == "pull_request"
    ref = "refs/pull/1/merge" if pull else "refs/heads/main"
    args = SimpleNamespace(event_name=event, ref=ref, changed_paths=None, semantic=True)
    base, head = "a" * 40, "b" * 40
    payload = dict(before=base, after=head, repository={"default_branch": "main"},
                   pull_request={"base": {"sha": base}, "head": {"sha": head}})
    raw = f":100644 100644 {'1' * 40} {'2' * 40} M\0{path}\0".encode()
    with patch("ci_tiers.git_read", side_effect=[base.encode(), raw] if pull else [raw]):
        change = decision(args, payload, head)
    return change
