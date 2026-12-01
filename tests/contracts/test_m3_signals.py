# SPDX-License-Identifier: MIT
"""Check the M3 catalog's explicit SDK and native terminal applicability."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))

from m3_native_matrix import catalog


class SignalsCatalog(unittest.TestCase):
    def test_sdk_route_requires_ordinary_execution_on_every_native_target(self):
        inventory = catalog()
        case = inventory['cases']['35-explicit-sdk-signals']
        self.assertEqual(case['applicable'], [row['target'] for row in inventory['native']])
        self.assertEqual(case['c_route'], {'lane': 'signals_c', 'modes': ['35-explicit-sdk-signals']})
        for controlled in ('35-signal-wake-fault', '35-signal-wait-handoff'):
            self.assertNotIn(controlled, inventory['cases'])

    def test_system_routes_only_credit_the_declared_native_backend(self):
        cases = catalog()['cases']
        for case, target, driver in (('35-posix-signals', 'linux-x64', 'scripts/node_tty_pty.py'),
                                     ('35-console-sigint', 'win-x64', 'scripts/node_signals_console.py')):
            self.assertEqual(cases[case]['applicable'], [target])
            self.assertEqual(cases[case]['native_route'], {'lane': 'signals_cli', 'target': target, 'driver': driver})
