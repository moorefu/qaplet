# SPDX-License-Identifier: MIT
"""Exercise the native aggregate Buffer C route without adding Oracle parity."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from m3_native_matrix import CI_SUPPLY, Originals, TARGETS, catalog, replay_public_cases
from workflow_support import identity, write_json


CASE_IDS = {'09-buffer-public-c', '10-numeric-public-c'}
FIXTURE_NAMES = ('backing.mjs', 'stop.mjs', 'heap.mjs', 'metadata-budget.mjs',
                 'stop-coercion.mjs', 'numeric-stop-coercion.mjs')
SUCCESS = (b'Buffer public C: physical backing, aliases, transfer, resize, shared growth, '
           b'reusable precheck, permanent heap failure, stop and CLOSED retirement: pass\n')


class BufferCWorkflow(unittest.TestCase):
    def test_one_ubuntu_build_supplies_all_five_native_jobs(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply, native = jobs['supply'], jobs['native']
        self.assertEqual(supply['runs-on'], 'ubuntu-24.04')
        steps = supply['steps']
        build, = (step for step in steps if ' build-buffer-c ' in step.get('run', ''))
        seal = next(step for step in steps if step.get('id') == 'seal')
        upload = next(step for step in steps if step.get('id') == 'upload-supply')
        self.assertLess(steps.index(seal), steps.index(build))
        self.assertLess(steps.index(build), steps.index(upload))
        self.assertEqual(build['if'], "${{ !cancelled() && steps.seal.outcome == 'success' && (needs.m3-plan.outputs.m3_mode != 'targeted' || contains(needs.m3-plan.outputs.m3_groups, 'buffer-stream')) }}")
        self.assertEqual({row['target'] for row in native['strategy']['matrix']['include']}, set(TARGETS))
        run, = (step for step in native['steps'] if ' --lane buffer-c ' in step.get('run', ''))
        self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")

    def test_only_the_two_sealed_c_cases_are_selected(self):
        inventory = catalog()['cases']
        self.assertEqual({name for name, row in inventory.items()
                          if row.get('source') == 'tests/native/sdk_node_buffer.c'
                          and name.startswith(('09-', '10-'))}, CASE_IDS)
        for name in CASE_IDS:
            self.assertEqual(set(inventory[name]['applicable']), set(TARGETS))
            self.assertIsNone(inventory[name]['route'])
        self.assertIsNone(inventory['10-numeric-nan-profile']['route'])


class BufferCReplay(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        supply = self.root / 'supply'
        build = supply / 'buffer-c'
        self.artifact = build / 'artifacts/qaplet-node-buffer.com'
        self.artifact.parent.mkdir(parents=True)
        self.artifact.write_bytes(b'audited Ubuntu portable host')
        self.fixtures = {}
        for name in FIXTURE_NAMES:
            member = 'sdk/node-buffer/' + name
            fixture = build / 'inputs' / member
            fixture.parent.mkdir(parents=True, exist_ok=True)
            fixture.write_text(name, encoding='utf-8')
            self.fixtures[member] = fixture
        build_receipt = build / 'build.json'
        write_json(build_receipt, {})
        self.handoff = {'schema': CI_SUPPLY, 'source': 'source', 'recipe': 'recipe', 'sdk': 'sdk'}
        supply_receipt = supply / 'lineage.json'
        write_json(supply_receipt, self.handoff)
        self.handoff_ref = identity(supply_receipt)
        self.output = self.root / 'native'
        case = self.output / 'cases/backing'
        case.mkdir(parents=True)
        raw = {}
        for stream, name, content in (('stdin', 'stdin.bin', b''), ('stderr', 'stderr.log', b''),
                                      ('stdout', 'stdout.log', SUCCESS)):
            capture = case / name
            capture.write_bytes(content)
            raw[stream] = identity(capture)
        fixture = self.fixtures['sdk/node-buffer/backing.mjs']
        self.command = dict(argv=[str(self.artifact), str(fixture)], cwd=str(case), exit_code=0,
                            timed_out=False, timeout_seconds=30, stdio='actual regular files',
                            started_at='2026-01-01T00:00:00+00:00', finished_at='2026-01-01T00:00:01+00:00',
                            stdin=raw['stdin'], stdout_log=raw['stdout']['path'], stderr_log=raw['stderr']['path'])
        self.execution = dict(kind='ordinary', artifact=identity(self.artifact), fixture=identity(fixture),
                              command=self.command, raw=raw)
        self.lane = dict(self.handoff, schema='qaplet-m3-ci-lane.v1', scope='buffer-c', target='win-x64',
                         formal_m3=False, build=identity(build_receipt), lineage=self.handoff_ref, ci=None,
                         status='pass', evidence_directory=str(self.output), workspace=str(self.root),
                         commands=[], host_logs={}, host=dict(os='Windows', cpu='x86_64', execution_arch='x86_64',
                         execution_mode='native', kernel='10', page_size=4096),
                         loader={'status': 'not_applicable', 'route': 'Windows PE CreateProcess'},
                         cases={'backing': self.execution})

    def replay(self):
        report_path = self.output / 'lane.json'
        write_json(report_path, self.lane)
        required = {'not_run': sorted(CASE_IDS | {'10-numeric-nan-profile'}), 'pass': [], 'nonpassing': {}}
        row = {'cases': required}
        build = ({'ci': None}, {self.artifact.stem: self.artifact}, self.fixtures)
        with patch('m3_buffer_c.verify_build', return_value=build):
            replay_public_cases(Originals([]), {'buffer_c': identity(report_path)}, 'win-x64',
                                self.handoff_ref, self.handoff, row)
        return row

    def test_same_execution_binds_both_c_claims(self):
        row = self.replay()
        self.assertEqual(set(row['cases']['pass']), CASE_IDS)
        self.assertEqual(row['cases']['not_run'], ['10-numeric-nan-profile'])
        self.assertEqual(row['cases']['nonpassing'], {})
        ordinary = row['buffer_c']['ordinary']
        self.assertEqual(ordinary['09-buffer-public-c']['raw'], ordinary['10-numeric-public-c']['raw'])

    def test_rehashed_partial_output_cannot_complete_either_claim(self):
        output = Path(self.command['stdout_log'])
        output.write_bytes(b'CLOSED retirement: pass\n')
        self.execution['raw']['stdout'] = identity(output)
        row = self.replay()
        self.assertEqual(set(row['cases']['nonpassing']), CASE_IDS)
        self.assertEqual(row['cases']['pass'], [])

    def test_wrong_original_is_refused_before_opening_it(self):
        alternate = self.root / 'elsewhere.log'
        alternate.write_bytes(SUCCESS)
        self.command['stdout_log'] = str(alternate)
        self.execution['raw']['stdout'] = identity(alternate)
        originals = {Path(ref['path']) for ref in self.execution['raw'].values()}
        original_open = Path.open

        def prevent_redirected_read(path, *args, **kwargs):
            self.assertNotIn(path, originals, 'The reader opened a raw stream before all paths were bound')
            return original_open(path, *args, **kwargs)

        with patch.object(Path, 'open', prevent_redirected_read):
            row = self.replay()
        self.assertEqual(set(row['cases']['nonpassing']), CASE_IDS)
        self.assertEqual(row['cases']['pass'], [])

    def test_missing_sealed_numeric_companion_refuses_both_claims(self):
        self.fixtures.pop('sdk/node-buffer/numeric-stop-coercion.mjs')
        row = self.replay()
        self.assertEqual(set(row['cases']['nonpassing']), CASE_IDS)
        self.assertEqual(row['cases']['pass'], [])
