#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run and replay the native Node standard-terminal contracts."""
from functools import partial
import json
import re
from pathlib import Path, PureWindowsPath
import shutil

import m3_checkpoint_c as public_c
import m3_tty_classic_console as classic_console
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, PackageBuild, fingerprint,
                             host_logs, native_launcher, record_path, require, selected_file, verify_interval,
                             verify_receipt_lineage)
from module_format import compile_consumer
from node_oracle import TARGETS as NATIVE_TARGETS
from node_tty_evidence import native_handle_limit_proven, posix_status_flags_restored, restoration_proven
from workflow_support import identity, write_json


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'tty-c'
NAME = 'qaplet-node-tty'
FIXTURE = 'tty-sdk.mjs'
HOLDER = 'sdk/node-tty/' + FIXTURE
HOST_CASE = '32-tty-sdk-restoration'
CLI = 'sdk/artifacts/qaplet.com'
TARGETS = tuple(NATIVE_TARGETS)
POSIX_MODE = {
    # Native NCCS and ECHO | ICANON | ISIG from the Linux and XNU termios ABIs.
    'Linux': (32, 0x0b),
    'Darwin': (20, 0x188),
}
FIXTURES = Path('tests/fixtures/node-oracle')
SOURCE = str(FIXTURES / FIXTURE).replace('\\', '/')
RAW, RESIZE, UNICODE, CLOSE = ('32-tty-' + mode for mode in ('raw', 'resize', 'unicode', 'stream-close'))
CASES = (RAW, RESIZE, UNICODE, CLOSE, HOST_CASE)


class TtyBuild(PackageBuild):
    def input_sources(self):
        return {**super().input_sources(), HOLDER: SOURCE}


SPEC = TtyBuild(SCOPE, 'sdk/node-tty', (FIXTURE,), {NAME: ('host-node-tty.c', 'sdk_node_tty.c', ())},
                'tty_consumers')
REVIEWED_INPUTS = {
    'tests/native/sdk_node_tty.c': '5dcd4ba7c0d58ccbce86d630160ab80bfa5600b1608e364c7045fe8918e10330',
    SOURCE: 'bb5c6ed52ff4c5bfc17dd46f3bbb9689be238ab5304222470e3a4d2655188eb9',
    'tests/fixtures/node-oracle/tty-raw.mjs': 'e9617e7f30054222282b3b6cd508a98565daaecdae9778c6ae07b7b874aa679f',
    'tests/fixtures/node-oracle/tty-resize.mjs': '7df3180b4a35a5f80e6c0e6434a648ba9ec7ebb428b702dd5e2cc951ced148b8',
    'tests/fixtures/node-oracle/tty-stream-close.mjs': '6fafb2fb1c057deea30a184978b2ffddf3476c138677855c2a7ff21692bb942b',
    'tests/fixtures/node-oracle/tty-unicode.mjs': 'b65e254d3e6e243aba7cc936450c56e51f4a56e406b78fe5d6792a86b89e213b',
}


def review_inputs(product_source=ROOT):
    for name, digest in REVIEWED_INPUTS.items():
        require(identity(product_source / name)['sha256'] == digest, 'TTY assertions changed: ' + name)


def build(args, producer, handoff_ref, handoff):
    review_inputs()
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    review_inputs(originals.product_checkout)
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver='scripts/sdk_node_tty.py')


BASE_ROUTES = {'natural', 'exception', 'exit', 'stop', 'failed', 'close', 'stream-close', 'limits'}
CONSOLE_ROUTES = {'console-records', 'console-resize'}
MARKERS = {
    RAW: b'tty:received',
    RESIZE: b'tty:resized 100x33',
    UNICODE: 'tty:text=中e\u0301🙂'.encode(),
    CLOSE: b'tty:input-closed',
    HOST_CASE: b'tty:sdk:restored',
}
UNICODE_CHUNKS = ('中', 'e\u0301', '🙂', '\x1b[A', '\x03')
UNICODE_PAYLOAD = ''.join(UNICODE_CHUNKS).encode()
MODE_LOG = 'tty-sdk-modes.ndjson'
HANDLE_LOG = 'tty-sdk-native-handle-limit.json'
PTY_LOG = 'terminal.log'
CONSOLE_LOGS = ('conpty.stdout.log', 'conpty.stderr.log')
BRIDGE = 'scripts/m3_tty_console_bridge.py'
BRIDGE_EXECUTABLE = 'bridge/interpreter.exe'
CONSOLE_MODES = 'console-modes.json'
RAW_LIMITS = {PTY_LOG: 65536, CONSOLE_LOGS[0]: 65536, CONSOLE_LOGS[1]: 4096,
              MODE_LOG: 8192, HANDLE_LOG: 4096, CONSOLE_MODES: 8192, **classic_console.RAW_LIMITS}
