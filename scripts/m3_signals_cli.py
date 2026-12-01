# SPDX-License-Identifier: MIT
"""Execute and replay #35 actual PTY/Console deliveries against signed Node."""
import shutil
import sys
from pathlib import Path, PureWindowsPath

import node_oracle
from m3_checkpoint_c import (HOST_MEASUREMENT, ROOT, checked_sdk, fingerprint, host_logs, record_path, require,
                             selected_file, verify_host, verify_interval, verify_receipt_lineage)
from node_buffer_acceptance import node_environment
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'signals-cli'
BACKENDS = {'linux-x64': ('35-posix-signals', 'scripts/node_tty_pty.py'),
            'win-x64': ('35-console-sigint', 'scripts/node_signals_console.py')}
FIXTURE = 'tests/fixtures/node-oracle/process-signals.mjs'
CLI = 'sdk/artifacts/qaplet.com'
LIMIT = 65536
TIMEOUT = 35
LINUX = {'signal-int': ('listen', 'SIGINT'), 'signal-term': ('listen', 'SIGTERM'),
         'signal-default': ('default', 'SIGTERM'), 'signal-default-raw': ('default-raw', 'SIGINT'),
         'signal-busy-default': ('busy-default', 'SIGTERM'), 'signal-busy-listener': ('busy-listener', 'SIGTERM'),
         'signal-once': ('once', 'SIGINT'), 'signal-raw': ('raw', 'SIGINT'), 'signal-unref': ('unref', None)}
WINDOWS = {route: (route, 'SIGINT' if route != 'unref' else None) for route in dict.fromkeys(
    route for route, _ in LINUX.values())}
DEFAULT = {'default', 'default-raw', 'busy-default', 'once'}
CALLBACK = {'listen', 'busy-listener', 'raw', 'once'}
SIDES = ('product', 'oracle')
CONSOLE_RAW_CLEARED = 1 | 2 | 4  # ENABLE_PROCESSED_INPUT, ENABLE_LINE_INPUT, ENABLE_ECHO_INPUT
LINUX_RAW_CLEARED = 1 | 2 | 8  # ISIG, ICANON, ECHO


def signed_originals(acquisition):
    signature = acquisition['signature']
    return {'node-oracle.lock.json': acquisition['lock'], 'SHASUMS256.txt': acquisition['checksums'],
            'SHASUMS256.txt.sig': signature['original'], 'release-key.gpg': signature['keyring'],
            **{f'signature.{stream}.log': ref for stream, ref in signature['command']['logs'].items()}}


def stage_oracle(args, directory, target, host):
    source = args.oracle_receipt.resolve()
    cache = args.oracle_cache.resolve()
    acquisition = node_oracle.load(source)
    directory.mkdir()
    (directory / 'cache').mkdir()
    locations = {'node-oracle.lock.json': node_oracle.LOCK, 'SHASUMS256.txt': cache / 'SHASUMS256.txt',
                 'SHASUMS256.txt.sig': cache / 'SHASUMS256.txt.sig',
                 'release-key.gpg': source.parent / 'release-key.gpg',
                 **{f'signature.{stream}.log': source.parent / 'acquisition-raw' / f'signature.{stream}.log'
                    for stream in ('stdout', 'stderr')}}
    for name, ref in signed_originals(acquisition).items():
        path = directory / name
        shutil.copyfile(locations[name], path)
        require(fingerprint(identity(path)) == fingerprint(ref), f'Signed Node original differs: {name}')
    shutil.copyfile(source, directory / 'acquisition.json')
    lock = node_oracle.load(node_oracle.LOCK)
    archive = lock['targets'][target]['archive']
    shutil.copyfile(cache / archive, directory / 'cache' / archive)
    oracle = {'acquisition': identity(directory / 'acquisition.json')}
    node_oracle.configured_oracle(directory / 'cache', target, lock, directory / 'profile',
                                  node_environment(), oracle, host=host)
    return oracle


