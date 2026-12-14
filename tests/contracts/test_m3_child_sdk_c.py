# SPDX-License-Identifier: MIT
"""Replay exact package-external child cases at the formal matrix boundary."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from input_lock import InputLock

import m3_child_sdk_c
from m3_native_matrix import evaluate
from workflow_support import identity, write_json


WINDOWS_CASES = {
    '36-sdk-retirement': ('m2-process-node-retirement',
        b'M3 child retirement: one held unref slot; natural, explicit exit, stop and FAILED reap before close; direct close reaps separately: pass\n'),
    '37-execfile-sdk-limits': ('m3-execfile-limits',
        b'M3 execFile limits: atomic timer and listener admission, separate capture ceilings, retained output accounting and final retirement: pass\n'),
    '37-execfile-sdk-retirement': ('m3-execfile-retirement',
        b'M3 execFile retirement: natural, exit, stop, FAILED and close suppress callbacks and reap owned children: pass\n'),
}
HELD = '37-execfile-sdk-held'
WIN_MODE = 'm3-execfile-held-win32'
WIN_CAPTURE = (
    b'continue child live backend=win32 pid=11 SIGTERM=unsupported\n'
    b'continue abort calls=1 cause=ABORT_ERR stdout=R stderr=0 admission=ERR_QAPLET_LIMIT\n'
    b'continue process exited code=1 wait_executor=held processes=1 retained=1 helpers=1\n'
    b'continue drive wait=0 reason=2\n'
    b'continue drive wait=10 reason=2\n'
    b'continue wait executor released\n'
    b'continue callback remained single; exit and close SIGKILL\n'
    b'continue destroy=0 native=quiescent child_handles=0 processes=0 shared_io=0\n'
    b'close child live backend=win32 pid=12 SIGTERM=unsupported\n'
    b'close abort calls=1 cause=ABORT_ERR stdout=R stderr=0 admission=ERR_QAPLET_LIMIT\n'
    b'close process exited code=1 wait_executor=held processes=1 retained=1 helpers=1\n'
    b'close drive wait=0 reason=2\n'
    b'close drive wait=10 reason=2\n'
    b'close quiesce wait=0 elapsed_ms=0.025 reason=2 destroy=4 native=cleaning helpers=1\n'
    b'close quiesce wait=100 elapsed_ms=104.500 reason=2 destroy=4 native=cleaning helpers=1\n'
    b'close wait executor released\n'
    b'close destroy=0 native=quiescent child_handles=0 processes=0 shared_io=0\n'
)


@unittest.skipUnless(os.name == 'posix', 'POSIX loader and executable modes required')
class ChildSDKLaunchContract(unittest.TestCase):
    def test_posix_loader_can_launch_verified_file_only_host(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            supply = root / 'supply'
            archive = root / 'supply.zip'
            host_member = 'child-sdk-c/artifacts/qaplet-process-host.com'
            host_bytes = b'#!/bin/sh\nexit 0\n'
            with ZipFile(archive, 'w') as transport:
                transport.writestr(host_member, host_bytes)
                transport.writestr('child-sdk-c/build.json', '{}')
            with ZipFile(archive) as transport:
                transport.extractall(supply)
            host = supply / host_member
            loader = root / 'ape-fixture'
            loader.write_text('#!/bin/sh\ntest -x "$1" || exit 126\nexec "$@"\n', encoding='utf-8')
            loader.chmod(0o755)
            report = {'target': 'linux-x64', 'host': {}, 'commands': [], 'lineage': {}}

            def verified(*_):
                self.assertFalse(os.access(host, os.X_OK))
                return {}, {'qaplet-process-host': host}, None

            with (patch.object(m3_child_sdk_c, 'verify_build', side_effect=verified),
                  patch.object(m3_child_sdk_c, 'replay', return_value={'ordinary': {}})):
                m3_child_sdk_c.run(root / 'run', supply, [str(loader)], report, {}, None)
            self.assertEqual({row['command']['exit_code'] for row in report['cases'].values()}, {0})
            self.assertEqual(host.read_bytes(), host_bytes)


class ChildSDKReplayContract(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        supply = self.root / 'supply'
        producer = supply / 'sdk/build.json'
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
        self.build = supply / 'child-sdk-c/build.json'
        write_json(self.build, {})
        self.image = self.build.parent / 'artifacts/qaplet-process-host.com'
        self.image.parent.mkdir()
        self.image.write_bytes(b'host')
        self.child = self.image.parent / 'sdk/process-child.exe'
        self.child.parent.mkdir()
        self.child.write_bytes(b'PE child')
        self.output = self.root / 'native'
        self.lane = dict(lineage, schema='qaplet-m3-ci-lane.v1', scope='child-sdk-c', target='win-x64',
                         formal_m3=False, build=identity(self.build), lineage=identity(self.handoff), ci=None,
                         evidence_directory=str(self.output), workspace=str(self.root),
                         commands=[], host_logs={}, cases={}, fixture_tmpdir='.',
                         host=dict(os='Windows', cpu='x86_64', execution_arch='x86_64', execution_mode='native',
                                   kernel='10', page_size=4096),
                         loader={'status': 'not_applicable', 'route': 'Windows PE CreateProcess'})
        self.held = self.image.with_name('qaplet-execfile-held-win32.com')
        self.held.write_bytes(b'win32 held host')
        for case_id, (mode, stdout) in {**WINDOWS_CASES, HELD: (WIN_MODE, WIN_CAPTURE)}.items():
            here = self.output / 'cases' / mode
            here.mkdir(parents=True)
            (here / 'cwd.anchor').touch()
            capture = here.with_name(mode + '-capture')
            capture.mkdir()
            raw = {}
            for stream, filename, data in (('stdin', 'stdin.bin', b''), ('stdout', 'stdout.log', stdout),
                                           ('stderr', 'stderr.log', b'')):
                path = capture / filename
                path.write_bytes(data)
                raw[stream] = identity(path)
            image = self.held if case_id == HELD else self.image
            argv = ([str(image), '--' + mode, 'path=' + str(self.child),
                     'path=' + str(m3_child_sdk_c.PureWindowsPath(here) / 'execfile.mjs')]
                    if case_id == HELD else [str(image), '--' + mode, str(image), '-'])
            command = dict(argv=argv, cwd=str(here),
                           stdio={'stdin': 'empty regular file', 'stdout': 'regular file', 'stderr': 'regular file'},
                           parent_fstat_regular=[True, True, True], timeout_seconds=30, max_output_bytes=65536,
                           exit_code=0, timed_out=False, supervisor_reason=None, product_cleanup_claimed=False,
                           capture={'truncated': False, 'retained_budget_bytes': 65536, 'observed_overshoot_bytes': 0,
                                    'observed_temporary_bytes': {'stdout': len(stdout), 'stderr': 0}},
                           leader_observation={'running_at_seconds': 0.0, 'exited_by_seconds': 0.2},
                           started_at='2026-01-01T00:00:00+00:00', finished_at='2026-01-01T00:00:01+00:00',
                           stdin=raw['stdin'], logs={key: raw[key] for key in ('stdout', 'stderr')},
                           stdout_log=raw['stdout']['path'], stderr_log=raw['stderr']['path'], pid=10,
                           supervisor_cleanup=dict(scope='owned non-breakaway Job', leader_pid=10, complete=True,
                                                   retained_processes_before_cleanup=0, terminate_owned_job=True,
                                                   created_suspended=True, assigned_before_resume=True,
                                                   live_job_members_before_cleanup=[], active_processes=0))
            self.lane['cases'][case_id] = dict(artifact=identity(image), child=identity(self.child), command=command)

    def replay(self, *, link_lane=False):
        lane = self.output / 'lane.json'
        selection = self.root / 'selection.json'
        write_json(lane, self.lane)
        if link_lane:
            os.link(lane, self.root / 'lane-alias.json')
        write_json(selection, {'schema': 'qaplet-m3-native-selection.v1', 'handoff': identity(self.handoff),
                               'native': {'win-x64': {'child_sdk_c': identity(lane)}}})
        report = self.root / 'matrix.json'
        args = SimpleNamespace(selection=selection, report=report, path_map=[], endurance_driver=None)
        with patch('m3_child_sdk_c.verify_build', return_value=({'ci': None}, {'qaplet-process-host': self.image, 'qaplet-execfile-held-win32': self.held}, self.child)):
            self.assertEqual(evaluate(args), 1)
        matrix = json.loads(report.read_bytes())
        self.assertEqual(matrix['status'], 'incomplete')
        return next(row for row in matrix['native'] if row['target'] == 'win-x64')

    def assert_refuses(self, case):
        result = self.replay()['cases']
        self.assertEqual(set(result['pass']), set((*WINDOWS_CASES, HELD)) - {case})
        self.assertEqual(set(result['nonpassing']), {case})

    def test_exact_released_spawn_retirement_scores_the_formal_slot(self):
        case_id = '36-sdk-retirement'
        self.lane['cases'] = {case_id: self.lane['cases'][case_id]}
        result = self.replay()['cases']
        self.assertEqual(result['pass'], [case_id])
        self.assertIn(HELD, result['not_run'])


    def test_windows_held_scores_through_its_controlled_executor_route(self):
        result = self.replay()
        self.assertEqual(set(result['cases']['pass']), set((*WINDOWS_CASES, HELD)))
        self.assertEqual(result['child_sdk_c']['controlled'][HELD]['kind'], 'controlled-held-executor')
        self.assertIn('37-execfile-timeout', result['cases']['not_run'])

    def test_old_windows_lane_without_held_capture_remains_unmeasured(self):
        del self.lane['cases'][HELD]
        result = self.replay()['cases']
        self.assertEqual(set(result['pass']), WINDOWS_CASES.keys())
        self.assertIn(HELD, result['not_run'])

    def test_windows_cannot_claim_another_successful_route_as_held(self):
        self.lane['cases'][HELD] = self.lane['cases']['37-execfile-sdk-limits']
        self.assert_refuses(HELD)

    def test_rehashed_windows_held_capture_with_early_release_is_rejected(self):
        command = self.lane['cases'][HELD]['command']
        stdout = Path(command['stdout_log'])
        stdout.write_bytes(stdout.read_bytes().replace(b'retained=1', b'retained=0', 1))
        command['logs']['stdout'] = identity(stdout)
        self.assert_refuses(HELD)

    def test_windows_quiesce_rejects_a_finite_wait_that_returned_immediately(self):
        command = self.lane['cases'][HELD]['command']
        stdout = Path(command['stdout_log'])
        changed = stdout.read_bytes().replace(b'104.500', b'0.005')
        stdout.write_bytes(changed)
        command['logs']['stdout'] = identity(stdout)
        command['capture']['observed_temporary_bytes']['stdout'] = len(changed)
        result = self.replay()['cases']
        self.assertEqual(set(result['pass']), WINDOWS_CASES.keys())
        self.assertIn('elapsed quiesce waits', result['nonpassing'][HELD]['reason'])

    def test_another_successful_route_cannot_score_retirement(self):
        case = '37-execfile-sdk-retirement'
        self.lane['cases'][case] = copy.deepcopy(self.lane['cases']['36-sdk-retirement'])
        self.assert_refuses(case)

    def test_same_size_changed_assertion_output_is_rejected(self):
        case = '37-execfile-sdk-limits'
        command = self.lane['cases'][case]['command']
        stdout = Path(command['stdout_log'])
        stdout.write_bytes(stdout.read_bytes().replace(b'atomic', b'forged', 1))
        command['logs']['stdout'] = identity(stdout)
        self.assert_refuses(case)

    def test_unsupplied_child_bytes_are_rejected(self):
        case = '37-execfile-sdk-retirement'
        replacement = self.root / self.child.name
        replacement.write_bytes(self.child.read_bytes())
        self.lane['cases'][case]['child'] = identity(replacement)
        self.assert_refuses(case)

    def test_supervisor_retention_blocks_the_case(self):
        case = '36-sdk-retirement'
        self.lane['cases'][case]['command']['supervisor_cleanup']['retained_processes_before_cleanup'] = 1
        self.assert_refuses(case)

    def test_capture_link_outside_evidence_is_rejected(self):
        case = '36-sdk-retirement'
        os.link(self.lane['cases'][case]['command']['stderr_log'], self.root / 'alias.log')
        self.assert_refuses(case)

    def test_leftover_child_fixture_files_are_rejected(self):
        case = '36-sdk-retirement'
        here = Path(self.lane['cases'][case]['command']['cwd'])
        (here / 'abandoned-child').touch()
        self.assert_refuses(case)


    def test_lane_alias_is_rejected_before_reading_the_claims(self):
        result = self.replay(link_lane=True)
        self.assertIn('lane receipt aliases', result['child_sdk_c']['error'])
        self.assertFalse(result['cases']['pass'])
