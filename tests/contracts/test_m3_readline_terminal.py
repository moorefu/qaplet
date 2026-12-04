# SPDX-License-Identifier: MIT
"""Keep the formally required terminal contracts visible on every declared target."""
from datetime import timedelta
import os
from pathlib import Path, PurePosixPath
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from core_gate import stamp
from m3_native_matrix import Originals, TARGETS, catalog
import m3_readline_terminal as terminal
from node_oracle import APPLE_SILICON, TRANSLATED
from node_tty_evidence import READLINE_PAYLOAD
from workflow_support import identity, write_json


class ReadlineTerminalCatalog(unittest.TestCase):
    def test_terminal_routes_cover_every_required_platform(self):
        cases = catalog()['cases']
        for name in ('pty-console', 'terminal-limits', 'terminal-restoration'):
            case = cases['34-readline-' + name]
            self.assertEqual(case['applicable'], list(TARGETS))
            self.assertIsNone(case['route'])
            self.assertEqual(case['native_route'], {
                'lane': 'readline_terminal', 'targets': list(TARGETS),
            })

    def replay_pty(self, display, actions, driver, *, target='linux-x64', cleanup_fields=None, **profile_fields):
        with tempfile.TemporaryDirectory() as temporary:
            raw_dir = Path(temporary).resolve()
            paths = {name: raw_dir / name for name in (terminal.tty.PTY_LOG, terminal.PTY_OBSERVATION)}
            output = paths[terminal.tty.PTY_LOG]
            here = PurePosixPath('/original/readline')
            system, arch = TARGETS[target]
            host = dict(os=system, cpu=arch, execution_arch=arch, kernel='test',
                        page_size=4096, execution_mode='native')
            if system == 'Darwin':
                host['translation'] = {
                    TRANSLATED: {'errno': 0, 'size_bytes': 4, 'value': 0},
                    APPLE_SILICON: {'errno': 0, 'size_bytes': 4, 'value': int(arch == 'aarch64')},
                }
            control_words = [0] * terminal.tty.POSIX_MODE[system][0]
            before = [0, 0, 0, terminal.tty.posix_raw_mask(target), 0, 0, control_words]
            command = dict(
                status='pass', checks=dict.fromkeys(terminal.PTY_COMMON_CHECKS | terminal.PTY_INTERACTIVE_CHECKS, True),
                started_at='2026-01-01T00:00:00+00:00', finished_at='2026-01-01T00:00:01+00:00',
                watchdog=dict(timeout_seconds=terminal.PTY_WATCHDOG_SECONDS,
                              reap_timeout_seconds=terminal.PTY_REAP_SECONDS,
                              started_monotonic_ns=1, finished_monotonic_ns=10),
                argv=['qaplet'], cwd=str(here), case='readline', environment=terminal.pty_environment_profile(),
                profile=dict(term='xterm-256color', columns=80, rows=24, **profile_fields), timed_out_and_killed=False,
                exit_code=0, exit_hook=None, busy_gate=None, host=host, inputs=[],
                terminal_mode_before_raw_after=[before, [0, 0, 0, 0, 0, 0, control_words], before],
                flags_before_after=[0, 0],
                actions=[{'operation': 'TIOCSWINSZ', 'columns': cols, 'rows': rows}
                         for cols, rows in ((90, 31), (100, 33))] + actions)
            command.update(cleanup_fields or {})
            output.write_bytes(display)
            command['transcript'] = identity(output)
            write_json(paths[terminal.PTY_OBSERVATION], command)
            raw = {name: identity(path) for name, path in paths.items()}
            return terminal.verify_pty(Originals([]), command, command['argv'], here, host,
                                       raw, paths, terminal.console.PRODUCT, target, driver=driver)

    def test_pty_resize_precedes_the_edited_line_for_the_sequenced_driver(self):
        ready, resize = b'tty:ready\n', b'tty:resized 100x33\n'
        edited = terminal.READLINE_OUTPUT + b'\n'
        tail = b'readline:raw-ctrl-c\nreadline:restored\ntty:borrower\n'
        actions = [{'operation': 'write PTY master', 'byte': byte, 'written': 1}
                   for byte in READLINE_PAYLOAD]
        r55_driver = {
            'sha256': 'c4e61e2a10bb4cc28e4c4275cb2d50aeeb303e3325d36f7cd44b7bdfa0213022',
            'size_bytes': 27370,
        }
        cleanup = {'forced_group_actions': []}
        self.replay_pty(ready + resize + edited + tail, actions, r55_driver, target='darwin-arm64', cleanup_fields=cleanup)
        with self.assertRaisesRegex(ValueError, 'resize transcript order'):
            self.replay_pty(ready + edited + resize + tail, actions, r55_driver, target='darwin-arm64',
                            cleanup_fields=cleanup)
        self.replay_pty(ready + edited + resize + tail, actions, {
            'sha256': 'b5f34dda44bccccbd94a3fe7bbc218beb3afb5ae48b6ac7406722b71279be6ce',
            'size_bytes': 26349,
        }, target='darwin-arm64', cleanup_fields=cleanup)

    def test_archived_pty_drivers_before_group_action_reporting(self):
        display = (b'tty:ready\n' + terminal.READLINE_OUTPUT + b'\ntty:resized 100x33\n'
                   b'readline:raw-ctrl-c\nreadline:restored\ntty:borrower\n')
        actions = [{'operation': 'write PTY master', 'byte': byte, 'written': 1} for byte in READLINE_PAYLOAD]
        for digest, size in (
            ('672f116160ea6d247d2c4a7605ebd45a71944aab1efa094ba1eaf6e6c35bbd4a', 9228),
            ('dd134895e46bac505e17414bb9e996613d78030186e8466992cbb4e24883fa54', 9863),
            ('d4e511f18510659b55641136aef8c4f58792c70b6c428afa46862ab9809f851a', 12907),
        ):
            with self.subTest(driver=digest):
                driver = {'sha256': digest, 'size_bytes': size}
                self.replay_pty(display, actions, driver)
                with self.assertRaisesRegex(ValueError, 'forced group actions differ'):
                    self.replay_pty(display, actions, driver, cleanup_fields={'forced_group_actions': [{'result': 0}]})

    def test_pty_replay_rejects_the_superseded_escape_driver(self):
        display = (b'tty:ready\ntty:resized 100x33\n' + terminal.READLINE_OUTPUT + b'\n'
                   b'readline:raw-ctrl-c\nreadline:restored\ntty:borrower\n')
        actions = [{'operation': 'write PTY master', 'byte': byte, 'written': 1} for byte in READLINE_PAYLOAD]
        driver = {'sha256': '3d820716545289847567a26f1a6a0d96bf066023de61e51625e72c9225d3593d', 'size_bytes': 28350}
        with self.assertRaisesRegex(ValueError, 'PTY driver is unrecognized'):
            self.replay_pty(display, actions, driver, cleanup_fields={'forced_group_actions': []})

    def test_darwin_pty_replay_requires_the_original_escape_token_boundaries(self):
        edited = terminal.READLINE_OUTPUT + b'\n'
        display = b'tty:ready\ntty:resized 100x33\n' + edited + b'readline:raw-ctrl-c\nreadline:restored\ntty:borrower\n'
        text = [{'operation': 'write PTY master', 'byte': byte, 'written': 1}
                for byte in '\u4e2de\u0301\U0001f642'.encode()]
        paste_start = {'operation': 'write PTY master', 'bytes': '1b5b3230307e', 'written': 6}
        actions = [
            *text,
            {'operation': 'write PTY master', 'bytes': '1b5b44', 'written': 3},
            {'operation': 'write PTY master', 'byte': 90, 'written': 1},
            paste_start,
            *text,
            {'operation': 'write PTY master', 'bytes': '1b5b3230317e', 'written': 6},
            {'operation': 'write PTY master', 'bytes': '1b5b43', 'written': 3},
            {'operation': 'write PTY master', 'byte': 13, 'written': 1},
            {'operation': 'write PTY master', 'byte': 3, 'written': 1},
        ]
        driver = identity(ROOT / 'scripts' / 'node_tty_pty.py')
        cleanup = {'forced_group_actions': []}
        for target in ('darwin-x64', 'darwin-arm64'):
            with self.subTest(target=target):
                self.replay_pty(display, actions, driver, target=target, cleanup_fields=cleanup,
                                readline_input='whole-escape-tokens')
                paste = actions.index(paste_start)
                split_paste = [
                    {'operation': 'write PTY master', 'bytes': '1b5b', 'written': 2},
                    {'operation': 'write PTY master', 'bytes': '3230307e', 'written': 4},
                ]
                # Its flattened bytes are unchanged, but the master write boundary differs.
                with self.assertRaisesRegex(ValueError, 'actions differ'):
                    self.replay_pty(display, actions[:paste] + split_paste + actions[paste + 1:], driver,
                                    target=target, cleanup_fields=cleanup, readline_input='whole-escape-tokens')
                with self.assertRaisesRegex(ValueError, 'profile or exit differs'):
                    self.replay_pty(display, actions, driver, target=target, cleanup_fields=cleanup)


