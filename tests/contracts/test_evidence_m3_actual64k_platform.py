# SPDX-License-Identifier: MIT
"""Strict selection of the actual ARM64 guest terminal and paired application originals."""

import json
from pathlib import Path, PurePosixPath
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from evidence_m3_actual64k import LaneOriginals
from evidence_m3_actual64k_platform import bind_transport_inputs, verify_platform
from foundation import ROOT
from m3_guest_node import LOADER, payload
from m3_guest_node_platform import APPS, DRIVER
from workflow_support import identity


def selected_pair(directory, lane):
    directory.mkdir()
    paths = {"manifest": directory / "manifest.json", "guest_report": directory / "guest.json"}
    for path in paths.values():
        path.write_text(json.dumps({"report_id": lane}), encoding="utf-8")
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

    def test_rejects_changed_selected_guest_bytes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            lanes = {lane: selected_pair(root / lane, lane) for lane in ("tty", "platform-product", "platform-oracle")}
            (root / "tty/guest.json").write_text('{"report_id": "different"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "original size mismatch"):
                self.verify(lanes, root)
