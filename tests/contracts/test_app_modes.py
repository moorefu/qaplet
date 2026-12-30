# SPDX-License-Identifier: MIT
"""Static checks for the opt-in unsigned fat APE examples.

scripts/app_mode_examples.py exercises the corresponding actual images.
"""
import io
import plistlib
import zipfile
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from unittest import mock
from app_brand import VERSIONS, icon, resources, staged
import app_mode_examples
from app_mode_examples import EXAMPLES, builder_inputs, metadata, metadata_files, source_digests
from app_mode_kit import sha, verify_foreground, verify_sources
from qjb_preview import gui_subsystem_offset


class AppModes(unittest.TestCase):
    def setUp(self):
        self.pe = 96
        host = bytearray(self.pe + 152)
        host[:8] = b"MZqFpD='"
        struct.pack_into("<I", host, 60, self.pe)
        host[self.pe:self.pe+6] = b"PE\0\0\x64\x86"
        struct.pack_into("<HHH", host, self.pe+20, 128, 0, 0x20B)
        struct.pack_into("<H", host, self.pe+92, 3)
        struct.pack_into("<I", host, self.pe+132, 2)
        self.host = bytes(host)

    def test_subsystem_field_is_bound_only_in_console_host(self):
        self.assertEqual(gui_subsystem_offset(self.host), self.pe+92)
        for offset in (0, 7, 60, self.pe, self.pe+4, self.pe+20, self.pe+24,
                       self.pe+92, self.pe+93, self.pe+132):
            with self.subTest(offset=offset):
                bad = bytearray(self.host)
                bad[offset] ^= 1
                with self.assertRaises(ValueError):
                    gui_subsystem_offset(bytes(bad))

    def test_extended_directory_and_unbounded_offsets_rejected(self):
        for length in (0, 63, 64, len(self.host)-1):
            with self.assertRaises(ValueError):
                gui_subsystem_offset(self.host[:length])
        for offset, value in ((60, 0xFFFFFFFF), (self.pe+132, 16)):
            bad = bytearray(self.host)
            struct.pack_into("<I", bad, offset, value)
            with self.assertRaises(ValueError):
                gui_subsystem_offset(bytes(bad))

    def test_one_file_builder_and_optional_sibling_agree(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            tool, sibling = folder / "qaplet-one.com", folder / "app-host.com"
            with zipfile.ZipFile(tool, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("qaplet/app-host.com", self.host)
            expected = (tool.read_bytes(), self.host)
            self.assertEqual(builder_inputs(folder), expected)
            sibling.write_bytes(self.host)
            self.assertEqual(builder_inputs(folder), expected)
            sibling.write_bytes(b"X" + self.host[1:])
            with self.assertRaisesRegex(ValueError, "differs"):
                builder_inputs(folder)

    def test_reject_ambiguous_missing_or_oversized_host(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            tool = folder / "qaplet-one.com"
            (folder / "app-host.com").write_bytes(self.host)
            for count in range(3):
                with self.subTest(count=count):
                    with zipfile.ZipFile(tool, "w") as archive:
                        if count:
                            archive.writestr("qaplet/app-host.com", self.host)
                        if count == 2:
                            with self.assertWarns(UserWarning):
                                archive.writestr("qaplet/app-host.com", self.host)
                    limit = len(self.host) - 1 if count == 1 else len(self.host)
                    with mock.patch.object(app_mode_examples, "MAX_ARCHIVE", limit):
                        with self.assertRaisesRegex(ValueError, "one embedded host"):
                            builder_inputs(folder)

    def test_foreground_needs_both_original_host_and_exact_qjb(self):
        package = b"sample"
        stream = io.BytesIO(self.host)
        with zipfile.ZipFile(stream, "a") as archive:
            archive.writestr("qaplet/app.qjb", package)
        image = stream.getvalue()
        verify_foreground(image, self.host, package)
        with self.assertRaisesRegex(ValueError, "foreground host"):
            verify_foreground(image, b"W" + self.host[1:], package)
        with self.assertRaisesRegex(ValueError, "standalone QJB"):
            verify_foreground(image, self.host, b"edited")
        with self.assertRaisesRegex(ValueError, "standalone QJB"):
            verify_foreground(image, self.host[:-1], package)

    def test_two_bounded_resource_sets(self):
        icons = set()
        self.assertEqual(len(set(VERSIONS.values())), len(EXAMPLES))
        for name in EXAMPLES:
            blob = resources(name, 0x7000)
            self.assertLessEqual(len(blob), 4096)
            self.assertEqual(blob, resources(name, 0x7000))
            self.assertEqual([struct.unpack_from("<I", blob, n)[0]
                              for n in (16, 24, 32, 40)], [3, 10, 14, 16])
            for index in range(4):
                rva, size = struct.unpack_from("<II", blob, 48+index*64+48)
                self.assertTrue(0 < rva-0x7000 < len(blob))
                self.assertLessEqual(rva-0x7000+size, len(blob))
            self.assertIn(name.encode("utf-16le"), blob)
            self.assertIn(".".join(map(str, VERSIONS[name])).encode("utf-16le"), blob)
            self.assertIn(("org.qaplet.sample." + name + "\0").encode("utf-16le"), blob)
            png = icon(name)
            self.assertIn(png, blob)
            icons.add(png)
        self.assertEqual(len(icons), 2)

    def test_unsuccessful_validation_does_not_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "test.exe"
            with self.assertRaisesRegex(ValueError, "validation"):
                with staged(output) as candidate:
                    candidate.write_bytes(b"partial")
                    self.assertFalse(output.exists())
                    raise ValueError("validation")
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_staged_no_replace_even_after_preflight(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "test.exe"
            with self.assertRaises(OSError):
                with staged(output) as candidate:
                    candidate.write_bytes(b"replacement")
                    output.write_bytes(b"keep")
            self.assertEqual(output.read_bytes(), b"keep")
            dest = Path(tmp) / "directory"
            with self.assertRaises(OSError):
                with staged(dest) as candidate:
                    candidate.mkdir()
                    (candidate / "test").write_bytes(b"staged")
                    dest.mkdir()
            self.assertEqual(list(dest.iterdir()), [])
            self.assertEqual(set(Path(tmp).iterdir()), {dest, output})

    def test_complete_directory_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "examples"
            with staged(output) as pending:
                pending.mkdir()
                (pending / "result").write_bytes(b"complete")
                self.assertFalse(output.exists())
            self.assertEqual((output / "result").read_bytes(), b"complete")
            with self.assertRaises(FileExistsError):
                with staged(output):
                    self.fail("entered existing destination")

    def test_examples_reject_incomplete_second_app(self):
        def fail(tool, pending):
            pending.mkdir()
            (pending / "Orbit.exe").write_bytes(b"first")
            raise RuntimeError("second")
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "examples"
            with mock.patch.object(app_mode_examples.sys, "platform", "linux"), \
                    mock.patch.object(app_mode_examples, "build_into", side_effect=fail):
                with self.assertRaisesRegex(RuntimeError, "second"):
                    app_mode_examples.build(Path(tmp), target)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_kit_sources_match_build_record_and_qjb(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp)
            (app / "main.mjs").write_bytes(b"original")
            digests = source_digests(app)
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as package:
            package.writestr("app/main.mjs", b"original")
        files = {"service/pulse.qjb": stream.getvalue(), "service/app/main.mjs": b"original"}
        verify_sources(files, "service", "pulse.qjb", digests)
        files["service/app/main.mjs"] = b"modified"
        with self.assertRaisesRegex(ValueError, "source digest mismatch"):
            verify_sources(files, "service", "pulse.qjb", digests)
        digests["app/main.mjs"] = sha(b"modified")
        with self.assertRaisesRegex(ValueError, "QJB source mismatch"):
            verify_sources(files, "service", "pulse.qjb", digests)
        del files["service/app/main.mjs"]
        with self.assertRaisesRegex(ValueError, "QJB source inventory"):
            verify_sources(files, "service", "pulse.qjb", {})

    def test_foreground_supervisor_templates(self):
        samples = ROOT / "examples/app-modes/supervisors"
        unit = (samples / "pulse.service.in").read_text(encoding="utf-8")
        self.assertIn("ExecStart=/bin/bash @DIR@/pulse.com", unit)
        self.assertIn("KillSignal=SIGTERM", unit)
        self.assertIn("TimeoutStopSec=10s", unit)
        self.assertIn("Restart=on-failure", unit)
        self.assertIn("StandardError=journal", unit)
        self.assertNotIn("[Install]", unit)
        agent = plistlib.loads((samples / "org.qaplet.sample.Pulse.plist.in").read_bytes())
        self.assertEqual(agent["ProgramArguments"],
                         ["/bin/bash", "@DIR@/pulse.com"])
        self.assertFalse(agent["KeepAlive"])
        self.assertEqual(agent["StandardOutPath"], "@DIR@/pulse.out.log")
        self.assertEqual(agent["StandardErrorPath"], "@DIR@/pulse.err.log")

    def test_optional_metadata_only(self):
        for name in EXAMPLES:
            with tempfile.TemporaryDirectory() as tmp:
                dest = Path(tmp)
                metadata(dest, name)
                for leaf, value in metadata_files(name).items():
                    self.assertEqual((dest / leaf).read_bytes(), value)
                self.assertIn("Terminal=false", (dest / f"{name}.desktop.in").read_text(encoding="utf-8"))
                mac = dest / "mac-template"
                info = plistlib.loads((mac / "Info.plist").read_bytes())
                self.assertEqual(info["CFBundleIdentifier"], "org.qaplet.sample." + name)
                data = (mac / f"{name}.icns").read_bytes()
                self.assertEqual(struct.unpack(">4sI4sI", data[:16]),
                                 (b"icns", len(data), b"ic07", len(data)-8))
                self.assertEqual(data[16:], (dest / f"{name}.png").read_bytes())


if __name__ == "__main__":
    unittest.main()
