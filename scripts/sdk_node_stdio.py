#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Validate standard streams through the published Embed SDK."""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import ape_helpers
from build_ape import BuildError, audit, identity, publish_ape, run
from input_lock import consumption_purpose
from node_package_acceptance import run as run_bounded
from sdk_link import link_portable


NAME = 'qaplet-node-stdio'
EXPECTED = b'A\x00\xc3\xa9\xff\nB\nborrowed handle intact\n'
INPUT = b'\x00\xc3\xa9\xffA\x00\xe4\xb8\xad\n'
FAULT_NAME = NAME + '-held'
PROBE_NAME = 'qaplet-node-cli-stdio-probe'
MARKER = b'QAPLET-STDIO-BUDGET\n'
PROBE_SYMBOLS = ('write', 'WriteFile', 'ReadFile', 'CancelSynchronousIo', 'qaplet_close', 'qaplet_quiesce', 'qaplet_destroy')
CLI_SOURCE_FILES = ('src/cli.c', 'src/pipe_write.h', 'src/node_native_path.h', 'src/version_generated.h')


def bind_cli_sources(directory, recipe):
    locked = {row['path']: row for row in recipe['files']}
    matches = []
    for name in CLI_SOURCE_FILES:
        source = directory / 'consumer-inputs' / name
        row = locked.get(name)
        if not row or not source.is_file():
            raise BuildError(f'Missing frozen producer input for controlled Node CLI: {name}')
        actual = identity(source)
        if any(actual[key] != row[key] for key in ('sha256', 'size_bytes')):
            raise BuildError(f'Controlled Node CLI input differs from the producer recipe: {name}')
        matches.append({'producer_file': name, 'actual': actual})
    return matches


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    cli_inputs = bind_cli_sources(directory, report['sdk_recipe'])
    work.mkdir()
    (work / 'tmp').mkdir()
    environment = dict(os.environ, TMPDIR=str(work / 'tmp'), SOURCE_DATE_EPOCH='0',
                       LC_ALL='C', TZ='UTC', BUILDLOG=str(output / f'{NAME}.build-commands.log'))
    archive = sdk / 'lib/libqaplet.a'
    report['external_consumer']['archive'] = identity(archive)
    for name, unit, flags in ((NAME, 'host-node-stdio.c', ()),
                               (FAULT_NAME, 'host-node-stdio-faults.c', ('-Wl,--wrap=write', '-Wl,--wrap=WriteFile'))):
        source, target = sdk / unit, work / f'{name}.o'
        report['external_consumer'][unit] = identity(source)
        build_environment = dict(environment, BUILDLOG=str(output / f'{name}.build-commands.log'))
        run(report, directory, f'{name}-compile',
            [tree / 'bin/cosmocc', '-Os', '-D_GNU_SOURCE', '-I' + str(sdk / 'include'), '-c', source, '-o', target],
            args.compile_timeout, work, build_environment)
        link_portable(args, report, directory, tree, helpers, name, [target, archive], work / f'{name}.com',
                      work, build_environment, libraries=(*flags, '-lm', '-lpthread'))
        publish_ape(work, output, name, helpers,
                    ape_helpers.source_cache(args.helper_source_cache.resolve(), consumption_purpose('build', args.controlled_probe)))
        report['artifacts'].append(audit(args, report, directory, tree, name, output))
    probe = work / 'cli-probe'
    (probe / 'tmp').mkdir(parents=True)
    env = dict(environment, TMPDIR=str(probe / 'tmp'), BUILDLOG=str(output / f'{PROBE_NAME}.build-commands.log'))
    sources = (Path(cli_inputs[0]['actual']['path']), sdk / 'node-cli-stdio-probe.c')
    objects = []
    for source in sources:
        target = probe / (source.stem + '.o')
        objects.append(target)
        run(report, directory, f'{source.stem}-compile',
            [tree / 'bin/cosmocc', '-Os', '-I' + str(sdk / 'include'), '-c', source, '-o', target],
            args.compile_timeout, probe, env)
    report['controlled_cli_stdio'] = {'sources': [identity(source) for source in sources],
                                     'producer_inputs': cli_inputs,
                                     'wrapped_symbols': list(PROBE_SYMBOLS)}
    link_portable(args, report, directory, tree, helpers, PROBE_NAME, [*objects, archive], probe / f'{PROBE_NAME}.com',
                  probe, env, libraries=(*('-Wl,--wrap=' + symbol for symbol in PROBE_SYMBOLS), '-lm', '-lpthread'))
    publish_ape(probe, output, PROBE_NAME, helpers,
                ape_helpers.source_cache(args.helper_source_cache.resolve(), consumption_purpose('build', args.controlled_probe)))
    report['artifacts'].append(audit(args, report, directory, tree, PROBE_NAME, output))
    shutil.copytree(sdk / 'node-stdio', output / 'node-stdio')


