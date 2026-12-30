# SPDX-License-Identifier: MIT
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import preview_supplier as stage
from preview_tag import offline_original


def digest(data):
    return hashlib.sha256(data).hexdigest()


class PreviewSupplier(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.root = self.temp / "approved-preview"
        self.now = datetime(2026, 11, 1, tzinfo=timezone.utc)
        self.manifest = dict(release_commit="a"*40, replays={})
        self.inputs = {}
        self.expected = {}
        for run, key, roles in (("32", "qualification_result", ["m3-ubuntu-sdk", "offline-trial"]),
                                ("33", "main_push", ["portable-supply"])):
            self.manifest[key] = dict(source=dict(run_id=run, attempt="1", repository=stage.REPOSITORY, commit="a"*40))
            originals = {}
            self.manifest["replays"][run] = dict(originals=originals)
            for role in ["verification-plan", "evidence-bundle", *roles]:
                name = f"{role}-{'a'*40}-1"
                payload = (run + role).encode()
                number = len(self.inputs) + 51
                expiry = "2026-11-02T00:00:00Z"
                originals[role] = dict(artifact_id=number, sha256=digest(payload), expires_at=expiry)
                self.inputs[number] = dict(id=number, name=name, digest="sha256:"+digest(payload),
                                           expired=False, expires_at=expiry, size_in_bytes=len(payload),
                                           workflow_run=dict(id=int(run), head_sha="a"*40))
                self.expected[self.root / "ci" / run / (name + ".zip")] = payload
        self.catalog = dict(artifacts=[self.inputs[54]])
        path = "ci/attempts/32-1/32-artifacts.json"
        catalog = json.dumps(self.catalog).encode()
        self.manifest["evidence_inventory"] = {path: digest(catalog)}
        self.trial = self.manifest["replays"]["32"]["originals"].pop("offline-trial")
        raw = json.dumps(self.manifest).encode()
        admission = json.dumps(dict(original_release_manifest_sha256=digest(raw), release_commit="a"*40)).encode()
        self.pin = digest(admission)
        self.packet = self.temp / "packet.zip"
        with zipfile.ZipFile(self.packet, "x") as z:
            z.writestr("PREVIEW-ADMISSION.json", admission)
            z.writestr("RELEASE-MANIFEST.json", raw)
            z.writestr(path, catalog)
        archive = self.packet.read_bytes()
        self.origin = dict(repository="moorefu/test-private", repository_id=17, workflow_id=15,
                           commit="f"*40, sha256=digest(archive))
        self.run = dict(id=12, repository=dict(id=17, full_name=self.origin["repository"], private=True),
                        event="workflow_dispatch", head_branch="main", head_sha="f"*40, workflow_id=15,
                        path=".github/workflows/preview-supplier.yml", run_attempt=1, status="completed",
                        conclusion="success")
        self.artifact = dict(id=44, workflow_run=dict(id=12, repository_id=17, head_repository_id=17,
                                                      head_sha="f"*40), name="preview-"+self.pin, expired=False,
                             expires_at="2026-11-02T00:00:00Z", digest="sha256:"+digest(archive),
                             size_in_bytes=len(archive))
        env = patch.dict(os.environ, QAPLET_PREVIEW_RUN_ID="12", QAPLET_PREVIEW_ARTIFACT_ID="44",
                         QAPLET_PREVIEW_ORIGIN=json.dumps(self.origin), GITHUB_SHA="a"*40, GITHUB_RUN_ID="9")
        self.addCleanup(env.stop)
        env.start()

    def stage_packet(self):
        with patch.object(stage, "metadata", side_effect=[self.run, self.artifact]), \
                patch.object(stage.ci_evidence, "acquire", return_value=self.packet) as acquire:
            stage.supplier(self.root, self.pin, self.now)
        item = acquire.call_args.args[0]
        self.assertEqual(item["archive"]["sha256"], self.origin["sha256"])
        self.assertEqual(item["archive"]["reference"], "https://api.github.com/repos/moorefu/test-private/actions/artifacts/44/zip")

    def test_separate_supplier_and_verified_originals(self):
        self.stage_packet()

        def cached(item, directory, *_):
            expected = self.expected[directory / (item["name"] + ".zip")]
            self.assertEqual(item["archive"]["sha256"], digest(expected))
            self.assertEqual(item["archive"]["reference"],
                             f"https://api.github.com/repos/moorefu/qaplet/actions/artifacts/{item['id']}/zip")
            path = directory / "download"
            path.write_bytes(expected)
            return path

        with patch.object(stage, "metadata", side_effect=list(self.inputs.values())), \
                patch.object(stage.ci_evidence, "acquire", side_effect=cached):
            stage.restore(self.root, self.pin, self.now)
        self.assertEqual({p: p.read_bytes() for p in self.root.rglob("*.zip")}, self.expected)
        with self.assertRaises(FileExistsError):
            stage.restore(self.root, self.pin, self.now)

    def test_offline_trial_must_match_reviewed_catalog(self):
        replay = self.manifest["replays"]["32"]
        name = self.inputs[54]["name"]
        self.assertEqual(offline_original(self.catalog, replay, name), self.inputs[54])
        replay["originals"]["offline-trial"] = self.trial
        self.assertEqual(offline_original(self.catalog, replay, name), self.inputs[54])
        for key, value in (("artifact_id", 999), ("expires_at", "2027-01-01T00:00:00Z"), ("sha256", "0"*64)):
            replay["originals"]["offline-trial"] = dict(self.trial, **{key: value})
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "conflicting offline trial"):
                offline_original(self.catalog, replay, name)
        for count in (0, 2):
            with self.assertRaisesRegex(ValueError, "missing or duplicate"):
                offline_original(dict(artifacts=[self.inputs[54]] * count), replay, name)

    def test_independent_pin_and_commit(self):
        self.stage_packet()
        with self.assertRaisesRegex(ValueError, "changed PREVIEW-ADMISSION"):
            stage.restore(self.root, "0"*64, self.now)
        with patch.dict(os.environ, GITHUB_SHA="c"*40), self.assertRaisesRegex(ValueError, "another release"):
            stage.restore(self.root, self.pin, self.now)

    def test_reject_unrelated_or_stale_supply(self):
        for key, value in (("id", 18), ("repository.private", False), ("repository.id", 5),
                           ("repository.full_name", "other/repo"), ("workflow_id", 16), ("head_sha", "b"*40),
                           ("run_attempt", 2), ("run_attempt", True), ("event", "push"), ("path", "other"),
                           ("head_branch", "test"), ("conclusion", "failure"), ("status", "in_progress"),
                           ("item.id", 3), ("item.workflow_run.id", 13), ("item.workflow_run.head_repository_id", 45),
                           ("item.workflow_run.head_sha", "e"*40), ("item.name", "preview-"+"1"*64),
                           ("item.expired", True), ("item.expires_at", "2026-10-01T00:00:00Z"),
                           ("item.digest", "sha256:"+"0"*64), ("item.size_in_bytes", 0)):
            run, item = deepcopy(self.run), deepcopy(self.artifact)
            fields = key.split(".")
            row = item if fields[0] == "item" else run
            if row is item:
                fields = fields[1:]
            for field in fields[:-1]:
                row = row[field]
            row[fields[-1]] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                stage.check_origin(self.origin, run, item, 12, 44, self.pin, self.now)

    def test_reject_changed_live_original_before_download(self):
        self.stage_packet()
        for key, value in (("expired", True), ("id", 78), ("name", "mismatched"), ("size_in_bytes", 0),
                           ("digest", "sha256:"+"c"*64), ("expires_at", "2026-10-01T00:00:00Z"),
                           ("workflow_run", dict(id=30, head_sha="b"*40))):
            with self.subTest(key=key), patch.object(stage, "metadata", return_value=dict(self.inputs[51], **{key: value})), \
                    patch.object(stage, "fetch") as download, self.assertRaises(ValueError):
                stage.restore(self.root, self.pin, self.now)
            download.assert_not_called()
            (self.root / "ci" / "32").rmdir()

    @patch.object(stage, "tag", return_value="v9.8.7-beta.1")
    def test_tag_only_access(self, preview_tag):
        env = dict(GITHUB_ACTIONS="true", GITHUB_REPOSITORY=stage.REPOSITORY, GITHUB_EVENT_NAME="push",
                   GITHUB_REF="refs/tags/"+preview_tag(), QAPLET_PREVIEW_PIN=self.pin, GITHUB_TOKEN="test-only",
                   RUNNER_TEMP=str(self.temp))
        with patch.dict(os.environ, dict(env, GITHUB_TOKEN="")):
            stage.main("context")
        for key, value in (("GITHUB_EVENT_NAME", "pull_request"), ("GITHUB_REF", "refs/heads/main"),
                           ("GITHUB_REPOSITORY", "someone/fork"), ("GITHUB_ACTIONS", "false"),
                           ("GITHUB_TOKEN", "")):
            with self.subTest(key=key), patch.dict(os.environ, dict(env, **{key: value})), \
                    patch.object(stage, "supplier") as load, self.assertRaisesRegex(ValueError, "missing supplier" if key == "GITHUB_TOKEN" else "preview tag push"):
                stage.main("supplier")
            load.assert_not_called()

    def test_private_credential_only_reaches_packet_step(self):
        workflow = json.loads((ROOT / ".github/workflows/ci.yml").read_bytes())
        self.assertEqual(json.dumps(workflow).count("secrets.QAPLET_PREVIEW_READ"), 2)
        action = "./.github/actions/preview-supplier"
        for job in ("consumers", "build"):
            steps = workflow["jobs"][job]["steps"]
            step, = [s for s in steps if s.get("uses") == action]
            guard = steps[steps.index(step) - 1]
            self.assertEqual(guard["if"], step["if"])
            self.assertEqual(guard["run"], "python -B scripts/preview_supplier.py context")
            self.assertNotIn("secrets.", json.dumps(guard))
            for clause in ("github.event_name == 'push'", "github.ref_type == 'tag'",
                           "github.repository == 'moorefu/qaplet'", "'-alpha.'", "'-beta.'"):
                self.assertIn(clause, step["if"])
            self.assertEqual(step["with"]["read-token"], "${{ secrets.QAPLET_PREVIEW_READ }}")
        config = json.loads((ROOT / action / "action.yml").read_bytes())
        first, second = config["runs"]["steps"]
        self.assertEqual(first["env"]["GITHUB_TOKEN"], "${{ inputs.read-token }}")
        self.assertEqual(second["env"]["GITHUB_TOKEN"], "${{ github.token }}")
        self.assertNotIn("inputs.read-token", json.dumps(second))


if __name__ == "__main__":
    unittest.main()