ORACLE_DRIVERS = ('scripts/node_tty_pty.py', 'scripts/node_tty_console.py', 'scripts/node_tty_evidence.py',
                  'scripts/sdk_node_tty.py', 'scripts/m2_tty_terminal.py')


def case_sides(case_id, target):
    if case_id == UNICODE and target == 'win-x64':
        return ('product', 'oracle', 'product-scalars', 'oracle-scalars')
    if case_id in (RAW, RESIZE, UNICODE):
        return ('product', 'oracle')
    return ('product',)


def source_fixture(case_id):
    return FIXTURES / (FIXTURE if case_id == HOST_CASE else case_id.removeprefix('32-') + '.mjs')


def payload(case_id, side):
    if case_id == RAW:
        return (b'\x03',)
    if case_id != UNICODE:
        return ()
    if side.endswith('-scalars'):
        return tuple(part.encode() for part in UNICODE_CHUNKS)
    return tuple(bytes([byte]) for byte in UNICODE_PAYLOAD)


def oracle_layout(acquired):
    from node_oracle import LOCK

    signed = acquired['signature']
    return [(acquired['lock'], LOCK.name), (acquired['checksums'], 'SHASUMS256.txt'),
            (signed['original'], 'SHASUMS256.txt.sig'), (signed['keyring'], 'release-key.gpg'),
            *((record, f'signature.{stream}.log') for stream, record in signed['command']['logs'].items())]


def stage_oracle(args, output, report):
    import node_oracle

    root = output / 'oracle'
    cache = root / 'cache'
    cache.mkdir(parents=True)
    source = args.oracle_receipt.resolve()
    acquired = json.loads(source.read_bytes())
    release = node_oracle.load(node_oracle.LOCK)
    files = {'node-oracle.lock.json': node_oracle.LOCK,
             'SHASUMS256.txt': args.oracle_cache / 'SHASUMS256.txt',
             'SHASUMS256.txt.sig': args.oracle_cache / 'SHASUMS256.txt.sig',
             'release-key.gpg': source.parent / 'release-key.gpg',
             **{f'signature.{stream}.log': source.parent / 'acquisition-raw' / f'signature.{stream}.log'
                for stream in ('stdout', 'stderr')}}
    for record, name in oracle_layout(acquired):
        path = root / name
        shutil.copyfile(files[name], path)
        require(fingerprint(identity(path)) == fingerprint(record), 'Signed Oracle original differs: ' + name)
    shutil.copyfile(source, root / 'acquisition.json')
    filename = release['targets'][report['target']]['archive']
    shutil.copyfile(args.oracle_cache / filename, cache / filename)
    _, archive, binary = node_oracle.oracle_binary(cache, report['target'], release)
    report['oracle'] = {'acquisition': identity(root / 'acquisition.json'), 'archive': archive, 'executable': binary}


