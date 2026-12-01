# SPDX-License-Identifier: MIT
"""Observe the unchanged resize fixture in a hidden, native Windows Console."""
import json
import os
from pathlib import Path, PureWindowsPath
import subprocess
import sys
import time

from m3_checkpoint_c import fingerprint, record_path, require, verify_interval
from workflow_support import identity, now, write_json


DRIVER = 'scripts/m3_tty_classic_console.py'
DRIVERS = (DRIVER, 'scripts/m3_tty_console_bridge.py', 'scripts/node_clack_console.py',
           'scripts/node_signals_console.py', 'scripts/node_buffer_acceptance.py',
           'scripts/oracle_windows_process.py', 'scripts/svc_job_windows.py')
FRAMES = 'console-frames.json'
OBSERVATION = 'console-observation.json'
READY = 'resize.ready'
LOGS = ('console-launcher.stdout.log', 'console-launcher.stderr.log')
RAW_LIMITS = {FRAMES: 65536, OBSERVATION: 8192, READY: 0, **dict.fromkeys(LOGS, 4096)}
CONSOLE_BUDGET = 8
JOB_BUDGET = 20
DIMENSIONS = ((80, 24), (90, 31), (100, 33))
READY_TEXT = 'tty:ready'
RESIZED_TEXT = 'tty:resized 100x33'
BORROWER_TEXT = 'CLACK-BORROWER'


def command(interpreter, driver, argv):
    return [interpreter, '-B', driver, '--launch-private-console', *argv]


def process_image(kernel, pid):
    import ctypes
    from ctypes import wintypes as W

    from node_clack_console import check

    kernel.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
    kernel.OpenProcess.restype = W.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, ctypes.POINTER(W.DWORD)]
    kernel.CloseHandle.argtypes = [W.HANDLE]
    handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    check(handle)
    try:
        path = ctypes.create_unicode_buffer(32768)
        length = W.DWORD(len(path))
        check(kernel.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(length)))
        return str(Path(path.value).resolve())
    finally:
        check(kernel.CloseHandle(handle))


def drive(argv, directory):
    import ctypes
    from ctypes import wintypes

    from m3_tty_console_bridge import interpreter_identity
    from node_buffer_acceptance import node_environment
    from node_clack_console import WindowsTerminal, check

    observation = {'executable': interpreter_identity(), 'argv': argv, 'cwd': str(directory),
                   'pid': os.getpid(), 'error': None}
    terminal = WindowsTerminal(argv, directory, False, node_environment(), False)
    # The output is read from the private screen buffer throughout this probe.
    # The resize calls below never enter raw mode or write Console input records.
    actions = []
    gate = None

    def observe_resize():
        actual = terminal.screen()
        action = {**terminal.actions[-1], 'buffer_readback': [actual.size.x, actual.size.y]}
        actions.append(action)

    try:
        kernel = terminal.kernel
        kernel.GetConsoleWindow.argtypes = []
        kernel.GetConsoleWindow.restype = wintypes.HWND
        window = kernel.GetConsoleWindow()
        check(window)
        user = ctypes.WinDLL('user32', use_last_error=True)
        user.IsWindowVisible.argtypes = [wintypes.HWND]
        user.IsWindowVisible.restype = wintypes.BOOL
        observation['hidden_window'] = not user.IsWindowVisible(window)
        host_pid = wintypes.DWORD()
        user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        user.GetWindowThreadProcessId.restype = wintypes.DWORD
        check(user.GetWindowThreadProcessId(window, ctypes.byref(host_pid)))
        observation['console_host'] = {'pid': host_pid.value, 'image': process_image(kernel, host_pid.value)}
        observe_resize()
        deadline = time.monotonic() + CONSOLE_BUDGET
        while terminal.child.poll() is None and time.monotonic() < deadline:
            terminal.capture(.012)
            if gate is None and READY_TEXT in terminal.frames[-1]['rows'] and (directory / READY).is_file():
                gate = len(terminal.frames) - 1
                observation['processes_at_ready'] = terminal.processes()
                observation['child_image'] = process_image(kernel, terminal.child.pid)
                for columns, rows in DIMENSIONS[1:]:
                    terminal.resize(columns, rows)
                    observe_resize()
                    terminal.capture(0)
        terminal.capture(0)
    except (OSError, RuntimeError) as error:
        observation['error'] = str(error)
    finally:
        before_borrower = len(terminal.frames) - 1
        cleanup = terminal.finish()
        observation.update(actions=actions, gate_frame=gate, before_borrower_frame=before_borrower,
                           cleanup=cleanup, child_pid=terminal.child.pid, exit_code=terminal.child.returncode)
        write_json(directory / FRAMES, terminal.frames)
        write_json(directory / OBSERVATION, observation)
    return int(observation['error'] is not None)


