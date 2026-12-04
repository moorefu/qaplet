# SPDX-License-Identifier: MIT
"""Validate captured directory OS observations on the replay host."""
from pathlib import Path
import stat
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))

from m3_directory_os import LINK_METADATA, ROOT, fixture, preflight_side, validate_observation
from m3_native_matrix import Originals, recorded_path
from workflow_support import identity


class DirectoryOSReplayTest(unittest.TestCase):
    def test_windows_junction_requires_the_recorded_mount_point_tag_on_all_hosts(self):
        cwd = r'F:\case\qaplet-28-link-metadata-sync-product-fixed'
        actual = {
            'cwd': cwd, 'temporary_removed': True, 'link_retired': True,
            'before': {
                'target_directory': True, 'tree_directory': False,
                'link': {'target_same_file': True, 'tag': 0xA0000003, 'type': stat.S_IFDIR,
                         'readlink': '\\\\?\\' + cwd + '\\target'},
            },
        }
        actual['after'] = actual['before']
        self.assertTrue(validate_observation(LINK_METADATA, 'product', 'win-x64', {'cwd': cwd}, actual))
        actual['before']['link']['tag'] = 0xA000000C
        with self.assertRaisesRegex(ValueError, 'junction type'):
            validate_observation(LINK_METADATA, 'product', 'win-x64', {'cwd': cwd}, actual)


    def test_completed_directory_capture_counters_must_match_retained_streams(self):
        role = 'product'
        with tempfile.TemporaryDirectory() as directory:
            local_root = Path(directory).resolve()
            capture_dir = local_root / 'product-capture'
            capture_dir.mkdir()
            retained = local_root / role
            retained.mkdir()
            source = ROOT / fixture(LINK_METADATA)
            program = retained / source.name
            program.write_bytes(source.read_bytes())
            observation = retained / 'actual.json'
            observation.write_bytes(b'{}')
            for name in ('stdin.bin', 'stdout.log', 'stderr.log'):
                (capture_dir / name).write_bytes(b'')
            logs = {name: identity(capture_dir / (name + '.log')) for name in ('stdout', 'stderr')}
            capture = {'retained_budget_bytes': 1, 'truncated': False,
                       'observed_temporary_bytes': {'stdout': 0, 'stderr': 0},
                       'observed_overshoot_bytes': 0}
            command = {'cwd': str(local_root / 'temporary-retired'), 'pid': 1, 'exit_code': 0,
                       'timed_out': False, 'supervisor_reason': None, 'timeout_seconds': 1,
                       'max_output_bytes': 1, 'capture': capture, 'supervisor_cleanup': {},
                       'stdin': identity(capture_dir / 'stdin.bin'), 'logs': logs,
                       **{name + '_log': ref['path'] for name, ref in logs.items()}}
            side = {'command': command, 'fixture': identity(program),
                    'observation': identity(observation), 'effects': {}}

            def preflight(target):
                preflight_side(Originals([]), side, local_root, recorded_path(local_root),
                               LINK_METADATA, role, target)

            for target in ('linux-x64', 'win-x64'):
                with self.subTest(target=target):
                    preflight(target)
                    capture['observed_temporary_bytes']['stdout'] = 12345
                    capture['observed_overshoot_bytes'] = 67890
                    with self.assertRaisesRegex(ValueError, 'Completed capture counters'):
                        preflight(target)
                    capture['observed_temporary_bytes']['stdout'] = 0
                    capture['observed_overshoot_bytes'] = 0


if __name__ == '__main__':
    unittest.main()
