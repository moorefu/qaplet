# SPDX-License-Identifier: MIT
"""Small layout and profile contracts. The dual-host application probe is separate."""
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import capabilities
import m7_assets as assets
import m7_test


class ResourceContract(unittest.TestCase):
    def test_hung_reader_is_not_a_successful_teardown(self):
        script = ("import sys,time; print('qaplet: code=7 Abandoned reader', file=sys.stderr, flush=True); "
                  "time.sleep(60)")
        with patch.object(m7_test, 'command', return_value=[sys.executable, '-c', script]):
            with self.assertRaises(subprocess.TimeoutExpired) as result:
                m7_test.trial(ROOT / 'unused', ROOT / 'assets.qap', False, 'abandon', timeout_seconds=1)
            self.assertIn('Abandoned reader', result.exception.stderr)

    def test_optional_declaration_matches_the_installer(self):
        declarations = (ROOT / 'types/installer/qaplet-fs.d.ts').read_text(encoding='utf-8')
        compact = re.sub(r'\s+', '', re.sub(r'/\*\*.*?\*/', '', declarations, flags=re.S))
        for module, name, _, signature in capabilities.installer_exports():
            if module == 'qaplet:fs':
                key = 'constfs:' if name == 'default' else 'exportconst' + name + ':'
                self.assertIn(key + re.sub(r'\s+', '', signature) + ';', compact)
        default = json.loads((ROOT / 'compat/matrix.json').read_bytes())
        self.assertFalse(any(row['id'] == 'qaplet:fs' for row in default['builtins']))

    def test_store_address_matches_local_header_and_pinned_hashes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            # A partial final window, including zeros, must be authenticated too.
            payload = bytes(range(256)) * 1024 + b'\x00\xfe'
            path = root / 'pixels'
            path.write_bytes(payload)
            record = assets.scan(path)
            for external in (False, True):
                plan = assets.layout(None, {'data': (path, record)}, external)
                index = plan[0]
                member, = index['entries']
                offset = int(member['offset'])
                self.assertEqual(offset % 65536, 0)
                self.assertEqual(len(member['hashes']), 2)
                self.assertEqual(member['hashes'][1], hashlib.sha256(payload[-2:]).hexdigest())
                header = plan[2][0][0]
                self.assertEqual(hashlib.sha256(header[-member['headerBytes']:]).hexdigest(), member['header'])
                self.assertEqual(struct.unpack_from('<H', header, len(header) - member['headerBytes'] + 8)[0], 0)
                if external:
                    bundle = root / 'assets.qap'
                    assets.emit(bundle, plan, None)
                    with zipfile.ZipFile(bundle) as archive:
                        info = archive.getinfo('assets/data')
                        self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
                        self.assertEqual(info.header_offset + member['headerBytes'], offset)
                        self.assertEqual(archive.read(info), payload)
                    self.assertEqual(bundle.stat().st_size, int(index['length']))

    def test_64_bit_layout_does_not_allocate_the_resource(self):
        # Arithmetic coverage only. No large file or throughput assertion.
        record = {'size': 2**32 + 1, 'crc': 0}
        inputs = {'data': (None, record)}
        with self.assertRaisesRegex(ValueError, 'external'):
            assets.layout(None, inputs, False)
        index, _, segments, trailer = assets.layout(None, inputs, True)
        header = segments[0][0]
        self.assertEqual(struct.unpack('<QQ', header[-16:]), (record['size'],) * 2)
        self.assertEqual(int(index['length']), len(header) + record['size'] + len(trailer))

    def test_reject_replaced_input_between_passes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'pixels'
            path.write_bytes(b'abcd')
            plan = assets.layout(None, {'data': (path, assets.scan(path))}, True)
            path.write_bytes(b'wxyz')
            with self.assertRaisesRegex(ValueError, 'changed'):
                assets.emit(path.with_suffix('.qap'), plan, None)
            self.assertFalse(path.with_suffix('.qap').exists())

    def test_output_cleanup_owns_only_new_files(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'pixels'
            path.write_bytes(b'abcd')
            plan = assets.layout(None, {'data': (path, assets.scan(path))}, True)
            output = path.with_suffix('.qap')
            with patch.object(assets.zipfile, 'ZipFile', side_effect=ValueError('validation')):
                with self.assertRaisesRegex(ValueError, 'validation'):
                    assets.emit(output, plan, None)
            self.assertFalse(output.exists())
            output.write_bytes(b'preserve')
            with self.assertRaises(FileExistsError):
                assets.emit(output, plan, None)
            self.assertEqual(output.read_bytes(), b'preserve')
