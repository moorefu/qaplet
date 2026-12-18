# SPDX-License-Identifier: MIT
"""Check that every GitHub native target runs the Ubuntu package C supply."""
import json
import sys
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import m3_package_c as package
from m3_checkpoint_c import record_path
from m3_native_matrix import Originals, catalog
from sdk import digest
from workflow_support import identity


class PackageCWorkflow(unittest.TestCase):
    def test_cached_miss_uses_the_sealed_ordinary_route(self):
        self.assertEqual(package.CASES.get('13-c-cached-miss'), 'cached-miss')
        self.assertEqual(package.SPEC.input_sources()['sdk/node-package/cached-miss-quota.mjs'],
                         'tests/fixtures/node-package/cached-miss-quota.mjs')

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
        self.assertEqual(build['if'], "${{ !cancelled() && steps.seal.outcome == 'success' && (needs.m3-plan.outputs.m3_mode != 'targeted' || contains(needs.m3-plan.outputs.m3_groups, 'modules')) }}")
        self.assertEqual(build['run'], 'python scripts/m3_ci.py build-package-c '
                         '--supply out/m3-ci/supply --commit ${{ github.sha }}')
        native, = (step for step in jobs['native']['steps'] if ' --lane package-c ' in step.get('run', ''))
        self.assertEqual(native['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertEqual(native['run'], 'python scripts/m3_ci.py run --lane package-c '
                         '--supply out/m3-ci/supply --commit ${{ github.sha }} --target ${{ matrix.target }} '
                         '--runner ${{ matrix.runner }} --output out/m3-ci/results/package-c')


    def test_controlled_fault_has_its_own_required_native_route(self):
        case = catalog()['cases']['13-c-fault']
        self.assertEqual(case['native_route'], {'lane': 'package_controlled_c', 'targets': case['applicable'],
                                                'kind': 'controlled-native-allocation'})
        self.assertNotIn('13-c-fault', package.CASES)


class PackageCReplay(unittest.TestCase):
    def test_failed_graph_does_not_claim_another_case_capture(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            image = root / 'artifacts' / (package.HOST + '.com')
            image.parent.mkdir()
            image.touch()
            image_ref = identity(image)
            fixture_input = root / 'inputs' / package.FIXTURES
            cases = {}
            captures = {}
            for mode in ('cache', 'isolation'):
                cwd = root / 'cases' / mode
                cwd.mkdir(parents=True)
                capture = cwd.with_name(mode + '-capture')
                capture.mkdir()
                stdin, stdout, stderr = (capture / name for name in ('stdin.bin', 'stdout.log', 'stderr.log'))
                stdin.touch()
                stderr.touch()
                stdout.write_bytes(b'package public C: pass\n')
                captures[mode] = stdout
                command = {
                    'argv': [str(image), mode, str(fixture_input), str(cwd)], 'cwd': str(cwd),
                    'pid': 101, 'exit_code': 0, 'timeout_seconds': 30, 'max_output_bytes': 65536,
                    'started_at': '2026-01-01T00:00:00Z', 'finished_at': '2026-01-01T00:00:01Z',
                    'stdin': identity(stdin), 'stdout_log': str(stdout), 'stderr_log': str(stderr),
                    'logs': {'stdout': identity(stdout), 'stderr': identity(stderr)},
                    'stdio': {'stdin': 'empty regular file', 'stdout': 'regular file', 'stderr': 'regular file'},
                    'parent_fstat_regular': [True] * 3, 'capture': {'truncated': False},
                    'timed_out': False, 'supervisor_reason': None,
                    'supervisor_cleanup': {'scope': 'owned non-breakaway Job', 'complete': True,
                                           'leader_pid': 101, 'created_suspended': True, 'assigned_before_resume': True,
                                           'terminate_owned_job': True, 'retained_processes_before_cleanup': 0,
                                           'live_job_members_before_cleanup': [], 'active_processes': 0},
                }
                cases['13-c-' + mode] = {'artifact': image_ref, 'command': command,
                                        'graph': {'directories': [], 'files': {}}}
            handoff = {'source': 'source', 'recipe': 'recipe', 'sdk': 'sdk'}
            lane = {**handoff, 'schema': 'qaplet-m3-ci-lane.v1', 'scope': 'package-c', 'target': 'win-x64',
                    'formal_m3': False, 'host_environment_removed': 'QAPLET_PACKAGE_HOST',
                    'lineage': image_ref, 'build': {}, 'ci': None, 'cases': cases}
            empty_graph = digest({'directories': [], 'files': {}})
            with (patch.object(package, 'verify_build', return_value=({'ci': None}, {package.HOST: image}, {})),
                  patch.object(package, 'native_launcher', return_value=(record_path(root), record_path(root), [])),
                  patch.dict(package.FIXTURE_DIGESTS, cache=empty_graph, isolation=empty_graph)):
                def replay():
                    return package.replay(Originals([]), lane, image_ref, handoff, 'win-x64')['ordinary']

                self.assertEqual(replay()['13-c-isolation']['status'], 'pass')
                captures['cache'].unlink()
                captures['cache'].hardlink_to(captures['isolation'])
                aliased = replay()
                self.assertEqual(aliased['13-c-cache']['status'], 'pass')
                self.assertEqual(aliased['13-c-isolation']['status'], 'fail')
                (root / 'cases' / 'cache' / 'unexpected').mkdir()
                spoiled = replay()
                self.assertIn('graph inventory', spoiled['13-c-cache']['reason'])
                self.assertEqual(spoiled['13-c-isolation']['status'], 'pass')


if __name__ == '__main__':
    unittest.main()
