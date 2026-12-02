#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run a public terminal fixture on a POSIX controlling PTY."""
import argparse
from contextlib import suppress
import errno
import os
import select
import signal
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

from foundation import host_facts
from node_tty_evidence import (READLINE_DARWIN_INPUT, READLINE_OUTPUT, READLINE_PAYLOAD, posix_status_flags_restored,
                               readline_pty_writes)
from workflow_support import identity, now, write_json

PTY_WATCHDOG_SECONDS = 10
PTY_REAP_SECONDS = 5
PTY_TRANSCRIPT_LIMIT = 65536
PTY_SESSION_HOLDER = sys.platform == 'darwin'
SESSION_MESSAGE = struct.Struct('!ci')
SESSION_PID = b'P'
SESSION_EXIT = b'X'
SESSION_SIGNAL = b'S'
SESSION_RETIRE = b'R'
SESSION_WATCHDOG = b'W'
SESSION_SETUP = {b'T': 'acquire controlling terminal', b'G': 'set foreground process group',
                 b'E': 'exec application'}
UNICODE_PAYLOAD = '中e\u0301🙂\x1b[A\x03'.encode()
UNICODE_OUTPUT = 'tty:text=中e\u0301🙂'.encode()
SIGNAL_CASES = {
    'signal-int': ('SIGINT', 'listen', False),
    'signal-term': ('SIGTERM', 'listen', False),
    'signal-default': ('SIGTERM', 'default', True),
    'signal-default-raw': ('SIGINT', 'default-raw', True),
    'signal-busy-default': ('SIGTERM', 'busy-default', True),
    'signal-busy-listener': ('SIGTERM', 'busy-listener', False),
    'signal-once': ('SIGINT', 'once', True),
    'signal-raw': ('SIGINT', 'raw', False),
    'signal-unref': (None, 'unref', False),
}


def read_session_message(channel, pending, timeout):
    deadline = time.monotonic() + timeout
    while len(pending) < SESSION_MESSAGE.size:
        if not select.select([channel], [], [], max(0, deadline - time.monotonic()))[0]:
            return None
        data = channel.recv(SESSION_MESSAGE.size - len(pending))
        if not data:
            raise EOFError
        pending.extend(data)
    message = SESSION_MESSAGE.unpack(pending)
    pending.clear()
    return message


def kill_pty_group(pgid, actions):
    result = 0
    try:
        os.killpg(pgid, signal.SIGKILL)
    except OSError as failure:
        result = failure.errno
        if result != errno.ESRCH:
            raise
    finally:
        actions.append({'operation': 'killpg', 'pgid': pgid, 'signal': 'SIGKILL', 'result': result})
    return result == 0