def read_trace(path):
    if not path.is_file():
        return []
    # Each complete line records one observation. The child may be writing another.
    complete = path.read_bytes().split(b'\n')[:-1]
    return [json.loads(line) for line in complete]


def run_cli_cleanup(directory, cli, fixture, loader, mode, application_exit, timeout):
    directory.mkdir()
    stdout_path, stderr_path, trace_path = (directory / name for name in ('stdout.log', 'stderr.log', 'native.ndjson'))
    stdin_path = directory / 'stdin.bin'
    stdin_path.touch()
    argv = list(map(str, [*loader, cli, 'run', '--compat=node', fixture, '--',
                         'sync-pipe' if mode == 'sync-pipe' else 'budget', application_exit]))
    env = dict(os.environ)
    env.pop('QAPLET_NODE_CLI_STDIO_PROBE', None)
    if mode != 'ordinary':
        env['QAPLET_NODE_CLI_STDIO_PROBE'] = mode
    allowed_exit = released = timed_out = False
    with stdin_path.open('rb') as stdin, stdout_path.open('wb') as stdout, stderr_path.open('wb') as stderr:
        process = subprocess.Popen(argv, cwd=directory, env=env, stdout=stdout, stderr=stderr,
                                   stdin=subprocess.PIPE if mode == 'sync-pipe' else stdin)
        deadline = time.monotonic() + timeout
        try:
            while process.poll() is None and time.monotonic() < deadline:
                operations = {row['operation'] for row in read_trace(trace_path)}
                ready = {'budget': 'write-held' in operations, 'sync-pipe': 'pipe-read-enter' in operations,
                         'ordinary': stdout_path.read_bytes() == MARKER}[mode]
                if ready and not allowed_exit:
                    (directory / 'allow-exit').touch()
                    allowed_exit = True
                if mode == 'sync-pipe' and not released and {'pipe-read-return', 'quiesce-enter'} <= operations:
                    (directory / 'release-native').touch()
                    released = True
                time.sleep(.005)
            timed_out = process.poll() is None
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()
            if process.stdin:
                process.stdin.close()

    rows = read_trace(trace_path)
    by_operation = {row['operation']: row for row in rows}
    app = by_operation.get('close', {})
    before = by_operation.get('quiesce-enter', {})
    after = by_operation.get('quiesce-return', {})
    expected_lifecycle = ['close', 'quiesce-enter', 'quiesce-return']
    if mode == 'sync-pipe':
        expected_lifecycle.append('destroy')
    lifecycle = [row['operation'] for row in rows
                 if row['operation'] in ('close', 'quiesce-enter', 'quiesce-return', 'destroy')]
    native = bool(lifecycle == expected_lifecycle
                  and app.get('application_explicitly_finished') and app['application_exit'] == application_exit
                  and not app['termination_reason'] and before.get('observed') and after.get('observed')
                  and before['operations'] == before['cancelled'] == 1 and before['bytes'] > 0 and before['helpers']
                  and not before['completed'] and not after['completed'] and not after['code'])
    output, errors = stdout_path.read_bytes(), stderr_path.read_bytes()
    deliveries = directory / 'delivery.log'
    expected_delivery = deliveries.is_file() and deliveries.read_bytes() == b'exit\n'
    if mode == 'ordinary':
        passed = process.returncode == application_exit and output == MARKER and not errors
    elif mode == 'budget':
        passed = (native and not output and errors.splitlines() == [b'qaplet: native cleanup incomplete code=4']
                  and process.returncode == 1
                  and after['timed_out'] and 4500 <= after['elapsed_ms'] <= 6500
                  and after['operations'] == after['cancelled'] == 1 and after['bytes'] == len(MARKER)
                  and after['helpers'] and 'write-released' not in by_operation)
    else:
        returned = by_operation.get('pipe-read-return', {})
        cancelled = any(row['operation'] == 'cancel-sync-io' and row['ok'] for row in rows)
        passed = (native and not output and not errors and process.returncode == application_exit and released
                  and not by_operation['pipe-read-enter']['overlapped'] and cancelled and returned.get('error') == 995
                  and after['quiescent'] and not any(after[key] for key in ('operations', 'bytes', 'helpers'))
                  and rows[-1]['operation'] == 'destroy')
    passed = passed and allowed_exit and not timed_out and expected_delivery
    return {'case_id': directory.name, 'required': True, 'status': 'pass' if passed else 'fail',
            'argv': argv, 'cwd': str(directory), 'application_exit': application_exit, 'os_exit': process.returncode,
            'supervisor_timeout': timed_out, 'exit_gate_released': allowed_exit, 'native_gate_released': released,
            'controlled_native_fixture': mode != 'ordinary',
            'native_cleanup_complete': None if mode == 'ordinary' else passed and mode == 'sync-pipe',
            'artifact': identity(cli), 'fixture': identity(fixture),
            'stdout': identity(stdout_path), 'stderr': identity(stderr_path),
            'deliveries': identity(deliveries) if deliveries.is_file() else None,
            'native_trace': identity(trace_path) if trace_path.is_file() else None, 'native_observations': rows}


