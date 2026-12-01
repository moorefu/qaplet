# SPDX-License-Identifier: MIT
"""Check routing and the public observations required for staged interop replay."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))


VALID = (
    b'trial=0 code=0 checks=2 source before=674 rejected=674 modules before=22 rejected=23\n'
    b'trial=1 code=0 checks=2 source before=674 rejected=674 modules before=22 rejected=23\n'
    b'trial=2 code=0 checks=2 source before=674 rejected=674 modules before=22 rejected=23\n'
    b'trial=3 code=0 checks=2 source before=584 rejected=677 modules before=18 rejected=21\n'
)


class CjsInteropResourceContract(unittest.TestCase):
    def test_only_original_ordinary_cases_route_on_the_five_native_targets(self):
        from m3_native_matrix import TARGETS, catalog
        inventory = catalog()['cases']
        for name in ('11-resources', '14-staged-quota'):
            self.assertEqual(inventory[name]['applicable'], list(TARGETS))
            self.assertEqual(inventory[name]['native_route']['lane'], 'cjs_interop_c')
        for name in ('11-core-first-cause', '11-close-uncertain-quota', '11-root-metadata'):
            self.assertNotEqual(inventory[name].get('native_route', {}).get('lane'), 'cjs_interop_c')

    def test_replay_opens_a_directly_mapped_archive_root(self):
        from m3_cjs_interop_c import CJS, CWD_ANCHOR, record_path, verify_case
        from m3_native_matrix import Originals
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            here = root / 'cases' / CJS
            here.mkdir(parents=True)
            (here / CWD_ANCHOR).touch()
            here.with_name(CJS + '-capture').mkdir()
            logical = '/unavailable-original-parent/native-result'
            originals = Originals([f'{logical}={root}'])
            row = {'files': {CWD_ANCHOR: {}}}
            with self.assertRaisesRegex(ValueError, 'Unexpected CJS/interop raw capture files'):
                verify_case(originals, row, CJS, record_path(logical), 'linux-x64', {}, [])

    def test_staged_trials_require_order_recovery_and_link_failure_retention(self):
        from m3_cjs_interop_c import staged_trials
        self.assertEqual(staged_trials(VALID)[0]['source_before'], 674)
        self.assertEqual(staged_trials(VALID)[-1]['module_count_rejected'], 21)
        wrong = (
            VALID.replace(b'trial=1', b'trial=0'),
            VALID.replace(b'code=0', b'code=1', 1),
            VALID.replace(b'checks=2', b'checks=1', 1),
            VALID.replace(b'rejected=674', b'rejected=675', 1),
            VALID.replace(b'before=674 rejected=674', b'before=675 rejected=675', 1),
            VALID.replace(b'rejected=677', b'rejected=676'),
            VALID.replace(b'rejected=21', b'rejected=20'),
            VALID[:-1],
            VALID + b'pass\n',
        )
        for stdout in wrong:
            with self.subTest(stdout=stdout), self.assertRaises(ValueError):
                staged_trials(stdout)


if __name__ == '__main__':
    unittest.main()
