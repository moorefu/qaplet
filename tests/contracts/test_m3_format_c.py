# SPDX-License-Identifier: MIT
"""The public format Host consumes one sealed Ubuntu build on each native target."""
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]


class NativeFormatCWorkflow(unittest.TestCase):
    def test_runs_external_public_host_on_every_native_supply_consumer(self):
        jobs = json.loads((ROOT / ".github/workflows/m3-acceptance.yml").read_bytes())["jobs"]
        supplier = jobs["supply"]
        self.assertEqual(supplier["runs-on"], "ubuntu-24.04")
        supply_steps = supplier["steps"]
        build = next((step for step in supply_steps if " build-format-c " in step.get("run", "")), None)
        self.assertIsNotNone(build, "the sealed Ubuntu supply must contain the public format Host")
        self.assertLess(supply_steps.index(next(step for step in supply_steps if step.get("id") == "seal")),
                        supply_steps.index(build))
        self.assertLess(supply_steps.index(build),
                        supply_steps.index(next(step for step in supply_steps if step.get("id") == "upload-supply")))
        native_steps = jobs["native"]["steps"]
        run = next((step for step in native_steps if "--lane format-c " in step.get("run", "")), None)
        self.assertIsNotNone(run)
        self.assertEqual(run["if"], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertIn("--target ${{ matrix.target }} --runner ${{ matrix.runner }}", run["run"])