def verify_oracle(originals, oracle, directory, target):
    from m3_native_matrix import Originals, verify_profile_probe, verify_signed_acquisition

    ref = oracle['acquisition']
    acquisition_path = selected_file(originals, ref, directory / 'acquisition.json')
    acquisition = originals.read(ref)
    local = originals.path(str(directory))
    source = Originals([f"{item['path']}={local / name}" for name, item in signed_originals(acquisition).items()])
    lock = node_oracle.load(node_oracle.LOCK)
    lock_ref = identity(node_oracle.LOCK)
    require(fingerprint(identity(local / node_oracle.LOCK.name)) == fingerprint(lock_ref),
            'Signal Oracle lock differs from the pinned release')
    chosen = verify_signed_acquisition(source, {**ref, 'path': str(acquisition_path)},
                                       {'lock': lock_ref, 'acquisition': {'signature': acquisition['signature']}},
                                       lock, target, historical=False)
    entry = lock['targets'][target]
    archive, executable = oracle['archive'], oracle['executable']
    selected_file(originals, archive, directory / 'cache' / entry['archive'])
    selected_file(originals, executable, directory / 'cache/executables' / target / Path(entry['binary']).name)
    require(fingerprint(chosen) == fingerprint(archive), 'Signal Oracle archive differs from signed input')
    originals.oracle_executable(archive, executable, entry)
    verify_profile_probe(originals, oracle, lock, target, directory / 'profile')
    return [executable['path'], *lock['flags']]


def run(args, output, supply, loader, report, lineage, originals):
    target = report['target']
    windows = target == 'win-x64'
    _, driver = BACKENDS[target]
    report['host']['measurement'] = HOST_MEASUREMENT
    report.update(evidence_directory=str(output), host_logs=host_logs(report['commands']), cases={},
                  driver=identity(ROOT / driver), python=str(Path(sys.executable).resolve()),
                  product=identity(supply / CLI), oracle=stage_oracle(args, output / 'oracle', target, report['host']))
    if loader:
        product = supply / CLI
        product.chmod(product.stat().st_mode | 0o111)
    lock = node_oracle.load(node_oracle.LOCK)
    launch = {'product': [*loader, report['product']['path'], 'run', '--compat=node'],
              'oracle': [report['oracle']['executable']['path'], *lock['flags']]}
    for case in WINDOWS if windows else LINUX:
        report['cases'][case] = sides = {}
        for side in SIDES:
            here = output / 'cases' / case / side
            here.mkdir(parents=True)
            fixture = here / Path(FIXTURE).name
            shutil.copyfile(ROOT / FIXTURE, fixture)
            before = identity(fixture)
            argv = target_argv(launch[side], str(fixture), side)
            receipt = here / 'raw/report.json'
            command = node_oracle.supervised(driver_argv(report, case, str(receipt), argv), here, TIMEOUT,
                                             node_environment(), LIMIT, stdio='regular-files')
            sides[side] = {'fixture': before, 'fixture_after': identity(fixture), 'driver_command': command,
                           'receipt': identity(receipt) if receipt.is_file() else None}
    outcomes = replay(originals, report, report['lineage'], lineage, target)
    report.update(status='pass' if all(result['status'] == 'pass' for result in outcomes['ordinary'].values())
                  else 'fail', replay=outcomes)


def driver_argv(lane, case, receipt, argv):
    return [lane['python'], '-B', lane['driver']['path'], '--case', case, '--report', receipt, '--', *argv]


