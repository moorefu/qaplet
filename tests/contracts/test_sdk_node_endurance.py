# SPDX-License-Identifier: MIT
"""Strict replay of public observations from the Node workload Host."""
import unittest

from sdk_node_endurance import (FIXTURE, SOURCE, check_open_identity, verify_cycle_batch_timing,
                                verify_cycle_timings, verify_endurance_source, verify_open_end_clock,
                                verify_outer_elapsed, verify_sequential_timings)
from workflow_support import identity


class EnduranceTiming(unittest.TestCase):
    def test_monotonic_host_capture_must_fit_the_supervisor_and_its_own_span(self):
        ready = {'at_ms': 11000}
        final = {'at_ms': 14100, 'elapsed_ms': 3000}
        verify_outer_elapsed({'ready': ready, 'final': final}, 3125, rounding_ms=1)
        with self.assertRaisesRegex(ValueError, 'outer observation'):
            verify_outer_elapsed({'ready': ready, 'final': final}, 3050, rounding_ms=1)
        with self.assertRaisesRegex(ValueError, 'Host monotonic span'):
            verify_outer_elapsed({'ready': ready, 'final': dict(final, elapsed_ms=3200)}, 3500, rounding_ms=1)

    def test_cycle_latency_must_fit_inside_its_raw_barriers_and_cumulative_checkpoint(self):
        cycles = [(40, 1020, 1050), (60, 1070, 1120)]
        verify_cycle_timings(cycles, 1000, [(2, 1130, 125)])
        with self.assertRaisesRegex(ValueError, 'cycle latency exceeds its monotonic window'):
            verify_cycle_timings([(71, 1020, 1050), cycles[1]], 1000, [(2, 1130, 125)])
        with self.assertRaisesRegex(ValueError, 'cycle latency exceeds its monotonic window'):
            verify_cycle_timings([(29, 1020, 1050), cycles[1]], 1000, [(2, 1130, 125)])
        with self.assertRaisesRegex(ValueError, 'Cumulative cycle latency'):
            verify_cycle_timings(cycles, 1000, [(2, 1130, 99)])

    def test_cycles_cannot_overlap_between_recorded_barriers(self):
        with self.assertRaisesRegex(ValueError, 'Individual cycle latency'):
            verify_cycle_timings([(30, 10, 20), (30, 30, 40), (1, 50, 51)], 0, [(3, 100, 100)])

    def test_open_batch_must_fit_after_its_phase_label_and_prior_batch(self):
        verify_sequential_timings([(10, 20, 20), (10, 28, 29)], 10, 40, 'OPEN batch timing')
        with self.assertRaisesRegex(ValueError, 'OPEN batch timing'):
            verify_sequential_timings([(20, 18, 18), (5, 25, 28)], 10, 40, 'OPEN batch timing')

    def test_producer_cannot_declare_a_different_workload_fixture(self):
        producer = {'source': 'a' * 40, 'host_source': identity(SOURCE), 'fixture': identity(FIXTURE)}
        verify_endurance_source(producer)
        producer['fixture']['sha256'] = '1' * 64
        with self.assertRaisesRegex(ValueError, 'reviewed endurance'):
            verify_endurance_source(producer)

    def test_nested_batch_must_fit_in_the_mixed_cycle_and_its_barriers(self):
        verify_cycle_batch_timing((20, 15, 25), 0, 30, 40, 40)
        for duration in (-1, 1_000_000_000, 25):
            with self.subTest(duration=duration), self.assertRaisesRegex(ValueError, 'Mixed cycle batch timing'):
                verify_cycle_batch_timing((duration, 15, 25), 0, 30, 40, 30)

    def test_open_end_cannot_occur_after_its_barrier_even_inside_outer_span(self):
        end = {'at_ms': 4002, 'end_ms': 4001}
        verify_open_end_clock(end, 4000, 4040)
        with self.assertRaisesRegex(ValueError, 'OPEN end clock'):
            verify_open_end_clock(dict(end, end_ms=4010), 4000, 4040)

    def test_guest_outer_wall_seconds_allow_only_timestamp_rounding(self):
        observed = {'ready': {'at_ms': 11000}, 'final': {'at_ms': 14999, 'elapsed_ms': 3998}}
        verify_outer_elapsed(observed, 3000, rounding_ms=1000)
        with self.assertRaisesRegex(ValueError, 'outer observation'):
            verify_outer_elapsed(observed, 2000, rounding_ms=1000)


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
