# SPDX-License-Identifier: MIT
"""Verify native matrix credit for the ordinary public C filesystem cases."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from m3_native_matrix import CI_SUPPLY, Originals, TARGETS, catalog, mutation_zip_bytes, replay_public_cases
from workflow_support import identity, write_json


class FilesCReplay(unittest.TestCase):
    def test_native_matrix_replays_independent_ordinary_filesystem_cases(self):
        import m3_files_c

        names = {'28-directory-c-limits', '28-metadata-work-c', '28-traversal-limits-c'}
        self.assertEqual(set(m3_files_c.CASES), names)
        inventory = catalog()['cases']
        for name in names:
            self.assertEqual(inventory[name]['source'], 'tests/native/sdk_node_files.c')
            self.assertEqual(set(inventory[name]['applicable']), set(TARGETS))

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            supply = root / 'supply'
            build = supply / 'files-c'
            artifact = build / 'artifacts/qaplet-node-files.com'
            artifact.parent.mkdir(parents=True)
            artifact.write_bytes(b'audited public consumer')
            handoff_file = supply / 'lineage.json'
            handoff_file.touch()
            handoff_ref = identity(handoff_file)
            handoff = {'schema': CI_SUPPLY, 'source': 'source', 'recipe': 'recipe', 'sdk': 'sdk'}

            output = root / 'files-native'
            fixtures = {}

            def case(mode, files, directories=()):
                fixture_name = f'sdk/node-fs/host-{mode}.mjs'
                fixture = build / 'inputs' / fixture_name
                fixture.parent.mkdir(parents=True, exist_ok=True)
                fixture.write_bytes(b'sealed script')
                fixtures[fixture_name] = fixture
                here = output / 'cases' / mode
                here.mkdir(parents=True)
                for name in directories:
                    (here / name).mkdir(parents=True, exist_ok=True)
                for name, data in files.items():
                    path = here / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                capture = here.with_name(mode + '-capture')
                capture.mkdir()
                stdin, stdout, stderr = (capture / name for name in ('stdin.bin', 'stdout.log', 'stderr.log'))
                stdin.touch()
                stdout.write_bytes(f'file public C {mode}: pass\n'.encode())
                stderr.touch()
                command = {
                    'argv': [str(artifact), mode, str(fixture)], 'cwd': str(here),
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
                graph = {'files': {name: identity(here / name) for name in files},
                         'directories': sorted(p.relative_to(here).as_posix()
                                               for p in here.rglob('*') if p.is_dir())}
                tree = here.with_name(mode + '-tree.zip')
                tree.write_bytes(mutation_zip_bytes({**files, **dict.fromkeys((name + '/' for name in graph['directories']), b'')}))
                return {'artifact': identity(artifact), 'fixture': identity(fixture), 'command': command,
                        'graph': {**graph, 'tree': identity(tree)}}

            directory = '28-directory-c-limits'
            metadata = '28-metadata-work-c'
            traversal = '28-traversal-limits-c'
            cases = {
                directory: case('directory-limits', {'items/a': b'', 'items/b': b'', 'names/abcd': b''}),
                metadata: case('metadata-work', {'before/file': b'abc', 'after/file': b'later'}),
                traversal: case('traversal-limits', {f'wide/item{i}': b'' for i in (0, 2, 3, 5)}, ('deep/one/two',)),
            }
            lane = {**handoff, 'schema': 'qaplet-m3-ci-lane.v1', 'scope': 'files-c', 'target': 'win-x64',
                    'formal_m3': False, 'lineage': handoff_ref, 'build': {'path': str(build / 'build.json')},
                    'ci': None, 'cases': cases, 'evidence_directory': str(output), 'workspace': str(root),
                    'host': {'os': 'Windows', 'kernel': 'fixture', 'cpu': 'x86_64', 'execution_arch': 'x86_64',
                             'execution_mode': 'native', 'page_size': 4096},
                    'commands': [], 'host_logs': {},
                    'loader': {'status': 'not_applicable', 'route': 'Windows PE CreateProcess'}}

            def replay(receipt, relocated=None, path_overrides=()):
                path = (relocated or output) / 'lane.json'
                write_json(path, receipt)
                transport_map = [f'{output}={relocated}'] if relocated else []
                originals = Originals([*transport_map, *path_overrides])
                ref = {**identity(path), 'path': str(output / 'lane.json')}
                row = {'cases': {'not_run': sorted(names), 'pass': [], 'nonpassing': {}}}
                with patch('m3_files_c.verify_build', return_value=({'ci': None}, artifact, fixtures)):
                    replay_public_cases(originals, {'files_c': ref}, 'win-x64', handoff_ref, handoff, row)
                return row

            self.assertEqual(set(replay(lane)['cases']['pass']), names)
            upload = root / 'transport.zip'
            relocated = root / 'transport'
            with ZipFile(upload, 'w') as transport:
                for item in output.rglob('*'):
                    if item.is_file():
                        transport.write(item, item.relative_to(output).as_posix())
            with ZipFile(upload) as transport:
                self.assertTrue(all(not item.is_dir() for item in transport.infolist()))
                transport.extractall(relocated)
            self.assertFalse((relocated / 'cases/traversal-limits/deep').exists())
            self.assertEqual(set(replay(lane, relocated)['cases']['pass']), names)

            forged = deepcopy(lane)
            del forged['cases'][traversal]['graph']['tree']
            self.assertIn('tree', replay(forged, relocated)['cases']['nonpassing'][traversal]['reason'])
            forged = deepcopy(lane)
            tree = relocated / 'cases/traversal-limits-tree.zip'
            original = tree.read_bytes()
            with ZipFile(tree) as archived:
                members = {name: archived.read(name) for name in archived.namelist()}
            del members['deep/one/two/']
            tree.write_bytes(mutation_zip_bytes(members))
            forged['cases'][traversal]['graph']['tree'] = {**identity(tree),
                                                         'path': cases[traversal]['graph']['tree']['path']}
            self.assertIn('canonical', replay(forged, relocated)['cases']['nonpassing'][traversal]['reason'])
            tree.write_bytes(original)

            detached = root / 'detached-cases'
            detached.mkdir()
            detached_tree = tree.replace(detached / tree.name)
            source_cases = output / 'cases'
            target_cases = relocated / 'cases'
            forged = {**lane, 'cases': {traversal: cases[traversal]}}
            overrides = [f'{source_cases}={detached}',
                         f'{source_cases / "traversal-limits"}={target_cases / "traversal-limits"}',
                         f'{source_cases / "traversal-limits-capture"}={target_cases / "traversal-limits-capture"}']
            try:
                self.assertFalse(tree.exists())
                failure = replay(forged, relocated, overrides)['cases']['nonpassing'].get(traversal, {})
                self.assertIn('outside its case', failure.get('reason', ''))
            finally:
                detached_tree.replace(tree)

            omitted = deepcopy(lane)
            del omitted['cases'][metadata]
            self.assertEqual(replay(omitted)['cases']['not_run'], [metadata])

            forged = deepcopy(lane)
            forged['cases'][directory]['command']['argv'][1] = 'metadata-work'
            self.assertIn('arguments', replay(forged)['cases']['nonpassing'][directory]['reason'])
            forged = deepcopy(lane)
            forged['cases'][directory]['fixture'] = cases[metadata]['fixture']
            self.assertIn('original path', replay(forged)['cases']['nonpassing'][directory]['reason'])
            forged = deepcopy(lane)
            forged['cases'][directory]['command']['exit_code'] = False
            self.assertIn('exit', replay(forged)['cases']['nonpassing'][directory]['reason'])
            forged = deepcopy(lane)
            forged['cases'][directory]['command']['pid'] = True
            self.assertIn('PID', replay(forged)['cases']['nonpassing'][directory]['reason'])
            forged = deepcopy(lane)
            forged['cases']['26-public-c'] = cases[directory]
            self.assertIn('inventory', replay(forged)['files_c']['error'])
            forged = deepcopy(lane)
            forged['cases'][directory]['command']['supervisor_cleanup']['active_processes'] = 1
            self.assertIn('Job cleanup', replay(forged)['cases']['nonpassing'][directory]['reason'])

            forged = deepcopy(lane)
            log = Path(cases[directory]['command']['stdout_log'])
            log.write_bytes(b'logical file ownership and retirement: pass\n')
            forged['cases'][directory]['command']['logs']['stdout'] = identity(log)
            self.assertIn('raw streams', replay(forged)['cases']['nonpassing'][directory]['reason'])
            log.write_bytes(b'file public C directory-limits: pass\n')

            forged = deepcopy(lane)
            altered = Path(cases[metadata]['graph']['files']['before/file']['path'])
            altered.write_bytes(b'bad')
            forged['cases'][metadata]['graph']['files']['before/file'] = identity(altered)
            self.assertIn('fixture graph', replay(forged)['cases']['nonpassing'][metadata]['reason'])
            altered.write_bytes(b'abc')
            extra = Path(cases[traversal]['command']['cwd']) / 'unmade'
            extra.mkdir()
            forged = deepcopy(lane)
            forged['cases'][traversal]['graph']['directories'].append('unmade')
            self.assertIn('fixture graph', replay(forged)['cases']['nonpassing'][traversal]['reason'])
            extra.rmdir()

            forged = deepcopy(lane)
            surviving = forged['cases'][traversal]['graph']['files'].pop('wide/item0')
            Path(surviving['path']).unlink()
            self.assertIn('retain four', replay(forged)['cases']['nonpassing'][traversal]['reason'])

    def test_workflow_runs_the_ubuntu_supplied_consumer_on_native_targets(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        steps = jobs['supply']['steps']
        seal = next(i for i, step in enumerate(steps) if step.get('id') == 'seal')
        upload = next(i for i, step in enumerate(steps) if step.get('id') == 'upload-supply')
        self.assertEqual(jobs['supply']['runs-on'], 'ubuntu-24.04')
        builds = [i for i, step in enumerate(steps) if ' build-files-c ' in step.get('run', '')]
        self.assertEqual(len(builds), 1)
        self.assertLess(seal, builds[0])
        self.assertLess(builds[0], upload)
        self.assertEqual({row['target'] for row in jobs['native']['strategy']['matrix']['include']}, set(TARGETS))
        runs = [step for step in jobs['native']['steps'] if ' --lane files-c ' in step.get('run', '')]
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertNotIn(' build-files-c ', runs[0]['run'])