def verify_oracle(originals, oracle, directory, target):
    import node_oracle
    from m3_native_matrix import Originals, verify_signed_acquisition

    root = directory / 'oracle'
    selected_file(originals, oracle['acquisition'], root / 'acquisition.json')
    acquired = originals.read(oracle['acquisition'])
    paths = Originals([f"{record['path']}={originals.path(str(root)) / name}"
                       for record, name in oracle_layout(acquired)])
    lock = node_oracle.load(node_oracle.LOCK)
    local_lock = originals.path(str(root / node_oracle.LOCK.name))
    require(fingerprint(identity(local_lock)) == fingerprint(identity(node_oracle.LOCK)),
            'Terminal Oracle lock differs from the current pinned release')
    ref = {**oracle['acquisition'], 'path': str(originals.path(oracle['acquisition']['path']))}
    signed = {'lock': identity(node_oracle.LOCK), 'acquisition': {'signature': acquired['signature']}}
    archive = verify_signed_acquisition(paths, ref, signed, lock, target, historical=False)
    entry = lock['targets'][target]
    selected_file(originals, oracle['archive'], root / 'cache' / entry['archive'])
    selected_file(originals, oracle['executable'], root / 'cache/executables' / target / Path(entry['binary']).name)
    require(fingerprint(archive) == fingerprint(oracle['archive']), 'Terminal Oracle archive differs from the signed one')
    originals.oracle_executable(oracle['archive'], oracle['executable'], entry)
    return [oracle['executable']['path'], *lock['flags']]


def invocation(case_id, side, launcher, cli, host, oracle, fixture):
    if case_id == HOST_CASE:
        return [*launcher, host, fixture]
    if side.startswith('oracle'):
        manual = ['manual-restore'] if case_id in (RAW, UNICODE) else []
        return [*oracle, fixture, *manual]
    return [*launcher, cli, 'run', '--compat=node', fixture]


def bridge_arguments(bridge, case_id, argv):
    gate = ['--input-gate'] if case_id in (RAW, UNICODE) else []
    return [bridge['executable']['path'], '-B', bridge['driver']['path'], *gate, *argv]


def raw_names(case_id, target, classic=False):
    if classic and case_id == RESIZE and target == 'win-x64':
        return tuple(classic_console.RAW_LIMITS)
    base = CONSOLE_LOGS if target == 'win-x64' else (PTY_LOG,)
    if case_id == HOST_CASE:
        return (*base, MODE_LOG, HANDLE_LOG)
    return (*base, CONSOLE_MODES) if target == 'win-x64' else base


def run_posix_pty(argv, log, mode, *, cwd, env=None):
    from node_oracle import measured_host
    from node_tty_pty import run as run_pty

    capture = run_pty(argv, log, mode, cwd=cwd, env=env)
    if capture['host']['os'] == 'Darwin':
        # The Python process that controlled the PTY can measure its own Rosetta state.
        capture['host'] = measured_host()
    return capture


def execute(case_id, side, target, here, command, bridge, classic):
    mode = 'host' if case_id == HOST_CASE else case_id.removeprefix('32-tty-')
    if target == 'win-x64':
        if case_id == RESIZE:
            capture = classic_console.run(here, bridge['executable']['path'],
                                          classic[classic_console.DRIVER]['path'], command)
        else:
            from node_tty_console import conpty
            if case_id != HOST_CASE:
                command = bridge_arguments(bridge, case_id, command)
            capture, _ = conpty(command, here, 15, node_input=payload(case_id, side) or None)
    else:
        capture = run_posix_pty(command, here / PTY_LOG, mode, cwd=here)
    return capture, {name: identity(here / name) for name in raw_names(case_id, target, classic is not None)
                     if (here / name).is_file()}