def target_argv(launcher, fixture, side):
    return [*launcher, fixture, *(['--'] if side == 'product' else [])]


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS, same_actual_leaf, validate_loader

    contract, driver = BACKENDS[target]
    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native system signal lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane['lineage']), originals.file(handoff_ref)),
            'System signal lane refers to different supply receipt')
    producer, _ = checked_sdk(originals, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'System signal lane used a different workflow supply')
    directory, workspace = record_path(lane['evidence_directory']), record_path(lane['workspace'])
    verify_host(originals, lane, directory, workspace, target)
    supply = record_path(handoff['supplier']['path']).parent.parent
    image, = handoff['primary_artifacts']
    require(fingerprint(lane['product']) == fingerprint(image), 'System signal CLI differs from selected supply')
    selected_file(originals, image, supply / CLI)
    require(same_actual_leaf(originals.file(lane['product']), originals.file(image)), 'System signal CLI path differs')
    audited, = [row for row in producer['artifacts'] if row['name'] == 'qaplet']
    member, = [row for row in producer['package']['members'] if row['file'] == 'qaplet.com']
    require(audited['audit']['status'] == 'pass' and fingerprint(image) == fingerprint(audited) == fingerprint(member),
            'System signal CLI differs from audited archive')
    windows = target == 'win-x64'
    route = lane['loader']
    if windows:
        require(route == {'status': 'not_applicable', 'route': 'Windows PE CreateProcess'}
                and lane.get('loader_manifest') is None, 'Console requires native PE')
        loader = []
    else:
        validate_loader(originals, target, lane['host'], handoff, route, lane.get('loader_manifest'))
        require((route['os'], route['arch']) == ('Linux', 'x86_64'), 'Signal PTY requires Linux x64')
        require(same_actual_leaf(originals.file(route), originals.path(str(supply / 'loaders/ape-x86_64.elf'))),
                'Signal PTY loader path differs')
        loader = [route['path']]
    recipe = {row['path']: fingerprint(row) for row in producer['sdk_recipe']['files']}
    require(recipe[driver] == fingerprint(lane['driver']) == fingerprint(identity(ROOT / driver))
            and record_path(lane['driver']['path']) == workspace / driver
            and recipe[FIXTURE] == fingerprint(identity(ROOT / FIXTURE)), 'Signal driver or fixture differs from locked recipe')
    interpreter = PureWindowsPath(lane['python']) if windows else record_path(lane['python'])
    require(interpreter.is_absolute() and interpreter.name.lower().startswith('python'),
            'Missing native signal driver interpreter')
    oracle = verify_oracle(originals, lane['oracle'], directory / 'oracle', target)
    launch = {'product': [*loader, lane['product']['path'], 'run', '--compat=node'], 'oracle': oracle}
    expected = WINDOWS if windows else LINUX
    require(lane['cases'].keys() <= expected.keys(), 'Unexpected native signal case inventory')
    modes, files = {}, set()
    for case, (route, signame) in expected.items():
        mode = modes[case] = {}
        rows = lane['cases'].get(case, {})
        require(rows.keys() <= set(SIDES), 'Unexpected runtime side for system signal')
        for side in SIDES:
            if side not in rows:
                mode[side] = {'status': 'not_run'}
                continue
            try:
                mode[side] = verify_case(originals, lane, rows[side], directory, case, route, signame, side,
                                         launch[side], recipe[FIXTURE], files, target)
            except CASE_REPLAY_ERRORS as error:
                mode[side] = {'status': 'fail', 'reason': str(error)}
    accepted = {(case, side): result['status'] for case, sides in modes.items() for side, result in sides.items()}
    required = set(accepted.values())
    difference = 'observed_oracle_restoration_difference'
    complete = required <= {'pass', difference} and all(
        status != difference or (target, case, side) == ('win-x64', 'default-raw', 'oracle')
        for (case, side), status in accepted.items())
    status = 'pass' if complete else 'fail' if 'fail' in required else 'not_run'
    return {'ordinary': {contract: {'status': status, 'modes': modes}}}


