# SPDX-License-Identifier: MIT
"""Read original native Clack terminal observations without launching the wizard again."""
import errno

from core_gate import require
from m3_native_matrix import distinct_file_ids, recorded_path, same, same_actual_leaf
from m3_tty import int_words, posix_mode, raw_posix_mode
from node_clack import CASES, FIXTURES, SDK_CASES, SDK_COMMON, compare_filesystem_errors
from node_clack_terminal import TERMINAL_BUDGET, WINDOWS_JOB_BUDGET, outcomes
from node_oracle import TARGETS as NATIVE_TARGETS, require_native_host
from node_tty_evidence import posix_status_flags_restored
from workflow_support import identity, parse_evidence_json

TARGETS = tuple(NATIVE_TARGETS)
HOST_FACTS = ('os', 'cpu', 'execution_arch', 'kernel', 'page_size', 'execution_mode', 'measurement')
# The retained R52 and R53 terminal drivers waited for the child before
# returning cleanup and recorded its exit code, but had no separate reap
# or group-action fields.
LEGACY_POSIX_DRIVERS = (
    {'sha256': '7c20100c4a24f31acaf3279223c86fcd6276ed258422a004fc8a09d419f13e7c', 'size_bytes': 16882},
    {'sha256': 'cb10e9e98d5129f5fd2bf98e791f9e2d5f41c99e3eb3bd236f0306690afc16a9', 'size_bytes': 17504},
)


def original_file(originals, reference, expected):
    path = originals.file(reference)
    require(same_actual_leaf(path, expected), f'Clack original belongs outside its case: {expected}')
    return path


def replay_console(frames):
    output = bytearray()
    require(bool(frames), 'Missing native Console frames')
    for frame in frames:
        columns, rows = frame['size']
        require((columns, rows) in ((80, 24), (100, 33)), 'Unexpected native Console dimensions')
        require(len(frame['rows']) == rows and all(isinstance(row, str) and len(row) <= columns
                                                  for row in frame['rows']), 'Invalid native Console frames')
        text = ''.join(row + ('\n' if len(row) < columns else '') for row in frame['rows'])
        converted = text.encode('utf-16-le', 'surrogatepass').decode('utf-16-le', 'surrogatepass')
        output.extend(converted.encode('utf-8', 'surrogatepass') + b'\n')
    return bytes(output)


def terminal_actions(actions, case, windows):
    resize = 'resize Console buffer and window' if windows else 'TIOCSWINSZ'
    expected = [{'operation': resize, 'columns': 80, 'rows': 24}]
    if windows:
        expected[0]['window_readback'] = [80, 24]
    require(actions[:1] == expected, 'Missing actual initial terminal size')
    if case == 'eof':
        require(actions[1:] == [{'operation': 'stdin redirected to zero-byte file'}], 'Missing EOF action')
        return
    others = actions[1:]
    if case == 'long-wait':
        wait, resized, *others = others
        seconds = wait.get('seconds')
        require(wait['operation'] == 'await input' and type(seconds) in (int, float)
                and 31 <= seconds < TERMINAL_BUDGET, 'Clack input wait is missing or shorter than required')
        expected_resize = {'operation': resize, 'columns': 100, 'rows': 33}
        if windows:
            expected_resize['window_readback'] = [100, 33]
        require(resized == expected_resize, 'Missing actual resize after idle input wait')
        if windows:
            require(others[0] == {'operation': 'WriteConsoleInputW', 'event': 'WINDOW_BUFFER_SIZE_EVENT',
                                  'columns': 100, 'rows': 33}, 'Missing Console resize event')
            others = others[1:]
    if case in ('sigint', 'sigterm'):
        *others, signal = others
        if windows:
            require(signal['operation'] == 'GenerateConsoleCtrlEvent' and signal['event'] == 'CTRL_C_EVENT'
                    and len(set(signal['pids'])) == 2 and all(type(pid) is int and pid > 0 for pid in signal['pids']),
                    'Missing private Console signal delivery')
        else:
            require(signal['operation'] == 'kill' and signal['signal'] == case.upper()
                    and type(signal['pid']) is int and signal['pid'] > 0, 'Missing native PTY signal delivery')

    if case == 'escape':
        strings = ['\x1b']
    elif case == 'raw-ctrl-c':
        strings = ['\x03']
    else:
        strings = ['\r\x1b[200~中e\u0301🙂\x1b[201~\r', 'n\r' if case == 'decline' else '\r']
        if case != 'decline':
            strings.append('\x1b[B\r')
    if windows:
        written = []
        for chunk in strings:
            if chunk.startswith('\x1b[B'):
                written.append({'operation': 'WriteConsoleInputW', 'unit': 0, 'virtual_key': 40, 'state': 0})
                chunk = chunk[3:]
            encoded = chunk.encode('utf-16-le')
            units = [int.from_bytes(encoded[i:i + 2], 'little') for i in range(0, len(encoded), 2)]
            for unit in units:
                key, state = {3: (67, 8), 13: (13, 0)}.get(unit, (0, 0))
                written.append({'operation': 'WriteConsoleInputW', 'unit': unit, 'virtual_key': key, 'state': state})
    else:
        written = [{'operation': 'write PTY', 'byte': byte} for byte in ''.join(strings).encode()]
    require(others == written, 'Clack terminal input actions differ from the fixed dialog')


