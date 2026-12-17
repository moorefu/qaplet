# SPDX-License-Identifier: MIT
"""Exercise the private STORE index on Ubuntu against independent wire offsets."""
import io
from pathlib import Path
import platform
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import qjb_zip as wire
from functools import partial
from ci_tiers import required_suite

load_tests = partial(required_suite, module=__name__)


@unittest.skipUnless(sys.platform == 'linux' and platform.freedesktop_os_release().get('ID') == 'ubuntu',
                     'C reader fixture builds on Ubuntu')
class QjbIndex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        work = Path(temp.name)
        cls.binary, cls.package = work / 'read', work / 'input.qjb'
        subprocess.run(['cc', '-std=c11', '-D_GNU_SOURCE', '-Wall', '-Wextra', '-Werror',
                        '-I', ROOT / 'src', ROOT / 'tests/native/qjb_index.c', ROOT / 'src/qjb_index.c',
                        '-o', cls.binary], check=True, timeout=30)
        subprocess.run([sys.executable, '-B', ROOT / 'scripts/qjb.py', 'pack',
                        ROOT / 'tests/contracts/fixtures/qjb', '-o', cls.package], check=True, timeout=10)
        cls.clean = cls.package.read_bytes()

    def read(self, data, name=None, *, reject=False):
        self.package.write_bytes(data)
        command = [self.binary, self.package]
        if name is not None:
            command.append(name)
        result = subprocess.run(command, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, int(reject), result.stderr)
        if reject:
            self.assertFalse(result.stdout)
        return result.stdout

    def test_real_offsets_and_bytes(self):
        lines = self.read(self.clean).decode().splitlines()
        with zipfile.ZipFile(io.BytesIO(self.clean)) as z:
            self.assertEqual(len(lines), len(z.infolist()))
            for info, line in zip(z.infolist(), lines):
                p, offset, size, crc = line.split('\t')
                self.assertEqual((p, int(offset), int(size), int(crc)),
                                 (info.filename, info.header_offset + 30 + len(info.filename.encode()),
                                  info.file_size, info.CRC))
                self.assertEqual(self.read(self.clean, p), z.read(p))
        for path in ('app/MaIN.mjs', 'main.mjs', 'app/../main.mjs', 'app/main.mjs/'):
            self.read(self.clean, path, reject=True)

    def test_crc_on_requested_bytes_only(self):
        with zipfile.ZipFile(io.BytesIO(self.clean)) as z:
            start = z.getinfo('app/main.mjs').header_offset + 30 + len('app/main.mjs')
            other = z.read('app/greet.mjs')
        data = bytearray(self.clean)
        data[start] ^= 1
        self.assertEqual(self.read(data, 'app/greet.mjs'), other)
        self.read(data, 'app/main.mjs', reject=True)

    def test_store_limits_are_independent_of_physical_allocation(self):
        # Seek over payloads to exercise exact limits without allocating 256 MiB.
        def check(lengths, reject):
            with self.package.open('wb') as f:
                members = []
                for i, size in enumerate(lengths):
                    name = wire.METADATA[i] if i < 3 else 'app/%04d' % i
                    member = wire.Member(name, size, 0, f.tell())
                    members.append(member)
                    f.write(member.local())
                    f.seek(size, 1)
                wire.write_directory(f, members)
            result = subprocess.run([self.binary, self.package], capture_output=True, timeout=10)
            self.assertEqual(result.returncode, int(reject))
            self.assertEqual(len(result.stdout.splitlines()), 0 if reject else len(lengths))

        check([65536, 0, 0, 0], False)
        check([65537, 0, 0, 0], True)
        check([0, 0, 0, (16 << 20) + 1], True)
        check([0] * 3 + [16 << 20] * 16, False)
        check([1, 0, 0] + [16 << 20] * 16, True)
        check([0] * 8192, False)
        check([0] * 8193, True)

    def test_frame_disagreements(self):
        for bad in (b'', self.clean[:-1], self.clean + b'x', b'x' + self.clean):
            self.read(bad, reject=True)
        directory = self.clean.index(b'PK\x01\x02')
        # Expand the first range across the next header or leave a gap.
        # Keep sizes identical in both headers and exercise the error cleanup path.
        self.read(self.clean, '--lifetime')
        length, = struct.unpack_from('<I', self.clean, 18)
        for delta in (1, -1):
            bad = bytearray(self.clean)
            for at in (18, directory + 20):
                struct.pack_into('<II', bad, at, length + delta, length + delta)
            self.read(bad, '--lifetime', reject=True)
        for base, offsets in ((len(self.clean) - 22, [0, 4, 6, 8, 10, 12, 16, 20]),
                              (directory, [0, 4, 6, 8, 10, 12, 14, 16, 20, 24, 28, 30, 32, 34, 36, 38, 42, 46]),
                              (0, [0, 4, 6, 8, 10, 12, 14, 18, 22, 26, 28, 30])):
            for field in offsets:
                bad = bytearray(self.clean)
                bad[base + field] ^= 1
                with self.subTest(offset=base + field):
                    self.read(bad, reject=True)
        for offset, value in [(-6, 0xffffffff), (-10, 0xffffffff), (directory + 42, 0x80000000)]:
            bad = bytearray(self.clean)
            struct.pack_into('<I', bad, offset, value)
            self.read(bad, reject=True)

    def framing(self, paths):
        stream = io.BytesIO()
        members = []
        for path in (*wire.METADATA, *paths):
            member = wire.Member(path, 0, 0, stream.tell())
            members.append(member)
            stream.write(member.local())
        wire.write_directory(stream, members)
        return stream.getvalue()

    def test_unsafe_or_ambiguous_names(self):
        for p in ('app/', 'app/../x', 'app/./x', 'app/a//b', 'app/Nul .js', 'app/Lpt0',
                  'app/CONIN$', 'app/ab\x00x', 'app/x ', 'app/x.', 'app/x:y', 'app/\\', 'app/%20',
                  'app/a#b', 'app/字', 'app/' + 'x' * 509, 'app/' + 'a/' * 31 + 'z', 'appx/x'):
            with self.subTest(path=p):
                self.read(self.framing([p]), reject=True)
        for paths in ([], ['app/b', 'app/a'], ['app/a', 'app/a'], ['app/A/x', 'app/B', 'app/a/y'],
                      ['app/a', 'app/a-', 'app/a/b'], ['app/Assets/name'], ['app/assets']):
            with self.subTest(paths=paths):
                self.read(self.framing(paths), reject=True)
        self.assertEqual(self.read(self.framing(['app/a', 'app/a-', 'app/assets/x']), 'app/a'), b'')
