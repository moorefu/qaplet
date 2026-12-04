"""Guest watchdog limits and replay of actual 64 KiB SDK transport evidence."""
import argparse
from copy import deepcopy
from datetime import timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import arm64_guest
import sdk_guest
from core_gate import Evidence, stamp, verify_guest_transport, verify_sdk_64k_qemu_clock


class GuestCommandBudget(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('QAPLET_SDK_NATIVE_REPORT'), 'Actual supplied SDK native report required')
    def test_native_report_uses_the_declared_long_cycle_budget(self):
        report = json.loads(Path(os.environ['QAPLET_SDK_NATIVE_REPORT']).read_text(encoding='utf-8'))
        row = next(c for c in report['cases'] if c['case_id'] == 'qaplet-host.m2-process-js-cycles')
        self.assertEqual(row['timeout_seconds'], 300)
        self.assertEqual(row['commands'][0]['timeout_seconds'], 300)
        self.assertFalse(row['actual']['timed_out'])
        self.assertEqual(row['actual']['exit_code'], 0)
        self.assertEqual(row['actual']['stdout'], row['expected']['stdout'])
        ordinary = next(c for c in report['cases'] if c['case_id'] == 'qaplet-host.facts')
        self.assertLessEqual(ordinary['timeout_seconds'], 60)

    def test_actual_init_uses_long_budget_without_changing_ordinary_commands(self):
        commands = [{'case_id': 'long', 'argv': ['/payload/probe'], 'timeout_seconds': 300},
                    {'case_id': 'ordinary', 'argv': ['/payload/probe']}]
        script = arm64_guest.init_script({'commands': commands, 'files': [], 'page_size': 65536}, 'token', 60).decode()
        self.assertIn('timeout -s KILL 300 /payload/probe', script)
        self.assertIn('timeout -s KILL 60 /payload/probe', script)

    def test_explicit_m3_lifecycle_watchdog_does_not_extend_other_cases(self):
        command = {'case_id': 'm3-lifecycle-1000', 'argv': ['/payload/probe'], 'timeout_seconds': 3400}
        data = {'commands': [command], 'files': [], 'page_size': 65536}
        script = arm64_guest.init_script(data, 'token', 60, long_lifecycle=True).decode()
        self.assertIn('timeout -s KILL 3400 /payload/probe', script)
        with self.assertRaisesRegex(Exception, 'timeout'):
            arm64_guest.init_script(data, 'token', 60)
        for invalid in (dict(command, case_id='ordinary'), dict(command, timeout_seconds=3401)):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(Exception, 'timeout'):
                arm64_guest.init_script(dict(data, commands=[invalid]), 'token', 60, long_lifecycle=True)

    def test_authoritative_catalog_only_extends_the_long_cycle_commands(self):
        for page, cjs_timeout in ((4096, 180), (65536, 1800)):
            with self.subTest(page=page):
                commands = sdk_guest.catalog(page)
                explicit = {c['case_id']: c['timeout_seconds'] for c in commands if 'timeout_seconds' in c}
                self.assertEqual(explicit, {'qaplet-host.m2-process-js-cycles': 300, 'qaplet-host.m3-cjs': cjs_timeout})
        by_id = {command['case_id']: command for command in commands}
        process = by_id['qaplet-host.m2-process-js-cycles']
        self.assertIn('1000 actual create/spawn/reap/close/quiesce/destroy', process['expected_stdout'])
        self.assertIn('100 mixed binary IO/cancel/strict-error cycles', process['expected_stdout'])
        self.assertIn('--m3-cjs', by_id['qaplet-host.m3-cjs']['argv'])

    def test_sdk_guest_file_error_uses_guest_path_syntax(self):
        for page in (4096, 65536):
            with self.subTest(page=page):
                command = next(case for case in sdk_guest.catalog(page)
                               if case['case_id'] == 'qaplet-m2-example.file-error')
                self.assertEqual(command['argv'][-1], '/payload/sdk/missing.bin')

    def test_actual_sdk_64k_init_limits_the_extension_to_the_cjs_host(self):
        cjs = next(c for c in sdk_guest.catalog(65536) if c['case_id'] == 'qaplet-host.m3-cjs')
        ordinary = {'case_id': 'ordinary', 'argv': ['/payload/probe']}
        data = {'commands': [cjs, ordinary], 'files': [], 'page_size': 65536}
        script = arm64_guest.init_script(data, 'token', 60, sdk_64k=True).decode()
        self.assertIn('timeout -s KILL 1800 /payload/ape-aarch64.elf /payload/qaplet-host.com --m3-cjs /payload/sdk/modules/cjs-entry.cjs', script)
        self.assertIn('timeout -s KILL 60 /payload/probe', script)
        with self.assertRaisesRegex(Exception, 'timeout'):
            arm64_guest.init_script(data, 'token', 60)
        for invalid in (dict(cjs, case_id='ordinary'), dict(cjs, argv=['/payload/probe']),
                        dict(cjs, timeout_seconds=1200), dict(cjs, timeout_seconds=1801)):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(Exception, 'timeout'):
                arm64_guest.init_script(dict(data, commands=[invalid]), 'token', 60, sdk_64k=True)

    def test_consumer_requires_exact_sdk_64k_cjs_deadline(self):
        cjs = next(c for c in sdk_guest.catalog(65536) if c['case_id'] == 'qaplet-host.m3-cjs')
        case = {'case_id': cjs['case_id'], 'started_at': '2026-11-30T00:00:00Z',
                'finished_at': '2026-11-30T00:25:00Z', 'timeout_seconds': 1800}
        sdk_guest.verify_deadline(case, cjs)
        for invalid in (180, 1200, 1801, 1800.0):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(Exception, 'timeout'):
                sdk_guest.verify_deadline(dict(case, timeout_seconds=invalid), cjs)
        with self.assertRaisesRegex(Exception, 'exceeded deadline'):
            sdk_guest.verify_deadline(dict(case, finished_at='2026-11-30T00:30:01Z'), cjs)

    def test_consumer_checks_guest_watchdogs_when_clock_seed_differs_from_replay(self):
        cjs = next(c for c in sdk_guest.catalog(65536) if c['case_id'] == 'qaplet-host.m3-cjs')
        data = {'commands': [cjs], 'files': [], 'page_size': 65536}
        with patch('arm64_guest.now', return_value='2026-11-30T00:00:00Z'):
            original = arm64_guest.init_script(data, 'token', 60, sdk_64k=True)
        with patch('arm64_guest.now', return_value='2026-11-30T00:18:00Z'):
            sdk_guest.verify_64k_init(original, data, 'token')
            altered = original.replace(b'timeout -s KILL 1800 ', b'timeout -s KILL 1801 ')
            with self.assertRaisesRegex(Exception, 'init differs'):
                sdk_guest.verify_64k_init(altered, data, 'token')

    def test_consumer_rejects_clock_seed_moved_into_multiline_argv(self):
        cjs = next(c for c in sdk_guest.catalog(65536) if c['case_id'] == 'qaplet-host.m3-cjs')
        ordinary = {'case_id': 'ordinary', 'argv': ['/payload/probe', 'first\n\nlast']}
        data = {'commands': [cjs, ordinary], 'files': [], 'page_size': 65536}
        script = arm64_guest.init_script(data, 'token', 60, sdk_64k=True)
        lines = script.splitlines(keepends=True)
        clock_seed = next(index for index, line in enumerate(lines) if b'date -u -s' in line)
        empty_argument_line = lines.index(b'\n')
        lines[clock_seed], lines[empty_argument_line] = lines[empty_argument_line], lines[clock_seed]
        with self.assertRaisesRegex(ValueError, 'init differs'):
            sdk_guest.verify_64k_init(b''.join(lines), data, 'token')

    def test_invalid_explicit_budget_is_refused_before_inputs_or_execution(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            payload = root / 'probe'
            payload.write_bytes(b'payload')
            for invalid in (0, 301, True, '300', 1.5):
                value = {'schema_version': 1, 'page_size': 65536,
                         'files': [{'path': str(payload), 'guest_path': '/payload/probe',
                                    'sha256': hashlib.sha256(payload.read_bytes()).hexdigest()}],
                         'commands': [{'case_id': 'probe', 'argv': ['/payload/probe'],
                                       'expected_exit_code': 0, 'timeout_seconds': invalid}]}
                manifest = root / 'manifest.json'
                manifest.write_text(json.dumps(value), encoding='utf-8')
                with self.subTest(invalid=invalid), self.assertRaisesRegex(Exception, 'timeout'):
                    arm64_guest.manifest(argparse.Namespace(manifest=manifest, page_size=65536))

    def test_consumer_rejects_inflated_budget_and_real_deadline_overrun(self):
        expected = next(c for c in sdk_guest.catalog(65536) if c['case_id'] == 'qaplet-host.m2-process-js-cycles')
        case = {'case_id': expected['case_id'], 'started_at': '2026-11-06T00:00:00Z',
                'finished_at': '2026-11-06T00:02:51Z', 'timeout_seconds': 300}
        sdk_guest.verify_deadline(case, expected)
        for invalid in (301, 299, True):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(Exception, 'timeout'):
                sdk_guest.verify_deadline(dict(case, timeout_seconds=invalid), expected)
        with self.assertRaisesRegex(Exception, 'exceeded deadline'):
            sdk_guest.verify_deadline(dict(case, finished_at='2026-11-06T00:05:01Z'), expected)
        with self.assertRaisesRegex(Exception, 'timeout'):
            sdk_guest.verify_deadline(dict(case, timeout_seconds=300), {'case_id': 'ordinary'})


    @unittest.skipUnless(sys.platform == 'linux', 'Guest init requires a POSIX shell')
    def test_sdk_64k_execution_ends_before_output_capture(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            command = {'case_id': 'probe', 'argv': ['/payload/probe'], 'timeout_seconds': 1}
            data = {'commands': [command], 'files': [], 'page_size': 65536}
            original = arm64_guest.init_script(data, 'token', 60, sdk_64k=True).decode()
            script = root / 'init'
            script.write_text(original.replace('/tmp/', temporary + '/')
                .replace('/bin/busybox', str(root / 'busybox'))
                .replace('/usr/bin/getconf', str(root / 'getconf'))
                .replace('/proc/uptime', str(root / 'uptime'))
                .replace('/dev/vport0p1', str(root / 'journal'))
                .replace('sha256sum /init', 'sha256sum ' + str(script)), encoding='utf-8')
            busybox = root / 'busybox'
            busybox.write_text("""#!/bin/sh
case "$1" in
    date) cat "$FIXTURE_ROOT/utc";;
    mount|ln|ip|poweroff) ;;
    cat)
        if [ "$2" = /sys/class/virtio-ports/vport0p1/name ]; then
            printf 'org.qaplet.evidence\\n'
        else
            exec cat "$2"
        fi;;
    uname) if [ "$2" = -m ]; then echo aarch64; else echo Linux; fi;;
    awk) echo 64;;
    timeout)
        [ "$2 $3 $4 $5" = '-s KILL 1 /payload/probe' ] || exit 127
        printf '20.25 0.00\\n' >"$FIXTURE_ROOT/uptime"
        printf '2026-11-30T00:00:00Z\\n' >"$FIXTURE_ROOT/utc"
        printf 'fixture\\n';;
    base64)
        printf '22.25 0.00\\n' >"$FIXTURE_ROOT/uptime"
        printf '2026-11-30T00:00:02Z\\n' >"$FIXTURE_ROOT/utc"
        exec base64 "$2";;
    *) exec "$@";;
esac
""", encoding="utf-8")
            busybox.chmod(0o755)
            getconf = root / 'getconf'
            getconf.write_text('#!/bin/sh\necho 65536\n', encoding='utf-8')
            getconf.chmod(0o755)
            (root / 'uptime').write_text('20.00 0.00\n', encoding='utf-8')
            (root / 'utc').write_text('2026-11-30T00:00:00Z\n', encoding='utf-8')
            process = subprocess.run(['/bin/sh', script], capture_output=True, text=True,
                                     env={**os.environ, 'FIXTURE_ROOT': temporary}, check=True)
            self.assertIn('token CASE probe START 2026-11-30T00:00:00Z', process.stdout)
            journal = (root / 'journal').read_text(encoding='utf-8')
            records = dict(line.split(' ', 4)[3:] for line in journal.splitlines()
                           if line.startswith('token CASE probe '))
            self.assertEqual(records['UPTIME'], '20.00 20.25')
            self.assertEqual(records['EXIT'], '0')
            self.assertEqual(records['STDOUT'], 'Zml4dHVyZQo=')
            self.assertEqual((root / 'utc').read_text(encoding='utf-8').strip(), '2026-11-30T00:00:02Z')
            sdk_guest.verify_deadline({'case_id': 'probe', 'started_at': records['START'],
                                       'finished_at': records['END'], 'timeout_seconds': 1}, command)


    def test_sdk_64k_consumer_uses_subsecond_execution_deadline(self):
        case = {'case_id': 'probe', 'started_at': '2026-11-30T00:00:00Z',
                'finished_at': '2026-11-30T00:00:01Z', 'timeout_seconds': 1}
        expected = {'timeout_seconds': 1}
        forward_utc = dict(case, elapsed_centiseconds=100, finished_at='2026-11-30T00:00:10Z')
        self.assertEqual(sdk_guest.verify_deadline(forward_utc, expected), 1)
        self.assertEqual(sdk_guest.verify_deadline(dict(case, elapsed_centiseconds=100), expected), 1)
        with self.assertRaisesRegex(ValueError, 'exceeded deadline: probe'):
            sdk_guest.verify_deadline(dict(case, elapsed_centiseconds=101), expected)
        for invalid in (None, True, 1.0, '1', -1):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, 'elapsed time is malformed'):
                sdk_guest.verify_deadline(dict(case, elapsed_centiseconds=invalid), expected)



class Sdk64kOuterClock(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.evidence = Evidence({}, self.root)
        self.report = {'report_id': 'f68bda8e-629a-4e71-b513-2fe52c59043d',
                       'started_at': '2026-11-30T00:00:00+00:00',
                       'finished_at': '2026-11-30T00:17:00+00:00'}
        self.command = {'started_at': '2026-11-30T00:00:01+00:00',
                        'finished_at': '2026-11-30T00:16:33.639344+00:00',
                        'elapsed_seconds': 947.990595801}
        self.clock = {'report_id': self.report['report_id'], 'started_at': self.command['started_at'],
                      'finished_at': self.command['finished_at'], 'started_monotonic_ns': 2000000000000,
                      'finished_monotonic_ns': 2947990595801}

    def original(self):
        raw = json.dumps(self.clock).encode('utf-8')
        path = self.root / 'qemu-clock.json'
        path.write_bytes(raw)
        return {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest(), 'size_bytes': len(raw)}

    def test_replay_accepts_independently_recorded_clocks_with_forward_utc_drift(self):
        verify_sdk_64k_qemu_clock(self.evidence, self.report, self.command, self.original())

    def test_replay_rejects_forged_elapsed_within_watchdog_for_four_second_run(self):
        self.command['finished_at'] = self.clock['finished_at'] = '2026-11-30T00:00:05+00:00'
        self.clock['finished_monotonic_ns'] = self.clock['started_monotonic_ns'] + 4_000_000_000
        verify_sdk_64k_qemu_clock(self.evidence, self.report, dict(self.command, elapsed_seconds=4), self.original())
        with self.assertRaisesRegex(ValueError, 'monotonic elapsed time differs from clock original'):
            verify_sdk_64k_qemu_clock(self.evidence, self.report, dict(self.command, elapsed_seconds=1799), self.original())

    def test_replay_requires_raw_monotonic_endpoints_within_exact_watchdog(self):
        start_ns = self.clock['started_monotonic_ns']
        self.clock['finished_monotonic_ns'] = start_ns + 2_400_000_000_000
        command = dict(self.command, elapsed_seconds=2400)
        verify_sdk_64k_qemu_clock(self.evidence, self.report, command, self.original())
        for end_ns in (None, True, '2947990595801', start_ns, start_ns - 1, start_ns + 2_400_000_000_001):
            with self.subTest(end_ns=end_ns), self.assertRaisesRegex(ValueError, 'monotonic interval'):
                self.clock['finished_monotonic_ns'] = end_ns
                verify_sdk_64k_qemu_clock(self.evidence, self.report, command, self.original())

    def test_replay_requires_exact_reported_utc_endpoints(self):
        self.command['started_at'] = '2026-11-30T00:00:01Z'
        with self.assertRaisesRegex(ValueError, 'UTC endpoints differ from clock original'):
            verify_sdk_64k_qemu_clock(self.evidence, self.report, self.command, self.original())

    def test_replay_requires_bound_utc_interval_inside_host_report(self):
        for field in ('started_at', 'finished_at'):
            shifted = (stamp(self.command[field]) + timedelta(days=100)).isoformat()
            self.command[field] = self.clock[field] = shifted
        with self.assertRaisesRegex(ValueError, 'QEMU interval is outside the host report'):
            verify_sdk_64k_qemu_clock(self.evidence, self.report, self.command, self.original())

    def test_replay_requires_hashed_clock_original(self):
        original = self.original()
        for incomplete in (None, {'path': original['path']}, dict(original, size_bytes=True)):
            with self.subTest(incomplete=incomplete), self.assertRaisesRegex(ValueError, 'clock original identity'):
                verify_sdk_64k_qemu_clock(self.evidence, self.report, self.command, incomplete)
        Path(original['path']).write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'SHA-256/size mismatch'):
            verify_sdk_64k_qemu_clock(self.evidence, self.report, self.command, original)

    def test_replay_rejects_clock_original_from_another_report(self):
        self.clock['report_id'] = '23b41022-2055-4a1f-97a2-84c96ed00279'
        with self.assertRaisesRegex(ValueError, 'clock original differs from host report identity'):
            verify_sdk_64k_qemu_clock(self.evidence, self.report, self.command, self.original())


@unittest.skipUnless(os.environ.get('QAPLET_SDK_64K_GUEST_REPORT'), 'Actual SDK 64 KiB guest report required')
class ActualSdk64kGuestTransport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guest = Evidence({}, ROOT).report(os.environ['QAPLET_SDK_64K_GUEST_REPORT'], 'arm64-guest')
        verify_guest_transport(Evidence({}, ROOT), cls.guest, {}, sdk_64k=True)

    def test_replay_rejects_qemu_wall_interval_overrun(self):
        report = deepcopy(self.guest)
        qemu = next(command for command in report['commands'] if '-accel' in command['argv'])
        qemu['finished_at'] = (stamp(qemu['started_at']) + timedelta(seconds=qemu['timeout_seconds'] + 2)).isoformat()
        with self.assertRaisesRegex(ValueError, 'QEMU interval exceeded'):
            verify_guest_transport(Evidence({}, ROOT), report, {}, sdk_64k=True)

    def test_replay_does_not_mix_previous_and_current_sdk_64k_watchdogs(self):
        evidence = Evidence({}, ROOT)
        report = deepcopy(self.guest)
        qemu = next(command for command in report['commands'] if '-accel' in command['argv'])
        qemu['timeout_seconds'] = {1800: 2400, 2400: 1800}[qemu['timeout_seconds']]
        with self.assertRaisesRegex(ValueError, 'exact suite watchdog'):
            verify_guest_transport(evidence, report, {}, sdk_64k=True)

        report = deepcopy(self.guest)
        cjs = next(case for case in report['cases'] if case['case_id'] == 'qaplet-host.m3-cjs')
        cjs['timeout_seconds'] = {1200: 1800, 1800: 1200}[cjs['timeout_seconds']]
        with self.assertRaisesRegex(ValueError, 'exact CJS Host deadline'):
            verify_guest_transport(evidence, report, {}, sdk_64k=True)

    def test_replay_rejects_extended_watchdog_for_another_invocation(self):
        report = deepcopy(self.guest)
        cjs = next(case for case in report['cases'] if case['case_id'] == 'qaplet-host.m3-cjs')
        cjs['argv'][-1] = '/payload/another-entry.cjs'
        with self.assertRaisesRegex(ValueError, 'exact CJS Host deadline'):
            verify_guest_transport(Evidence({}, ROOT), report, {}, sdk_64k=True)

    def test_replay_rejects_qemu_interval_outside_host_report(self):
        report = deepcopy(self.guest)
        qemu = next(command for command in report['commands'] if '-accel' in command['argv'])
        for field in ('started_at', 'finished_at'):
            qemu[field] = (stamp(qemu[field]) + timedelta(days=100)).isoformat()
        with self.assertRaisesRegex(ValueError, 'QEMU interval is outside the host report'):
            verify_guest_transport(Evidence({}, ROOT), report, {}, sdk_64k=True)

    def test_replay_rejects_bounded_monotonic_elapsed_inconsistent_with_clock_original(self):
        report = deepcopy(self.guest)
        qemu = next(command for command in report['commands'] if '-accel' in command['argv'])
        qemu['elapsed_seconds'] = 1799 if qemu['elapsed_seconds'] != 1799 else 4
        with self.assertRaisesRegex(ValueError, 'QEMU monotonic elapsed time differs from clock original'):
            verify_guest_transport(Evidence({}, ROOT), report, {}, sdk_64k=True)

    def test_replay_rejects_clock_original_removed_from_actual_transport(self):
        report = deepcopy(self.guest)
        del report['qemu']['clock']
        with self.assertRaisesRegex(ValueError, 'QEMU clock original identity'):
            verify_guest_transport(Evidence({}, ROOT), report, {}, sdk_64k=True)

    def test_replay_requires_finite_bounded_qemu_monotonic_elapsed(self):
        for elapsed in (None, float('nan'), -1, 1802):
            with self.subTest(elapsed=elapsed):
                report = deepcopy(self.guest)
                qemu = next(command for command in report['commands'] if '-accel' in command['argv'])
                if elapsed is None:
                    qemu.pop('elapsed_seconds', None)
                else:
                    qemu['elapsed_seconds'] = elapsed
                with self.assertRaisesRegex(ValueError, 'QEMU monotonic elapsed'):
                    verify_guest_transport(Evidence({}, ROOT), report, {}, sdk_64k=True)

    def test_sdk_64k_rejects_previous_runner_identities(self):
        report = deepcopy(self.guest)
        for runner in (PREVIOUS_RUNNER, PRE_CLOCK_RUNNER):
            with self.subTest(runner=runner), self.assertRaisesRegex(ValueError, 'runner source differs from current protocol'):
                report['source']['runner'].update(runner)
                verify_guest_transport(Evidence({}, ROOT), report, {}, sdk_64k=True)

    def test_replay_rejects_a_different_init_even_with_matching_sidecar_identity(self):
        report = deepcopy(self.guest)
        original = Evidence({}, ROOT).read(report['qemu']['init'])
        changed = re.sub(rb"(?m)(^/bin/busybox date -u -s ')[^']+", rb"\g<1>2000-01-01 00:00:00", original, count=1)
        self.assertNotEqual(changed, original)
        with tempfile.TemporaryDirectory() as temporary:
            sidecar = Path(temporary) / 'init'
            sidecar.write_bytes(changed)
            report['qemu']['init'] = {
                'path': str(sidecar), 'sha256': hashlib.sha256(changed).hexdigest(), 'size_bytes': len(changed)}
            with self.assertRaisesRegex(ValueError, 'booted /init'):
                verify_guest_transport(Evidence({}, ROOT), report, {}, sdk_64k=True)

    def test_replay_binds_deadline_to_complete_guest_uptime_original(self):
        case = self.guest['cases'][0]
        if 'elapsed_centiseconds' not in case:
            self.skipTest('Historical SDK journal uses UTC case endpoints')
        token = ('QAPLET_' + self.guest['report_id'].replace('-', '')).encode()
        prefix = token + f" CASE {case['case_id']} UPTIME ".encode()
        original = Evidence({}, ROOT).read(self.guest['qemu']['protocol']['log'])
        body = original.rpartition(token + b' JOURNAL ')[0]
        row = next(line for line in body.splitlines(keepends=True) if line.startswith(prefix))
        timeout = case['timeout_seconds']
        for name, replacement, claim, reason in (
            ('missing', b'', None, 'Incomplete actual guest command'),
            ('duplicate', row + row, None, 'Duplicate serial case field'),
            ('malformed', prefix + b'1.00 nope\n', None, 'Malformed guest command uptime'),
            ('reversed', prefix + b'1.00 0.99\n', None, 'Guest command uptime is reversed'),
            ('mismatch', row, case['elapsed_centiseconds'] + 1, 'differs from sealed journal'),
            ('late-success', prefix + f'0.00 {timeout}.01\n'.encode(), timeout * 100 + 1, 'exceeded deadline'),
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                changed = body.replace(row, replacement, 1)
                raw = changed + token + f' JOURNAL {len(changed)} {hashlib.sha256(changed).hexdigest()}\n'.encode()
                report = deepcopy(self.guest)
                if claim is not None:
                    report['cases'][0]['elapsed_centiseconds'] = claim
                journal = report['qemu']['protocol']['log']
                journal.update(sha256=hashlib.sha256(raw).hexdigest(), size_bytes=len(raw))
                for row_case in report['cases']:
                    row_case['protocol_log'] = journal
                mapped = Path(temporary) / 'qemu-evidence.log'
                mapped.write_bytes(raw)
                evidence = Evidence({'path_mappings': [{'source': journal['path'], 'root': mapped}]}, ROOT)
                with self.assertRaisesRegex(ValueError, reason):
                    verify_guest_transport(evidence, report, {}, sdk_64k=True)

    def test_replay_requires_exactly_one_init_observation_in_the_sealed_journal(self):
        token = ('QAPLET_' + self.guest['report_id'].replace('-', '')).encode()
        original = Evidence({}, ROOT).read(self.guest['qemu']['protocol']['log'])
        body = original.rpartition(token + b' JOURNAL ')[0]
        header, _, remaining = body.partition(b'\n')
        self.assertTrue(header.startswith(token + b' INIT_SHA256 '), header)
        for name, changed in (('missing', remaining), ('duplicate', header + b'\n' + body)):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                seal = f' JOURNAL {len(changed)} {hashlib.sha256(changed).hexdigest()}\n'.encode()
                raw = changed + token + seal
                report = deepcopy(self.guest)
                journal = report['qemu']['protocol']['log']
                journal.update(sha256=hashlib.sha256(raw).hexdigest(), size_bytes=len(raw))
                for case in report['cases']:
                    case['protocol_log'] = journal
                replacement = Path(temporary) / 'qemu-evidence.log'
                replacement.write_bytes(raw)
                evidence = Evidence({'path_mappings': [{'source': journal['path'], 'root': replacement}]}, ROOT)
                with self.assertRaisesRegex(ValueError, 'booted /init'):
                    verify_guest_transport(evidence, report, {}, sdk_64k=True)


    def test_replay_requires_sequential_guest_uptime_and_manifest_order(self):
        if len(self.guest['cases']) < 3 or 'elapsed_centiseconds' not in self.guest['cases'][0]:
            self.skipTest('Three timed SDK guest commands required')
        token = ('QAPLET_' + self.guest['report_id'].replace('-', '')).encode()
        body = Evidence({}, ROOT).read(self.guest['qemu']['protocol']['log']).rpartition(token + b' JOURNAL ')[0]
        second, third = self.guest['cases'][1:3]

        def rows(case):
            prefix = token + f" CASE {case['case_id']} ".encode()
            return b''.join(line for line in body.splitlines(keepends=True) if line.startswith(prefix))

        second_rows, third_rows = rows(second), rows(third)
        prior_finish = re.search(rb' UPTIME [0-9.]+ ([0-9.]+)\n', second_rows)[1]
        previous = int(prior_finish.replace(b'.', b''))
        original = next(line for line in third_rows.splitlines(keepends=True) if b' UPTIME ' in line)
        prefix = original.split(b' UPTIME ')[0] + b' UPTIME '

        def sample(ticks):
            return f'{ticks // 100}.{ticks % 100:02}'.encode()

        def substitute(start):
            row = prefix + sample(start) + b' ' + sample(start + third['elapsed_centiseconds']) + b'\n'
            return body.replace(original, row, 1)

        for changed, reason in (
            (substitute(previous), None),
            (substitute(previous - 1), 'guest command uptime overlaps its predecessor'),
            (body.replace(second_rows + third_rows, third_rows + second_rows, 1), 'journal command order'),
        ):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as temporary:
                raw = changed + token + f' JOURNAL {len(changed)} {hashlib.sha256(changed).hexdigest()}\n'.encode()
                report = deepcopy(self.guest)
                journal = report['qemu']['protocol']['log']
                journal.update(sha256=hashlib.sha256(raw).hexdigest(), size_bytes=len(raw))
                for case in report['cases']:
                    case['protocol_log'] = journal
                replacement = Path(temporary) / 'qemu-evidence.log'
                replacement.write_bytes(raw)
                evidence = Evidence({'path_mappings': [{'source': journal['path'], 'root': replacement}]}, ROOT)
                if reason is None:
                    verify_guest_transport(evidence, report, {}, sdk_64k=True)
                else:
                    with self.assertRaisesRegex(ValueError, reason):
                        verify_guest_transport(evidence, report, {}, sdk_64k=True)

PREVIOUS_RUNNER = {
    'sha256': 'a5b68cac3da51a77317e5539d6d15548c6ca6f42fc7f7ebd09798d00d61f6716',
    'size_bytes': 32998,
}
PRE_CLOCK_RUNNER = {
    'sha256': '3981d7f43e34a4b294fc58467834d4242ed311f2dc6e90f49f8ce237ba957c20',
    'size_bytes': 33916,
}


@unittest.skipUnless(os.environ.get('QAPLET_STANDALONE_LIFECYCLE_GUEST_REPORT'),
                     'Actual standalone lifecycle guest report required')
class ActualStandaloneLifecycleGuestTransport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guest = Evidence({}, ROOT).report(os.environ['QAPLET_STANDALONE_LIFECYCLE_GUEST_REPORT'], 'arm64-guest')
        verify_guest_transport(Evidence({}, ROOT), cls.guest, {}, long_lifecycle=True)

    def test_replay_admits_exact_previous_runner_for_standalone_lifecycle(self):
        report = deepcopy(self.guest)
        for runner in (PREVIOUS_RUNNER, PRE_CLOCK_RUNNER):
            with self.subTest(runner=runner):
                report['source']['runner'].update(runner)
                verify_guest_transport(Evidence({}, ROOT), report, {}, long_lifecycle=True)

        for runner in (dict(PREVIOUS_RUNNER, size_bytes=32999), dict(PRE_CLOCK_RUNNER, size_bytes=33917), {
                'sha256': '34011510fde58b8ab0eb1d8bf802491231fa05cca6ee3319e658c522b37de87f',
                'size_bytes': 31332}):
            with self.subTest(runner=runner):
                report['source']['runner'].update(runner)
                with self.assertRaisesRegex(ValueError, 'runner source differs from current protocol'):
                    verify_guest_transport(Evidence({}, ROOT), report, {}, long_lifecycle=True)
