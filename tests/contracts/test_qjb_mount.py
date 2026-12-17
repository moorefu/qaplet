# SPDX-License-Identifier: MIT
"""Verify mount identity and byte-for-byte STORE reads, including on a CRC failure."""
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from functools import partial
from ci_tiers import required_suite

load_tests = partial(required_suite, module=__name__)

# Exit codes of the native --range fixture.
RANGE_ERROR = 3
READ_ERROR = 4


def compile_reader(binary, *options):
    subprocess.run(['cc', '-std=c11', '-D_GNU_SOURCE', '-Wall', '-Wextra', '-Werror',
                    '-I', ROOT / 'src', ROOT / 'tests/native/qjb_mount.c',
                    ROOT / 'src/qjb_index.c', ROOT / 'src/qjb_mount.c', *options, '-o', binary],
                   check=True, timeout=30)


def mount_fixture(base):
    source = base / 'src'
    source.mkdir()
    (source / 'main.mjs').write_bytes(b'export default 42;\n')
    return base / 'read', base / 'app.qjb', source


def pack(source, package):
    subprocess.run([sys.executable, '-B', ROOT / 'scripts/qjb.py', 'pack', source, '-o', package],
                   check=True, timeout=10)


@unittest.skipUnless(sys.platform == 'linux' and platform.freedesktop_os_release().get('ID') == 'ubuntu',
                     'Private C mount builds on Ubuntu')
