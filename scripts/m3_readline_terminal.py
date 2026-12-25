# SPDX-License-Identifier: MIT
"""Run and independently replay the original Readline terminal contracts."""
from functools import partial
import json
import os
from pathlib import Path, PureWindowsPath
import shutil

import m3_checkpoint_c as public_c
import m3_readline_c as readline
import m3_readline_console as console
import m3_tty as tty
import m3_tty_classic_console as classic
from core_gate import interval
from evidence import read_json
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, PackageBuild, fingerprint, host_logs,
                             native_launcher, record_path, require, selected_file,
                             verify_receipt_lineage)
from module_format import compile_consumer
from node_buffer_acceptance import NODE_ENVIRONMENT_VARIABLES, node_environment
from node_oracle import supervised
from node_tty_evidence import (READLINE_DARWIN_INPUT, READLINE_OUTPUT, READLINE_ROUTES, posix_status_flags_restored,
                               pty_write_action, readline_pty_writes)
from node_tty_pty import PTY_REAP_SECONDS, PTY_WATCHDOG_SECONDS
from startup import check_ci_commit
from workflow_support import identity, write_json


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'readline-terminal'
TARGETS = tty.TARGETS
INTERACTIVE, LIMITS, RESTORATION = ('34-readline-' + name for name in (
    'pty-console', 'terminal-limits', 'terminal-restoration'))
CASES = (INTERACTIVE, LIMITS, RESTORATION)
TERMINAL_FIXTURE = 'terminal.mjs'
LIMITS_FIXTURE = 'sdk-terminal-limits.mjs'
HELD_FIXTURE = 'sdk-terminal-held.mjs'
FIXTURES = (TERMINAL_FIXTURE, LIMITS_FIXTURE, HELD_FIXTURE)
CONTROLS = readline.ReadlineCase('terminal-limits', LIMITS_FIXTURE, kind='controlled-sdk-limits')
SPEC = PackageBuild(SCOPE, readline.FIXTURES, FIXTURES, {**readline.SPEC.hosts, **tty.SPEC.hosts},
                    'readline_terminal_consumers')
REVIEWED = {
    TERMINAL_FIXTURE: 'e01d6ac82e55fefaa1cc8a6be91da31dcb816ab80b9f993ba1c5a949653b23fd',
    LIMITS_FIXTURE: 'eefef75fc67ff81730b70bfa4c27171c478d9440645f131d77f967843ba73298',
    HELD_FIXTURE: 'b6aa4afc3dd4a22436f87c1e3084455f6ddedcf9dc9cdd7ebe0f55caad8ac789',
}
PTY_DRIVER = 'scripts/node_tty_pty.py'
RECIPE_DRIVERS = (PTY_DRIVER, 'scripts/node_tty_evidence.py', readline.DRIVER, 'scripts/sdk_node_tty.py')
WINDOWS_DRIVERS = (console.DRIVER, *classic.DRIVERS)
POSIX_ENVIRONMENT_DRIVER = 'scripts/node_buffer_acceptance.py'
PTY_COMMON_CHECKS = {'mode_restored', 'flags_restored', 'borrower_usable', 'process_reaped', 'exit_ok'}
PTY_INTERACTIVE_CHECKS = {'resize_observed', 'raw_observed', 'terminal_payload_observed', 'raw_ctrl_c', 'readline_closed'}
# The three earliest archived drivers omitted the forced group action receipt.
# R54 adds the receipt and R55 adds the resize-before-edit gate. All five use per-byte writes.
PTY_DRIVERS_WITHOUT_GROUP_ACTIONS = {
    '672f116160ea6d247d2c4a7605ebd45a71944aab1efa094ba1eaf6e6c35bbd4a',
    'dd134895e46bac505e17414bb9e996613d78030186e8466992cbb4e24883fa54',
    'd4e511f18510659b55641136aef8c4f58792c70b6c428afa46862ab9809f851a',
}
UNSEQUENCED_PTY_DRIVERS = PTY_DRIVERS_WITHOUT_GROUP_ACTIONS | {
    'b5f34dda44bccccbd94a3fe7bbc218beb3afb5ae48b6ac7406722b71279be6ce',
}
PER_BYTE_PTY_DRIVERS = UNSEQUENCED_PTY_DRIVERS | {
    'c4e61e2a10bb4cc28e4c4275cb2d50aeeb303e3325d36f7cd44b7bdfa0213022',
}
# The outer measurement includes PTY setup, capture polling and evidence writes.
PTY_INTERVAL_SECONDS = PTY_WATCHDOG_SECONDS + PTY_REAP_SECONDS + 1
PTY_OBSERVATION = 'pty-observation.json'
RAW_LIMITS = {**classic.RAW_LIMITS, console.INPUT_READY: 0, tty.PTY_LOG: 65536, PTY_OBSERVATION: 16384,
              tty.MODE_LOG: 8192}


