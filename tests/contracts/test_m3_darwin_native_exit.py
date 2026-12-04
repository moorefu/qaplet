# SPDX-License-Identifier: MIT
"""Guard the Darwin direct child's exit-reason observation."""
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))

import m3_darwin_native_exit as native_exit
import m3_darwin_cryptex_diagnostic as cryptex


def observer_receipt(observation):
    return native_exit.RECORD + json.dumps(observation).encode('ascii') + b'\n'


CHILD = {'pid': 722, 'signal': 9, 'exit_code': None, 'observer_timeout': False,
         'reason': {'returned_bytes': 0, 'errno': errno.EPERM},
         'identity': {'returned_bytes': 0, 'errno': errno.EPERM},
         'dropped_node_image_observed': False, 'stdout_bytes': 0, 'stderr_bytes': 0}
NODE = {'pid': 722, 'ppid': 721, 'node_name': True, 'uids': [501, 501, 501], 'gids': [20, 20, 20]}
KERNEL = {'namespace': 2, 'code': 9, 'flags': 0, 'payload_size': 0}
PRIVILEGE = {'mode': 'sudo-drop', 'uid': 501, 'gid': 20}
SIGNING = {'namespace': 3, 'code': 1, 'flags': 66, 'payload_size': 1072}
SIGNING_BASIC = bytes.fromhex('03000000 0100000000000000 4200000000000000 30040000')
# Synthetic byte layout for the 1,072-byte reason observed on both R62 hosts.
SIGNING_KCDATA = (
    bytes.fromhex('0009a253 00000000 8000000000000000'
                  '02100000 00040000 8000000000000000')
    + b'Signature validation failed\0'.ljust(1024, b'\0')
    + bytes.fromhex('ed5891f1 00000000 0000000000000000')
)


