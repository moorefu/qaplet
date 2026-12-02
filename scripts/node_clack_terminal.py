#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise the original Clack wizard through real terminal input and output."""
import argparse
from contextlib import suppress
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryFile
import time

from foundation import host_facts
from node_tty_pty import (PtySessionChild, capture_pty, drain_pty, kill_pty_group, launch_pty, observe_retired_terminal,
                          terminal_mode, write_pty)
from node_tty_evidence import posix_status_flags_restored
from workflow_support import identity, write_json

LABEL = '中e\u0301🙂'
CONFIG = (json.dumps({'label': LABEL, 'format': 'pretty'}, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
CASES = ('success', 'long-wait', 'decline', 'escape', 'raw-ctrl-c', 'eof', 'sigint', 'sigterm', 'save-error')
SDK_CASES = ('host-stop', 'host-close', 'host-exit', 'host-failed', 'host-signal', 'timer-limit')
HOST_INTERRUPTS = ('host-stop', 'host-close', 'host-exit', 'host-failed')
TERMINAL_BUDGET = 45
WINDOWS_JOB_BUDGET = 55
HELD_TIMEOUT = 'held-timeout'
PTY_REAP_SECONDS = 5
PTY_DRAIN_LIMIT = 65536


def wait_for(terminal, marker, deadline, marker_timeout=8):
    deadline = min(deadline, time.monotonic() + marker_timeout)
    while time.monotonic() < deadline:
        terminal.capture()
        if marker in terminal.output:
            return
        if terminal.child.poll() is not None:
            break
    raise RuntimeError(f'Child did not display {marker!r}')


def dialog(terminal, case, deadline, marker_timeout=8):
    if case in HOST_INTERRUPTS:
        return
    wait_for(terminal, b'Config label', deadline, marker_timeout)
    if case == 'eof':
        return
    terminal.observe_raw()
    if case in ('escape', 'raw-ctrl-c'):
        terminal.send('\x1b' if case == 'escape' else '\x03')
        return
    if case == HELD_TIMEOUT:
        return
    if case == 'long-wait':
        started = time.monotonic()
        while time.monotonic() - started < 31:
            if time.monotonic() >= deadline:
                raise RuntimeError('Terminal deadline expired during input wait')
            terminal.capture()
            if terminal.child.poll() is not None:
                raise RuntimeError('Child exited while waiting for terminal input')
        terminal.actions.append({'operation': 'await input', 'seconds': time.monotonic() - started})
        terminal.resize(100, 33)
        wait_for(terminal, b'CLACK-RESIZE 100x33', deadline, marker_timeout)
    terminal.send('\r')
    wait_for(terminal, b'TRY-AGAIN', deadline, marker_timeout)
    for chunk in ('\x1b[200~', '中', 'e', '\u0301', '🙂', '\x1b[201~', '\r'):
        terminal.send(chunk)
    wait_for(terminal, b'Store config', deadline, marker_timeout)
    terminal.send('n\r' if case == 'decline' else '\r')
    if case == 'decline':
        return
    wait_for(terminal, b'Pick format', deadline, marker_timeout)
    terminal.send('\x1b[B\r')
    if case in ('sigint', 'sigterm'):
        wait_for(terminal, b'Saving', deadline, marker_timeout)
        terminal.signal(case)


class PosixTerminal:
    def __init__(self, command, cwd, eof, *, budget=TERMINAL_BUDGET):
        import fcntl
        import pty

        self.master, self.slave = pty.openpty()
        self.actions = []
        self.output = bytearray()
        self.raw = None
        try:
            os.set_blocking(self.master, False)
            self.resize(80, 24)
            self.before = self.mode()
            self.flags = fcntl.fcntl(self.slave, fcntl.F_GETFL)
            input_path = cwd / 'empty-input'
            input_path.touch(exist_ok=False)
            with input_path.open('rb') as empty:
                self.child = launch_pty(command, cwd=cwd, slave=self.slave, env=environment(),
                                        stdin=empty if eof else None, budget=budget)
        except BaseException:
            os.close(self.master)
            os.close(self.slave)
            raise
        if eof:
            self.actions.append({'operation': 'stdin redirected to zero-byte file'})

    def capture(self, timeout=.025):
        remaining = PTY_DRAIN_LIMIT - len(self.output)
        if not remaining:
            raise RuntimeError('PTY output exceeded the interaction budget')
        return capture_pty(self.master, self.output, timeout, remaining)

    @staticmethod
    def mode_words(attributes):
        return [*attributes[:6], [value[0] if isinstance(value, bytes) else value for value in attributes[6]]]

    def mode(self):
        return self.mode_words(terminal_mode(self.slave))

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
        deadline = time.monotonic() + PTY_REAP_SECONDS
        # Keep authored escape sequences and UTF-8 code points together when
        # the PTY can accept the whole chunk. Record only accepted bytes.
        for accepted in write_pty(self.master, chunk.encode(), self.output, deadline):
            self.actions.extend({'operation': 'write PTY', 'byte': byte} for byte in accepted)
        time.sleep(.008)

    def signal(self, case):
        import signal

        signum = getattr(signal, case.upper())
        self.child.send_signal(signum)
        self.actions.append({'operation': 'kill', 'pid': self.child.pid, 'signal': signum.name})

    def finish(self):
        killed = False
        held_session = isinstance(self.child, PtySessionChild)
        forced_group_actions = self.child.forced_group_actions if held_session else []
        deadline = time.monotonic() + PTY_REAP_SECONDS
        after = flags = error = None
        usable = False
        try:
            if self.child.poll() is None:
                if held_session:
                    killed = self.child.kill()
                else:
                    killed = kill_pty_group(self.child.pid, forced_group_actions)
            self.child.wait(timeout=max(0, deadline - time.monotonic()))
            after, flags, usable, error = observe_retired_terminal(
                self.master, self.slave, self.output, b'CLACK-BORROWER\n', deadline)
            if after is not None:
                after = self.mode_words(after)
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as failure:
            error = str(failure)
        finally:
            try:
                if held_session:
                    self.child.close()
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as failure:
                error = error or str(failure)
            finally:
                try:
                    if error is not None:
                        with suppress(OSError):
                            drain_pty(self.master, self.output, time.monotonic() + PTY_REAP_SECONDS,
                                      PTY_DRAIN_LIMIT - len(self.output))
                finally:
                    os.close(self.master)
                    os.close(self.slave)
        killed |= any(action['result'] == 0 for action in forced_group_actions)
        cleanup = {'supervisor_killed': killed, 'forced_group_actions': forced_group_actions,
                   'process_reaped': self.child.returncode is not None,
                   'modes_before_raw_after': [self.before, self.raw, after],
                   'flags_before_after': [self.flags, flags],
                   'terminal_restored': self.before == after and
                   posix_status_flags_restored(self.flags, flags, darwin=sys.platform == 'darwin'),
                   'borrower_usable': usable}
        if error is not None:
            cleanup['error'] = error
        return cleanup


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


def saved_error(directory, operand, child_pid):
    path = directory / 'clack-error.json'
    if not path.is_file():
        return None, False
    error = json.loads(path.read_bytes())
    fields = error['fields']
    reported_path = fields['path'].get('value')
    app_pid = error['processPid']
    path_operand = str(directory / operand) if os.name == 'nt' else operand
    expected_path = f'{os.path.normcase(os.path.normpath(path_operand))}.pending-{app_pid}'
    target = os.path.normcase(os.path.normpath(reported_path)) if isinstance(reported_path, str) else ''
    owned_path = type(app_pid) is int and app_pid > 0 and target == expected_path
    expected = {'code': {'present': True, 'value': 'ENOENT'}, 'syscall': {'present': True, 'value': 'open'},
                'path': {'present': True, 'value': reported_path}, 'dest': {'present': False}}
    values = {key: fields[key] for key in expected}
    errno = fields['errno']
    expected_errno = -4058 if os.name == 'nt' else -2
    passed = (error['name'] == 'Error' and error['isError'] is True and values == expected and owned_path and
              errno == {'present': True, 'value': expected_errno})
    return {'record': identity(path), 'error': error, 'native_child_pid': child_pid,
            'normalized_path': 'missing/config.json.pending-<pid>' if owned_path else None}, passed


def raw_readback(directory):
    path = directory / 'clack-sdk-raw.json'
    if not path.is_file():
        return None, False
    snapshot = json.loads(path.read_bytes())
    if os.name == 'nt':
        mask = 7
    else:
        import termios

        mask = termios.ICANON | termios.ISIG | termios.ECHO
    return {'record': identity(path), 'snapshot': snapshot}, snapshot['pending'] > 0 and not snapshot['mode'] & mask


def outcomes(output, config, case, exit_code):
    checks = {'exit_status': exit_code == (1 if case in ('save-error', 'timer-limit') else 0)}
    if case not in HOST_INTERRUPTS:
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
    elif case in HOST_INTERRUPTS:
        checks.update(config_absent=not config.exists(), application_did_not_continue=b'CONFIG-COMPLETE' not in output)
        if case == 'host-exit':
            checks['strong_exit'] = b'CLACK-SDK-EXIT 17' in output
        if case == 'host-failed':
            checks['core_failure'] = b'CLACK-SDK-FAILED DEADLINE_EXCEEDED' in output
    elif case == HELD_TIMEOUT:
        checks['config_absent'] = not config.exists()
    else:
        reason = {'decline': 'declined', 'escape': 'keypress', 'raw-ctrl-c': 'keypress', 'eof': 'EOF',
                  'sigint': 'SIGINT', 'sigterm': 'SIGTERM', 'host-signal': 'SIGTERM'}[case]
        checks.update(config_absent=not config.exists() and b'CONFIG-COMPLETE' not in output,
                      cancellation=f'CLACK-CANCEL {reason}'.encode() in output)
        if case == 'escape':
            checks['original_cancel_symbol'] = b'CLACK-CANCEL-SYMBOL' in output
    checks['staged_file_absent'] = not list(config.parent.glob(config.name + '.pending-*'))
    return checks


def run(command, directory, case, sdk=False, *, terminal_budget=TERMINAL_BUDGET, marker_timeout=8):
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
        terminal = PosixTerminal(command, directory, case == 'eof', budget=terminal_budget)
    error = None
    try:
        terminal.child.poll()
        deadline = time.monotonic() + (3 if case == HELD_TIMEOUT else terminal_budget)
        dialog(terminal, case, deadline, marker_timeout)
        if case == HELD_TIMEOUT:
            write_json(directory / 'held-ready.json', {'pid': terminal.child.pid, 'raw': terminal.raw})
            if os.name == 'nt':
                # Controlled supervisor fault: leave the real descendant blocked in its Console read.
                time.sleep(30)
        while terminal.child.poll() is None and time.monotonic() < deadline:
            terminal.capture()
        if terminal.child.poll() is None:
            raise RuntimeError('Child did not exit after dialog')
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as failure:
        error = str(failure)
    finally:
        cleanup = terminal.finish()
    error = error or cleanup.get('error')
    log = directory / 'terminal.log'
    log.write_bytes(terminal.output)
    evidence = {}
    if os.name == 'nt':
        frames = directory / 'console-frames.json'
        frames.write_text(json.dumps(terminal.frames) + '\n', encoding='utf-8')
        evidence['console_frames'] = identity(frames)
    checks = outcomes(terminal.output, config, case, terminal.child.returncode)
    if case == 'save-error':
        evidence['filesystem_error'], checks['filesystem_error'] = saved_error(directory, command[-1], terminal.child.pid)
    if case in HOST_INTERRUPTS:
        evidence['raw_readback'], checks['held_raw_read'] = raw_readback(directory)
    if sdk:
        checks['sdk_retired'] = b'CLACK-SDK-RETIRED' in terminal.output
    checks.update(terminal_restored=cleanup['terminal_restored'], borrower_usable=cleanup['borrower_usable'],
                  natural_reap=terminal.child.returncode is not None and not cleanup['supervisor_killed'])
    return {'status': 'pass' if error is None and all(checks.values()) else 'fail', 'case': case,
            'argv': command, 'host': host_facts(), 'exit_code': terminal.child.returncode, 'error': error,
            'checks': checks, 'cleanup': cleanup, 'actions': terminal.actions, 'transcript': identity(log),
            'evidence': evidence,
            'config': identity(config) if config.is_file() else None}


def private_console(argv):
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    return subprocess.run([sys.executable, __file__, '--private-console', *argv], startupinfo=startup,
                          creationflags=subprocess.CREATE_NEW_CONSOLE).returncode


def own_console_job(args):
    from oracle_windows_process import OwnedProcess

    output = args.report.resolve().with_suffix('.job.json')
    budget = 5 if args.case == HELD_TIMEOUT else WINDOWS_JOB_BUDGET
    deadline = time.monotonic() + budget
    with Path(os.devnull).open('rb') as stdin, TemporaryFile() as stdout, TemporaryFile() as stderr:
        command = [sys.executable, __file__, '--console-job-member', *sys.argv[1:]]
        job = OwnedProcess(command, Path.cwd(), dict(os.environ), stdin, {'stdout': stdout, 'stderr': stderr})
        try:
            while not job.done() and time.monotonic() < deadline:
                time.sleep(.025)
            leader_done = job.done()
            retained = job.live_descendants()
            # A completed launcher may still have a retiring process in the
            # Job's accounting. Wait for actual retirement under the same deadline.
            while leader_done and retained and time.monotonic() < deadline:
                time.sleep(.025)
                retained = job.live_descendants()
            timed_out = not leader_done or retained != 0
            if timed_out:
                job.facts['active_descendants_on_timeout'] = retained
            retired = job.retire()
            status = job.wait()
        finally:
            job.close()
        for stream, console in ((stdout, sys.stdout.buffer), (stderr, sys.stderr.buffer)):
            stream.seek(0)
            console.write(stream.read())
    evidence = {'timed_out': timed_out, 'budget_seconds': budget, 'job': retired, 'launcher_exit': status,
                'held_prompt': (args.report.parent / 'held-ready.json').is_file()}
    write_json(output, evidence)
    return 1 if timed_out or not retired['complete'] else status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--case', choices=tuple(case for case in (*CASES, *SDK_CASES, HELD_TIMEOUT)
                                               if os.name != 'nt' or case != 'sigterm'), required=True)
    parser.add_argument('--sdk', action='store_true', help='require the package-external C consumer retirement marker')
    parser.add_argument('--private-console', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--console-job-member', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if os.name == 'nt' and not args.private_console:
        if args.console_job_member:
            return private_console(sys.argv[2:])
        return own_console_job(args)
    directory = args.report.resolve().parent
    directory.mkdir(parents=True, exist_ok=False)
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    result = run(command, directory, args.case, args.sdk)
    write_json(args.report, result)
    return result['status'] != 'pass'


if __name__ == '__main__':
    raise SystemExit(main())
