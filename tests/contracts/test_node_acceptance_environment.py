# SPDX-License-Identifier: MIT
"""Acceptance subprocesses isolate the fixed Oracle startup environment."""
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('acceptance', ROOT / 'scripts/node_buffer_acceptance.py')
acceptance = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acceptance)

class AcceptanceEnvironment(unittest.TestCase):
    def test_real_child_clears_and_records_all_four_ambient_node_variables(self):
        names = ['NODE_OPTIONS', 'NODE_PATH', 'NODE_EXTRA_CA_CERTS', 'NODE_ICU_DATA']
        sentinels = {key: 'qaplet-review-sentinel-' + key for key in names}
        with patch.dict(os.environ, sentinels), tempfile.TemporaryDirectory() as temporary:
            result = acceptance.run([sys.executable, '-c',
                'import os; assert not any(k in os.environ for k in ' + repr(names) + ')'],
                Path(temporary), 'sanitized')
            self.assertEqual(result['exit_code'], 0)
            self.assertEqual(result['cleared_environment_variables'], names)
            self.assertEqual(result['environment_profile'], 'sanitized-node-oracle')
            self.assertTrue(all(os.environ[key] == value for key, value in sentinels.items()))

    def test_explicit_profile_keeps_its_inputs_and_still_sanitizes_node_startup(self):
        names = ['NODE_OPTIONS', 'NODE_PATH', 'NODE_EXTRA_CA_CERTS', 'NODE_ICU_DATA']
        environment = dict(os.environ, QAPLET_PROFILE_SENTINEL='explicit')
        environment.update({name: 'sentinel' for name in names})
        with tempfile.TemporaryDirectory() as temporary:
            result = acceptance.run([sys.executable, '-c',
                "import os; assert os.environ['QAPLET_PROFILE_SENTINEL']=='explicit'; assert not any(k in os.environ for k in " + repr(names) + ')'],
                Path(temporary), 'explicit', env=environment)
            self.assertEqual(result['exit_code'], 0)
            self.assertEqual(result['cleared_environment_variables'], names)
            self.assertEqual(result['environment_profile'], 'sanitized-explicit')

if __name__ == '__main__':
    unittest.main()