class PtySessionChild:
    """Observe the actual application through its controlling session's owner."""

    def __init__(self, command, *, cwd, stdin, slave, env, budget):
        self.command = command
        self.pid = self.returncode = self.startup_error = None
        self.incoming = bytearray()
        self.forced_group_actions = []
        self.startup_rejected = False
        self.channel, peer = socket.socketpair()
        try:
            with peer:
                self.holder = subprocess.Popen(
                    [sys.executable, '-B', str(Path(__file__).resolve()), '--session-holder',
                     str(peer.fileno()), str(budget + 2 * PTY_REAP_SECONDS), *command],
                    cwd=cwd, stdin=stdin, stdout=slave, stderr=slave, env=env,
                    pass_fds=(peer.fileno(),), start_new_session=True)
        except BaseException:
            self.channel.close()
            raise
        try:
            message = self.receive(PTY_REAP_SECONDS)
            if message is None:
                raise RuntimeError('PTY session holder timed out before launching the application')
            kind, value = message
            if kind in SESSION_SETUP:
                self.startup_rejected = True
                raise RuntimeError(f'PTY session holder could not {SESSION_SETUP[kind]}: {os.strerror(value)}')
            if kind != SESSION_PID or value <= 0:
                raise RuntimeError('PTY session holder did not report a valid application PID')
            self.pid = value
        except (OSError, RuntimeError) as failure:
            # Keep the endpoint and original PTY available to the caller for cleanup and diagnostics.
            self.startup_error = failure
        except BaseException:
            with suppress(OSError, RuntimeError, subprocess.TimeoutExpired):
                self.close()
            raise

    def receive(self, timeout):
        try:
            message = read_session_message(self.channel, self.incoming, timeout)
        except (EOFError, ConnectionError) as failure:
            raise RuntimeError('PTY session holder closed before reporting application status or retirement') from failure
        if message is not None and message[0] == SESSION_WATCHDOG:
            self.kill_unreaped_group()
            if message[1] == errno.ETIMEDOUT:
                raise RuntimeError('PTY session holder timed out reaping the application')
            raise RuntimeError('PTY session holder watchdog expired')
        return message

    def request(self, kind, value):
        # A closed peer may have queued the application's status before it died.
        with suppress(ConnectionError):
            self.channel.sendall(SESSION_MESSAGE.pack(kind, value))
        deadline = time.monotonic() + PTY_REAP_SECONDS
        while True:
            message = self.receive(max(0, deadline - time.monotonic()))
            if message is None:
                raise RuntimeError('PTY session holder timed out before acknowledging the request')
            reply, status = message
            if reply == kind:
                return status
            if reply != SESSION_EXIT or self.returncode is not None:
                raise RuntimeError('PTY session holder sent an unexpected response')
            self.returncode = status

    def poll(self):
        try:
            return self.wait(0)
        except subprocess.TimeoutExpired:
            return None

    def wait(self, timeout):
        if self.startup_error is not None:
            raise self.startup_error
        if self.returncode is None:
            message = self.receive(timeout)
            if message is None:
                raise subprocess.TimeoutExpired(self.command, timeout)
            kind, status = message
            if kind != SESSION_EXIT:
                raise RuntimeError('PTY session holder did not report application exit')
            self.returncode = status
        return self.returncode

    def send_signal(self, signum):
        error = self.request(SESSION_SIGNAL, signum)
        if error:
            raise OSError(error, os.strerror(error))

    def kill(self):
        try:
            self.send_signal(signal.SIGKILL)
        except ProcessLookupError:
            return False
        return True

    def close(self):
        if self.channel.fileno() == -1:
            return
        group_killed = False
        try:
            if not self.startup_rejected:
                forced = self.request(SESSION_RETIRE, 0)
                if forced not in (0, 1):
                    raise RuntimeError('PTY session holder sent an invalid retirement status')
                if forced:
                    group_killed = self.kill_unreaped_group()
        except (OSError, RuntimeError):
            if not self.forced_group_actions:
                self.kill_unreaped_group()
            self.holder.wait(timeout=PTY_REAP_SECONDS)
            raise
        finally:
            self.channel.close()
        try:
            status = self.holder.wait(timeout=PTY_REAP_SECONDS)
        except subprocess.TimeoutExpired:
            self.kill_unreaped_group()
            self.holder.wait(timeout=PTY_REAP_SECONDS)
            raise
        if status != 0 and not (group_killed and status == -signal.SIGKILL):
            raise RuntimeError(f'PTY session holder exited with status {status}')

    def kill_unreaped_group(self):
        # The holder leads the private foreground group. Its unreaped PID still
        # owns that number even after holder death. Never poll the holder before
        # this fallback and never signal the cached application PID here.
        return kill_pty_group(self.holder.pid, self.forced_group_actions)