class DarwinNativeExit(unittest.TestCase):
    @unittest.skipUnless(hasattr(os, 'O_NOFOLLOW'), 'requires POSIX file and directory permissions')
    def test_native_exit_script_is_a_private_copy_of_the_exact_checked_in_file(self):
        known = b'print("the checked-in observer")\n'
        commit = '4' * 40
        blob_id = hashlib.sha1(b'blob 33\0' + known).hexdigest()
        for outcome in ('staged', 'different-bytes', 'symlink', 'existing-destination'):
            with self.subTest(outcome=outcome), tempfile.TemporaryDirectory() as temp:
                base = Path(temp).resolve()
                checkout, work = base / 'checkout', base / 'm3-cryptex-test'
                source = checkout / 'scripts' / 'm3_darwin_native_exit.py'
                source.parent.mkdir(parents=True)
                work.mkdir(mode=0o700)
                if outcome == 'symlink':
                    alternate = source.with_suffix('.other')
                    alternate.write_bytes(known)
                    source.symlink_to(alternate.name)
                else:
                    source.write_bytes(known if outcome != 'different-bytes' else b'A' * len(known))
                    source.chmod(0o664)
                destination = work / source.name
                if outcome == 'existing-destination':
                    destination.write_bytes(b'preserve me')
                observed = {}

                def git(argv, *, timeout, **_kwargs):
                    self.assertEqual(argv[:4], ['/usr/bin/git', '--no-replace-objects', '-C', str(checkout)])
                    head = argv[4:] == ['rev-parse', 'HEAD']
                    self.assertEqual(timeout, 20 if head else 5)
                    output = {('rev-parse', 'HEAD'): (commit + '\n').encode(),
                              ('ls-tree', commit, '--', 'scripts/m3_darwin_native_exit.py'):
                                  f'100644 blob {blob_id}\tscripts/m3_darwin_native_exit.py\n'.encode(),
                              ('cat-file', 'blob', blob_id): known}[tuple(argv[4:])]
                    return SimpleNamespace(returncode=0, stdout=output)

                with patch.object(cryptex.subprocess, 'run', side_effect=git):
                    args = (source, work, os.getuid(), commit, observed, time.monotonic() + 30)
                    if outcome == 'staged':
                        self.assertEqual(cryptex.stage_native_exit_observer(*args), destination)
                    else:
                        with self.assertRaises((OSError, ValueError)):
                            cryptex.stage_native_exit_observer(*args)
                if outcome == 'staged':
                    self.assertEqual(destination.read_bytes(), known)
                    self.assertEqual(stat.S_IMODE(destination.lstat().st_mode), 0o400)
                    self.assertEqual(destination.lstat().st_uid, os.getuid())
                    self.assertEqual(stat.S_IMODE(source.lstat().st_mode), 0o664)
                elif outcome == 'existing-destination':
                    self.assertEqual(destination.read_bytes(), b'preserve me')
                else:
                    self.assertFalse(destination.exists())

    def test_stock_wait_preserves_the_terminal_event_for_the_exact_child(self):
        def libc_waitid(kind, pid, buffer, flags):
            self.assertEqual((kind, pid, flags), (1, 722, 0x25))
            ctypes.memmove(buffer, bytes.fromhex('14000000 00000000 02000000 d2020000 f5010000 09000000')
                           + bytes(80), 104)
            return 0

        waitid = Mock(side_effect=libc_waitid)
        host = SimpleNamespace(posix_spawn=Mock(return_value=722), waitpid=Mock(return_value=(722, 9)),
                               WIFSIGNALED=lambda status: status == 9, WTERMSIG=lambda status: status,
                               uname=lambda: SimpleNamespace(machine='arm64'))
        proc_pidinfo = Mock(return_value=0)
        with (patch.object(native_exit, 'os', host), patch.object(native_exit.sys, 'platform', 'darwin'),
              patch.object(native_exit.ctypes, 'CDLL', return_value=SimpleNamespace(waitid=waitid))):
            observed = native_exit.observe(['/usr/sbin/chroot'], {}, proc_pidinfo)
        self.assertEqual((observed['pid'], observed['signal'], observed['observer_timeout']), (722, 9, False))
        self.assertEqual([call.args[:3] for call in proc_pidinfo.call_args_list], [(722, 25, 0), (722, 13, 1)])
        host.waitpid.assert_called_once_with(722, 0)

    def test_stock_wait_refuses_unsupported_abi_and_unrelated_events(self):
        for outcome in ('unsupported-machine', 'invalid-pid', 'other-child', 'unexpected-code'):
            with self.subTest(outcome=outcome):
                def libc_waitid(kind, pid, buffer, flags):
                    self.assertEqual((kind, pid, flags), (1, 722, 0x25))
                    record = (20, 0, 19 if outcome == 'unexpected-code' else 2,
                              723 if outcome == 'other-child' else 722, 501, 9)
                    data = b''.join(value.to_bytes(4, 'little') for value in record) + bytes(80)
                    ctypes.memmove(buffer, data, len(data))
                    return 0

                waitid = Mock(side_effect=libc_waitid)
                host = SimpleNamespace(posix_spawn=Mock(return_value=0 if outcome == 'invalid-pid' else 722),
                                       waitpid=Mock(), kill=Mock(), uname=lambda: SimpleNamespace(
                                           machine='i386' if outcome == 'unsupported-machine' else 'x86_64'))
                expected = {'unsupported-machine': 'Unsupported Darwin waitid ABI',
                            'invalid-pid': 'Expected a positive Darwin child PID'}.get(
                                outcome, 'Unexpected Darwin waitid event for the direct child')
                proc_pidinfo = Mock()
                with (patch.object(native_exit, 'os', host), patch.object(native_exit.sys, 'platform', 'darwin'),
                      patch.object(native_exit.ctypes, 'CDLL', return_value=SimpleNamespace(waitid=waitid)),
                      self.assertRaisesRegex(ValueError, expected)):
                    native_exit.observe(['/usr/sbin/chroot'], {}, proc_pidinfo)
                if outcome == 'unsupported-machine':
                    host.posix_spawn.assert_not_called()
                if outcome in ('unsupported-machine', 'invalid-pid'):
                    waitid.assert_not_called()
                host.waitpid.assert_not_called()
                host.kill.assert_not_called()
                proc_pidinfo.assert_not_called()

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
                buffer.raw = SIGNING_BASIC
                return 24
            if flavor == 24:
                self.assertEqual((pid, arg, size), (722, 0, 32))
                self.assertEqual(buffer.raw[:24], bytes.fromhex(
                    '00000000 0000000000000000 0000000000000000 30040000'))
                payload_address = int.from_bytes(buffer.raw[24:], 'little')
                self.assertGreater(payload_address, 0)
                ctypes.memmove(payload_address, SIGNING_KCDATA, len(SIGNING_KCDATA))
                buffer.raw = SIGNING_BASIC + buffer.raw[24:]
                events.append('exit reason payload')
                return 32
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
        self.assertEqual(events, ['waitable', 'exit reason', 'exit reason payload', 'child identity', 'reaped'])
        self.assertEqual(observed, {'pid': 722, 'signal': 9, 'exit_code': None, 'observer_timeout': False,
                                    'reason': dict(SIGNING, payload={'status': 'captured',
                                                                     'kcdata_hex': SIGNING_KCDATA.hex()}),
                                    'identity': {'pid': 722, 'ppid': 721, 'node_name': True,
                                                 'uids': [501, 501, 501], 'gids': [20, 20, 20]}})

    def test_full_exit_reason_lookup_failure_preserves_the_basic_reason_and_reaps(self):
        attempts = {
            'oversized': {'status': 'size-out-of-range'},
            'unavailable': {'status': 'unavailable', 'returned_bytes': 0, 'errno': errno.EACCES},
            'short': {'status': 'unavailable', 'returned_bytes': 31, 'errno': 0},
            **{field: {'status': 'metadata-mismatch'}
               for field in ('namespace', 'code', 'flags', 'payload_size', 'address')},
        }
        offsets = {'namespace': 0, 'code': 4, 'flags': 12, 'payload_size': 20, 'address': 24}
        with tempfile.TemporaryDirectory() as temp:
            stdout, stderr = Path(temp) / 'stdout.log', Path(temp) / 'stderr.log'
            stderr.touch()
            command = {'stdout_log': str(stdout), 'stderr_log': str(stderr), 'exit_code': 0,
                       'timed_out': False, 'supervisor_reason': None, 'supervisor_cleanup': {'complete': True}}
            for failure, status in attempts.items():
                with self.subTest(failure=failure):
                    basic = SIGNING_BASIC
                    reason = dict(SIGNING, payload=status)
                    if failure == 'oversized':
                        basic = basic[:20] + bytes.fromhex('01140000')
                        reason['payload_size'] = 5121
                    reaped = Mock(return_value=(722, 9))
                    host = SimpleNamespace(P_PID=1, WEXITED=4, WNOHANG=1, WNOWAIT=0x01000000,
                                           posix_spawn=Mock(return_value=722), waitpid=reaped,
                                           waitid=Mock(return_value=SimpleNamespace(si_pid=722, si_code=2,
                                                                                   si_status=9)),
                                           WIFSIGNALED=lambda status: status == 9, WTERMSIG=lambda status: status)

                    def proc_pidinfo(pid, flavor, arg, buffer, size):
                        self.assertEqual(pid, 722)
                        reaped.assert_not_called()
                        if flavor == 25:
                            buffer.raw = basic
                            return 24
                        if flavor == 13:
                            return 0
                        self.assertEqual((flavor, arg, size), (24, 0, 32))
                        self.assertNotEqual(failure, 'oversized')
                        if failure == 'unavailable':
                            ctypes.set_errno(errno.EACCES)
                            return 0
                        if failure == 'short':
                            return 31
                        record = bytearray(basic + buffer.raw[24:])
                        record[offsets[failure]] ^= 1
                        buffer.raw = bytes(record)
                        return 32

                    with patch.object(native_exit, 'os', host):
                        observed = native_exit.observe(['/usr/sbin/chroot'], {}, proc_pidinfo)
                    reaped.assert_called_once_with(722, 0)
                    self.assertEqual(observed['reason'], reason)
                    stdout.write_bytes(observer_receipt(dict(CHILD, **observed)))
                    readback = cryptex.read_native_exit(command, PRIVILEGE)
                    self.assertEqual(readback['reason'], reason)
                    self.assertTrue(readback['silent_sigkill'])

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

    def test_a_stopped_child_requires_a_terminal_event_and_preserves_both_deadlines(self):
        stopped = SimpleNamespace(si_pid=722, si_code=5, si_status=17)
        terminal = SimpleNamespace(si_pid=722, si_code=2, si_status=9)
        for events, ticks, outcome in (([stopped, terminal], [0, 1], 'natural'),
                                       ([stopped, terminal], [0, 12, 12], 'killed'),
                                       ([stopped, stopped], [0, 12, 12, 15], 'unreaped')):
            with self.subTest(outcome=outcome):
                events = iter(events)
                observed_terminal = False

                def waitid(kind, pid, flags):
                    nonlocal observed_terminal
                    self.assertEqual((kind, pid), (1, 722))
                    if flags == 0x01000005:
                        event = next(events)
                        observed_terminal = event is terminal
                        return event
                    self.assertEqual(flags, 3)  # WSTOPPED | WNOHANG, without WEXITED
                    return stopped

                def reap(pid, flags):
                    self.assertTrue(observed_terminal)
                    self.assertEqual((pid, flags), (722, 0))
                    return pid, 9

                host = SimpleNamespace(P_PID=1, WEXITED=4, WNOHANG=1, WNOWAIT=0x01000000, WSTOPPED=2,
                                       CLD_KILLED=2, CLD_DUMPED=3, CLD_EXITED=1, CLD_STOPPED=5,
                                       posix_spawn=Mock(return_value=722), waitid=waitid, kill=Mock(),
                                       waitpid=reap, WIFSIGNALED=lambda status: status == 9,
                                       WTERMSIG=lambda status: status)
                proc_pidinfo = Mock(return_value=0)
                with (patch.object(native_exit, 'os', host),
                      patch.object(native_exit.signal, 'SIGKILL', 9, create=True),
                      patch.object(native_exit.time, 'monotonic', side_effect=ticks),
                      patch.object(native_exit.time, 'sleep')):
                    if outcome == 'unreaped':
                        with self.assertRaisesRegex(TimeoutError, 'could not reap'):
                            native_exit.observe(['/usr/sbin/chroot'], {}, proc_pidinfo)
                    else:
                        observed = native_exit.observe(['/usr/sbin/chroot'], {}, proc_pidinfo)
                        self.assertEqual(observed['signal'], 9)
                        self.assertIs(observed['observer_timeout'], outcome == 'killed')
                if outcome == 'natural':
                    host.kill.assert_not_called()
                else:
                    host.kill.assert_called_once_with(722, 9)
                    proc_pidinfo.assert_not_called()

    def test_observer_record_requires_a_complete_matching_raw_output_boundary(self):
        with tempfile.TemporaryDirectory() as temp:
            stdout = Path(temp) / 'stdout.log'
            stderr = Path(temp) / 'stderr.log'
            child_output = b'\xffnode\n'
            stdout.write_bytes(child_output + observer_receipt(dict(CHILD, reason=KERNEL,
                                                                     stdout_bytes=6, stderr_bytes=2)))
            stderr.write_bytes(b'\xfe\n')
            command = {'stdout_log': str(stdout), 'stderr_log': str(stderr), 'exit_code': 0,
                       'timed_out': False, 'supervisor_reason': None,
                       'supervisor_cleanup': {'complete': True}}
            observed = cryptex.read_native_exit(command, PRIVILEGE)
            self.assertEqual(observed['stdout_bytes'], len(child_output))
            self.assertEqual(observed['reason'], {'namespace': 2, 'code': 9, 'flags': 0, 'payload_size': 0})
            self.assertFalse(observed['same_silent_sigkill'])
            stderr.write_bytes(b'\xfe')
            with self.assertRaisesRegex(ValueError, 'stream boundary'):
                cryptex.read_native_exit(command, PRIVILEGE)

    def test_observer_receipt_retains_bounded_kcdata_and_decodes_only_a_valid_description(self):
        begin, item, end = SIGNING_KCDATA[:16], SIGNING_KCDATA[16:-16], SIGNING_KCDATA[-16:]
        short = (bytes.fromhex('02100000 10000000 8500000000000000')
                 + b'short text\0' + bytes(5))
        max_payload_without_description = (begin + bytes.fromhex('3f100000 d0130000 8000000000000000')
                                           + bytes(5072) + end)
        cases = {
            'r62-size': (SIGNING_KCDATA, 'parsed', 'Signature validation failed'),
            'short-description': (begin + short + end, 'parsed', 'short text'),
            'maximum-size-without-description': (max_payload_without_description, 'description-absent', None),
            'bad-magic': (b'Z' + SIGNING_KCDATA[1:], 'malformed', None),
            'bad-begin-flags': (begin[:8] + bytes(8) + item + end, 'malformed', None),
            'bad-end': (begin + item + bytes(16), 'malformed', None),
            'wrong-item-size': (begin + item[:4] + b'\xff' + item[5:] + end, 'malformed', None),
            'duplicate-description': (begin + item + short + end, 'malformed', None),
            'trailing-data': (SIGNING_KCDATA + bytes(16), 'malformed', None),
            'truncated': (SIGNING_KCDATA[:-1], 'malformed', None),
            'bad-padding': (begin + short[:-1] + b'X' + end, 'malformed', None),
            'missing-nul': (begin + item[:16] + b'x' * 1024 + end, 'malformed', None),
            'data-after-nul': (begin + item[:-1] + b'X' + end, 'malformed', None),
            'invalid-utf8': (begin + item[:16] + b'\xff' + item[17:] + end, 'malformed', None),
        }
        with tempfile.TemporaryDirectory() as temp:
            stdout, stderr = Path(temp) / 'stdout.log', Path(temp) / 'stderr.log'
            stderr.touch()
            command = {'stdout_log': str(stdout), 'stderr_log': str(stderr), 'exit_code': 0,
                       'timed_out': False, 'supervisor_reason': None,
                       'supervisor_cleanup': {'complete': True, 'group_sigkill_sent': False}}
            for case, (raw, status, description) in cases.items():
                with self.subTest(case=case):
                    payload = {'status': 'captured', 'kcdata_hex': raw.hex()}
                    reason = dict(SIGNING, payload_size=len(raw), payload=payload)
                    receipt = observer_receipt(dict(CHILD, reason=reason, identity=NODE,
                                                    dropped_node_image_observed=True))
                    self.assertLess(len(receipt), cryptex.NATIVE_OBSERVER_LIMIT)
                    stdout.write_bytes(receipt)
                    observed = cryptex.read_native_exit(command, PRIVILEGE)
                    expected = dict(payload, status=status)
                    if description is not None:
                        expected['user_description'] = description
                    self.assertEqual(observed['reason'], dict(reason, payload=expected))
                    self.assertTrue(cryptex.signature_rejection(command, observed, PRIVILEGE))

    def test_receipt_distinguishes_silent_kill_from_proven_dropped_node_and_timeout(self):
        variants = [
            (CHILD, True, False),
            (dict(CHILD, identity=dict(NODE, node_name=False)), True, False),
            (dict(CHILD, reason={'returned_bytes': 23, 'errno': 0},
                  identity={'returned_bytes': 63, 'errno': 0}), True, False),
            (dict(CHILD, identity=NODE, dropped_node_image_observed=True), True, True),
            (dict(CHILD, reason=KERNEL, identity=NODE, dropped_node_image_observed=True), True, True),
            (dict(CHILD, signal=15, reason=KERNEL, identity=NODE, dropped_node_image_observed=True), False, False),
            (dict(CHILD, signal=None, exit_code=0, identity=NODE, dropped_node_image_observed=True), False, False),
            (dict(CHILD, observer_timeout=True, reason=None, identity=None), False, False),
            (dict(CHILD, observer_timeout=True, reason=None, identity=None, signal=None, exit_code=0), False, False),
        ]
        invalid = [
            {key: value for key, value in CHILD.items() if key != 'reason'},
            dict(CHILD, reason=None),
            dict(CHILD, reason=dict(KERNEL, code=True)),
            dict(CHILD, reason=dict(KERNEL, payload={'status': 'metadata-mismatch'})),
            dict(CHILD, reason=SIGNING),
            dict(CHILD, reason=dict(SIGNING, payload={'status': 'size-out-of-range'})),
            dict(CHILD, reason=dict(SIGNING, payload={'status': 'captured', 'kcdata_hex': '00'})),
            dict(CHILD, reason=dict(SIGNING, payload={'status': 'captured', 'kcdata_hex': 'zz' * 1072})),
            dict(CHILD, reason=dict(SIGNING, payload={'status': 'captured', 'kcdata_hex': '00' * 1072,
                                                    'user_description': 'unverified'})),
            dict(CHILD, reason={'returned_bytes': 24, 'errno': 0}),
            dict(CHILD, identity={'returned_bytes': 64, 'errno': 0}),
            dict(CHILD, identity=NODE, reason={'returned_bytes': -1, 'errno': 0}),
            dict(CHILD, dropped_node_image_observed=True),
            dict(CHILD, identity=dict(NODE, uids=[501, 501, 0]), dropped_node_image_observed=True),
            dict(CHILD, identity=dict(NODE, node_name='node')),
            dict(CHILD, identity=dict(NODE, pid=723)),
            dict(CHILD, identity=dict(NODE, ppid=0)),
            dict(CHILD, identity=dict(NODE, ppid=NODE['pid'])),
            dict(CHILD, dropped_node_image_observed=0),
            dict(CHILD, observer_timeout=True),
            dict(CHILD, observer_timeout=True, reason=None, identity=None, dropped_node_image_observed=True),
            dict(CHILD, signal=0),
            dict(CHILD, signal=None, exit_code=256),
            dict(CHILD, extra_field=0),
        ]
        with tempfile.TemporaryDirectory() as temp:
            stdout, stderr = Path(temp) / 'stdout.log', Path(temp) / 'stderr.log'
            stderr.touch()
            command = {'stdout_log': str(stdout), 'stderr_log': str(stderr), 'exit_code': 0,
                       'timed_out': False, 'supervisor_reason': None, 'supervisor_cleanup': {'complete': True}}
            for observation, silent, same in variants:
                with self.subTest(observation=observation):
                    stdout.write_bytes(observer_receipt(observation))
                    self.assertEqual(cryptex.read_native_exit(command, PRIVILEGE),
                                     dict(observation, silent_sigkill=silent, same_silent_sigkill=same))
            for observation in invalid:
                with self.subTest(observation=observation):
                    stdout.write_bytes(observer_receipt(observation))
                    with self.assertRaisesRegex(ValueError, 'receipt'):
                        cryptex.read_native_exit(command, PRIVILEGE)

    def test_live_apfs_requires_a_parsed_table_with_no_known_native_cryptex_mount_point(self):
        known_paths = tuple(map(Path, cryptex.root_case.CRYPTEX_PREFIXES))
        observations = [(None, None), ([], True), *[([path], False) for path in known_paths]]
        for mounted, absent in observations:
            with self.subTest(mounted=mounted):
                work = Path.cwd() / 'owned-work'
                rows = None if mounted is None else [('/dev/disk1', Path('/'), ['apfs'])]
                if rows is not None:
                    rows.extend(('wrong-device', path, ['wrong-type']) for path in mounted)
                report = {}
                with (patch.object(cryptex, 'native_mount_rows', return_value=rows,
                                   side_effect=ValueError('Unrecognized native mount table entry')
                                   if rows is None else None),
                      patch.object(cryptex, 'live_cryptex_path', side_effect=FileNotFoundError)):
                    cryptex.diagnose_live_apfs(Mock(), None, work, work / 'root', {}, {}, {}, report, 0,
                                              run_control=Mock(), require_control_retirement=Mock())
                self.assertIs(report['live_apfs'].get('native_cryptex_os_mount_absent'), absent)
                self.assertEqual(report['reason']['code'], 'live_apfs_source_unproven')

    def test_prior_failure_retains_only_the_original_runtime_membership_and_fingerprints(self):
        with tempfile.TemporaryDirectory() as temporary:
            lane = Path(temporary).resolve()
            target = 'darwin-arm64'
            case = lane / cryptex.root_case.CASE
            case.mkdir()
            staged = lane / 'oracle/cache/executables' / target / 'node'
            staged.parent.mkdir(parents=True)
            staged.write_bytes(b'node')
            prefix = ['/usr/bin/sudo', 'chroot']
            probe = dict(argv=['probe'], exit_code=-9, timed_out=False, supervisor_reason=None,
                         supervisor_cleanup={'complete': True, 'group_sigkill_sent': False},
                         logs={name: {'size_bytes': 0} for name in ('stdout', 'stderr')})
            version = dict(probe, argv=[*prefix, str(case / 'oracle'), '/node', '--version'])
            expected = {'/usr/lib/dyld': {'size_bytes': 4, 'sha256': '7' * 64},
                        '/System/Library/dyld/dyld_shared_cache_arm64e': {'size_bytes': 100, 'sha256': '3' * 64}}
            receipt = case / 'root-observations.json'
            receipt.write_text(json.dumps({
                'status': 'not_run', 'commands': {'root-probe': probe, 'root-node-version': version},
                'sides': {'oracle': {}, 'product': {}},
                'details': {'privilege': PRIVILEGE, 'runtime': {
                    name: {'source': dict(ref, path=f'/host{name}'), 'before': {}}
                    for name, ref in expected.items()}}}), encoding='utf-8')
            job, runner, deadline = {'job': 61}, 'macos-15', cryptex.time.monotonic() + 30
            (lane / 'lane.json').write_text(json.dumps({
                'schema': 'qaplet-m3-ci-lane.v1', 'scope': cryptex.root_case.SCOPE, 'target': target,
                'status': 'fail', 'formal_m3': False, 'ci': job, 'host': {'runner_label': runner},
                'oracle': {'executable': cryptex.bounded_identity(staged, deadline)},
                'root_observations': cryptex.bounded_identity(receipt, deadline),
            }), encoding='utf-8')
            report = {'ci': job, 'runner': runner}
            with (patch.object(cryptex.os, 'getuid', return_value=501, create=True),
                  patch.object(cryptex.os, 'getgid', return_value=20, create=True),
                  patch.object(cryptex.node_oracle, 'load', return_value={'flags': []}),
                  patch.object(cryptex.root_case, 'verify_staged_oracle_host'),
                  patch.object(cryptex.root_case, 'root_probe_argv', return_value=['probe']),
                  patch.object(cryptex.root_case, 'chroot_prefix', return_value=prefix),
                  patch.object(cryptex.root_case, 'root_payload', return_value={})):
                cryptex.prior_failure(lane, target, report, deadline)
            self.assertIs(report['prior_root_node_version_sigkill'], True)
            self.assertEqual(report['prior_runtime_members'], expected)

            observed = json.loads(receipt.read_bytes())
            observed['details']['unretired_root_command'] = str(case / 'root-probe-retry')
            receipt.write_text(json.dumps(observed), encoding='utf-8')
            lane_report = lane / 'lane.json'
            lane_data = json.loads(lane_report.read_bytes())
            lane_data['root_observations'] = cryptex.bounded_identity(receipt, deadline)
            lane_report.write_text(json.dumps(lane_data), encoding='utf-8')
            with (patch.object(cryptex.root_case, 'verify_staged_oracle_host'),
                  patch.object(cryptex.root_case, 'root_payload') as payload):
                with self.assertRaisesRegex(ValueError, 'lacks verified retirement'):
                    cryptex.prior_failure(lane, target, {'ci': job, 'runner': runner}, deadline)
                payload.assert_not_called()

    def test_runtime_staging_requires_the_prior_members_and_bytes(self):
        dyld_name = cryptex.root_case.DYLD
        cache_name = cryptex.root_case.CACHE_DIRECTORY + '/dyld_shared_cache_arm64e'
        expected = {name: {'sha256': hashlib.sha256(data).hexdigest(), 'size_bytes': len(data)}
                    for name, data in ((dyld_name, b'dyld'), (cache_name, b'shared cache'))}
        variants = [
            (expected, None),
            ({dyld_name: expected[dyld_name]}, 'membership'),
            (dict(expected, extra=expected[dyld_name]), 'membership'),
            ({**expected, dyld_name: dict(expected[dyld_name], sha256='0' * 64)}, 'fingerprint'),
            ({**expected, cache_name: dict(expected[cache_name], size_bytes=13)}, 'fingerprint'),
        ]
        for prior, failure in variants:
            with self.subTest(prior=prior), tempfile.TemporaryDirectory() as temporary:
                base = Path(temporary).resolve()
                dyld, cache, root = (base / part for part in ('dyld', 'cache', 'root'))
                cache.mkdir()
                root.mkdir()
                member = cache / 'dyld_shared_cache_arm64e'
                copy = root / cache_name.lstrip('/')
                dyld.write_bytes(b'dyld')
                member.write_bytes(b'shared cache')
                owned = False
                lstat, resolve = Path.lstat, Path.resolve

                def native_stat(path):
                    info = lstat(path)
                    if path not in (dyld, member, copy):
                        return info
                    fields = ('st_dev', 'st_ino', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_nlink')
                    return SimpleNamespace(**{key: getattr(info, key) for key in fields}, st_flags=0,
                                           st_uid=501 if path == copy and not owned else 0)

                def own(name, argv):
                    nonlocal owned
                    self.assertEqual(name, 'native-exit-cache-ownership')
                    self.assertEqual(argv[-1], str(copy))
                    self.assertEqual(copy.read_bytes(), b'shared cache')
                    self.assertEqual((root / dyld_name.lstrip('/')).read_bytes(), b'dyld')
                    owned = True
                    return dict(exit_code=0, timed_out=False, supervisor_reason=None,
                                supervisor_cleanup={'complete': True},
                                logs={stream: {'size_bytes': 0} for stream in ('stdout', 'stderr')})

                with (patch.object(Path, 'lstat', native_stat),
                      patch.object(Path, 'resolve', lambda path, **kw:
                                   dyld if path == Path(dyld_name) else resolve(path, **kw)),
                      patch.object(cryptex.shutil, 'disk_usage', return_value=SimpleNamespace(free=1 << 30)),
                      patch.object(cryptex.root_case, 'DARWIN_DYLD_SOURCES', (str(dyld),)),
                      patch.object(cryptex.root_case, 'darwin_cache', return_value=(cache, [member]))):
                    args = root, 'darwin-arm64', PRIVILEGE, own, cryptex.time.monotonic() + 30
                    if failure:
                        with self.assertRaisesRegex(ValueError, failure):
                            cryptex.stage_native_exit_runtime(*args, prior_members=prior)
                    else:
                        self.assertEqual(cryptex.stage_native_exit_runtime(*args, prior_members=prior),
                                         {'files': 2, 'bytes': 16})
                self.assertIs(owned, failure is None)

    def test_collect_only_runs_after_the_same_sigkill_and_keeps_scratch_when_retirement_is_unknown(self):
        blocked = ('other-prior-exit', 'other-live-failure', 'native-mount-present', 'native-mount-unproven')
        apple_rejected = ('apple-python-unavailable', 'apple-python-outside',
                          'apple-python-writable-ancestor', 'apple-python-unsigned')
        rejected = ('observer-source-changed', *apple_rejected)
        signature_cases = ('observed-signature-retry-killed', 'observed-signature-retry-version',
                           'observed-signature-rejected', 'observed-host-version-rejected',
                           'observed-signature-replaced-node', 'observed-signature-retry-unretired',
                           'observed-signature-supervisor-signal', 'observed-signature-other-credentials')
        for outcome in (*blocked, *rejected, *signature_cases, 'ownership-incomplete', 'observer-incomplete',
                        'malformed-reason', 'missing-identity', 'observed-unavailable', 'observed-kernel',
                        'observed-apple-python'):
            with self.subTest(outcome=outcome), tempfile.TemporaryDirectory() as temp:
                base = Path(temp).resolve()
                scratch, output = base / 'tmp', base / 'results' / 'diagnostic'
                scratch.mkdir()
                output.mkdir(parents=True)
                python = base / 'python3.13'
                python.touch()
                fixed_apple_python = cryptex.APPLE_DEVELOPER_TOOLS / 'usr/bin/python3'
                apple_python = cryptex.APPLE_DEVELOPER_TOOLS / 'Library/Frameworks/Python3.framework/Versions/3.9/bin/python3'
                outside_python = base / 'apple-python3'
                ci = {'commit': '4' * 40}
                node = base / 'signed-node'
                node.write_bytes(b'original signed Node')
                entry, child_fixture = base / 'entry.cjs', base / 'cjs-root-child.cjs'
                entry.write_bytes(b'// entry')
                child_fixture.write_bytes(b'// child')
                root = []
                calls = []
                report = {'status': 'not_run', 'reason': None, 'acceptance_evidence': False, 'commands': {}}
                privilege = PRIVILEGE
                runtime = {'/usr/lib/dyld': {'sha256': '7' * 64, 'size_bytes': 1}}
                args = SimpleNamespace(target='darwin-arm64', runner='macos-15', scratch=scratch, lane=base / 'lane')

                def prior(_lane, _target, report, _deadline):
                    report['prior_root_node_version_sigkill'] = outcome != 'other-prior-exit'
                    report['prior_runtime_members'] = runtime
                    return ({'node': node, 'entry.cjs': entry, 'cjs-root-child.cjs': child_fixture},
                            privilege, {'version': 'v24.21.0', 'flags': ['--no-warnings']})

                def reject_image(_run, work, report, _deadline):
                    root.append(work)
                    raise ValueError('Unprotected installed boot group')

                def reject_live(_run, _args, _work, _root, _payload, _privilege, _lock, report, _deadline, **_):
                    code = 'mounted_runtime_unproven' if outcome == 'other-live-failure' else 'live_apfs_source_unproven'
                    report['reason'] = {'code': code}
                    report['live_apfs'] = {}
                    if outcome != 'native-mount-unproven':
                        report['live_apfs']['native_cryptex_os_mount_absent'] = outcome != 'native-mount-present'

                def stage(root, _target, _privilege, run_control, _deadline, *, prior_members):
                    self.assertEqual(prior_members, runtime)
                    run_control('native-exit-cache-ownership', ['/usr/bin/sudo'])
                    return {'files': 2, 'bytes': 5}

                def stage_observer(source, work, uid, commit, checks, _deadline):
                    self.assertEqual((source, work, uid, commit),
                                     (Path(native_exit.__file__).absolute(), root[0], 501, ci['commit']))
                    checks['exact_bytes'] = outcome != 'observer-source-changed'
                    if not checks['exact_bytes']:
                        raise ValueError('The checked-in observer bytes differ')
                    return work / source.name

                resolve, lstat = Path.resolve, Path.lstat

                def resolve_interpreter(path, *, strict=False):
                    if path != fixed_apple_python:
                        return resolve(path, strict=strict)
                    self.assertTrue(strict)
                    if outcome == 'apple-python-unavailable':
                        raise FileNotFoundError('The fixed Apple developer Python is unavailable')
                    if outcome == 'apple-python-outside':
                        return outside_python
                    return apple_python

                def codesign(argv, *, stdin, stdout, stderr, env, timeout):
                    self.assertEqual(argv, ['/usr/bin/codesign', '--verify', '--strict', '-R=anchor apple',
                                            str(apple_python)])
                    self.assertEqual((stdin, stdout, stderr), (cryptex.subprocess.DEVNULL,) * 3)
                    self.assertEqual(env, cryptex.OBSERVER_ENV)
                    self.assertTrue(0 < timeout <= 5)
                    return SimpleNamespace(returncode=int(outcome == 'apple-python-unsigned'))

                def capture(_output, _report, name, argv, _timeout):
                    calls.append(name)
                    logs = {stream: output / (name + '.' + stream) for stream in ('stdout', 'stderr')}
                    data = b''
                    if name == 'os-build':
                        data = b'ProductVersion: 15.8.2\n'
                    executable = root[0] / 'native-exit-root' / 'node' if root else None
                    failure = False
                    signal_sent = outcome == 'observed-signature-supervisor-signal'
                    if name == 'host-node-version':
                        data = b'v24.21.0\n'
                    if name == 'native-exit-node-signature':
                        self.assertEqual(argv, ['/usr/bin/codesign', '--verify', '--strict', str(executable)])
                        self.assertLessEqual(_timeout, 10)
                        failure = outcome == 'observed-signature-rejected'
                        if outcome == 'observed-signature-replaced-node':
                            replacement = executable.with_name('replacement')
                            replacement.write_bytes(executable.read_bytes())
                            replacement.replace(executable)
                    if name == 'native-exit-host-node-version':
                        self.assertEqual(argv, [str(executable), '--version'])
                        self.assertLessEqual(_timeout, 10)
                        data = b'v24.21.0\n' if outcome != 'observed-host-version-rejected' else b'wrong\n'
                    if name == 'native-exit-root-probe':
                        self.assertEqual(argv, ['/usr/bin/sudo', '-n', '--', '/usr/sbin/chroot',
                                                '-u', '501', '-g', '20', '-G', '20', str(executable.parent),
                                                '/node', '--no-warnings', '-p', cryptex.root_case.PROBE])
                        data = b'{"cwd":"/","uid":501,"paths":["/entry.cjs","/cjs-root-child.cjs"]}\n'
                    if name in ('native-exit-observer', 'native-exit-observer-retry'):
                        interpreter = apple_python if outcome == 'observed-apple-python' else python
                        helper = root[0] / 'm3_darwin_native_exit.py'
                        self.assertEqual(argv, ['/usr/bin/sudo', '-n', '--', str(interpreter), '-I', '-B', '-S', str(helper),
                                                str(scratch), str(root[0] / 'native-exit-root'), '501', '20'])
                        child = CHILD.copy()
                        if outcome == 'malformed-reason':
                            child['reason'] = {'returned_bytes': '0', 'errno': errno.EPERM}
                        if outcome == 'missing-identity':
                            del child['identity']
                        if outcome == 'observed-kernel':
                            child.update(reason=KERNEL, identity=NODE, dropped_node_image_observed=True)
                        if outcome in signature_cases:
                            identity = {**NODE, 'node_name': False}
                            if outcome == 'observed-signature-other-credentials':
                                identity['uids'] = [0, 0, 0]
                            payload = {'status': 'unavailable', 'returned_bytes': 0, 'errno': errno.EACCES}
                            child.update(reason=dict(SIGNING, payload=payload),
                                         identity=identity)
                            if name == 'native-exit-observer-retry':
                                child['pid'] = identity['pid'] = 723
                                if outcome == 'observed-signature-retry-version':
                                    data = b'v24.21.0\n'
                                    child.update(signal=None, exit_code=0, stdout_bytes=len(data),
                                                 reason=CHILD['reason'],
                                                 identity={**NODE, 'pid': 723}, dropped_node_image_observed=True)
                        data += observer_receipt(child)
                    logs['stdout'].write_bytes(data)
                    logs['stderr'].touch()
                    complete = not ((name == 'native-exit-cache-ownership' and outcome == 'ownership-incomplete')
                                    or (name == 'native-exit-observer' and outcome == 'observer-incomplete')
                                    or (name == 'native-exit-observer-retry'
                                        and outcome == 'observed-signature-retry-unretired'))
                    command = {'argv': argv, 'stdout_log': str(logs['stdout']), 'stderr_log': str(logs['stderr']),
                               'exit_code': int(failure), 'timed_out': not complete, 'supervisor_reason': None,
                               'logs': {stream: {'size_bytes': path.stat().st_size} for stream, path in logs.items()},
                               'supervisor_cleanup': {'complete': complete, 'group_sigkill_sent': signal_sent}}
                    _report['commands'][name] = command
                    return command

                def trusted_sources(path):
                    if path == python:
                        mode = 0o775 if outcome in (*apple_rejected, 'observed-apple-python') else 0o755
                        return SimpleNamespace(st_mode=stat.S_IFREG | mode, st_uid=501)
                    if path == apple_python:
                        return SimpleNamespace(st_mode=stat.S_IFREG | 0o755, st_uid=0)
                    if path in apple_python.parents:
                        writable = outcome == 'apple-python-writable-ancestor' and path == apple_python.parent
                        return SimpleNamespace(st_mode=stat.S_IFDIR | (0o775 if writable else 0o755), st_uid=0)
                    return lstat(path)

                with (patch.dict(os.environ, {'RUNNER_TEMP': str(scratch)}),
                      patch.object(cryptex, 'sys', SimpleNamespace(executable=str(python), version_info=(3, 13))),
                      patch.object(Path, 'resolve', resolve_interpreter),
                      patch.object(Path, 'lstat', trusted_sources),
                      patch.object(cryptex.node_oracle, 'measured_host', return_value={}),
                      patch.object(cryptex.node_oracle, 'require_native_host'),
                      patch.object(cryptex, 'ci_facts', return_value=ci),
                      patch.object(cryptex, 'prior_failure', side_effect=prior),
                      patch.object(cryptex, 'installed_image', side_effect=reject_image),
                      patch.object(cryptex, 'live_apfs_eligible', return_value=True),
                      patch.object(cryptex, 'diagnose_live_apfs', side_effect=reject_live),
                      patch.object(cryptex, 'stage_native_exit_observer', side_effect=stage_observer),
                      patch.object(cryptex.subprocess, 'run', side_effect=codesign) as run_apple,
                      patch.object(cryptex, 'stage_native_exit_runtime', side_effect=stage),
                      patch.object(cryptex, 'capture', side_effect=capture)):
                    cryptex.collect(args, output, report)
                self.assertEqual(run_apple.call_count, int(outcome in ('apple-python-unsigned', 'observed-apple-python')))
                self.assertIs(report['acceptance_evidence'], False)
                self.assertEqual(report['status'], 'not_run')
                if outcome in blocked:
                    self.assertNotIn('native_exit', report)
                    self.assertNotIn('native-exit-cache-ownership', calls)
                elif outcome in rejected:
                    self.assertEqual(report['native_exit']['status'], 'not_run')
                    self.assertEqual(report['reason']['code'], 'live_apfs_source_unproven')
                    self.assertNotIn('native-exit-cache-ownership', calls)
                    if outcome == 'observer-source-changed':
                        self.assertIs(report['native_exit']['checked_in_observer']['exact_bytes'], False)
                    else:
                        stock = report['native_exit']['apple_python']
                        self.assertEqual(stock['fixed_developer_path'], str(fixed_apple_python))
                        if outcome == 'apple-python-unavailable':
                            self.assertNotIn('resolved_interpreter', stock)
                        elif outcome == 'apple-python-outside':
                            self.assertEqual(stock['resolved_interpreter'], str(outside_python))
                            self.assertIs(stock['confined_to_developer_tools'], False)
                        elif outcome == 'apple-python-writable-ancestor':
                            self.assertIs(stock['protected_interpreter'], False)
                        else:
                            self.assertIs(stock['apple_signature'], False)
                elif outcome.startswith('observed-'):
                    self.assertTrue(report['native_exit']['child']['silent_sigkill'])
                    self.assertIs(report['native_exit']['child']['same_silent_sigkill'], outcome == 'observed-kernel')
                    reason = ('cleanup_unconfirmed' if outcome == 'observed-signature-retry-unretired'
                              else 'live_apfs_source_unproven')
                    self.assertEqual(report['reason']['code'], reason)
                    if outcome in signature_cases:
                        controls = report['native_exit'].get('signature_controls')
                        controlled = outcome not in ('observed-signature-supervisor-signal',
                                                     'observed-signature-other-credentials')
                        self.assertEqual(controls is not None, controlled)
                        if controlled:
                            checks = controls['node_identity']
                            self.assertEqual(checks['before_cold'], checks['after_cold'])
                            self.assertEqual(checks['before_cold']['sha256'], hashlib.sha256(node.read_bytes()).hexdigest())
                            self.assertIn('native-exit-node-signature', calls)
                            self.assertEqual('native-exit-host-node-version' in calls,
                                             outcome not in ('observed-signature-rejected',
                                                             'observed-signature-replaced-node'))
                            retry = outcome.startswith('observed-signature-retry')
                            self.assertEqual('native-exit-observer-retry' in calls, retry)
                            if retry:
                                ordered = ['native-exit-observer', 'native-exit-node-signature',
                                           'native-exit-host-node-version', 'native-exit-observer-retry']
                                self.assertEqual([name for name in calls if name in ordered], ordered)
                                self.assertEqual(report['commands']['native-exit-observer']['argv'],
                                                 report['commands']['native-exit-observer-retry']['argv'])
                                self.assertEqual(checks['before_cold'], checks['after_host_version'])
                            self.assertEqual('native-exit-root-probe' in calls,
                                             outcome == 'observed-signature-retry-version')
                            if outcome in ('observed-signature-retry-killed', 'observed-signature-retry-version'):
                                self.assertEqual(checks['before_cold'], checks['after_retry'])
                                self.assertEqual(controls['retry_child']['pid'], 723)
                                self.assertIs(controls['retry_signature_rejection'],
                                              outcome == 'observed-signature-retry-killed')
                                self.assertEqual(controls['root_version_observed'],
                                                 outcome == 'observed-signature-retry-version')
                                self.assertEqual(controls.get('root_identity_observed'),
                                                 True if outcome == 'observed-signature-retry-version' else None)
                            elif outcome == 'observed-signature-replaced-node':
                                self.assertIn('changed', controls['detail'])
                                self.assertNotIn('host_version_observed', controls)
                        else:
                            self.assertNotIn('native-exit-node-signature', calls)
                    if outcome == 'observed-apple-python':
                        self.assertIs(report['native_exit']['hosted_python']['safe_mode'], False)
                        self.assertEqual(report['native_exit']['apple_python'], {
                            'fixed_developer_path': str(fixed_apple_python),
                            'resolved_interpreter': str(apple_python),
                            'confined_to_developer_tools': True,
                            'protected_interpreter': True,
                            'apple_signature': True,
                        })
                else:
                    self.assertEqual(report['native_exit']['status'], 'not_run')
                    self.assertEqual(report['reason']['code'], 'cleanup_unconfirmed', report['native_exit'])
                    self.assertEqual(report['retained_scratch'], str(root[0]))
                self.assertEqual(root[0].exists(),
                                 outcome in ('ownership-incomplete', 'observer-incomplete',
                                             'malformed-reason', 'missing-identity',
                                             'observed-signature-retry-unretired'))
                self.assertEqual('native-exit-observer' in calls,
                                 outcome not in (*blocked, *rejected, 'ownership-incomplete'))
