# SPDX-License-Identifier: MIT
"""Check controlled process diagnostics through archived native lane replay."""
import json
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


class WarningOracleSetup(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.target = 'darwin-x64'
        self.oracle_host = darwin_intel_oracle_host()
        self.lane_host = dict(self.oracle_host, translation={
            key: {'exit_code': 1, 'stdout': '', 'stderr': f"sysctl: unknown oid '{key}'\n"}
            for key in self.oracle_host['translation']
        })
        self.lock = diagnostics.read_json(diagnostics.node_oracle.LOCK)
        self.archive = self.root / self.lock['targets'][self.target]['archive']
        self.archive.write_bytes(b'controlled archive')
        self.receipt = self.root / 'acquisition.json'
        self.receipt.write_text(json.dumps({
            'checksums': {'path': str(self.root / 'SHASUMS256.txt')},
            'signature': {'keyring': {'path': str(self.root / 'keyring.gpg')}},
        }), encoding='utf-8')
        self.runtime = self.root / 'profile.json'
        self.runtime.write_text(json.dumps({
            'version': self.lock['version'], 'moduleSync': True, 'condition': 'module-sync',
            'platform': 'darwin', 'arch': 'x64',
        }), encoding='utf-8')

    def test_native_intel_warning_configures_oracle_with_in_process_host_evidence(self):
        evidence = {}
        archive = identity(self.archive)
        with (patch('m3_native_matrix.verify_signed_acquisition', return_value=archive),
              patch('node_oracle.measured_host', return_value=self.oracle_host),
              patch('node_oracle.oracle_binary', return_value=(self.archive, archive, archive)),
              patch('node_oracle.supervised', return_value={
                  'exit_code': 0, 'supervisor_reason': None, 'logs': {'stderr': {'size_bytes': 0}},
                  'stdout_log': str(self.runtime),
              })):
            executable = diagnostics.setup_oracle(
                self.root, self.receipt, self.root / 'profile',
                {'target': self.target, 'host': self.lane_host}, Originals([]), {}, evidence)
        self.assertEqual(executable, self.archive)
        self.assertEqual(evidence['host'], self.oracle_host)


def darwin_intel_oracle_host():
    return {'os': 'Darwin', 'cpu': 'x86_64', 'execution_arch': 'x86_64', 'execution_mode': 'native',
            'kernel': '24.6.0', 'page_size': 4096, 'translation': {
                'sysctl.proc_translated': {'errno': 2, 'size_bytes': None, 'value': None},
                'hw.optional.arm64': {'errno': 2, 'size_bytes': None, 'value': None},
            }}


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
            return diagnostics.replay(Originals(mappings), self.lane, self.ref, self.handoff, self.lane['target'])

    def test_darwin_warning_replay_binds_native_oracle_host_to_the_selected_lane(self):
        host = darwin_intel_oracle_host()
        warning = {
            'kind': 'declared-node-difference', 'definition': diagnostics.definition(), 'oracle': {'host': host},
        }
        self.lane.update(target='darwin-x64', host=darwin_intel_oracle_host(), cases={diagnostics.WARNING: warning})
        (self.output / 'cases' / diagnostics.WARNING).mkdir()
        # Isolate the host gate from the independently checked signed inputs and raw warning captures.
        with (patch.object(diagnostics, 'preflight_warning', return_value={}),
              patch.object(diagnostics, 'verify_warning')):
            self.assertEqual(self.replay()['contracts'][diagnostics.WARNING]['status'], 'pass')
            translated = dict(host, translation={
                **host['translation'], 'sysctl.proc_translated': {'errno': 0, 'size_bytes': 4, 'value': 1},
            })
            for candidate, reason in (
                    (translated, 'native Apple CPU and translation readback required'),
                    (dict(host, kernel='24.5.0'), 'host differs from the selected process diagnostic lane'),
                    (dict(host, page_size=16384), 'host differs from the selected process diagnostic lane'),
                    (None, 'Missing in-process Darwin warning Oracle host evidence')):
                with self.subTest(host=candidate):
                    warning['oracle']['host'] = candidate
                    outcome = self.replay()['contracts'][diagnostics.WARNING]
                    self.assertEqual(outcome['status'], 'fail')
                    self.assertIn(reason, outcome['reason'])

    def test_unexecuted_darwin_warning_replays_the_original_setup_failure(self):
        failure = 'darwin-x64: native Apple CPU and translation readback required'
        self.lane.update(target='darwin-x64', host=darwin_intel_oracle_host(),
                         cases={diagnostics.WARNING: {'oracle': {}, 'execution_error': failure}})
        outcome = self.replay()['contracts'][diagnostics.WARNING]
        self.assertEqual((outcome['status'], outcome['reason']), ('fail', failure))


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