def hold_pty_session(fd, budget, command):
    """Keep the Darwin session leader alive through the observer's terminal readbacks."""
    import fcntl
    import termios

    def handle_terminal_signal(signum, frame):
        # Caught dispositions become defaults in the exec'd application.
        pass

    def retire(child):
        killed = False
        if child.poll() is None:
            with suppress(ProcessLookupError):
                os.kill(child.pid, signal.SIGKILL)
                killed = True
        child.wait(timeout=PTY_REAP_SECONDS)
        return killed

    deadline = time.monotonic() + budget
    with socket.socket(fileno=fd) as channel:
        pending = bytearray()

        def reply(kind, value):
            channel.sendall(SESSION_MESSAGE.pack(kind, value))

        try:
            for signum in (signal.SIGHUP, signal.SIGINT, signal.SIGQUIT, signal.SIGTSTP, signal.SIGTTOU):
                signal.signal(signum, handle_terminal_signal)
            stage = b'T'
            try:
                fcntl.ioctl(1, termios.TIOCSCTTY, 0)
                stage = b'G'
                os.tcsetpgrp(1, os.getpgrp())
                stage = b'E'
                child = subprocess.Popen(command)
            except (OSError, ValueError) as failure:
                print(f'PTY session holder could not {SESSION_SETUP[stage]}: {failure}', file=sys.stderr, flush=True)
                reply(stage, getattr(failure, 'errno', None) or errno.EINVAL)
                return 1

            forced = reported = retiring = can_report = False
            try:
                reply(SESSION_PID, child.pid)
                while time.monotonic() < deadline:
                    status = child.poll()
                    if status is not None and not reported:
                        reply(SESSION_EXIT, status)
                        reported = True
                    request = read_session_message(channel, pending, min(.025, max(0, deadline - time.monotonic())))
                    if request is None:
                        continue
                    kind, signum = request
                    if kind == SESSION_RETIRE:
                        retiring = True
                        break
                    if kind != SESSION_SIGNAL:
                        raise RuntimeError('PTY observer sent an unexpected request')
                    error = errno.ESRCH
                    if child.returncode is None:
                        try:
                            # This process owns waitpid. An exited child still owns
                            # its PID until we reap it, so this kill cannot race PID reuse.
                            os.kill(child.pid, signum)
                        except OSError as failure:
                            error = failure.errno
                        else:
                            error = 0
                    forced |= error == 0 and signum == signal.SIGKILL
                    reply(SESSION_SIGNAL, error)
                can_report = True
            finally:
                clean_retirement = False
                try:
                    reap_error = 0
                    try:
                        forced = retire(child) or forced
                    except subprocess.TimeoutExpired:
                        reap_error = errno.ETIMEDOUT
                    if can_report:
                        if not reported and child.returncode is not None:
                            reply(SESSION_EXIT, child.returncode)
                        if not retiring or reap_error:
                            reply(SESSION_WATCHDOG, reap_error)
                        else:
                            reply(SESSION_RETIRE, int(forced))
                            clean_retirement = not forced
                        if not clean_retirement:
                            # Keep the group anchored until the observer acts or disconnects.
                            handoff_deadline = time.monotonic() + PTY_REAP_SECONDS
                            while (remaining := handoff_deadline - time.monotonic()) > 0:
                                if read_session_message(channel, pending, remaining) is None:
                                    break
                finally:
                    if not clean_retirement:
                        os.killpg(os.getpgrp(), signal.SIGKILL)
            return 0
        except (EOFError, BrokenPipeError, ConnectionResetError):
            return 0


def launch_pty(command, *, cwd, slave, env, budget, stdin=None):
    import fcntl
    import termios

    def controlling_terminal():
        os.setsid()
        fcntl.ioctl(1, termios.TIOCSCTTY, 0)

    if stdin is None:
        stdin = slave
    if PTY_SESSION_HOLDER:
        return PtySessionChild(command, cwd=cwd, stdin=stdin, slave=slave, env=env, budget=budget)
    return subprocess.Popen(command, cwd=cwd, stdin=stdin, stdout=slave, stderr=slave,
                            preexec_fn=controlling_terminal, env=env)


def read_pty(master, output, limit):
    try:
        block = os.read(master, min(limit, 4096))
    except BlockingIOError:
        return False
    output.extend(block)
    return bool(block)


def capture_pty(master, output, timeout, limit):
    return bool(limit > 0 and select.select([master], [], [], timeout)[0]
                and read_pty(master, output, limit))


def drain_pty(master, output, deadline, limit):
    end = len(output) + limit
    while len(output) < end and time.monotonic() < deadline:
        if not capture_pty(master, output, 0, end - len(output)):
            return True
    return False


