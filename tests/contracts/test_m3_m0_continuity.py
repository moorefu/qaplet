"""M3 same-source continuity requires the original M0 Full evidence."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from evidence_m3_m0_continuity import verify_m0_continuity

SOURCE = "a" * 40
RUN = 101
REPOSITORY = "example/qaplet"
REPOSITORY_ID = 202


def provider_row(number, name, raw):
    endpoint = f"https://api.github.com/repos/{REPOSITORY}/actions/artifacts/{number}"
    return {
        "id": number, "name": name, "expired": False, "url": endpoint, "archive_download_url": endpoint + "/zip",
        "digest": "sha256:" + hashlib.sha256(raw).hexdigest(), "size_in_bytes": len(raw),
        "workflow_run": {"id": RUN, "repository_id": REPOSITORY_ID, "head_repository_id": REPOSITORY_ID,
                         "head_branch": "acceptance", "head_sha": SOURCE},
    }


class M0Continuity(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.catalogue = self.root / "github-artifacts.json"
        self.selection = self.root / "derived.json"
        self.full = self.root / f"1-m0-full-core-{SOURCE}.zip"
        self.m3 = {"status": "verified", "scope": "m3-native-provider-originals",
                   "provider": {"repository": REPOSITORY, "repository_id": REPOSITORY_ID,
                                "source_commit": SOURCE, "run_id": RUN + 1}}
        self.inner_archive = self.root / "2.zip"
        with zipfile.ZipFile(self.inner_archive, "w") as bundle:
            bundle.writestr("offline/result.log", "original")
        raw_inner = self.inner_archive.read_bytes()
        self.inner = provider_row(2, f"m0-offline-{SOURCE}", raw_inner)
        self.manifest = {
            "schema_version": 1, "profile": "full",
            "producers": {"startup": "/original/build-info.json", "io": "/original/io/build-info.json",
                          "pages64k": "/original/pages64k/build-info.json"},
            "startup_reports": ["/original/startup.json"], "io_reports": ["/original/io.json"],
            "pages64k_reports": ["/original/pages64k.json"], "offline_report": "/original/offline.json",
            "offline_recipe_comparison": "/original/recipe-comparison.json",
            "transports": [{"id": 2, "name": self.inner["name"], "root": "/original",
                            "archive": {"path": "/original/2.zip", "size_bytes": len(raw_inner),
                                        "sha256": self.inner["digest"].removeprefix("sha256:")}}],
        }
        extracted = self.root / "extracted"
        (extracted / "offline").mkdir(parents=True)
        (extracted / "offline/result.log").write_bytes(b"original")
        selection = {**self.manifest, "transports": [
            {**self.manifest["transports"][0], "root": str(extracted),
             "archive": {**self.manifest["transports"][0]["archive"], "path": str(self.inner_archive)}}
        ], "path_mappings": [{"source": "/original", "root": str(extracted)}]}
        self.selection.write_text(json.dumps(selection), encoding="utf-8")
        self.write_original(raw_inner)

    def write_original(self, inner):
        with zipfile.ZipFile(self.full, "w") as bundle:
            bundle.writestr("manifest.json", json.dumps(self.manifest))
            bundle.writestr("archives/provider-catalog.json", json.dumps({"total_count": 1, "artifacts": [self.inner]}))
            if inner is not None:
                bundle.writestr("archives/2.zip", inner)
        external = provider_row(1, f"m0-full-core-{SOURCE}", self.full.read_bytes())
        self.catalogue.write_text(json.dumps({"total_count": 1, "artifacts": [external]}), encoding="utf-8")

    def verify(self):
        return verify_m0_continuity(self.selection, self.catalogue, self.full, self.m3)

    def test_source_join_rejects_a_different_m3_commit(self):
        self.m3["provider"]["source_commit"] = "b" * 40
        with self.assertRaisesRegex(ValueError, "M0 Full.*same product source"):
            self.verify()

    def test_m3_job_summary_cannot_supply_the_product_identity(self):
        self.m3 = {"status": "pass", "scope": "native-summary", "source": SOURCE}
        with self.assertRaisesRegex(ValueError, "Verified M3 native provider originals required"):
            self.verify()

    def test_embedded_provider_row_must_match_the_enclosing_m0_run(self):
        self.inner["workflow_run"]["id"] = RUN + 1
        self.write_original(self.inner_archive.read_bytes())
        with self.assertRaisesRegex(ValueError, "provider run/ref/source mismatch"):
            self.verify()


    def test_aggregate_summary_cannot_replace_the_original_input_selection(self):
        self.selection.write_text(json.dumps({"status": "pass", "m0_core_status": "pass"}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "original M0 Full manifest"):
            self.verify()

    def test_outer_archive_bytes_must_match_the_provider(self):
        raw = self.full.read_bytes()
        self.full.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
        with self.assertRaisesRegex(ValueError, "SHA-256/size mismatch"):
            self.verify()

    def test_inner_archive_must_be_original_even_with_a_valid_outer_digest(self):
        raw = self.inner_archive.read_bytes()
        for inner, reason in ((None, "missing original ZIP"), (b"x" * len(raw), "nested ZIP SHA-256/size mismatch")):
            with self.subTest(reason=reason):
                self.write_original(inner)
                with self.assertRaisesRegex(ValueError, reason):
                    self.verify()

    def test_authentic_zip_and_catalogue_cannot_substitute_missing_core_execution(self):
        with self.assertRaisesRegex(ValueError, "M0 Full Core replay failed"):
            self.verify()


if __name__ == "__main__":
    unittest.main()
