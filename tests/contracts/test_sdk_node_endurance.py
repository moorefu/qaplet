# SPDX-License-Identifier: MIT
"""Strict replay of public observations from the Node workload Host."""
import io
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import sdk_node_endurance as endurance
from input_lock import InputLock
from node_oracle import DARWIN_PS
from sdk_node_endurance import (FIXTURE, HOST, PERSISTENT, QUIET, ROOT, SOURCE, Barriers, check_open_identity,
                                inspect_run, probe_inputs, verify_darwin_bundle,
                                verify_cycle_batch_timing, verify_cycle_timings, verify_darwin_command, verify_endurance_source,
                                verify_finished, verify_logs, verify_open_end_clock, verify_outer_elapsed,
                                verify_sequential_timings)
from workflow_support import identity


class EnduranceLaunch(unittest.TestCase):
    def test_immutable_supply_refuses_to_repair_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            host = Path(directory) / 'host'
            host.touch()
            with patch('os.access', return_value=False), patch.object(Path, 'chmod') as chmod:
                with self.assertRaisesRegex(ValueError, 'immutable supply'):
                    endurance.prepare_executable(host, immutable_supply=True)
                chmod.assert_not_called()

    def test_controlled_workflow_requires_matching_producer_archive_and_commit(self):
        supplier = dict(path='/out/sdk-build.json')
        archive = dict(sha256='b' * 64, size_bytes=123)
        cli = dict(name='qaplet', audit=dict(status='pass'))
        recipe = dict(git_commit='a' * 40, working_tree_dirty=False, sha256='c' * 64)
        supply = dict(report_kind='qaplet-sdk', status='pass', scope='build', controlled_probe=True,
                      sdk_recipe=recipe, package=archive, artifacts=[cli], sdk=dict(sha256='d' * 64))
        command = dict(argv=['sdk.py', 'build', '--report', supplier['path'], '--controlled-probe'],
                       exit_code=0, timed_out=False)
        workflow = dict(report_kind='workflow-command', status='pass', controlled_probe=True, commands=[command],
                        source_snapshot=dict(commit=recipe['git_commit']))
        self.assertEqual(probe_inputs(workflow, supply, supplier, archive)['source'], recipe['git_commit'])
        for change in (dict(controlled_probe=False), dict(status='fail'), dict(source_snapshot=dict(commit='f' * 40)),
                       dict(commands=[dict(command, timed_out=True)])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                probe_inputs({**workflow, **change}, supply, supplier, archive)
        with self.assertRaises(ValueError):
            probe_inputs(workflow, supply, dict(path='/elsewhere'), archive)
        with self.assertRaises(ValueError):
            probe_inputs(workflow, supply, supplier, dict(archive, size_bytes=122))

    def test_controlled_workload_cannot_enter_ordinary_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'run.json'
            report.write_text('{"controlled_probe":true}', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'scope differs'):
                inspect_run(report, Path)

    @unittest.skipUnless(sys.platform == 'linux', 'Linux POSIX launch and temporary file permissions required')
    def test_transported_host_launches_after_its_bytes_are_verified(self):
        with tempfile.TemporaryDirectory(prefix='qaplet-endurance-0644-') as directory:
            work = Path(directory)
            host = work / (HOST + '.com')
            fixture = work / FIXTURE.name
            source = work / SOURCE.name
            fixture.write_bytes(FIXTURE.read_bytes())
            source.write_bytes(SOURCE.read_bytes())
            host_bytes = b"#!/bin/sh\nprintf 'endurance launch fixture\\n'\n"
            host.write_bytes(host_bytes)
            host.chmod(0o644)
            artifact = identity(host)
            producer = work / 'producer.json'
            producer.write_text(json.dumps(dict(
                schema='qaplet-node-endurance-build.v1', status='pass', host={'os': 'Linux'},
                input_lock=InputLock().identity(),
                host_artifact=dict(artifact, audit={'status': 'pass'}), fixture=identity(fixture),
                host_source=identity(source), source='a' * 40, recipe='b' * 64, sdk='c' * 64,
                supplier={}, handoff={}, archive={}, cli={})), encoding='utf-8')
            command = [sys.executable, str(ROOT / 'scripts/sdk_node_endurance.py'), 'run',
                       '--producer', str(producer), '--mode', 'lifecycle', '--count', '1', '--short']

            original = producer.read_bytes()
            producer.write_text(json.dumps(dict(json.loads(original), input_lock={})), encoding='utf-8')
            rejected = subprocess.run([*command, '--output-dir', str(work / 'wrong-lock')],
                                      capture_output=True, text=True, timeout=30)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn('different unified v3 inputs', rejected.stderr)
            self.assertFalse((work / 'wrong-lock').exists())
            producer.write_bytes(original)
            host.write_bytes(host_bytes.replace(b'fixture', b'tampered'))
            rejected = subprocess.run([*command, '--output-dir', str(work / 'rejected')],
                                      capture_output=True, text=True, timeout=30)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn('Unexpected bytes', rejected.stderr)
            self.assertEqual(stat.S_IMODE(host.stat().st_mode), 0o644)
            self.assertFalse((work / 'rejected').exists())

            host.write_bytes(host_bytes)
            result = subprocess.run([*command, '--output-dir', str(work / 'run')],
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            report = json.loads((work / 'run/report.json').read_bytes())
            self.assertEqual(report['status'], 'observed')
            self.assertEqual(Path(report['raw']['stdout']['path']).read_bytes(), b'endurance launch fixture\n')
            self.assertEqual(stat.S_IMODE(host.stat().st_mode), 0o755)
            self.assertEqual(identity(host), artifact)

            status_change = host.stat().st_ctime_ns
            repeated = subprocess.run([*command, '--output-dir', str(work / 'repeated')],
                                      capture_output=True, text=True, timeout=30)
            self.assertEqual(repeated.returncode, 0, repeated.stdout + repeated.stderr)
            self.assertEqual(host.stat().st_ctime_ns, status_change)


class DevelopmentProfiles(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.raw, self.progress, self.stdout = (self.root / name for name in ('barriers', 'progress', 'stdout'))

    def cycles(self, mode, count):
        process = dict(process_id=42, owner_thread_id=43)
        ready = dict(process, type='ready', phase=mode, completed=0, requested=count,
                     application_id=0, at_ms=100, elapsed_ms=0)
        final = dict(ready, type='final', phase='complete', completed=count,
                     at_ms=100 + (count + 3) * 5, elapsed_ms=(count + 3) * 5)
        self.progress.write_text(json.dumps(ready) + '\n' + json.dumps(final) + '\n', encoding='utf-8')
        mixed = mode == 'mixed'
        self.stdout.write_bytes(b'stdio\n' * (count + 3) if mixed else b'')
        quiet = dict.fromkeys(QUIET + PERSISTENT + ('tokens', 'engine', 'stream_objects', 'backing_bytes'), 0)
        rows = []
        for i in range(count + 3):
            if i == 3:
                rows.append(dict(type='os-baseline', source='GetProcessHandleCount+Toolhelp32Threads',
                                 handles=5, threads=1))
            app = dict(process, application_id=i + 1)
            start = 100 + i * 5
            outcome = i % 3 if mixed else 3
            if mixed:
                if outcome == 1:
                    rows.append(dict(app, type='retained', phase='cancel', batch=1, at_ms=start,
                                     work_code=28, physical_pending=1, pending_handoff=1,
                                     charged_operations=1, charged_bytes=65537, competing_code=24))
                rows.append(dict(quiet, **app, type='batch', phase=('load', 'cancel', 'error')[outcome],
                                 batch=1, at_ms=start + 1, elapsed_ms=1, previous_events=0, accepted=8, consumed=8,
                                 rejected=3, marks=31, bounded_queue=8, reliable_handoff=1, child_retired=1,
                                 lifecycle=0, application=1, application_reason=0, root_settled=0, started=1,
                                 ledger=1, active_ms=120000, dispatch_limit=500000, total_timeout_ms=0, dispatches=1))
            state = dict(quiet, **app, application=2, application_reason=6, exit_code=0, started=1,
                         ledger=0, accepted=9 if mixed else 1, consumed=9 if mixed else 1)
            rows.extend([
                dict(state, type='finished', lifecycle=0, root_settled=1, hooks=['beforeExit', 'exit'], at_ms=start + 2),
                dict(state, type='quiescent', lifecycle=4, native_state=2, at_ms=start + 3),
                dict(app, type='cycle', phase='warmup' if i < 3 else 'measured', index=i + 1 if i < 3 else i - 2,
                     outcome=outcome, handles=5, threads=1, elapsed_ms=5),
            ])
        return rows

    def replay(self, rows, mode, count):
        self.raw.write_text(''.join(json.dumps(row) + '\n' for row in rows), encoding='utf-8')
        return verify_logs(self.raw, self.progress, self.stdout, mode, count, 0, 'Windows')

    def test_actual_counts_timings_and_mixed_branches_exclude_warmup(self):
        for profile, lifecycle, mixed in [('fast', 3, 3), ('integration', 5, 6), ('full', 10, 12)]:
            for mode, count in [('lifecycle', lifecycle), ('mixed', mixed)]:
                with self.subTest(profile=profile, mode=mode):
                    endurance.check_workload('development', mode, count, 0, profile)
                    result = self.replay(self.cycles(mode, count), mode, count)
                    self.assertEqual((result['warmup_count'], result['warmup_ms']), (3, 15))
                    self.assertEqual((result['count'], result['measured_ms']), (count, count * 5))
                    for phase in ('load', 'cancel', 'error'):
                        self.assertEqual(result['measured_workloads'][phase], count // 3 if mode == 'mixed' else 0)
                        self.assertEqual(result['workloads'][phase], count // 3 + 1 if mode == 'mixed' else 0)
                    for wrong in [count - 1, count + 1]:
                        with self.assertRaises(ValueError):
                            endurance.check_workload('development', mode, wrong, 0, profile)

    def test_catalog_counts_preserve_platform_and_extended_boundaries(self):
        from verification_catalog import load_workloads
        limits = load_workloads()
        for name, scope, mode, count, interval in (
                ("qualification_standard", "platform", "lifecycle", 1000, 0),
                ("qualification_standard", "platform", "mixed", 100, 0),
                ("release_endurance", "local", "mixed", 10000, 0),
                ("release_endurance", "local", "soak", 3600, 10000)):
            with self.subTest(name=name, mode=mode):
                limit = limits[name]
                requested = (limit.duration_seconds if mode == "soak" else getattr(limit, mode + "_iterations"))
                self.assertEqual(requested, count)
                endurance.check_workload(scope, mode, requested, interval, None)
                with self.assertRaises(ValueError):
                    endurance.check_workload(scope, mode, requested - 1, interval, None)
                with self.assertRaises(ValueError):
                    endurance.check_workload(scope, mode, True, interval, None)

    def test_mixed_requires_the_actual_measured_path_and_continuous_process(self):
        rows = self.cycles('mixed', 3)
        for kind, change in [('batch', dict(phase='load')), ('retained', dict(physical_pending=0)),
                             ('cycle', dict(phase='warmup')), ('cycle', dict(process_id=43)),
                             ('cycle', dict(elapsed_ms=99)), ('cycle', dict(handles=6)),
                             ('quiescent', dict(tokens=1))]:
            broken = [dict(row) for row in rows]
            next(row for row in reversed(broken) if row['type'] == kind).update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.replay(broken, 'mixed', 3)
        for broken in [rows[:-1], rows + rows, rows[4:]]:
            with self.assertRaises(ValueError):
                self.replay(broken, 'mixed', 3)

    def test_profile_is_selected_independently_of_the_receipt(self):
        path = self.root / 'report.json'
        receipt = dict(schema='qaplet-node-endurance-run.v1', status='observed', scope='development',
                       policy_version=3, validation_profile='full', mode='lifecycle', requested=10, phase_ms=0)
        path.write_text(json.dumps(receipt), encoding='utf-8')
        for options in [{}, dict(allow_short=True), dict(development_profile='fast'),
                        dict(development_profile='full', allow_short=True)]:
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, 'profile differs'):
                inspect_run(path, Path, **options)
        for change in [dict(scope='sensitivity'), dict(scope='platform'), dict(requested=1000),
                       dict(policy_version=2), dict(mode='soak')]:
            path.write_text(json.dumps(dict(receipt, **change)), encoding='utf-8')
            with self.subTest(change=change), self.assertRaises(ValueError):
                inspect_run(path, Path, development_profile='full')
        for mode, count in [('lifecycle', 10), ('lifecycle', 999), ('mixed', 99)]:
            with self.assertRaises(ValueError):
                endurance.check_workload('platform', mode, count, 0, None)

    def test_development_cli_replays_the_selected_host_and_rejects_failed_cleanup(self):
        def supply_file(name, data):
            path = self.root / name
            path.write_bytes(data)
            return identity(path)

        def record(name, **fields):
            return supply_file(name, json.dumps(fields).encode())

        lock = InputLock().identity()
        product = dict(source='a' * 40, recipe='b' * 64, sdk='c' * 64)
        supplier = record('supplier', input_lock=lock, sdk_recipe=dict(git_commit=product['source'],
                                                                      sha256=product['recipe']))
        archive = supply_file('sdk.zip', b'supply fixture')
        handoff = record('handoff', **product, supplier=supplier, archive=archive, status='pass')
        host = supply_file(HOST + '.com', b'launch fixture')
        producer = record('producer', **product, schema='qaplet-node-endurance-build.v1', status='pass',
                          input_lock=lock, host=dict(os='Linux'), host_artifact=dict(host, audit=dict(status='pass')),
                          host_source=supply_file(SOURCE.name, SOURCE.read_bytes()),
                          fixture=supply_file(FIXTURE.name, FIXTURE.read_bytes()), cli=supply_file('cli', b'cli'),
                          supplier=supplier, handoff=handoff, archive=archive)
        system = dict(os='Windows', execution_arch='x86_64', execution_mode='native', kernel='NT', page_size=4096)
        work = self.root / 'run'
        run = ['sdk_node_endurance.py', 'run', '--producer', producer['path'], '--output-dir', str(work),
               '--mode', 'mixed', '--count', '3', '--development-profile', 'fast']
        report = work / 'report.json'
        verified = self.root / 'verified.json'
        replay = ['sdk_node_endurance.py', 'verify-run', '--run', str(report), '--report', str(verified),
                  '--development-profile', 'fast', '--expect-source', product['source'],
                  '--expect-handoff', handoff['sha256']]
        for argv in [run + ['--platform'], run + ['--short'], replay + ['--allow-short']]:
            with patch.object(sys, 'argv', argv), patch.object(sys, 'stderr', io.StringIO()), self.assertRaises(SystemExit):
                endurance.main()

        def launch(argv, *args, cwd, stdio):
            self.assertEqual(argv[-3:], ['mixed', '3', '0'])
            self.assertEqual(stdio, 'regular-files')
            rows = self.cycles('mixed', 3)
            (cwd / 'barriers.ndjson').write_text(''.join(json.dumps(row) + '\n' for row in rows), encoding='utf-8')
            (cwd / 'progress.ndjson').write_bytes(self.progress.read_bytes())
            (cwd / 'output.bin').touch()
            cleanup = dict(scope='owned non-breakaway Job', created_suspended=True, assigned_before_resume=True,
                           active_processes=0, complete=True, retained_processes_before_cleanup=0)
            return dict(argv=argv, cwd=str(cwd), exit_code=0, timed_out=False, supervisor_reason=None, pid=42,
                        supervisor_cleanup=cleanup, parent_fstat_regular=[True] * 3, capture=dict(truncated=False),
                        stdout_log=str(self.stdout), stderr_log=supply_file('stderr', b'')['path'])

        with patch.object(sys, 'argv', run), patch.object(endurance, 'measured_host', return_value=system), \
                patch.object(endurance, 'supervised', launch), patch.object(endurance, 'time') as clock:
            clock.monotonic.side_effect = [1, 1.1]
            self.assertEqual(endurance.main(), 0)
        with patch.object(sys, 'argv', replay):
            self.assertEqual(endurance.main(), 0)
        result = json.loads(verified.read_bytes())
        self.assertEqual((result['scope'], result['validation_profile'], result['count']), ('development', 'fast', 3))
        self.assertIs(result['release_ready'], False)
        receipt = json.loads(report.read_bytes())
        receipt['command']['supervisor_cleanup']['retained_processes_before_cleanup'] = 1
        report.write_text(json.dumps(receipt), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'supervisor'):
            inspect_run(report, Path, development_profile='fast')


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

    def test_selected_workload_source_does_not_depend_on_the_live_checkout(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            host = source / SOURCE.relative_to(ROOT)
            fixture = source / FIXTURE.relative_to(ROOT)
            host.parent.mkdir(parents=True)
            host.write_bytes(b"frozen Host source")
            fixture.write_bytes(b"frozen JavaScript workload")
            producer = {'source': 'a' * 40, 'host_source': identity(host), 'fixture': identity(fixture)}
            verify_endurance_source(producer, product_source=source)
            with self.assertRaisesRegex(ValueError, 'reviewed endurance'):
                verify_endurance_source(producer)
            fixture.write_bytes(b"replaced JavaScript workload")
            with self.assertRaisesRegex(ValueError, 'reviewed endurance'):
                verify_endurance_source(producer, product_source=source)

    def test_retained_workload_pairs_are_scoped_to_the_original_supply(self):
        for source, files in (
            ('5fb8cacba47ee68d1279b97fccd84b6641831004', (
                ('56c74a1dc29dc22ffdbc2de7f9277ec97ad746bfbe42d639bc68e4fa28573613', 46341),
                ('c2c047b2c7a0f5ed2e0a3439551904f9b468fb8623deadd89d07842077a7abf4', 3729))),
            ('619fa225dd0e1f2b4147130b142bccd1092c4792', (
                ('2bc325f3053a277268727e9f7747fab96b372f4d82d31d65413faa867afe5f63', 45181),
                ('c2c047b2c7a0f5ed2e0a3439551904f9b468fb8623deadd89d07842077a7abf4', 3729))),
            ('0fb9b96bd5f8cd2ab2e86525c12636f73a15bbdf', (
                ('1dad9909a9f38c9136a9ec2367de1123d68ca9eea02f59e43b1a37d907a5f3b6', 39901),
                ('c2c047b2c7a0f5ed2e0a3439551904f9b468fb8623deadd89d07842077a7abf4', 3729))),
            ('c14a46e92de10f2e9b138cf235b7bedef0b04793', (
                ('7a9358f482141d695e577a02631df18db23b0affe039ba6c50dce03f3dde83a0', 38829),
                ('c2c047b2c7a0f5ed2e0a3439551904f9b468fb8623deadd89d07842077a7abf4', 3729))),
            ('48b9423453335ac6f687aa8d0cb4355dc42f77ce', (
                ('042c2c6b474d9362f00694b2f67ad4d03690b1111dc3eaa75e3c67fb73e4aa60', 34355),
                ('c2c047b2c7a0f5ed2e0a3439551904f9b468fb8623deadd89d07842077a7abf4', 3729))),
            ('e559ef433e78275b27721786c6f25191239d3f6b', (
                ('7fc68d26560ec0f09cdcd722e8e8e8b9ec9bea345d1cb27ee7dc49c394913223', 34361),
                ('7653d6a037e41c66ae64b16173a091fbd66e12c6f57f5e16817356ebff970389', 3731))),
        ):
            with self.subTest(source=source):
                host, fixture = (dict(sha256=sha, size_bytes=size) for sha, size in files)
                producer = dict(source=source, host_source=host, fixture=fixture)
                verify_endurance_source(producer)
                with self.assertRaisesRegex(ValueError, 'reviewed endurance'):
                    verify_endurance_source(dict(producer, source='a' * 40))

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


class DarwinLifecycle(unittest.TestCase):
    def test_darwin_loader_rejects_a_different_probe_scope_before_using_artifacts(self):
        bundle = dict(schema_version=1, report_kind='ape-loaders', operation='build', status='pass')
        for probe in (True, False):
            with self.subTest(probe=probe), self.assertRaisesRegex(ValueError, 'loader probe scope differs'):
                verify_darwin_bundle(dict(bundle, controlled_probe=not probe), controlled_probe=probe)

    def test_darwin_supervisor_verifies_raw_process_group_retirement(self):
        with tempfile.TemporaryDirectory() as directory:
            capture = Path(directory) / 'command-capture'
            capture.mkdir()
            group = dict(runner_pid=30)
            for phase in ('before', 'after'):
                output, errors = (capture / f'group-{phase}.{stream}.log' for stream in ('stdout', 'stderr'))
                output.write_bytes(b'30 29 S\n42 42 Z\n')
                errors.write_bytes(b'')
                group[phase] = dict(argv=list(DARWIN_PS), exit_code=0,
                                    logs=dict(stdout=identity(output), stderr=identity(errors)))
            cleanup = dict(complete=True, retained_processes_before_cleanup=0, live_group_members_after=0,
                           group_sigkill_sent=False, group_signal_errno=None, scope='owned POSIX process group',
                           escaped_sessions_claimed=False, darwin_group=group)
            command = dict(exit_code=0, timed_out=False, supervisor_reason=None, supervisor_cleanup=cleanup,
                           cwd=directory, pid=42, parent_fstat_regular=[True] * 3, capture=dict(truncated=False))
            verify_darwin_command(command, Path)

            after = Path(group['after']['logs']['stdout']['path'])
            after.write_bytes(b'30 29 S\n42 42 Z\n43 42 S\n')
            group['after']['logs']['stdout'] = identity(after)
            with self.assertRaisesRegex(ValueError, 'originals do not establish native exit'):
                verify_darwin_command(command, Path)

    def test_replay_requires_complete_native_inventory_at_every_retirement_barrier(self):
        with tempfile.TemporaryDirectory() as directory:
            raw, progress, stdout = (Path(directory) / name for name in ('barriers', 'progress', 'stdout'))
            stdout.write_bytes(b'')
            identity = dict(process_id=42, owner_thread_id=2**35)
            ready = dict(identity, type='ready', phase='lifecycle', completed=0, requested=1,
                         application_id=0, at_ms=100, elapsed_ms=0)
            final = dict(ready, type='final', phase='complete', completed=1, at_ms=112, elapsed_ms=12)
            self.write_rows(progress, [ready, final])
            baseline = dict(identity, type='os-baseline', application_id=0,
                            source='XNU proc_info(PROC_PIDLISTFDS+PROC_PIDLISTTHREADIDS+PROC_PIDTASKINFO)',
                            handles=5, threads=1, file_descriptors=[0, 1, 2, 3, 4], native_thread_ids=[2**35],
                            rss_bytes=4096, cpu_microseconds=3)
            rows = []
            for app in range(1, 5):
                quiet = dict.fromkeys(QUIET + PERSISTENT + ('tokens', 'engine', 'stream_objects', 'backing_bytes'), 0)
                state = dict(quiet, **identity, application_id=app, application=2, application_reason=6,
                             exit_code=0, started=1, ledger=0, accepted=1, consumed=1)
                cycle = {key: value for key, value in baseline.items() if key != 'source'}
                start = 100 + (app - 1) * 3
                rows.extend([
                    dict(state, type='finished', lifecycle=0, root_settled=1, hooks=['beforeExit', 'exit'], at_ms=start + 1),
                    dict(state, type='quiescent', lifecycle=4, native_state=2, at_ms=start + 2),
                    dict(cycle, type='cycle', application_id=app, phase='warmup' if app < 4 else 'measured',
                         index=app if app < 4 else 1, outcome=3, elapsed_ms=3, cpu_microseconds=app),
                ])
                if app == 3:
                    rows.append(baseline)
            self.write_rows(raw, rows)
            result = verify_logs(raw, progress, stdout, 'lifecycle', 1, 0, 'Darwin')
            self.assertEqual(result['native_observations']['sample_count'], 5)

            invalid_records = [
                (-1, {'native_thread_ids': [41]}),
                (-1, {'file_descriptors': [0, 1, 2, 3, 3]}),
                (-1, {'file_descriptors': [0, 1, 2, 3], 'handles': 5}),
                (-1, {'cpu_microseconds': 1}),
                (-4, {'process_id': 41}),
                (2, {'native_thread_ids': []}),
            ]
            for index, invalid in invalid_records:
                with self.subTest(invalid=invalid):
                    broken = list(rows)
                    broken[index] = dict(broken[index], **invalid)
                    self.write_rows(raw, broken)
                    with self.assertRaisesRegex(ValueError, 'Darwin'):
                        verify_logs(raw, progress, stdout, 'lifecycle', 1, 0, 'Darwin')

    @staticmethod
    def write_rows(path, rows):
        path.write_text(''.join(json.dumps(row) + '\n' for row in rows), encoding='utf-8')


if __name__ == '__main__':
    unittest.main()