def borrower_usable(master, slave, output, line, deadline, flags):
    import fcntl

    os.set_blocking(slave, False)
    try:
        if os.write(slave, line) != len(line):
            return False
    except BlockingIOError:
        return False
    finally:
        fcntl.fcntl(slave, fcntl.F_SETFL, flags)
    offset = len(output)
    # The PTY may apply ONLCR. Read the whole marker line across short reads.
    markers = (line, line.replace(b'\n', b'\r\n'))
    end = offset + max(map(len, markers))
    while len(output) < end and time.monotonic() < deadline:
        wait = min(.05, max(0, deadline - time.monotonic()))
        capture_pty(master, output, wait, end - len(output))
        if output[offset:] in markers:
            return True
    return False


def write_pty(master, data, output, deadline):
    remaining = data
    while remaining:
        if time.monotonic() >= deadline:
            raise RuntimeError('PTY input deadline expired')
        try:
            written = os.write(master, remaining)
        except BlockingIOError:
            capacity = PTY_TRANSCRIPT_LIMIT - len(output)
            wait = min(.05, max(0, deadline - time.monotonic()))
            readable, _, _ = select.select([master] if capacity else [], [master], [], wait)
            if readable:
                read_pty(master, output, capacity)
            continue
        if written == 0:
            raise RuntimeError('PTY master write made no progress')
        yield remaining[:written]
        remaining = remaining[written:]


def terminal_mode(slave):
    import termios

    try:
        return termios.tcgetattr(slave)
    except termios.error as failure:
        raise OSError(*failure.args) from failure


def observe_retired_terminal(master, slave, output, line, deadline):
    import fcntl

    mode = flags = error = None
    usable = False
    try:
        mode = terminal_mode(slave)
        flags = fcntl.fcntl(slave, fcntl.F_GETFL)
    except OSError as failure:
        error = str(failure)
    try:
        drained = drain_pty(master, output, deadline, PTY_TRANSCRIPT_LIMIT)
        usable = drained and flags is not None and borrower_usable(master, slave, output, line, deadline, flags)
    except OSError as failure:
        error = error or str(failure)
    return mode, flags, usable, error


