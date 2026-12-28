# SPDX-License-Identifier: MIT
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import tag_routing as router


class TagRouting(unittest.TestCase):
    def setUp(self):
        self.version = "v0.3.0-alpha.3"
        self.facts = dict(tree="a"*40, base="b"*40, workflow="c"*64, inputs="d"*64)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        archive = "qaplet-0.3.0-alpha.3.zip"
        names = ["SBOM.json", "SOURCES.json", "THIRD-PARTY-NOTICES.md", "CHANGELOG.md", "RELEASE-NOTES.md", archive]
        hashes = {}
        for name in names:
            (self.directory / name).write_bytes(name.encode())
            hashes[name] = router.sha(name.encode())
        sums = "".join(f"{digest}  {name}\n" for name, digest in hashes.items()).encode()
        (self.directory / "SHA256SUMS").write_bytes(sums)
        hashes["SHA256SUMS"] = router.sha(sums)
        licenses = dict(sbom=hashes["SBOM.json"], sources=hashes["SOURCES.json"], npm=["example"],
                        notices={"THIRD-PARTY-NOTICES.md": hashes["THIRD-PARTY-NOTICES.md"]})
        targets = ("linux-x64", "linux-arm64", "win-x64", "darwin-x64", "darwin-arm64")
        observed = dict(run_id="99", attempt="3", event="pull_request", commit="3"*40, gate=181,
                        raw_reports={host: 1 for host in targets})
        push = dict(run_id="100", attempt="1", event="push", commit="1"*40, gate=84)

        def launch(digest, version):
            return dict(archive=digest, program="c"*64, exit=0, stderr="",
                        stdout=f"qaplet {version} (Embed SDK ABI 1)\n")

        profiles = dict(product=launch(hashes[archive], self.version[1:]), sdk=launch("f"*64, "0.2.0-alpha.3"))
        platforms = {name: dict(external_host="scalar: 42; closed: true", profiles=profiles)
                     for name in ("Linux", "Windows")}
        roles = ("qualification-evidence-bundle", "qualification-m3-ubuntu-sdk", "qualification-offline-trial",
                 "main-evidence-bundle", "main-portable-supply")
        originals = {k: dict(artifact_id=i, sha256="f"*64, expires_at="2027-02-01T00:00:00Z")
                     for i, k in enumerate(roles, start=1)}
        common = dict(repository=dict(full_name="moorefu/qaplet", id=55), workflow_id=22,
                      path=".github/workflows/ci.yml", status="completed", conclusion="success")
        self.runs = {
            "main": json.dumps(dict(common, id=100, run_attempt=1, event="push", head_branch="main",
                                    head_sha="1"*40)).encode(),
            "qualification": json.dumps(dict(common, id=99, run_attempt=3, event="pull_request",
                                             head_sha="2"*40)).encode(),
        }
        originals.update({name: dict(sha256=router.sha(payload)) for name, payload in self.runs.items()})
        evidence = dict(originals=originals, platforms=platforms, hosted=dict(qualification=observed, main=push))
        self.manifest = dict(release_version=self.version, release_channel="preview", release_ready=False,
                             source_tree="a"*40, release_commit="1"*40, product_source_commit="2"*40,
                             qualified_merge_commit="3"*40, qualification_run_id="99", qualification_attempt="3",
                             product_profile="Network + Installer", sdk_abi=1, sdk_profile="default", sdk_sha256="f"*64,
                             sdk_version="0.2.0-alpha.3", build_recipe={"flags": ["network", "installer"]},
                             artifact_sha256=hashes[archive], attachments=hashes, programs={"qaplet.com": "c"*64},
                             toolchain_identity={"compiler": "cosmocc"}, dependency_locks={"runtime": "e"*64},
                             evidence_inventory=evidence, license_inventory=licenses, main_push=push)
        verified = router.inventory(self.version, json.dumps(self.manifest).encode(), self.directory)
        self.proof = dict(verified, run_id=99, attempt=3, event="pull_request", repository="moorefu/qaplet",
                          level="qualification", required=181, passed=181, failures=[], conclusion="success",
                          required_build="success", completed_at="2025-12-30T00:00:00Z",
                          valid_until="2027-01-01T00:00:00Z",
                          source=dict(self.facts, head="2"*40, commit="3"*40))
        self.receipt = dict(release_version=self.version, release_channel="preview",
                            source_tree="a"*40, release_commit="1"*40, product_source_commit="2"*40,
                            qualified_merge_commit="3"*40, verified_qualification=self.proof,
                            verified_product=verified)

    def classify(self, pin=None, version=None):
        manifest = json.dumps(self.manifest).encode()
        self.receipt["manifest_sha256"] = router.sha(manifest)
        data = json.dumps(self.receipt).encode()
        d = router.route(version or self.version, data, pin or router.sha(data),
                         datetime(2026, 1, 1, tzinfo=timezone.utc), lambda *args: self.facts,
                         manifest=manifest, directory=self.directory, runs=self.runs)
        self.assertFalse(d["release_ready"] or d["publish"] or d["preview_ready"])
        self.assertIn("win-x64 product smoke", d["tasks"])
        self.assertIn("linux-x64 product smoke", d["tasks"])
        return d["route"]

    def test_preview_still_requires_release_contracts(self):
        self.assertEqual(self.classify(), "verify_release_only")
        self.assertEqual(self.classify(pin="0"*64), "full_qualification_required")
        self.assertEqual(self.classify(version="v0.3.0"), "full_qualification_required")

    def test_main_run_cannot_be_missing_or_aliased_in_both_records(self):
        push = self.manifest["main_push"]
        for key in ("run_id", "attempt"):
            for value in (None, False, True, 1, "0", "01", "-1", " 1", "1.0", "99", "999"):
                with self.subTest(key=key, value=value), patch.dict(push, {key: value}):
                    if value is None:
                        del push[key]
                    self.assertEqual(self.classify(), "full_qualification_required")
        with patch.dict(self.runs, clear=True):
            self.assertEqual(self.classify(), "full_qualification_required")

    def test_wrong_run_origin_rejected_even_with_new_inventory_digests(self):
        for kind in self.runs:
            raw = json.loads(self.runs[kind])
            for key, bad in dict(id=0, run_attempt=True, event="dispatch", head_sha="3"*40, workflow_id=77,
                                 path=".github/workflows/other.yml", repository={"full_name": "other", "id": 55},
                                 status="in_progress", conclusion="failure", head_branch="topic").items():
                if kind == "qualification" and key == "head_branch":
                    continue
                changed = json.dumps(dict(raw, **{key: bad})).encode()
                evidence = self.manifest["evidence_inventory"]
                with self.subTest(kind=kind, field=key), patch.dict(self.runs, {kind: changed}), \
                        patch.dict(evidence["originals"][kind], sha256=router.sha(changed)):
                    with self.assertRaises(ValueError):
                        router.check_runs(self.manifest, self.runs)
                    self.assertEqual(self.classify(), "full_qualification_required")

    def test_each_run_requires_positive_integer_repository_and_workflow_ids(self):
        evidence = self.manifest["evidence_inventory"]
        for kind in self.runs:
            for field, identity in (("repository", 55), ("workflow", 22)):
                for expected, bad in ((identity, float(identity)), (1, True), (identity, identity + 1),
                                      (0, 0), (-1, -1)):
                    runs = {}
                    for role, payload in self.runs.items():
                        record = json.loads(payload)
                        value = bad if role == kind else expected
                        if field == "repository":
                            record["repository"]["id"] = value
                        else:
                            record["workflow_id"] = value
                        runs[role] = json.dumps(record).encode()
                    digests = {role: dict(sha256=router.sha(data)) for role, data in runs.items()}
                    with self.subTest(kind=kind, field=field, value=bad), patch.dict(evidence["originals"], digests):
                        with self.assertRaises(ValueError):
                            router.check_runs(self.manifest, runs)

    def test_wrong_evidence_fails_closed(self):
        for key, value in dict(source={}, repository="some/other", level="smoke", required_build="failure",
                               conclusion="cancelled", attempt=0, valid_until="2025-01-01T00:00:00Z", passed=180, failures=None,
                               recipe="0"*64, toolchain=None, profile=False, artifact="", raw_inventory=None).items():
            with self.subTest(key=key), patch.dict(self.proof, {key: value}):
                self.assertEqual(self.classify(), "full_qualification_required")
        self.receipt.pop("verified_qualification")
        self.assertEqual(self.classify(), "full_qualification_required")

    def test_even_repinned_inconsistent_inputs_force_full_qualification(self):
        for key, value in dict(dependency_locks={}, main_push={}, qualified_merge_commit="4"*40,
                               artifact_sha256="f"*64, sdk_abi=True, sdk_version="0.3.0-alpha.3",
                               build_recipe={"different": True}, license_inventory={}, product_profile="default",
                               qualification_attempt="2", release_ready=True).items():
            with self.subTest(key=key), patch.dict(self.manifest, {key: value}):
                self.assertEqual(self.classify(), "full_qualification_required")
        evidence = self.manifest["evidence_inventory"]
        with patch.dict(evidence["originals"]["qualification-evidence-bundle"], expires_at="2025-12-31T00:00:00Z"):
            self.assertEqual(self.classify(), "full_qualification_required")
        with patch.dict(evidence["platforms"], clear=True):
            self.assertEqual(self.classify(), "full_qualification_required")
        with patch.dict(self.proof, completed_at="2026-02-01T00:00:00Z"):
            self.assertEqual(self.classify(), "full_qualification_required")
        with patch.dict(evidence["hosted"]["qualification"], raw_reports={"win-x64": 5}):
            self.assertEqual(self.classify(), "full_qualification_required")

    def test_local_attachments_are_checked_against_the_verified_manifest(self):
        (self.directory / "SBOM.json").write_bytes(b"changed")
        self.assertEqual(self.classify(), "full_qualification_required")
        (self.directory / "SBOM.json").unlink()
        self.assertEqual(self.classify(), "full_qualification_required")

    def test_same_tree_with_wrong_parents_or_unreachable_tag(self):
        a, b, c = ("1"*40, "2"*40, "3"*40)
        for base in (b"", a.encode()):
            replies = [a.encode(), b"main", base, b"tree", b"tree", b"tree",
                       b"base " + b.encode(), b"other " + b.encode()]
            with patch.object(router, "git", side_effect=replies), self.assertRaises(ValueError):
                router.identity(self.version, a, b, c)
