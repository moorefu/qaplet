# SPDX-License-Identifier: MIT
"""Check the util and console native evidence route."""
import json
from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import m3_util_console_c as util_console
from m3_checkpoint_c import record_path
from m3_native_matrix import Originals
from workflow_support import identity


class UtilConsoleLaneContract(unittest.TestCase):
    def test_workflow_builds_sealed_hosts_once_and_runs_the_same_supply_on_five_targets(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply = jobs['supply']
        self.assertEqual(supply['runs-on'], 'ubuntu-24.04')
        steps = supply['steps']
        build, = [step for step in steps if 'm3_ci.py build-util-console-c ' in step.get('run', '')]
        self.assertLess(next(i for i, step in enumerate(steps) if step.get('id') == 'seal'), steps.index(build))
        self.assertLess(steps.index(build), next(i for i, step in enumerate(steps) if step.get('id') == 'upload-supply'))
        self.assertIn('--supply out/m3-ci/supply --commit ${{ github.sha }}', build['run'])
        self.assertEqual(build['if'], "${{ !cancelled() && steps.seal.outcome == 'success' && (needs.m3-plan.outputs.m3_mode != 'targeted' || contains(needs.m3-plan.outputs.m3_groups, 'terminal')) }}")
        native = jobs['native']
        self.assertEqual(len(native['strategy']['matrix']['include']), 5)
        run, = [step for step in native['steps'] if 'm3_ci.py run --lane util-console-c ' in step.get('run', '')]
        self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertIn('--supply out/m3-ci/supply --commit ${{ github.sha }}', run['run'])
        self.assertIn('--target ${{ matrix.target }}', run['run'])

class UtilConsoleRawContract(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.name = '31-util-defaults'
        self.case = util_console.CASES[self.name]
        self.cwd = self.root / 'cases' / self.name
        self.capture = self.cwd.with_name(self.name + '-capture')
        self.cwd.mkdir(parents=True)
        self.capture.mkdir()
        fixture = self.cwd / 'defaults.mjs'
        fixture.write_bytes((ROOT / 'tests/fixtures/node-util/defaults.mjs').read_bytes())
        self.row = {'artifact': {'path': str(self.root / 'qaplet.com')}, 'fixture': identity(fixture),
                    'fixture_after': identity(fixture), 'sealed_fixture': identity(fixture)}
        raw = {}
        for key, filename, data in (
            ('stdin', 'stdin.bin', b''),
            ('stdout', 'stdout.log', bytes.fromhex('c3a9') * 524287 + b'.\n'),
            ('stderr', 'stderr.log', b'default text budget verified\n'),
        ):
            path = self.capture / filename
            path.write_bytes(data)
            raw[key] = identity(path)
        self.command = dict(
            argv=[self.row['artifact']['path'], 'run', '--compat=node', str(fixture)], cwd=str(self.cwd),
            stdio={'stdin': 'empty regular file', 'stdout': 'regular file', 'stderr': 'regular file'},
            parent_fstat_regular=[True, True, True], timeout_seconds=30, max_output_bytes=1114112,
            exit_code=0, timed_out=False, supervisor_reason=None, capture={
                'truncated': False, 'retained_budget_bytes': 1114112,
                'observed_temporary_bytes': {'stdout': 1048576, 'stderr': 29},
                'observed_overshoot_bytes': 0,
            },
            started_at='2026-01-01T00:00:00+00:00', finished_at='2026-01-01T00:00:01+00:00',
            stdin=raw['stdin'], logs={key: raw[key] for key in ('stdout', 'stderr')},
            stdout_log=raw['stdout']['path'], stderr_log=raw['stderr']['path'], pid=10,
            supervisor_cleanup=dict(scope='owned non-breakaway Job', leader_pid=10, complete=True,
                                    retained_processes_before_cleanup=0, terminate_owned_job=True,
                                    created_suspended=True, assigned_before_resume=True,
                                    live_job_members_before_cleanup=[], active_processes=0),
        )
        self.row['command'] = self.command

    def replay(self):
        originals = Originals([])
        prepared = util_console.preflight_case(originals, self.row, self.name, self.case, record_path(self.root),
                                               self.root, [], 'win-x64')
        return util_console.verify_case(originals, self.row, self.case, 'win-x64', *prepared)

    def test_full_default_budget_on_its_original_cwd_and_both_streams(self):
        self.assertEqual(self.replay()['stdout']['size_bytes'], 1048576)
        self.command['cwd'] = str(self.capture)
        with self.assertRaisesRegex(ValueError, 'actual invocation'):
            self.replay()

    def test_rehashed_fixture_copy_does_not_replace_the_sealed_recipe(self):
        fixture = Path(self.row['fixture']['path'])
        fixture.write_bytes(b'// substitute\n')
        self.row['fixture'] = self.row['fixture_after'] = identity(fixture)
        with self.assertRaisesRegex(ValueError, 'sealed bytes'):
            self.replay()

    def test_rehashed_equal_length_stdout_mutation_fails(self):
        stdout = Path(self.command['stdout_log'])
        stdout.write_bytes(b'x' + stdout.read_bytes()[1:])
        self.command['logs']['stdout'] = identity(stdout)
        with self.assertRaisesRegex(ValueError, 'raw output'):
            self.replay()

    def test_complete_capture_counters_match_the_retained_streams(self):
        capture = self.command['capture']
        capture['observed_temporary_bytes']['stdout'] = 1000000000
        capture['observed_overshoot_bytes'] = 1000000000
        with self.assertRaisesRegex(ValueError, 'capture counters'):
            self.replay()

    def test_a_held_pass_requires_both_stop_and_direct_close(self):
        def summarize(stop, close):
            return util_console.contract_results({}, {
                '31-console-held-stop': {'status': stop},
                '31-console-held-close': {'status': close},
                '31-util-allocator': {'kind': 'controlled-allocation', 'status': 'pass'},
            })
        self.assertEqual(summarize('pass', 'not_run')['31-console-held']['status'], 'not_run')
        self.assertEqual(summarize('pass', 'fail')['31-console-held']['status'], 'fail')
        passed = summarize('pass', 'pass')
        self.assertEqual(passed['31-console-held']['kind'], 'controlled-held-executor')
        self.assertEqual(passed['31-console-held']['status'], 'pass')
        self.assertEqual(passed['31-util-allocator']['kind'], 'controlled-allocation')
