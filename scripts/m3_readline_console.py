# SPDX-License-Identifier: MIT
"""Drive the original Readline fixture through a hidden classic Windows Console."""
import os
import json
from pathlib import Path, PureWindowsPath
import subprocess
import sys
import time

import m3_tty_classic_console as classic
from m3_checkpoint_c import fingerprint, record_path, require, verify_interval
from node_tty_evidence import READLINE_CHUNKS, READLINE_OUTPUT, READLINE_RECORDS
from workflow_support import write_json


DRIVER = 'scripts/m3_readline_console.py'
INPUT_READY = 'node-input.ready'
SDK = 'sdk'
ORACLE = 'oracle'
PRODUCT = 'product'
RESIZED = 'tty:resized 100x33'


def input_units():
    # Interleave ordinary UTF-16 units (including separate surrogate records)
    # with the two cursor keys, Enter, and raw Ctrl+C.
    special = {'\x1b[D': (0, 0x25, 0x4b, 0), '\x1b[C': (0, 0x27, 0x4d, 0),
               '\r': (13, 0x0d, 0x1c, 0), '\x03': (3, 0x43, 0x2e, 8)}
    for chunk in READLINE_CHUNKS:
        if chunk in special:
            yield special[chunk]
        else:
            encoded = chunk.encode('utf-16-le')
            for offset in range(0, len(encoded), 2):
                yield int.from_bytes(encoded[offset:offset + 2], 'little'), 0, 0, 0


def drive(side, argv, directory):
    import ctypes
    from ctypes import wintypes

    from m3_tty_console_bridge import interpreter_identity
    from node_buffer_acceptance import node_environment
    from node_clack_console import WindowsTerminal, check

    observation = {'executable': interpreter_identity(), 'argv': argv, 'cwd': str(directory),
                   'pid': os.getpid(), 'error': None}
    terminal = WindowsTerminal(argv, directory, False, node_environment(), side == SDK)
    gate = None
    sent = False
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
        observation['child_image'] = classic.process_image(kernel, terminal.child.pid)
        deadline = time.monotonic() + classic.CONSOLE_BUDGET
        while terminal.child.poll() is None and time.monotonic() < deadline:
            terminal.capture(.012)
            if (side != SDK and gate is None and (directory / INPUT_READY).is_file()
                    and terminal.frames and classic.READY_TEXT in terminal.frames[-1]['rows']):
                gate = len(terminal.frames) - 1
                observation['processes_at_ready'] = terminal.processes()
                terminal.observe_raw()
                for columns, rows in classic.DIMENSIONS[1:]:
                    terminal.resize(columns, rows)
                    terminal.capture(0)
            if gate is not None and not sent and RESIZED in ''.join(terminal.frames[-1]['rows']):
                for unit, key, scan, state in input_units():
                    terminal.key(unit, key, scan, state)
                    terminal.actions[-1].update(scan=scan, written=1)
                sent = True
        terminal.capture(0)
    except (OSError, RuntimeError) as error:
        observation['error'] = str(error)
    finally:
        before_borrower = len(terminal.frames) - 1
        cleanup = terminal.finish()
        observation.update(actions=terminal.actions, gate_frame=gate, before_borrower_frame=before_borrower,
                           cleanup=cleanup, child_pid=terminal.child.pid, exit_code=terminal.child.returncode)
        write_json(directory / classic.FRAMES, terminal.frames)
        write_json(directory / classic.OBSERVATION, observation)
    return int(observation['error'] is not None)


def actions_for(side):
    actions = [{'operation': 'configure C host Console baseline', 'codepage': 65001, 'window_input': True}
               ] if side == SDK else []
    dimensions = classic.DIMENSIONS[:1] if side == SDK else classic.DIMENSIONS
    for index, (columns, rows) in enumerate(dimensions):
        actions.append({'operation': 'resize Console buffer and window', 'columns': columns, 'rows': rows,
                        'window_readback': [columns, rows]})
        if index:
            actions.append({'operation': 'WriteConsoleInputW', 'event': 'WINDOW_BUFFER_SIZE_EVENT',
                            'columns': columns, 'rows': rows})
    if side != SDK:
        actions.extend({'operation': 'WriteConsoleInputW', 'unit': unit, 'virtual_key': key,
                        'scan': scan, 'state': state, 'written': 1}
                       for unit, key, scan, state in input_units())
    return actions