def run(args, output, supply, loader, report, lineage, originals):
    target = report['target']
    require(target in TARGETS, 'Select a native PTY or Windows Console target')
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']),
                  npm=None, tty_drivers={name: identity(ROOT / name) for name in ORACLE_DRIVERS})
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    host = artifacts[NAME]
    cli = supply / CLI
    report.update(product=identity(cli), consumer=identity(host))
    if loader:
        for artifact in (host, cli):
            artifact.chmod(artifact.stat().st_mode | 0o111)
    if target == 'win-x64':
        from m3_tty_console_bridge import interpreter_identity

        executable = interpreter_identity()
        retained = output / BRIDGE_EXECUTABLE
        retained.parent.mkdir()
        shutil.copyfile(executable['path'], retained)
        report['bridge'] = {'driver': identity(ROOT / BRIDGE), 'executable': executable, 'retained': identity(retained)}
        report['classic_console'] = {name: identity(ROOT / name) for name in classic_console.DRIVERS}
    stage_oracle(args, output, report)
    oracle = verify_oracle(originals, report['oracle'], record_path(output), target)
    for case_id in CASES:
        sides = case_sides(case_id, target)
        report['cases'][case_id] = rows = {}
        source = fixtures[HOLDER] if case_id == HOST_CASE else ROOT / source_fixture(case_id)
        for side in sides:
            here = output / 'cases' / case_id / side
            here.mkdir(parents=True)
            fixture = here / source.name
            shutil.copyfile(source, fixture)
            command = invocation(case_id, side, loader, str(cli), str(host), oracle, str(fixture))
            capture, raw = execute(case_id, side, target, here, command,
                                   report.get('bridge'), report.get('classic_console'))
            rows[side] = {'fixture': identity(fixture), 'command': capture, 'raw': raw}
    result = replay(originals, report, report['lineage'], lineage, target)
    report.update(status='pass' if all(item['status'] == 'pass' for item in result['ordinary'].values()) else 'fail',
                  replay=result)


def preflight(originals, directory, cases, target, classic=False):
    from m3_native_matrix import case_file, case_preflights, owned_directory

    local = originals.path(str(directory))

    def inventory(case_id):
        expected = directory / 'cases' / case_id
        paths = [expected]
        for side in case_sides(case_id, target):
            here = expected / side
            paths.extend([here, *(here / name for name in raw_names(case_id, target, classic)),
                          here / source_fixture(case_id).name])
        # Also inspect the fixed locations for omitted rows. Following a redirect
        # here exposes cross-case aliases. The submitted row must use owned paths.
        for path in paths:
            try:
                info = (local / path.relative_to(directory)).stat()
            except OSError:
                continue
            yield info.st_dev, info.st_ino

    def check(case_id):
        if case_id not in cases:
            return {}
        sides = case_sides(case_id, target)
        rows = cases[case_id]
        require(isinstance(rows, dict) and set(rows) == set(sides), 'TTY terminal side inventory differs')
        result = {}
        for side in sides:
            row = rows[side]
            here = directory / 'cases' / case_id / side
            cwd = owned_directory(originals, directory, local, here)
            require(set(row['raw']) == set(raw_names(case_id, target, classic)), 'TTY raw capture inventory differs')
            files = {name: case_file(originals, ref, here / name, cwd / name,
                                     limit=RAW_LIMITS[name], single_link=True)
                     for name, ref in row['raw'].items()}
            command = row['command']
            if target == 'win-x64':
                logs = classic_console.LOGS if classic and case_id == RESIZE else CONSOLE_LOGS
                require(all(command[f'{stream}_log'] == row['raw'][name]['path']
                            for stream, name in zip(('stdout', 'stderr'), logs, strict=True)),
                        'Private Console command capture differs')
            else:
                transcript = command['transcript']
                require(fingerprint(transcript) == fingerprint(row['raw'][PTY_LOG])
                        and transcript == row['raw'][PTY_LOG], 'Controlling PTY command capture differs')
            name = source_fixture(case_id).name
            case_file(originals, row['fixture'], here / name, cwd / name, limit=8192, single_link=True)
            result[side] = files
        return result

    return case_preflights(CASES, inventory, check)


def expected_actions(case_id, side, windows):
    actions = []
    if case_id == RESIZE or (windows and case_id == HOST_CASE):
        for columns, rows in ((90, 31), (100, 33)):
            actions.append({'operation': 'ResizePseudoConsole', 'cols': columns, 'rows': rows, 'hresult': 0}
                           if windows else {'operation': 'TIOCSWINSZ', 'columns': columns, 'rows': rows})
    for chunk in payload(case_id, side):
        actions.append({'operation': 'WriteFile', 'bytes': chunk.hex(), 'written': len(chunk)}
                       if windows else {'operation': 'write PTY master', 'byte': chunk[0], 'written': 1})
    return actions


def int_words(value, length):
    return isinstance(value, list) and len(value) == length and all(type(item) is int and item >= 0 for item in value)


