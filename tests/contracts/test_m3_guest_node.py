# SPDX-License-Identifier: MIT
"""Read-only input and output contracts for the M3 ARM64 guest runner."""
from io import BytesIO
import json
from pathlib import Path
import sys
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from m3_guest_node import (ORACLE_LIBRARY_LOCK, cached_oracle_binary, checked, export_endurance, export_oracle,
                           replay as replay_guest, replay_evidence,
                           replay_transport, verify_oracle_library_inventory)
from m3_guest_node_platform import (export, replay as replay_platform, verified_python_runtime,
                                    verify_python_package_members)
from m3_guest_node_resources import export as export_resources


class GuestNodeContract(unittest.TestCase):
    def test_transport_rejects_wrong_schema_page_size_or_selected_supplier_before_raw_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            supplier = root / "supplier.json"
            supplier.write_text("{}", encoding="utf-8")
            manifest, guest = root / "manifest.json", root / "guest.json"
            selected = {"supplier": checked(supplier)}
            expected = {"schema_version": 1, "page_size": 65536, "files": [], "commands": [], **selected}
            for field, value in (("schema_version", 2), ("page_size", 4096),
                                 ("supplier", {**selected["supplier"], "sha256": "0" * 64})):
                with self.subTest(field=field):
                    manifest.write_text(json.dumps({**expected, field: value}), encoding="utf-8")
                    guest.write_text(json.dumps({"schema_version": 1, "report_kind": "arm64-guest", "status": "fail",
                                                 "guest": {"page_size": 65536}, "qemu": {"protocol": {"version": 2}},
                                                 "manifest": checked(manifest)}), encoding="utf-8")
                    with patch("m3_guest_node.verify_guest_transport", side_effect=AssertionError("must reject before raw replay")):
                        with self.assertRaisesRegex(ValueError, "manifest schema|manifest selection"):
                            replay_transport(replay_evidence(None), {}, guest, manifest, [], [], selections=selected,
                                             failed_exits={"example": 137})

    def test_replay_binds_a_relocated_provider_zip_to_its_original_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            supplier = root / 'supplier.json'
            supplier.write_text('{}', encoding='utf-8')
            dist = root / 'dist'
            dist.mkdir()
            sdk = dist / 'sdk.zip'
            sdk.write_bytes(b'original SDK')
            provider = root / 'retained' / 'archive.zip'
            provider.parent.mkdir()
            provider.write_bytes(b'original provider')
            paths = root / 'paths.json'
            paths.write_text(json.dumps({'path_mappings': [{'source': 'old-provider', 'root': 'retained'}]}),
                             encoding='utf-8')
            producer = {'native_toolchain': {'original_tree': 'old-provider/tree'},
                        'toolchain': {'archive': checked(provider)},
                        'sdk_recipe': {'git_commit': 'a' * 40, 'sha256': 'b' * 64},
                        'package': {**checked(sdk), 'file': sdk.name}}
            args = SimpleNamespace(operation='verify-endurance', output=root / 'verified.json', supplier=supplier,
                                   distribution=dist, paths=paths, endurance=None, example_report=None, example_host=None,
                                   manifest=None, guest_report=None, oracle_acquisition=None, oracle_libraries=None,
                                   product_manifest=None, product_report=None, batch_root=None)
            self.assertFalse(replay_guest(args, lambda *_: producer))
            verified = json.loads(args.output.read_bytes())
            self.assertEqual(verified['provider_zip'], {**checked(provider), 'original_path': 'old-provider/archive.zip'})

            provider.write_bytes(b'changed provider')
            args.output = root / 'rejected.json'
            self.assertTrue(replay_guest(args, lambda *_: producer))
            rejected = json.loads(args.output.read_bytes())
            self.assertIn('Original bytes changed', rejected['reason'])

    def test_read_only_oracle_selection_requires_a_retained_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary = root / "node"
            binary.write_bytes(b"locked executable")
            archive = root / "node-original.tar.xz"
            with tarfile.open(archive, "w:xz") as package:
                package.add(binary, arcname="node-original/bin/node")
            target = {"archive": archive.name, "binary": "bin/node", "sha256": checked(archive)["sha256"]}
            with self.assertRaises(OSError):
                cached_oracle_binary(root, target)
            self.assertFalse((root / "executables").exists())
            retained = root / "executables/linux-arm64/node"
            retained.parent.mkdir(parents=True)
            retained.write_bytes(binary.read_bytes())
            self.assertEqual(cached_oracle_binary(root, target)[0], retained)
            retained.write_bytes(b"stale executable!")
            with self.assertRaisesRegex(ValueError, "differs from the locked archive"):
                cached_oracle_binary(root, target)
            self.assertEqual(retained.read_bytes(), b"stale executable!")

    def test_export_does_not_replace_occupied_inputs_or_create_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inputs = root / "inputs"
            inputs.mkdir()
            original = inputs / "original"
            original.write_bytes(b"retained bytes")
            args = SimpleNamespace(output=root / "manifest.json")
            bundle = root / "apps.tar.gz"
            with patch("m3_guest_node_platform.app_sources", side_effect=AssertionError("must reject before reading inputs")):
                with self.assertRaisesRegex(ValueError, "fresh POSIX guest input"):
                    export(args, bundle, None)
            self.assertFalse(bundle.exists())
            self.assertFalse(args.output.exists())
            self.assertEqual(original.read_bytes(), b"retained bytes")

    def test_exports_reject_their_reserved_output_names_before_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle = root / "apps.tar.gz"
            seed = root / "input.bin"
            for name in (bundle, root / 'APPS.TAR.GZ'):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, "reserved .* path"):
                    export(SimpleNamespace(output=name), bundle, None)
            for name in (seed, root / 'INPUT.BIN'):
                for method in (export_endurance, lambda args: export_resources(args, seed)):
                    with self.subTest(name=name, method=method), self.assertRaisesRegex(ValueError, "reserved .* path"):
                        method(SimpleNamespace(output=name, profile="mixed"))
            self.assertEqual(list(root.iterdir()), [])

    def test_python_observer_cannot_choose_its_own_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "python-runtime.tar.gz"
            with tarfile.open(archive, "w:gz"):
                pass
            python_report = root / "python.json"
            python_report.write_text(json.dumps({"status": "pass", "metadata": [], "packages": [], "members": [],
                                                "bundle": checked(archive)}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Locked ARM64 Python"):
                verified_python_runtime(replay_evidence(None), python_report)

    def test_python_bundle_member_must_match_its_source_in_the_signed_package(self):
        import hashlib

        package = BytesIO()
        with tarfile.open(fileobj=package, mode='w', encoding='utf-8') as archive:
            member = tarfile.TarInfo('./usr/bin/python3.12')
            data = b'archived original'
            member.size = len(data)
            archive.addfile(member, BytesIO(data))
        receipt = {'source': './usr/bin/python3.12', 'target': 'bin/python3.12',
                   'size_bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        verify_python_package_members(package.getvalue(), [receipt])
        receipt['sha256'] = hashlib.sha256(b'alt runtime bytes').hexdigest()
        with self.assertRaisesRegex(ValueError, 'Signed ARM64 Python package member'):
            verify_python_package_members(package.getvalue(), [receipt])

    def test_oracle_export_resolves_relative_provider_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            library = root / 'retained' / 'libm.so.6'
            library.parent.mkdir()
            library.write_bytes(b'library')
            source = 'provider/libm.so.6'
            paths = root / 'paths.json'
            paths.write_text(json.dumps({'path_mappings': [{'source': 'provider', 'root': 'retained'}]}),
                             encoding='utf-8')
            acquisition = root / 'acquisition.json'
            libraries = root / 'libraries.json'
            for receipt in (acquisition, libraries):
                receipt.write_text('{}', encoding='utf-8')
            args = SimpleNamespace(output=root / 'manifest.json', oracle_acquisition=acquisition,
                                   oracle_libraries=libraries, oracle_cache=root / 'cache', paths=paths)

            def resolve(_args, evidence, *, allow_extract):
                self.assertTrue(allow_extract)
                self.assertEqual(evidence.read(source), b'library')
                return [checked(evidence.resolve(source))], {}

            with (patch('m3_guest_node.oracle_inputs', side_effect=resolve),
                  patch('m3_guest_node.oracle_commands', return_value=[])):
                export_oracle(args)
            selected = json.loads(args.output.read_bytes())['files'][0]
            self.assertEqual(selected, checked(library))

    def test_oracle_library_inventory_rejects_missing_packages_and_mislabeled_members(self):
        lock = json.loads(ORACLE_LIBRARY_LOCK.read_bytes())
        members = [{**record, 'path': '/relocated/' + name} for name, record in lock['members'].items()]
        packages = {name: {'version': record['version'], 'archive_path': record['archive_path'],
                           'expected': record['archive'], 'archive': record['archive']}
                    for name, record in lock['packages'].items()}
        receipt = {'status': 'pass', 'snapshot': lock['snapshot'], 'packages': packages, 'members': members}
        verify_oracle_library_inventory(receipt, lock)
        with self.assertRaisesRegex(ValueError, 'Oracle library package inventory'):
            verify_oracle_library_inventory({**receipt, 'packages': {}}, lock)
        members[0]['sha256'] = members[1]['sha256']
        with self.assertRaisesRegex(ValueError, 'Oracle library member inventory'):
            verify_oracle_library_inventory(receipt, lock)

    def test_paired_replay_rejects_changed_oracle_package_member(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            locked = root / "index.mjs"
            locked.write_bytes(b"original bytes")
            product, oracle = root / "product", root / "oracle"
            name = "node_modules/example/index.mjs"
            for side, data in ((product, b"original bytes"), (oracle, b"changed binary")):
                side.mkdir()
                member = side / "package.mjs"
                member.write_bytes(data)
                with tarfile.open(side / "apps.tar.gz", "w:gz") as tar:
                    tar.add(member, arcname=name)
            args = SimpleNamespace(side="product", manifest=product / "manifest.json", guest_report=product / "guest.json",
                                   oracle_manifest=oracle / "manifest.json", oracle_guest_report=oracle / "guest.json")
            with (patch("m3_guest_node_platform.app_sources", return_value=({name: locked}, {})),
                  patch("m3_guest_node_platform.selected_inputs", return_value=([], [], {}, {})),
                  patch("m3_guest_node_platform.platform_selection", return_value={}),
                  patch("m3_guest_node_platform.replay_transport", return_value=({}, {})) as transport):
                with self.assertRaisesRegex(ValueError, "Guest app bundle changed original bytes"):
                    replay_platform(args, product / "apps.tar.gz", None, {})
                self.assertEqual(transport.call_count, 1)


if __name__ == "__main__":
    unittest.main()
