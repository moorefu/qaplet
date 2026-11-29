# SPDX-License-Identifier: MIT
"""Drive the wizard through a private native Windows Console."""
import ctypes
from ctypes import wintypes as W
import os
import subprocess
import time

from node_signals_console import InputRecord, KeyEvent


class Coord(ctypes.Structure):
    _fields_ = [('x', W.SHORT), ('y', W.SHORT)]


class Rectangle(ctypes.Structure):
    _fields_ = [('left', W.SHORT), ('top', W.SHORT), ('right', W.SHORT), ('bottom', W.SHORT)]


class Screen(ctypes.Structure):
    _fields_ = [('size', Coord), ('cursor', Coord), ('attributes', W.WORD),
                ('view', Rectangle), ('maximum', Coord)]


class WindowRecord(ctypes.Structure):
    _fields_ = [('kind', W.WORD), ('alignment', W.WORD), ('size', Coord), ('reserved', W.DWORD * 3)]


def check(ok):
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())


def console_api():
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    parameters = {
        'GetStdHandle': [W.DWORD],
        'GetConsoleProcessList': [ctypes.POINTER(W.DWORD), W.DWORD],
        'GetConsoleMode': [W.HANDLE, ctypes.POINTER(W.DWORD)],
        'SetConsoleMode': [W.HANDLE, W.DWORD],
        'GetConsoleScreenBufferInfo': [W.HANDLE, ctypes.POINTER(Screen)],
        'ReadConsoleOutputCharacterW': [W.HANDLE, W.LPWSTR, W.DWORD, Coord, ctypes.POINTER(W.DWORD)],
        'SetConsoleScreenBufferSize': [W.HANDLE, Coord],
        'SetConsoleWindowInfo': [W.HANDLE, W.BOOL, ctypes.POINTER(Rectangle)],
        'SetConsoleCtrlHandler': [W.LPVOID, W.BOOL],
        'GenerateConsoleCtrlEvent': [W.DWORD, W.DWORD],
        'WriteConsoleInputW': [W.HANDLE, ctypes.POINTER(InputRecord), W.DWORD, ctypes.POINTER(W.DWORD)],
        'WriteConsoleW': [W.HANDLE, W.LPCWSTR, W.DWORD, ctypes.POINTER(W.DWORD), W.LPVOID],
    }
    for name, types in parameters.items():
        getattr(kernel, name).argtypes = types
    kernel.GetStdHandle.restype = W.HANDLE
    return kernel


