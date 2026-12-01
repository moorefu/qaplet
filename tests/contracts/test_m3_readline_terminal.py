# SPDX-License-Identifier: MIT
"""Keep the formally required terminal contracts visible on every declared target."""
from datetime import timedelta
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from core_gate import stamp
from m3_native_matrix import Originals, TARGETS, catalog
import m3_readline_terminal as terminal
from workflow_support import identity, write_json


class ReadlineTerminalCatalog(unittest.TestCase):
    def test_x64_replay_routes_preserve_every_required_platform(self):
        cases = catalog()['cases']
        for name in ('pty-console', 'terminal-limits', 'terminal-restoration'):
            case = cases['34-readline-' + name]
            self.assertEqual(case['applicable'], list(TARGETS))
            self.assertIsNone(case['route'])
            self.assertEqual(case['native_route'], {
                'lane': 'readline_terminal', 'targets': ['linux-x64', 'win-x64'],
            })


@unittest.skipUnless(sys.platform == 'linux', 'A real Linux controlling PTY is required')
class ReadlinePtyReplay(unittest.TestCase):
    def test_sanitized_execution_and_watchdog_receipt(self):
        with tempfile.TemporaryDirectory() as temporary:
            here = Path(temporary).resolve()
            side = terminal.console.SDK
            argv = [str(Path(sys.executable).resolve()), '-c',
                    "import os; assert not {'NODE_OPTIONS', 'NODE_PATH'} & os.environ.keys()"]
            with patch.dict(os.environ, {'NODE_OPTIONS': 'test-option', 'NODE_PATH': 'test-directory'}):
                observation = terminal.run_linux_pty(argv, here, side)
            log = terminal.tty.PTY_LOG
            paths = {log: here / log, terminal.PTY_OBSERVATION: here / terminal.PTY_OBSERVATION}

            def replay(command):
                write_json(paths[terminal.PTY_OBSERVATION], command)
                originals = Originals([])
                raw = {name: identity(path) for name, path in paths.items()}
                for ref in raw.values():
                    originals.file(ref)
                return terminal.verify_pty(originals, command, argv, here, observation['host'], raw, paths, side)

            display, _, _ = replay(observation)
            self.assertEqual(display, b'tty:borrower\n')
            for label, field, value, reason in (
                ('status', 'status', 'fail', 'nonpassing observation'),
                ('cleanup', 'checks', dict(observation['checks'], mode_restored=False), 'nonpassing observation'),
                ('wall clock', 'finished_at', (stamp(observation['started_at']) + timedelta(minutes=30)).isoformat(),
                 'wall interval exceeded'),
                ('monotonic clock', 'watchdog', dict(observation['watchdog'], finished_monotonic_ns=
                    observation['watchdog']['started_monotonic_ns'] + 30 * 60 * 10**9), 'monotonic interval'),
                ('environment', 'environment', dict(observation['environment'], cleared_environment_variables=[]),
                 'environment profile differs'),
            ):
                with self.subTest(label=label):
                    changed = dict(observation, **{field: value})
                    with self.assertRaisesRegex(ValueError, reason):
                        replay(changed)
