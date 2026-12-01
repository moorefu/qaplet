# SPDX-License-Identifier: MIT
"""Keep the formally required terminal contracts visible on every declared target."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from m3_native_matrix import TARGETS, catalog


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
