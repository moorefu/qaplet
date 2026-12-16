# SPDX-License-Identifier: MIT
"""Verify standard-stream cases through the formal native matrix reader."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from input_lock import InputLock

from m3_native_matrix import evaluate
from workflow_support import identity, write_json


ROUTES = {
    'file-and-ignore': ('qaplet-node-stdio', (),
        ('ignore', 'attach', 'exit', 'input'), b'\x00\xc3\xa9\xffA\x00\xe4\xb8\xad\n',
        b'A\x00\xc3\xa9\xff\nB\nborrowed handle intact\n'),
    'borrowed-pipe': ('qaplet-node-stdio', ('--borrowed-pipe',), ('attach',), b'',
        b'borrowed stdout pipe bytes, Host reuse and flags verified; wrong-direction refused\n'),
    'held-close': ('qaplet-node-stdio-held', ('close',), ('held',), b'', b'held native output\n'),
    'held-stop': ('qaplet-node-stdio-held', ('stop',), ('held',), b'', b'held native output\n'),
}
CASES = {
    '30-sdk-stdio': ('file-and-ignore', 'borrowed-pipe'),
    '30-controlled-held-close': ('held-close',),
    '30-controlled-held-stop': ('held-stop',),
}


class StdioReplayContract(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        supply = self.root / 'supply'
        build = supply / 'stdio-c/build.json'
        write_json(build, {})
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
        self.output = self.root / 'native'
        self.lane = dict(lineage, schema='qaplet-m3-ci-lane.v1', scope='stdio-c', target='win-x64',
                         formal_m3=False, build=identity(build), lineage=identity(self.handoff), ci=None,
                         evidence_directory=str(self.output), workspace=str(self.root),
                         commands=[], host_logs={}, cases={},
                         host=dict(os='Windows', cpu='x86_64', execution_arch='x86_64', execution_mode='native',
                                   kernel='10', page_size=4096),
                         loader={'status': 'not_applicable', 'route': 'Windows PE CreateProcess'})
        self.artifacts, self.fixtures, self.rows = {}, {}, {}
        for name, (host, options, files, stdin, stdout) in ROUTES.items():
            artifact = build.parent / 'artifacts' / (host + '.com')
            artifact.parent.mkdir(exist_ok=True)
            artifact.write_bytes(host.encode())
            self.artifacts[host] = artifact
            fixtures = []
            for filename in files:
                member = f'sdk/node-stdio/{filename}.mjs'
                fixture = build.parent / 'inputs' / member
                fixture.parent.mkdir(parents=True, exist_ok=True)
                fixture.write_bytes(member.encode())
                self.fixtures[member] = fixture
                fixtures.append(identity(fixture))
            here = self.output / 'cases' / name
            here.mkdir(parents=True)
            (here / 'case-cwd.txt').touch()
            capture = here.with_name(name + '-capture')
            capture.mkdir()
            raw = {}
            for stream, filename, data in (('stdin', 'stdin.bin', stdin), ('stdout', 'stdout.log', stdout),
                                           ('stderr', 'stderr.log', b'')):
                path = capture / filename
                path.write_bytes(data)
                raw[stream] = identity(path)
            command = dict(argv=[str(artifact), *options, *(ref['path'] for ref in fixtures)], cwd=str(here),
                           stdio={'stdin': 'regular file' if stdin else 'empty regular file',
                                  'stdout': 'regular file', 'stderr': 'regular file'},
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
            self.rows[name] = dict(artifact=identity(artifact), fixtures=fixtures, command=command)
        self.lane['cases'] = {name: {route: self.rows[route] for route in routes} for name, routes in CASES.items()}

    def replay(self):
        lane = self.output / 'lane.json'
        selection = self.root / 'selection.json'
        write_json(lane, self.lane)
        write_json(selection, {'schema': 'qaplet-m3-native-selection.v1', 'handoff': identity(self.handoff),
                               'native': {'win-x64': {'stdio_c': identity(lane)}}})
        report = self.root / 'matrix.json'
        args = SimpleNamespace(selection=selection, report=report, path_map=[], endurance_driver=None)
        with patch('m3_stdio_c.verify_build', return_value=({'ci': None}, self.artifacts, self.fixtures)):
            self.assertEqual(evaluate(args), 1)
        matrix = json.loads(report.read_bytes())
        self.assertEqual(matrix['status'], 'incomplete')
        return next(row for row in matrix['native'] if row['target'] == 'win-x64')['cases']

    def assert_refuses(self, case):
        result = self.replay()
        self.assertEqual(set(result['pass']), CASES.keys() - {case})
        self.assertEqual(set(result['nonpassing']), {case})

    def test_exact_routes_score_only_the_three_stdio_slots(self):
        result = self.replay()
        self.assertEqual(set(result['pass']), CASES.keys())
        self.assertTrue({'30-redirected-stdio', '30-pipe-tail', '30-broken-output-pipe',
                         '30-pipe-input'} <= set(result['not_run']))

    def test_missing_borrowed_pipe_blocks_ordinary_case(self):
        del self.lane['cases']['30-sdk-stdio']['borrowed-pipe']
        self.assert_refuses('30-sdk-stdio')

    def test_stop_cannot_reuse_a_close_observation(self):
        self.lane['cases']['30-controlled-held-stop']['held-stop'] = copy.deepcopy(self.rows['held-close'])
        self.assert_refuses('30-controlled-held-stop')

    def test_generic_success_marker_cannot_replace_exact_held_write(self):
        command = self.rows['held-stop']['command']
        stdout = Path(command['stdout_log'])
        data = b'fixture passed\n'
        stdout.write_bytes(data)
        command['logs']['stdout'] = identity(stdout)
        command['capture']['observed_temporary_bytes']['stdout'] = len(data)
        self.assert_refuses('30-controlled-held-stop')

    def test_binary_cleanup_fields_are_not_integer_evidence(self):
        self.rows['held-close']['command']['supervisor_cleanup']['active_processes'] = False
        self.assert_refuses('30-controlled-held-close')

    def test_capture_with_external_hard_link_is_rejected(self):
        stderr = Path(self.rows['held-stop']['command']['stderr_log'])
        os.link(stderr, self.root / 'elsewhere.log')
        self.assert_refuses('30-controlled-held-stop')

    def test_incomplete_regular_file_capture_counters_are_rejected(self):
        self.rows['file-and-ignore']['command']['capture']['observed_temporary_bytes']['stdout'] += 1
        self.assert_refuses('30-sdk-stdio')