def replay_file_error(originals, result, path, config_operand, windows):
    filesystem = result['evidence']['filesystem_error']
    raw = original_file(originals, filesystem['record'], path / 'clack-error.json')
    error = parse_evidence_json(raw.read_bytes())
    pid = error['processPid']
    fields = error['fields']
    raw_path = fields['path']['value']
    require(type(pid) is int and pid > 0 and isinstance(raw_path, str), 'Invalid Clack filesystem path owner')
    actual = recorded_path(raw_path)
    expected = recorded_path(config_operand + f'.pending-{pid}')
    if windows:
        actual, expected = str(actual).casefold(), str(expected).casefold()
    require(actual == expected and error['name'] == 'Error' and error['isError'] is True
            and fields == {'code': {'present': True, 'value': 'ENOENT'},
                           'errno': {'present': True, 'value': -4058 if windows else -2},
                           'syscall': {'present': True, 'value': 'open'},
                           'path': {'present': True, 'value': raw_path},
                           'dest': {'present': False}},
            'Clack filesystem error raw original differs')
    require(filesystem['error'] == error and filesystem['normalized_path'] == 'missing/config.json.pending-<pid>',
            'Clack filesystem error receipt differs from its raw original')


def check_posix_reap(cleanup, legacy):
    if legacy and not {'process_reaped', 'forced_group_actions'} & cleanup.keys():
        return
    require(cleanup.get('process_reaped') is True, 'Missing successful Clack PTY child reap')
    actions = cleanup.get('forced_group_actions')
    require(isinstance(actions, list) and all(
        isinstance(action, dict) and action.keys() == {'operation', 'pgid', 'signal', 'result'}
        and action['operation'] == 'killpg' and action['signal'] == 'SIGKILL'
        and type(action['pgid']) is int and action['pgid'] > 0
        and type(action['result']) is int and action['result'] == errno.ESRCH
        for action in actions), 'Clack PTY forced group actions contradict natural reap')


def replay_case(originals, observation, path, raw, case, launch, host, target, captures, *, legacy_posix_cleanup=False):
    windows = target == 'win-x64'

    def capture(reference, name):
        original = original_file(originals, reference, path / name)
        captures.append(original)
        return original

    require(observation['status'] == 'pass' and type(observation['runner_exit']) is int
            and observation['runner_exit'] == 0, 'Clack terminal runner failed')
    capture(observation['runner_stdout'], 'runner-stdout.bin')
    capture(observation['runner_stderr'], 'runner-stderr.bin')
    result_path = capture(observation['report'], 'report.json')
    result = parse_evidence_json(result_path.read_bytes())
    config = path / ('missing/config.json' if case == 'save-error' else 'config.json')
    recorded_config = str(recorded_path(raw) / config.relative_to(path).as_posix())
    require([recorded_path(part) for part in result['argv']] ==
            [recorded_path(part) for part in (*launch, recorded_config)], 'Clack native argv differs from its sealed inputs')
    require(result['status'] == 'pass' and result['case'] == case and result['error'] is None
            and result['host'] == {key: host[key] for key in HOST_FACTS}
            and type(result['exit_code']) is int and result['exit_code'] == observation['exit_code'],
            'Clack terminal result identity or execution failed')
    transcript = capture(result['transcript'], 'terminal.log').read_bytes()
    require(bool(transcript), 'Missing terminal transcript')
    terminal_actions(result['actions'], case, windows)
    if case == 'eof':
        require((path / 'empty-input').is_file() and (path / 'empty-input').stat().st_size == 0,
                'The terminal EOF source is not an empty file')
    cleanup = result['cleanup']
    require('error' not in cleanup, 'Clack terminal cleanup error contradicts natural reap')
    before, raw_mode, after = cleanup['modes_before_raw_after']
    if windows:
        raw_ready = isinstance(raw_mode, list) and len(raw_mode) == 5 and not raw_mode[0] & 7
        require(isinstance(before, list) and len(before) == 5, 'Missing native Console mode')
        restored = before == after and len(cleanup['processes_after']) == 1 and cleanup['processes_after'][0] > 0
        frames = capture(result['evidence']['console_frames'], 'console-frames.json')
        require(replay_console(parse_evidence_json(frames.read_bytes())) == transcript, 'Console transcript differs from raw frames')
        job_path = capture(observation['console_job'], 'report.job.json')
        console_job = parse_evidence_json(job_path.read_bytes())
        job = console_job['job']
        require(console_job['timed_out'] is False and console_job['budget_seconds'] == WINDOWS_JOB_BUDGET
                and console_job['launcher_exit'] == 0 and console_job['held_prompt'] is False
                and job['created_suspended'] is True and job['assigned_before_resume'] is True
                and job['active_processes'] == 0 and job['retained_processes_before_cleanup'] == 0
                and job['complete'] is True, 'Private Console Job did not retire naturally')
    else:
        check_posix_reap(cleanup, legacy_posix_cleanup)
        raw_ready = before != raw_mode and raw_posix_mode(raw_mode, target)
        require(posix_mode(before, target) and posix_mode(after, target), 'Missing native PTY termios mode')
        flags = cleanup['flags_before_after']
        restored = (before == after and int_words(flags, 2)
                    and posix_status_flags_restored(*flags, darwin=NATIVE_TARGETS[target][0] == 'Darwin'))
        require('console_job' not in observation, 'PTY capture unexpectedly uses a Console Job')
    require((raw_mode is None) if case == 'eof' else raw_ready, 'Missing raw terminal mode observation')
    require(cleanup['terminal_restored'] is True and cleanup['borrower_usable'] is True,
            'Missing terminal restoration or borrower result')
    if result['config'] is None:
        require(not config.exists() and 'config_sha256' not in observation, 'Unexpected configuration file')
    else:
        capture(result['config'], config.relative_to(path).as_posix())
        require(observation['config_sha256'] == result['config']['sha256'], 'Clack configuration digest differs')
    checks = outcomes(transcript, config, case, result['exit_code'])
    if case == 'save-error':
        replay_file_error(originals, result, path, result['argv'][-1], windows)
        require(observation['filesystem_error'] == result['evidence']['filesystem_error'],
                'Clack filesystem error summary differs')
        checks['filesystem_error'] = True
    checks.update(terminal_restored=restored, borrower_usable=b'CLACK-BORROWER' in transcript,
                  natural_reap=cleanup['supervisor_killed'] is False)
    require(checks == result['checks'] == observation['checks'] and all(checks.values()),
            'Clack raw transcript, configuration or terminal restoration failed')
    return checks