def launch(argv):
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    owner = [sys.executable, '-B', str(Path(__file__).resolve()), '--observe-private-console', *argv]
    return subprocess.run(owner, startupinfo=startup, creationflags=subprocess.CREATE_NEW_CONSOLE,
                          timeout=JOB_BUDGET - 1, check=False).returncode


def run(directory, interpreter, driver, argv):
    from node_buffer_acceptance import node_environment
    from oracle_windows_process import OwnedProcess

    supervisor = command(interpreter, driver, argv)
    started_at = now()
    deadline = time.monotonic() + JOB_BUDGET
    with (directory / LOGS[0]).open('xb') as out, (directory / LOGS[1]).open('xb') as err, \
            open(os.devnull, 'rb') as inp:
        job = OwnedProcess(supervisor, directory, node_environment(), inp, {'stdout': out, 'stderr': err})
        try:
            while not job.done() and time.monotonic() < deadline:
                time.sleep(.012)
            completed = job.done()
            retained = job.live_descendants() if completed else 0
            # Windows may retire conhost just after its final console client.
            while retained and time.monotonic() < deadline:
                time.sleep(.012)
                retained = job.live_descendants()
            timed_out = not completed or retained != 0
            cleanup = job.retire()
            exit_code = job.wait()
        finally:
            job.close()
    return {'argv': supervisor, 'cwd': str(directory), 'started_at': started_at, 'finished_at': now(),
            'timeout_seconds': JOB_BUDGET, 'timed_out': timed_out, 'exit_code': exit_code, 'job': cleanup,
            'stdout_log': str(directory / LOGS[0]), 'stderr_log': str(directory / LOGS[1])}


def integer(value, low, high):
    return type(value) is int and low <= value <= high


def same_typed(observed, expected):
    return json.dumps(observed, sort_keys=True) == json.dumps(expected, sort_keys=True)


