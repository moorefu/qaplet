# SPDX-License-Identifier: MIT
"""The native catalog routes the original synchronous filesystem contracts."""
from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from m3_native_matrix import Originals, TARGETS, catalog, recorded_path
from m3_sync_files import preflight_capture
from workflow_support import identity


class SyncFileCatalog(unittest.TestCase):
    def test_fixed_oracle_routes_use_original_fixtures(self):
        cases = catalog()['cases']
        for case_id, stem in {'26-sync-files': 'basic', '26-options': 'options',
                              '26-spans': 'spans', '26-numeric-flags': 'numeric-flags'}.items():
            with self.subTest(case_id=case_id):
                case = cases[case_id]
                self.assertEqual(case['source'], f'tests/fixtures/node-fs/{stem}.mjs')
                self.assertEqual(case['route']['cases'], [case_id])
                self.assertEqual(set(case['applicable']), set(TARGETS))

    def test_retained_capture_must_fit_the_combined_command_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve() / 'oracle'
            raw = cwd.with_name('oracle-capture')
            raw.mkdir()
            for name, data in {'stdin.bin': b'', 'stdout.log': b'o', 'stderr.log': b'e'}.items():
                (raw / name).write_bytes(data)
            streams = {name: identity(raw / (name + '.log')) for name in ('stdout', 'stderr')}
            command = {
                'cwd': str(cwd), 'pid': 1, 'exit_code': 0,
                'started_at': '2026-01-01T00:00:00+00:00', 'finished_at': '2026-01-01T00:00:01+00:00',
                'timed_out': False, 'supervisor_reason': None, 'max_output_bytes': 1,
                'capture': {'retained_budget_bytes': 1, 'truncated': False,
                            'observed_temporary_bytes': {'stdout': 1, 'stderr': 1},
                            'observed_overshoot_bytes': 0},
                'stdin': identity(raw / 'stdin.bin'), 'logs': streams, 'supervisor_cleanup': {},
                **{name + '_log': ref['path'] for name, ref in streams.items()},
            }

            def preflight(target='linux-x64'):
                preflight_capture(Originals([]), command, target, recorded_path(cwd), cwd, 10)

            with self.assertRaisesRegex(ValueError, 'combined'):
                preflight()
            command['max_output_bytes'] = 2
            with self.assertRaisesRegex(ValueError, 'budget'):
                preflight()
            command['capture']['retained_budget_bytes'] = True
            command['max_output_bytes'] = 1
            with self.assertRaisesRegex(ValueError, 'budget'):
                preflight()
            command['max_output_bytes'] = command['capture']['retained_budget_bytes'] = 2
            preflight()
            preflight('win-x64')

            capture = command['capture']
            capture['observed_temporary_bytes']['stdout'] = 12345
            with self.assertRaisesRegex(ValueError, 'Completed capture counters'):
                preflight()
            capture['observed_temporary_bytes']['stdout'] = 1
            capture['observed_overshoot_bytes'] = 67890
            with self.assertRaisesRegex(ValueError, 'Completed capture counters'):
                preflight('win-x64')
            capture['truncated'] = True
            preflight()
            capture['truncated'] = False
            command['exit_code'] = 1
            preflight()

            command['exit_code'] = 0
            capture['observed_overshoot_bytes'] = 0
            group = {}
            for phase in ('before', 'after'):
                logs = {}
                for stream in ('stdout', 'stderr'):
                    leaf = raw / f'group-{phase}.{stream}.log'
                    leaf.write_bytes(b'process group observation')
                    logs[stream] = identity(leaf)
                group[phase] = {'logs': logs}
            command['supervisor_cleanup']['darwin_group'] = group
            preflight('darwin-arm64')


if __name__ == '__main__':
    unittest.main()