def replay_cases(originals, report, work, target, oracle, product, host, source):
    windows = target == 'win-x64'
    require(target in TARGETS and report['scope'] == 'ci-cli-only' and report['status'] == 'pass',
            'No successful supported Clack CLI terminal result')
    measured = report['host']
    require_native_host(measured, target)
    require(all(measured[key] == host[key] for key in HOST_FACTS),
            'Clack driver ran on a different native terminal host')
    cases = report['differential']
    require(set(cases) == set(CASES) and report['sdk'] == dict.fromkeys((*SDK_COMMON, *SDK_CASES), {'status': 'not_run'}),
            'Clack CLI replay requires the full applicable differential inventory')
    require(report['application_inputs_unchanged'] is True, 'Clack modified the original package inputs')
    fixture_map = {recorded_path(row['path']).name: row for row in report['fixtures']}
    require(len(report['fixtures']) == len(FIXTURES) and set(fixture_map) == set(FIXTURES), 'Missing Clack fixtures')
    for name, reference in fixture_map.items():
        path = original_file(originals, reference, work / 'app' / name)
        require(path.read_bytes() == (source / 'tests/fixtures/node-clack' / name).read_bytes(),
                'Clack fixture differs from the fixed source')
    actual_inventory = {p.relative_to(work / 'app').as_posix(): identity(p)['sha256']
                        for p in (work / 'app').rglob('*') if p.is_file()}
    require(actual_inventory == report['application_inputs'], 'Clack original application inventory differs')
    cli_path = fixture_map['cli.mjs']['path']
    commands = {'oracle': [*oracle, cli_path], 'cli': [*product, cli_path, '--']}
    # The caller binds the driver inventory to the original producer bytes.
    legacy_posix_cleanup = not windows and any(same(report['drivers'][1], driver) for driver in LEGACY_POSIX_DRIVERS)
    captures, verified = [], {}
    for case in CASES:
        row = cases[case]
        if windows and case == 'sigterm':
            require(row == {'status': 'not_run', 'reason': 'native Windows Console SIGINT only'},
                    'POSIX SIGTERM cannot count as Windows Console coverage')
            continue
        for side, launch in commands.items():
            record = row[side]
            path = work / case / side
            raw = recorded_path(record['report']['path']).parent
            replay_case(originals, record, path, raw, case, launch, host, target, captures,
                        legacy_posix_cleanup=legacy_posix_cleanup)
        allowed = []
        if case == 'save-error':
            mismatches, allowed = compare_filesystem_errors(row['oracle'], row['cli'])
            require(not mismatches, 'Clack original filesystem failures differ')
        require(row['status'] == 'pass' and row['differences'] == [] and row['allowed_differences'] == allowed
                and all(row['oracle'].get(key) == row['cli'].get(key)
                        for key in ('checks', 'exit_code', 'config_sha256')), 'Clack native comparison differs')
        verified[case] = 'pass'
    distinct_file_ids(captures)
    return verified