def verify_case(originals, lane, row, directory, case, route, signame, side, launcher, recipe, files, target):
    from m3_native_matrix import (case_file, check_command, check_invocation, owned_directory,
                                  preflight_case_cleanup, preflight_complete_capture)

    here = directory / 'cases' / case / side
    local = owned_directory(originals, directory, originals.path(str(directory)), here)
    raw = here / 'raw'
    local_raw = owned_directory(originals, directory, originals.path(str(directory)), raw)
    windows = target == 'win-x64'

    def leaf(ref, expected, actual, limit=LIMIT):
        path = case_file(originals, ref, expected, actual, limit=limit)
        stat = path.stat()
        identifier = (stat.st_dev, stat.st_ino)
        require(stat.st_nlink == 1 and identifier not in files, f'Signal capture aliases another original: {expected}')
        files.add(identifier)
        originals.file(ref)
        return path

    fixture = row['fixture']
    require(row['fixture_after'] == fixture and fingerprint(fixture) == recipe, 'System signal fixture differs')
    leaf(fixture, here / Path(FIXTURE).name, local / Path(FIXTURE).name)
    receipt_ref = row['receipt']
    leaf(receipt_ref, raw / 'report.json', local_raw / 'report.json')
    receipt = originals.read(receipt_ref)
    hook_name = 'exit-hook.bin' if windows else 'report.terminal.exit-hook'
    hook = native_path(receipt_ref['path'], hook_name, windows)
    argv = target_argv(launcher, fixture['path'], side)
    command = row['driver_command']
    require(command['argv'] == driver_argv(lane, case, receipt_ref['path'], argv)
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == LIMIT
            and type(command['pid']) is int and command['pid'] > 0,
            'Native signal driver invocation differs')
    preflight_complete_capture(command)
    capture = here.with_name(side + '-capture')
    local_capture = owned_directory(originals, directory, originals.path(str(directory)), capture)
    for stream, ref in {'stdin': command['stdin'], **command['logs']}.items():
        filename = 'stdin.bin' if stream == 'stdin' else stream + '.log'
        leaf(ref, capture / filename, local_capture / filename, limit=0)
    preflight_case_cleanup(originals, command, target, capture, local_capture)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, str(here))
    check_command(originals, command, passed=True)
    require(receipt['argv'] == [*argv, route, hook] and receipt['case'] == case,
            'System signal actual application argv differs')
    require(set(command['logs']) == {'stdout', 'stderr'}, 'Native signal driver raw stream inventory differs')
    require(all(receipt['host'][key] == lane['host'][key] for key in
                ('os', 'kernel', 'cpu', 'execution_arch', 'execution_mode', 'page_size')),
            'System signal driver host differs from actual native lane')
    inputs = {ref['path']: ref for ref in receipt['inputs']}
    image = lane['product'] if side == 'product' else lane['oracle']['executable']
    expected = {fixture['path']: fixture, image['path']: image}
    if side == 'product' and not windows:
        expected[lane['loader']['path']] = lane['loader']
    require(len(inputs) == len(receipt['inputs']) and inputs.keys() == expected.keys()
            and all(fingerprint(ref) == fingerprint(expected[path]) for path, ref in inputs.items()),
            'System signal actual image, loader or fixture identity differs')
    raw_names = {'report.json'}
    if windows:
        stdout = leaf(receipt['stdout'], raw / 'stdout.bin', local_raw / 'stdout.bin').read_bytes()
        leaf(receipt['stderr'], raw / 'stderr.bin', local_raw / 'stderr.bin', limit=0)
        raw_names.update(('stdout.bin', 'stderr.bin'))
        require(receipt['error'] is None, 'Private Console failed to complete the owned process')
    else:
        stdout = leaf(receipt['transcript'], raw / 'report.terminal.log', local_raw / 'report.terminal.log').read_bytes()
        raw_names.add('report.terminal.log')
        verify_interval(receipt)
        require(record_path(receipt['cwd']) == here and receipt['timed_out_and_killed'] is False
                and receipt['checks']['process_reaped'] is True, 'Controlling PTY did not reap its actual child')
    output = [b'signals:ready', *([b'signals:raw 03'] if route == 'raw' else []),
              *([b'signals:busy-complete'] if route == 'busy-listener' else []),
              *([f'signals:received {signame}'.encode()] if route in CALLBACK else []),
              *([b'signals:beforeExit'] if route not in DEFAULT else []),
              *([] if windows else [b'tty:borrower'])]
    # The same PTY transcript can span raw mode and restored output processing.
    require(stdout.replace(b'\r\n', b'\n') == b'\n'.join(output) + b'\n',
            'Signal identity, raw byte/callback order, diagnostic or exit-hook output differs')
    for field, name, present, expected_bytes in (
            ('exit_hook', hook_name, route not in DEFAULT, b'signals:exit\n'),
            ('busy_gate', hook_name + '.busy', route.startswith('busy-'), b'busy\n')):
        if present:
            require(leaf(receipt[field], raw / name, local_raw / name).read_bytes() == expected_bytes,
                    f'Wrong signal fixture {field} bytes')
            raw_names.add(name)
        else:
            require(receipt[field] is None and not (local_raw / name).exists() and not (local_raw / name).is_symlink(),
                    f'Unexpected signal fixture {field}')
    require({leaf.name for leaf in local_raw.iterdir()} == raw_names, 'Unexpected system signal raw file inventory')
    actions = verify_actions(receipt['actions'], route, signame, windows, command['pid'])
    modes = verify_modes(receipt, route, windows)
    default_exit = 0xc000013a if windows else -{'SIGINT': 2, 'SIGTERM': 15}.get(signame, 0)
    require(type(receipt['exit_code']) is int and receipt['exit_code'] == (default_exit if route in DEFAULT else 0),
            'Native signal exit status differs')
    difference = windows and side == 'oracle' and route == 'default-raw' and modes[0] != modes[2]
    require(modes[0] == modes[2] or (difference and modes[1] == modes[2] and modes[0][1:] == modes[2][1:]),
            'Terminal mode, flags or code pages were not restored')
    require(type(command['exit_code']) is int and command['exit_code'] == int(difference)
            and receipt['status'] == ('fail' if difference else 'pass'), 'Native signal driver result differs')
    return {'status': 'observed_oracle_restoration_difference' if difference else 'pass',
            'exit_code': receipt['exit_code'], 'terminal_modes': modes, 'actions': actions,
            'shared_flags': receipt.get('flags_before_after'), 'raw': receipt_ref}


