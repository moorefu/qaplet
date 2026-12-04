#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Give a child actual standard Console handles inside its private ConPTY."""
from contextlib import ExitStack
import ctypes
from ctypes import wintypes as W
import msvcrt
import os
from pathlib import Path
import subprocess
import sys
import time

from node_buffer_acceptance import node_environment
from node_clack_console import check, console_api
from workflow_support import identity, write_json


MODE_LOG = 'console-modes.json'


def interpreter_identity():
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.GetModuleFileNameW.argtypes = [W.HMODULE, W.LPWSTR, W.DWORD]
    kernel.GetModuleFileNameW.restype = W.DWORD
    path = ctypes.create_unicode_buffer(32768)
    length = kernel.GetModuleFileNameW(None, path, len(path))
    check(0 < length < len(path))
    return identity(path.value)


def run(command, gate):
    executable = interpreter_identity()
    kernel = console_api()
    kernel.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, W.LPVOID, W.DWORD, W.DWORD, W.HANDLE]
    kernel.CreateFileW.restype = W.HANDLE

    def open_console(name, mode):
        handle = kernel.CreateFileW(name, 0xc0000000, 3, None, 3, 0, None)
        check(handle not in (None, ctypes.c_void_p(-1).value))
        return os.fdopen(msvcrt.open_osfhandle(handle, os.O_BINARY), mode)

    def snapshot(handles):
        flags = []
        for handle in handles:
            value = W.DWORD()
            check(kernel.GetConsoleMode(handle, ctypes.byref(value)))
            flags.append(value.value)
        return [*flags, kernel.GetConsoleCP(), kernel.GetConsoleOutputCP()]

    with ExitStack() as stack:
        stdio = [stack.enter_context(open_console(name, mode))
                 for name, mode in [('CONIN$', 'rb'), ('CONOUT$', 'wb'), ('CONOUT$', 'wb')]]
        handles = [msvcrt.get_osfhandle(stream.fileno()) for stream in stdio]
        # Establish a reproducible baseline after opening the actual endpoints.
        for handle, mode in zip(handles, (503, 15, 15), strict=True):
            check(kernel.SetConsoleMode(handle, mode))
        check(kernel.SetConsoleCP(437))
        check(kernel.SetConsoleOutputCP(1252))
        before = snapshot(handles)
        active = None
        child = subprocess.Popen(command, stdin=stdio[0], stdout=stdio[1], stderr=stdio[2],
                                 env=node_environment())
        deadline = time.monotonic() + 10
        try:
            while child.poll() is None and time.monotonic() < deadline:
                observed = snapshot(handles)
                if not observed[0] & 7:
                    if active is None and gate:
                        Path('node-input.ready').touch(exist_ok=False)
                    active = observed
                time.sleep(.002)
            killed = child.poll() is None
            if killed:
                child.kill()
            child.wait(timeout=3)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=2)
        after = snapshot(handles)
        written = W.DWORD()
        marker = '\r\ntty:borrower\r\n'
        check(kernel.WriteConsoleW(handles[1], marker, len(marker), ctypes.byref(written), None))
        write_json(Path(MODE_LOG), {'executable': executable, 'argv': command, 'pid': child.pid,
                                  'exit_code': child.returncode,
                                  'timed_out': killed, 'borrower_written': written.value,
                                  'before_raw_after': [before, active, after]})
    return 124 if killed else child.returncode


if __name__ == '__main__':
    gate = sys.argv[1:2] == ['--input-gate']
    sys.exit(run(sys.argv[2 if gate else 1:], gate))
