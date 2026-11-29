#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run a public terminal fixture on a Linux controlling PTY."""
import argparse
import fcntl
import os
import pty
import select
import struct
import subprocess
import termios
import time
from pathlib import Path

from foundation import host_facts
from node_tty_evidence import READLINE_OUTPUT, READLINE_PAYLOAD
from workflow_support import identity, now, write_json

UNICODE_PAYLOAD = '中e\u0301🙂\x1b[A\x03'.encode()
UNICODE_OUTPUT = 'tty:text=中e\u0301🙂'.encode()


def run(command, log, case, cwd=None):
    started = now()
    inputs = [identity(arg) for arg in command if Path(arg).is_file()]
    master, slave = pty.openpty()
    child = None
    transcript = bytearray()
    actions = []

    def controlling_terminal():
        os.setsid()
        fcntl.ioctl(0, termios.TIOCSCTTY, 0)

    def capture():
        if select.select([master], [], [], 0.05)[0]:
            transcript.extend(os.read(master, 4096))

    try:
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 24, 80, 0, 0))
        before = termios.tcgetattr(slave)
        shared_flags = fcntl.fcntl(slave, fcntl.F_GETFL)
        child = subprocess.Popen(command, cwd=cwd, stdin=slave, stdout=slave, stderr=slave,
                                 preexec_fn=controlling_terminal, env={**os.environ, 'TERM': 'xterm-256color'})
        deadline = time.monotonic() + 10
        raw = None
        ready = False
        while time.monotonic() < deadline:
            capture()
            if not ready and b'tty:ready' in transcript:
                ready = True
                if case in ('resize', 'readline'):
                    for columns, rows in ((90, 31), (100, 33)):
                        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', rows, columns, 0, 0))
                        actions.append({'operation': 'TIOCSWINSZ', 'columns': columns, 'rows': rows})
                if case != 'resize':
                    raw = termios.tcgetattr(slave)
                    payload = {'unicode': UNICODE_PAYLOAD, 'readline': READLINE_PAYLOAD}.get(case, b'\x03')
                    for byte in payload:
                        written = os.write(master, bytes([byte]))
                        actions.append({'operation': 'write PTY master', 'byte': byte, 'written': written})
                        if case in ('unicode', 'readline'):
                            time.sleep(0.01)
            if child.poll() is not None:
                while select.select([master], [], [], 0)[0]:
                    capture()
                break
        killed = child.poll() is None
        if killed:
            child.kill()
        child.wait(timeout=5)
        after = termios.tcgetattr(slave)
        after_flags = fcntl.fcntl(slave, fcntl.F_GETFL)
        os.write(slave, b'tty:borrower\n')
        capture()
        checks = {
            'mode_restored': before == after,
            'flags_restored': shared_flags == after_flags,
            'borrower_usable': b'tty:borrower' in transcript,
            'process_reaped': child.returncode is not None,
            'exit_ok': child.returncode == 0 and not killed,
        }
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
        return {'argv': command, 'case': case, 'started_at': started, 'finished_at': now(),
                'inputs': inputs, 'host': host_facts(), 'cwd': str(cwd or Path.cwd()),
                'actions': actions,
                'profile': {'term': 'xterm-256color', 'columns': 80, 'rows': 24},
                'terminal_mode_before_raw_after': modes, 'flags_before_after': [shared_flags, after_flags],
                'timed_out_and_killed': killed, 'exit_code': child.returncode, 'checks': checks,
                'transcript': identity(log), 'status': 'pass' if all(checks.values()) else 'fail'}
    finally:
        if child is not None and child.poll() is None:
            child.kill()
            child.wait(timeout=5)
        os.close(slave)
        os.close(master)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True, type=Path)
    parser.add_argument('--case', choices=('raw', 'resize', 'unicode', 'stream-close', 'host', 'readline'), default='raw')
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    result = run(args.command[1:] if args.command[:1] == ['--'] else args.command,
                 args.report.with_suffix('.terminal.log'), args.case)
    write_json(args.report, result)
    return result['status'] != 'pass'


if __name__ == '__main__':
    raise SystemExit(main())
