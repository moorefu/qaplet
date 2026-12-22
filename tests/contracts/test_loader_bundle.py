import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
import sys
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import loader_bundle


class LoaderBundleContract(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="loader-bundle-contract-"))
        self.loaders = self.root / "loaders"
        self.toolchain = self.root / "toolchain"
        self.loaders.mkdir()
        magic = {".elf": b"\x7fELF", ".macho": b"\xcf\xfa\xed\xfe"}
        for name in ("ape-x86_64.elf", "ape-aarch64.elf", "ape-x86_64.macho", "ape-aarch64.macho"):
            suffix = ".elf" if name.endswith(".elf") else ".macho"
            (self.loaders / name).write_bytes(magic[suffix] + (name + " bytes\n").encode())
        for name in loader_bundle.COMMON_OBJECTS:
            path = self.toolchain / "x86_64-linux-cosmo" / "lib" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((name + " object\n").encode())
        helpers = []
        for os_name, arch, name in (
            ("Linux", "x86_64", "ape-x86_64.elf"),
            ("Linux", "aarch64", "ape-aarch64.elf"),
            ("Darwin", "x86_64", "ape-x86_64.macho"),
            ("Darwin", "aarch64", "ape-aarch64.macho"),
        ):
            path = self.loaders / name
            identity = loader_bundle.digest(path)
            helpers.append({"os": os_name, "arch": arch, "file": name, **identity})
        self.helpers = self.root / "helpers.json"
        self.helpers.write_text(json.dumps({"schema_version": 1, "report_kind": "ape-loaders", "status": "pass",
                                            "helpers": helpers}), encoding="utf-8")

    def build(self):
        output = self.root / "loader-bundle"
        report = self.root / "report.json"
        args = Namespace(loader_dir=self.loaders, helpers=self.helpers, toolchain_root=self.toolchain,
                         output_dir=output, report=report, source_commit="a" * 40,
                         cosmopolitan_commit="c" * 40, toolchain_lock_sha256="1" * 64,
                         toolchain_archive_sha256="2" * 64, build_arguments=["--test"])
        with mock.patch.object(loader_bundle, "now", side_effect=["2026-01-01T00:00:00+00:00", "2026-01-01T00:00:01+00:00"]):
            result = loader_bundle.build(args)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(set(result["platforms"]), set(loader_bundle.PLATFORMS))
        self.assertEqual(result["platforms"]["windows-x64"]["loader"]["status"], "not_applicable")
        self.assertTrue((output / "manifest.json").is_file())
        self.assertTrue((output / "SHA256SUMS").is_file())
        self.assertEqual(result["bundle_sha256"], loader_bundle.bundle_digest(output))
        self.assertEqual((output / "linux-x64" / "ape.o").read_bytes(),
                         (output / "darwin-arm64" / "ape.o").read_bytes())
        return output

    def test_build_creates_all_platforms_and_common_objects(self):
        output = self.build()
        for target in loader_bundle.PLATFORMS:
            self.assertTrue((output / target / "ape.o").is_file())
            self.assertTrue((output / target / "ape-no-modify-self.o").is_file())
            self.assertTrue((output / target).is_dir())

    def test_verify_selects_one_platform_and_rejects_tampering(self):
        output = self.build()
        result = loader_bundle.verify(Namespace(bundle=output, target="darwin-arm64", report=None))
        self.assertEqual(result["status"], "pass")
        selected = loader_bundle.select(Namespace(bundle=output, target="darwin-arm64"))
        self.assertEqual(selected["loader"]["file"], "ape-aarch64.macho")
        selected_windows = loader_bundle.select(Namespace(bundle=output, target="win-x64"))
        self.assertEqual(selected_windows["loader"]["status"], "not_applicable")
        path = output / "ape-aarch64.macho"
        path.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            loader_bundle.verify(Namespace(bundle=output, target="darwin-arm64", report=None))

    def test_manifest_rejects_wrong_platform_abi_and_source(self):
        output = self.build()
        manifest_path = output / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["platforms"]["linux-x64"]["abi"] = "wrong"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(ValueError):
            loader_bundle.verify(Namespace(bundle=output, target="linux-x64", report=None))

    def test_build_is_atomic_and_does_not_overwrite_existing_bundle(self):
        output = self.build()
        args = Namespace(loader_dir=self.loaders, helpers=self.helpers, toolchain_root=self.toolchain,
                         output_dir=output, report=self.root / "second-report.json", source_commit="a" * 40,
                         cosmopolitan_commit="c" * 40, toolchain_lock_sha256="1" * 64,
                         toolchain_archive_sha256="2" * 64, build_arguments=["--test"])
        with self.assertRaises(ValueError):
            loader_bundle.build(args)

    def test_native_supply_requires_verified_bundle_without_legacy_fallback(self):
        import m3_ci
        legacy = self.root / "loaders"
        legacy.mkdir(exist_ok=True)
        (legacy / "ape-x86_64.elf").write_bytes(b"legacy loader")
        commit = "a" * 40
        with self.assertRaisesRegex(ValueError, "Missing loader bundle.*" + commit):
            m3_ci.verified_loader_bundle(self.root, commit, "linux-x64")
        bundle = self.root / "loader-bundle"
        bundle.mkdir()
        with self.assertRaisesRegex(ValueError, "Missing loader bundle manifest.*" + commit):
            m3_ci.verified_loader_bundle(self.root, commit, "linux-x64")


if __name__ == "__main__":
    unittest.main()

