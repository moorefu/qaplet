#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise the original Clack wizard through real terminal input and output."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from foundation import host_facts
from workflow_support import identity, write_json

LABEL = '中e\u0301🙂'
CONFIG = (json.dumps({'label': LABEL, 'format': 'pretty'}, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
CASES = ('success', 'long-wait', 'decline', 'raw-ctrl-c', 'eof', 'sigint', 'sigterm', 'save-error')
SDK_CASES = ('host-stop', 'host-close', 'host-signal', 'timer-limit')


def wait_for(terminal, marker, seconds=8):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        terminal.capture()
        if marker in terminal.output:
            return
        if terminal.child.poll() is not None:
            break
    raise RuntimeError(f'Child did not display {marker!r}')


def dialog(terminal, case):
    if case in ('host-stop', 'host-close'):
        return
    wait_for(terminal, b'Config label')
    if case == 'eof':
        return
    terminal.observe_raw()
    if case == 'raw-ctrl-c':
        terminal.send('\x03')
        return
    if case == 'long-wait':
        started = time.monotonic()
        while time.monotonic() - started < 31:
            terminal.capture()
            if terminal.child.poll() is not None:
                raise RuntimeError('Child exited while waiting for terminal input')
        terminal.actions.append({'operation': 'await input', 'seconds': time.monotonic() - started})
        terminal.resize(100, 33)
        wait_for(terminal, b'CLACK-RESIZE 100x33')
    terminal.send('\r')
    wait_for(terminal, b'TRY-AGAIN')
    for chunk in ('\x1b[200~', '中', 'e', '\u0301', '🙂', '\x1b[201~', '\r'):
        terminal.send(chunk)
    wait_for(terminal, b'Store config')
    terminal.send('n\r' if case == 'decline' else '\r')
    if case == 'decline':
        return
    wait_for(terminal, b'Pick format')
    terminal.send('\x1b[B\r')
    if case in ('sigint', 'sigterm'):
        wait_for(terminal, b'Saving')
        terminal.signal(case)


class PosixTerminal:
    def __init__(self, command, cwd, eof):
        import fcntl
        import pty
        import termios

        self.master, self.slave = pty.openpty()
        self.actions = []
        self.output = bytearray()
        self.raw = None
        self.child = None
        self.resize(80, 24)
        self.before = self.mode()
        self.flags = fcntl.fcntl(self.slave, fcntl.F_GETFL)

        def controlling_terminal():
            os.setsid()
            fcntl.ioctl(self.slave, termios.TIOCSCTTY, 0)

        input_path = cwd / 'empty-input'
        input_path.touch(exist_ok=False)
        with input_path.open('rb') as empty:
            self.child = subprocess.Popen(command, cwd=cwd, env=environment(), stdin=empty if eof else self.slave,
                                          stdout=self.slave, stderr=self.slave, preexec_fn=controlling_terminal)
        if eof:
            self.actions.append({'operation': 'stdin redirected to zero-byte file'})

    def capture(self, timeout=.025):
        import select

        if select.select([self.master], [], [], timeout)[0]:
            self.output.extend(os.read(self.master, 65536))
            return True
        return False

    def mode(self):
        import termios

        attributes = termios.tcgetattr(self.slave)
        return [*attributes[:6], [value[0] if isinstance(value, bytes) else value for value in attributes[6]]]

    def resize(self, columns, rows):
        import fcntl
        import struct
        import termios

        fcntl.ioctl(self.slave, termios.TIOCSWINSZ, struct.pack('HHHH', rows, columns, 0, 0))
        self.actions.append({'operation': 'TIOCSWINSZ', 'columns': columns, 'rows': rows})

    def observe_raw(self):
        import termios

        self.raw = self.mode()
        if self.raw[3] & (termios.ICANON | termios.ISIG | termios.ECHO):
            raise RuntimeError('Input has not entered raw mode')

    def send(self, chunk):
        for byte in chunk.encode():
            if os.write(self.master, bytes([byte])) != 1:
                raise RuntimeError('PTY write was short')
            self.actions.append({'operation': 'write PTY', 'byte': byte})
            time.sleep(.008)

    def signal(self, case):
        import signal

        signum = getattr(signal, case.upper())
        self.child.send_signal(signum)
        self.actions.append({'operation': 'kill', 'pid': self.child.pid, 'signal': signum.name})

    def finish(self):
        import fcntl

        killed = self.child.poll() is None
        if killed:
            self.child.kill()
        self.child.wait(timeout=5)
        while self.capture(0):
            pass
        after = self.mode()
        flags = fcntl.fcntl(self.slave, fcntl.F_GETFL)
        os.write(self.slave, b'CLACK-BORROWER\n')
        self.capture()
        os.close(self.master)
        os.close(self.slave)
        return {'supervisor_killed': killed, 'modes_before_raw_after': [self.before, self.raw, after],
                'flags_before_after': [self.flags, flags], 'terminal_restored': self.before == after and self.flags == flags,
                'borrower_usable': b'CLACK-BORROWER' in self.output}


def environment():
    excluded = {'NODE_OPTIONS', 'NODE_PATH', 'NODE_EXTRA_CA_CERTS', 'NODE_ICU_DATA', 'CI'}
    return {**{key: value for key, value in os.environ.items() if key.upper() not in excluded},
            'TERM': 'xterm-256color', 'LANG': 'C.UTF-8', 'NO_COLOR': '1'}


def ordered(output, *markers):
    offset = 0
    for marker in markers:
        index = output.find(marker, offset)
        if index < 0:
            return False
        offset = index + len(marker)
    return True


def outcomes(output, config, case, exit_code):
    checks = {'exit_status': exit_code == (1 if case in ('save-error', 'timer-limit') else 0)}
    if case not in ('host-stop', 'host-close'):
        checks['prompt_observed'] = b'Config label' in output
    if case in ('success', 'long-wait'):
        checks.update(config=config.is_file() and config.read_bytes() == CONFIG,
                      display_unicode='中é🙂'.encode() in output,
                      wizard_order=ordered(output, b'Config label', b'TRY-AGAIN', b'Store config',
                                           b'Pick format', b'Saving', b'Stored', b'CONFIG-COMPLETE'))
        if case == 'long-wait':
            checks['resize_observed'] = b'CLACK-RESIZE 100x33' in output
    elif case == 'save-error':
        checks.update(config_absent=not config.exists(),
                      error_order=ordered(output, b'Pick format', b'Saving', b'Save failed') and
                      ordered(output, b'Pick format', b'Saving', b'CLACK-ERROR ENOENT open'))
    elif case == 'timer-limit':
        checks.update(config_absent=not config.exists(),
                      budget_error=b'CLACK-ERROR ERR_QAPLET_LIMIT undefined RangeError' in output)
    elif case in ('host-stop', 'host-close'):
        checks.update(config_absent=not config.exists(), application_did_not_continue=b'CONFIG-COMPLETE' not in output)
    else:
        reason = {'decline': 'declined', 'raw-ctrl-c': 'keypress', 'eof': 'EOF',
                  'sigint': 'SIGINT', 'sigterm': 'SIGTERM', 'host-signal': 'SIGTERM'}[case]
        checks.update(config_absent=not config.exists() and b'CONFIG-COMPLETE' not in output,
                      cancellation=f'CLACK-CANCEL {reason}'.encode() in output)
    checks['staged_file_absent'] = not list(config.parent.glob(config.name + '.pending-*'))
    return checks


def run(command, directory, case, sdk=False):
    config = directory / 'config.json'
    if case == 'save-error':
        config = directory / 'missing' / config.name
    # The C host owns its cwd and supplies application argv explicitly. Use a relative
    # operand to keep the PE launcher’s native command conversion outside the JS case.
    command = [*command, config.relative_to(directory).as_posix() if sdk else str(config)]
    if os.name == 'nt':
        from node_clack_console import WindowsTerminal

        terminal = WindowsTerminal(command, directory, case == 'eof', environment(), sdk)
    else:
        terminal = PosixTerminal(command, directory, case == 'eof')
    error = None
    try:
        dialog(terminal, case)
        deadline = time.monotonic() + 8
        while terminal.child.poll() is None and time.monotonic() < deadline:
            terminal.capture()
        if terminal.child.poll() is None:
            raise RuntimeError('Child did not exit after dialog')
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as failure:
        error = str(failure)
    finally:
        cleanup = terminal.finish()
    log = directory / 'terminal.log'
    log.write_bytes(terminal.output)
    evidence = {}
    if os.name == 'nt':
        frames = directory / 'console-frames.json'
        frames.write_text(json.dumps(terminal.frames) + '\n', encoding='utf-8')
        evidence['console_frames'] = identity(frames)
    checks = outcomes(terminal.output, config, case, terminal.child.returncode)
    if sdk:
        checks['sdk_retired'] = b'CLACK-SDK-RETIRED' in terminal.output
    checks.update(terminal_restored=cleanup['terminal_restored'], borrower_usable=cleanup['borrower_usable'],
                  natural_reap=not cleanup['supervisor_killed'])
    return {'status': 'pass' if error is None and all(checks.values()) else 'fail', 'case': case,
            'argv': command, 'host': host_facts(), 'exit_code': terminal.child.returncode, 'error': error,
            'checks': checks, 'cleanup': cleanup, 'actions': terminal.actions, 'transcript': identity(log),
            'evidence': evidence,
            'config': identity(config) if config.is_file() else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--case', choices=tuple(case for case in (*CASES, *SDK_CASES)
                                               if os.name != 'nt' or case != 'sigterm'), required=True)
    parser.add_argument('--sdk', action='store_true', help='require the package-external C consumer retirement marker')
    parser.add_argument('--private-console', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if os.name == 'nt' and not args.private_console:
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 0
        return subprocess.run([sys.executable, __file__, '--private-console', *sys.argv[1:]], startupinfo=startup,
                              creationflags=subprocess.CREATE_NEW_CONSOLE, timeout=60).returncode
    directory = args.report.resolve().parent
    directory.mkdir(parents=True, exist_ok=False)
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    result = run(command, directory, args.case, args.sdk)
    write_json(args.report, result)
    return result['status'] != 'pass'


if __name__ == '__main__':
    raise SystemExit(main())
