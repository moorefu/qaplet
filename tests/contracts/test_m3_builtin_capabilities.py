# SPDX-License-Identifier: MIT
"""Check that native builtin query evidence survives regular-file-only transport."""
import json
import os
from pathlib import Path
import platform
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import m3_builtin_capabilities as builtin
from m3_checkpoint_c import ARTIFACTS, record_path
from m3_native_matrix import Originals
from workflow_support import identity, write_json


class BuiltinQueryArchiveContract(unittest.TestCase):
    def test_replays_the_same_queries_from_a_regular_file_only_archive(self):
        system = platform.system()
        arm = platform.machine() in ('arm64', 'aarch64')
        target = {'Windows': 'win-x64', 'Linux': 'linux-arm64' if arm else 'linux-x64',
                  'Darwin': 'darwin-arm64' if arm else 'darwin-x64'}[system]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            source = root / 'source'
            supply, evidence = source / 'supply', source / 'evidence'
            build = supply / builtin.SCOPE
            cli, host = supply / builtin.CLI, build / ARTIFACTS / f'{builtin.HOST}.com'
            fixture = build / 'inputs' / builtin.FIXTURES / builtin.DISCOVERY_FILE
            matrix = {'builtins': [], 'matrix_sha256': 'a' * 64}
            for path, script in (
                (cli, f"import sys\nif sys.argv[1] == 'capabilities': print({json.dumps(matrix)!r})\n"),
                (host, f'print({builtin.ATTACHED_MARKER.decode()!r})\n'),
                (fixture, '// sealed fixture\n'),
            ):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(script, encoding='utf-8')
            (evidence / 'cases').mkdir(parents=True)
            launcher = [sys.executable]
            rows = {}
            builtin.collect_queries(rows, evidence, launcher, cli, host, fixture, matrix)
            write_json(evidence / 'rows.json', rows)
            handoff = {'primary_artifacts': [identity(cli)]}

            def replay(case, row, actual):
                mapped = Originals([f'{source.as_posix()}={actual.as_posix()}'])
                return builtin.verify_query(
                    mapped, case, row, record_path(evidence / 'cases' / case), target, record_path(build),
                    {builtin.HOST: actual / host.relative_to(source)},
                    {f'{builtin.FIXTURES}/{fixture.name}': actual / fixture.relative_to(source)},
                    launcher, handoff, matrix)

            for case, row in rows.items():
                replay(case, row, source)
            extracted = root / 'extracted'
            with ZipFile(root / 'files.zip', 'w') as archive:
                for path in source.rglob('*'):
                    if path.is_file():
                        archive.write(path, path.relative_to(source).as_posix())
            with ZipFile(root / 'files.zip') as archive:
                self.assertTrue(all(not member.is_dir() for member in archive.infolist()))
                archive.extractall(extracted)
            restored = json.loads((extracted / 'evidence/rows.json').read_bytes())
            for case, row in restored.items():
                with self.subTest(case=case):
                    self.assertEqual(replay(case, row, extracted), replay(case, rows[case], source))

            row = restored[builtin.STATIC]
            cwd = extracted / 'evidence/cases' / builtin.STATIC
            marker = cwd / builtin.ANCHOR
            with self.assertRaisesRegex(ValueError, 'Missing builtin query working directory anchor'):
                replay(builtin.STATIC, {key: value for key, value in row.items() if key != 'anchor'}, extracted)
            for change, reason in (({'sha256': 'a' * 64}, 'Original digest'),
                                   ({'path': restored[builtin.REGISTRY]['anchor']['path']}, 'original path differs')):
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, reason):
                    replay(builtin.STATIC, {**row, 'anchor': {**row['anchor'], **change}}, extracted)
            (cwd / 'extra').touch()
            with self.assertRaisesRegex(ValueError, 'Unexpected builtin query working directory'):
                replay(builtin.STATIC, row, extracted)
            (cwd / 'extra').unlink()
            marker.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'byte length'):
                replay(builtin.STATIC, {**row, 'anchor': {**identity(marker), 'path': row['anchor']['path']}}, extracted)
            marker.unlink()
            with self.assertRaises(FileNotFoundError):
                replay(builtin.STATIC, row, extracted)
            capture = cwd.with_name(cwd.name + '-capture') / 'stdin.bin'
            os.link(capture, marker)
            with self.assertRaisesRegex(ValueError, 'aliases another file'):
                replay(builtin.STATIC, row, extracted)