def posix_mode(mode, target):
    count, _ = POSIX_MODE[NATIVE_TARGETS[target][0]]
    return (isinstance(mode, list) and len(mode) == 7 and int_words(mode[:6], 6)
            and int_words(mode[6], count))


def posix_raw_mask(target):
    return POSIX_MODE[NATIVE_TARGETS[target][0]][1]


def raw_posix_mode(mode, target):
    return posix_mode(mode, target) and not mode[3] & posix_raw_mask(target)


def linux_mode(mode):
    return posix_mode(mode, 'linux-x64')


def verify_posix_host(host, lane_host, target):
    from node_oracle import require_native_host

    require_native_host(host, target)
    require(all(host[field] == lane_host[field] for field in ('kernel', 'cpu', 'page_size', 'execution_arch')),
            'Controlling PTY host differs from the measured lane')


def sdk_mode(mode, windows):
    if not isinstance(mode, dict):
        return False
    if windows:
        return (set(mode) == {'console', 'codepages'} and int_words(mode['console'], 3)
                and int_words(mode['codepages'], 2) and all(mode['codepages']))
    return (set(mode) == {'flags', 'termios'} and int_words(mode['flags'], 3)
            and int_words(mode['termios'], 26))


def console_display(raw):
    # ConPTY can insert OSC titles and CSI cursor or mode changes between writes.
    return re.sub(rb'\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[[0-?]*[ -/]*[@-~]', b'', raw)


