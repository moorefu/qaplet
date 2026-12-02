#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run a public terminal fixture on a POSIX controlling PTY."""
import argparse
import os
import select
import signal
import struct
import subprocess
import time
from pathlib import Path

from foundation import host_facts
from node_tty_evidence import READLINE_OUTPUT, READLINE_PAYLOAD
from workflow_support import identity, now, write_json

PTY_WATCHDOG_SECONDS = 10
PTY_REAP_SECONDS = 5
PTY_TRANSCRIPT_LIMIT = 65536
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

    def controlling_terminal():
        os.setsid()
        fcntl.ioctl(0, termios.TIOCSCTTY, 0)

    def write_byte(byte):
        for accepted in write_pty(master, bytes((byte,)), transcript, deadline):
            actions.append({'operation': 'write PTY master', 'byte': byte, 'written': len(accepted)})

    master, slave = pty.openpty()
    error = None
    try:
        os.set_blocking(master, False)
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 24, 80, 0, 0))
        before = termios.tcgetattr(slave)
        shared_flags = fcntl.fcntl(slave, fcntl.F_GETFL)
        environment = os.environ if env is None else env
        child = subprocess.Popen(command, cwd=cwd, stdin=slave, stdout=slave, stderr=slave,
                                 preexec_fn=controlling_terminal, env={**environment, 'TERM': 'xterm-256color'})
        deadline = time.monotonic() + PTY_WATCHDOG_SECONDS
        raw = None
        ready = False
        try:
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
                            raw = termios.tcgetattr(slave)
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
                        raw = termios.tcgetattr(slave)
                        payload = {'unicode': UNICODE_PAYLOAD, 'readline': READLINE_PAYLOAD}.get(case, b'\x03')
                        for byte in payload:
                            write_byte(byte)
                            if case in ('unicode', 'readline'):
                                time.sleep(0.01)
                if child.poll() is not None:
                    break
        except (OSError, RuntimeError) as failure:
            error = str(failure)
        killed = child.poll() is None
        cleanup_deadline = time.monotonic() + PTY_REAP_SECONDS
        after = after_flags = None
        usable = False
        try:
            if killed:
                child.kill()
            child.wait(timeout=max(0, cleanup_deadline - time.monotonic()))
            after = termios.tcgetattr(slave)
            after_flags = fcntl.fcntl(slave, fcntl.F_GETFL)
            available = drain_pty(master, transcript, cleanup_deadline, PTY_TRANSCRIPT_LIMIT)
            usable = available and borrower_usable(master, slave, transcript, b'tty:borrower\n',
                                                  cleanup_deadline, after_flags)
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as failure:
            error = error or str(failure)
        checks = {
            'mode_restored': before == after,
            'flags_restored': shared_flags == after_flags,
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
                'profile': {'term': 'xterm-256color', 'columns': 80, 'rows': 24},
                'terminal_mode_before_raw_after': modes, 'flags_before_after': [shared_flags, after_flags],
                'timed_out_and_killed': killed, 'exit_code': child.returncode, 'checks': checks,
                'transcript': identity(log), 'status': 'pass' if error is None and all(checks.values()) else 'fail'}
        if error is not None:
            result['error'] = error
        if started_ns is not None:
            result['watchdog'] = {'timeout_seconds': PTY_WATCHDOG_SECONDS, 'reap_timeout_seconds': PTY_REAP_SECONDS,
                                  'started_monotonic_ns': started_ns, 'finished_monotonic_ns': finished_ns}
        return result
    finally:
        if child is not None and child.poll() is None:
            child.kill()
            child.wait(timeout=PTY_REAP_SECONDS)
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
    raise SystemExit(main())
