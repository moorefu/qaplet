#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Capture a package-external C terminal observer's public readbacks."""

import base64
import json
from pathlib import Path
import sys
import time

from foundation import host_facts
from node_clack_terminal import PosixTerminal
from node_tty_evidence import READLINE_ROUTES, native_handle_limit_proven, restoration_proven
from workflow_support import identity


def main():
    domain, case, side, *command = sys.argv[1:]
    assert domain == 'terminal-host' and side == 'product'
    routes = {'natural', 'exception', 'exit', 'stop', 'failed', 'close', 'stream-close', 'limits'}
    log = Path('terminal.log')
    terminal = PosixTerminal(command, Path.cwd(), False)
    deadline = time.monotonic() + 40
    while terminal.child.poll() is None and time.monotonic() < deadline:
        terminal.capture()
    cleanup = terminal.finish()
    log.write_bytes(terminal.output)
    checks = {'native_retirement': not cleanup['supervisor_killed'] and terminal.child.returncode == 0,
              'modes_and_flags_restored': cleanup['terminal_restored'], 'borrower_usable': cleanup['borrower_usable']}
    body = {'status': 'pass' if all(checks.values()) else 'fail', 'argv': command, 'checks': checks,
            'host': host_facts(), 'cleanup': cleanup, 'transcript': identity(log), 'exit_code': terminal.child.returncode}
    modes = Path('tty-sdk-modes.ndjson')
    handles = Path('tty-sdk-native-handle-limit.json')
    raw_modes = [json.loads(line) for line in modes.read_bytes().splitlines()] if modes.is_file() else []
    raw_handles = json.loads(handles.read_bytes()) if handles.is_file() else None
    restored = restoration_proven(raw_modes, READLINE_ROUTES if case == 'readline' else routes)
    admitted = case == 'readline' or native_handle_limit_proven(raw_handles, windows=False)
    body.update(restoration=restored, quota_recovery=admitted,
                raw={path.name: base64.b64encode(path.read_bytes()).decode('ascii') if path.is_file() else None
                     for path in (log, modes, handles)})
    print(json.dumps({'domain': domain, 'case': case, 'side': side, 'observation': body}, ensure_ascii=True))
    return int(body['status'] != 'pass' or not restored or not admitted)


if __name__ == '__main__':
    raise SystemExit(main())
