#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile and run the readline C consumer against the sealed Ubuntu SDK."""
from contextlib import ExitStack
import os
from pathlib import Path
import shutil
import subprocess

import ape_helpers
from build_ape import audit, identity, publish_ape, run
from foundation import now
from input_lock import consumption_purpose
from sdk_link import link_portable

NAME = 'qaplet-node-readline'
PIPE_INPUT = 'ab\r\n中\r文\nT'.encode('utf-8')
FILE_INPUT = b'late\n'


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    (work / 'tmp').mkdir(parents=True)
    source = sdk / 'host-node-readline.c'
    archive = sdk / 'lib/libqaplet.a'
    report['external_consumer'].update(source=identity(source), archive=identity(archive))
    environment = dict(os.environ, TMPDIR=str(work / 'tmp'), SOURCE_DATE_EPOCH='0',
                       LC_ALL='C', TZ='UTC', BUILDLOG=str(output / (NAME + '.build-commands.log')))
    obj = work / 'host.o'
    run(report, directory, NAME + '-compile',
        [tree / 'bin/cosmocc', '-Os', '-I' + str(sdk / 'include'), '-c', source, '-o', obj],
        args.compile_timeout, work, environment)
    link_portable(args, report, directory, tree, helpers, NAME, [obj, archive],
                  work / (NAME + '.com'), work, environment,
                  libraries=('-Wl,--wrap=read', '-Wl,--wrap=ReadFile', '-lm', '-lpthread'))
    publish_ape(work, output, NAME, helpers,
                ape_helpers.source_cache(args.helper_source_cache.resolve(),
                                         consumption_purpose('build', args.controlled_probe)))
    report['artifacts'].append(audit(args, report, directory, tree, NAME, output))
    shutil.copytree(sdk / 'node-readline', output / 'node-readline')


def execute(argv, directory, timeout, stdin=None, keep_open=False, file_input=b''):
    directory.mkdir()
    stdin_capture = directory / 'stdin.bin'
    stdout_capture = directory / 'stdout.log'
    stderr_capture = directory / 'stderr.log'
    stdin_capture.write_bytes(file_input if stdin is None else stdin)
    argv = list(map(str, argv))
    started = now()
    timed_out = False
    with ExitStack() as resources:
        if stdin is None:
            source = resources.enter_context(stdin_capture.open('rb'))
        else:
            read, write = os.pipe()
            source = resources.enter_context(os.fdopen(read, 'rb'))
            os.set_blocking(read, False)
            writer = resources.enter_context(os.fdopen(write, 'wb'))
            writer.write(stdin)
            writer.flush()
            if not keep_open:
                writer.close()
        stdout = resources.enter_context(stdout_capture.open('wb'))
        stderr = resources.enter_context(stderr_capture.open('wb'))
        with subprocess.Popen(argv, cwd=directory, stdin=source, stdout=stdout, stderr=stderr) as child:
            try:
                child.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                child.kill()
                child.wait()
    return {'argv': argv, 'cwd': str(directory), 'started_at': started, 'finished_at': now(),
            'exit_code': child.returncode, 'timed_out': timed_out, 'reaped': True,
            'stdin': identity(stdin_capture), 'stdout': identity(stdout_capture), 'stderr': identity(stderr_capture),
            'stdin_kind': 'file' if stdin is None else 'nonblocking pipe',
            'host_kept_pipe_writer_open_through_wait': keep_open}


def run_supplied(args, report, directory, output, loader, cli):
    binary = output / (NAME + '.com')
    fixtures = output / 'node-readline'
    for name in ('flow', 'limits', 'close', 'stop', 'failed', 'file-close', 'default-limits'):
        work = directory / ('33-readline-' + name)
        if name == 'default-limits':
            fixture = fixtures / 'limits.mjs'
            artifact = cli
            command = execute([*loader, cli, 'run', '--compat=node', fixture], work, args.timeout)
        else:
            held_pipe = name in ('close', 'stop', 'failed')
            controlled_file = name == 'file-close'
            fixture = fixtures / ('sdk-' + ('held' if held_pipe or controlled_file else name) + '.mjs')
            artifact = binary
            command = execute([*loader, binary, name, fixture], work, args.timeout,
                              stdin=PIPE_INPUT if name == 'flow' else b'' if held_pipe else None,
                              keep_open=held_pipe, file_input=FILE_INPUT if controlled_file else b'')
        stdout = Path(command['stdout']['path']).read_bytes()
        passed = (not command['timed_out'] and command['exit_code'] == 0 and not command['stderr']['size_bytes'] and
                  stdout == (b'' if name == 'default-limits' else b'Readline SDK contract passed\n'))
        result = work / 'result.json'
        if name == 'default-limits':
            passed = passed and result.is_file()
        report['commands'].append(command)
        report['cases'].append({'case_id': '33-readline-' + name, 'required': True,
                                'status': 'pass' if passed else 'fail', 'command': command,
                                'artifact': identity(artifact), 'fixture': identity(fixture),
                                'controlled_read_gate': name == 'file-close',
                                'native_cleanup_complete': passed and name != 'default-limits',
                                'result': identity(result) if result.is_file() else None})
    fixture = fixtures / 'sdk-terminal-limits.mjs'
    command = execute([*loader, binary, 'terminal-limits', fixture], directory / '34-readline-terminal-limits',
                      args.timeout)
    passed = (not command['timed_out'] and command['exit_code'] == 0 and not command['stderr']['size_bytes'] and
              Path(command['stdout']['path']).read_bytes() == b'Readline SDK contract passed\n')
    report['commands'].append(command)
    report['cases'].append({'case_id': '34-readline-terminal-limits', 'required': True,
                            'status': 'pass' if passed else 'fail', 'command': command,
                            'artifact': identity(binary), 'fixture': identity(fixture),
                            'native_cleanup_complete': passed})
