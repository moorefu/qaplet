# SPDX-License-Identifier: MIT
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class FormatFaultWorkflowContract(unittest.TestCase):
    def test_supply_builds_and_native_jobs_consume_controlled_format_hosts(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        build, = [step for job in jobs.values() for step in job['steps']
                  if ' build-format-faults-c ' in step.get('run', '')]
        run, = [step for job in jobs.values() for step in job['steps']
                if '--lane format-faults-c ' in step.get('run', '')]
        self.assertIn("steps.seal.outcome == 'success'", build['if'])
        self.assertIn("steps.download-supply.outcome == 'success'", run['if'])
        self.assertIn('--output out/m3-ci/results/format-faults-c', run['run'])
