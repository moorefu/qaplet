# SPDX-License-Identifier: MIT
"""Execute and replay #35 actual PTY/Console deliveries against signed Node."""
import shutil
import sys
from pathlib import Path, PureWindowsPath

import node_oracle
from m3_tty import int_words, linux_mode
from m3_checkpoint_c import (HOST_MEASUREMENT, ROOT, checked_sdk, fingerprint, host_logs, record_path, require,
                             selected_file, verify_host, verify_interval, verify_receipt_lineage)
from node_buffer_acceptance import node_environment
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'signals-cli'
BACKENDS = {'linux-x64': ('35-posix-signals', 'scripts/node_tty_pty.py'),
            'win-x64': ('35-console-sigint', 'scripts/node_signals_console.py')}
FIXTURE = 'tests/fixtures/node-oracle/process-signals.mjs'
OBSERVER = 'scripts/m3_signal_processes.py'
PROCESS = 'process.json'
CLI = 'sdk/artifacts/qaplet.com'
LIMIT = 65536
TIMEOUT = 35
# These budgets are fixed by node_oracle.configured_oracle().
ORACLE_PROBE_TIMEOUT = 30
ORACLE_PROBE_LIMIT = 8 * 1024 * 1024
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


def signed_original_locations(source, cache):
    return {'node-oracle.lock.json': node_oracle.LOCK, 'SHASUMS256.txt': cache / 'SHASUMS256.txt',
            'SHASUMS256.txt.sig': cache / 'SHASUMS256.txt.sig',
            'release-key.gpg': source.parent / 'release-key.gpg',
            **{f'signature.{stream}.log': source.parent / 'acquisition-raw' / f'signature.{stream}.log'
               for stream in ('stdout', 'stderr')}}


def map_signed_originals(originals, source, cache):
    # Native CI consumers download the provider files into their own checkout.
    refs = signed_originals(node_oracle.load(source))
    locations = signed_original_locations(source, cache)
    parents = {}
    for name, ref in refs.items():
        recorded = str(record_path(ref['path']).parent)
        actual = locations[name].parent.as_posix()
        require(parents.setdefault(recorded, actual) == actual, 'Ambiguous signed Oracle original directory')
    originals.maps.extend(parents.items())
    originals.maps.sort(key=lambda pair: len(pair[0]), reverse=True)


def verify_staged_oracle_host(oracle, lane_host, target):
    system, arch = node_oracle.TARGETS[target]
    if system != 'Darwin':
        return
    host = oracle.get('host')
    require(isinstance(host, dict), 'Missing in-process Darwin Oracle host evidence')
    node_oracle.require_native_host(host, target)
    facts = ('os', 'cpu', 'execution_arch', 'execution_mode', 'kernel', 'page_size')
    require(all(host[fact] == lane_host[fact] for fact in facts),
            'Darwin Oracle host differs from the selected lane')
    startup, measured = lane_host['translation'], host['translation']
    keys = (node_oracle.TRANSLATED, node_oracle.APPLE_SILICON)
    mismatch = 'Darwin in-process and startup sysctl evidence differ'
    require(startup.keys() == measured.keys() == set(keys), mismatch)
    for key in keys:
        probe = measured[key]
        require(probe.keys() == {'errno', 'size_bytes', 'value'} and type(probe['errno']) is int, mismatch)
        if probe['errno'] == 0:
            expected = {'exit_code': 0, 'stdout': f"{probe['value']}\n", 'stderr': ''}
        else:
            require(arch == 'x86_64', mismatch)
            expected = {'exit_code': 1, 'stdout': '', 'stderr': f"sysctl: unknown oid '{key}'\n"}
        observation = startup[key]
        require(type(observation['exit_code']) is int and observation == expected, mismatch)