def reviewed_inputs():
    for fixture, digest in REVIEWED.items():
        source = ROOT / 'tests/fixtures/node-readline' / fixture
        require(identity(source)['sha256'] == digest, 'Readline terminal assertion changed: ' + fixture)
    for _, host_source, _ in SPEC.hosts.values():
        name = 'tests/native/' + host_source
        digest = (readline.REVIEWED_INPUTS | tty.REVIEWED_INPUTS)[name]
        require(identity(ROOT / name)['sha256'] == digest, 'Readline terminal Host changed: ' + name)


def build(args, producer, handoff_ref, handoff):
    reviewed_inputs()
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    reviewed_inputs()
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=readline.DRIVER)


def recipe_drivers(target):
    return RECIPE_DRIVERS if target == 'win-x64' else (*RECIPE_DRIVERS, POSIX_ENVIRONMENT_DRIVER)


def driver_names(target):
    names = recipe_drivers(target)
    return (*names, *WINDOWS_DRIVERS) if target == 'win-x64' else names


def stage_drivers(output, report):
    directory = output / 'drivers'
    directory.mkdir()
    report['drivers'] = {}
    for name in driver_names(report['target']):
        source, retained = ROOT / name, directory / Path(name).name
        shutil.copyfile(source, retained)
        report['drivers'][name] = {'executed': identity(source), 'retained': identity(retained)}


def check_drivers(originals, directory, lane, producer):
    workspace = record_path(lane['workspace'])
    recipe = {row['path']: fingerprint(row) for row in producer['sdk_recipe']['files']}
    require(set(lane['drivers']) == set(driver_names(lane['target'])), 'Readline terminal driver inventory differs')
    for name, record in lane['drivers'].items():
        expected = fingerprint(identity(originals.product_checkout / name))
        taken, saved = record['executed'], record['retained']
        require(record_path(taken['path']) == workspace / name and fingerprint(taken) == fingerprint(saved) == expected,
                'Readline terminal driver differs: ' + name)
        if name in recipe_drivers(lane['target']):
            require(recipe[name] == expected, 'Readline terminal driver differs from the SDK recipe: ' + name)
        selected_file(originals, saved, directory / 'drivers' / Path(name).name)


def sides(case_id):
    return (console.PRODUCT, console.ORACLE) if case_id == INTERACTIVE else (console.SDK,)


def raw_names(case_id, side, windows):
    names = (classic.FRAMES, classic.OBSERVATION, *classic.LOGS) if windows else (tty.PTY_LOG, PTY_OBSERVATION)
    if case_id == RESTORATION:
        return (*names, tty.MODE_LOG)
    names = (*names, console.INPUT_READY)
    if not windows or side == console.PRODUCT:
        names = (*names, classic.READY)
    return names


def retained_outputs(here, names):
    return {name: identity(here / name) for name in names if (here / name).is_file()}


