# SPDX-License-Identifier: MIT
"""Pure factory logic under Node in repository contracts. No network, no builds."""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


sys.path.insert(0, str(ROOT / 'scripts'))
from ci_network import websocket_fixture as fixture


class TestSocketLifecycle(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'local Node required for standalone JS factory')
    def test_ws_cleanup(self):
        result = subprocess.run(['node', '--input-type=module'], input=fixture(), text=True,
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'ws lifecycle ok')
