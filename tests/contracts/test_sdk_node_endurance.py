# SPDX-License-Identifier: MIT
"""Strict replay of public observations from the Node workload Host."""
import unittest

from sdk_node_endurance import (FIXTURE, PERSISTENT, QUIET, SOURCE, Barriers, check_open_identity,
                                verify_cycle_batch_timing, verify_cycle_timings, verify_endurance_source,
                                verify_finished, verify_open_end_clock, verify_outer_elapsed, verify_sequential_timings)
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

    def test_cycle_progress_cannot_publish_before_the_stopwatch_reaches_the_last_barrier(self):
        cycles = [(10, 5, 10), (10, 95, 100)]
        verify_cycle_timings(cycles, 0, [(2, 100, 95)])
        with self.assertRaisesRegex(ValueError, 'one stopwatch origin'):
            verify_cycle_timings(cycles, 0, [(2, 100, 70)])

    def test_stopwatch_origin_accounts_for_prior_durations_and_progress_stamps(self):
        cycles = [(20, 20, 20), (10, 25, 26), (5, 100, 105)]
        with self.assertRaisesRegex(ValueError, 'one stopwatch origin'):
            verify_cycle_timings(cycles, 0, [(3, 110, 95)])
        completed = [(10, 5, 10), (10, 95, 100)]
        verify_cycle_timings(completed, 0, [(1, 50, 45), (2, 100, 95)])
        with self.assertRaisesRegex(ValueError, 'one stopwatch origin'):
            verify_cycle_timings(completed, 0, [(1, 50, 45), (2, 100, 70)])
        with self.assertRaisesRegex(ValueError, 'one stopwatch origin'):
            verify_cycle_timings(completed[:1], 0, [(1, 50, 20), (1, 55, 21)])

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

    def test_nested_batch_deadline_can_make_adjacent_cycles_infeasible(self):
        latest_start = verify_cycle_batch_timing((40, 100, 101), 50, 110, 130, 60)
        self.assertEqual(latest_start, 70)
        with self.assertRaisesRegex(ValueError, 'Individual cycle latency'):
            verify_cycle_timings([(80, 10, 50), (60, latest_start, 130)], 0, [(2, 150, 150)])

    def test_open_warmup_can_begin_only_after_completed_cycles_finish(self):
        cycles = [(110, 5, 109), (110, 114, 219), (111, 224, 329)]
        persistent = [(105, 430, 430), (5, 435, 435), (3, 440, 442)]
        completed_end, _ = verify_sequential_timings(cycles, 0, 430, 'OPEN setup timing')
        self.assertEqual(completed_end, 331)
        verify_sequential_timings(persistent, 329, 443, 'OPEN warmup timing')
        with self.assertRaisesRegex(ValueError, 'OPEN warmup timing'):
            verify_sequential_timings(persistent, completed_end, 443, 'OPEN warmup timing')

    def test_quiescence_uses_its_own_monotonic_timestamp(self):
        ready = {'process_id': 5, 'owner_thread_id': 7, 'at_ms': 1000}
        quiet = dict.fromkeys(QUIET + PERSISTENT + ('tokens', 'engine', 'stream_objects', 'backing_bytes'), 0)
        state = dict(quiet, process_id=5, owner_thread_id=7, application_id=1, application=2,
                     application_reason=6, exit_code=0, started=1, ledger=0, accepted=1, consumed=1)
        finished = dict(state, type='finished', lifecycle=0, root_settled=1, hooks=['beforeExit', 'exit'], at_ms=1020)
        quiescent = dict(state, type='quiescent', lifecycle=4, native_state=2, at_ms=1030)
        self.assertEqual(verify_finished(Barriers([finished, quiescent], ready, 1040), 1, 1), 1030)
        without_clock = {key: value for key, value in quiescent.items() if key != 'at_ms'}
        with self.assertRaisesRegex(ValueError, 'quiescent barrier.*timestamp'):
            verify_finished(Barriers([finished, without_clock], ready, 1040), 1, 1)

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
