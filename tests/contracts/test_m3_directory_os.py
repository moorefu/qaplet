# SPDX-License-Identifier: MIT
"""Validate captured directory OS observations on the replay host."""
from pathlib import Path
import stat
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))

from m3_directory_os import LINK_METADATA, validate_observation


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


if __name__ == '__main__':
    unittest.main()