def terminal_argv(lane, loader, oracle, side):
    fixtures, consumers = lane['fixtures'], lane['consumers']
    if side == console.SDK:
        return [*loader, consumers[tty.NAME]['path'], fixtures[HELD_FIXTURE]['path'], '--readline']
    fixture = fixtures[TERMINAL_FIXTURE]['path']
    if side == console.ORACLE:
        return [*oracle, fixture, 'oracle']
    return [*loader, lane['product']['path'], 'run', '--compat=node', fixture]


def pty_environment_profile():
    return {'profile': 'node-sanitized', 'cleared_environment_variables': list(NODE_ENVIRONMENT_VARIABLES)}


def run_posix_pty(argv, here, side):
    command = tty.run_posix_pty(argv, here / tty.PTY_LOG, 'host' if side == console.SDK else 'readline',
                              cwd=here, env=node_environment())
    command['environment'] = pty_environment_profile()
    return command


def run(args, output, supply, loader, report, lineage, originals):
    target = report['target']
    require(target in TARGETS, 'Select a native PTY or Windows Console target for Readline')
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    cli = supply / tty.CLI
    if loader:
        for path in (*artifacts.values(), cli):
            path.chmod(path.stat().st_mode | 0o111)
    report.update(product=identity(cli), consumers={name: identity(path) for name, path in artifacts.items()},
                  fixtures={name: identity(fixtures[f'{SPEC.fixtures}/{name}']) for name in FIXTURES})
    stage_drivers(output, report)
    windows = target == 'win-x64'
    if windows:
        from m3_tty_console_bridge import interpreter_identity

        interpreter = interpreter_identity()
        retained = output / tty.BRIDGE_EXECUTABLE
        retained.parent.mkdir()
        shutil.copyfile(interpreter['path'], retained)
        report['bridge'] = {'executable': interpreter, 'retained': identity(retained),
                            'driver': report['drivers'][console.DRIVER]['executed']}
    tty.stage_oracle(args, output, report)
    oracle = tty.verify_oracle(originals, report['oracle'], record_path(output), target)
    for case_id in (INTERACTIVE, RESTORATION):
        report['cases'][case_id] = rows = {}
        for side in sides(case_id):
            here = output / 'cases' / case_id / side
            here.mkdir(parents=True)
            argv = terminal_argv(report, loader, oracle, side)
            if windows:
                bridge = report['bridge']
                command = classic.run(here, bridge['executable']['path'], bridge['driver']['path'], [side, *argv])
            else:
                command = run_posix_pty(argv, here, side)
                write_json(here / PTY_OBSERVATION, command)
            rows[side] = {'command': command, 'raw': retained_outputs(here, raw_names(case_id, side, windows))}
    work = output / 'cases' / LIMITS
    work.mkdir()
    argv = CONTROLS.arguments(loader, report['consumers'][readline.NAME]['path'],
                             report['fixtures'][LIMITS_FIXTURE]['path'])
    command = supervised(argv, work, TIMEOUT, os.environ, readline.OUTPUT_LIMIT, stdio=CONTROLS.stdio)
    (work / 'case-cwd.txt').write_bytes(b'Readline terminal-budget SDK working directory.\n')
    report['cases'][LIMITS] = {'command': command, 'artifact': report['consumers'][readline.NAME],
                              'fixture': report['fixtures'][LIMITS_FIXTURE], 'result': None}
    result = replay(originals, report, report['lineage'], lineage, target)
    report.update(status='pass' if all(row['status'] == 'pass' for row in result['contracts'].values()) else 'fail',
                  replay=result)


