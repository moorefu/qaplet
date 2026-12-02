# SPDX-License-Identifier: MIT
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from m3_native_matrix import Originals, catalog
from m3_tty import (CONSOLE_LOGS, PTY_LOG, RAW, RAW_LIMITS, RESIZE, UNICODE, preflight, raw_names, record_path,
                    posix_mode, raw_posix_mode, source_fixture)
from m3_tty_classic_console import LOGS as CLASSIC_LOGS, READY as CLASSIC_READY
from workflow_support import identity


class NativeTtyTests(unittest.TestCase):
    def test_raw_remains_required_on_all_five_platforms(self):
        self.assertEqual(set(catalog()['cases'][RAW]['applicable']),
                         {'linux-x64', 'linux-arm64', 'win-x64', 'darwin-x64', 'darwin-arm64'})

    def test_native_pty_modes_follow_the_selected_host_abi(self):
        darwin_cooked = [0, 0, 0, 0x188, 9600, 9600, [0] * 20]
        darwin_raw = [0, 0, 0, 0x02, 9600, 9600, [0] * 20]
        linux_cooked = [0, 0, 0, 0x0b, 15, 15, [0] * 32]
        linux_raw = [0, 0, 0, 0x80, 15, 15, [0] * 32]
        for target in ('darwin-arm64', 'darwin-x64'):
            self.assertTrue(posix_mode(darwin_cooked, target))
            self.assertTrue(raw_posix_mode(darwin_raw, target))
            self.assertFalse(raw_posix_mode(darwin_cooked, target))
            self.assertFalse(posix_mode(linux_raw, target))
            for flag in (0x100, 0x80, 0x08):
                with self.subTest(target=target, flag=flag):
                    self.assertFalse(raw_posix_mode([*darwin_raw[:3], flag, *darwin_raw[4:]], target))
        for target in ('linux-arm64', 'linux-x64'):
            self.assertTrue(posix_mode(linux_cooked, target))
            self.assertTrue(raw_posix_mode(linux_raw, target))
            self.assertFalse(raw_posix_mode(linux_cooked, target))
            self.assertFalse(posix_mode(darwin_raw, target))

    def test_command_references_are_bound_during_preflight_for_both_sides(self):
        routes = (('linux-x64', RAW, False), ('win-x64', RAW, False), ('win-x64', RESIZE, True))
        for target, case, classic in routes:
            with self.subTest(target=target, case=case), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary).resolve()
                rows = {}
                for side in ('product', 'oracle'):
                    here = root / 'cases' / case / side
                    here.mkdir(parents=True)
                    raw = {}
                    for name in raw_names(case, target, classic):
                        path = here / name
                        path.write_bytes(b'' if name == CLASSIC_READY else b'capture')
                        raw[name] = identity(path)
                    fixture = here / source_fixture(case).name
                    fixture.write_bytes(b'fixture')
                    if target == 'win-x64':
                        command = {f'{stream}_log': raw[name]['path']
                                   for stream, name in zip(('stdout', 'stderr'),
                                                           CLASSIC_LOGS if classic else CONSOLE_LOGS, strict=True)}
                    else:
                        command = {'transcript': raw[PTY_LOG].copy()}
                    rows[side] = {'fixture': identity(fixture), 'command': command, 'raw': raw}
                originals = Originals([])
                with patch.object(originals, 'file', side_effect=AssertionError('case read during preflight')):
                    args = (originals, record_path(root), {case: rows}, target, classic)
                    self.assertEqual(preflight(*args)[1], {})
                    command = rows['oracle']['command']
                    if target == 'win-x64':
                        command['stderr_log'] = rows['product']['command']['stderr_log']
                    else:
                        command['transcript']['size_bytes'] += 1
                    _, errors = preflight(*args)
                    self.assertIn('capture differs', errors[case])

    def test_preflight_rejects_oversize_and_aliases_without_reading(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cases = {}
            rows = cases[RAW] = {}
            for side in ('product', 'oracle'):
                here = root / 'cases' / RAW / side
                here.mkdir(parents=True)
                raw = here / PTY_LOG
                raw.write_bytes(b'fixture output')
                fixture = here / source_fixture(RAW).name
                fixture.write_bytes(b'fixture')
                rows[side] = {'fixture': identity(fixture), 'raw': {PTY_LOG: identity(raw)},
                              'command': {'transcript': identity(raw)}}
            originals = Originals([])
            directory = record_path(root)
            original = root / 'cases' / RAW / 'product' / PTY_LOG
            with patch.object(originals, 'file', side_effect=AssertionError('raw file read before preflight')):
                _, errors = preflight(originals, directory, cases, 'linux-x64')
                self.assertEqual(errors, {})
                for selected in (original, original.with_name(source_fixture(RAW).name)):
                    with self.subTest(name=selected.name):
                        unlisted = original.with_name('unlisted')
                        os.link(selected, unlisted)
                        try:
                            _, errors = preflight(originals, directory, cases, 'linux-x64')
                            self.assertIn('multiple physical links', errors.get(RAW, ''))
                        finally:
                            unlisted.unlink()

                original.write_bytes(b'.' * (RAW_LIMITS[PTY_LOG] + 1))
                rows['product']['raw'][PTY_LOG] = identity(original)
                _, errors = preflight(originals, directory, cases, 'linux-x64')
                self.assertIn('exceeds its byte limit', errors[RAW])

                omitted = root / 'cases' / UNICODE / 'product'
                omitted.mkdir(parents=True)
                os.link(original, omitted / PTY_LOG)
                _, errors = preflight(originals, directory, cases, 'linux-x64')
                self.assertIn('alias the same physical', errors[RAW])
