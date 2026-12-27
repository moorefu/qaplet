"""Read-only M3 GitHub transport contracts through the local provider selector."""
import copy
import hashlib
import os
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from git_fixture import fixture_clone, isolated_git_module as setUpModule
from unittest.mock import Mock, patch
from uuid import uuid4
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import ci_m3_replay
import evidence_m3_native
from evidence_m3_native_provider import catalogue_rows, require_pr_attempt, verify_native_provider
from evidence_m3_actual64k import read_lanes

PLATFORMS = ("linux-x64", "win-x64", "darwin-x64", "darwin-arm64", "linux-arm64")
SUPPLIES = ("ubuntu-supply", "ubuntu-sdk", "ubuntu-c-supply", "oracle-inputs", "npm-inputs")
REPO = "moorefu/qaplet"
REPOSITORY_ID = 1440808250
RUN = 46813323832
REF = "refs/heads/codex/m3-acceptance"

def write(path, content):
    path.write_text(json.dumps(content), encoding="utf-8")

def archive_identity(path):
    raw = path.read_bytes()
    return {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest(), "size_bytes": len(raw)}


class NativeProviderSelection(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.repo = self.root / "source"
        self.repo.mkdir()
        self.workflow = self.repo / ".github/workflows/m3-acceptance.yml"
        self.workflow.parent.mkdir(parents=True)
        self.catalogue = self.root / "github-artifacts.json"
        self.manifest = self.root / "selection.json"
        fixture_clone(self.repo)

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True,
                              text=True, encoding="utf-8").stdout.strip()

    def fixture(self, *, typescript=False, lock_upload=False, lock_bytes=None, pull_request=False):
        suffix = "-${{ github.sha }}-${{ github.run_attempt }}"

        def upload(name):
            paths = {"path": "out/m3-ci/oracle/\ntoolchains/node-oracle.lock.json"} if (
                name == "oracle-inputs" and lock_upload) else {}
            return {"uses": "actions/upload-artifact@v7", "with": {"name": "m3-" + name + suffix, **paths}}

        oracle = ["oracle-inputs", "npm-inputs"]
        if typescript:
            oracle.append("typescript-inputs")
        write(self.workflow, {"jobs": {
            "supply": {"steps": [upload(name) for name in SUPPLIES[:3]]},
            "oracle-inputs": {"steps": [upload(name) for name in oracle]},
            "native": {"strategy": {"matrix": {"include": [{"target": target} for target in PLATFORMS]}},
                       "steps": [upload("native-${{ matrix.target }}"),
                                 upload("native-oracle-${{ matrix.target }}")]},
        }})
        if lock_upload:
            lock = self.repo / "toolchains/node-oracle.lock.json"
            lock.parent.mkdir()
            lock.write_bytes((ROOT / "toolchains/node-oracle.lock.json").read_bytes())
        self.git("add", "--", ".")
        self.git("-c", "user.name=Evidence Fixture", "-c", "user.email=fixture@example.test",
                 "commit", "-qm", "Reviewed source workflow")
        self.commit = self.git("rev-parse", "HEAD")
        if pull_request:
            self.create_pull_request()
        names = [*SUPPLIES, *(["typescript-inputs"] if typescript else [])]
        names.extend(f"native-{part}{target}" for target in PLATFORMS for part in ("", "oracle-"))
        self.rows, self.artifacts = [], []
        for number, role in enumerate(names, 100):
            name = f"m3-{role}-{self.commit}-2"
            path = self.root / f"{number}-{name}.zip"
            with zipfile.ZipFile(path, "w") as bundle:
                bundle.writestr(f"{role}/original.log", role)
                if role == "oracle-inputs" and lock_upload:
                    workspace = "/home/runner/work/qaplet/qaplet"
                    bundle.writestr("out/m3-ci/oracle/acquisition.json", json.dumps(
                        {"lock": {**archive_identity(lock),
                                  "path": workspace + "/toolchains/node-oracle.lock.json"}}))
                    if lock_bytes is not None:
                        bundle.writestr("toolchains/node-oracle.lock.json", lock_bytes)
            archive = archive_identity(path)
            endpoint = f"https://api.github.com/repos/{REPO}/actions/artifacts/{number}"
            self.rows.append({"id": number, "name": name, "size_in_bytes": archive["size_bytes"],
                              "digest": "sha256:" + archive["sha256"], "expired": False,
                              "url": endpoint, "archive_download_url": endpoint + "/zip",
                              "workflow_run": {"id": RUN, "repository_id": REPOSITORY_ID,
                                               "head_repository_id": REPOSITORY_ID,
                                               "head_branch": "codex/m3-acceptance", "head_sha": self.commit}})
            self.artifacts.append({"id": number, "name": name, "archive": archive})
        self.selection = {"schema_version": 1, "repository": REPO, "repository_id": REPOSITORY_ID,
                          "run_id": RUN, "attempt": 2, "ref": REF, "source_commit": self.commit,
                          "artifacts": self.artifacts}
        if pull_request:
            self.selection.update(ref="refs/pull/23/merge", pull_request_event=archive_identity(self.event_path))
            for row in self.rows:
                row["workflow_run"].update(head_branch=self.pull["head"]["ref"], head_sha=self.head)

    def commit_tree(self, message, *parents):
        return self.git("-c", "user.name=Evidence Fixture", "-c", "user.email=fixture@example.test",
                        "commit-tree", "HEAD^{tree}", "-m", message,
                        *(arg for parent in parents for arg in ("-p", parent)))

    def create_pull_request(self):
        self.base = self.commit_tree("base", self.commit)
        self.head = self.commit_tree("head", self.commit)
        self.commit = self.commit_tree("test merge", self.base, self.head)
        repository = {"full_name": REPO, "id": REPOSITORY_ID, "fork": False}
        self.pull = {"number": 23, "merge_commit_sha": self.commit,
                     "base": {"ref": "main", "sha": self.base, "repo": repository.copy()},
                     "head": {"ref": "codex/provider", "sha": self.head, "repo": repository.copy()}}
        self.event = {"number": 23, "repository": repository, "pull_request": self.pull}
        self.event_path = self.root / "event.json"
        write(self.event_path, self.event)

    def write_selection(self):
        write(self.catalogue, {"total_count": len(self.rows), "artifacts": self.rows})
        self.selection["provider_catalog"] = archive_identity(self.catalogue)
        write(self.manifest, self.selection)

    def verify(self, source=None):
        self.write_selection()
        return subprocess.run([
            sys.executable, "-B", str(ROOT / "scripts/evidence_m3_native_provider.py"),
            "--repo", str(self.repo), "--manifest", str(self.manifest),
            "--source-commit", source or self.commit
        ], capture_output=True, text=True, encoding="utf-8", timeout=30)

    def select_tag_push(self, tag, *, annotated=False, target=None):
        common = self.git("rev-parse", "--path-format=absolute", "--git-common-dir")
        self.assertEqual(Path(common).resolve(), self.repo / ".git")
        options = ("-m", "Release candidate") if annotated else ()
        self.git("-c", "user.name=Evidence Fixture", "-c", "user.email=fixture@example.test",
                 "tag", *options, tag, target or self.commit)
        self.event_path = self.root / "push-event.json"
        self.event = {"ref": "refs/tags/" + tag, "after": self.commit, "deleted": False,
                      "repository": {"full_name": REPO, "id": REPOSITORY_ID, "fork": False}}
        write(self.event_path, self.event)
        self.selection.update(ref=self.event["ref"], push_event=archive_identity(self.event_path))
        for row in self.rows:
            row["workflow_run"]["head_branch"] = tag

    def test_rc_push_binds_lightweight_and_annotated_tags_to_the_reviewed_commit(self):
        self.fixture(typescript=True)
        for tag, annotated in (("v1.0-rc1", False), ("v1.1.0-RC.2", True)):
            with self.subTest(tag=tag):
                self.select_tag_push(tag, annotated=annotated)
                process = self.verify()
                self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
                report = json.loads(process.stdout)
                self.assertEqual(report["provider"]["ref"], self.event["ref"])
                self.assertEqual(report["push_event"], archive_identity(self.event_path))
                self.assertEqual(report["artifact_count"], 16)

    def test_rc_requires_exact_local_tag_and_matching_commit(self):
        self.fixture()
        for tag in ("v1.0", "v1.0-Rc1", "release-rc", "v1/rc1"):
            with self.subTest(tag=tag):
                self.select_tag_push(tag)
                self.write_selection()
                with self.assertRaises(ValueError):
                    verify_native_provider(self.manifest, self.repo, self.commit)
        self.select_tag_push("v1.0-rc2", target=self.commit_tree("wrong target", self.commit))
        self.rejects("tag")
        self.git("branch", "refs/tags/v1.0-rc3", self.commit)
        self.selection["ref"] = self.event["ref"] = "refs/tags/v1.0-rc3"
        write(self.event_path, self.event)
        self.selection["push_event"] = archive_identity(self.event_path)
        for row in self.rows:
            row["workflow_run"]["head_branch"] = "v1.0-rc3"
        self.rejects("tag")

    def test_rc_requires_original_same_repository_push_and_no_mixed_events(self):
        self.fixture()
        self.select_tag_push("v1.0-rc1")
        original = self.selection.pop("push_event")
        self.rejects("push_event")
        for change in ({"path": self.event_path.name}, {"sha256": "0" * 64}, {"size_bytes": 1}):
            with self.subTest(change=change):
                self.selection["push_event"] = {**original, **change}
                self.write_selection()
                with self.assertRaises(ValueError):
                    verify_native_provider(self.manifest, self.repo, self.commit)
        self.selection["push_event"] = original
        for change in ({"pull_request_event": original}, {"ref": REF}):
            with self.subTest(change=change), patch.dict(self.selection, change):
                self.rejects("Unexpected")
        for item, change in (
            (self.event, {"ref": "refs/tags/v1.0-RC1"}), (self.event, {"after": "0" * 40}),
            (self.event, {"event": "pull_request"}), (self.event, {"run_attempt": 1}),
            (self.event, {"deleted": True}), (self.event["repository"], {"fork": True}),
            (self.event["repository"], {"id": float(REPOSITORY_ID)}),
            (self.event["repository"], {"full_name": "other/qaplet"}),
        ):
            with self.subTest(change=change), patch.dict(item, change):
                write(self.event_path, self.event)
                self.selection["push_event"] = archive_identity(self.event_path)
                self.write_selection()
                with self.assertRaises(ValueError):
                    verify_native_provider(self.manifest, self.repo, self.commit)

    def test_rc_rejects_one_conflicting_catalogue_row_or_attempt(self):
        self.fixture()
        self.select_tag_push("v1.0-rc1")
        row = self.rows[-1]
        run = row["workflow_run"]
        run.update(event="push", run_attempt=2)
        self.write_selection()
        verify_native_provider(self.manifest, self.repo, self.commit)
        for item, change in (
            (run, {"head_branch": self.event["ref"]}), (run, {"head_sha": "1" * 40}),
            (run, {"head_repository_id": 1}), (run, {"event": "pull_request"}),
            (run, {"run_attempt": 2.0}), (run, {"attempt": 1}), (row, {"run_attempt": True}),
            (row, {"attempt": 3}), (row, {"event": "pull_request"}),
        ):
            with self.subTest(change=change), patch.dict(item, change):
                self.write_selection()
                with self.assertRaisesRegex(ValueError, "run/ref/source mismatch"):
                    verify_native_provider(self.manifest, self.repo, self.commit)
        self.selection["attempt"] = 3
        self.rejects("complete reviewed workflow artifact set")

    def test_branch_and_tag_still_reject_unrelated_repeats(self):
        self.fixture()
        self.rows.extend({"id": number, "name": "build-log", "workflow_run": {}} for number in (200, 201))
        self.rejects("Duplicate or invalid provider catalogue identity")
        self.select_tag_push("v1.0-rc1")
        self.rejects("Duplicate or invalid provider catalogue identity")

    def test_rc_allows_repeated_nonselected_logs_only_from_the_same_verified_run(self):
        self.fixture()
        self.select_tag_push("v1.0-rc1")
        self.rows.extend(dict(id=n, name="m0-tier-" + self.commit,
                              workflow_run=self.rows[0]["workflow_run"].copy()) for n in (200, 201))
        self.write_selection()
        verify_native_provider(self.manifest, self.repo, self.commit)
        with patch.dict(self.rows[-1]["workflow_run"], head_branch="other"):
            self.rejects("Duplicate or invalid provider catalogue identity")
        with patch.dict(self.rows[-1], name=self.rows[0]["name"]):
            self.rejects("Duplicate or invalid provider catalogue identity")

    def test_branch_cannot_hide_another_attempt_or_missing_dispatch_event(self):
        self.fixture()
        row = self.rows[0]
        for source in (row, row["workflow_run"]):
            for update in ({"event": "workflow_dispatch"}, {"attempt": 1}, {"run_attempt": 3}):
                with self.subTest(update=update), patch.dict(source, update):
                    self.rejects("Provider run/ref/source mismatch")

    def test_qualification_dispatch_relaxes_only_unselected_names_on_same_branch(self):
        self.fixture(typescript=True)
        event_path = self.root / "dispatch-event.json"
        event = {"ref": "codex/m3-acceptance", "inputs": {"tier": "qualification"},
                 "repository": {"full_name": REPO, "id": REPOSITORY_ID}}
        self.rows.extend({"id": number, "name": "m0-retry"} for number in (200, 201))
        row = self.rows[0]
        run = row["workflow_run"]
        run.update(event="workflow_dispatch", run_attempt=2)

        def verify():
            write(event_path, event)
            self.selection["dispatch_event"] = archive_identity(event_path)
            self.write_selection()
            return verify_native_provider(self.manifest, self.repo, self.commit)

        self.assertEqual(verify()["dispatch_event"], archive_identity(event_path))
        for item, change in (
            (event, {"ref": "refs/tags/codex/m3-acceptance"}), (event, {"ref": "codex/M3-acceptance"}),
            (event, {"inputs": {"tier": "development-full"}}), (event, {"event": "push"}),
            (event, {"attempt": 1}), (event["repository"], {"id": 1}), (event, {"pull_request": {}}),
            (run, {"event": "push"}), (run, {"run_attempt": 1}), (row, {"attempt": 3}),
            (run, {"head_branch": REF}), (run, {"head_sha": "0" * 40}),
            (self.rows[-1], {"name": row["name"]}), (self.rows[-1], {"id": row["id"]}),
            (self.rows[-1], {"name": "M0-retry"}),
        ):
            with self.subTest(change=change), patch.dict(item, change), self.assertRaises(ValueError):
                verify()

    def test_pr_allows_exact_repeats_outside_selected_names(self):
        self.fixture(pull_request=True)
        self.rows.extend([{"id": 200, "name": "build-log"}, {"id": 201, "name": "build-log"}])
        self.write_selection()
        report = verify_native_provider(self.manifest, self.repo, self.commit)
        self.assertEqual(report["artifact_count"], len(self.artifacts))
        reference = self.selection["provider_catalog"]
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            catalogue_rows(reference, self.root)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            catalogue_rows(reference, self.root, unique_names={"build-log"})
        for change in ({"id": 200}, {"name": "Build-log"}, {"name": self.rows[0]["name"]},
                       {"name": self.rows[0]["name"].upper()}):
            with self.subTest(change=change), patch.dict(self.rows[-1], change):
                self.write_selection()
                with self.assertRaisesRegex(ValueError, "Duplicate"):
                    verify_native_provider(self.manifest, self.repo, self.commit)

    def test_shared_pr_attempt_checks_event_and_all_advertised_attempts(self):
        run = {"event": "pull_request", "run_attempt": 2}
        row = {"name": "selected", "workflow_run": run, "attempt": 2}
        require_pr_attempt(row, 2)
        for item, change in ((run, {"event": "push"}), (run, {"attempt": 1}), (row, {"run_attempt": 2.0}),
                             (row, {"attempt": 3})):
            with self.subTest(change=change), patch.dict(item, change), self.assertRaises(ValueError):
                require_pr_attempt(row, 2)

    def test_pr_catalogue_tracks_head_but_all_uploads_use_the_tested_merge(self):
        self.fixture(pull_request=True, typescript=True)
        process = self.verify()
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        report = json.loads(process.stdout)
        self.assertEqual(report["provider"]["ref"], "refs/pull/23/merge")
        self.assertEqual(report["provider"]["source_commit"], self.commit)
        self.assertEqual(report["pull_request_event"], archive_identity(self.event_path))
        self.assertEqual(report["artifact_count"], 16)
        self.assertEqual(len(report["native"]), 5)
        self.assertEqual(verify_native_provider(self.manifest, self.repo, self.commit,
                                               local_useful_cli_only=True)["artifact_count"], 4)

    def unresolved_pull_request(self):
        self.fixture(pull_request=True, typescript=True)
        self.event["action"] = "opened"
        self.pull.update(merge_commit_sha=None, state="open")
        write(self.event_path, self.event)
        self.selection["pull_request_event"] = archive_identity(self.event_path)
        git = f"https://api.github.com/repos/{REPO}/git"
        obj = {"type": "commit", "sha": self.commit, "url": f"{git}/commits/{self.commit}"}
        return {"ref": "refs/pull/23/merge", "url": f"{git}/refs/pull/23/merge", "object": obj}

    def test_synchronize_requires_both_exact_merges_and_a_current_independent_ref(self):
        doc = self.unresolved_pull_request()
        before = self.commit_tree("previous head", self.base)
        old = self.commit_tree("previous merge", self.base, before)
        self.pull.update(merge_commit_sha=old, merged=False, url=f"https://api.github.com/repos/{REPO}/pulls/23")
        self.event.update(action="synchronize", before=before, after=self.head)
        path = self.root / "merge-ref.json"
        previous = self.root / "previous.commit"

        def refresh(sha):
            write(self.event_path, self.event)
            write(path, doc)
            previous.write_bytes(subprocess.check_output(["git", "cat-file", "commit", sha], cwd=self.repo))
            self.selection.update(pull_request_event=archive_identity(self.event_path),
                                  pull_request_merge_ref=archive_identity(path),
                                  pull_request_previous_merge=archive_identity(previous))
            self.write_selection()

        refresh(old)
        report = verify_native_provider(self.manifest, self.repo, self.commit)
        self.assertEqual(report["pull_request_previous_merge"], archive_identity(previous))
        self.assertEqual(report["provider"]["source_commit"], self.commit)
        previous.write_bytes(previous.read_bytes() + b" ")
        self.rejects("size mismatch")
        self.selection["pull_request_previous_merge"] = archive_identity(previous)
        self.rejects("Previous merge object")
        for key in ("pull_request_merge_ref", "pull_request_previous_merge"):
            refresh(old)
            del self.selection[key]
            self.rejects(key)
        for obj, key, value in (
                (self.event, "before", self.base), (self.event, "before", self.head),
                (self.event, "before", "0" * 40), (self.event, "after", before),
                (self.event, "action", "opened"), (self.pull, "state", "closed"),
                (self.pull, "merged", True), (self.pull, "url", self.pull["url"] + "1"),
                (doc["object"], "sha", old), (self.pull, "merge_commit_sha", None),
                (self.pull, "merge_commit_sha", self.commit)):
            with self.subTest(key=key, value=value):
                original = obj[key]
                obj[key] = value
                refresh(old)
                if key == "merge_commit_sha":
                    if value == self.commit:
                        # Isolate the extra prior object from the independently rejected extra ref.
                        del self.selection["pull_request_merge_ref"]
                    self.rejects("Unexpected pull_request_previous_merge")
                elif key == "sha":
                    self.rejects("GitHub PR merge ref differs")
                else:
                    self.rejects("Invalid pull request merge SHA")
                obj[key] = original
        for parents in ((before, self.base), (self.base, self.head), (self.base, before, self.head)):
            other = self.commit_tree("other", *parents)
            self.pull["merge_commit_sha"] = other
            refresh(other)
            self.rejects("Previous merge object")

    def test_archived_synchronize_originals_replay_offline_after_runner_cleanup(self):
        doc = self.unresolved_pull_request()
        before = self.commit_tree("previous head", self.base)
        old = self.commit_tree("previous merge", self.base, before)
        self.pull.update(merge_commit_sha=old, merged=False, url=f"https://api.github.com/repos/{REPO}/pulls/23")
        self.event.update(action="synchronize", before=before, after=self.head)
        runner = self.root / "runner"
        output = runner / "out/m3-replay"
        output.mkdir(parents=True)
        write(output / "pull-request-event.json", self.event)
        write(output / "pull-request-merge-ref.json", doc)
        previous = output / "pull-request-previous-merge.commit"
        previous.write_bytes(subprocess.check_output(["git", "cat-file", "commit", old], cwd=self.repo))
        names = {"pull_request_event": "pull-request-event.json", "pull_request_merge_ref": "pull-request-merge-ref.json",
                 "pull_request_previous_merge": previous.name}
        originals = {key: archive_identity(output / name) for key, name in names.items()}
        workflow = json.loads((ROOT / ".github/workflows/m3-acceptance.yml").read_bytes())
        paths = workflow["jobs"]["pr-replay"]["steps"][-1]["with"]["path"].splitlines()
        archive = self.root / "replay.zip"
        with zipfile.ZipFile(archive, "w") as z:
            for pattern in paths:
                for path in runner.glob(pattern):
                    if path.is_file():
                        z.write(path, path.relative_to(runner / "out"))
        for name in names.values():
            (output / name).unlink()
        recovered = self.root / "recovered"
        with zipfile.ZipFile(archive) as z:
            for key, name in names.items():
                path = Path(z.extract("m3-replay/" + name, recovered))
                self.selection[key] = {**originals[key], "path": str(path)}
        self.write_selection()
        self.assertEqual(verify_native_provider(self.manifest, self.repo, self.commit)["status"], "verified")
        (recovered / "m3-replay" / previous.name).unlink()
        self.rejects(previous.name)

    def test_null_merge_needs_immutable_same_repository_git_ref_for_the_tested_commit(self):
        doc = self.unresolved_pull_request()
        obj = doc["object"]
        self.rejects("pull_request_merge_ref")
        path = self.root / "merge-ref.json"
        write(path, doc)
        self.selection["pull_request_merge_ref"] = archive_identity(path)
        self.write_selection()
        report = verify_native_provider(self.manifest, self.repo, self.commit)
        self.assertEqual(report["pull_request_merge_ref"], archive_identity(path))
        self.assertEqual(report["artifact_count"], 16)
        path.write_bytes(path.read_bytes() + b" ")
        self.rejects("size mismatch")
        for item, changes in (
                (obj, dict(sha=self.head)), (obj, dict(type="tag")), (obj, dict(url=obj["url"].replace(self.commit, self.head))),
                (doc, dict(ref="refs/pull/24/merge")), (doc, dict(url="https://api.github.com/repos/a/b/git/refs/pull/23/merge")),
                (self.event, dict(action="closed")), (self.pull, dict(state="closed")),
                (self.pull, dict(merge_commit_sha=self.head)), (self.pull, dict(merge_commit_sha=self.commit))):
            with self.subTest(changes=changes), patch.dict(item, changes):
                write(self.event_path, self.event)
                write(path, doc)
                self.selection.update(pull_request_event=archive_identity(self.event_path),
                                      pull_request_merge_ref=archive_identity(path))
                self.write_selection()
                with self.assertRaises(ValueError):
                    verify_native_provider(self.manifest, self.repo, self.commit)
        del self.pull["merge_commit_sha"]
        write(self.event_path, self.event)
        self.selection["pull_request_event"] = archive_identity(self.event_path)
        self.rejects("Invalid pull request")

    def test_branch_and_rc_reject_pr_merge_ref_supplement(self):
        self.fixture(typescript=True)
        self.selection["pull_request_merge_ref"] = archive_identity(self.workflow)
        self.rejects("Unexpected pull_request_merge_ref")
        self.select_tag_push("v1.0-rc1")
        self.rejects("Unexpected pull_request_merge_ref")

    def test_event_and_merge_ref_reject_combined_documents_in_both_directions(self):
        doc = self.unresolved_pull_request()
        duplicate = self.root / "copy.json"
        for index, (event, ref) in enumerate((
                (self.event, {**doc, **self.event}), ({**self.event, **doc}, doc),
                ({**self.event, "pull_request_merge_ref": doc}, doc), ({**self.event, "nested": [doc]}, doc),
                (self.event, {**doc, "node_id": self.event}))):
            with self.subTest(case=index):
                write(self.event_path, event)
                write(duplicate, ref)
                self.selection.update(pull_request_event=archive_identity(self.event_path),
                                      pull_request_merge_ref=archive_identity(duplicate))
                self.rejects("independent")

    def test_event_and_merge_ref_cannot_share_a_file_or_a_copy(self):
        self.unresolved_pull_request()
        duplicate = self.root / "copy.json"
        duplicate.write_bytes(self.event_path.read_bytes())
        for path, reason in ((self.event_path, "same file"), (duplicate, "same digest")):
            with self.subTest(path=path):
                self.selection["pull_request_merge_ref"] = archive_identity(path)
                self.rejects(reason)
        duplicate.write_bytes(self.event_path.read_bytes() + b"\n")
        self.selection["pull_request_merge_ref"] = archive_identity(duplicate)
        self.rejects("independent")

    def test_pr_requires_exact_event_original_and_unambiguous_ref(self):
        self.fixture(pull_request=True)
        original = self.selection["pull_request_event"]
        with patch.dict(self.selection, push_event=original):
            self.rejects("Unexpected push_event")
        for reference in (None, {**original, "path": self.event_path.name}, {**original, "sha256": "0" * 64},
                          {**original, "size_bytes": original["size_bytes"] + 1}):
            with self.subTest(reference=reference):
                self.selection["pull_request_event"] = reference
                self.write_selection()
                with self.assertRaises(ValueError):
                    verify_native_provider(self.manifest, self.repo, self.commit)
        self.selection["pull_request_event"] = original
        for ref in ("refs/pull/23/head", "refs/pull/023/merge", "refs/pull/24/merge", REF):
            with self.subTest(ref=ref):
                self.selection["ref"] = ref
                self.write_selection()
                with self.assertRaises(ValueError):
                    verify_native_provider(self.manifest, self.repo, self.commit)
        self.selection["ref"] = "refs/pull/23/merge"
        self.event_path.write_bytes(b'{"number":23,"number":23}')
        self.selection["pull_request_event"] = archive_identity(self.event_path)
        self.rejects("Duplicate JSON key")
        del self.selection["pull_request_event"]
        self.rejects("pull_request_event")

    def test_pr_rejects_rehashed_foreign_event_and_wrong_ordered_parents(self):
        self.fixture(pull_request=True)
        for key, value in (
            ("number", 24), ("pull_request.number", 23.0), ("pull_request.merge_commit_sha", self.head),
            ("repository.full_name", "other/qaplet"), ("repository.id", REPOSITORY_ID + 1),
            ("pull_request.base.repo.full_name", "other/qaplet"), ("pull_request.base.repo.id", False),
            ("pull_request.head.repo.full_name", "other/qaplet"), ("pull_request.head.repo.id", REPOSITORY_ID + 1),
            ("pull_request.head.repo.fork", True), ("pull_request.head.ref", "other"),
            ("pull_request.base.sha", "1" * 40), ("pull_request.head.sha", "2" * 40),
        ):
            with self.subTest(field=key):
                event = copy.deepcopy(self.event)
                fields = key.split(".")
                item = event
                for field in fields[:-1]:
                    item = item[field]
                item[fields[-1]] = value
                write(self.event_path, event)
                self.selection["pull_request_event"] = archive_identity(self.event_path)
                self.write_selection()
                with self.assertRaises(ValueError):
                    verify_native_provider(self.manifest, self.repo, self.commit)
        self.pull["base"]["sha"], self.pull["head"]["sha"] = self.head, self.base
        for row in self.rows:
            row["workflow_run"]["head_sha"] = self.base
        write(self.event_path, self.event)
        self.selection["pull_request_event"] = archive_identity(self.event_path)
        self.rejects("parents")

    def test_pr_rejects_single_parent_and_octopus_even_with_matching_event_sha(self):
        self.fixture(pull_request=True)
        third = self.commit_tree("third tip", self.git("rev-parse", "HEAD"))
        for parents in ((self.base,), (self.base, self.head, third)):
            with self.subTest(parents=parents):
                source = self.commit_tree("wrong parents", *parents)
                self.pull["merge_commit_sha"] = source
                write(self.event_path, self.event)
                self.selection.update(source_commit=source, pull_request_event=archive_identity(self.event_path))
                self.rejects("parents", source=source)

    def test_pr_rejects_one_mixed_row_attempt_or_head_named_upload(self):
        self.fixture(pull_request=True)
        run = self.rows[-1]["workflow_run"]
        for change in (dict(id=RUN + 1), dict(repository_id=1), dict(head_repository_id=1),
                       dict(head_branch="refs/pull/23/merge"), dict(head_sha=self.commit),
                       dict(head_sha=self.base), dict(run_attempt=1), dict(run_attempt=2.0),
                       dict(attempt=3), dict(event="push")):
            with self.subTest(change=change):
                self.rows[-1]["workflow_run"] = {**run, **change}
                self.write_selection()
                with self.assertRaisesRegex(ValueError, "run/ref/source mismatch"):
                    verify_native_provider(self.manifest, self.repo, self.commit)
        self.rows[-1]["workflow_run"] = run
        self.selection["attempt"] = 3
        self.rejects("complete reviewed workflow artifact set")
        self.selection["attempt"] = 2
        name = self.rows[-1]["name"].replace(self.commit, self.head)
        self.rows[-1]["name"] = self.artifacts[-1]["name"] = name
        self.rejects("complete reviewed workflow artifact set")

    def test_complete_native_provider_selection_yields_five_stageable_pairs(self):
        self.fixture()
        before = {path.name: archive_identity(path) for path in self.root.glob("*.zip")}
        process = self.verify()
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        result = json.loads(process.stdout)
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["artifact_count"], 15)
        self.assertEqual(result["native"]["win-x64"]["artifacts"], self.artifacts[7:9])
        self.assertEqual(len(result["native"]), 5)
        self.assertEqual({artifact["id"] for artifact in result["supplies"]}, {100, 101, 102, 103, 104})
        self.assertEqual(before, {path.name: archive_identity(path) for path in self.root.glob("*.zip")})

    def test_guest_preparation_reads_each_member_once_and_matches_independent_stage(self):
        self.fixture(typescript=True, pull_request=True, lock_upload=True, lock_bytes=b"fixture")
        self.artifacts.reverse()
        self.write_selection()
        provider = verify_native_provider(self.manifest, self.repo, self.commit)
        reference = self.root / "reference"
        evidence_m3_native.stage_supplies(provider, reference)

        reads = []
        original = zipfile.ZipFile.open

        def counted(bundle, entry, *args, **kwargs):
            reads.append((bundle.filename, entry.filename))
            return original(bundle, entry, *args, **kwargs)

        output = self.root / "guest"
        output.mkdir()
        with (patch.object(ci_m3_replay, "ROOT", self.repo),
              patch.object(zipfile.ZipFile, "open", counted),
              patch.object(ci_m3_replay.provider, "freeze_source"),
              patch.object(ci_m3_replay, "guest_support"),
              patch("qualification_guest.execute") as execute):
            ci_m3_replay.run_guests(output, self.manifest, self.selection)
            execute.assert_called_once()
        expected = []
        for item in self.artifacts:
            with zipfile.ZipFile(item["archive"]["path"]) as bundle:
                expected.extend((bundle.filename, entry.filename) for entry in bundle.infolist() if not entry.is_dir())
        self.assertCountEqual(reads, expected)

        def contents(root):
            return {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}

        self.assertEqual(contents(output / "staged"), contents(reference))

    def replay_failure(self, tag):
        self.assertEqual(self.verify().returncode, 0)
        directory = self.repo / "out" / tag
        process = subprocess.run([
            sys.executable, "-B", str(ROOT / "scripts/evidence_m3_native.py"),
            "--repo", str(self.repo), "--manifest", str(self.manifest),
            "--source-commit", self.commit, "--output-dir", str(directory),
        ], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(process.returncode, 1, process.stderr)
        return json.loads((directory / "native-evidence.json").read_bytes())

    def test_provider_catalogue_rejects_non_json_numeric_constants(self):
        self.fixture()
        for spelling in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(spelling=spelling):
                self.rows[0]["provider_metadata"] = float(spelling)
                result = self.verify()
                self.assertIn(spelling.encode("ascii"), self.catalogue.read_bytes())
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Invalid JSON constant: " + spelling, result.stdout)

    def test_verified_catalogue_does_not_establish_native_execution(self):
        self.fixture()
        report = self.replay_failure("replay")
        self.assertEqual(report["provider"]["artifact_count"], 15)
        self.assertEqual(report["native_evidence"]["status"], "invalid")
        self.assertEqual(report["formal_m3"]["status"], "incomplete")
        self.assertEqual(report["local_useful_cli"]["status"], "not_evaluated")
        self.assertEqual(report["historical_m2"]["status"], "incomplete")
        self.assertEqual(report["historical_m2"]["evidence"], "not_evaluated")
        self.assertFalse(report["release_ready"])

    def replay_local_cli(self, targets, tag):
        local = self.root / f"{tag}.json"
        write(local, {"schema_version": 1, "targets": targets, "path_mappings": []})
        output = self.repo / "out" / tag
        result = subprocess.run([
            sys.executable, "-B", str(ROOT / "scripts/evidence_m3_native.py"),
            "--repo", str(self.repo), "--manifest", str(self.manifest), "--source-commit", self.commit,
            "--local-useful-cli-manifest", str(local), "--local-useful-cli-only", "--output-dir", str(output),
        ], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(result.returncode, 1, result.stderr)
        return json.loads((output / "native-evidence.json").read_bytes())

    def test_local_useful_cli_rejects_a_missing_target(self):
        self.fixture()
        self.assertEqual(self.verify().returncode, 0)
        report = self.replay_local_cli({"linux-x64": {}}, "missing-target")
        self.assertEqual(report["local_useful_cli"]["status"], "invalid")
        self.assertIn("Select Linux x64 and Windows x64", report["local_useful_cli"]["reason"])
        self.assertEqual(report["native_evidence"]["status"], "not_evaluated")
        self.assertEqual(report["formal_m3"]["status"], "incomplete")
        self.assertFalse(report["release_ready"])

    def test_local_useful_cli_reads_only_the_four_shared_provider_archives(self):
        self.fixture()
        self.assertEqual(self.verify().returncode, 0)
        for artifact in self.artifacts:
            if artifact["name"].startswith(("m3-native-", "m3-ubuntu-c-supply-")):
                Path(artifact["archive"]["path"]).unlink()
        targets = dict.fromkeys(("linux-x64", "win-x64"), {"commander": {}, "clack": {}})
        report = self.replay_local_cli(targets, "local-supplies")
        self.assertEqual(report["provider"]["artifact_count"], 4)
        self.assertEqual(report["provider"]["native"], {})
        self.assertEqual(report["local_useful_cli"]["status"], "invalid")

    def test_provider_supplies_cannot_merge_portably_aliased_directories(self):
        self.fixture()
        variants = [("case", "Execution-C", "Ubuntu C supply overlaps the original Ubuntu supply: execution-c")]
        if sys.platform == "linux":
            variants.extend([("dot", "execution-c.", "trailing dot or space"),
                             ("space", "execution-c ", "trailing dot or space")])
        for tag, primary, reason in variants:
            with self.subTest(alias=tag):
                for index, lane in ((0, primary), (2, "execution-c")):
                    artifact = self.artifacts[index]
                    archive = Path(artifact["archive"]["path"])
                    with zipfile.ZipFile(archive, "w") as bundle:
                        bundle.writestr(f"{lane}/original.log", lane)
                    artifact["archive"] = archive_identity(archive)
                    self.rows[index].update(size_in_bytes=artifact["archive"]["size_bytes"],
                                            digest="sha256:" + artifact["archive"]["sha256"])
                report = self.replay_failure(tag + "-alias")
                self.assertEqual(report["provider"]["status"], "verified")
                self.assertIn(reason, report["native_evidence"]["reason"])

    def test_supplement_original_directories_cannot_receive_replay_output(self):
        self.fixture()
        self.assertEqual(self.verify().returncode, 0)
        mapped = self.repo / "out/mapped"
        run = mapped / "full-original/run"
        run.mkdir(parents=True)
        raw = run / "report.json"
        moved = mapped / "raw-original"
        moved.mkdir()
        stdout = moved / "stdout.ndjson"
        stdout.write_bytes(b"original")
        write(raw, {"scope": "local", "raw": {"stdout": {
            **archive_identity(stdout), "path": "/runner/raw-original/stdout.ndjson"}}})
        lane = self.repo / "out/guest-original"
        evidence = lane / "evidence/guest-id"
        evidence.mkdir(parents=True)
        manifest, guest = lane / "manifest.json", lane / "guest.json"
        write(manifest, {})
        write(guest, {"report_id": "guest-id"})
        full, actual = self.root / "local-full.json", self.root / "actual-64k.json"
        write(full, {"schema_version": 1, "runs": [{**archive_identity(raw), "path": "/runner/full-original/run/report.json"}],
                     "path_mappings": [{"source": "/runner", "root": str(mapped)}]})
        write(actual, {"schema_version": 1, "lanes": {
            "single-lifecycle": {"manifest": archive_identity(manifest), "guest_report": archive_identity(guest)}}})
        command = [
            sys.executable, "-B", str(ROOT / "scripts/evidence_m3_native.py"),
            "--repo", str(self.repo), "--manifest", str(self.manifest), "--source-commit", self.commit,
            "--local-full-manifest", str(full), "--actual-64k-manifest", str(actual),
        ]
        for output in (run / "replay", moved / "replay", evidence / "replay", mapped / "unrelated"):
            with self.subTest(output=output):
                result = subprocess.run([*command, "--output-dir", str(output)], capture_output=True, text=True,
                                        encoding="utf-8", timeout=30)
                if output.name == "unrelated":
                    self.assertTrue((output / "native-evidence.json").is_file(), result.stderr)
                else:
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("Output may not replace selected immutable inputs", result.stderr)
                    self.assertFalse(output.exists())

    def test_ambiguous_supplement_mappings_refuse_all_output_before_mkdir(self):
        self.fixture()
        self.assertEqual(self.verify().returncode, 0)
        selected = self.repo / "out/mapped/local-run"
        selected.mkdir(parents=True)
        raw = selected / "report.json"
        write(raw, {})
        manifest = self.root / "ambiguous-full.json"
        write(manifest, {"schema_version": 1,
                         "runs": [{**archive_identity(raw), "path": "/runner/local-run/report.json"}],
                         "path_mappings": [{"source": "/runner", "root": str(selected.parent)},
                                           {"source": "/runner", "root": str(self.root / "other")}]})
        output = selected / "replay"
        result = subprocess.run([
            sys.executable, "-B", str(ROOT / "scripts/evidence_m3_native.py"),
            "--repo", str(self.repo), "--manifest", str(self.manifest), "--source-commit", self.commit,
            "--local-full-manifest", str(manifest), "--output-dir", str(output),
        ], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Ambiguous source-root mappings", result.stderr)
        self.assertFalse(output.exists())

    def test_missing_supplement_manifest_preserves_independent_readback(self):
        self.fixture()
        full = self.root / "local-full.json"
        write(full, {"schema_version": 1, "runs": [], "path_mappings": []})
        output = self.repo / "out/replay"
        guest = self.repo / "out/missing-guest.json"
        source = self.root / "frozen"
        driver = source / "scripts/sdk_node_endurance.py"
        driver.parent.mkdir(parents=True)
        driver.write_bytes(b"frozen driver")
        provider = {"provider": {}, "workflow": {"oracle_lock_uploaded": True}, "native": {"linux-x64": []}}
        command = [
            "evidence_m3_native.py", "--repo", str(self.repo), "--manifest", str(self.manifest),
            "--source-commit", self.commit, "--local-full-manifest", str(full),
            "--actual-64k-manifest", str(guest), "--output-dir", str(output),
        ]

        with (patch.object(sys, "argv", command), patch.multiple(
            evidence_m3_native, verify_native_provider=Mock(return_value=provider),
            stage_supplies=Mock(return_value={"m3-ubuntu-supply": self.root}),
            freeze_source=Mock(return_value=source), bind_oracle_lock=Mock(return_value=driver),
            supply_selection=Mock(return_value=({"handoff": {}, "endurance_producer": {}}, {}, None, {})),
            replay_target=Mock(return_value={"status": "pass", "replay_errors": {},
                                                "legacy_continuity": {"status": "pass"}}),
            verify_local_full=Mock(return_value={"status": "pass"}), verify_endurance=Mock(),
        )):
            def freeze(repo, commit, destination):
                (destination / "product-source.zip").write_bytes(b"frozen product")
                return source

            evidence_m3_native.freeze_source.side_effect = freeze
            self.assertEqual(evidence_m3_native.main(), 1)
            evidence_m3_native.verify_endurance.assert_not_called()
        report = json.loads((output / "native-evidence.json").read_bytes())
        self.assertEqual(report["native_evidence"]["status"], "replayed")
        self.assertEqual(report["native_acceptance"]["status"], "pass")
        self.assertEqual(report["linux_windows_full"]["status"], "pass")
        self.assertEqual(report["actual_64k_endurance"]["status"], "invalid")
        self.assertIn(guest.name, report["actual_64k_endurance"]["reason"])
        self.assertFalse(guest.exists())

        missing_parent = self.repo / "out/guest-originals"
        write(guest, {"schema_version": 1, "lanes": {"single-lifecycle": {
            "manifest": {"path": str(missing_parent / "manifest.json")},
            "guest_report": {"path": str(missing_parent / "report.json")},
        }}})
        with patch.object(sys, "argv", [*command, "--output-dir", str(missing_parent / "unsafe-replay")]):
            with self.assertRaises(SystemExit) as result:
                evidence_m3_native.main()
            self.assertEqual(result.exception.code, 1)
        self.assertFalse(missing_parent.exists())

    def rejects(self, phrase, *, source=None):
        process = self.verify(source)
        self.assertNotEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertIn(phrase, json.loads(process.stdout)["reason"])

    def test_explicit_supplements_replay_independently_and_fail_closed(self):
        source = self.root / "product"
        driver = source / "scripts/sdk_node_endurance.py"
        driver.parent.mkdir(parents=True)
        driver.write_bytes(b"frozen driver")
        supply_root = self.root / "ubuntu"
        full = self.root / "local-full.json"
        guest = self.root / "actual-64k.json"
        write(full, {"schema_version": 1, "runs": ["local-original"],
                     "path_mappings": [{"source": "/recorded/full", "root": "mapped"}]})
        handoff = {"source": "product-source"}
        refs = {"handoff": {"sha256": "lineage", "path": "hosted lineage"},
                "endurance_producer": {"sha256": "producer", "path": "hosted producer"}}
        provider_run = {"source_commit": handoff["source"]}
        provider = {"provider": provider_run, "workflow": {"oracle_lock_uploaded": True},
                    "native": {"linux-x64": []}}
        compiler = self.root / "locked.zip"

        def replay_full(runs, resolve, **inputs):
            self.assertEqual(runs, ["local-original"])
            self.assertEqual(resolve("/recorded/full/run.json"), self.root / "mapped/run.json")
            self.assertEqual(inputs["handoff"], handoff)
            self.assertEqual(inputs["lineage"], {**refs["handoff"], "path": str(supply_root / "lineage.json")})
            self.assertEqual(inputs["endurance_producer"],
                             {**refs["endurance_producer"], "path": str(supply_root / "endurance/report.json")})
            self.assertEqual(inputs["endurance_driver"], archive_identity(driver))
            return {"status": "pass"}

        for index, (native, guest_valid, legacy, exit_code) in enumerate((
            ("incomplete", True, "pass", 1), ("pass", False, "pass", 1),
            ("pass", True, "pass", 0), ("pass", True, "invalid", 1),
            ("incomplete", True, "invalid", 1),
        )):
            with self.subTest(native=native, guest_valid=guest_valid, legacy=legacy):
                write(guest, {"schema_version": 1 if guest_valid else True, "lanes": {"selected": "pair"}})
                output = self.repo / "out" / str(index)
                with patch.multiple(
                    evidence_m3_native, verify_native_provider=Mock(return_value=provider),
                    stage_supplies=Mock(return_value={"m3-ubuntu-supply": supply_root}),
                    freeze_source=Mock(return_value=source), bind_oracle_lock=Mock(return_value=driver),
                    supply_selection=Mock(return_value=(refs, handoff, compiler, {})),
                    replay_target=Mock(return_value={"status": native, "replay_errors": {},
                                                    "legacy_continuity": {"status": legacy}}),
                    verify_local_full=Mock(side_effect=replay_full), verify_endurance=Mock(return_value={"status": "pass"}),
                ):
                    output.mkdir(parents=True)
                    (output / "product-source.zip").write_bytes(b"frozen product")
                    report = {"status": "incomplete", "native_evidence": {"targets": []}, "native_acceptance": {}}
                    evidence_m3_native.evaluate(SimpleNamespace(
                        manifest=self.manifest, repo=self.repo, source_commit=handoff["source"],
                        local_full_manifest=full, actual_64k_manifest=guest,
                    ), output, report)
                    self.assertEqual(report["status"] == "pass", exit_code == 0)
                    self.assertEqual(report["legacy_continuity"]["status"], legacy)
                    self.assertEqual(report["native_evidence"]["targets"][0]["status"], native)
                    self.assertEqual(report["linux_windows_full"]["status"], "pass")
                    self.assertEqual(report["actual_64k_endurance"]["status"], "pass" if guest_valid else "invalid")
                    if guest_valid:
                        evidence_m3_native.verify_endurance.assert_called_once_with(
                            {"selected": "pair"}, guest.parent, selected_reports={},
                            supply_root=supply_root, product_source=source,
                            supply_refs=refs, handoff=handoff, provider=provider_run, toolchain_archive=compiler,
                        )
                    else:
                        evidence_m3_native.verify_endurance.assert_not_called()

    def test_explicit_cases_and_continuity_score_after_supply_validation(self):
        self.fixture()
        cases = self.root / "cases.json"
        m0 = self.root / "m0.json"
        m0_files = [self.root / name for name in ("core.json", "catalogue.json", "full.zip")]
        for path in m0_files:
            path.write_bytes(b"original")
        write(m0, {"schema_version": 1, "input_manifest": "core.json",
                   "provider_catalog": "catalogue.json", "full_archive": "full.zip"})

        source = self.root / "product"
        oracle_lock = self.root / "oracle-lock.json"
        oracle_lock.write_bytes(b"frozen lock")
        roots = {"m3-ubuntu-supply": self.root / "ubuntu", "m3-oracle-inputs": self.root / "oracle"}
        refs, handoff, compiler = {"handoff": {}}, {"source": self.commit}, self.root / "compiler.zip"
        provider = {"provider": {"source_commit": self.commit}, "workflow": {"oracle_lock_uploaded": True},
                    "native": {"linux-x64": []}}
        public = {"lanes": {"checkpoint": {}}}
        platform = {"lanes": {}, "inputs": {}}
        differential = {"lanes": {"signed-node": {}}, "inputs": {}}
        passed = {"status": "pass"}

        def freeze(repo, commit, destination):
            (destination / "product-source.zip").write_bytes(b"frozen product")
            return source

        for mode in ("all-pass", "invalid-platform", "unselected-platform", "unverified-supply", "no-supplements"):
            with self.subTest(mode=mode):
                selection = {"schema_version": 1, "public": public, "differential": differential}
                if mode != "unselected-platform":
                    selection["platform"] = platform
                write(cases, selection)
                output = self.repo / "out" / mode
                command = [
                    "evidence_m3_native.py", "--repo", str(self.repo), "--manifest", str(self.manifest),
                    "--source-commit", self.commit, "--output-dir", str(output),
                ]
                if mode != "no-supplements":
                    command.extend(("--actual-64k-cases-manifest", str(cases), "--m0-continuity-manifest", str(m0)))
                check_supply = Mock(return_value=(refs, handoff, compiler, {}))
                platform_check = Mock(return_value=passed)
                if mode == "invalid-platform":
                    platform_check.side_effect = ValueError("wrong platform original")
                if mode == "unverified-supply":
                    check_supply.side_effect = ValueError("wrong source")
                public_check = Mock(return_value=passed)
                differential_check = Mock(return_value=passed)
                m0_check = Mock(return_value=passed)
                with (patch.object(sys, "argv", command), patch.multiple(
                    evidence_m3_native, verify_native_provider=Mock(return_value=provider),
                    stage_supplies=Mock(return_value=roots), freeze_source=freeze,
                    bind_oracle_lock=Mock(return_value=oracle_lock), supply_selection=check_supply,
                    replay_target=Mock(return_value={"status": "pass", "replay_errors": {},
                                                "legacy_continuity": {"status": "pass"}}),
                    verify_public_contracts=public_check, verify_platform=platform_check,
                    verify_differential=differential_check, verify_m0_continuity=m0_check,
                )):
                    self.assertEqual(evidence_m3_native.main(), int(mode in {"invalid-platform", "unverified-supply"}))

                report = json.loads((output / "native-evidence.json").read_bytes())
                self.assertEqual(report["formal_m3"]["status"], "incomplete")
                self.assertFalse(report["release_ready"])
                if mode in {"unverified-supply", "no-supplements"}:
                    for check in (public_check, platform_check, differential_check, m0_check):
                        check.assert_not_called()
                    for scope in (*evidence_m3_native.ACTUAL_64K_CASE_SCOPES.values(), "m0_full_continuity"):
                        self.assertEqual(report[scope]["status"], "not_evaluated")
                    continue
                inputs = {"supply_root": roots["m3-ubuntu-supply"], "product_source": source, "supply_refs": refs,
                          "handoff": handoff, "provider": provider["provider"], "toolchain_archive": compiler}
                public_check.assert_called_once_with(public["lanes"], cases.parent, selected_reports={}, **inputs)
                differential_check.assert_called_once_with(differential, cases.parent, oracle_root=roots["m3-oracle-inputs"],
                                                           selected_reports={}, **inputs)
                m0_check.assert_called_once_with(*m0_files, provider, product_source=source)
                self.assertEqual(report["actual_64k_public"], passed)
                self.assertEqual(report["actual_64k_differential"], passed)
                self.assertEqual(report["m0_full_continuity"], passed)
                if mode == "unselected-platform":
                    platform_check.assert_not_called()
                    self.assertEqual(report["actual_64k_platform"]["status"], "not_evaluated")
                else:
                    platform_check.assert_called_once_with(platform, cases.parent, oracle_root=roots["m3-oracle-inputs"],
                                                           selected_reports={}, **inputs)
                    self.assertEqual(report["actual_64k_platform"]["status"],
                                     "invalid" if mode == "invalid-platform" else "pass")

    def test_guest_id_conflicts_invalidate_only_the_groups_sharing_it(self):
        manifest = self.root / "cases.json"
        args = SimpleNamespace(actual_64k_cases_manifest=manifest, actual_64k_manifest=self.root / "endurance.json")
        roots = {"m3-ubuntu-supply": self.root, "m3-oracle-inputs": self.root}
        shared_id = str(uuid4())

        def pair(directory, report_id, capture):
            directory.mkdir(exist_ok=True)
            m, g = directory / "manifest.json", directory / "guest.json"
            write(m, {"capture": capture})
            write(g, {"report_id": report_id, "capture": capture})
            return {"manifest": archive_identity(m), "guest_report": archive_identity(g)}

        def score(selection, base, **inputs):
            lanes = selection.get("lanes", selection)
            registry = {key: inputs[key] for key in ("selected_reports",) if key in inputs}
            read_lanes(lanes, base, lanes, "selected", **registry)
            return {"status": "pass"}

        public = pair(self.root / "public", shared_id, "public")
        platform = pair(self.root / "platform", str(uuid4()), "platform")
        for mode in ("identical", "distinct", "conflict", "malformed-sibling", "duplicate-sibling",
                     "missing-peer-manifest", "bad-peer-manifest-checksum", "malformed-peer-manifest",
                     "bad-peer-manifest-shape", "missing-peer-manifest-ref", "bad-peer-guest-checksum",
                     "endurance-conflict", "endurance-malformed-sibling"):
            with self.subTest(mode=mode):
                differential = pair(self.root / "differential", str(uuid4()) if mode == "distinct" else shared_id,
                                    "public" if mode == "identical" else "different")
                peer_manifest = Path(differential["manifest"]["path"])
                peer_guest = Path(differential["guest_report"]["path"])
                if mode == "missing-peer-manifest":
                    peer_manifest.unlink()
                elif mode == "bad-peer-manifest-checksum":
                    peer_manifest.write_bytes(peer_manifest.read_bytes().replace(b"different", b"incorrect"))
                elif mode == "malformed-peer-manifest":
                    peer_manifest.write_bytes(b"{")
                    differential["manifest"] = archive_identity(peer_manifest)
                elif mode == "bad-peer-manifest-shape":
                    differential["manifest"] = None
                elif mode == "missing-peer-manifest-ref":
                    del differential["manifest"]
                elif mode == "bad-peer-guest-checksum":
                    peer_guest.write_bytes(peer_guest.read_bytes().replace(b"different", b"incorrect"))
                lanes = {"public": differential}
                if mode == "malformed-sibling":
                    lanes["sibling"] = {"manifest": {}}
                if mode == "duplicate-sibling":
                    lanes["sibling"] = pair(self.root / "sibling", shared_id, "different")
                endurance_lanes = {"endurance": platform}
                if mode.startswith("endurance-"):
                    endurance_lanes = {"endurance": differential}
                    lanes = {"public": platform}
                if mode == "endurance-malformed-sibling":
                    endurance_lanes = {"bad": {"manifest": {}}, **endurance_lanes}
                write(args.actual_64k_manifest, {"schema_version": 1, "lanes": endurance_lanes})
                write(manifest, {"schema_version": 1, "public": {"lanes": {"public": public}},
                                 "platform": {"lanes": {"tty": platform}}, "differential": {"lanes": lanes}})
                report = {}
                with patch.multiple(evidence_m3_native, verify_public_contracts=score, verify_endurance=score,
                                    verify_platform=score, verify_differential=score):
                    evidence_m3_native.replay_case_and_continuity_supplements(
                        args, report, self.root, roots, {}, {}, {"provider": {}}, None)
                self.assertEqual(report["actual_64k_platform"]["status"], "pass")
                conflicting = set()
                if mode not in ("identical", "distinct", "bad-peer-guest-checksum"):
                    contested = "actual_64k_endurance" if mode.startswith("endurance-") else "actual_64k_differential"
                    conflicting = {"actual_64k_public", contested}
                for scope in ("actual_64k_public", "actual_64k_differential", "actual_64k_endurance"):
                    invalid_guest = mode == "bad-peer-guest-checksum" and scope == "actual_64k_differential"
                    self.assertEqual(report[scope]["status"], "invalid" if scope in conflicting or invalid_guest else "pass")
                    if scope in conflicting:
                        self.assertIn(shared_id, report[scope]["reason"])

    def test_additional_supplement_paths_are_protected_before_any_output(self):
        self.fixture()
        cases = self.root / "cases.json"
        m0 = self.root / "m0.json"
        core = self.root / "core.json"
        output = self.repo / "out" / "replay"
        lane = self.root / "lane"
        lane.mkdir()
        guest = lane / "guest.json"
        write(guest, {})
        pair = {"manifest": {"path": "lane/manifest.json"}, "guest_report": {"path": "lane/guest.json"}}
        write(m0, {"schema_version": 1, "input_manifest": "core.json",
                   "provider_catalog": "catalogue.json", "full_archive": "full.zip"})
        command = [
            "evidence_m3_native.py", "--repo", str(self.repo), "--manifest", str(self.manifest),
            "--source-commit", self.commit, "--output-dir", str(output),
            "--actual-64k-cases-manifest", str(cases), "--m0-continuity-manifest", str(m0),
        ]
        for collision in ("lane", "qemu", "cache", "archive", "transport"):
            with self.subTest(collision=collision):
                pairs = {"public": pair}
                if collision == "lane":
                    pairs = {"public": {"manifest": {"path": str(output / "manifest.json")},
                                        "guest_report": {"path": str(output / "guest.json")}}}
                write(cases, {"schema_version": 1, "differential": {"lanes": pairs, "inputs": {
                    "oracle_cache": str(output / "cache") if collision == "cache" else "cache",
                }}})
                write(guest, {"qemu": {"rootfs": {"path": str(output / "initramfs.cpio.gz")}}} if collision == "qemu" else {})
                write(core, {"transports": [{"archive": {"path": str(output / "nested.zip")
                                                        if collision == "archive" else "nested.zip"},
                                             "root": str(output / "transport") if collision == "transport" else "transport"}]})
                with (patch.object(sys, "argv", command), self.assertRaises(SystemExit) as raised,
                      patch.object(evidence_m3_native, "verify_native_provider") as authenticate):
                    evidence_m3_native.main()
                self.assertEqual(raised.exception.code, 1)
                authenticate.assert_not_called()
                self.assertFalse(output.exists())

    def test_next_source_requires_exact_typescript_original_even_with_worktree_edits(self):
        self.fixture(typescript=True)
        self.workflow.write_text("{}", encoding="utf-8")
        process = self.verify()
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertEqual(json.loads(process.stdout)["artifact_count"], 16)
        del self.artifacts[5]
        del self.rows[5]
        self.rejects("complete reviewed workflow artifact set")

    def test_declared_oracle_lock_must_exist_in_the_provider_archive(self):
        self.fixture(lock_upload=True)
        report = self.replay_failure("missing-lock")
        self.assertIn("missing uploaded Oracle lock", report["native_evidence"]["reason"])

    def test_uploaded_oracle_lock_must_match_frozen_git_and_signed_acquisition(self):
        self.fixture(lock_upload=True, lock_bytes=b'{"version":"v0.0.0"}')
        report = self.replay_failure("changed-lock")
        self.assertIn("uploaded Oracle lock differs from exact Git", report["native_evidence"]["reason"])

    def test_historical_fixture_and_parent_resolve_from_frozen_product(self):
        source = self.root / "frozen"
        fixture = source / "examples/commander-transform.mjs"
        fixture.parent.mkdir(parents=True)
        fixture.write_bytes(b"historical Commander fixture")
        historical_leaf = fixture.with_name("historical-commander-input.mjs")
        historical_leaf.write_bytes(b"historical-only fixture")
        workspace = "/home/runner/work/qaplet/qaplet"
        originals = evidence_m3_native.mounts(
            {"m3-ubuntu-supply": self.root / "supply"}, source, workspace, ROOT / "toolchains/node-oracle.lock.json")
        self.assertEqual(originals.path(workspace + "/examples"), fixture.parent)
        self.assertEqual(originals.path(workspace + "/examples/" + fixture.name), fixture)
        self.assertEqual(originals.path(workspace + "/examples/" + historical_leaf.name), historical_leaf)

    def test_contradictory_outer_workload_lane_rejects_observed_run(self):
        source = self.root / "frozen"
        source.mkdir()
        native = self.root / "native"
        lifecycle = native / "out/m3-ci/results/lifecycle"
        (lifecycle / "run").mkdir(parents=True)
        write(lifecycle / "run/report.json", {"status": "observed"})
        write(lifecycle / "lane.json", {"status": "fail", "scope": "lifecycle", "target": "linux-x64",
                                        "schema": "qaplet-m3-ci-lane.v1", "formal_m3": False, "exit_code": 1})
        workspace = "/home/runner/work/qaplet/qaplet"
        originals = evidence_m3_native.mounts(
            {"m3-ubuntu-supply": self.root / "supply"}, source, workspace,
            ROOT / "toolchains/node-oracle.lock.json", native, workspace)
        with self.assertRaisesRegex(ValueError, "Contradictory native workload lane"):
            evidence_m3_native.target_selection(originals, native, workspace, "linux-x64", {}, {})

    def test_native_readback_must_name_the_same_producer_as_the_raw_workload(self):
        workspace = "/home/runner/work/qaplet/qaplet"
        source = self.root / "frozen"
        supply = self.root / "supply"
        native = self.root / "native"
        lifecycle = native / "out/m3-ci/results/lifecycle"
        (lifecycle / "run").mkdir(parents=True)
        supply.mkdir()
        subjects = {"source": "1" * 40, "recipe": "2" * 64, "sdk": "3" * 64}
        provider = {"source_commit": subjects["source"], "run_id": RUN, "attempt": 1}
        ci = {"commit": subjects["source"], "run_id": str(RUN), "run_attempt": "1"}
        host = dict(os="Linux", cpu="x86_64", execution_arch="x86_64", execution_mode="native",
                    kernel="Linux", page_size=4096)
        lineage = supply / "lineage.json"
        write(lineage, subjects)
        producer = {"path": workspace + "/out/m3-ci/supply/endurance/report.json",
                    "sha256": "4" * 64, "size_bytes": 42}
        raw = lifecycle / "run/report.json"
        write(raw, {"requested": 1000, "host": host, "producer": producer})
        verified = lifecycle / "verified.json"
        result_root = workspace + "/out/m3-ci/results/lifecycle"
        readback = {"scope": "platform", "mode": "lifecycle", "status": "pass", "count": 1000,
                    "host": host, "run": {**archive_identity(raw), "path": result_root + "/run/report.json"},
                    **subjects}
        lane = {"schema": "qaplet-m3-ci-lane.v1", "scope": "lifecycle", "target": "linux-x64",
                "status": "pass", "formal_m3": False, "exit_code": 0, "ci": ci, "host": host, **subjects,
                "lineage": {**archive_identity(lineage), "path": workspace + "/out/m3-ci/supply/lineage.json"},
                "invocations": [{"exit_code": 0}, {"exit_code": 0}]}
        for verified_producer in (producer, {**producer, "sha256": "5" * 64}):
            write(verified, {**readback, "producer": verified_producer})
            write(lifecycle / "lane.json", {
                **lane, "result": {**archive_identity(verified), "path": result_root + "/verified.json"}})
            originals = evidence_m3_native.mounts(
                {"m3-ubuntu-supply": supply}, source, workspace,
                ROOT / "toolchains/node-oracle.lock.json", native, workspace)
            if verified_producer == producer:
                result = evidence_m3_native.target_selection(
                    originals, native, workspace, "linux-x64", provider, subjects)
                self.assertEqual(result["workloads"]["lifecycle"], readback["run"])
            else:
                with self.assertRaisesRegex(ValueError, "Native workload readback contradicts"):
                    evidence_m3_native.target_selection(originals, native, workspace, "linux-x64", provider, subjects)

    def test_provider_metadata_cannot_substitute_a_different_run_or_original(self):
        self.fixture()
        rows, artifacts = copy.deepcopy((self.rows, self.artifacts))
        for mutation, reason in (
            (lambda: self.rows[1]["workflow_run"].update(id=RUN + 1), "run/ref/source mismatch"),
            (lambda: self.rows[1]["workflow_run"].update(head_sha="2" * 40), "run/ref/source mismatch"),
            (lambda: self.rows[1]["workflow_run"].update(head_branch="codex/stale"), "run/ref/source mismatch"),
            (lambda: self.rows[1]["workflow_run"].update(head_repository_id=1), "run/ref/source mismatch"),
            (lambda: self.rows[1].update(expired=True), "Expired provider original"),
            (lambda: self.rows[1].update(url=self.rows[0]["url"]), "wrong provider artifact path"),
            (lambda: self.rows[1].update(size_in_bytes=self.rows[1]["size_in_bytes"] + 1), "identity differs"),
            (lambda: self.rows.append(self.rows[1]), "Duplicate or invalid provider catalogue identity"),
            (lambda: self.rows.pop(), "ID/name mismatch"),
            (lambda: self.artifacts.pop(), "complete reviewed workflow artifact set"),
            (lambda: self.artifacts[1].update(id=self.artifacts[0]["id"]), "Duplicate or invalid artifact identity"),
            (lambda: self.artifacts[1]["archive"].update(sha256="3" * 64), "identity differs"),
        ):
            with self.subTest(reason=reason):
                self.rows = copy.deepcopy(rows)
                self.artifacts[:] = copy.deepcopy(artifacts)
                mutation()
                self.rejects(reason)
        self.artifacts[:] = artifacts
        self.rows = rows
        self.rejects("reviewed source commit", source="4" * 40)
        self.selection["attempt"] = 3
        self.rejects("complete reviewed workflow artifact set")

    def test_matching_catalogue_digest_does_not_hide_corrupt_zip_member(self):
        self.fixture()
        archive = self.artifacts[0]["archive"]
        original = Path(archive["path"])
        data = original.read_bytes()
        payload = SUPPLIES[0].encode()
        self.assertEqual(data.count(payload), 3)
        # Preserve both ZIP headers and their original CRC. Refresh the outer
        # identities so only reading the regular member can find the damage.
        first = data.index(payload)
        start = data.index(payload, first + len(payload))
        original.write_bytes(data[:start] + b"X" + data[start + 1:])
        archive.update(archive_identity(original))
        self.rows[0]["digest"] = "sha256:" + archive["sha256"]
        self.rejects("Bad CRC")
        with self.assertRaisesRegex(zipfile.BadZipFile, "Bad CRC"):
            verify_native_provider(self.manifest, self.repo, self.commit, guest_stage=self.root / "stage")

    def test_guest_supply_still_requires_declared_member_length_after_crc(self):
        self.fixture(typescript=True)
        archive = self.artifacts[0]["archive"]
        path = Path(archive["path"])
        data = bytearray(path.read_bytes())
        # Only increase the uncompressed size in the single central directory
        # entry. The stored bytes and their CRC still agree.
        offset = data.index(b"PK\x01\x02") + 24
        data[offset:offset + 4] = (len(SUPPLIES[0]) + 1).to_bytes(4, "little")
        path.write_bytes(data)
        archive.update(archive_identity(path))
        self.rows[0]["digest"] = "sha256:" + archive["sha256"]
        self.write_selection()
        for stage in (None, self.root / "stage"):
            with self.subTest(stage=stage), self.assertRaisesRegex(ValueError, "Provider ZIP member size mismatch"):
                verify_native_provider(self.manifest, self.repo, self.commit, guest_stage=stage)

    def test_explicit_paths_must_identify_the_original_without_aliases(self):
        self.fixture()
        archive = self.artifacts[0]["archive"]
        original = Path(archive["path"])
        archive["path"] = str(original) + "/"
        self.rejects("path alias")
        archive["path"] = str(original.with_name("replacement.zip"))
        self.rejects("path/name alias or mismatch")
        alias = self.root / "alias" / original.name
        alias.parent.mkdir()
        os.link(original, alias)
        archive["path"] = str(alias)
        self.rejects("unaliased regular file")
        alias.unlink()
        raw = original.read_bytes()
        original.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
        archive["path"] = str(original)
        self.rejects("SHA-256/size mismatch")


if __name__ == "__main__":
    unittest.main()
