#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Invoke existing public native observers from inside the actual guest."""

import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def save_bytes(path):
    return base64.b64encode(path.read_bytes()).decode('ascii') if path.is_file() else None


def drop_root():
    Path.cwd().chmod(0o777)
    os.setgroups([])
    os.setgid(65534)
    os.setuid(65534)


def commander(case, side, command):
    import commander_acceptance as suite

    suite.APP = Path('/tmp/m3-platform/apps/commander-transform.mjs')
    suite.IMPORTS = Path('/tmp/m3-platform/apps/commander-original-imports.mjs')
    suite.FILE_ERRORS = Path('/tmp/m3-platform/apps/file-error-fields.mjs')
    suite.ROOT = Path('/payload')
    rows = suite.file_field_cases() if case.startswith('fields-') else suite.selected_cases()
    selected = next(row for row in rows if row.name == case.removeprefix('fields-'))
    if selected.denied:
        drop_root()
    fixture = suite.FILE_ERRORS if case.startswith('fields-') else None
    environment = {**os.environ, 'PATH': ''} if side == 'product' else dict(os.environ)
    body = suite.execute(selected, side, command, Path('/tmp/m3-platform/apps/node_modules'), Path.cwd(), Path.cwd(),
                         environment, fixture, retain=False)
    destination = Path.cwd() / selected.name / side / suite.DESTINATION
    body.update(variant=case, uid=os.getuid(), destination_bytes=save_bytes(destination))
    return body, all(body['checks'].values())


def clack(case, side, command):
    from node_clack_terminal import run

    body = run([*command, '/tmp/m3-platform/apps/cli.mjs', *(['--'] if side == 'product' else [])], Path.cwd(), case,
               terminal_budget=90, marker_timeout=22)
    body['raw'] = {name: save_bytes(Path(name)) for name in ('terminal.log', 'config.json', 'clack-error.json')}
    return body, body['status'] == 'pass'


def tty(case, command):
    from node_tty_pty import run

    log = Path('terminal.log')
    body = run(command, log, case, cwd=Path.cwd())
    body['raw'] = {name: save_bytes(Path(name)) for name in ('terminal.log', 'terminal.exit-hook', 'terminal.exit-hook.busy')}
    return body, body['status'] == 'pass'


def permission(case, command):
    drop_root()
    if case == 'permissions':
        Path('denied').write_bytes(b'secret')
        Path('denied').chmod(0)
        Path('readonly').mkdir(mode=0o555)
    else:
        Path('permission-denied').mkdir()
        Path('permission-readonly').mkdir()
        Path('permission-denied/file').write_bytes(b'private')
        Path('permission-readonly/file').write_bytes(b'kept')
        Path('permission-denied').chmod(0)
        Path('permission-readonly').chmod(0o555)
    with Path('stdin.bin').open('w+b') as stdin, Path('stdout.bin').open('w+b') as stdout, Path('stderr.bin').open('w+b') as stderr:
        result = subprocess.run(command, stdin=stdin, stdout=stdout, stderr=stderr, timeout=30, check=False)
    raw = {name: save_bytes(Path(name)) for name in ('stdout.bin', 'stderr.bin', 'mode.tmp')}
    return {'argv': command, 'uid': os.getuid(), 'exit_code': result.returncode, 'raw': raw}, (
        result.returncode == 0 and raw['stdout.bin'] == raw['stderr.bin'] == '')


def main():
    domain, case, side, *command = sys.argv[1:]
    if side == 'product' and (shutil.which('node') or shutil.which('npm')):
        raise ValueError('A product command sees uncontrolled Node or npm on PATH')
    if domain == 'clack':
        body, completed = clack(case, side, command)
    elif domain == 'commander':
        body, completed = commander(case, side, command)
    elif domain == 'tty':
        body, completed = tty(case, command)
    else:
        assert domain == 'permission', domain
        body, completed = permission(case, command)
    print(json.dumps({'domain': domain, 'case': case, 'side': side, 'observation': body}, ensure_ascii=True))
    return int(not completed)


if __name__ == '__main__':
    raise SystemExit(main())
