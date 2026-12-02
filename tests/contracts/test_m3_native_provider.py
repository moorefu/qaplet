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
from unittest.mock import Mock, patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import evidence_m3_native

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
        self.git("init", "-q")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True,
                              text=True, encoding="utf-8").stdout.strip()

    def fixture(self, *, typescript=False, lock_upload=False, lock_bytes=None):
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

    def verify(self, source=None):
        write(self.catalogue, {"total_count": len(self.rows), "artifacts": self.rows})
        self.selection["provider_catalog"] = archive_identity(self.catalogue)
        write(self.manifest, self.selection)
        return subprocess.run([
            sys.executable, "-B", str(ROOT / "scripts/evidence_m3_native_provider.py"),
            "--repo", str(self.repo), "--manifest", str(self.manifest),
            "--source-commit", source or self.commit
        ], capture_output=True, text=True, encoding="utf-8", timeout=30)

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

    def test_verified_catalogue_does_not_establish_native_execution(self):
        self.fixture()
        report = self.replay_failure("replay")
        self.assertEqual(report["provider"]["artifact_count"], 15)
        self.assertEqual(report["native_evidence"]["status"], "invalid")
        self.assertEqual(report["formal_m3"]["status"], "incomplete")
        self.assertEqual(report["local_useful_cli"]["status"], "not_evaluated")
        self.assertEqual(report["historical_m2"]["status"], "not_evaluated")
        self.assertFalse(report["release_ready"])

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

        for index, (native, guest_valid, exit_code) in enumerate((
            ("incomplete", True, 1), ("pass", False, 1), ("pass", True, 0),
        )):
            with self.subTest(native=native, guest_valid=guest_valid):
                write(guest, {"schema_version": 1 if guest_valid else True, "lanes": {"selected": "pair"}})
                output = self.repo / "out" / str(index)
                with patch.multiple(
                    evidence_m3_native, verify_native_provider=Mock(return_value=provider),
                    stage_supplies=Mock(return_value={"m3-ubuntu-supply": supply_root}),
                    freeze_source=Mock(return_value=source), bind_oracle_lock=Mock(return_value=driver),
                    supply_selection=Mock(return_value=(refs, handoff, compiler, {})),
                    replay_target=Mock(return_value={"status": native, "replay_errors": {}}),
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
                    self.assertEqual(report["linux_windows_full"]["status"], "pass")
                    self.assertEqual(report["actual_64k_endurance"]["status"], "pass" if guest_valid else "invalid")
                    if guest_valid:
                        evidence_m3_native.verify_endurance.assert_called_once_with(
                            {"selected": "pair"}, guest.parent, supply_root=supply_root, product_source=source,
                            supply_refs=refs, handoff=handoff, provider=provider_run, toolchain_archive=compiler,
                        )
                    else:
                        evidence_m3_native.verify_endurance.assert_not_called()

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