def verify_terminal(originals, command, case_id, side, target, lane_host, here, argv, raw, paths, bridge):
    verify_interval(command)
    expected = bridge_arguments(bridge, case_id, argv) if bridge and case_id != HOST_CASE else argv
    require(command['argv'] == expected and record_path(command['cwd']) == here, 'TTY invocation differs')
    windows = target == 'win-x64'
    actions = command['actions']
    authored_actions = expected_actions(case_id, side, windows)
    require(actions == authored_actions
            and all(type(action[key]) is int for action, authored in zip(actions, authored_actions, strict=True)
                    for key, value in authored.items() if type(value) is int), 'Native terminal actions differ')
    if not windows:
        require(command['checks']['process_reaped'] is True, 'Controlling PTY process was not reaped')
    for ref in raw.values():
        originals.file(ref)
    if windows:
        require(command['api'] == 'CreatePseudoConsole + CreateProcessW + ResizePseudoConsole (private fixture, no shell)'
                and command['error'] is None and command['timed_out'] is False
                and type(command['timeout_seconds']) is int and command['timeout_seconds'] == 15
                and command['resize_order_fixture'] is False
                and set(command['cleanup']) == {'process_reaped', 'pseudoconsole_closed', 'handles_closed', 'reader_finished'}
                and all(item is True for item in command['cleanup'].values()), 'Private Console cleanup differs')
        require(paths[CONSOLE_LOGS[1]].read_bytes() == b'', 'Private Console driver reported an error')
        display = console_display(paths[CONSOLE_LOGS[0]].read_bytes())
        if case_id != HOST_CASE:
            console = json.loads(paths[CONSOLE_MODES].read_bytes())
            before, active, after = console['before_raw_after']
            require(console['executable'] == bridge['executable']
                    and fingerprint(console['executable']) == fingerprint(bridge['retained']),
                    'Running Console interpreter differs from the retained executable')
            require(console['argv'] == argv and type(console['pid']) is int and console['pid'] > 0
                    and type(console['exit_code']) is int and console['exit_code'] == command['exit_code']
                    and console['timed_out'] is False
                    and type(console['borrower_written']) is int and console['borrower_written'] == 16
                    and int_words(before, 5) and int_words(after, 5)
                    and before == [503, 15, 15, 437, 1252] and before == after
                    and b'tty:borrower' in display, 'Console mode restoration or borrowed endpoint reuse differs')
            if case_id in (RAW, UNICODE):
                require(int_words(active, 5) and not active[0] & 7, 'Console input did not enter raw mode')
    else:
        verify_posix_host(command['host'], lane_host, target)
        before, active, after = command['terminal_mode_before_raw_after']
        flags = command['flags_before_after']
        require(posix_mode(before, target) and before == after and posix_mode(after, target)
                and int_words(flags, 2) and command['checks']['flags_restored'] is True
                and posix_status_flags_restored(*flags, darwin=NATIVE_TARGETS[target][0] == 'Darwin'),
                'Controlling PTY mode or shared flags were not restored')
        if case_id in (RAW, UNICODE):
            require(before != active and raw_posix_mode(active, target), 'Controlling PTY raw mode differs')
        else:
            require(active is None, 'Unexpected raw-input event on the controlling PTY')
        profile = command['profile']
        require(profile == {'term': 'xterm-256color', 'columns': 80, 'rows': 24}
                and type(profile['columns']) is int and type(profile['rows']) is int
                and command['case'] == ('host' if case_id == HOST_CASE else case_id.removeprefix('32-tty-'))
                and command['timed_out_and_killed'] is False
                and command['exit_hook'] is None and command['busy_gate'] is None,
                'Controlling PTY invocation differs')
        argv_inputs = [arg for arg in argv if arg.startswith('/')]
        require([ref['path'] for ref in command['inputs']] == argv_inputs, 'Controlling PTY executable or fixture inputs differ')
        for ref in command['inputs']:
            originals.file(ref)
        display = paths[PTY_LOG].read_bytes()
        require(display.replace(b'\r\n', b'\n').endswith(b'tty:borrower\n'), 'Borrowed PTY endpoint was not reusable')
    if windows and case_id == RESIZE and side == 'oracle' and command['exit_code'] == 1:
        require(b'Error: terminal resize deadline' not in display,
                'Pinned Node exited 1 at the fixture resize deadline after both successful native resize calls')
    require(type(command['exit_code']) is int and command['exit_code'] == 0,
            f"Native terminal process exit was {command['exit_code']}")
    require(MARKERS[case_id] in display, 'Native terminal output did not contain the checked fixture result')
    if case_id == HOST_CASE:
        routes = BASE_ROUTES | CONSOLE_ROUTES if windows else BASE_ROUTES
        modes = [json.loads(line) for line in paths[MODE_LOG].read_bytes().splitlines()]
        require(restoration_proven(modes, routes)
                and all(sdk_mode(row[stage], windows) for row in modes for stage in ('before', 'raw', 'after')),
                'Native SDK terminal lifecycle mode inventory or restoration differs')
        handles = json.loads(paths[HANDLE_LOG].read_bytes())
        require(native_handle_limit_proven(handles, windows=windows)
                and all(sdk_mode(handles[stage], windows) for stage in ('before', 'after_refusal', 'after_retry')),
                'Native SDK handle limit rejection, rollback, or retry differs')
        if not windows:
            typed = {'natural': (0, 6), 'exception': (7, 2), 'exit': (0, 5), 'stop': (23, 3),
                     'failed': (18, 4), 'close': (0, 1), 'stream-close': (0, 6), 'limits': (0, 6)}
            expected = {f'tty:sdk:restored {route} code={code} reason={reason}'.encode()
                        for route, (code, reason) in typed.items()}
            lines = [line for line in display.splitlines() if line.startswith(MARKERS[HOST_CASE])]
            require(len(lines) == len(expected) and set(lines) == expected, 'Native SDK typed route results differ')
        if windows:
            require(all(MARKERS[item] in display for item in (CLOSE, UNICODE, RESIZE)),
                    'SDK directional close, direct Unicode key records, or native resize result is missing')


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS
    from startup import check_ci_commit

    require((lane['schema'], lane['scope'], lane['target'], lane['formal_m3'], lane['npm']) ==
            ('qaplet-m3-ci-lane.v1', SCOPE, target, False, None) and target in TARGETS,
            'Select the native standard-terminal lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'TTY ran with a different workflow supply')
    directory, native_build, loader = native_launcher(originals, lane, handoff, target)
    recorded_supply = record_path(handoff['supplier']['path']).parent.parent
    cli = selected_file(originals, handoff['primary_artifacts'][0], recorded_supply / CLI)
    local_cli = selected_file(originals, lane['product'], native_build.parent / CLI)
    host = selected_file(originals, lane['consumer'], native_build / ARTIFACTS / (NAME + '.com'))
    require(cli == local_cli and host == artifacts[NAME], 'TTY executable differs from the sealed supply')
    recipe = {row['path']: fingerprint(row) for row in producer['sdk_recipe']['files']}
    require(set(lane['tty_drivers']) == set(ORACLE_DRIVERS), 'Terminal driver inventory differs')
    for name, ref in lane['tty_drivers'].items():
        require(fingerprint(identity(originals.product_checkout / name)) == fingerprint(ref) == recipe[name],
                'Terminal driver differs from the sealed SDK recipe: ' + name)
    bridge = lane.get('bridge')
    if target != 'win-x64':
        require(bridge is None, 'POSIX TTY received a Windows Console bridge')
    if target == 'win-x64':
        require(fingerprint(bridge['driver']) == fingerprint(identity(ROOT / BRIDGE))
                and record_path(bridge['driver']['path']) == record_path(lane['workspace']) / BRIDGE,
                'Private Console standard-handle bridge differs')
        executable, retained = bridge['executable'], bridge['retained']
        require(PureWindowsPath(executable['path']).is_absolute()
                and fingerprint(executable) == fingerprint(retained),
                'Measured Console interpreter differs from the retained executable')
        selected_file(originals, retained, directory / BRIDGE_EXECUTABLE)
    cases = lane['cases']
    require(isinstance(cases, dict) and set(cases) <= set(CASES),
            'Unexpected native terminal cases')
    classic = lane.get('classic_console')
    require(classic is None or target == 'win-x64', 'Hidden Console requires Windows x64')
    prepared, errors = preflight(originals, directory, cases, target, classic is not None)
    oracle = verify_oracle(originals, lane['oracle'], directory, target)
    result = {}
    for case_id in CASES:
        outcome = result[case_id] = {'kind': ORDINARY, 'status': 'not_run'}
        if case_id not in cases:
            continue
        if case_id in errors:
            outcome.update(status='fail', reason=errors[case_id])
            continue
        try:
            fixture_name = source_fixture(case_id)
            expected = (identity(fixtures[HOLDER]) if case_id == HOST_CASE else identity(ROOT / fixture_name))
            require(fingerprint(expected) == recipe[fixture_name.as_posix()], 'TTY fixture differs from the sealed recipe')
            if case_id == RESIZE and classic is not None:
                require(set(classic) == set(classic_console.DRIVERS), 'Hidden Console driver inventory differs')
                for name, ref in classic.items():
                    require(record_path(ref['path']) == record_path(lane['workspace']) / name
                            and fingerprint(ref) == fingerprint(identity(ROOT / name)),
                            'Hidden Console driver differs: ' + name)
            failures = {}
            for side, row in cases[case_id].items():
                try:
                    fixture = row['fixture']
                    require(fingerprint(fixture) == fingerprint(expected), 'TTY executed fixture differs')
                    originals.file(fixture)
                    here = directory / 'cases' / case_id / side
                    argv = invocation(case_id, side, loader, lane['product']['path'], lane['consumer']['path'],
                                      oracle, fixture['path'])
                    if case_id == RESIZE and classic is not None:
                        for ref in row['raw'].values():
                            originals.file(ref)
                        classic_console.verify_capture(row['command'], argv, here, bridge,
                                                       classic[classic_console.DRIVER], prepared[case_id][side])
                    else:
                        verify_terminal(originals, row['command'], case_id, side, target, lane['host'], here, argv,
                                        row['raw'], prepared[case_id][side], bridge)
                except CASE_REPLAY_ERRORS as error:
                    failures[side] = str(error)
            outcome.update(status='fail' if failures else 'pass',
                           raw={side: row['raw'] for side, row in cases[case_id].items()})
            if failures:
                outcome['differences'] = failures
        except CASE_REPLAY_ERRORS as error:
            outcome.update(status='fail', reason=str(error))
    return {'ordinary': result}