def verify_subjects(originals, lane, native_build, artifacts, fixtures, handoff):
    product = selected_file(originals, handoff['primary_artifacts'][0],
                            record_path(handoff['supplier']['path']).parent.parent / tty.CLI)
    require(selected_file(originals, lane['product'], native_build.parent / tty.CLI) == product,
            'Readline terminal used a different product executable')
    require(set(lane['consumers']) == set(artifacts) and set(lane['fixtures']) == set(FIXTURES),
            'Readline terminal Host or fixture inventory differs')
    for name, ref in lane['consumers'].items():
        require(selected_file(originals, ref, native_build / ARTIFACTS / (name + '.com')) == artifacts[name],
                'Readline terminal used a different audited Host: ' + name)
    for name, ref in lane['fixtures'].items():
        member = f'{SPEC.fixtures}/{name}'
        require(selected_file(originals, ref, native_build / 'inputs' / member) == fixtures[member],
                'Readline terminal used a different fixed fixture: ' + name)


def preflight(originals, directory, cases, windows):
    from m3_native_matrix import case_file, case_file_ids, case_preflights, owned_directory

    local = originals.path(str(directory))
    terminal_cases = (INTERACTIVE, RESTORATION)

    def inventory(case_id):
        paths = [directory / 'cases' / case_id / side / name
                 for side in sides(case_id) for name in raw_names(case_id, side, windows)]
        return case_file_ids(originals, directory, local, paths)

    def check(case_id):
        rows = cases.get(case_id)
        if case_id not in cases:
            return {}
        require(isinstance(rows, dict) and set(rows) == set(sides(case_id)), 'Readline terminal side inventory differs')
        paths = {}
        for side, row in rows.items():
            here = directory / 'cases' / case_id / side
            physical = owned_directory(originals, directory, local, here)
            require(set(row['raw']) == set(raw_names(case_id, side, windows)), 'Readline terminal capture inventory differs')
            paths[side] = {name: case_file(originals, ref, here / name, physical / name,
                                          limit=RAW_LIMITS[name], single_link=True)
                           for name, ref in row['raw'].items()}
        return paths

    return case_preflights(terminal_cases, inventory, check)


