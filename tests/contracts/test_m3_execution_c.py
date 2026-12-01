# SPDX-License-Identifier: MIT
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))

from m3_native_matrix import Originals, catalog, replay_public_cases
from workflow_support import identity


class ExecutionReplayTest(unittest.TestCase):
    def test_execution_contracts_have_distinct_routes_and_keep_node_oracle_suites(self):
        from m3_execution_c import CASES, CONTRACTS, PROBES

        cases = catalog()['cases']
        controlled = set(CONTRACTS['18-controlled-execution'])
        self.assertEqual(controlled, {case_id for case_id, case in CASES.items() if case.host == PROBES})
        for case_id, modes in CONTRACTS.items():
            self.assertEqual(cases[case_id]['c_route'], {'lane': 'execution_c', 'modes': list(modes)})
            if case_id != '18-controlled-execution':
                self.assertTrue(controlled.isdisjoint(modes))
        self.assertTrue(cases['18-performance.cjs']['route']['suite'].endswith('oracle-performance-suite.json'))
        self.assertTrue(cases['18-long-root-wait']['route']['suite'].endswith('oracle-root-wait-suite.json'))

    def test_missing_malformed_and_borrowed_originals_are_preflighted_before_receipt_read(self):
        from m3_execution_c import preflight_lane

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            raw = root / 'cases'
            config = raw / '18-c-execution-config-capture'
            pending = raw / '18-c-total-wait-capture'
            for capture in (config, pending):
                capture.mkdir(parents=True)
                (capture / 'stderr.log').touch()
                (capture / 'stdout.log').touch()
                (capture / 'stdin.bin').touch()
                cwd = capture.with_name(capture.name.removesuffix('-capture'))
                cwd.mkdir()
                (cwd / 'cwd.anchor').touch()
            (config / 'stderr.log').unlink()
            (pending / 'stdin.bin').unlink()
            (pending / 'stdout.log').unlink()
            os.link(config / 'stdout.log', pending / 'stdout.log')
            lane = root / 'lane.json'
            lane.write_bytes(b'{ malformed original')
            ref = identity(lane)
            errors = preflight_lane(Originals([]), ref, 'win-x64')
            for case in ('18-c-execution-config', '18-c-total-wait'):
                self.assertIn('stdout.log', errors[case])
                self.assertIn('aliases', errors[case])
            self.assertIn('stderr.log', errors['18-c-execution-config'])
            self.assertIn('stdin.bin', errors['18-c-total-wait'])

            result = {'cases': {'pass': [], 'not_run': ['18-execution-config'], 'nonpassing': {}}}
            replay_public_cases(Originals([]), {'execution_c': ref}, 'win-x64', None,
                                {'schema': 'qaplet-m3-ci-supply.v1'}, result)
            self.assertIn('error', result['execution_c'])
            self.assertEqual(result['execution_c']['capture_preflight'], errors)
            self.assertEqual(result['cases']['not_run'], ['18-execution-config'])

            lane.unlink()
            replay_public_cases(Originals([]), {'execution_c': ref}, 'win-x64', None,
                                {'schema': 'qaplet-m3-ci-supply.v1'}, result)
            self.assertIn('error', result['execution_c'])
            self.assertEqual(result['execution_c']['capture_preflight'], errors)

    @unittest.skipIf(os.name == 'nt', 'Requires a POSIX directory symlink')
    def test_omitted_case_directory_alias_invalidates_selected_capture(self):
        from m3_execution_c import preflight_lane

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            cases = root / 'cases'
            for case in ('18-c-execution-config', '18-c-total-wait'):
                cwd = cases / case
                cwd.mkdir(parents=True)
                (cwd / 'cwd.anchor').touch()
                capture = cwd.with_name(case + '-capture')
                capture.mkdir()
                for name in ('stdin.bin', 'stdout.log', 'stderr.log'):
                    (capture / name).touch()
            selected = cases / '18-c-execution-config-capture'
            omitted = cases / '18-c-held-deadline-capture'
            omitted.symlink_to(selected.name, target_is_directory=True)
            self.assertEqual((selected / 'stdout.log').stat().st_nlink, 1)
            lane = root / 'lane.json'
            lane.write_bytes(b'{}')
            errors = preflight_lane(Originals([]), identity(lane), 'linux-x64')
            self.assertIn('aliases', errors['18-c-execution-config'])
            self.assertNotIn('18-c-total-wait', errors)


if __name__ == '__main__':
    unittest.main()
