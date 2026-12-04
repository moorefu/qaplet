#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and run the outside-source public Node terminal consumer."""
import json
import os
import shutil

import ape_helpers
from build_ape import audit, identity, publish_ape, run
from input_lock import consumption_purpose
from node_tty_evidence import READLINE_ROUTES, native_handle_limit_proven, restoration_proven
from node_tty_pty import run as run_pty
from sdk_link import link_portable

NAME = 'qaplet-node-tty'
FIXTURE = 'tty-sdk.mjs'
READLINE_FIXTURE = 'sdk-terminal-held.mjs'
HANDLE_READBACK = 'tty-sdk-native-handle-limit.json'
ROUTES = {'natural', 'exception', 'exit', 'stop', 'failed', 'close', 'stream-close', 'limits'}


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    (work / 'tmp').mkdir(parents=True)
    source, archive, target = sdk / 'host-node-tty.c', sdk / 'lib/libqaplet.a', work / 'host.o'
    environment = dict(os.environ, TMPDIR=str(work / 'tmp'), SOURCE_DATE_EPOCH='0', LC_ALL='C',
                       TZ='UTC', BUILDLOG=str(output / (NAME + '.build-commands.log')))
    run(report, directory, NAME + '-compile',
        [tree / 'bin/cosmocc', '-Os', '-D_GNU_SOURCE', '-I' + str(sdk / 'include'),
         '-ffile-prefix-map=' + str(sdk) + '=sdk', '-c', source, '-o', target],
        args.compile_timeout, work, environment)
    link_portable(args, report, directory, tree, helpers, NAME, [target, archive], work / (NAME + '.com'),
                  work, environment)
    publish_ape(work, output, NAME, helpers,
                ape_helpers.source_cache(args.helper_source_cache.resolve(),
                                         consumption_purpose('build', args.controlled_probe)))
    report['artifacts'].append(audit(args, report, directory, tree, NAME, output))
    shutil.copyfile(sdk / 'node-tty' / FIXTURE, output / FIXTURE)
    shutil.copyfile(sdk / 'node-readline' / READLINE_FIXTURE, output / READLINE_FIXTURE)
    report['terminal_consumer'] = {'source': identity(source), 'archive': identity(archive),
                                   'fixture': identity(output / FIXTURE), 'private_headers': False,
                                   'readline_fixture': identity(output / READLINE_FIXTURE),
                                   'native_handle_limit_readback': HANDLE_READBACK}


def run_supplied(args, report, directory, output, loader):
    work = directory / NAME
    work.mkdir()
    artifact, fixture = output / (NAME + '.com'), output / FIXTURE
    observed = run_pty(list(map(str, [*loader, artifact, fixture])), work / 'terminal.log', 'host', cwd=work)
    path = work / 'tty-sdk-modes.ndjson'
    modes = [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []
    handle_path = work / HANDLE_READBACK
    handles = json.loads(handle_path.read_text()) if handle_path.is_file() else None
    passed = (observed['status'] == 'pass' and restoration_proven(modes, ROUTES)
              and native_handle_limit_proven(handles, windows=False))
    report['cases'].append({'case_id': '32-tty-sdk-restoration', 'required': True,
                            'status': 'pass' if passed else 'fail', 'terminal': observed,
                            'modes': modes, 'mode_log': identity(path) if path.is_file() else None,
                            'native_handle_limit': handles,
                            'native_handle_limit_readback': identity(handle_path) if handles is not None else None,
                            'artifact': identity(artifact), 'fixture': identity(fixture)})
    work = directory / (NAME + '-readline')
    work.mkdir()
    fixture = output / READLINE_FIXTURE
    observed = run_pty(list(map(str, [*loader, artifact, fixture, '--readline'])),
                       work / 'terminal.log', 'host', cwd=work)
    path = work / 'tty-sdk-modes.ndjson'
    modes = [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []
    passed = observed['status'] == 'pass' and restoration_proven(modes, READLINE_ROUTES)
    report['cases'].append({'case_id': '34-readline-terminal-restoration', 'required': True,
                            'status': 'pass' if passed else 'fail', 'terminal': observed,
                            'modes': modes, 'mode_log': identity(path) if path.is_file() else None,
                            'artifact': identity(artifact), 'fixture': identity(fixture)})