def verify_pty(originals, observed, argv, here, lane_host, raw, paths, side, target, *, driver):
    command = read_json(paths[PTY_OBSERVATION])
    require(classic.same_typed(command, observed), 'Readline PTY native capture differs from the command')
    checks = command['checks']
    expected_checks = PTY_COMMON_CHECKS if side == console.SDK else PTY_COMMON_CHECKS | PTY_INTERACTIVE_CHECKS
    require(command['status'] == 'pass' and isinstance(checks, dict) and set(checks) == expected_checks
            and all(value is True for value in checks.values()), 'Readline PTY driver reported a nonpassing observation')
    require('error' not in command, 'Readline PTY driver reported an error on a passing observation')
    start, finish = interval(command)
    require((finish - start).total_seconds() <= PTY_INTERVAL_SECONDS,
            'Readline PTY wall interval exceeded the watchdog allowance')
    watchdog = command['watchdog']
    started_ns, finished_ns = watchdog['started_monotonic_ns'], watchdog['finished_monotonic_ns']
    require(type(watchdog['timeout_seconds']) is int and watchdog['timeout_seconds'] == PTY_WATCHDOG_SECONDS
            and type(watchdog['reap_timeout_seconds']) is int and watchdog['reap_timeout_seconds'] == PTY_REAP_SECONDS
            and type(started_ns) is int and type(finished_ns) is int
            and 0 <= started_ns < finished_ns <= started_ns + PTY_INTERVAL_SECONDS * 10**9,
            'Readline PTY monotonic interval or watchdog differs')
    require(classic.same_typed(command['environment'], pty_environment_profile()),
            'Readline PTY environment profile differs')
    driver_identity = fingerprint(driver)
    driver_digest = driver_identity['sha256']
    current_driver = driver_identity == fingerprint(identity(ROOT / PTY_DRIVER))
    require(current_driver or driver_digest in PER_BYTE_PTY_DRIVERS, 'Readline PTY driver is unrecognized')
    if driver_digest in PTY_DRIVERS_WITHOUT_GROUP_ACTIONS:
        require('forced_group_actions' not in command, 'Readline PTY forced group actions differ')
    else:
        require(command.get('forced_group_actions') == [], 'Readline PTY forced group actions differ')
    whole_escape_tokens = current_driver and side != console.SDK and target.startswith('darwin-')
    profile = {'term': 'xterm-256color', 'columns': 80, 'rows': 24}
    if whole_escape_tokens:
        profile['readline_input'] = READLINE_DARWIN_INPUT
    require(command['argv'] == argv and record_path(command['cwd']) == here
            and command['case'] == ('host' if side == console.SDK else 'readline')
            and classic.same_typed(command['profile'], profile)
            and command['timed_out_and_killed'] is False and type(command['exit_code']) is int
            and command['exit_code'] == 0
            and command['exit_hook'] is None and command['busy_gate'] is None,
            'Readline PTY controlling process, profile or exit differs')
    tty.verify_posix_host(command['host'], lane_host, target)
    require([entry['path'] for entry in command['inputs']] == [arg for arg in argv if arg.startswith('/')],
            'Readline PTY executable, loader or fixture input inventory differs')
    for entry in command['inputs']:
        originals.file(entry)
    require(command['transcript'] == raw[tty.PTY_LOG], 'Readline PTY transcript differs')
    before, active, after = command['terminal_mode_before_raw_after']
    flags = command['flags_before_after']
    raw_mask = tty.posix_raw_mask(target)
    require(tty.posix_mode(before, target) and tty.posix_mode(after, target) and before == after
            and before[3] & raw_mask == raw_mask and tty.int_words(flags, 2)
            and posix_status_flags_restored(*flags, darwin=target.startswith('darwin-')),
            'Readline PTY complete mode or file status flags were not restored')
    display = paths[tty.PTY_LOG].read_bytes().replace(b'\r\n', b'\n')
    require(display.endswith(b'tty:borrower\n'), 'Readline PTY borrower write did not survive')
    if side == console.SDK:
        require(active is None and command['actions'] == [], 'Readline SDK received unexpected external PTY input')
        return display, before, flags[0]
    require(tty.raw_posix_mode(active, target), 'Readline PTY raw mode differs')
    actions = [{'operation': 'TIOCSWINSZ', 'columns': columns, 'rows': rows} for columns, rows in classic.DIMENSIONS[1:]]
    actions.extend(pty_write_action(chunk, chunk)
                   for chunk in readline_pty_writes(whole_escape_tokens=whole_escape_tokens))
    require(classic.same_typed(command['actions'], actions), 'Readline PTY split UTF-8, key or resize actions differ')
    ready, resized = b'tty:ready\n', b'tty:resized 100x33\n'
    require(display.count(ready) == 1 and display.count(resized) == 1,
            'Readline PTY readiness or resize observation differs')
    markers = (READLINE_OUTPUT + b'\n', b'readline:raw-ctrl-c\n', b'readline:restored\n', b'tty:borrower\n')
    require(all(display.count(marker) == 1 for marker in markers)
            and list(map(display.index, markers)) == sorted(map(display.index, markers)),
            'Readline PTY edited Unicode line, raw Ctrl+C or restored output differs')
    if driver_digest not in UNSEQUENCED_PTY_DRIVERS:
        require(display.index(ready) < display.index(resized) < display.index(markers[0]),
                'Readline PTY resize transcript order differs')