@unittest.skipUnless(sys.platform in ('linux', 'darwin'), 'A real POSIX controlling PTY is required')
class ReadlinePtyReplay(unittest.TestCase):
    def test_sanitized_execution_and_watchdog_receipt(self):
        with tempfile.TemporaryDirectory() as temporary:
            here = Path(temporary).resolve()
            side = terminal.console.SDK
            argv = [str(Path(sys.executable).resolve()), '-c',
                    "import os; assert not {'NODE_OPTIONS', 'NODE_PATH'} & os.environ.keys()"]
            with patch.dict(os.environ, {'NODE_OPTIONS': 'test-option', 'NODE_PATH': 'test-directory'}):
                observation = terminal.run_posix_pty(argv, here, side)
            host = observation['host']
            target, = (name for name, system_arch in TARGETS.items()
                       if system_arch == (host['os'], host['execution_arch']))
            log = terminal.tty.PTY_LOG
            paths = {log: here / log, terminal.PTY_OBSERVATION: here / terminal.PTY_OBSERVATION}

            observation_path = paths[terminal.PTY_OBSERVATION]

            def replay(command, selected_target=target):
                originals = Originals([])
                raw = {name: identity(path) for name, path in paths.items()}
                for ref in raw.values():
                    originals.file(ref)
                return terminal.verify_pty(originals, command, argv, here, host, raw, paths, side, selected_target,
                                           driver=identity(ROOT / 'scripts' / 'node_tty_pty.py'))

            write_json(observation_path, observation)
            display, _, _ = replay(observation)
            self.assertEqual(display, b'tty:borrower\n')
            without_actions = {key: value for key, value in observation.items() if key != 'forced_group_actions'}
            write_json(observation_path, without_actions)
            with self.assertRaisesRegex(ValueError, 'forced group actions differ'):
                replay(without_actions)
            write_json(observation_path, observation)
            wrong_target = 'linux-x64' if host['os'] == 'Darwin' else 'darwin-x64'
            with self.assertRaisesRegex(ValueError, 'does not match execution host'):
                replay(observation, wrong_target)

            honest = observation_path.read_bytes()
            for member, passing, failing in (
                ('status', b'"status": "pass"', b'"status": "fail"'),
                ('mode_restored', b'"mode_restored": true', b'"mode_restored": false'),
            ):
                self.assertEqual(honest.count(passing), 1)
                for first, second in ((failing, passing), (passing, failing)):
                    with self.subTest(duplicate=member, first=first):
                        observation_path.write_bytes(honest.replace(passing, first + b', ' + second))
                        with self.assertRaisesRegex(ValueError, 'Duplicate JSON key: ' + member):
                            replay(observation)

            for label, field, value, reason in (
                ('status', 'status', 'fail', 'nonpassing observation'),
                ('cleanup', 'checks', dict(observation['checks'], mode_restored=False), 'nonpassing observation'),
                ('observer error', 'error', 'PTY cleanup failed', 'reported an error'),
                ('empty observer error', 'error', None, 'reported an error'),
                ('forced retirement', 'forced_group_actions', [{'result': 0}], 'forced group actions differ'),
                ('failed forced retirement', 'forced_group_actions', [{'result': -1}], 'forced group actions differ'),
                ('malformed retirement', 'forced_group_actions', {}, 'forced group actions differ'),
                ('wall clock', 'finished_at', (stamp(observation['started_at']) + timedelta(minutes=30)).isoformat(),
                 'wall interval exceeded'),
                ('monotonic clock', 'watchdog', dict(observation['watchdog'], finished_monotonic_ns=
                    observation['watchdog']['started_monotonic_ns'] + 30 * 60 * 10**9), 'monotonic interval'),
                ('environment', 'environment', dict(observation['environment'], cleared_environment_variables=[]),
                 'environment profile differs'),
            ):
                with self.subTest(label=label):
                    changed = dict(observation, **{field: value})
                    write_json(observation_path, changed)
                    with self.assertRaisesRegex(ValueError, reason):
                        replay(changed)
