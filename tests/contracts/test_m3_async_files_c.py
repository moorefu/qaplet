# SPDX-License-Identifier: MIT
"""Verify native async file C routes at the formal matrix boundary."""
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from input_lock import InputLock

from m3_native_matrix import catalog, evaluate
from workflow_support import identity, write_json


MIXED = '27-mixed-logical-fd'
HELD = '27-held-read-abort-write'
BUDGET = '27-whole-fifo-budget'
HELD_STDOUT = (
    b'pipe_read closed wait_timeout busy: operations=1 data=8\n'
    b'pipe_read released=1 quiescent destroyed: operations=0 data=0 callbacks=1\n'
    b'held read observed in Linux pipe_read and retired after write\n'
    b'pipe_write aborted: operations=1 data=524288 running=1 callbacks=1 capacity=8192\n'
    b'aborted write left 131072 FIFO bytes, worker running 0\n'
    b'pipe_write drained quiescent destroyed: operations=0 data=0 callbacks=1\n'
    b'async file physical retirement and quota recovery: pass\n'
)
ROUTES = {
    MIXED: ('mixed', ('node-fs-async/host-async-mixed.mjs',), ('mixed-close.fifo',),
            b'closeSync FIFO writer rejected with ENXIO before Runtime close\n'
            b'mixed synchronous admission and physical close: pass\n'),
    HELD: ('', ('node-fs/host-async-hold.mjs', 'node-fs/host-async-limits.mjs', 'node-fs-async/host-abort-write.mjs'),
           ('held.fifo', 'write.fifo'), HELD_STDOUT),
    BUDGET: ('whole-fifo', ('node-fs-async/host-async-whole-fifo.mjs',), ('budget-fit.fifo', 'budget-overflow.fifo'),
             b'whole FIFO data fits available quota and overflow recovers: pass\n'),
}


