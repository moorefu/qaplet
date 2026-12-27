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
from dev_execution import child_environment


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

    def test_alternate_store_is_not_an_independent_clone(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fixture_clone(root)
            alternate = root / ".git/objects/info/alternates"
            alternate.parent.mkdir(exist_ok=True)
            alternate.write_bytes(b"")
            with self.assertRaises(ValueError):
                verify_clone(root)
