# SPDX-License-Identifier: MIT
"""Observe the one stock chroot child of the hosted Darwin diagnostic."""
import ctypes
import errno
import json
import os
from pathlib import Path
import signal
import stat
import struct
import sys
import time


CHROOT = '/usr/sbin/chroot'
LIBPROC = '/usr/lib/libproc.dylib'
LIBSYSTEM = '/usr/lib/libSystem.B.dylib'
RECORD = b'\nQAPLET_DARWIN_NATIVE_EXIT '
# XNU-11417.140.69 bsd/sys/proc_info.h and bsd/sys/reason.h.
BASIC_REASON = struct.Struct('<IQQI')
FULL_REASON = struct.Struct('<IQQIQ')
OS_REASON_BUFFER_MAX_SIZE = 5120
SHORT_BSD_INFO = struct.Struct('<IIII16sIIIIIIII')
WAIT_SECONDS = 12
REAP_SECONDS = 3
OUTER_SECONDS = 30
CLD_EXITED, CLD_KILLED, CLD_DUMPED, CLD_STOPPED = 1, 2, 3, 5
TERMINAL_EVENTS = (CLD_EXITED, CLD_KILLED, CLD_DUMPED)


class DarwinSiginfo(ctypes.Structure):
    # XNU-11417.140.69 bsd/sys/signal.h, Darwin LP64 siginfo_t.
    _fields_ = [('si_signo', ctypes.c_int), ('si_errno', ctypes.c_int), ('si_code', ctypes.c_int),
                ('si_pid', ctypes.c_int), ('si_uid', ctypes.c_uint), ('si_status', ctypes.c_int),
                ('si_addr', ctypes.c_void_p), ('si_value', ctypes.c_void_p), ('si_band', ctypes.c_int64),
                ('reserved', ctypes.c_uint64 * 7)]


def child_waiter():
    if hasattr(os, 'waitid'):
        def wait_child(pid, *, stopped=False):
            options = os.WSTOPPED if stopped else os.WEXITED | os.WNOWAIT
            return os.waitid(os.P_PID, pid, os.WNOHANG | options)

        return wait_child

    if (sys.platform != 'darwin' or os.uname().machine not in ('arm64', 'x86_64')
            or sys.byteorder != 'little' or ctypes.sizeof(DarwinSiginfo) != 104
            or (DarwinSiginfo.si_code.offset, DarwinSiginfo.si_pid.offset, DarwinSiginfo.si_status.offset)
            != (8, 12, 20)):
        raise ValueError('Unsupported Darwin waitid ABI')
    waitid = ctypes.CDLL(LIBSYSTEM, use_errno=True).waitid
    waitid.argtypes = (ctypes.c_int, ctypes.c_uint, ctypes.POINTER(DarwinSiginfo), ctypes.c_int)
    waitid.restype = ctypes.c_int

    def wait_child(pid, *, stopped=False):
        if type(pid) is not int or not 0 < pid <= 0x7fffffff:
            raise ValueError('Expected a positive Darwin child PID')
        # XNU bsd/sys/wait.h: P_PID, WNOHANG, WSTOPPED, WEXITED, WNOWAIT.
        options = 0x09 if stopped else 0x25
        event = DarwinSiginfo()
        ctypes.set_errno(0)
        if waitid(1, pid, ctypes.byref(event), options) != 0:
            error = ctypes.get_errno()
            if error == errno.EINTR:
                return None
            raise OSError(error, os.strerror(error))
        if not event.si_pid:
            return None
        if event.si_pid != pid or event.si_signo != 20 or event.si_code not in (*TERMINAL_EVENTS, CLD_STOPPED):
            raise ValueError('Unexpected Darwin waitid event for the direct child')
        return event

    return wait_child