class QjbMount(unittest.TestCase):
    def test_bounded_range_and_whole_member_crc(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary, package, source = mount_fixture(Path(tmp))
            payload = bytes(range(251)) * 301
            (source / 'data.bin').write_bytes(payload)
            (source / 'empty').write_bytes(b'')
            compile_reader(binary)
            pack(source, package)

            def check(offset, length, rc=0, member='app/data.bin'):
                with self.subTest(member=member, offset=offset, length=length, expected=rc):
                    result = subprocess.run([binary, '--range', package, member, str(offset), str(length)],
                                            capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, rc, result.stderr)
                    self.assertEqual(result.stderr, b'')
                    self.assertEqual(result.stdout, b'' if rc else payload[offset:offset + length])

            check(0, 0, member='app/empty')
            check(0, 1, RANGE_ERROR, 'app/empty')
            check(0, 1)
            # A short write may appear to succeed until stdout is flushed.
            with open('/dev/full', 'wb') as full:
                for args in ([package, 'app/main.mjs'], ['--range', package, 'app/data.bin', '0', '1']):
                    with self.subTest(output_failure=args):
                        result = subprocess.run([binary, *args], stdout=full, stderr=subprocess.PIPE, timeout=10)
                        self.assertEqual(result.returncode, 2, result.stderr)
                        self.assertRegex(result.stderr, rb'fflush\(stdout\)|fwrite\(|printf\(')
            check(4095, 8192)
            check(65535, 3)
            check(len(payload) - 11, 11)
            check(len(payload), 0)
            check(len(payload) + 1, 0, RANGE_ERROR)
            check(len(payload) - 1, 2, RANGE_ERROR)
            check(2**64 - 1, 2, RANGE_ERROR)
            # Alter only the tail, outside the first requested bytes.
            with zipfile.ZipFile(package) as z:
                member = z.getinfo('app/data.bin')
                end = member.header_offset + 30 + len(member.filename) + member.file_size
            raw = bytearray(package.read_bytes())
            self.assertEqual(raw[end - len(payload):end], payload)
            raw[end - 1] ^= 1
            package.write_bytes(raw)
            check(0, 10, READ_ERROR)
            check(0, 0, READ_ERROR)

    def test_range_at_store_member_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary, package, source = mount_fixture(Path(tmp))
            # The last block is distinct. The checked member is exactly 16 MiB.
            block = bytes(range(256)) * 256
            tail = block[::-1]
            with (source / 'data.bin').open('wb') as stream:
                for _ in range(255):
                    stream.write(block)
                stream.write(tail)
            compile_reader(binary, '-O2')
            pack(source, package)
            end = 16 << 20
            for pos, expected in ((0, block[:17]),
                                  (end - len(tail) - 7, block[-7:] + tail[:10]),
                                  (end - 17, tail[-17:])):
                with self.subTest(offset=pos):
                    result = subprocess.run([binary, '--range', package, 'app/data.bin', str(pos), '17'],
                                            capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stderr, b'')
                    self.assertEqual(result.stdout, expected)

    def test_scoped_read_and_denials(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            binary, package, source = mount_fixture(base)
            (source / 'assets').mkdir()
            (source / 'assets/data').write_bytes(b'\x01\0\xff')
            (source / 'dir-').write_bytes(b'prefix')
            (source / 'dir').mkdir()
            (source / 'dir/a b+@.json').write_bytes(b'{"ok":true}\n')
            (base / 'absent').write_bytes(b'host must not satisfy a miss')
            compile_reader(binary)
            pack(source, package)
            with zipfile.ZipFile(package) as z:
                for name in ('app/main.mjs', 'app/assets/data', 'app/dir/a b+@.json'):
                    expected = ('qjb://0000000000000001/' + urllib.parse.quote(name) + '\n').encode() + z.read(name)
                    result = subprocess.run([binary, package, name], capture_output=True, timeout=10, cwd=base)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout, expected)
                    self.assertEqual(result.stderr, b'')
                offset = z.getinfo(name).header_offset + 30 + len(name)
            (source / 'main.mjs').write_bytes(b'export default 43;\n')
            another = base / 'other.qjb'
            pack(source, another)
            pair = subprocess.run([binary, '--isolated', package, another], capture_output=True, timeout=10)
            self.assertEqual(pair.returncode, 0, pair.stderr)
            self.assertEqual((pair.stdout, pair.stderr), (b'', b''))
            damaged = bytearray(package.read_bytes())
            damaged[offset] ^= 1
            corrupt = base / 'bad-crc.qjb'
            corrupt.write_bytes(damaged)
            result = subprocess.run([binary, corrupt, name], capture_output=True, timeout=10, cwd=base)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stdout, b'')
            self.assertEqual(result.stderr, b'')

            # A missing app/dir fails inside the relative URL checks. Only the
            # original assertion should report it, even when both mounts are open.
            partial = base / 'partial.qjb'
            (source / 'dir').rename(source / 'other-dir')
            (source / 'large').write_bytes(b'x' * 65536)
            pack(source, partial)
            checked = base / 'read-lsan'
            compile_reader(checked, '-fsanitize=leak', '-no-pie')
            failures = (
                ((package, 'app/missing'), b'EFBIG'),
                ((package, 'app/dir'), b'EFBIG'),
                ((partial, 'app/assets/data'), b'qjb_mount_relative('),
                (('--isolated', package, source / 'main.mjs'), b'qjb_mount_open('),
                (('--isolated', package, package), b'memcmp('),
            )
            for reader in (binary, checked):
                for args, diagnostic in failures:
                    with self.subTest(reader=reader.name, args=args):
                        result = subprocess.run([reader, *args], capture_output=True, timeout=10, cwd=base)
                        self.assertEqual(result.returncode, 2, result.stderr)
                        self.assertEqual(result.stdout, b'')
                        self.assertRegex(result.stderr, rb'\Aline \d+: [^\n]+\n\Z')
                        self.assertIn(diagnostic, result.stderr)

                # Fail after allocating the read buffer, without changing stdio buffering.
                with self.subTest(reader=reader.name, case='short write'), open('/dev/full', 'wb') as full:
                    result = subprocess.run([reader, partial, 'app/large'], stdout=full,
                                            stderr=subprocess.PIPE, timeout=10, cwd=base)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertRegex(result.stderr, rb'\Aline \d+: fwrite\([^\n]+\n\Z')