def private_console_case(command):
    """Run inside a new Console only. The parent never changes its own modes."""
    from node_clack_console import WindowsTerminal

    cwd = Path.cwd()
    terminal = WindowsTerminal(command, cwd, False, dict(os.environ), False)
    menu = command[-1] in ('menu', 'destroy')
    sent = False
    try:
        deadline = time.monotonic() + 10
        while terminal.child.poll() is None and time.monotonic() < deadline:
            terminal.capture()
            if menu and not sent and b'question>' in terminal.output:
                terminal.send('1\r')
                sent = True
        timed_out = terminal.child.poll() is None
    finally:
        cleanup = terminal.finish()
    cleanup.update(argv=command, exit_code=terminal.child.returncode, timed_out=timed_out)
    (cwd / 'screen.bin').write_bytes(terminal.output)
    (cwd / 'console.json').write_text(json.dumps(cleanup), encoding='utf-8')
    return int(timed_out or terminal.child.returncode != 0 or sent != menu or b'windows-cli-pass' not in terminal.output
               or cleanup['supervisor_killed'] or not cleanup['terminal_restored'] or not cleanup['borrower_usable'])


def windows_cli_streams(directory, cli, fixture):
    """Observe real child completion and terminal return on the supplied Windows CLI."""
    import sys
    from m2_tty_terminal import conpty
    from m3_tty_console_bridge import MODE_LOG

    command = [str(cli.resolve()), 'run', '--compat=node', str(fixture.resolve()), '--']
    bridge = Path(__file__).with_name('m3_tty_console_bridge.py').resolve()
    for mode in ('control', 'log', 'wait', 'menu', 'destroy'):
        cwd = directory / ('windows-cli-' + mode)
        cwd.mkdir()
        keys = [b'1\r'] if mode in ('menu', 'destroy') else None
        gate = ['--input-gate'] if keys else []
        trace, output = conpty([sys.executable, str(bridge), *gate, *command, mode], cwd, 18, node_input=keys)
        # ConPTY may splice its launcher title into the first output word.
        # Strip only its exact OSC title and cursor visibility changes.
        title = b'\x1b]0;' + sys.executable.encode('utf-8')
        output = output.replace(title + b'\x07', b'').replace(title + b'\x1b\\', b'')
        output = output.replace(b'\x1b[?25h', b'').replace(b'\x1b[?25l', b'')
        state = json.loads((cwd / MODE_LOG).read_bytes())
        before, _, after = state['before_raw_after']
        passed = (trace['exit_code'] == state['exit_code'] == 0 and not trace['error']
                  and not trace['timed_out'] and not state['timed_out'] and all(trace['cleanup'].values())
                  and before == after and b'windows-cli-pass' in output and b'tty:borrower' in output)
        yield {'case_id': 'windows-cli-' + mode, 'required': True, 'status': 'pass' if passed else 'fail',
               'artifact': identity(cli), 'fixtures': [identity(fixture)], 'trace': trace, 'cwd': str(cwd)}

        cwd = directory / ('windows-console-' + mode)
        cwd.mkdir()
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 0
        run = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), '--console', *command, mode],
                             cwd=cwd, startupinfo=startup, creationflags=subprocess.CREATE_NEW_CONSOLE, timeout=20)
        yield {'case_id': 'windows-console-' + mode, 'required': True,
               'status': 'pass' if run.returncode == 0 else 'fail', 'artifact': identity(cli),
               'fixtures': [identity(fixture)], 'cwd': str(cwd), 'trace': json.loads((cwd / 'console.json').read_bytes())}


