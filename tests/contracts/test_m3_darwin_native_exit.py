# SPDX-License-Identifier: MIT
"""Guard the Darwin direct child's exit-reason observation."""
import ctypes
import errno
from pathlib import Path
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))

import m3_darwin_native_exit as native_exit
import m3_darwin_cryptex_diagnostic as cryptex


class DarwinNativeExit(unittest.TestCase):
    def test_records_the_packed_reason_while_the_exact_child_is_still_waitable(self):
        argv = ['/usr/sbin/chroot', '-u', '501', '-g', '20', '-G', '20', '/owned/root', '/node', '--version']
        events = []
        waitable = SimpleNamespace(si_pid=722, si_code=2, si_status=9)

        def waitid(kind, pid, flags):
            self.assertEqual((kind, pid, flags), (1, 722, 0x01000005))
            events.append('waitable')
            return waitable

        def proc_pidinfo(pid, flavor, arg, buffer, size):
            if flavor == 25:
                self.assertEqual((pid, arg, size), (722, 0, 24))
                events.append('exit reason')
                buffer.raw = bytes.fromhex('03000000 0201000000000000 4000000000000000 30000000')
                return 24
            self.assertEqual((pid, flavor, arg, size), (722, 13, 1, 64))
            events.append('child identity')
            buffer.raw = bytes.fromhex('d2020000 d1020000 d0020000 05000000 6e6f6465000000000000000000000000'
                                       '00000000 f5010000 14000000 f5010000 14000000 f5010000 14000000 00000000')
            return 64

        def waitpid(pid, flags):
            self.assertEqual((pid, flags), (722, 0))
            events.append('reaped')
            return pid, 9

        host = SimpleNamespace(P_PID=1, WEXITED=4, WNOHANG=1, WNOWAIT=0x01000000,
                               CLD_KILLED=2, CLD_DUMPED=3, CLD_EXITED=1,
                               posix_spawn=lambda *_args, **_kwargs: 722,
                               waitid=waitid, waitpid=waitpid, WIFSIGNALED=lambda status: status == 9,
                               WTERMSIG=lambda status: status, WIFEXITED=lambda status: status == 0)
        with patch.object(native_exit, 'os', host):
            observed = native_exit.observe(argv, {}, proc_pidinfo)
        self.assertEqual(events, ['waitable', 'exit reason', 'child identity', 'reaped'])
        self.assertEqual(observed, {'pid': 722, 'signal': 9, 'exit_code': None, 'observer_timeout': False,
                                    'reason': {'namespace': 3, 'code': 258, 'flags': 64, 'payload_size': 48},
                                    'identity': {'pid': 722, 'ppid': 721, 'node_name': True,
                                                 'uids': [501, 501, 501], 'gids': [20, 20, 20]}})

    def test_refused_exit_reason_still_reaps_and_records_actual_signal(self):
        waitable = SimpleNamespace(si_pid=722, si_code=2, si_status=9)
        host = SimpleNamespace(P_PID=1, WEXITED=4, WNOHANG=1, WNOWAIT=0x01000000,
                               CLD_KILLED=2, CLD_DUMPED=3, CLD_EXITED=1,
                               posix_spawn=Mock(return_value=722), waitid=Mock(return_value=waitable),
                               waitpid=Mock(return_value=(722, 9)), WIFSIGNALED=lambda status: status == 9,
                               WTERMSIG=lambda status: status)

        def refused(*_args):
            ctypes.set_errno(errno.EPERM)
            return 0

        with patch.object(native_exit, 'os', host):
            observed = native_exit.observe(['/usr/sbin/chroot'], {}, refused)
        host.waitpid.assert_called_once_with(722, 0)
        self.assertEqual(observed['signal'], 9)
        self.assertEqual(observed['reason'], {'returned_bytes': 0, 'errno': errno.EPERM})

    def test_exit_racing_the_timeout_signal_cannot_be_used_as_a_kernel_reason(self):
        waitable = SimpleNamespace(si_pid=722, si_code=2, si_status=9)
        host = SimpleNamespace(P_PID=1, WEXITED=4, WNOHANG=1, WNOWAIT=0x01000000,
                               CLD_KILLED=2, CLD_DUMPED=3, CLD_EXITED=1,
                               posix_spawn=Mock(return_value=722), waitid=Mock(side_effect=[None, waitable]),
                               kill=Mock(side_effect=ProcessLookupError), waitpid=Mock(return_value=(722, 9)),
                               WIFSIGNALED=lambda status: status == 9, WTERMSIG=lambda status: status)
        proc_pidinfo = Mock()
        with (patch.object(native_exit, 'os', host),
              patch.object(native_exit.signal, 'SIGKILL', 9, create=True),
              patch.object(native_exit.time, 'monotonic', side_effect=[0, 12, 12]),
              patch.object(native_exit.time, 'sleep')):
            observed = native_exit.observe(['/usr/sbin/chroot'], {}, proc_pidinfo)
        host.kill.assert_called_once_with(722, 9)
        host.waitpid.assert_called_once_with(722, 0)
        proc_pidinfo.assert_not_called()
        self.assertEqual(observed, {'pid': 722, 'signal': 9, 'exit_code': None,
                                    'observer_timeout': True, 'reason': None, 'identity': None})

    def test_observer_record_requires_a_complete_matching_raw_output_boundary(self):
        with tempfile.TemporaryDirectory() as temp:
            stdout = Path(temp) / 'stdout.log'
            stderr = Path(temp) / 'stderr.log'
            child_output = b'\xffnode\n'
            stdout.write_bytes(child_output + b'\nQAPLET_DARWIN_NATIVE_EXIT '
                               b'{"pid":722,"signal":9,"exit_code":null,"observer_timeout":false,'
                               b'"reason":{"namespace":2,"code":9,"flags":0,"payload_size":0},'
                               b'"stdout_bytes":6,"stderr_bytes":2}\n')
            stderr.write_bytes(b'\xfe\n')
            command = {'stdout_log': str(stdout), 'stderr_log': str(stderr), 'exit_code': 0,
                       'timed_out': False, 'supervisor_reason': None,
                       'supervisor_cleanup': {'complete': True}}
            observed = cryptex.read_native_exit(command)
            self.assertEqual(observed['stdout_bytes'], len(child_output))
            self.assertEqual(observed['reason'], {'namespace': 2, 'code': 9, 'flags': 0, 'payload_size': 0})
            self.assertFalse(observed['same_silent_sigkill'])
            stderr.write_bytes(b'\xfe')
            with self.assertRaisesRegex(ValueError, 'stream boundary'):
                cryptex.read_native_exit(command)

    def test_collect_only_runs_after_the_same_sigkill_and_keeps_scratch_when_retirement_is_unknown(self):
        for outcome in ('other-prior-exit', 'other-live-failure', 'ownership-incomplete', 'observer-incomplete',
                        'observed'):
            with self.subTest(outcome=outcome), tempfile.TemporaryDirectory() as temp:
                base = Path(temp).resolve()
                scratch, output = base / 'tmp', base / 'results' / 'diagnostic'
                scratch.mkdir()
                output.mkdir(parents=True)
                python = base / 'python3.13'
                python.touch()
                helper = Path(native_exit.__file__).resolve()
                root = []
                calls = []
                report = {'status': 'not_run', 'reason': None, 'acceptance_evidence': False, 'commands': {}}
                privilege = {'mode': 'sudo-drop', 'uid': 501, 'gid': 20}
                args = SimpleNamespace(target='darwin-arm64', runner='macos-15', scratch=scratch, lane=base / 'lane')

                def prior(_lane, _target, report, _deadline):
                    report['prior_root_node_version_sigkill'] = outcome != 'other-prior-exit'
                    return {}, privilege, {}

                def reject_image(_run, work, report, _deadline):
                    root.append(work)
                    raise ValueError('Unprotected installed boot group')

                def reject_live(_run, _args, _work, _root, _payload, _privilege, _lock, report, _deadline, **_):
                    code = 'mounted_runtime_unproven' if outcome == 'other-live-failure' else 'live_apfs_source_unproven'
                    report['reason'] = {'code': code}

                def stage(root, _target, _privilege, run_control, _deadline):
                    run_control('native-exit-cache-ownership', ['/usr/bin/sudo'])
                    return {'files': 2, 'bytes': 5}

                def capture(_output, _report, name, argv, _timeout):
                    calls.append(name)
                    logs = {stream: output / (name + '.' + stream) for stream in ('stdout', 'stderr')}
                    data = b''
                    if name == 'os-build':
                        data = b'ProductVersion: 15.8.2\n'
                    if name == 'native-exit-observer':
                        self.assertEqual(argv, ['/usr/bin/sudo', '-n', '--', str(python), '-I', '-B', '-S', str(helper),
                                                str(scratch), str(root[0] / 'native-exit-root'), '501', '20'])
                        data = (b'\nQAPLET_DARWIN_NATIVE_EXIT {"pid":722,"signal":9,"exit_code":null,'
                                b'"observer_timeout":false,"reason":{"returned_bytes":0,"errno":13},'
                                b'"stdout_bytes":0,"stderr_bytes":0}\n')
                    logs['stdout'].write_bytes(data)
                    logs['stderr'].touch()
                    complete = not ((name == 'native-exit-cache-ownership' and outcome == 'ownership-incomplete')
                                    or (name == 'native-exit-observer' and outcome == 'observer-incomplete'))
                    return {'stdout_log': str(logs['stdout']), 'stderr_log': str(logs['stderr']), 'exit_code': 0,
                            'timed_out': not complete, 'supervisor_reason': None,
                            'supervisor_cleanup': {'complete': complete}}

                lstat = Path.lstat

                def trusted_sources(path):
                    if path in (helper, python):
                        return SimpleNamespace(st_mode=stat.S_IFREG | 0o755, st_uid=501)
                    return lstat(path)

                with (patch.object(cryptex, 'os', SimpleNamespace(environ={'RUNNER_TEMP': str(scratch)})),
                      patch.object(cryptex, 'sys', SimpleNamespace(executable=str(python), version_info=(3, 13))),
                      patch.object(Path, 'lstat', trusted_sources),
                      patch.object(cryptex.node_oracle, 'measured_host', return_value={}),
                      patch.object(cryptex.node_oracle, 'require_native_host'),
                      patch.object(cryptex, 'prior_failure', side_effect=prior),
                      patch.object(cryptex, 'version_observed', return_value=True),
                      patch.object(cryptex, 'installed_image', side_effect=reject_image),
                      patch.object(cryptex, 'live_apfs_eligible', return_value=True),
                      patch.object(cryptex, 'diagnose_live_apfs', side_effect=reject_live),
                      patch.object(cryptex, 'stage_native_exit_runtime', side_effect=stage),
                      patch.object(cryptex, 'capture', side_effect=capture)):
                    cryptex.collect(args, output, report)
                self.assertIs(report['acceptance_evidence'], False)
                self.assertEqual(report['status'], 'not_run')
                if outcome in ('other-prior-exit', 'other-live-failure'):
                    self.assertNotIn('native_exit', report)
                    self.assertNotIn('native-exit-cache-ownership', calls)
                elif outcome == 'observed':
                    self.assertTrue(report['native_exit']['child']['same_silent_sigkill'])
                    self.assertEqual(report['reason']['code'], 'live_apfs_source_unproven')
                else:
                    self.assertEqual(report['native_exit']['status'], 'not_run')
                    self.assertEqual(report['reason']['code'], 'cleanup_unconfirmed')
                    self.assertEqual(report['retained_scratch'], str(root[0]))
                self.assertEqual(root[0].exists(), outcome.endswith('incomplete'))
                self.assertEqual('native-exit-observer' in calls, outcome in ('observer-incomplete', 'observed'))