def verify_capture(record, argv, here, bridge, driver, paths):
    verify_interval(record)
    expected = command(bridge['executable']['path'], driver['path'], argv)
    require(record['argv'] == expected and record_path(record['cwd']) == here,
            'Hidden Console invocation differs')
    require(record_path(record['stdout_log']) == here / LOGS[0]
            and record_path(record['stderr_log']) == here / LOGS[1], 'Hidden Console launcher logs differ')
    observed = json.loads(paths[OBSERVATION].read_bytes())
    require(observed['error'] is None, f"Hidden Console observer failed: {observed['error']}")
    require(paths[LOGS[0]].read_bytes() == paths[LOGS[1]].read_bytes() == b'',
            'Hidden Console launcher reported an error')

    job = record['job']
    require(record['timed_out'] is False and integer(record['timeout_seconds'], JOB_BUDGET, JOB_BUDGET)
            and integer(record['exit_code'], 0, 0) and job['scope'] == 'owned non-breakaway Job'
            and all(job[key] is True for key in ('created_suspended', 'assigned_before_resume',
                                                 'terminate_owned_job', 'complete'))
            and integer(job['active_processes'], 0, 0) and job['live_job_members_before_cleanup'] == []
            and integer(job['retained_processes_before_cleanup'], 0, 0),
            'Hidden Console supervisor or process retirement differs')
    owner, child = observed['pid'], observed['child_pid']
    host = observed['console_host']
    host_image = PureWindowsPath(host['image'])
    pids = (owner, child, job['leader_pid'], host['pid'])
    require(all(integer(pid, 1, 0xffffffff) for pid in pids) and len(set(pids)) == 4
            and same_typed(observed['processes_at_ready'], sorted((owner, child)))
            and observed['hidden_window'] is True and host_image.is_absolute()
            and host_image.parent.name.casefold() == 'system32'
            and host_image.name.casefold() == 'conhost.exe', 'Hidden private Console membership differs')
    executable = observed['executable']
    require(executable == bridge['executable']
            and fingerprint(executable) == fingerprint(bridge['retained'])
            and observed['argv'] == argv and record_path(observed['cwd']) == here
            and PureWindowsPath(observed['child_image']) == PureWindowsPath(argv[0]),
            'Hidden Console executable, fixture arguments or working directory differ')
    require(integer(observed['exit_code'], 0, 0), f"Native resize process exit was {observed['exit_code']}")

    actions = [{'operation': 'resize Console buffer and window', 'columns': columns, 'rows': rows,
                'window_readback': [columns, rows], 'buffer_readback': [columns, rows]}
               for columns, rows in DIMENSIONS]
    require(same_typed(observed['actions'], actions), 'Native Console resize actions or readback differ')

    cleanup = observed['cleanup']
    before, active, after = cleanup['modes_before_raw_after']
    require(cleanup['supervisor_killed'] is False and cleanup['terminal_restored'] is True
            and cleanup['borrower_usable'] is True and same_typed(cleanup['processes_after'], [owner])
            and isinstance(before, list) and len(before) == 5
            and all(integer(mode, 0, 0xffffffff) for mode in before[:3])
            and before[0] & 7 == 7 and all(mode & 4 for mode in before[1:3])
            and all(integer(page, 1, 65535) for page in before[3:])
            and active is None and same_typed(before, after), 'Native Console mode restoration or borrower differs')
    verify_frames(json.loads(paths[FRAMES].read_bytes()), observed)


def verify_frames(frames, observed):
    require(isinstance(frames, list) and 4 <= len(frames) <= 32, 'Native Console frame inventory differs')
    sizes = []
    for frame in frames:
        size = frame['size']
        require(any(same_typed(size, list(dimensions)) for dimensions in DIMENSIONS),
                'Native Console frame dimensions differ')
        columns, rows = size
        lines = frame['rows']
        require(isinstance(lines, list) and len(lines) == rows
                and all(isinstance(line, str) and len(line) <= columns and line == line.rstrip()
                        and not any(ord(char) < 32 for char in line) for line in lines),
                'Native Console screen readback differs')
        sizes.append(tuple(size))
    require(list(dict.fromkeys(sizes)) == list(DIMENSIONS) and sizes == sorted(sizes),
            'Native Console frame resize order differs')
    gate, done = observed['gate_frame'], observed['before_borrower_frame']
    require(integer(gate, 0, len(frames) - 3) and integer(done, gate + 2, len(frames) - 2)
            and sizes[gate] == DIMENSIONS[0] and sizes[done] == DIMENSIONS[-1]
            and READY_TEXT in frames[gate]['rows'] and RESIZED_TEXT in frames[done]['rows']
            and all(RESIZED_TEXT not in frame['rows'] for index, frame in enumerate(frames)
                    if sizes[index] != DIMENSIONS[-1])
            and all(BORROWER_TEXT not in frame['rows'] for frame in frames[:done + 1])
            and RESIZED_TEXT in frames[-1]['rows'] and BORROWER_TEXT in frames[-1]['rows'],
            'Native Console readiness, resize callback or borrower output differs')


def main():
    action, *argv = sys.argv[1:]
    if action == '--launch-private-console':
        return launch(argv)
    if action != '--observe-private-console':
        raise ValueError('Expected a private resize Console request')
    directory = Path.cwd()
    try:
        return drive(argv, directory)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        write_json(directory / OBSERVATION, {'error': str(error)})
        return 1


if __name__ == '__main__':
    sys.exit(main())

