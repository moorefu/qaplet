"""Reject malformed or contradictory terminal quota readbacks."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from node_tty_evidence import native_handle_limit_proven


class NativeHandleLimit(unittest.TestCase):
    def valid(self, windows):
        readback = ({'console': [503, 7, 7], 'codepages': [437, 1252]} if windows else
                    {'flags': [2, 2, 2], 'termios': [1280, 5, 191, 35387, 15, 15, 0]})
        return {'native_handle_limit': 5 if windows else 4, 'retry_handles': 6 if windows else 5,
                'registration_limit': 16, 'retry_registrations': 4, 'refusal': 24, 'rollback': 1,
                **{stage: copy.deepcopy(readback) for stage in ('before', 'after_refusal', 'after_retry')}}

    def test_accepts_matching_native_readback_for_each_host(self):
        for windows in (False, True):
            with self.subTest(windows=windows):
                self.assertTrue(native_handle_limit_proven(self.valid(windows), windows=windows))

    def test_rejects_missing_and_contradictory_evidence(self):
        self.assertFalse(native_handle_limit_proven({}, windows=False))
        for fields in ({'retry_handles': 4}, {'registration_limit': 4}, {'retry_registrations': 0},
                       {'refusal': 30}, {'rollback': True}, {'after_retry': {'flags': [0, 0, 0]}}):
            with self.subTest(fields=fields):
                self.assertFalse(native_handle_limit_proven(self.valid(False) | fields, windows=False))
        changed = self.valid(True)
        changed['after_refusal']['codepages'][1] = 65001
        self.assertFalse(native_handle_limit_proven(changed, windows=True))


if __name__ == '__main__':
    unittest.main()
