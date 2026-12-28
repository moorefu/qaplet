# SPDX-License-Identifier: MIT
"""Regression for the frozen SDK test touching a different checkout via Git's environment."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from git_fixture import fixture_clone, isolated_git_module as setUpModule, verify_clone

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from dev_execution import child_environment, record_command


def snapshot(repo):
    return {p.relative_to(repo): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in repo.rglob("*") if p.is_file()}


class GitIsolation(unittest.TestCase):
    def test_poisoned_frozen_sdk_test_preserves_outside_checkout(self):
        with tempfile.TemporaryDirectory() as home:
            outside, inner = Path(home) / "outside", Path(home) / "target"
            fixture_clone(outside)
            fixture_clone(inner)
            metadata = outside / ".git"
            for marker in ("committed", "staged", "unstaged"):
                (outside / "marker").write_text(marker, encoding="utf-8")
                if marker != "unstaged":
                    subprocess.run(["git", "-C", str(outside), "add", "marker"], check=True)
                if marker == "committed":
                    subprocess.run(["git", "-C", str(outside), "-c", "user.name=Outside",
                                    "-c", "user.email=outside@example.invalid", "commit", "-qm", marker], check=True)
            (outside / "untracked").write_bytes(b"not staged")
            before = snapshot(outside)
            poison = dict(GIT_DIR=str(metadata), GIT_COMMON_DIR=str(metadata), GIT_WORK_TREE=str(outside),
                          GIT_INDEX_FILE=str(metadata / "index"), GIT_OBJECT_DIRECTORY=str(metadata / "objects"),
                          GIT_ALTERNATE_OBJECT_DIRECTORIES=str(metadata / "objects"), GIT_CONFIG_COUNT="1",
                          GIT_CONFIG_KEY_0="core.worktree", GIT_CONFIG_VALUE_0=str(outside))
            with patch.dict(os.environ, poison):
                self.assertTrue(poison.keys().isdisjoint(child_environment(home)))
                report = Path(home) / "context.json"
                subprocess.run([sys.executable, "-B", str(HERE.parents[1] / "scripts/dev.py"), "context",
                                "--repo", str(inner), "--report", str(report)], check=True, capture_output=True)
                self.assertEqual(Path(json.loads(report.read_bytes())["context"]["checkout"]), inner.resolve())
                with self.assertRaises(ValueError):
                    fixture_clone(Path(home) / "refused")
                case = "test_workflow_retro.ExecutionContract.test_frozen_source_uses_committed_bytes_and_refuses_mutated_supplier"
                child = subprocess.run([sys.executable, "-B", "-m", "unittest", case], cwd=HERE,
                                       capture_output=True, text=True, timeout=90)
                self.assertEqual(child.returncode, 0, child.stderr)
                self.assertIn("Ran 1 test", child.stderr)
                self.assertNotIn("skipped", child.stderr)
            self.assertEqual(snapshot(outside), before)

    def test_subprocesses_ignore_global_hooks_and_trace_destinations(self):
        with tempfile.TemporaryDirectory() as home:
            root = Path(home)
            repo = root / "clone"
            fixture_clone(repo)
            hooks = root / "hooks"
            hooks.mkdir()
            hook = hooks / "pre-commit"
            hook.write_bytes(b"#!/bin/sh\necho ran >../unexpected-hook\nexit 1\n")
            hook.chmod(0o700)
            (root / ".gitconfig").write_text("[core]\n\thooksPath = ../hooks\n", encoding="utf-8")
            trace = root / "unexpected-trace"
            poisoned = dict(HOME=home, USERPROFILE=home, XDG_CONFIG_HOME=home,
                            GIT_TRACE=str(trace), GIT_TRACE2_EVENT=str(trace))
            # The disposable home really does supply a hook setting without isolation.
            control = dict(os.environ, HOME=home, USERPROFILE=home, XDG_CONFIG_HOME=home)
            del control["GIT_CONFIG_GLOBAL"]
            self.assertEqual(subprocess.check_output(["git", "config", "--get", "core.hooksPath"],
                                                     cwd=repo, env=control, text=True).strip(), "../hooks")
            with patch.dict(os.environ, poisoned):
                subprocess.run([sys.executable, "-B", str(HERE.parents[1] / "scripts/dev.py"), "context",
                                "--repo", str(repo), "--report", str(root / "info.json")],
                               check=True, capture_output=True, timeout=30)
                self.assertFalse(trace.exists())
                env = child_environment(root)
                self.assertEqual(env["GIT_CONFIG_GLOBAL"], os.devnull)
                self.assertEqual(env["GIT_CONFIG_NOSYSTEM"], "1")
                record_command({"commands": []}, root, "write",
                               ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                                "commit", "--allow-empty", "-qm", "check"], 15, repo, env)
            self.assertFalse((root / "unexpected-hook").exists())
            self.assertFalse(trace.exists())

    def test_alternate_store_is_not_an_independent_clone(self):
        for name in ("alternates", "http-alternates"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                fixture_clone(root)
                alternate = root / ".git/objects/info" / name
                alternate.parent.mkdir(exist_ok=True)
                alternate.write_bytes(b"")
                with self.assertRaises(ValueError):
                    verify_clone(root)

    def test_private_snapshot_refuses_hardlinks_and_retained_remotes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "fixture"
            fixture_clone(repo)
            alias = root / "other-config"
            os.link(repo / ".git/config", alias)
            with self.assertRaisesRegex(ValueError, "Linked Git metadata"):
                verify_clone(repo)
            alias.unlink()
            verify_clone(repo)
            subprocess.run(["git", "-C", str(repo), "remote", "add", "origin", str(root / "unused")],
                           check=True, timeout=15)
            with self.assertRaisesRegex(ValueError, "disconnected"):
                verify_clone(repo)