if __name__ == '__main__':
    import sys
    if os.name != 'nt' or sys.argv[1:2] != ['--console']:
        raise SystemExit('Expected a private Windows Console')
    raise SystemExit(private_console_case(sys.argv[2:]))


def run_supplied(args, report, directory, output, loader, cli):
    binary = output / f'{NAME}.com'
    fixtures = [output / 'node-stdio' / name for name in ('ignore.mjs', 'attach.mjs', 'exit.mjs', 'input.mjs')]
    command = run_bounded([*loader, binary, *fixtures], directory, '30-sdk-stdio', stdin_bytes=INPUT)
    report['commands'].append(command)
    passed = (not command['supervisor_reason'] and command['exit_code'] == 0 and
              command['supervisor_cleanup']['complete'] and not command['stderr']['size_bytes'] and
              Path(command['stdout_log']).read_bytes() == EXPECTED)
    report['cases'].append({'case_id': '30-sdk-stdio', 'required': True, 'status': 'pass' if passed else 'fail',
                            'commands': [command], 'artifact': identity(binary),
                            'fixtures': [identity(fixture) for fixture in fixtures],
                            'native_cleanup_complete': passed})
    case_id = '30-sdk-borrowed-pipe'
    command = run_bounded([*loader, binary, '--borrowed-pipe', fixtures[1]], directory, case_id)
    report['commands'].append(command)
    passed = (not command['supervisor_reason'] and command['exit_code'] == 0 and
              command['supervisor_cleanup']['complete'] and not command['stderr']['size_bytes'] and
              b'borrowed stdout pipe bytes, Host reuse and flags verified; wrong-direction refused' in
              Path(command['stdout_log']).read_bytes())
    report['cases'].append({'case_id': case_id, 'required': True, 'status': 'pass' if passed else 'fail',
                            'commands': [command], 'artifact': identity(binary), 'fixtures': [identity(fixtures[1])],
                            'native_cleanup_complete': passed})
    for mode in ('stop', 'close'):
        binary = output / f'{FAULT_NAME}.com'
        fixture = output / 'node-stdio/held.mjs'
        case_id = f'30-controlled-held-{mode}'
        command = run_bounded([*loader, binary, mode, fixture], directory, case_id)
        report['commands'].append(command)
        passed = (not command['supervisor_reason'] and command['exit_code'] == 0 and
                  command['supervisor_cleanup']['complete'] and not command['stderr']['size_bytes'] and
                  Path(command['stdout_log']).read_bytes() == b'held native output\n')
        report['cases'].append({'case_id': case_id, 'required': True, 'status': 'pass' if passed else 'fail',
                                'controlled_native_fixture': True, 'commands': [command], 'artifact': identity(binary),
                                'fixtures': [identity(fixture)], 'native_cleanup_complete': passed})
    fixture = output / 'node-stdio/cleanup.mjs'
    probe = output / f'{PROBE_NAME}.com'
    for code in (0, 17):
        for mode, target in (('ordinary', cli), ('budget', probe)):
            case = directory / f'30-cli-cleanup-{mode}-{code}'
            report['cases'].append(run_cli_cleanup(case, target, fixture, loader, mode, code, args.timeout))
    if os.name == 'nt':
        report['cases'].append(run_cli_cleanup(directory / '30-cli-sync-pipe-cancel', probe, fixture, loader,
                                               'sync-pipe', 17, args.timeout))