def child_identity(proc_pidinfo, pid):
    buf = ctypes.create_string_buffer(SHORT_BSD_INFO.size)
    ctypes.set_errno(0)
    size = proc_pidinfo(pid, 13, 1, buf, len(buf))
    if size != SHORT_BSD_INFO.size:
        return dict(returned_bytes=size, errno=ctypes.get_errno())
    child_pid, parent_pid, _, _, name, _, uid, gid, ruid, rgid, svuid, svgid, _ = SHORT_BSD_INFO.unpack(buf.raw)
    return dict(pid=child_pid, ppid=parent_pid, node_name=name.rstrip(b'\0') == b'node',
                uids=[uid, ruid, svuid], gids=[gid, rgid, svgid])


def child_reason_payload(proc_pidinfo, pid, basic):
    # This runs only after WNOWAIT identifies our terminal child and before
    # waitpid reaps it. Flavor 24 copies out through the caller's own pointer.
    capacity = basic[3]
    if capacity > OS_REASON_BUFFER_MAX_SIZE:
        return {'status': 'size-out-of-range'}
    if ctypes.sizeof(ctypes.c_void_p) != 8 or sys.byteorder != 'little':
        return {'status': 'unsupported-abi'}
    payload = ctypes.create_string_buffer(capacity)
    address = ctypes.addressof(payload)
    packed = FULL_REASON.pack(0, 0, 0, capacity, address)
    header = ctypes.create_string_buffer(packed, FULL_REASON.size)
    ctypes.set_errno(0)
    size = proc_pidinfo(pid, 24, 0, header, len(header))
    if size != FULL_REASON.size:
        return {'status': 'unavailable', 'returned_bytes': size, 'errno': ctypes.get_errno()}
    if FULL_REASON.unpack(header.raw) != (*basic, address):
        return {'status': 'metadata-mismatch'}
    return {'status': 'captured', 'kcdata_hex': payload.raw.hex()}


def observe(argv, environment, proc_pidinfo):
    wait_child = child_waiter()
    default_signals = tuple(getattr(signal, name) for name in ('SIGPIPE', 'SIGXFSZ') if hasattr(signal, name))
    pid = os.posix_spawn(argv[0], argv, environment, setsigdef=default_signals)
    if type(pid) is not int or not 0 < pid <= 0x7fffffff:
        raise ValueError('Expected a positive Darwin child PID')
    deadline = time.monotonic() + WAIT_SECONDS
    timed_out = False
    while True:
        event = wait_child(pid)
        if event is not None:
            if event.si_pid != pid:
                raise ValueError('waitid did not identify the direct child')
            if event.si_code in TERMINAL_EVENTS:
                break
            # Darwin can report a stop even when the wait requests exit events.
            if event.si_code == CLD_STOPPED:
                wait_child(pid, stopped=True)
        if time.monotonic() >= deadline:
            if timed_out:
                raise TimeoutError('The native exit observer could not reap its child')
            timed_out = True
            # The child is unreaped. Its PID cannot be reused if it exits
            # between the waitid check and the signal.
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            deadline = time.monotonic() + REAP_SECONDS
        time.sleep(.01)

    reason = None
    identity = None
    try:
        if not timed_out:
            buf = ctypes.create_string_buffer(BASIC_REASON.size)
            ctypes.set_errno(0)
            size = proc_pidinfo(pid, 25, 0, buf, len(buf))
            if size == BASIC_REASON.size:
                basic = BASIC_REASON.unpack(buf.raw)
                namespace, code, flags, payload_size = basic
                reason = dict(namespace=namespace, code=code, flags=flags, payload_size=payload_size)
                if payload_size:
                    reason['payload'] = child_reason_payload(proc_pidinfo, pid, basic)
            else:
                reason = dict(returned_bytes=size, errno=ctypes.get_errno())
            identity = child_identity(proc_pidinfo, pid)
    finally:
        reaped_pid, status = os.waitpid(pid, 0)
    if reaped_pid == pid and os.WIFSIGNALED(status):
        observed_signal = os.WTERMSIG(status)
        if event.si_code in (CLD_KILLED, CLD_DUMPED) and event.si_status == observed_signal:
            return dict(pid=pid, signal=observed_signal, exit_code=None, observer_timeout=timed_out,
                        reason=reason, identity=identity)
    elif reaped_pid == pid and os.WIFEXITED(status):
        code = os.WEXITSTATUS(status)
        if event.si_code == CLD_EXITED and event.si_status == code:
            return dict(pid=pid, signal=None, exit_code=code, observer_timeout=timed_out,
                        reason=reason, identity=identity)
    raise ValueError('waitid and waitpid disagree on the direct child')


