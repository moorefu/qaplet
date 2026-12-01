# SPDX-License-Identifier: MIT
"""Check the same-supply native routes for relocation and public C entry."""
import json
import platform
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import m3_relocated
from m3_checkpoint_c import record_path
from m3_native_matrix import Originals, TARGETS, catalog
from node_oracle import supervised
from sdk_node_example import runtime_environment


class RelocationWorkflow(unittest.TestCase):
    def test_each_native_job_replays_one_ubuntu_built_package_example(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply, native = jobs['supply'], jobs['native']
        build, = [step for step in supply['steps'] if ' build-relocated ' in step.get('run', '')]
        seal, = [step for step in supply['steps'] if step.get('id') == 'seal']
        upload, = [step for step in supply['steps'] if step.get('id') == 'upload-supply']
        self.assertEqual(supply['runs-on'], 'ubuntu-24.04')
        self.assertLess(supply['steps'].index(seal), supply['steps'].index(build))
        self.assertLess(supply['steps'].index(build), supply['steps'].index(upload))
        self.assertEqual(build['if'], "${{ !cancelled() && steps.seal.outcome == 'success' }}")
        self.assertEqual({row['target'] for row in native['strategy']['matrix']['include']}, set(TARGETS))
        run, = [step for step in native['steps'] if ' --lane relocated ' in step.get('run', '')]
        self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")

    def test_entry_and_relocation_have_separate_native_results(self):
        cases = catalog()['cases']
        entry = cases['03-sdk-entry-boundary']
        relocated = cases['43-same-supply-relocated']
        self.assertEqual(entry['c_route'], {'lane': 'relocated', 'modes': ['entry-boundary']})
        self.assertEqual(relocated['c_route']['lane'], 'relocated')
        self.assertNotIn('entry-boundary', relocated['c_route']['modes'])
        for case in (entry, relocated):
            self.assertEqual(set(case['applicable']), set(TARGETS))
            self.assertIsNone(case['route'])


class RelocationCaptureContract(unittest.TestCase):
    def test_running_leader_cannot_exceed_the_watchdog(self):
        system = platform.system()
        target = "win-x64" if system == "Windows" else "linux-x64"
        if system == "Darwin":
            target = "darwin-arm64" if platform.machine() == "arm64" else "darwin-x64"
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            argv = [sys.executable, "-c", "print('relocated')"]
            environment = runtime_environment(cwd)
            command = supervised(argv, cwd / "cli-file", 30, environment, m3_relocated.OUTPUT_LIMIT,
                                 stdio="regular-files", cwd=cwd)
            command["runtime_environment"] = environment
            command["leader_observation"] = {"running_at_seconds": 29.5, "exited_by_seconds": 32}
            args = (record_path(str(cwd)), "cli-file", str(cwd), target, argv, 0, b"")
            stdout, stderr = m3_relocated.verify_capture(Originals([]), command, *args)
            self.assertEqual(stdout.splitlines(), [b"relocated"])
            self.assertEqual(stderr, b"")

            command["leader_observation"] = {"running_at_seconds": 31, "exited_by_seconds": 32}
            with self.assertRaisesRegex(ValueError, "exceeded its watchdog bounds"):
                m3_relocated.verify_capture(Originals([]), command, *args)