def stage_oracle(args, directory, target, host):
    source = args.oracle_receipt.resolve()
    cache = args.oracle_cache.resolve()
    acquisition = node_oracle.load(source)
    directory.mkdir()
    (directory / 'cache').mkdir()
    locations = signed_original_locations(source, cache)
    for name, ref in signed_originals(acquisition).items():
        path = directory / name
        shutil.copyfile(locations[name], path)
        require(fingerprint(identity(path)) == fingerprint(ref), f'Signed Node original differs: {name}')
    shutil.copyfile(source, directory / 'acquisition.json')
    lock = node_oracle.load(node_oracle.LOCK)
    archive = lock['targets'][target]['archive']
    shutil.copyfile(cache / archive, directory / 'cache' / archive)
    oracle = {'acquisition': identity(directory / 'acquisition.json')}
    if node_oracle.TARGETS[target][0] == 'Darwin':
        # sysctl as a subprocess reports its own translation state.
        oracle['host'] = node_oracle.measured_host()
        verify_staged_oracle_host(oracle, host, target)
        host = oracle['host']
    node_oracle.configured_oracle(directory / 'cache', target, lock, directory / 'profile',
                                  node_environment(), oracle, host=host)
    return oracle


def preflight_oracle_profile(originals, oracle, directory, target):
    from m3_native_matrix import (case_file, distinct_file_ids, owned_directory, preflight_complete_capture,
                                  preflight_regular_capture, verify_bounded_leader_exit)

    limit = ORACLE_PROBE_LIMIT
    probe = oracle['probe']
    require(type(probe['pid']) is int and probe['pid'] > 0
            and type(probe['timeout_seconds']) is int and probe['timeout_seconds'] == ORACLE_PROBE_TIMEOUT
            and type(probe['max_output_bytes']) is int and probe['max_output_bytes'] == limit,
            'Oracle profile probe PID or finite budget differs')
    verify_bounded_leader_exit(probe, 'Oracle profile probe')
    preflight_complete_capture(probe)
    local = originals.path(str(directory))
    cwd = directory / 'oracle/profile'
    paths = preflight_regular_capture(originals, directory, local, cwd, probe, target, limit)
    package = cwd / 'node_modules/qaplet-oracle-profile'
    physical_package = owned_directory(originals, directory, local, package)
    for ref in oracle['profile_inputs']:
        name = record_path(ref['path']).name
        paths.append(case_file(originals, ref, package / name, physical_package / name,
                               limit=limit, single_link=True))
    distinct_file_ids(paths)


def verify_oracle(originals, oracle, directory, target, *, independent_acquisition=None):
    from m3_native_matrix import Originals, distinct_file_ids, verify_profile_probe, verify_signed_acquisition

    ref = oracle['acquisition']
    acquisition_path = selected_file(originals, ref, directory / 'acquisition.json')
    acquisition = originals.read(ref)
    local = originals.path(str(directory))
    refs = signed_originals(acquisition)
    if independent_acquisition is None:
        source = Originals([f"{item['path']}={local / name}" for name, item in refs.items()])
        selected = {**ref, 'path': str(acquisition_path)}
    else:
        paths = [originals.file(independent_acquisition), acquisition_path]
        for name, original in refs.items():
            if name == node_oracle.LOCK.name:
                # Strict replay mounts the provider's separately uploaded lock
                # at its recorded Git path after binding it to the frozen source.
                paths.append(originals.file(original))
            else:
                paths.append(selected_file(originals, original, record_path(original['path'])))
            staged = directory / name
            paths.append(selected_file(originals, {**original, 'path': str(staged)}, staged))
        distinct_file_ids(paths)
        source, selected = originals, independent_acquisition
    lock = node_oracle.load(node_oracle.LOCK)
    lock_ref = identity(node_oracle.LOCK)
    require(fingerprint(identity(local / node_oracle.LOCK.name)) == fingerprint(lock_ref),
            'Signal Oracle lock differs from the pinned release')
    signed = {'lock': lock_ref, 'acquisition': {'signature': acquisition['signature']}}
    chosen = verify_signed_acquisition(source, selected, signed, lock, target, historical=False)
    entry = lock['targets'][target]
    archive, executable = oracle['archive'], oracle['executable']
    staged_archive = selected_file(originals, archive, directory / 'cache' / entry['archive'])
    selected_file(originals, executable, directory / 'cache/executables' / target / Path(entry['binary']).name)
    require(fingerprint(chosen) == fingerprint(archive), 'Signal Oracle archive differs from signed input')
    if independent_acquisition is not None:
        recorded_cache = record_path(acquisition['checksums']['path']).parent
        provider_archive = selected_file(source, chosen, recorded_cache / entry['archive'])
        distinct_file_ids([*paths, staged_archive, provider_archive])
    originals.oracle_executable(archive, executable, entry)
    verify_profile_probe(originals, oracle, lock, target, directory / 'profile')
    return [executable['path'], *lock['flags']]