def verify_capture(command, argv, here, bridge, paths, side):
    verify_interval(command)
    require(command['argv'] == classic.command(bridge['executable']['path'], bridge['driver']['path'], [side, *argv])
            and record_path(command['cwd']) == here, 'Readline Console supervisor invocation differs')
    for stream, filename in zip(('stdout', 'stderr'), classic.LOGS, strict=True):
        require(record_path(command[f'{stream}_log']) == here / filename and paths[filename].read_bytes() == b'',
                'Readline Console launcher log differs: ' + stream)
    integer = classic.integer
    same_typed = classic.same_typed
    job = command['job']
    require(command['timed_out'] is False and integer(command['timeout_seconds'], classic.JOB_BUDGET, classic.JOB_BUDGET)
            and integer(command['exit_code'], 0, 0) and job['scope'] == 'owned non-breakaway Job'
            and all(job[key] is True for key in ('created_suspended', 'assigned_before_resume',
                                                 'terminate_owned_job', 'complete'))
            and integer(job['active_processes'], 0, 0) and job['live_job_members_before_cleanup'] == []
            and job['job_process_ids_before_cleanup'] == [] and integer(job['retained_processes_before_cleanup'], 0, 0),
            'Readline Console Job was not retired')

    observed = json.loads(paths[classic.OBSERVATION].read_bytes())
    require(observed['error'] is None, f"Readline Console observer failed: {observed['error']}")
    owner, child = observed['pid'], observed['child_pid']
    pids = (owner, child, job['leader_pid'])
    require(all(integer(pid, 1, 0xffffffff) for pid in pids) and len(set(pids)) == 3
            and observed['hidden_window'] is True, 'Readline hidden private Console identity differs')
    require(observed['executable'] == bridge['executable']
            and fingerprint(observed['executable']) == fingerprint(bridge['retained'])
            and observed['argv'] == argv and record_path(observed['cwd']) == here
            and PureWindowsPath(observed['child_image']) == PureWindowsPath(argv[0])
            and integer(observed['exit_code'], 0, 0), 'Readline actual Console process identity or exit differs')
    require(same_typed(observed['actions'], actions_for(side)), 'Readline native Console input/resize actions differ')
    cleanup = observed['cleanup']
    before, raw, after = cleanup['modes_before_raw_after']

    def valid_mode(mode):
        return (isinstance(mode, list) and len(mode) == 5
                and all(integer(value, 0, 0xffffffff) for value in mode[:3])
                and all(integer(page, 1, 65535) for page in mode[3:]))
    require(cleanup['supervisor_killed'] is False and cleanup['terminal_restored'] is True
            and cleanup['borrower_usable'] is True and same_typed(cleanup['processes_after'], [owner])
            and valid_mode(before) and before[0] & 7 == 7 and all(mode & 4 for mode in before[1:3])
            and same_typed(before, after)
            and (raw is None and before[0] & 8 and before[3:] == [65001, 65001]
                 if side == SDK else valid_mode(raw) and not raw[0] & 7),
            'Readline Console modes, code pages, borrower or owner retirement differ')
    verify_frames(json.loads(paths[classic.FRAMES].read_bytes()), observed, side)
    return before


def verify_frames(frames, observation, side):
    integer = classic.integer
    dimensions = classic.DIMENSIONS[:1] if side == SDK else classic.DIMENSIONS
    require(isinstance(frames, list) and 2 <= len(frames) <= 32, 'Readline Console frame inventory differs')
    sizes = []
    displays = []
    for frame in frames:
        columns, rows = frame['size']
        require(all(type(value) is int for value in (columns, rows)) and (columns, rows) in dimensions,
                'Readline Console dimensions differ')
        lines = frame['rows']
        require(isinstance(lines, list) and len(lines) == rows
                and all(isinstance(line, str) and len(line) <= columns and line == line.rstrip()
                        and not any(ord(char) < 32 for char in line) for line in lines),
                'Readline Console screen readback differs')
        sizes.append((columns, rows))
        # Console buffer output can wrap a marker across full-width rows.
        displays.append(''.join(lines))
    require(list(dict.fromkeys(sizes)) == list(dimensions) and sizes == sorted(sizes),
            'Readline Console physical resize sequence differs')
    gate, done = observation['gate_frame'], observation['before_borrower_frame']
    require(integer(done, 0, len(frames) - 2)
            and all(classic.BORROWER_TEXT not in display for display in displays[:done + 1])
            and classic.BORROWER_TEXT in displays[-1], 'Readline Console borrower screen output differs')
    if side == SDK:
        require(gate is None and displays[done].count('tty:sdk:restored') == 8
                and READLINE_RECORDS.decode() in displays[done], 'Readline SDK Console results differ')
        return
    require(integer(gate, 0, done - 2) and sizes[gate] == dimensions[0]
            and classic.READY_TEXT in frames[gate]['rows']
            and classic.same_typed(observation['processes_at_ready'], sorted((observation['pid'], observation['child_pid'])))
            and all(RESIZED not in display for size, display in zip(sizes, displays) if size != dimensions[-1]),
            'Readline Console readiness or resize timing differs')
    require_ordered_display(displays[done])


def require_ordered_display(display):
    markers = (RESIZED, READLINE_OUTPUT.decode(), 'readline:raw-ctrl-c', 'readline:restored')
    require(all(display.count(marker) == 1 for marker in markers)
            and [display.index(marker) for marker in markers] == sorted(display.index(marker) for marker in markers),
            'Readline resize, edited Unicode line, raw Ctrl+C or close result differs')


def main():
    action, side, *argv = sys.argv[1:]
    if side not in (PRODUCT, ORACLE, SDK):
        raise ValueError('Unknown Readline Console route')
    if action == '--launch-private-console':
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = subprocess.SW_HIDE
        owner = [sys.executable, '-B', str(Path(__file__).resolve()), '--observe-private-console', side, *argv]
        return subprocess.run(owner, startupinfo=startup, creationflags=subprocess.CREATE_NEW_CONSOLE,
                              timeout=classic.JOB_BUDGET - 1, check=False).returncode
    if action != '--observe-private-console':
        raise ValueError('Expected a private Readline Console request')
    directory = Path.cwd()
    try:
        return drive(side, argv, directory)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        write_json(directory / classic.OBSERVATION, {'error': str(error)})
        return 1


if __name__ == '__main__':
    sys.exit(main())
