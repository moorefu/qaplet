# SPDX-License-Identifier: MIT
"""Check controlled process diagnostics through archived native lane replay."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import m3_process_diagnostics as diagnostics
from m3_native_matrix import Originals, catalog
from workflow_support import identity


class ProcessDiagnosticsReplay(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.output = self.root / 'native'
        self.output.mkdir()
        self.build = self.root / 'supply' / diagnostics.SCOPE
        self.build.mkdir(parents=True)
        self.artifacts, self.fixtures = {}, {}
        for name in diagnostics.SPEC.hosts:
            path = self.build / 'artifacts' / (name + '.com')
            path.parent.mkdir(exist_ok=True)
            path.write_text(name, encoding='utf-8')
            self.artifacts[name] = path
        for name in diagnostics.SPEC.fixture_files:
            member = f'{diagnostics.SPEC.fixtures}/{name}'
            path = self.build / 'inputs' / member
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name, encoding='utf-8')
            self.fixtures[member] = path
        self.handoff = {'source': 'source', 'recipe': 'recipe', 'sdk': 'sdk'}
        self.ref = {'sha256': 'a' * 64, 'size_bytes': 1}
        self.lane = dict(self.handoff, schema='qaplet-m3-ci-lane.v1', scope=diagnostics.SCOPE,
                         formal_m3=False, target='win-x64', ci=None, build={}, lineage=self.ref,
                         evidence_directory=str(self.output), cases={})
        for name in (diagnostics.NOTIFY, diagnostics.NATIVE_STATUS, diagnostics.NATIVE_MEMORY):
            case = diagnostics.CONTROLLED[name]
            here = self.output / 'cases' / name
            here.mkdir(parents=True)
            files = {}
            for fixture in (case.fixture, *case.companions):
                path = here / fixture
                path.write_bytes(self.fixtures[f'{diagnostics.SPEC.fixtures}/{fixture}'].read_bytes())
                files[fixture] = identity(path)
            artifact = identity(self.artifacts[case.host])
            argv = case.argv([], artifact['path'], files[case.fixture]['path'])
            self.lane['cases'][name] = dict(kind=case.kind, artifact=artifact, fixtures=files,
                                            command=self.capture(argv, here, case.stdout, b''))

    def capture(self, argv, here, output, stderr):
        capture = here.with_name(here.name + '-capture')
        capture.mkdir()
        refs = {}
        for stream, filename, data in (('stdin', 'stdin.bin', b''), ('stdout', 'stdout.log', output),
                                       ('stderr', 'stderr.log', stderr)):
            path = capture / filename
            path.write_bytes(data)
            refs[stream] = identity(path)
        return dict(argv=argv, cwd=str(here), pid=10, exit_code=0, timed_out=False, supervisor_reason=None,
                    timeout_seconds=30, max_output_bytes=65536, stdin=refs['stdin'],
                    stdout_log=refs['stdout']['path'], stderr_log=refs['stderr']['path'],
                    logs={stream: refs[stream] for stream in ('stdout', 'stderr')},
                    started_at='2026-01-01T00:00:00+00:00', finished_at='2026-01-01T00:00:01+00:00',
                    capture=dict(retained_budget_bytes=65536, truncated=False, observed_overshoot_bytes=0,
                                 observed_temporary_bytes={'stdout': len(output), 'stderr': len(stderr)}),
                    stdio={'stdin': 'empty regular file', 'stdout': 'regular file', 'stderr': 'regular file'},
                    parent_fstat_regular=[True, True, True],
                    supervisor_cleanup=dict(scope='owned non-breakaway Job', leader_pid=10, complete=True,
                                            retained_processes_before_cleanup=0, terminate_owned_job=True,
                                            created_suspended=True, assigned_before_resume=True,
                                            live_job_members_before_cleanup=[], active_processes=0))

    def replay(self, mappings=()):
        with (patch.object(diagnostics, 'verify_build', return_value=({'ci': None}, self.artifacts, self.fixtures)),
              patch.object(diagnostics, 'native_launcher', return_value=(
                  diagnostics.record_path(self.output), diagnostics.record_path(self.build), []))):
            return diagnostics.replay(Originals(mappings), self.lane, self.ref, self.handoff, 'win-x64')

    def test_controlled_modes_replay_from_a_file_only_archive(self):
        archive = self.root / 'originals.zip'
        extracted = self.root / 'extracted'
        with ZipFile(archive, 'w') as package:
            for path in self.output.rglob('*'):
                if path.is_file():
                    package.write(path, path.relative_to(self.output))
        with ZipFile(archive) as package:
            package.extractall(extracted)
        outcomes = self.replay([f'{self.output}={extracted}'])
        self.assertEqual({name for name, row in outcomes['contracts'].items() if row['status'] == 'pass'},
                         {diagnostics.NOTIFY, diagnostics.NATIVE_STATUS, diagnostics.NATIVE_MEMORY})
        self.assertEqual(outcomes['contracts'][diagnostics.WARNING]['status'], 'not_run')
        self.assertEqual(outcomes['contracts'][diagnostics.NATIVE_MEMORY]['native_status'], -1073741801)
        self.assertEqual(catalog()['cases'][diagnostics.NATIVE_MEMORY]['applicable'], ['win-x64'])

    def test_deleted_sibling_receipt_cannot_lend_its_live_capture(self):
        owner = diagnostics.NATIVE_STATUS
        borrower = diagnostics.NATIVE_MEMORY
        original = Path(self.lane['cases'][owner]['command']['stdout_log'])
        duplicate = Path(self.lane['cases'][borrower]['command']['stdout_log'])
        del self.lane['cases'][owner]
        duplicate.unlink()
        os.link(original, duplicate)
        cases = self.replay()['contracts']
        self.assertEqual((cases[owner]['status'], cases[borrower]['status'], cases[diagnostics.NOTIFY]['status']),
                         ('not_run', 'fail', 'pass'))

    def test_hardlink_with_unexpected_peer_name_is_rejected_before_hashing(self):
        name = diagnostics.NATIVE_MEMORY
        capture = Path(self.lane['cases'][name]['command']['stdout_log'])
        os.link(capture, capture.parent / 'unlisted.log')
        original_file = Originals.file

        def fail_if_hashed(originals, record):
            if record['path'] == str(capture):
                self.fail('Multiply linked raw evidence was hashed')
            return original_file(originals, record)

        with patch.object(Originals, 'file', fail_if_hashed):
            cases = self.replay()['contracts']
        self.assertEqual(cases[name]['status'], 'fail')
        self.assertEqual(cases[diagnostics.NATIVE_STATUS]['status'], 'pass')

    def test_bad_capture_length_is_rejected_before_hashing(self):
        row = self.lane['cases'][diagnostics.NATIVE_MEMORY]
        original_file = Originals.file

        def fail_if_hashed(originals, record):
            if record['path'] == row['command']['stdout_log']:
                self.fail('Oversized raw evidence was hashed')
            return original_file(originals, record)

        Path(row['command']['stdout_log']).write_bytes(b'x' * 65537)
        with patch.object(Originals, 'file', fail_if_hashed):
            cases = self.replay()['contracts']
        self.assertEqual(cases[diagnostics.NATIVE_MEMORY]['status'], 'fail')
        self.assertEqual(cases[diagnostics.NATIVE_STATUS]['status'], 'pass')

    def test_redirected_sibling_cannot_lend_its_live_capture(self):
        owner = diagnostics.NATIVE_STATUS
        borrower = diagnostics.NATIVE_MEMORY
        original = Path(self.lane['cases'][owner]['command']['stdout_log'])
        duplicate = Path(self.lane['cases'][borrower]['command']['stdout_log'])
        redirect = self.root / 'redirect'
        redirect.mkdir()
        duplicate.unlink()
        os.link(original, duplicate)
        cases = self.replay([f'{original.parent}={redirect}'])['contracts']
        self.assertEqual((cases[owner]['status'], cases[borrower]['status'], cases[diagnostics.NOTIFY]['status']),
                         ('fail', 'fail', 'pass'))

    def test_contradictory_capture_counters_are_rejected_before_hashing(self):
        row = self.lane['cases'][diagnostics.NATIVE_MEMORY]
        row['command']['capture']['observed_temporary_bytes']['stdout'] = 0
        original_file = Originals.file

        def fail_if_hashed(originals, record):
            if record['path'] == row['command']['stdout_log']:
                self.fail('Raw bytes were hashed despite contradictory capture counters')
            return original_file(originals, record)

        with patch.object(Originals, 'file', fail_if_hashed):
            cases = self.replay()['contracts']
        self.assertEqual(cases[diagnostics.NATIVE_MEMORY]['status'], 'fail')
        self.assertEqual(cases[diagnostics.NATIVE_STATUS]['status'], 'pass')

    def test_fixed_warning_observation_requires_observer_before_default_printer(self):
        fixture = r'C:\works\parent (test)\fixture.mjs'
        good = (b'Error: unsafe diagnostic getter after observer 1\n'
                b'    at Object.get (file:///C:/works/parent%20(test)/fixture.mjs:3:47)\n'
                b'    at process.onWarning (node:internal/process/warning:98:15)\n'
                b'    at process.emit (node:events:526:24)\n'
                b'    at file:///C:/works/parent%20(test)/fixture.mjs:7:9\n\nNode.js v24.21.0\n')
        diagnostics.verify_oracle_warning(good, 'v24.21.0', fixture, 'win-x64')
        for changed in (good.replace(b'observer 1', b'observer 0'),
                        good.replace(b'process.onWarning', b'listener'),
                        good.replace(b'fixture.mjs:3:47', b'unrelated.mjs:3:47'),
                        good.replace(b'fixture.mjs:7:9', b'unrelated.mjs:7:9')):
            with self.subTest(stderr=changed), self.assertRaises(ValueError):
                diagnostics.verify_oracle_warning(changed, 'v24.21.0', fixture, 'win-x64')


if __name__ == '__main__':
    unittest.main()
