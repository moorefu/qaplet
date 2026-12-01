# SPDX-License-Identifier: MIT
"""Check that every GitHub native target runs the Ubuntu package C supply."""
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]


class PackageCWorkflow(unittest.TestCase):
    def test_builds_after_seal_and_runs_every_native_target(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply = jobs['supply']
        steps = supply['steps']
        build, = (step for step in steps if ' build-package-c ' in step.get('run', ''))
        self.assertEqual(supply['runs-on'], 'ubuntu-24.04')
        seal = next(step for step in steps if step.get('id') == 'seal')
        upload = next(step for step in steps if step.get('id') == 'upload-supply')
        self.assertLess(steps.index(seal), steps.index(build))
        self.assertLess(steps.index(build), steps.index(upload))
        self.assertEqual(build['if'], "${{ !cancelled() && steps.seal.outcome == 'success' }}")
        self.assertEqual(build['run'], 'python scripts/m3_ci.py build-package-c '
                         '--supply out/m3-ci/supply --commit ${{ github.sha }}')
        native, = (step for step in jobs['native']['steps'] if ' --lane package-c ' in step.get('run', ''))
        self.assertEqual(native['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertEqual(native['run'], 'python scripts/m3_ci.py run --lane package-c '
                         '--supply out/m3-ci/supply --commit ${{ github.sha }} --target ${{ matrix.target }} '
                         '--runner ${{ matrix.runner }} --output out/m3-ci/results/package-c')


if __name__ == '__main__':
    unittest.main()
