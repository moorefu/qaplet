# SPDX-License-Identifier: MIT
"""Strict replay of public observations from the Node workload Host."""
import unittest

from sdk_node_endurance import check_open_identity


class OpenApplication(unittest.TestCase):
    def test_restarting_the_entry_cannot_extend_an_open_application(self):
        identity = {'application_id': 1742, 'process_id': 31, 'owner_thread_id': 31}
        observed = dict(identity, application_id=1743, lifecycle=0, application=1,
                        application_reason=0, root_settled=0, tokens=1, started=1, ledger=1)
        with self.assertRaisesRegex(ValueError, 'application identity'):
            check_open_identity(identity, observed)

    def test_finished_or_root_settled_application_does_not_qualify(self):
        identity = {'application_id': 1742, 'process_id': 31, 'owner_thread_id': 31}
        observed = dict(identity, lifecycle=0, application=1, application_reason=0,
                        root_settled=0, tokens=1, started=1, ledger=1)
        check_open_identity(identity, observed)
        with self.assertRaisesRegex(ValueError, 'OPEN'):
            check_open_identity(identity, dict(observed, application=2, root_settled=1))


if __name__ == '__main__':
    unittest.main()