def run(args, output, supply, loader, report, lineage, originals):
    target = report['target']
    windows = target == 'win-x64'
    _, driver = BACKENDS[target]
    report['host']['measurement'] = HOST_MEASUREMENT
    report.update(evidence_directory=str(output), host_logs=host_logs(report['commands']), cases={},
                  driver=identity(ROOT / driver), observer=identity(ROOT / OBSERVER),
                  python=str(Path(sys.executable).resolve()),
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
                           'receipt': identity(receipt) if receipt.is_file() else None,
                           'process': identity(receipt.with_name(PROCESS)) if receipt.with_name(PROCESS).is_file()
                           else None}
    outcomes = replay(originals, report, report['lineage'], lineage, target)
    report.update(status='pass' if all(result['status'] == 'pass' for result in outcomes['ordinary'].values())
                  else 'fail', replay=outcomes)


def driver_argv(lane, case, receipt, argv):
    return [lane['python'], '-B', lane['observer']['path'], '--case', case, '--report', receipt, '--', *argv]


def target_argv(launcher, fixture, side):
    return [*launcher, fixture, *(['--'] if side == 'product' else [])]


def accepted_status(target, case, side, status):
    return status == 'pass' or (
        status == 'observed_oracle_restoration_difference'
        and (target, case, side) == ('win-x64', 'default-raw', 'oracle'))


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
    require(recipe[driver] == fingerprint(lane['driver']) == fingerprint(identity(originals.product_checkout / driver))
            and record_path(lane['driver']['path']) == workspace / driver
            and recipe[FIXTURE] == fingerprint(identity(ROOT / FIXTURE)), 'Signal driver or fixture differs from locked recipe')
    observer = lane.get('observer')
    if observer is not None:
        require(fingerprint(observer) == fingerprint(identity(ROOT / OBSERVER)), 'Unreviewed signal process observer')
        selected_file(originals, observer, workspace / OBSERVER)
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
    complete = all(accepted_status(target, case, side, status) for (case, side), status in accepted.items())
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
    expected_argv = (driver_argv(lane, case, receipt_ref['path'], argv) if lane.get('observer') else
                     [lane['python'], '-B', lane['driver']['path'], '--case', case, '--report', receipt_ref['path'],
                      '--', *argv])
    require(command['argv'] == expected_argv
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == LIMIT
            and native_pid(command['pid'], windows),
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
    actions = verify_actions(receipt['actions'], route, signame, windows, command['pid'])
    modes = verify_modes(receipt, route, windows)
    require(lane.get('observer') and row.get('process'), 'Missing independent native signal process observation')
    process = row['process']
    leaf(process, raw / PROCESS, local_raw / PROCESS, limit=4096)
    verify_process(originals.read(process), command['pid'], receipt['exit_code'], actions, route, windows)
    raw_names.add(PROCESS)
    require({leaf.name for leaf in local_raw.iterdir()} == raw_names, 'Unexpected system signal raw file inventory')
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
            'shared_flags': receipt.get('flags_before_after'), 'raw': receipt_ref, 'process': process}


def native_path(reference, name, windows):
    path = PureWindowsPath(reference) if windows else record_path(reference)
    return str(path.with_name(name))


def native_pid(value, windows):
    return type(value) is int and 2 <= value <= (0xffffffff if windows else 4194303)