def main():
    scratch_arg, root_arg, uid_arg, gid_arg = sys.argv[1:]
    scratch, root = Path(scratch_arg), Path(root_arg)
    uid, gid = int(uid_arg), int(gid_arg)
    if (sys.platform != 'darwin' or sys.version_info.major != 3 or sys.version_info.minor < 9
            or os.getuid() != 0 or os.geteuid() != 0 or uid <= 0 or gid < 0
            or (uid_arg, gid_arg) != (os.environ.get('SUDO_UID'), os.environ.get('SUDO_GID'))):
        raise ValueError('Expected the hosted runner under noninteractive sudo')
    if (root.name != 'native-exit-root' or not root.parent.name.startswith('m3-cryptex-')
            or root.parent.parent != scratch or root.resolve(strict=True) != root):
        raise ValueError('Expected the physical owned root beneath hosted scratch')
    for path in (root.parent, root):
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != uid or info.st_mode & 0o022:
            raise ValueError('Expected private runner ownership for the native exit root')
    if root.parent.lstat().st_mode & 0o077:
        raise ValueError('Expected an exclusive scratch directory')
    script = root.parent / 'm3_darwin_native_exit.py'
    if Path(__file__) != script or script.resolve(strict=True) != script:
        raise ValueError('Expected the physical staged native exit observer')
    staged = script.lstat()
    if (not stat.S_ISREG(staged.st_mode) or staged.st_uid != uid or staged.st_nlink != 1
            or stat.S_IMODE(staged.st_mode) != 0o400):
        raise ValueError('Expected a private runner-owned native exit observer')
    child = (root / 'node').lstat()
    if not stat.S_ISREG(child.st_mode) or child.st_uid != uid or child.st_mode & 0o6022 or not child.st_mode & 0o100:
        raise ValueError('Expected the staged runner-owned Node executable')
    for fd in (0, 1, 2):
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size != 0:
            raise ValueError('Expected empty regular-file standard streams')
    proc_pidinfo = ctypes.CDLL(LIBPROC, use_errno=True).proc_pidinfo
    proc_pidinfo.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_int)
    proc_pidinfo.restype = ctypes.c_int

    argv = [CHROOT, '-u', uid_arg, '-g', gid_arg, '-G', gid_arg, str(root), '/node', '--version']
    environment = {**os.environ, 'SUDO_COMMAND': ' '.join(argv)}
    signal.signal(signal.SIGCHLD, signal.SIG_DFL)
    result = observe(argv, environment, proc_pidinfo)
    identity = result['identity'] or {}
    result['dropped_node_image_observed'] = (identity.get('pid') == result['pid']
                                             and identity.get('ppid') == os.getpid()
                                             and identity.get('node_name') is True
                                             and identity.get('uids') == [uid] * 3
                                             and identity.get('gids') == [gid] * 3)
    result.update(stdout_bytes=os.fstat(1).st_size, stderr_bytes=os.fstat(2).st_size)
    # The child wrote directly to the inherited regular files. Append the
    # bounded observer receipt only after waitpid has reaped that exact PID.
    sys.stdout.buffer.write(RECORD + json.dumps(result, separators=(',', ':')).encode('ascii') + b'\n')


if __name__ == '__main__':
    main()
