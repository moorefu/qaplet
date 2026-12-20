# SPDX-License-Identifier: MIT
"""Pure factory logic under Node in repository contracts. No network, no builds."""
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def fixture():
    script = (ROOT / 'tests/fixtures/network/ws-lifecycle.mjs').read_text(encoding='utf-8')
    factory = (ROOT / 'src/network_ws.js').read_text(encoding='utf-8')
    return script.replace('/*INSERT_WS_FACTORY*/', factory)


class TestSocketLifecycle(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'local Node required for standalone JS factory')
    def test_ws_cleanup(self):
        result = subprocess.run(['node', '--input-type=module'], input=fixture(), text=True,
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'ws lifecycle ok')
