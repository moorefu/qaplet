#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Send an actual CTRL_C_EVENT inside a private Windows Console."""
import argparse
import ctypes
from ctypes import wintypes as W
import msvcrt
import os
from pathlib import Path
import subprocess
import sys
import time

from foundation import host_facts
from workflow_support import identity, write_json


class KeyEvent(ctypes.Structure):
    _fields_ = [('down', W.BOOL), ('repeat', W.WORD), ('key', W.WORD),
                ('scan', W.WORD), ('character', W.WORD), ('state', W.DWORD)]


class InputRecord(ctypes.Structure):
    _fields_ = [('kind', W.WORD), ('key', KeyEvent)]


def run(command, directory, case):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, W.LPVOID, W.DWORD, W.DWORD, W.HANDLE]
    kernel.CreateFileW.restype = W.HANDLE
    kernel.GetConsoleMode.argtypes = [W.HANDLE, ctypes.POINTER(W.DWORD)]
    kernel.SetConsoleMode.argtypes = [W.HANDLE, W.DWORD]
    kernel.GetConsoleProcessList.argtypes = [ctypes.POINTER(W.DWORD), W.DWORD]
    kernel.SetConsoleCtrlHandler.argtypes = [W.LPVOID, W.BOOL]
    kernel.GenerateConsoleCtrlEvent.argtypes = [W.DWORD, W.DWORD]
    kernel.WriteConsoleInputW.argtypes = [W.HANDLE, ctypes.POINTER(InputRecord), W.DWORD, ctypes.POINTER(W.DWORD)]

    def check(ok):
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())

    def console_pids():
        pids = (W.DWORD * 8)()
        count = kernel.GetConsoleProcessList(pids, len(pids))
        if not 0 < count <= len(pids):
            raise RuntimeError(f'Unexpected Console process count: {count}')
        return sorted(pids[:count])

    def mode():
        value = W.DWORD()
        check(kernel.GetConsoleMode(handle, ctypes.byref(value)))
        return [value.value, kernel.GetConsoleCP(), kernel.GetConsoleOutputCP()]

    if console_pids() != [os.getpid()]:
        raise RuntimeError('Launcher must start alone in a private Console')
    check(kernel.SetConsoleCtrlHandler(None, False))
    handle = kernel.CreateFileW('CONIN$', 0xc0000000, 3, None, 3, 0, None)
    check(handle not in (None, ctypes.c_void_p(-1).value))
    stdout, stderr = directory / 'stdout.bin', directory / 'stderr.bin'
    exit_hook = directory / 'exit-hook.bin'
    busy_gate = directory / 'exit-hook.bin.busy'
    marker = b'signals:received SIGINT'
    actions = []
    child = None
    output = b''
    raw = None
    before = after = None
    error = None
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_BINARY)
        with os.fdopen(fd, 'rb') as stdin, stdout.open('wb') as out, stderr.open('wb') as err:
            try:
                before = mode()
                command = [*command, case, str(exit_hook)]
                env = {key: value for key, value in os.environ.items()
                       if key not in ('NODE_OPTIONS', 'NODE_PATH', 'NODE_EXTRA_CA_CERTS', 'NODE_ICU_DATA')}
                child = subprocess.Popen(command, cwd=directory, stdin=stdin, stdout=out, stderr=err, env=env)
                # A child inherits the ignore flag at launch. Enable it only for the launcher now.
                check(kernel.SetConsoleCtrlHandler(None, True))
                deadline = time.monotonic() + 12
                sent = 0
                while child.poll() is None and time.monotonic() < deadline:
                    output = stdout.read_bytes()
                    if case in ('raw', 'default-raw') and raw is None and b'signals:ready' in output:
                        raw = mode()
                        if case == 'raw':
                            key = InputRecord(1, KeyEvent(True, 1, 0x43, 0x2e, 3, 8))
                            count = W.DWORD()
                            check(kernel.WriteConsoleInputW(handle, ctypes.byref(key), 1, ctypes.byref(count)))
                            check(count.value == 1)
                            actions.append({'api': 'WriteConsoleInputW', 'character': 3, 'records': count.value})
                    first_ready = (b'signals:raw 03' if case == 'raw' else b'signals:ready') in output
                    if case.startswith('busy-'):
                        first_ready = first_ready and busy_gate.is_file()
                    should_send = (not sent and first_ready or sent == 1 and case == 'once' and marker in output)
                    if case != 'unref' and should_send:
                        pids = console_pids()
                        if pids != sorted([os.getpid(), child.pid]):
                            raise RuntimeError(f'Unexpected Console membership before delivery: {pids}')
                        check(kernel.GenerateConsoleCtrlEvent(0, 0))
                        actions.append({'api': 'GenerateConsoleCtrlEvent', 'event': 0, 'group': 0, 'pids': pids})
                        sent += 1
                    time.sleep(.01)
                if child.poll() is None:
                    raise RuntimeError('Owned Console child exceeded the deadline')
            finally:
                if child and child.poll() is None:
                    child.kill()
                    child.wait(timeout=5)
                after = mode()
    except (OSError, RuntimeError) as failure:
        error = str(failure)
    output = stdout.read_bytes()
    default = case in ('default', 'default-raw', 'once', 'busy-default')
    count = int(case in ('listen', 'once', 'raw', 'busy-listener'))
    checks = {
        'exit_status': child is not None and child.returncode == (0xc000013a if default else 0),
        'ready': b'signals:ready' in output,
        'identity': output.count(marker) == count and output.count(b'signals:received') == count,
        'before_exit_hook': (b'signals:beforeExit' in output) != default,
        'exit_hook': not exit_hook.exists() if default else exit_hook.is_file(),
        'mode_and_code_pages_restored': before == after,
    }
    if case in ('raw', 'default-raw'):
        checks['raw_observed'] = raw is not None and not raw[0] & 7
    if case == 'raw':
        checks['byte_before_signal'] = b'signals:raw 03' in output and marker in output and output.index(b'signals:raw 03') < output.index(marker)
    if case == 'busy-listener':
        checks['busy_callback_before_signal'] = (b'signals:busy-complete' in output and marker in output and
                                                 output.index(b'signals:busy-complete') < output.index(marker))
    return {'status': 'pass' if error is None and all(checks.values()) else 'fail',
            'argv': command, 'host': host_facts(), 'case': case, 'error': error, 'actions': actions,
            'exit_code': child.returncode if child is not None else None, 'checks': checks,
            'modes_before_raw_after': [before, raw, after], 'stdout': identity(stdout), 'stderr': identity(stderr),
            'inputs': [identity(arg) for arg in command[:-2] if Path(arg).is_file()],
            'busy_gate': identity(busy_gate) if busy_gate.is_file() else None,
            'exit_hook': identity(exit_hook) if exit_hook.is_file() else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--case', choices=('listen', 'default', 'once', 'raw', 'default-raw', 'unref',
                                           'busy-default', 'busy-listener'), required=True)
    parser.add_argument('--private', action='store_true')
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not args.private:
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 0
        return subprocess.run([sys.executable, __file__, '--private', *sys.argv[1:]], startupinfo=startup,
                              creationflags=subprocess.CREATE_NEW_CONSOLE, timeout=25).returncode
    args.report.parent.mkdir(parents=True, exist_ok=False)
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    result = run(command, args.report.parent.resolve(), args.case)
    write_json(args.report, result)
    return result['status'] != 'pass'


if __name__ == '__main__':
    raise SystemExit(main())