def native_path(reference, name, windows):
    path = PureWindowsPath(reference) if windows else record_path(reference)
    return str(path.with_name(name))


def verify_actions(actions, route, signame, windows, launcher_pid):
    byte = ({'api': 'WriteConsoleInputW', 'character': 3, 'records': 1} if windows else
            {'operation': 'write PTY master', 'byte': 3, 'written': 1})
    require(len(actions) == (2 if route in ('raw', 'once') else int(signame is not None)),
            'Native signal action count differs')
    actual = actions
    if route == 'raw':
        require(actions[0] == byte and all(type(actions[0][key]) is int for key, value in byte.items()
                                          if type(value) is int),
                'Raw Ctrl+C must be a terminal input record/byte before OS delivery')
        actual = actions[1:]
    subjects = []
    for action in actual:
        if windows:
            pids = action['pids']
            require(len(pids) == 2 and pids == sorted(set(pids))
                    and all(type(pid) is int and pid > 0 and pid != launcher_pid for pid in pids)
                    and type(action['event']) is int and type(action['group']) is int
                    and action == {'api': 'GenerateConsoleCtrlEvent', 'event': 0, 'group': 0, 'pids': pids},
                    'Windows signal must be CTRL_C_EVENT in an isolated Console')
            subjects.append(pids)
        else:
            pid = action['pid']
            require(type(pid) is int and pid > 0 and pid != launcher_pid
                    and type(action['result']) is int
                    and action == {'operation': 'kill', 'pid': pid, 'signal': signame, 'result': 0},
                    'POSIX signal identity or owned PTY process differs')
            subjects.append(pid)
    require(not subjects or all(subject == subjects[0] for subject in subjects), 'Native signal recipient changed')
    return actions


def verify_modes(receipt, route, windows):
    modes = receipt['modes_before_raw_after' if windows else 'terminal_mode_before_raw_after']
    require(isinstance(modes, list) and len(modes) == 3, 'Missing terminal mode observations')
    before, raw, after = modes
    for mode in (before, after, *([raw] if route in ('raw', 'default-raw') else [])):
        require(isinstance(mode, list) and len(mode) == (3 if windows else 7), 'Missing observed terminal mode')
        require(all(type(word) is int and word >= 0 for word in (mode if windows else mode[:6] + mode[6])),
                'Malformed observed terminal mode')
    if not windows:
        flags = receipt['flags_before_after']
        require(len(flags) == 2 and all(type(flag) is int and flag >= 0 for flag in flags) and flags[0] == flags[1]
                and receipt['profile'] == {'term': 'xterm-256color', 'columns': 80, 'rows': 24},
                'Linux shared stream flags or controlling PTY profile differs')
    if route in ('raw', 'default-raw'):
        index, mask = (0, CONSOLE_RAW_CLEARED) if windows else (3, LINUX_RAW_CLEARED)
        require(before[index] & mask and not raw[index] & mask,
                'Actual raw terminal mode was not observed')
    else:
        require(raw is None, 'Unexpected raw mode observation')
    return modes