class WindowsTerminal:
    def __init__(self, command, cwd, eof, environment, sdk):
        self.kernel = console_api()
        self.handles = [self.kernel.GetStdHandle(stream) for stream in (-10, -11, -12)]
        self.stdin, self.stdout, _ = self.handles
        self.actions = []
        self.output = bytearray()
        self.frames = []
        self.last_frame = None
        self.raw = None
        if self.processes() != [os.getpid()]:
            raise RuntimeError('Launcher must start alone in a private Console')
        check(self.kernel.SetConsoleCtrlHandler(None, False))
        # Enable VT display in the fixed Console profile before the borrower starts.
        check(self.kernel.SetConsoleMode(self.stdout, self.mode()[1] | 4))
        if sdk:
            # The portable C host starts after the APE Console bootstrap, which uses this profile.
            check(self.kernel.SetConsoleMode(self.stdin, self.mode()[0] | 8))
            check(self.kernel.SetConsoleCP(65001))
            check(self.kernel.SetConsoleOutputCP(65001))
            self.actions.append({'operation': 'configure C host Console baseline', 'codepage': 65001, 'window_input': True})
        self.resize(80, 24)
        self.before = self.mode()
        if eof:
            input_path = cwd / 'empty-input'
            input_path.touch(exist_ok=False)
            with input_path.open('rb') as empty:
                self.child = subprocess.Popen(command, cwd=cwd, env=environment, stdin=empty)
            self.actions.append({'operation': 'stdin redirected to zero-byte file'})
        else:
            self.child = subprocess.Popen(command, cwd=cwd, env=environment)
        # Ignore our own signal only after launching the child, which inherits the flag.
        check(self.kernel.SetConsoleCtrlHandler(None, True))

    def processes(self):
        pids = (W.DWORD * 8)()
        count = self.kernel.GetConsoleProcessList(pids, len(pids))
        if not 0 < count <= len(pids):
            raise RuntimeError(f'Unexpected Console process count {count}')
        return sorted(pids[:count])

    def mode(self):
        value = W.DWORD()
        modes = []
        for handle in self.handles:
            check(self.kernel.GetConsoleMode(handle, ctypes.byref(value)))
            modes.append(value.value)
        return [*modes, self.kernel.GetConsoleCP(), self.kernel.GetConsoleOutputCP()]

    def observe_raw(self):
        self.raw = self.mode()
        if self.raw[0] & 7:
            raise RuntimeError('Input has not entered raw mode')

    def screen(self):
        screen = Screen()
        check(self.kernel.GetConsoleScreenBufferInfo(self.stdout, ctypes.byref(screen)))
        return screen

    def resize(self, columns, rows):
        size = self.screen().size
        check(self.kernel.SetConsoleScreenBufferSize(self.stdout, Coord(max(size.x, columns), max(size.y, rows))))
        view = Rectangle(0, 0, columns - 1, rows - 1)
        check(self.kernel.SetConsoleWindowInfo(self.stdout, True, ctypes.byref(view)))
        check(self.kernel.SetConsoleScreenBufferSize(self.stdout, Coord(columns, rows)))
        actual = self.screen()
        window = [actual.view.right - actual.view.left + 1, actual.view.bottom - actual.view.top + 1]
        if window != [columns, rows] or (actual.size.x, actual.size.y) != (columns, rows):
            raise RuntimeError(f'Console resize readback differs: {window}')
        self.actions.append({'operation': 'resize Console buffer and window', 'columns': columns, 'rows': rows,
                             'window_readback': window})
        if self.raw is not None:
            # Deliver the standalone Console's window-size notification through its real input queue.
            event = WindowRecord(4, 0, Coord(columns, rows))
            self.write_record(ctypes.cast(ctypes.byref(event), ctypes.POINTER(InputRecord)),
                              {'event': 'WINDOW_BUFFER_SIZE_EVENT', 'columns': columns, 'rows': rows})

    def capture(self, timeout=.025):
        time.sleep(timeout)
        dimensions = self.screen().size
        length = dimensions.x * dimensions.y
        data = ctypes.create_unicode_buffer(length)
        read = W.DWORD()
        check(self.kernel.ReadConsoleOutputCharacterW(self.stdout, data, length, Coord(0, 0), ctypes.byref(read)))
        cells = ''.join(data[:read.value])
        if cells == self.last_frame:
            return False
        self.last_frame = cells
        rows = [cells[offset:offset + dimensions.x].rstrip() for offset in range(0, len(cells), dimensions.x)]
        self.frames.append({'size': [dimensions.x, dimensions.y], 'rows': rows})
        frame = ''.join(row + ('\n' if len(row) < dimensions.x else '') for row in rows)
        converted = frame.encode('utf-16-le', 'surrogatepass').decode('utf-16-le', 'surrogatepass')
        self.output.extend(converted.encode('utf-8', 'surrogatepass') + b'\n')
        return True

    def key(self, unit, key=0, scan=0, state=0):
        event = InputRecord(1, KeyEvent(True, 1, key, scan, unit, state))
        self.write_record(ctypes.byref(event), {'unit': unit, 'virtual_key': key, 'state': state})
        time.sleep(.008)

    def write_record(self, pointer, details):
        count = W.DWORD()
        check(self.kernel.WriteConsoleInputW(self.stdin, pointer, 1, ctypes.byref(count)))
        if count.value != 1:
            raise RuntimeError('WriteConsoleInputW did not accept the input record')
        self.actions.append({'operation': 'WriteConsoleInputW', **details})

    def send(self, chunk):
        if chunk.startswith('\x1b[B'):
            self.key(0, 0x28, 0x50)
            chunk = chunk[3:]
        for unit in memoryview(chunk.encode('utf-16-le')).cast('H'):
            keys = {3: (0x43, 0x2e, 8), 13: (0x0d, 0x1c, 0)}
            self.key(unit, *keys.get(unit, (0, 0, 0)))

    def signal(self, case):
        pids = self.processes()
        if case != 'sigint' or pids != sorted([os.getpid(), self.child.pid]):
            raise RuntimeError(f'Unexpected Console signal request or membership {pids}')
        check(self.kernel.GenerateConsoleCtrlEvent(0, 0))
        self.actions.append({'operation': 'GenerateConsoleCtrlEvent', 'event': 'CTRL_C_EVENT', 'pids': pids})

    def finish(self):
        killed = self.child.poll() is None
        if killed:
            self.child.kill()
        self.child.wait(timeout=5)
        self.capture(0)
        after = self.mode()
        borrower = '\r\nCLACK-BORROWER\r\n'
        written = W.DWORD()
        check(self.kernel.WriteConsoleW(self.stdout, borrower, len(borrower), ctypes.byref(written), None))
        self.capture(0)
        processes = self.processes()
        return {'supervisor_killed': killed, 'modes_before_raw_after': [self.before, self.raw, after],
                'terminal_restored': self.before == after and processes == [os.getpid()], 'processes_after': processes,
                'borrower_usable': written.value == len(borrower) and b'CLACK-BORROWER' in self.output}
