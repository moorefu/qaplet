# SPDX-License-Identifier: MIT
"""Physical reads of a STORE QJB inside a non-executable APE fixture."""
from functools import partial
import binascii
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from ci_tiers import required_suite
import qjb
import qjb_offsets
from qjb_embed import RESOURCE
from qjb_verify_cases import _archive
from test_qjb_embed import host_fixture

load_tests = partial(required_suite, module=__name__)
CLI = ROOT / 'scripts/qjb_offsets.py'
WINDOW = 65536


class QjbOffsets(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.ape = self.work / 'moved host.com'
        self.package = self.work / 'external.qjb'
        self.source = self.work / 'source'
        self.source.mkdir()
        (self.source / 'main.mjs').write_bytes(b'// original\n')
        (self.source / '空').write_bytes(b'')
        (self.source / 'big').write_bytes(bytes(range(256)) * 513)
        qjb.pack(self.source, self.package)
        self.payload = self.package.read_bytes()

    def image(self, *, method=zipfile.ZIP_STORED, alias='other.qjb', machine=183):
        host_fixture(self.ape, machine)
        with zipfile.ZipFile(self.ape, 'a') as archive:
            archive.writestr(alias, self.payload)
            archive.writestr(RESOURCE, self.payload, method)

    def cli(self, success=True):
        run = subprocess.run([sys.executable, '-B', CLI, self.ape, self.package],
                             capture_output=True, timeout=15)
        self.assertEqual(run.returncode, 0 if success else 1, run.stderr)
        if success:
            self.assertEqual(run.stderr, b'')
            return json.loads(run.stdout)
        self.assertEqual(run.stdout, b'')
        self.assertIn(b'ERR_QJB_', run.stderr)
        self.assertNotIn(b'Traceback', run.stderr)

    def embedded_cli(self, *args, error=None):
        command = [sys.executable, '-B', ROOT / 'scripts/qjb.py', *args, '--embedded', self.ape]
        result = subprocess.run(command, capture_output=True, timeout=15)
        if error:
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stdout, b'')
            self.assertIn(error, result.stderr)
            self.assertNotIn(b'Traceback', result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, b'')
        return result.stdout

    def test_inspect_embedded_without_external_package(self):
        self.image()
        original = self.ape.read_bytes()
        expected = qjb.verify(self.package)
        self.package.unlink()
        before = set(self.work.iterdir())
        result = json.loads(self.embedded_cli('inspect', '--json'))
        container = result.pop('embedded')
        self.assertEqual(result, expected)
        self.assertEqual(container, dict(resource=RESOURCE, packageOffset=original.rindex(self.payload),
                                         packageSize=len(self.payload),
                                         packageSha256=hashlib.sha256(self.payload).hexdigest()))
        self.assertIn(b'app/main.mjs', self.embedded_cli('verify'))
        self.assertIn(b'embedded', self.embedded_cli('inspect'))
        self.embedded_cli('verify', '--portable', error=b'ERR_QJB_PATH')
        self.assertEqual(before, set(self.work.iterdir()))
        self.assertEqual(original, self.ape.read_bytes())
        stamp = qjb_offsets._stamp(self.ape)
        with patch.object(qjb_offsets, '_stamp', side_effect=[stamp, (*stamp[:-1], stamp[-1] + 1)]):
            with self.assertRaisesRegex(qjb.QjbError, 'image changed'):
                qjb_offsets.verify_embedded(self.ape)

    def test_embedded_checks_both_layers_before_output(self):
        host_fixture(self.ape)
        self.embedded_cli('inspect', '--json', error=b'ERR_QJB_FORMAT')
        self.image(method=zipfile.ZIP_DEFLATED)
        self.embedded_cli('verify', error=b'ERR_QJB_FORMAT')
        self.image(alias=RESOURCE.upper())
        self.embedded_cli('verify', error=b'ERR_QJB_FORMAT')
        self.image(machine=62)
        self.embedded_cli('verify', error=b'ERR_QJB_FORMAT')
        self.image()
        original = self.ape.read_bytes()
        start = original.rindex(self.payload)
        changed = bytearray(original)
        changed[start + 30] ^= 1
        self.ape.write_bytes(changed)
        self.embedded_cli('inspect', '--json', error=b'ERR_QJB_INTEGRITY')
        # Both payloads contain their own central records. Start at the outer
        # directory, never the first matching signature inside the decoy.
        directory = struct.unpack_from('<I', original, len(original) - 6)[0]
        for offset in (directory, original.rindex(b'PK\1\2')):
            self.assertEqual(original[offset:offset + 4], b'PK\1\2')
            with self.subTest(start_disk=offset):
                split = bytearray(original)
                struct.pack_into('<H', split, offset + 34, 1)
                self.ape.write_bytes(split)
                self.embedded_cli('inspect', '--json', error=b'ERR_QJB_FORMAT')
        last = original.rindex(b'PK\1\2')
        for field in (28, 30, 32):
            with self.subTest(truncated_central_field=field):
                broken = bytearray(original)
                length = struct.unpack_from('<H', broken, last + field)[0]
                struct.pack_into('<H', broken, last + field, length + 1)
                self.ape.write_bytes(broken)
                self.embedded_cli('verify', error=b'ERR_QJB_FORMAT')
        for field in (20, 24, 42):
            with self.subTest(zip64_sentinel=field):
                broken = bytearray(original)
                struct.pack_into('<I', broken, last + field, 0xffffffff)
                self.ape.write_bytes(broken)
                self.embedded_cli('verify', error=b'ERR_QJB_FORMAT')
        for local, central in ((True, False), (False, True), (True, True)):
            with self.subTest(zip64_local=local, zip64_central=central):
                host_fixture(self.ape)
                with zipfile.ZipFile(self.ape, 'a') as archive:
                    entry = zipfile.ZipInfo(RESOURCE)
                    extra = struct.pack('<HHQ', 1, 8, len(self.payload))
                    entry.extra = extra if local else b''
                    archive.writestr(entry, self.payload)
                    entry.extra = extra if central else b''
                self.embedded_cli('inspect', '--json', error=b'ERR_QJB_FORMAT')
        excessive = bytearray(original)
        struct.pack_into('<HH', excessive, len(excessive) - 14, 9000, 9000)
        self.ape.write_bytes(excessive)
        self.embedded_cli('inspect', error=b'ERR_QJB_LIMIT')
        self.ape.write_bytes(original + b'trailing')
        self.embedded_cli('verify', error=b'ERR_QJB_FORMAT')
        with zipfile.ZipFile(self.package) as z:
            files = {name: z.read(name) for name in z.namelist()}
        files['app/main.mjs'] = b'// modified\n'
        self.payload = _archive(files)
        self.image()
        self.embedded_cli('verify', '--portable', error=b'SHA-256')

    def test_physical_windows_and_local_extra(self):
        # Align the big member with padding found only in the outer local header.
        with zipfile.ZipFile(self.package) as package:
            inner = package.infolist()
            big = package.getinfo('app/big')
            relative = big.header_offset + 30 + len(big.filename)
        host_fixture(self.ape)
        with zipfile.ZipFile(self.ape, 'a') as archive:
            archive.writestr('other.qjb', self.payload)
            entry = zipfile.ZipInfo(RESOURCE)
            padding = -(archive.start_dir + 30 + len(RESOURCE) + 4 + relative) % WINDOW
            entry.extra = struct.pack('<HH', 0xcafe, padding) + bytes(padding)
            archive.writestr(entry, self.payload)
            entry.extra = b''
        original = self.ape.read_bytes()
        start = original.rindex(self.payload)
        self.assertNotEqual(start, original.index(self.payload))
        result = self.cli()
        self.assertEqual(result['resource'], RESOURCE)
        self.assertEqual(result['packageOffset'], start)
        self.assertEqual(result['packageSize'], len(self.payload))
        self.assertEqual(result['packageSha256'], hashlib.sha256(self.payload).hexdigest())
        self.assertEqual(result['windowSize'], WINDOW)
        self.assertEqual(len(result['members']), len(inner))
        with zipfile.ZipFile(self.package) as package:
            for row, info in zip(result['members'], inner):
                offset = start + info.header_offset + 30 + len(info.filename.encode())
                base, skew = divmod(offset, WINDOW)
                self.assertEqual(row, dict(path=info.filename, physicalOffset=offset,
                                           size=info.file_size, windowBase=base * WINDOW, skew=skew))
                self.assertEqual(original[offset:offset + info.file_size], package.read(info))
        self.assertEqual((start + relative) % WINDOW, 0)
        self.assertEqual(self.ape.read_bytes(), original)
        self.assertEqual(self.package.read_bytes(), self.payload)

    def test_member_reread_detects_late_difference(self):
        self.image()
        start = self.ape.read_bytes().rindex(self.payload)
        with zipfile.ZipFile(self.package) as package:
            big = package.getinfo('app/big')
            second = start + big.header_offset + 30 + len(big.filename) + qjb.CHUNK

        def disturbed(stream, n):
            position = stream.tell()
            data = qjb.read_exact(stream, n)
            if Path(stream.name) == self.ape and position >= start:
                self.assertLessEqual(n, qjb.CHUNK)
                # Only the member pass starts a chunk here. Leave the full
                # package pass and the external reference untouched.
                if position == second:
                    return bytes([data[0] ^ 1]) + data[1:]
            return data

        with patch.object(qjb_offsets, 'read_exact', disturbed), self.assertRaisesRegex(
                qjb.QjbError, 'INTEGRITY'):
            qjb_offsets.measure(self.ape, self.package)

    def test_reject_invalid_or_different_package(self):
        self.image()
        self.assertEqual(self.cli()['packageOffset'], self.ape.read_bytes().rindex(self.payload))
        (self.source / 'main.mjs').write_bytes(b'// replaced\n')
        qjb.pack(self.source, self.package)
        self.assertEqual(self.package.stat().st_size, len(self.payload))
        self.cli(False)
        # Both copies match, including the new CRC, but resources.json is stale.
        with zipfile.ZipFile(self.package) as package:
            files = {name: package.read(name) for name in package.namelist()}
        files['app/main.mjs'] = b'// modified\n'
        self.payload = _archive(files)
        self.package.write_bytes(self.payload)
        self.image()
        with self.assertRaisesRegex(qjb.QjbError, 'SHA-256'):
            qjb.verify(self.package)
        self.cli(False)

    def test_reject_overlapping_host_members(self):
        host_fixture(self.ape)
        with zipfile.ZipFile(self.ape, 'a') as archive:
            prior = zipfile.ZipInfo('.symtab.arm64')
            prior.extra = struct.pack('<HH', 0xcafe, 0)
            archive.writestr(prior, b'prior')
            prior.extra = b''  # The local extra occupies physical space regardless.
            archive.writestr(RESOURCE, self.payload)
        original = self.ape.read_bytes()
        with zipfile.ZipFile(self.ape) as archive:
            first, prior, target = archive.infolist()
            directory = archive.start_dir
        start = self.cli()['packageOffset']
        # Keep local and central sizes and CRC consistent, even when the
        # previous STORE entry claims part of its neighbour's header or data.
        for entry, end in ((first, prior.header_offset + 1),
                           (prior, target.header_offset + 1), (prior, start + 1)):
            with self.subTest(member=entry.filename, end=end):
                data = bytearray(original)
                name = entry.filename.encode()
                central = original.index(name, directory) - 46
                begin = entry.header_offset + 30 + len(name) + (4 if entry == prior else 0)
                size = end - begin
                crc = binascii.crc32(data[begin:end])
                for pos in (entry.header_offset + 14, central + 16):
                    struct.pack_into('<III', data, pos, crc, size, size)
                self.ape.write_bytes(data)
                self.cli(False)
        with self.subTest(duplicate='name'):
            self.ape.write_bytes(original.replace(prior.filename.encode(), first.filename.encode()))
            self.cli(False)
        with self.subTest(overlap='local extra'):
            data = bytearray(original)
            struct.pack_into('<H', data, prior.header_offset + 28, 5)
            self.ape.write_bytes(data)
            self.cli(False)

    def test_reject_outer_resource_and_header_mismatch(self):
        host_fixture(self.ape)
        self.cli(False)
        self.image(method=zipfile.ZIP_DEFLATED)
        self.cli(False)
        self.image(alias=RESOURCE.upper())
        self.cli(False)
        self.image()
        original = self.ape.read_bytes()
        with zipfile.ZipFile(self.ape) as archive:
            header = archive.getinfo(RESOURCE).header_offset
            end = archive.start_dir
        central = original.rindex(b'PK\1\2')
        for record, fields in ((header, (0, 6, 8, 14, 18, 22, 26, 28, 30)),
                               (central, (8, 10, 16, 20, 24, 42, 46))):
            for field in fields:
                with self.subTest(record=record, field=field):
                    data = bytearray(original)
                    data[record + field] ^= 1
                    self.ape.write_bytes(data)
                    with self.assertRaises(qjb.QjbError):
                        qjb_offsets.measure(self.ape, self.package)
        # An unsupported extraction version is diagnosed by zipfile itself.
        data = bytearray(original)
        data[central + 6] = 255
        self.ape.write_bytes(data)
        self.cli(False)
        # Agreement between headers alone cannot prove the CRC.
        data = bytearray(original)
        data[header + 14] ^= 1
        data[central + 16] ^= 1
        self.ape.write_bytes(data)
        self.cli(False)
        # The decoy still matches. Damage the last byte of the actual package.
        data = bytearray(original)
        data[end - 1] ^= 1
        self.ape.write_bytes(data)
        self.cli(False)
        self.ape.write_bytes(original[:-1])
        self.cli(False)

    def test_reject_non_file_and_invalid_slices(self):
        self.image(machine=62)
        self.cli(False)
        self.image()
        with zipfile.ZipFile(self.ape) as archive:
            offset = archive.getinfo(RESOURCE).header_offset
        data = bytearray(self.ape.read_bytes())
        # The first LOAD still fits in the file but extends into the resource.
        struct.pack_into('<Q', data, 1024 + 8, offset - 1)
        self.ape.write_bytes(data)
        self.cli(False)
        self.ape = self.work
        self.cli(False)
