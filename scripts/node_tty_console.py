#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run a public Node terminal fixture on the native Windows pseudoconsole."""
import argparse
import json
from pathlib import Path

from m2_tty_terminal import conpty
from node_tty_evidence import (READLINE_CHUNKS, READLINE_OUTPUT, READLINE_PAYLOAD, READLINE_RECORDS,
                               READLINE_ROUTES, native_handle_limit_proven, restoration_proven)
from workflow_support import identity, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--case', choices=('raw', 'resize', 'unicode', 'host', 'readline', 'readline-oracle',
                                           'readline-host'), default='raw')
    parser.add_argument('--unicode-chunks', choices=('bytes', 'scalars'), default='bytes')
    parser.add_argument('--producer', type=Path)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if args.producer:
        producer = json.loads(args.producer.read_text())
        if producer['status'] != 'pass' or producer['scope'] != 'node-tty-consume':
            raise ValueError('Successful Ubuntu Node TTY consumer is required')
        binary = producer['artifacts'][0]
        fixture_key = 'readline_fixture' if args.case == 'readline-host' else 'fixture'
        fixture = producer['terminal_consumer'][fixture_key]
        if (args.case == 'host' and producer['terminal_consumer'].get('native_handle_limit_readback') !=
                'tty-sdk-native-handle-limit.json'):
            raise ValueError('Ubuntu Node TTY producer must declare the native handle limit readback')
        for supplied, expected in ((command[0], binary), (command[1], fixture)):
            actual = identity(supplied)
            if any(actual[key] != expected[key] for key in ('size_bytes', 'sha256')):
                raise ValueError('Windows consumer inputs differ from the Ubuntu producer')
    directory = args.report.resolve().with_suffix('')
    directory.mkdir(parents=True, exist_ok=False)
    unicode_payload = tuple(bytes([byte]) for byte in '中e\u0301🙂\x1b[A\x03'.encode())
    if args.unicode_chunks == 'scalars':
        unicode_payload = tuple(chunk.encode() for chunk in ('中', 'e\u0301', '🙂', '\x1b[A', '\x03'))
    payload = {'raw': (b'\x03',), 'unicode': unicode_payload}.get(args.case)
    readline_cli = args.case in ('readline', 'readline-oracle')
    if readline_cli:
        payload = (tuple(bytes([byte]) for byte in READLINE_PAYLOAD) if args.unicode_chunks == 'bytes' else
                   tuple(chunk.encode() for chunk in READLINE_CHUNKS))
    record, output = conpty(command, directory, 15, node_input=payload)
    marker = {'raw': b'tty:received', 'resize': b'tty:resized 100x33',
              'unicode': 'tty:text=中e\u0301🙂'.encode(), 'host': b'tty:sdk:restored',
              'readline': READLINE_OUTPUT, 'readline-oracle': READLINE_OUTPUT, 'readline-host': READLINE_RECORDS}[args.case]
    passed = (not record['error'] and not record['timed_out'] and record['exit_code'] == 0 and
              marker in output and all(record['cleanup'].values()))
    if args.case == 'host':
        mode_log = directory / 'tty-sdk-modes.ndjson'
        modes = [json.loads(line) for line in mode_log.read_text().splitlines()] if mode_log.is_file() else []
        handle_log = directory / 'tty-sdk-native-handle-limit.json'
        handles = json.loads(handle_log.read_text()) if handle_log.is_file() else None
        routes = {'natural', 'exception', 'exit', 'stop', 'failed', 'close', 'stream-close', 'limits',
                  'console-records', 'console-resize'}
        passed = (passed and restoration_proven(modes, routes)
                  and 'tty:text=中e\u0301🙂'.encode() in output and b'tty:resized 100x33' in output)
        passed = passed and native_handle_limit_proven(handles, windows=True)
        record.update(modes=modes, mode_log=identity(mode_log) if mode_log.is_file() else None,
                      native_handle_limit=handles,
                      native_handle_limit_readback=identity(handle_log) if handles is not None else None)
    if args.case == 'readline-host':
        mode_log = directory / 'tty-sdk-modes.ndjson'
        modes = [json.loads(line) for line in mode_log.read_text().splitlines()] if mode_log.is_file() else []
        passed = passed and restoration_proven(modes, READLINE_ROUTES | {'readline-records'})
        record.update(modes=modes, mode_log=identity(mode_log) if mode_log.is_file() else None)
    if readline_cli:
        checks = {'raw_ctrl_c': b'readline:raw-ctrl-c' in output, 'readline_closed': b'readline:restored' in output}
        if args.case == 'readline':
            checks['resize_observed'] = b'tty:resized 100x33' in output
        passed = passed and all(checks.values())
        record.update(readline_checks=checks)
    if args.producer:
        record.update(producer=identity(args.producer), artifact=identity(command[0]), fixture=identity(command[1]))
    record.update(status='pass' if passed else 'fail', case=args.case,
                  unicode_chunks=args.unicode_chunks if args.case == 'unicode' or readline_cli else None,
                  profile={'backend': 'Windows system ConPTY', 'columns': 80, 'rows': 24},
                  display_marker=marker.decode(), display_observed=marker in output)
    write_json(args.report, record)
    return not passed


if __name__ == '__main__':
    raise SystemExit(main())