def verify_actions(actions, route, signame, windows, launcher_pid):
    byte = ({'api': 'WriteConsoleInputW', 'character': 3, 'records': 1} if windows else
            {'operation': 'write PTY master', 'byte': 3, 'written': 1})
    require(isinstance(actions, list) and len(actions) == (2 if route in ('raw', 'once') else int(signame is not None)),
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
            require(isinstance(pids, list) and len(pids) == 2
                    and all(native_pid(pid, windows) and pid != launcher_pid for pid in pids)
                    and pids[0] < pids[1]
                    and type(action['event']) is int and type(action['group']) is int
                    and action == {'api': 'GenerateConsoleCtrlEvent', 'event': 0, 'group': 0, 'pids': pids},
                    'Windows signal must be CTRL_C_EVENT in an isolated Console')
            subjects.append(pids)
        else:
            pid = action['pid']
            require(native_pid(pid, windows) and pid != launcher_pid
                    and type(action['result']) is int
                    and action == {'operation': 'kill', 'pid': pid, 'signal': signame, 'result': 0},
                    'POSIX signal identity or owned PTY process differs')
            subjects.append(pid)
    require(not subjects or all(subject == subjects[0] for subject in subjects), 'Native signal recipient changed')
    return actions


def verify_process(observed, runner, exit_code, actions, route, windows):
    owner, child, reaped = (observed[key] for key in ('owner_pid', 'launched_pid', 'reaped_pid'))
    require(all(native_pid(pid, windows) for pid in (owner, child, reaped))
            and reaped == child and child not in (owner, runner)
            and type(observed['exit_code']) is int and observed['exit_code'] == exit_code,
            'Native signal process launch and reap identity differs')
    deliveries = actions[1:] if route == 'raw' else actions
    if windows:
        parent = observed['parent_pid']
        before, active, after = observed['console_pids_before_running_after']
        members = sorted((owner, child))
        require(native_pid(parent, windows) and parent == runner and owner != runner
                and all(isinstance(pids, list) and all(native_pid(pid, windows) for pid in pids)
                        for pids in (before, active, after))
                and before == after == [owner]
                and (active == members or route == 'unref' and active == [owner]),
                'Private Console owner membership or retirement differs')
        require(all(action['pids'] == members for action in deliveries),
                'Windows delivery recipients differ from the observed private Console members')
    else:
        pid_max = observed['pid_max']
        require(owner == runner and type(pid_max) is int and max(owner, child) < pid_max <= 4194304
                and observed['no_waitable_child'] is True, 'Linux PTY child was not reaped by its observed owner')
        require(all(action['pid'] == child for action in deliveries),
                'POSIX signal recipient differs from the observed PTY child')


def verify_modes(receipt, route, windows):
    modes = receipt['modes_before_raw_after' if windows else 'terminal_mode_before_raw_after']
    require(isinstance(modes, list) and len(modes) == 3, 'Missing terminal mode observations')
    before, raw, after = modes
    for mode in (before, after, *([raw] if route in ('raw', 'default-raw') else [])):
        if windows:
            require(int_words(mode, 3) and all(word <= 0xffffffff for word in mode) and all(mode[1:]),
                    'Malformed observed Console mode or code page')
        else:
            require(linux_mode(mode) and all(word <= 0xffffffff for word in mode[:6])
                    and all(character <= 255 for character in mode[6]),
                    'Malformed observed Linux terminal mode or control characters')
    if not windows:
        flags = receipt['flags_before_after']
        require(int_words(flags, 2) and all(flag <= 0xffffffff for flag in flags) and flags[0] == flags[1]
                and receipt['profile'] == {'term': 'xterm-256color', 'columns': 80, 'rows': 24},
                'Linux shared stream flags or controlling PTY profile differs')
    if route in ('raw', 'default-raw'):
        index, mask = (0, CONSOLE_RAW_CLEARED) if windows else (3, LINUX_RAW_CLEARED)
        require(before[index] & mask and not raw[index] & mask,
                'Actual raw terminal mode was not observed')
    else:
        require(raw is None, 'Unexpected raw mode observation')
    return modes