class AsyncFilesCatalog(unittest.TestCase):
    def test_mixed_route_on_five_native_targets_and_linux_only_fifo_routes(self):
        cases = catalog()['cases']
        mixed = cases['27-mixed-logical-fd']
        self.assertEqual(set(mixed['applicable']),
                         {'linux-x64', 'linux-arm64', 'win-x64', 'darwin-x64', 'darwin-arm64'})
        self.assertEqual(mixed['native_route']['lane'], 'async_files_c')
        self.assertEqual(mixed['native_route']['targets'], mixed['applicable'])
        for name in (HELD, BUDGET):
            self.assertEqual(cases[name]['applicable'], ['linux-x64', 'linux-arm64'])
            self.assertEqual(cases[name]['native_route'],
                             {'lane': 'async_files_c', 'targets': ['linux-x64', 'linux-arm64']})

    def test_workflow_builds_after_seal_and_executes_all_native_targets(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply = jobs['supply']['steps']
        build, = [step for step in supply if 'build-async-files-c ' in step.get('run', '')]
        self.assertLess(next(i for i, step in enumerate(supply) if step.get('id') == 'seal'), supply.index(build))
        self.assertLess(supply.index(build), next(i for i, step in enumerate(supply) if step.get('id') == 'upload-supply'))
        self.assertEqual(build['if'], "${{ !cancelled() && steps.seal.outcome == 'success' && (needs.m3-plan.outputs.m3_mode != 'targeted' || contains(needs.m3-plan.outputs.m3_groups, 'files')) }}")
        run, = [step for step in jobs['native']['steps'] if '--lane async-files-c ' in step.get('run', '')]
        self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertIn('--output out/m3-ci/results/async-files-c', run['run'])


class AsyncFilesReplay(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        supply = self.root / 'supply'
        self.build = supply / 'async-files-c'
        self.build.mkdir(parents=True)
        build_ref = self.build / 'build.json'
        write_json(build_ref, {})
        producer = supply / 'sdk/build.json'
        producer.parent.mkdir()
        write_json(producer, {'input_lock': InputLock().identity(),
                              'status': 'pass', 'sdk_recipe': {'git_commit': 'source', 'sha256': 'recipe',
                    'files': [{**identity(ROOT / 'compat/matrix.json'), 'path': 'compat/matrix.json'}]}})
        archive = supply / 'sdk/artifacts/qaplet-sdk.zip'
        archive.parent.mkdir()
        archive.touch()
        self.handoff = supply / 'lineage.json'
        lineage = {'source': 'source', 'recipe': 'recipe', 'sdk': 'sdk'}
        write_json(self.handoff, dict(lineage, schema='qaplet-m3-ci-supply.v1', status='pass',
                                     supplier=identity(producer), archive=identity(archive),
                                     input_lock=identity(ROOT / 'toolchains/qaplet.lock.json')))
        self.output = self.root / 'native'
        self.image = self.build / 'artifacts/qaplet-node-async-files.com'
        self.image.parent.mkdir()
        self.image.write_bytes(b'fixture image subject')
        self.loader = '/supply/loaders/ape-x86_64.elf'
        self.fixtures = {}
        self.lane = dict(lineage, schema='qaplet-m3-ci-lane.v1', scope='async-files-c', target='linux-x64',
                         formal_m3=False, build=identity(build_ref), lineage=identity(self.handoff), ci=None,
                         evidence_directory=str(self.output), cases={})
        for name, (mode, members, fifo_names, stdout) in ROUTES.items():
            self.add_row(name, mode, members, fifo_names, stdout)

    def add_row(self, name, mode, members, fifo_names, stdout):
        fixture_refs = []
        for member in members:
            key = 'sdk/' + member
            fixture = self.build / 'inputs' / key
            fixture.parent.mkdir(parents=True, exist_ok=True)
            fixture.write_bytes(member.encode())
            self.fixtures[key] = fixture
            fixture_refs.append(identity(fixture))
        here = self.output / 'cases' / name
        here.mkdir(parents=True)
        capture = here.with_name(name + '-capture')
        capture.mkdir()
        streams = {}
        for stream, filename, data in (('stdin', 'stdin.bin', b''), ('stdout', 'stdout.log', stdout),
                                       ('stderr', 'stderr.log', b'')):
            path = capture / filename
            path.write_bytes(data)
            streams[stream] = identity(path)
        cwd = f'/tmp/qaplet-{name}-12345678'
        fifo = here / 'fifo.json'
        write_json(fifo, dict(cwd=cwd, before=dict.fromkeys(fifo_names, stat.S_IFIFO), remaining=[], removed=True))
        command = dict(argv=[self.loader, str(self.image), *([mode] if mode else []),
                             *(ref['path'] for ref in fixture_refs)], cwd=cwd,
                       stdio={'stdin': 'empty regular file', 'stdout': 'regular file', 'stderr': 'regular file'},
                       parent_fstat_regular=[True, True, True], timeout_seconds=30, max_output_bytes=1024,
                       exit_code=0, timed_out=False, supervisor_reason=None, product_cleanup_claimed=False,
                       capture={'truncated': False, 'retained_budget_bytes': 1024, 'observed_overshoot_bytes': 0,
                                'observed_temporary_bytes': {'stdout': len(stdout), 'stderr': 0}},
                       leader_observation={'running_at_seconds': 0.0, 'exited_by_seconds': 0.2},
                       started_at='2026-01-01T00:00:00+00:00', finished_at='2026-01-01T00:00:01+00:00',
                       stdin=streams['stdin'], logs={key: streams[key] for key in ('stdout', 'stderr')},
                       stdout_log=streams['stdout']['path'], stderr_log=streams['stderr']['path'], pid=42,
                       supervisor_cleanup=dict(scope='owned POSIX process group', group_sigkill_sent=True,
                                               escaped_sessions_claimed=False, descendants_reaped_by_runner=False,
                                               complete=True, retained_processes_before_cleanup=0,
                                               live_group_members_after=0))
        self.lane['cases'][name] = dict(artifact=identity(self.image), fixtures=fixture_refs, command=command,
                                        fifo=identity(fifo))

    def replay(self, target='linux-x64'):
        from m3_checkpoint_c import record_path

        lane = self.output / 'lane.json'
        selection = self.root / 'selection.json'
        write_json(lane, self.lane)
        write_json(selection, {'schema': 'qaplet-m3-native-selection.v1', 'handoff': identity(self.handoff),
                               'native': {target: {'async_files_c': identity(lane)}}})
        report = self.root / f'matrix-{target}.json'
        args = SimpleNamespace(selection=selection, report=report, path_map=[], endurance_driver=None)
        with patch('m3_async_files_c.verify_build', return_value=(
                {'ci': None}, {'qaplet-node-async-files': self.image}, self.fixtures)), patch(
                'm3_async_files_c.native_launcher', return_value=(
                    record_path(self.output), record_path(self.build), [self.loader])):
            self.assertEqual(evaluate(args), 1)
        matrix = json.loads(report.read_bytes())
        self.assertEqual(matrix['status'], 'incomplete')
        return next(row for row in matrix['native'] if row['target'] == target)

    def replace_stdout(self, name, data):
        command = self.lane['cases'][name]['command']
        path = Path(command['stdout_log'])
        path.write_bytes(data)
        command['logs']['stdout'] = identity(path)
        command['capture']['observed_temporary_bytes']['stdout'] = len(data)

    def assert_refuses(self, name, reason):
        cases = self.replay()['cases']
        self.assertEqual(set(cases['pass']), ROUTES.keys() - {name})
        self.assertIn(reason, cases['nonpassing'][name]['reason'])

    def test_replays_each_of_the_three_linux_contracts(self):
        self.assertEqual(set(self.replay()['cases']['pass']), ROUTES.keys())

    def test_linux_arm64_lane_is_eligible_for_the_same_contracts(self):
        self.lane['target'] = 'linux-arm64'
        self.assertEqual(set(self.replay('linux-arm64')['cases']['pass']), ROUTES.keys())

    def test_windows_cannot_claim_fifo_credit(self):
        self.lane['target'] = 'win-x64'
        row = self.replay('win-x64')
        self.assertIn('Unexpected async file case inventory for target', row['async_files_c']['error'])
        self.assertIn(MIXED, row['cases']['not_run'])

    def test_windows_mixed_case_cannot_reuse_the_posix_fixture(self):
        self.lane['target'] = 'win-x64'
        self.lane['cases'] = {MIXED: self.lane['cases'][MIXED]}
        row = self.replay('win-x64')
        self.assertEqual(row['async_files_c']['ordinary'], {})
        self.assertIn('Unexpected checkpoint original path', row['cases']['nonpassing'][MIXED]['reason'])

    def test_missing_darwin_mixed_case_stays_not_run(self):
        self.lane['cases'] = {}
        for target in ('darwin-x64', 'darwin-arm64'):
            with self.subTest(target=target):
                self.lane['target'] = target
                row = self.replay(target)
                self.assertEqual(row['async_files_c']['ordinary'][MIXED]['status'], 'not_run')
                self.assertIn(MIXED, row['cases']['not_run'])

    def test_refuses_rehashed_stdout_without_worker_in_pipe_write(self):
        self.replace_stdout(HELD, HELD_STDOUT.replace(b'pipe_write aborted:', b'file_write aborted:'))
        self.assert_refuses(HELD, 'Missing real pipe_read or pipe_write activity')

    def test_refuses_rehashed_transferred_count_that_equals_full_write(self):
        self.replace_stdout(HELD, HELD_STDOUT.replace(b'131072', b'524288'))
        self.assert_refuses(HELD, 'partial-write count differs')

    def test_refuses_remaining_fifo_even_with_updated_digest(self):
        row = self.lane['cases'][MIXED]
        path = Path(row['fifo']['path'])
        record = json.loads(path.read_bytes())
        record['remaining'] = ['mixed-close.fifo']
        write_json(path, record)
        row['fifo'] = identity(path)
        self.assert_refuses(MIXED, 'FIFO inventory or cleanup differs')

    def test_refuses_aliased_empty_stderr(self):
        stderr = Path(self.lane['cases'][BUDGET]['command']['stderr_log'])
        os.link(stderr, self.root / 'aliased.log')
        self.assert_refuses(BUDGET, 'multiple physical links')
