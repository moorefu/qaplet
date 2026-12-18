# SPDX-License-Identifier: MIT
"""Exercise the ordinary JSON public-C workflow and strict receipt reader."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from m3_native_matrix import CI_SUPPLY, Originals, TARGETS, catalog, replay_public_cases
from workflow_support import identity


class JsonCWorkflow(unittest.TestCase):
    def test_one_ubuntu_build_supplies_every_native_target(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply = jobs['supply']
        steps = supply['steps']
        build = next((step for step in steps if ' build-json-c ' in step.get('run', '')), None)
        self.assertIsNotNone(build)
        self.assertEqual(supply['runs-on'], 'ubuntu-24.04')
        seal = next(step for step in steps if step.get('id') == 'seal')
        upload = next(step for step in steps if step.get('id') == 'upload-supply')
        self.assertLess(steps.index(seal), steps.index(build))
        self.assertLess(steps.index(build), steps.index(upload))
        self.assertEqual(build['if'], "${{ !cancelled() && steps.seal.outcome == 'success' && (needs.m3-plan.outputs.m3_mode != 'targeted' || contains(needs.m3-plan.outputs.m3_groups, 'modules')) }}")
        self.assertEqual(build['run'], 'python scripts/m3_ci.py build-json-c '
                         '--supply out/m3-ci/supply --commit ${{ github.sha }}')
        native_job = jobs['native']
        self.assertEqual({row['target'] for row in native_job['strategy']['matrix']['include']}, set(TARGETS))
        native, = (step for step in native_job['steps'] if ' --lane json-c ' in step.get('run', ''))
        self.assertEqual(native['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertEqual(native['run'], 'python scripts/m3_ci.py run --lane json-c '
                         '--supply out/m3-ci/supply --commit ${{ github.sha }} --target ${{ matrix.target }} '
                         '--runner ${{ matrix.runner }} --output out/m3-ci/results/json-c')


class JsonCReplay(unittest.TestCase):
    def test_catalog_and_raw_replay_credit_only_the_exact_ordinary_case(self):
        from m3_json_c import CASES, HOST, record_path

        inventory = catalog()['cases']
        names = {name for name, entry in inventory.items() if entry.get('source') == 'tests/native/sdk_node_json.c'}
        self.assertEqual(set(CASES), names)
        self.assertEqual(names, {'15-c-json-' + mode for mode in
                                 ('cache', 'count', 'default', 'handles', 'heap', 'json', 'native', 'source')})
        self.assertTrue(all(set(inventory[name]['applicable']) == set(TARGETS) for name in names))

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            supply = root / 'supply'
            artifact = supply / 'json-c/artifacts' / (HOST + '.com')
            artifact.parent.mkdir(parents=True)
            artifact.write_bytes(b'audited image')
            handoff_file = supply / 'lineage.json'
            handoff_file.touch()
            handoff_ref = identity(handoff_file)
            handoff = {'schema': CI_SUPPLY, 'source': 'source', 'recipe': 'recipe', 'sdk': 'sdk'}

            case_id = '15-c-json-count'
            output = root / 'json-c'
            cwd = output / 'cases/count'
            cwd.mkdir(parents=True)
            entry = cwd / 'entry.cjs'
            entry.write_bytes(
                b"const json={with:{type:'json'}};async function check(){"
                b"const query=await import('./value.json?one',json), hash=await import('./value.json#one',json);"
                b"if(query.default!==42||hash.default!==42||query===hash)throw Error('suffix identity');"
                b"try{await import('./value.json?two',json);throw Error('extra identity accepted')}"
                b"catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}"
                b"if(await import('./value.json?one',json)!==query)throw Error('existing identity lost');}check();")
            value = cwd / 'value.json'
            value.write_bytes(b'42')

            capture = cwd.with_name('count-capture')
            capture.mkdir()
            stdin, stdout, stderr = (capture / name for name in ('stdin.bin', 'stdout.log', 'stderr.log'))
            stdin.touch()
            stdout.write_bytes(b'JSON public C: pass\n')
            stderr.touch()
            command = {
                'argv': [str(artifact), 'count'], 'cwd': str(cwd),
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
            case = {'artifact': identity(artifact), 'command': command,
                    'graph': {'directories': [], 'files': {path.name: identity(path) for path in (entry, value)}}}
            lane = {**handoff, 'schema': 'qaplet-m3-ci-lane.v1', 'scope': 'json-c', 'target': 'win-x64',
                    'formal_m3': False, 'lineage': handoff_ref, 'build': {'path': str(supply / 'json-c/build.json')},
                    'ci': None, 'cases': {case_id: case}, 'evidence_directory': str(output), 'workspace': str(root),
                    'host': {'os': 'Windows', 'kernel': 'test', 'cpu': 'x86_64', 'execution_arch': 'x86_64',
                             'execution_mode': 'native', 'page_size': 4096},
                    'commands': [], 'host_logs': {},
                    'loader': {'status': 'not_applicable', 'route': 'Windows PE CreateProcess'}}

            def replay(receipt, target='win-x64'):
                path = output / 'lane.json'
                path.write_text(json.dumps(receipt), encoding='utf-8')
                row = {'cases': {'not_run': sorted(names), 'pass': [], 'nonpassing': {}}}
                with patch('m3_json_c.verify_build', return_value=({'ci': None}, artifact)):
                    replay_public_cases(Originals([]), {'json_c': identity(path)}, target, handoff_ref, handoff, row)
                return row

            self.assertEqual(replay(lane)['cases']['pass'], [case_id])

            for key, changed, detail in (
                ('argv', [str(artifact), 'legacy'], 'arguments'),
                ('cwd', str(root), 'arguments'),
                ('supervisor_cleanup', {**command['supervisor_cleanup'], 'active_processes': 1}, 'Job cleanup'),
            ):
                with self.subTest(key=key):
                    forged = deepcopy(lane)
                    forged['cases'][case_id]['command'][key] = changed
                    self.assertIn(detail, replay(forged)['cases']['nonpassing'][case_id]['reason'])

            forged = deepcopy(lane)
            forged_command = forged['cases'][case_id]['command']
            forged_command['pid'] = forged_command['supervisor_cleanup']['leader_pid'] = 0
            self.assertIn('PID', replay(forged)['cases']['nonpassing'].get(case_id, {}).get('reason', ''))

            linux = deepcopy(lane)
            linux['target'] = 'linux-x64'
            linux_command = linux['cases'][case_id]['command']
            linux_command['supervisor_cleanup'] = {
                'scope': 'owned POSIX process group', 'complete': True, 'group_sigkill_sent': True,
                'retained_processes_before_cleanup': 0, 'escaped_sessions_claimed': False,
                'descendants_reaped_by_runner': False, 'live_group_members_after': 0,
            }
            launcher = (record_path(output), record_path(artifact.parent.parent), [])
            with patch('m3_json_c.native_launcher', return_value=launcher):
                result = replay(linux, 'linux-x64')
                self.assertEqual(result['cases']['pass'], [case_id], result['cases']['nonpassing'])
                for pid in (False, None, -1, 101.0):
                    with self.subTest(linux_pid=pid):
                        linux_command['pid'] = pid
                        failure = replay(linux, 'linux-x64')['cases']['nonpassing'].get(case_id, {})
                        self.assertIn('PID', failure.get('reason', ''))

            for field in ('source', 'recipe', 'sdk', 'target'):
                with self.subTest(field=field):
                    forged = {**lane, field: 'forged'}
                    self.assertIn('error', replay(forged)['json_c'])

            forged = deepcopy(lane)
            forged['cases']['15-c-json-allocation'] = case
            self.assertIn('inventory', replay(forged)['json_c']['error'])

            value.write_bytes(b'43')
            forged = deepcopy(lane)
            forged['cases'][case_id]['graph']['files']['value.json'] = identity(value)
            self.assertIn('fixture', replay(forged)['cases']['nonpassing'][case_id]['reason'])
            value.write_bytes(b'42')

            stdout.write_bytes(b'JSON public C: forged\n')
            forged = deepcopy(lane)
            forged['cases'][case_id]['command']['logs']['stdout'] = identity(stdout)
            self.assertIn('raw streams', replay(forged)['cases']['nonpassing'][case_id]['reason'])
            stdout.write_bytes(b'JSON public C: pass\n')

            stderr.unlink()
            stderr.hardlink_to(stdin)
            self.assertIn('same physical', replay(lane)['cases']['nonpassing'][case_id]['reason'])