def verify_restoration(path, target, terminal_result):
    windows = target == 'win-x64'
    typed = {'natural': (0, 6), 'raw-rollback': (0, 6), 'exception': (7, 2), 'exit': (0, 5),
             'stop': (23, 3), 'failed': (18, 4), 'close': (0, 1)}
    expected = [*typed, 'readline-records'] if windows else list(typed)
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    require(set(typed) == READLINE_ROUTES and [row['route'] for row in rows] == expected,
            'Readline SDK lifecycle route inventory differs')
    for row in rows:
        before, active, after = (row[key] for key in ('before', 'raw', 'after'))
        require(set(row) == {'route', 'before', 'raw', 'after'}
                and all(tty.sdk_mode(mode, windows) for mode in (before, active, after))
                and before == after != active, 'Readline SDK lost a terminal mode, code page or file flag')
        if windows:
            require(before['console'] + before['codepages'] == terminal_result and active['console'][0] & 15 == 8,
                    'Readline SDK Console did not match the borrowed mode or enter raw mode')
        else:
            _, borrowed_mode, borrowed_flags = terminal_result
            require(before['termios'][:6] == borrowed_mode[:6] and before['flags'] == [borrowed_flags] * 3
                    and not active['termios'][3] & tty.posix_raw_mask(target), 'Readline SDK PTY borrowed or raw mode differs')
    if not windows:
        expected_lines = [f'tty:sdk:restored {route} code={code} reason={reason}'.encode()
                          for route, (code, reason) in typed.items()]
        require(terminal_result[0].splitlines() == [*expected_lines, b'tty:borrower'],
                'Readline SDK cleanup did not produce the typed route results')


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS

    require((lane['schema'], lane['scope'], lane['target'], lane['formal_m3']) ==
            ('qaplet-m3-ci-lane.v1', SCOPE, target, False) and target in TARGETS,
            'Select the native Readline terminal lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'Readline terminal ran with a different workflow supply')
    directory, native_build, loader = native_launcher(originals, lane, handoff, target)
    verify_subjects(originals, lane, native_build, artifacts, fixtures, handoff)
    check_drivers(originals, directory, lane, producer)
    oracle = tty.verify_oracle(originals, lane['oracle'], directory, target)
    windows = target == 'win-x64'
    bridge = lane.get('bridge')
    if windows:
        require(bridge['driver'] == lane['drivers'][console.DRIVER]['executed']
                and PureWindowsPath(bridge['executable']['path']).is_absolute()
                and fingerprint(bridge['executable']) == fingerprint(bridge['retained']),
                'Readline private Console interpreter or driver differs')
        selected_file(originals, bridge['retained'], directory / tty.BRIDGE_EXECUTABLE)
    else:
        require(bridge is None, 'Readline PTY received a Windows Console bridge')
    cases = lane['cases']
    require(isinstance(cases, dict) and set(cases) <= set(CASES), 'Unexpected Readline terminal contract inventory')
    prepared, errors = preflight(originals, directory, cases, windows)
    result = {}
    for case_id in CASES:
        outcome = result[case_id] = {'kind': CONTROLS.kind if case_id == LIMITS else ORDINARY, 'status': 'not_run'}
        if case_id not in cases:
            continue
        if case_id in errors:
            outcome.update(status='fail', reason=errors[case_id])
            continue
        try:
            rows = cases[case_id]
            if case_id == LIMITS:
                require(rows['artifact'] == lane['consumers'][readline.NAME]
                        and rows['fixture'] == lane['fixtures'][LIMITS_FIXTURE], 'Readline SDK limits subjects differ')
                raw = readline.verify_case(originals, rows, CONTROLS, directory, case_id, loader, target, set(), (LIMITS,))
            else:
                raw = {}
                for side, row in rows.items():
                    here = directory / 'cases' / case_id / side
                    paths = prepared[case_id][side]
                    for ref in row['raw'].values():
                        originals.file(ref)
                    argv = terminal_argv(lane, loader, oracle, side)
                    if windows:
                        terminal_result = console.verify_capture(row['command'], argv, here, bridge, paths, side)
                    else:
                        terminal_result = verify_pty(originals, row['command'], argv, here, lane['host'],
                                                     row['raw'], paths, side, target,
                                                     driver=lane['drivers'][PTY_DRIVER]['executed'])
                    if case_id == RESTORATION:
                        verify_restoration(paths[tty.MODE_LOG], target, terminal_result)
                    raw[side] = row['raw']
            outcome.update(status='pass', raw=raw)
        except CASE_REPLAY_ERRORS as error:
            outcome.update(status='fail', reason=str(error))
    return {'contracts': result}
