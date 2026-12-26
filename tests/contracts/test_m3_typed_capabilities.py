# SPDX-License-Identifier: MIT
from copy import deepcopy
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import m3_typed_capabilities as typed
from m3_native_matrix import TARGETS, catalog


class TypedCapabilities(unittest.TestCase):
    def test_invalid_compiler_never_enters_cache_or_triggers_silent_repair(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cache = root / 'cache'
            target = cache / typed.ARCHIVE

            def transfer(url, staged, limit, **options):
                self.assertEqual((url, limit), (typed.SOURCE, typed.PIN['size_bytes']))
                staged.write_bytes(b'invalid tarball')

            with patch('workflow_support.download_archive', side_effect=transfer) as calls:
                for phase in ('cold', 'corrupt'):
                    output = root / phase
                    if phase == 'corrupt':
                        target.write_bytes(b'bad cache')
                    self.assertEqual(typed.acquire(SimpleNamespace(cache=cache, output=output, fetch=True)), 1)
                    self.assertIn('SHA-256', json.loads((output / 'acquisition.json').read_bytes())['reason'])
                    self.assertEqual(target.exists(), phase == 'corrupt')
                self.assertEqual(calls.call_count, 1)
                self.assertEqual(target.read_bytes(), b'bad cache')

    def test_all_native_targets_join_the_independent_workflow_inputs(self):
        route = catalog()['cases'][typed.CASE]
        self.assertEqual(route['applicable'], list(TARGETS))
        self.assertEqual(route['native_route']['projection'],
                         {'lane': 'builtin_capabilities', 'contracts': ['04-discovery', '04-sdk-copy']})
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        acquisition = {step.get('id'): step for step in jobs['oracle-inputs']['steps']}
        self.assertIn('--fetch', acquisition['fetch-typescript']['run'])
        self.assertIn(typed.ARCHIVE, acquisition['upload-typescript']['with']['path'])
        native = next(step for step in jobs['native']['steps'] if '--lane typed-capabilities' in step.get('run', ''))
        for dependency in ('download-supply', 'download-oracle', 'download-typescript'):
            self.assertIn(f"steps.{dependency}.outcome == 'success'", native['if'])
        self.assertIn('--typescript-receipt', native['run'])
        self.assertIn('--typescript-archive', native['run'])

    def test_configs_preserve_consumer_references_and_both_strict_modes(self):
        declarations = sorted(path.relative_to(ROOT).as_posix() for path in (ROOT / 'types').glob('*.d.ts'))
        self.assertEqual(len(declarations), 21)
        for name, check in typed.CHECKS.items():
            if check is None:
                continue
            fixture, skip = check
            with self.subTest(name=name):
                config = json.loads(typed.project(*check, declarations))
                self.assertEqual(config['compilerOptions']['skipLibCheck'], skip)
                self.assertTrue(config['compilerOptions']['strict'])
                self.assertTrue(config['compilerOptions']['noEmit'])
                self.assertEqual(config['compilerOptions']['types'], [])
                self.assertEqual(config['files'], ['../../inputs/' + path for path in (fixture, *declarations)])
                for ref in re.findall(r'reference path="([^"]+)"', (ROOT / fixture).read_text(encoding='utf-8')):
                    resolved = posixpath.normpath(str(PurePosixPath(fixture).parent / ref))
                    self.assertIn(resolved, declarations)

    def test_scoring_requires_raw_compiler_and_both_projection_contracts(self):
        ci = {'run_id': '1', 'run_attempt': '2'}
        passing = dict(cases={'not_run': [typed.CASE], 'pass': [], 'nonpassing': {}},
                       typed_capabilities={'compiler': {'status': 'pass', 'ci': ci}},
                       builtin_capabilities={'ci': ci, 'contracts': {'04-discovery': {'status': 'pass'},
                                                                     '04-sdk-copy': {'status': 'pass'}}})
        row = deepcopy(passing)
        typed.score(row)
        self.assertEqual(row['cases']['pass'], [typed.CASE])
        for missing in ('typed_capabilities', 'builtin_capabilities'):
            row = deepcopy(passing)
            row.pop(missing)
            typed.score(row)
            self.assertEqual(row['cases']['not_run'], [typed.CASE])
        row = deepcopy(passing)
        row['typed_capabilities'] = {'error': 'Missing raw compiler output'}
        typed.score(row)
        self.assertIn(typed.CASE, row['cases']['nonpassing'])
        row = deepcopy(passing)
        row['builtin_capabilities']['ci'] = {**ci, 'run_attempt': '1'}
        typed.score(row)
        self.assertIn(typed.CASE, row['cases']['nonpassing'])

    def test_failed_projection_is_nonpassing_even_when_compiler_evidence_is_missing(self):
        for compiler in ({}, {'compiler': {'status': 'pass', 'ci': None}}):
            with self.subTest(compiler=compiler):
                failed = {'status': 'fail', 'reason': 'Observed copy differs', 'observations': {'copied': False}}
                row = dict(cases={'not_run': [typed.CASE], 'pass': [], 'nonpassing': {}},
                           typed_capabilities=compiler,
                           builtin_capabilities={'ci': None, 'contracts': {'04-discovery': {'status': 'pass'},
                                                                          '04-sdk-copy': failed}})
                typed.score(row)
                self.assertEqual(row['cases']['not_run'], [])
                self.assertEqual(row['cases']['pass'], [])
                self.assertEqual(row['cases']['nonpassing'][typed.CASE]['04-sdk-copy'], failed)
