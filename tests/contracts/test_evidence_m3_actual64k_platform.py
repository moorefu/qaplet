# SPDX-License-Identifier: MIT
"""Strict selection of the actual ARM64 guest terminal and paired application originals."""

import json
from pathlib import Path, PurePosixPath
import sys
from tempfile import TemporaryDirectory
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from evidence_m3_actual64k import LaneOriginals
import evidence_m3_actual64k_platform as platform
from evidence_m3_actual64k_platform import bind_transport_inputs, verify_platform
from foundation import ROOT
from m3_guest_node import LOADER, payload
from m3_guest_node_platform import APPS, DRIVER
from workflow_support import identity


def selected_pair(directory, lane):
    directory.mkdir()
    paths = {"manifest": directory / "manifest.json", "guest_report": directory / "guest.json"}
    for path in paths.values():
        path.write_text(json.dumps({"report_id": str(uuid4()), "lane": lane}), encoding="utf-8")
    return {key: identity(path) for key, path in paths.items()}


class Actual64kPlatformSelection(unittest.TestCase):
    def test_checkout_local_provider_and_app_inputs_keep_their_roles(self):
        with TemporaryDirectory(dir=ROOT) as directory:
            output = Path(directory) / "out"
            stage, local = output / "providers/ubuntu-supply", output / "tty"
            source = output / "product-source"
            frozen = source / "tests/fixtures/sdk/m3-guest-node-platform.sh"
            frozen.parent.mkdir(parents=True)
            frozen.write_bytes(b"frozen source driver")
            bundle = local / "apps.tar.gz"
            loader = stage / "sdk/artifacts/ape-aarch64.elf"
            for path in (bundle, loader):
                path.parent.mkdir(parents=True)
                path.write_bytes(path.name.encode())
            original_lane = PurePosixPath("/recorded/tty")
            original_supply = PurePosixPath("/recorded/ubuntu-supply")
            records = {
                LOADER: (loader, original_supply / "sdk/artifacts/ape-aarch64.elf"),
                APPS: (bundle, original_lane / "apps.tar.gz"),
                DRIVER: (frozen, original_lane / "inputs/platform/run.sh"),
            }
            retained = local / "inputs/platform/run.sh"
            retained.parent.mkdir(parents=True)
            retained.write_bytes(frozen.read_bytes())
            files = [payload(name, identity(path)) for name, (path, _) in records.items()]
            declared = [{**payload(name, identity(retained if name == DRIVER else path)), "path": str(original)}
                        for name, (path, original) in records.items()]
            manifest = {"supplier": {**identity(loader), "path": str(original_supply / "sdk/build.json")}, "files": declared}
            originals = ({"path": str(local / "manifest.json")}, {}, manifest, {"files": declared})

            evidence = LaneOriginals(local)
            bind_transport_inputs(evidence, "tty", original_lane, originals, files, {}, source, stage, "")
            for reference in declared:
                path = retained if reference["guest_path"] == DRIVER else records[reference["guest_path"]][0]
                self.assertEqual(evidence.read(reference), path.read_bytes())

            declared[0]["path"] = str(original_lane / "arbitrary-loader.elf")
            with self.assertRaisesRegex(ValueError, "outside its selected role"):
                bind_transport_inputs(LaneOriginals(local), "tty", original_lane, originals, files, {}, source, stage, "")

    def verify(self, originals, root):
        return verify_platform({"lanes": originals, "inputs": {}}, root, supply_root=root, product_source=root,
                               supply_refs={}, handoff={}, provider={}, toolchain_archive=None, oracle_root=root)

    def test_requires_sdk_tty_and_both_platform_sides(self):
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "Select SDK TTY, platform product, and platform Oracle"):
                self.verify({"status": "pass", "cases": 29}, Path(directory))

    def test_rejects_manifest_and_report_from_different_lanes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            lanes = {lane: selected_pair(root / lane, lane) for lane in ("tty", "platform-product", "platform-oracle")}
            lanes["platform-oracle"]["guest_report"] = lanes["platform-product"]["guest_report"]
            with self.assertRaisesRegex(ValueError, "from one original lane"):
                self.verify(lanes, root)

    def test_sidecar_replaced_after_identity_check_cannot_supply_semantics(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source, supply, oracle = (root / name for name in ("product", "supply", "oracle"))
            for path in (oracle / platform.ORACLE_RECEIPT, supply / "tty-c/build.json",
                         source / platform.guest_node.ORACLE_LIBRARY_LOCK.relative_to(ROOT),
                         source / platform.platform.PYTHON_LOCK.relative_to(ROOT),
                         source / platform.npm_inputs.LOCK.relative_to(ROOT), source / "guests/arm64.lock.json",
                         source / "ubuntu-keyring.gpg", root / "input.orig"):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"original")
            args = SimpleNamespace(hosted_lineage=supply / "lineage.json", supplier=supply / "sdk/build.json")
            lanes = {lane: selected_pair(root / lane, lane) for lane in platform.LANES}
            ref = {**identity(root / "input.orig"), "path": "/original/input.orig"}
            receipts = {
                "python_report": {"metadata": [], "packages": [], "bundle": ref, "source": ref},
                "oracle_libraries": {"packages": {}, "members": [], "metadata": {"release": ref, "index": ref}},
                "npm_report": {"source_commit": "source"},
            }
            for replaced in receipts:
                with self.subTest(replaced=replaced):
                    inputs = {cache: str(root) for cache in platform.CACHES}
                    for name, receipt in receipts.items():
                        path = root / (name + ".json")
                        path.write_text(json.dumps(receipt), encoding="utf-8")
                        inputs[name] = identity(path)

                    original_check = platform.checked_identity

                    def replace_after_check(path, expected):
                        result = original_check(path, expected)
                        if path.name == replaced + ".json":
                            path.write_text(json.dumps({**receipts[replaced], "changed": True}), encoding="utf-8")
                        return result

                    with patch.object(platform, "hosted_supplier", return_value=(args, {})), \
                            patch.object(platform, "checked_identity", side_effect=replace_after_check), \
                            patch.object(platform.platform, "UBUNTU_KEYRING", Path("ubuntu-keyring.gpg")):
                        with self.assertRaisesRegex(ValueError, "Evidence SHA-256/size mismatch: .*" + replaced):
                            verify_platform({"lanes": lanes, "inputs": inputs}, root, supply_root=supply,
                                            product_source=source, supply_refs={}, handoff={"source": "source"},
                                            provider={}, toolchain_archive=None, oracle_root=oracle)

    def test_rejects_changed_selected_guest_bytes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            lanes = {lane: selected_pair(root / lane, lane) for lane in ("tty", "platform-product", "platform-oracle")}
            (root / "tty/guest.json").write_text('{"report_id": "different"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "original size mismatch"):
                self.verify(lanes, root)