def run(command, log, case, cwd=None, *, env=None):
    import fcntl
    import pty
    import termios

    started_ns = time.monotonic_ns() if env is not None else None
    started = now()
    inputs = [identity(arg) for arg in command if Path(arg).is_file()]
    child = None
    transcript = bytearray()
    actions = []
    profile = {'term': 'xterm-256color', 'columns': 80, 'rows': 24}
    # Darwin Readline receives each escape token in one write, without a forced gap
    # inside the token. Linux still exercises paced split keys.
    darwin_readline = case == 'readline' and sys.platform == 'darwin'
    if darwin_readline:
        profile['readline_input'] = READLINE_DARWIN_INPUT
    signal_case = SIGNAL_CASES.get(case)
    if signal_case:
        name, route, default = signal_case
        exit_hook = log.resolve().with_suffix('.exit-hook')
        busy_gate = Path(str(exit_hook) + '.busy')
        if exit_hook.exists() or busy_gate.exists():
            raise ValueError(f'Signal case artifacts already exist for {exit_hook}')
        command = [*command, route, str(exit_hook)]
        signum = getattr(signal, name) if name else None
        marker = f'signals:received {name}'.encode()
        expected_exit = -signum if default else 0
        sent = 0

    def send():
        child.send_signal(signum)
        actions.append({'operation': 'kill', 'pid': child.pid, 'signal': name, 'result': 0})

    def write_byte(byte):
        for accepted in write_pty(master, bytes((byte,)), transcript, deadline):
            actions.append({'operation': 'write PTY master', 'byte': byte, 'written': len(accepted)})

    def write_escape_token(token):
        for accepted in write_pty(master, token, transcript, deadline):
            actions.append({'operation': 'write PTY master', 'bytes': accepted.hex(), 'written': len(accepted)})
            if accepted != token:
                raise RuntimeError('PTY master accepted a partial Readline escape token')

    def observed_line(marker):
        return marker + b'\n' in transcript or marker + b'\r\n' in transcript

    master, slave = pty.openpty()
    error = None
    try:
        os.set_blocking(master, False)
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 24, 80, 0, 0))
        before = terminal_mode(slave)
        shared_flags = fcntl.fcntl(slave, fcntl.F_GETFL)
        environment = os.environ if env is None else env
        child = launch_pty(command, cwd=cwd, slave=slave, budget=PTY_WATCHDOG_SECONDS,
                           env={**environment, 'TERM': 'xterm-256color'})
        deadline = time.monotonic() + PTY_WATCHDOG_SECONDS
        raw = None
        ready = False
        readline_input_sent = readline_ctrl_c_sent = False
        try:
            child.poll()
            while time.monotonic() < deadline:
                remaining = PTY_TRANSCRIPT_LIMIT - len(transcript)
                if remaining == 0:
                    raise RuntimeError('PTY output exceeded the interaction budget')
                capture_pty(master, transcript, min(.05, max(0, deadline - time.monotonic())), remaining)
                if signal_case:
                    if (not ready and b'signals:ready' in transcript and
                            (not route.startswith('busy-') or busy_gate.is_file())):
                        ready = True
                        if route in ('raw', 'default-raw'):
                            raw = terminal_mode(slave)
                        if route == 'raw':
                            write_byte(3)
                        elif signum:
                            send()
                            sent += 1
                    if (route == 'raw' and not sent and b'signals:raw 03' in transcript or
                            route == 'once' and sent == 1 and marker in transcript):
                        send()
                        sent += 1
                elif not ready and b'tty:ready' in transcript:
                    ready = True
                    if case in ('resize', 'readline'):
                        for columns, rows in ((90, 31), (100, 33)):
                            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', rows, columns, 0, 0))
                            actions.append({'operation': 'TIOCSWINSZ', 'columns': columns, 'rows': rows})
                    if case != 'resize':
                        raw = terminal_mode(slave)
                        if case != 'readline':
                            payload = UNICODE_PAYLOAD if case == 'unicode' else b'\x03'
                            for byte in payload:
                                write_byte(byte)
                                if case == 'unicode':
                                    time.sleep(0.01)
                elif case == 'readline' and ready:
                    # Let the application observe resize before editing. If it exits
                    # before submitting the line, another Ctrl+C could flush its diagnostics.
                    if not readline_input_sent and observed_line(b'tty:resized 100x33'):
                        chunks = tuple(readline_pty_writes(whole_escape_tokens=darwin_readline))
                        for chunk in chunks[:-1]:
                            if len(chunk) == 1:
                                write_byte(chunk[0])
                            else:
                                write_escape_token(chunk)
                            time.sleep(0.01)
                        readline_input_sent = True
                    elif readline_input_sent and not readline_ctrl_c_sent and observed_line(READLINE_OUTPUT):
                        write_byte(READLINE_PAYLOAD[-1])
                        readline_ctrl_c_sent = True
                if child.poll() is not None:
                    break
        except (OSError, RuntimeError) as failure:
            error = str(failure)
        killed = False
        cleanup_deadline = time.monotonic() + PTY_REAP_SECONDS
        after = after_flags = None
        usable = False
        try:
            if child.poll() is None:
                killed = child.kill() is not False
            child.wait(timeout=max(0, cleanup_deadline - time.monotonic()))
            after, after_flags, usable, terminal_error = observe_retired_terminal(
                master, slave, transcript, b'tty:borrower\n', cleanup_deadline)
            error = error or terminal_error
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as failure:
            error = error or str(failure)
        if isinstance(child, PtySessionChild):
            try:
                child.close()
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as failure:
                error = error or str(failure)
        forced_group_actions = child.forced_group_actions if isinstance(child, PtySessionChild) else []
        killed |= any(action['result'] == 0 for action in forced_group_actions)
        if error is not None:
            with suppress(OSError):
                drain_pty(master, transcript, time.monotonic() + PTY_REAP_SECONDS,
                          PTY_TRANSCRIPT_LIMIT - len(transcript))
        checks = {
            'mode_restored': before == after,
            'flags_restored': posix_status_flags_restored(shared_flags, after_flags, darwin=sys.platform == 'darwin'),
            'borrower_usable': usable,
            'process_reaped': child.returncode is not None,
            'exit_ok': child.returncode == (expected_exit if signal_case else 0) and not killed,
        }
        if signal_case:
            checks['ready'] = ready
            received = int(route in ('listen', 'once', 'raw', 'busy-listener'))
            checks['signal_identity'] = transcript.count(marker) == received and transcript.count(b'signals:received') == received
            checks['before_exit_hook'] = (b'signals:beforeExit' in transcript) != default
            checks['exit_hook'] = not exit_hook.exists() if default else (
                exit_hook.is_file() and exit_hook.read_bytes() == b'signals:exit\n')
            if route in ('raw', 'default-raw'):
                checks['raw_observed'] = raw is not None and not raw[3] & (termios.ICANON | termios.ISIG | termios.ECHO)
            if route == 'raw':
                checks['raw_before_signal'] = (b'signals:raw 03' in transcript and marker in transcript and
                                               transcript.index(b'signals:raw 03') < transcript.index(marker))
            if route == 'busy-listener':
                checks['busy_callback_before_signal'] = (b'signals:busy-complete' in transcript and marker in transcript and
                    transcript.index(b'signals:busy-complete') < transcript.index(marker))
        else:
            if case in ('resize', 'readline'):
                checks['resize_observed'] = b'tty:resized 100x33' in transcript
            if case == 'stream-close':
                checks['direction_closed'] = b'tty:input-closed' in transcript
            elif case not in ('host', 'resize'):
                checks['raw_observed'] = raw is not None and not raw[3] & (termios.ICANON | termios.ISIG | termios.ECHO)
                marker = {'unicode': UNICODE_OUTPUT, 'readline': READLINE_OUTPUT}.get(case, b'tty:received')
                checks['terminal_payload_observed'] = marker in transcript
            if case == 'readline':
                checks['raw_ctrl_c'] = b'readline:raw-ctrl-c' in transcript
                checks['readline_closed'] = b'readline:restored' in transcript
        log.write_bytes(transcript)
        modes = [[*mode[:6], [value[0] if isinstance(value, bytes) else value for value in mode[6]]]
                 if mode is not None else None for mode in (before, raw, after)]
        finished = now()
        finished_ns = time.monotonic_ns() if started_ns is not None else None
        result = {'argv': command, 'case': case, 'started_at': started, 'finished_at': finished,
                'inputs': inputs, 'host': host_facts(), 'cwd': str(cwd or Path.cwd()),
                'actions': actions, 'exit_hook': identity(exit_hook) if signal_case and exit_hook.is_file() else None,
                'busy_gate': identity(busy_gate) if signal_case and busy_gate.is_file() else None,
                'profile': profile,
                'terminal_mode_before_raw_after': modes, 'flags_before_after': [shared_flags, after_flags],
                'timed_out_and_killed': killed, 'forced_group_actions': forced_group_actions,
                'exit_code': child.returncode, 'checks': checks,
                'transcript': identity(log), 'status': 'pass' if error is None and all(checks.values()) else 'fail'}
        if error is not None:
            result['error'] = error
        if started_ns is not None:
            result['watchdog'] = {'timeout_seconds': PTY_WATCHDOG_SECONDS, 'reap_timeout_seconds': PTY_REAP_SECONDS,
                                  'started_monotonic_ns': started_ns, 'finished_monotonic_ns': finished_ns}
        return result
    finally:
        try:
            if isinstance(child, PtySessionChild):
                child.close()
            elif child is not None and child.poll() is None:
                child.kill()
                child.wait(timeout=PTY_REAP_SECONDS)
        finally:
            os.close(slave)
            os.close(master)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True, type=Path)
    parser.add_argument('--case', choices=('raw', 'resize', 'unicode', 'stream-close', 'host', 'readline',
                                            *SIGNAL_CASES), default='raw')
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    result = run(args.command[1:] if args.command[:1] == ['--'] else args.command,
                 args.report.with_suffix('.terminal.log'), args.case)
    write_json(args.report, result)
    return result['status'] != 'pass'


if __name__ == '__main__':
    if sys.argv[1:2] == ['--session-holder']:
        _, _, fd, budget, *command = sys.argv
        raise SystemExit(hold_pty_session(int(fd), float(budget), command))
    raise SystemExit(main())
