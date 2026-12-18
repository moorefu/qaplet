# SPDX-License-Identifier: MIT
"""Exercise the dispatch boundary with synthetic kits and no external commands."""
from contextlib import ExitStack, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import release_trial as trial

VERSION = "3.4.5-rc.7"
COMMIT = "ab" * 20
API = ["gh", "api", "--hostname", "github.com"]
ENDPOINT = "repos/moorefu/qaplet/actions/artifacts/456"
DATA = {"qaplet.com": b"cli", "commander.qjb": b"qjb", "my-app.com": b"ape"}


def record(data):
    return {"sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}


def kit(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in entries:
            archive.writestr(name, data)
    return buffer.getvalue()


class ReleaseTrial(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(redirect_stdout(io.StringIO()))
        directory = stack.enter_context(tempfile.TemporaryDirectory())
        stack.callback(os.chdir, Path.cwd())
        os.chdir(directory)
        self.path = Path("docs/releases") / ("v" + VERSION) / "trial.json"
        self.path.parent.mkdir(parents=True)
        self.zip = kit(DATA.items())
        self.manifest = dict(version=VERSION, source_commit=COMMIT, artifact_id=456, run_id=123,
                             archive=record(self.zip),
                             files={name: record(data) for name, data in DATA.items()})
        self.env = Path("env")
        stack.enter_context(patch.dict(os.environ, TRIAL_VERSION=VERSION, TRIAL_COMMIT=COMMIT,
                                     GITHUB_REPOSITORY_ID="42", GITHUB_ENV=str(self.env)))
        self.run = dict(id=123, repository_id=42, head_repository_id=42, head_sha=COMMIT)
        self.row = dict(id=456, expired=False, workflow_run=self.run)
        self.metadata = stack.enter_context(patch.object(trial.subprocess, "check_output"))
        self.fetch = stack.enter_context(patch.object(trial.subprocess, "run", side_effect=self.download))

    def download(self, command, stdout, check):
        self.assertTrue(check)
        self.assertEqual(command, [*API, ENDPOINT + "/zip"])
        stdout.write(self.zip)

    def dispatch(self):
        self.path.write_text(json.dumps(self.manifest), encoding="utf-8")
        archive = self.manifest["archive"]
        row = dict(digest="sha256:" + archive["sha256"], size_in_bytes=archive["size_bytes"])
        self.metadata.return_value = json.dumps({**row, **self.row}).encode()
        trial.main()

    def test_pinned_artifact(self):
        self.dispatch()
        self.metadata.assert_called_once_with([*API, ENDPOINT])
        self.assertEqual({p.name: p.read_bytes() for p in Path("supply").iterdir()}, DATA)
        self.assertEqual(dict(line.split("=") for line in self.env.read_text(encoding="utf-8").splitlines()),
                         dict(TRIAL_VERSION=VERSION, CLI_SHA=record(b"cli")["sha256"],
                              QJB_SHA=record(b"qjb")["sha256"], APP_SHA=record(b"ape")["sha256"]))

    def test_reject_bad_selection_before_fetch(self):
        for key, value in (("TRIAL_VERSION", "../main"), ("TRIAL_VERSION", "1.2.3\nBAD=1"),
                           ("TRIAL_COMMIT", "deadbeef"), ("TRIAL_COMMIT", "cd" * 20)):
            with self.subTest(value=value), patch.dict(os.environ, {key: value}), self.assertRaises(ValueError):
                self.dispatch()
        self.manifest["version"] = "3.4.5"
        with self.assertRaises(ValueError):
            self.dispatch()
        self.metadata.assert_not_called()

    def test_frozen_file_set_and_digest_syntax(self):
        files = self.manifest["files"]
        for name in DATA:
            with self.subTest(name=name), patch.dict(files[name], sha256="0" * 64), self.assertRaises(ValueError):
                self.dispatch()
        del files["my-app.com"]
        with self.assertRaises(ValueError):
            self.dispatch()
        self.path.write_text('{"version":"a","version":"b"}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            trial.main()
        self.metadata.assert_not_called()
        self.fetch.assert_not_called()

    def test_require_frozen_manifest_and_numeric_ids(self):
        with self.assertRaises(FileNotFoundError):
            trial.main()
        for key, value in (("run_id", True), ("artifact_id", 0), ("artifact_id", "456/zip"),
                           ("url", "https://example.invalid")):
            with self.subTest(key=key), patch.dict(self.manifest, {key: value}), self.assertRaises(ValueError):
                self.dispatch()
        self.metadata.assert_not_called()

    def test_wrong_artifact_origin_or_metadata(self):
        for target, key, value in (
                (self.row, "id", 999), (self.row, "expired", True), (self.row, "size_in_bytes", 1),
                (self.row, "digest", "sha256:" + "ab" * 32), (self.run, "id", 321),
                (self.run, "repository_id", 99), (self.run, "head_repository_id", 99),
                (self.run, "head_sha", "cd" * 20)):
            with self.subTest(key=key), patch.dict(target, {key: value}), self.assertRaisesRegex(ValueError, "origin"):
                self.dispatch()
        self.fetch.assert_not_called()
        self.assertFalse(self.env.exists())

    def test_wrong_archive_despite_matching_metadata(self):
        self.zip = self.zip[:-1] + bytes([self.zip[-1] ^ 1])
        with self.assertRaisesRegex(ValueError, "artifact.zip"):
            self.dispatch()
        self.assertFalse(Path("supply").exists())
        self.assertFalse(self.env.exists())

    def test_unexpected_members(self):
        self.zip = kit([*DATA.items(), ("../ignored", b"unused")])
        self.manifest["archive"] = record(self.zip)
        with self.assertRaisesRegex(ValueError, "exactly"):
            self.dispatch()
        self.assertFalse(Path("ignored").exists())
        self.assertFalse(self.env.exists())

    def test_matching_zip_cannot_authorize_changed_missing_or_duplicate_member(self):
        for name in DATA:
            others = [(key, data) for key, data in DATA.items() if key != name]
            for extras in ([], [(name, b"bad")], [(name, DATA[name])] * 2):
                with self.subTest(name=name, extras=extras), warnings.catch_warnings():
                    warnings.filterwarnings("ignore", message="Duplicate name")
                    self.zip = kit(others + extras)
                    self.manifest["archive"] = record(self.zip)
                    with tempfile.TemporaryDirectory() as temp, ExitStack() as cleanup:
                        cleanup.callback(os.chdir, Path.cwd())
                        os.chdir(temp)
                        self.path.parent.mkdir(parents=True)
                        with self.assertRaisesRegex(ValueError, name):
                            self.dispatch()
                        self.assertFalse(self.env.exists())

    def test_manual_main_only_and_windows_contract(self):
        workflow = (ROOT / ".github/workflows/portable-preview.yml").read_text(encoding="utf-8")
        spec = json.loads(workflow)
        self.assertEqual(set(spec["on"]), {"workflow_dispatch"})
        self.assertEqual(spec["permissions"], {"contents": "read", "actions": "read"})
        job = spec["jobs"]["offline"]
        self.assertEqual(job["runs-on"], "windows-2022")
        guard, checkout, _, supply, trial = job["steps"]
        self.assertIn("refs/heads/main", guard["run"])
        self.assertEqual(checkout["with"], {"ref": "${{ github.sha }}", "persist-credentials": False})
        self.assertEqual(supply["run"], "python scripts/release_trial.py")
        self.assertEqual(trial["run"], "./scripts/release_trial.ps1")
        workflow = (ROOT / trial["run"]).read_text(encoding="utf-8")
        required = ["Get-NetFirewallProfile", "Confirm-Bytes $image $digest", "New-NetFirewallRule",
                    "Get-NetFirewallRule", "qaplet $env:TRIAL_VERSION", "@('compile',$package",
                    "Confirm-Bytes $built $env:APP_SHA", "HELLO QAPLET!", "required option", "ENOENT",
                    "Remove-NetFirewallRule"]
        positions = [workflow.index(item) for item in required]
        self.assertEqual(positions, sorted(positions))


if __name__ == "__main__":
    unittest.main()
