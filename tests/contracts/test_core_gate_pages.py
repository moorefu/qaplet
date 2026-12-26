# SPDX-License-Identifier: MIT
"""Page-specific evidence requirements, without claiming hypothetical OS runs."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import core_gate


def guest_manifest_selection():
    return os.environ.get("QAPLET_GATE_4K_MANIFEST") or os.environ.get("QAPLET_GATE_MANIFEST")


class GuestPageCatalog(unittest.TestCase):
    def test_4k_guest_requires_startup_and_io_without_64k_deep_commands(self):
        catalog = core_gate.guest_requirements(4096)
        self.assertEqual(catalog["families"], ("startup", "io"))
        self.assertEqual(len(catalog["case_ids"]), 18)
        self.assertNotIn("pages64k.suite", catalog["case_ids"])

    def test_64k_guest_also_requires_all_three_deep_entry_commands(self):
        catalog = core_gate.guest_requirements(65536)
        self.assertEqual(catalog["families"], ("startup", "io", "pages64k"))
        self.assertEqual(len(catalog["case_ids"]), 21)
        self.assertTrue({"pages64k.facts", "pages64k.suite", "pages64k.shell-header"} <= set(catalog["case_ids"]))

    def test_page_gap_model_accepts_native_64k_or_native_16k_with_both_guests(self):
        self.assertEqual(core_gate.arm64_page_gaps({65536}, {4096}), ())
        self.assertEqual(core_gate.arm64_page_gaps({4096}, {65536}), ())
        self.assertEqual(core_gate.arm64_page_gaps({16384}, {4096, 65536}), ())
        self.assertEqual(core_gate.arm64_page_gaps({16384}, {65536}), (4096,))

    def test_guest_does_not_replace_available_native_page_measurement(self):
        with self.assertRaisesRegex(ValueError, "replace"):
            core_gate.arm64_page_gaps({4096}, {4096, 65536})
        with self.assertRaisesRegex(ValueError, "native"):
            core_gate.arm64_page_gaps(set(), {4096, 65536})

    def test_variant_requires_explicit_profile_and_native_measurement(self):
        manifest = dict(schema_version=1, profile="full-page-variant", producers={}, startup_reports=[],
                        io_reports=[], pages64k_reports=[], offline_report="", offline_recipe_comparison="")
        with self.assertRaisesRegex(ValueError, "profile"):
            core_gate.Gate(manifest, ROOT, {})
        gate = core_gate.Gate(manifest, ROOT, {}, page_variant_digest="")
        for family in ("startup", "io"):
            gate.native_arm[family].add(65536)
            gate.guest_arm[family].add(4096)
        gate.page_variant()
        self.assertEqual(len(gate.coverage), 6)
        gate.guest_arm["io"].clear()
        with self.assertRaisesRegex(ValueError, "ARM64 page"):
            gate.page_variant()

    def test_variant_binds_original_member_attempt_and_digest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "pages.zip"
            commit = "a" * 40
            origin = dict(commit=commit, run_id="29", attempt="2")
            data = dict(scope="page_delta", source=commit, origin=origin, evidence_verified=True, status="pass",
                        execution_mode="emulated-system", page_size=65536, native_arm64_slot=False,
                        observations=sorted("pages64k." + key for key in core_gate.DEEP_REQUIRED))
            (root / "delta").mkdir()
            with zipfile.ZipFile(archive, "w") as bundle:
                for key, name in (("guest_report", "delta/guest.json"), ("manifest", "delta/manifest.json"),
                                  ("rootfs", "initramfs.cpio.gz")):
                    (root / name).write_bytes(key.encode())
                    data[key] = core_gate.identity(root / name)
                    bundle.write(root / name, name)
                path = root / "readback.json"
                path.write_bytes(json.dumps(data).encode())
                bundle.write(path, path.name)
            transport = dict(name="m0-page-gap-65536-2-" + commit, id=7, archive=core_gate.identity(archive), root=str(root))
            manifest = dict(schema_version=1, profile="full-page-variant", producers={}, startup_reports=[],
                            io_reports=[], pages64k_reports=[], offline_report="", offline_recipe_comparison="",
                            transports=[transport])
            gate = core_gate.Gate(manifest, root, {}, page_variant_digest=core_gate.digest(path.read_bytes()))
            ci = dict(commit=commit, run_id="29", run_attempt="1")
            gate.producers["startup"] = dict(ci=ci)
            for family in ("startup", "io"):
                gate.native_arm[family].add(4096)
            with self.assertRaisesRegex(ValueError, "archive"):
                gate.page_variant()
            ci["run_attempt"] = "2"
            gate.page_variant()
            self.assertEqual(len(gate.coverage), 5)
            gate.page_variant_digest = "0" * 64
            with self.assertRaisesRegex(ValueError, "digest"):
                gate.page_variant()
            gate.page_variant_digest = core_gate.digest(path.read_bytes())
            (root / "delta/guest.json").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                gate.page_variant()


@unittest.skipUnless(os.environ.get("QAPLET_GATE_4K_GUEST") and guest_manifest_selection(), "Explicit actual locked 4096 guest and producer evidence required")
class Actual4KGuest(unittest.TestCase):
    def test_direct_guest_cli_path_is_relative_to_working_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "guest.json").write_bytes(Path(os.environ["QAPLET_GATE_4K_GUEST"]).read_bytes())
            result = subprocess.run([sys.executable, str(ROOT / "scripts/core_gate.py"), "validate-guest",
                                     "--input-manifest", guest_manifest_selection(),
                                     "--guest-report", "guest.json", "--report", "validated.json"],
                                    cwd=directory, capture_output=True, text=True, timeout=120)
            report = json.loads((directory / "validated.json").read_text(encoding="utf-8"))
            self.assertEqual(result.returncode, 0, report["guest_validation"]["errors"])
            self.assertEqual(report["guest_validation"]["guest"]["page_size"], 4096)
            self.assertEqual(report["m0_core_status"], "not_run")

    def validate(self, guest, directory, manifest=None):
        path = directory / "guest.json"
        path.write_text(json.dumps(guest), encoding="utf-8")
        output = directory / "validated.json"
        result = subprocess.run([sys.executable, str(ROOT / "scripts/core_gate.py"), "validate-guest",
                                 "--input-manifest", str(manifest or guest_manifest_selection()),
                                 "--guest-report", str(path), "--report", str(output)],
                                capture_output=True, text=True, timeout=120)
        return result.returncode, json.loads(output.read_text(encoding="utf-8"))

    def test_4k_transport_does_not_consume_an_unused_deep_producer(self):
        guest = json.loads(Path(os.environ["QAPLET_GATE_4K_GUEST"]).read_text(encoding="utf-8"))
        manifest = json.loads(Path(guest_manifest_selection()).read_text(encoding="utf-8"))
        manifest["producers"].pop("pages64k")
        manifest["pages64k_reports"] = []
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            inputs = directory / "inputs.json"
            inputs.write_text(json.dumps(manifest), encoding="utf-8")
            code, report = self.validate(guest, directory, inputs)
            self.assertEqual(code, 0, report["guest_validation"]["errors"])
            self.assertEqual(report["m0_core_status"], "not_run")

    def test_real_4k_startup_io_guest_passes_without_claiming_complete_core(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "validated.json"
            result = subprocess.run([sys.executable, str(ROOT / "scripts/core_gate.py"), "validate-guest",
                                     "--input-manifest", guest_manifest_selection(),
                                     "--guest-report", os.environ["QAPLET_GATE_4K_GUEST"], "--report", str(output)],
                                    capture_output=True, text=True, timeout=120)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(result.returncode, 0, report["guest_validation"]["errors"])
            self.assertEqual(report["guest_validation"]["guest"]["page_size"], 4096)
            self.assertEqual(len(report["guest_validation"]["cases"]), 18)
            self.assertEqual(report["core"]["status"], "not_run")
            self.assertEqual(report["m0_core_status"], "not_run")

    def test_4k_exact_derived_identities_and_actual_guest_mode_cannot_be_changed(self):
        original = json.loads(Path(os.environ["QAPLET_GATE_4K_GUEST"]).read_text(encoding="utf-8"))
        mutations = {
            "kernel": lambda report: report["qemu"]["kernel"].update(sha256="a" * 64),
            "config": lambda report: report["qemu"]["config"].update(sha256="b" * 64),
            "compressed-kernel": lambda report: report["qemu"]["compressed_kernel"].update(sha256="c" * 64),
            "64k-page": lambda report: report["guest"].update(page_size=65536),
            "image-page-flag": lambda report: report["qemu"].update(image_page_code=3),
            "native-claim": lambda report: report["guest"].update(execution_mode="native"),
            "qemu-user": lambda report: report["qemu"].update(acceleration="qemu-user"),
            "missing-case": lambda report: report["cases"].pop(),
            "missing-serial": lambda report: report["qemu"]["serial_log"].update(path="/missing/serial.log"),
        }
        with tempfile.TemporaryDirectory() as temporary:
            for name, mutate in mutations.items():
                with self.subTest(injection=name):
                    guest = json.loads(json.dumps(original))
                    mutate(guest)
                    code, report = self.validate(guest, Path(temporary))
                    self.assertNotEqual(code, 0, name)
                    self.assertEqual(report["guest_validation"]["status"], "fail")
                    if name in ("kernel", "config", "compressed-kernel"):
                        self.assertIn("identity mismatch", " ".join(report["guest_validation"]["errors"]))


if __name__ == "__main__":
    unittest.main()
