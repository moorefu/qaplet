# SPDX-License-Identifier: MIT
"""Collect and replay #12's original native file format and URL identity checks."""
import ast
from contextlib import contextmanager
from datetime import datetime
import errno
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import stat
import tempfile
import time

from core_gate import interval
from foundation import now
from m3_checkpoint_c import (ROOT, checked_sdk, fingerprint, host_logs, record_path, require,
                             selected_file, verify_host, verify_receipt_lineage)
from m3_package_cli import preflight_capture
from m3_package_cache_files import CLI, checkout, read_leaf, replay_command, strict_json
from m3_package_os import (CWD_BYTES, CWD_MARKER, LINK_KIND, acl_args, capture, observe_link,
                           require_exit, sid_from_stdout, system_tool, windows_tool)
from m3_signals_cli import stage_oracle, verify_oracle
from node_buffer_acceptance import NODE_ENVIRONMENT_VARIABLES
import node_oracle
from startup import check_ci_commit
from workflow_support import identity, write_json


SCOPE = 'module-format-os'
ALIAS, PERMISSION = CASES = ('12-os-alias', '12-os-permission')
ORIGINAL = 'scripts/node_format_os_acceptance.py'
LINKS = {
    'main-file-symlink.mjs': 'real/main.mjs',
    'canonical-cjs.mjs': 'real/main.cjs',
    'canonical-esm.cjs': 'real/main.mjs',
    'canonical-require.xyz': 'real/require.cjs',
    'canonical-known.xyz': 'real/target.mjs',
    'canonical-unknown.mjs': 'real/unknown.xyz',
}
EXTENSIONS = ('canonical-known.xyz', 'canonical-unknown.mjs')
ALIAS_STATE = b"""const fields = e => ({
  error: e instanceof Error, name: e.name, code: e.code,
  url: e.url ?? null, errno: e.errno ?? null, syscall: e.syscall ?? null,
  path: e.path ?? null, dest: e.dest ?? null
});
let row;
try {
  const mod = await import('./linked/target.mjs');
  row = {filename: mod.filename.replaceAll('\\\\', '/'), ordinal: mod.ordinal, moved: mod.moved ?? false};
} catch (error) {
  row = fields(error);
}
console.log(JSON.stringify(row));
"""
POSIX_RECOVERY = b"""if ((await import('./blocked.mjs')).value !== 42 ||
    (await import('./package/entry.js')).value !== 43) {
  throw Error('restored source and package reads');
}
"""


PERMISSION_FIELDS = b"""function observe(load, body) {
  return Promise.resolve().then(load).then(
    () => ({loaded: true}),
    e => ({error: e instanceof Error, name: e.name, code: e.code, errno: e.errno,
           syscall: e.syscall, path: e.path?.replaceAll('\\\\', '/'), dest: e.dest, body: body()})
  );
}
"""
POSIX_FIELDS = b"""console.log(JSON.stringify([
  await observe(() => import('./blocked.mjs'), () => undefined),
  await observe(() => import('./package/entry.js'), () => undefined)
]));
"""
ACL_FIELDS = b"""console.log(JSON.stringify([
  await observe(() => import('./blocked.mjs'), () => globalThis.aclESM),
  await observe(() => import('./acl-package/entry.js'), () => globalThis.aclPackage)
]));
"""
ACL_CJS_FIELDS = b"""observe(() => require('./blocked.cjs'), () => globalThis.aclCJS)
  .then(row => console.log(JSON.stringify([row])));
"""


def literal_graph(block, name):
    assignment, = [node for node in block if isinstance(node, ast.Assign) and
                   any(isinstance(lhs, ast.Name) and lhs.id == name for lhs in node.targets)]
    return {path: code.encode('utf-8') for path, code in ast.literal_eval(assignment.value).items()}


def fixture_graph(case, windows):
    # The SDK recipe already seals these literal original fixtures.
    tree = ast.parse((ROOT / ORIGINAL).read_bytes())
    main, = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'main']
    if case == ALIAS:
        graph = literal_graph(main.body, 'sources')
        return {**graph, 'alias-state.mjs': ALIAS_STATE,
                'moved/target.mjs': graph['real/target.mjs'] + b'export const moved=true;\n'}
    branch, = [node for node in main.body if isinstance(node, ast.If)
               and ast.unparse(node.test) == "os.name != 'nt'"]
    graph = literal_graph(branch.orelse if windows else branch.body, 'permission_sources')
    graph['permission-fields.mjs'] = PERMISSION_FIELDS + (ACL_FIELDS if windows else POSIX_FIELDS)
    if windows:
        graph['permission-fields.cjs'] = PERMISSION_FIELDS + ACL_CJS_FIELDS
    else:
        graph['permission-recovery.mjs'] = POSIX_RECOVERY
    return graph


def alias_variants(links):
    return {
        'directory-alias': 'driver.mjs',
        'main-through-directory-alias': 'linked/main.mjs',
        'alias-initial': 'alias-state.mjs',
        **{name: name for name in tuple(LINKS)[:3] if links[name]['kind'] != 'not_run'},
        **({'canonical-target-extensions': 'canonical-driver.mjs'}
           if all(links[name]['kind'] != 'not_run' for name in EXTENSIONS) else {}),
        **({'canonical-CJS-request-extension': 'canonical-require.cjs'}
           if links['canonical-require.xyz']['kind'] != 'not_run' else {}),
        'alias-missing': 'alias-state.mjs',
        'alias-changed': 'alias-state.mjs',
    }


def permission_variants(windows):
    if windows:
        return (('blocked.mjs', 'blocked.cjs', 'acl-package/package.json'),
                ('acl-esm.mjs', 'acl-cjs.cjs', 'acl-package.mjs', 'permission-fields.mjs', 'permission-fields.cjs'),
                ('acl-recovery.mjs', 'acl-recovery.cjs'))
    return ('blocked.mjs', 'package/package.json'), ('permissions.mjs', 'permission-fields.mjs'), ('permission-recovery.mjs',)


def event():
    return {'at': now(), 'monotonic_ns': time.monotonic_ns()}


def physical_directory(path, parent):
    info = path.lstat()
    require(path.parent == parent and path.resolve(strict=True) == path and stat.S_ISDIR(info.st_mode)
            and not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            'Expected an owned physical module fixture directory')


def physical_file(path, live):
    parent = live
    for name in path.parent.relative_to(live).parts:
        child = parent / name
        physical_directory(child, parent)
        parent = child
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and path.resolve(strict=True) == path
            and not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            'Expected an owned physical module fixture file')
    return info


def retain(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(data)
    return identity(path)


@contextmanager
def fixture(directory, graph, observations):
    windows = os.name == 'nt'
    temp = directory if windows else Path('/tmp').resolve(strict=True)
    live = Path(tempfile.mkdtemp(dir=temp, prefix='qaplet-format-')).resolve(strict=True)
    observations['live'] = str(live)
    observations['uid'] = None if windows else os.geteuid()
    try:
        physical_directory(live, temp)
        require(windows or observations['uid'] > 0, 'Actual module DAC requires a non-root user')
        for name, data in graph.items():
            path = live / name
            retain(path, data)
            physical_file(path, live)
            require(path.read_bytes() == data, 'Live module fixture bytes differ')
        observations['initialized'] = event()
        yield live
    finally:
        physical_directory(live, temp)
        shutil.rmtree(live)
        require(not os.path.lexists(live), 'Temporary module fixture was not removed')
        observations['retired'] = event()


def create_link(live, name, destination, tool, *, label=None):
    path, target = live / name, live / destination
    directory = label is not None
    require(not os.path.lexists(path) and path.parent == live, 'Module alias must start absent')
    if directory:
        physical_directory(target, live)
    else:
        physical_file(target, live)
    try:
        os.symlink(target, path, target_is_directory=directory)
    except OSError as error:
        if os.name != 'nt' or getattr(error, 'winerror', None) != 1314:
            raise
        if not directory:
            require(not os.path.lexists(path), 'Optional Windows file alias unexpectedly exists')
            return {'kind': 'not_run', 'link': str(path), 'target': str(target), 'symlink_winerror': 1314}
        tool(label, 'cmd.exe', ['/d', '/c', 'mklink', '/J', str(path), str(target)])
        return observe_link(path, target, 'junction', 1314)
    return observe_link(path, target, 'symlink')


def release_link(live, info):
    link, destination = Path(info['link']), Path(info['target'])
    require(link.parent == live and observe_link(link, destination, info['kind'], info['symlink_winerror']) == info,
            'Module alias changed before removal')
    if info['kind'] == 'junction':
        link.rmdir()
    else:
        link.unlink()
    require(not os.path.lexists(link), 'Removed module alias still exists')


def collect_alias(live, observations, children, tool):
    observations['initial'] = create_link(live, 'linked', 'real', tool, label='initial-junction')
    links = observations['optional'] = {name: create_link(live, name, destination, tool)
                                        for name, destination in LINKS.items()}
    observations['aliased'] = event()
    for name, entry in alias_variants(links).items():
        if name == 'alias-missing':
            release_link(live, observations['initial'])
            require(not (live / 'linked/target.mjs').exists(), 'Removed module target is still accessible')
            observations['missing'] = event()
        elif name == 'alias-changed':
            observations['replacement'] = create_link(live, 'linked', 'moved', tool, label='replacement-junction')
            observations['changed'] = event()
        children(name, live / entry)
    release_link(live, observations['replacement'])


def collect_permission(directory, live, graph, observations, children, tool, restored):
    windows = os.name == 'nt'
    blocked, denied, recovered = permission_variants(windows)
    sid = sid_from_stdout(tool('whoami', 'whoami.exe', ['/user', '/fo', 'csv', '/nh'])) if windows else None
    entries = observations['permissions'] = {}
    pending = []

    def change(index, path, deny):
        physical_file(path, live)
        if windows:
            mode = 'deny' if deny else 'restore'
            tool(f'{mode}-{index}', 'icacls.exe', acl_args(path, sid, deny))
        else:
            path.chmod(0 if deny else 0o600)

    try:
        for index, name in enumerate(blocked):
            path = live / name
            pending.append((index, path))
            change(index, path, True)
            try:
                path.read_bytes()
            except PermissionError as error:
                entries[name] = {'denied': event(), 'errno': error.errno,
                                 'winerror': getattr(error, 'winerror', None),
                                 'mode': None if windows else stat.S_IMODE(path.stat().st_mode)}
            else:
                raise ValueError('Actual OS read was not denied: ' + name)
        for name in denied:
            children(name, live / name)
    finally:
        errors = []
        for index, path in pending:
            try:
                change(index, path, False)
            except (OSError, ValueError) as error:
                errors.append(str(error))
        require(not errors, 'Could not restore every temporary file: ' + ', '.join(errors))

    for name in blocked:
        path = live / name
        data = path.read_bytes()
        require(data == graph[name], 'Restored file bytes differ: ' + name)
        restored[name] = retain(directory / 'restored' / name, data)
        entries[name].update(restored=event(), restored_mode=None if windows else stat.S_IMODE(path.stat().st_mode))
    for name in recovered:
        children(name, live / name)


def collect(directory, case, launchers):
    directory.mkdir()
    graph = fixture_graph(case, os.name == 'nt')
    tools, variants, restored, observations = {}, {}, {}, {}
    intervals = observations['intervals'] = {}

    def execute(name, cwd, argv):
        start = event()
        command = capture(cwd, argv)
        intervals[name] = [start, event()]
        return command

    def children(name, entry):
        variants[name] = {side: execute(f'{name}/{side}', directory / name / side, [*launch, str(entry)])
                          for side, launch in launchers.items()}

    def tool(label, executable, args):
        command = tools[label] = execute('tool/' + label, directory / 'tools' / label,
                                         [system_tool(executable), *args])
        require_exit(command)
        return Path(command['stdout_log']).read_bytes()

    retained = {name: retain(directory / 'fixtures' / name, data) for name, data in graph.items()}
    try:
        with fixture(directory, graph, observations) as live:
            if case == ALIAS:
                collect_alias(live, observations, children, tool)
            else:
                collect_permission(directory, live, graph, observations, children, tool, restored)
    except (OSError, ValueError) as error:
        observations['error'] = str(error)
    log = directory / 'observations.json'
    write_json(log, observations)
    return {'fixtures': retained, 'observations': identity(log), 'commands': tools,
            'variants': variants, 'restored': restored}


def read_lane(originals, reference):
    return strict_json(originals.file(reference).read_bytes())


def run(args, output, supply, loader, report, lineage, originals):
    product = output / 'qaplet.com'
    shutil.copyfile(supply / CLI, product)
    if loader:
        product.chmod(product.stat().st_mode | 0o111)
    collector = output / Path(__file__).name
    shutil.copyfile(__file__, collector)
    report.update(evidence_directory=str(output), host_logs=host_logs(report['commands']),
                  consumer=checkout(), collector=identity(collector), product=identity(product),
                  oracle=stage_oracle(args, output / 'oracle', report['target'], report['host']),
                  environment={'profile': 'node-sanitized', 'cleared': list(NODE_ENVIRONMENT_VARIABLES)})
    lock = node_oracle.load(node_oracle.LOCK)
    launchers = {'product': [*loader, str(product), 'run', '--compat=node'],
                 'oracle': [report['oracle']['executable']['path'], *lock['flags']]}
    report['cases'] = {case: collect(output / case, case, launchers) for case in CASES}
    results = replay(originals, report, report['lineage'], lineage, report['target'],
                     acquisition=identity(args.oracle_receipt))
    report.update(status='pass' if all(row['status'] == 'pass' for row in results['ordinary'].values()) else 'fail',
                  replay=results)


def replay(originals, lane, handoff_ref, handoff, target, *, acquisition=None):
    from m3_native_matrix import (CASE_REPLAY_ERRORS, observed_leader_running_time, owned_directory,
                                  preflight_complete_capture, same_actual_leaf, validate_loader,
                                  verify_suite_capture_uniqueness)

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the original native module format OS lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane['lineage']), originals.file(handoff_ref)),
            'Module format OS lane refers to a different supply')
    producer, _ = checked_sdk(originals, handoff)
    check_ci_commit(producer, lane)
    consumer = lane['consumer']
    require(re.fullmatch('[0-9a-f]{40}', consumer['commit']) and consumer['working_tree_dirty'] is False,
            'Module format OS evidence requires a clean consumer checkout')
    staged = lane['oracle']['acquisition']
    require(acquisition and fingerprint(staged) == fingerprint(acquisition)
            and not originals.file(staged).samefile(originals.file(acquisition)),
            'Module format OS lane requires an independently selected signed Oracle acquisition')
    acquired = originals.read(acquisition)
    check_ci_commit(acquired, lane)
    if ci := lane['ci']:
        require(consumer['commit'] == ci['commit'] == handoff['source']
                and all(ci[key] == producer['ci'][key] == acquired['ci'][key] for key in ('run_id', 'workflow')),
                'Module format OS lane, Ubuntu supply and signed acquisition must come from the same workflow run')
    root = record_path(lane['evidence_directory'])
    verify_host(originals, lane, root, record_path(lane['workspace']), target)
    collector = lane['collector']
    selected_file(originals, collector, root / Path(__file__).name)
    require(fingerprint(collector) == fingerprint(identity(__file__)), 'Native module format OS collector changed')
    recipe = {row['path']: fingerprint(row) for row in producer['sdk_recipe']['files']}
    require(recipe[ORIGINAL] == fingerprint(identity(ROOT / ORIGINAL)), 'Original module format OS fixture changed')
    audited, = [row for row in producer['artifacts'] if row['name'] == 'qaplet']
    member, = [row for row in producer['package']['members'] if row['file'] == 'qaplet.com']
    image, = handoff['primary_artifacts']
    selected_file(originals, image, record_path(handoff['supplier']['path']).parent.parent / CLI)
    product = lane['product']
    selected_file(originals, product, root / 'qaplet.com')
    require(audited['audit']['status'] == 'pass' and
            fingerprint(product) == fingerprint(image) == fingerprint(audited) == fingerprint(member),
            'Module format OS CLI differs from the audited Ubuntu supply')
    loader = lane['loader']
    if target == 'win-x64':
        require(loader == {'status': 'not_applicable', 'route': 'Windows PE CreateProcess'}
                and 'loader_manifest' not in lane, 'Module format OS requires native Windows PE')
        launch = []
    else:
        validate_loader(originals, target, lane['host'], handoff, loader, lane.get('loader_manifest'))
        launch = [loader['path']]
    oracle_dir = root / 'oracle'
    local_oracle = owned_directory(originals, root, originals.path(str(root)), oracle_dir)
    probe = lane['oracle']['probe']
    preflight_capture(originals, probe, oracle_dir, local_oracle, 'profile', target)
    preflight_complete_capture(probe)
    require(probe['timeout_seconds'] == 30 and probe['max_output_bytes'] == 8 << 20
            and observed_leader_running_time(probe) <= probe['timeout_seconds']
            and probe['leader_observation']['exited_by_seconds'] > 0,
            'Signed Oracle profile ran outside its fixed native supervision')
    oracle = verify_oracle(originals, lane['oracle'], oracle_dir, target)
    launchers = {'product': [*launch, product['path'], 'run', '--compat=node'], 'oracle': oracle}
    expected_env = {'profile': 'node-sanitized', 'cleared': list(NODE_ENVIRONMENT_VARIABLES)}
    require(lane['environment'] == expected_env, 'Module format OS Node environment differs')
    require(lane['cases'].keys() == set(CASES), 'Both required module format OS cases need raw originals')
    commands = [command for row in lane['cases'].values()
                for command in (*row['commands'].values(),
                                *(side for variant in row['variants'].values() for side in variant.values()))]
    verify_suite_capture_uniqueness(originals, [probe, *commands])
    ordinary = {}
    files = set()
    for case in CASES:
        try:
            ordinary[case] = replay_case(originals, lane['cases'][case], root, case, target, launchers,
                                         files, interval(probe)[1])
        except CASE_REPLAY_ERRORS as error:
            ordinary[case] = {'status': 'fail', 'reason': str(error)}
    return {'ordinary': ordinary}


def verify_link(row, live, name, destination, windows, *, optional=False):
    path, target = str(live / name), str(live / destination)
    kind = row['kind']
    if kind == 'not_run':
        require(optional and windows and row == {'kind': kind, 'link': path, 'target': target,
                                                  'symlink_winerror': 1314},
                'Only Windows file symlink privilege error 1314 is optional')
        return
    require(kind == 'symlink' or (windows and not optional and kind == 'junction'),
            'Unexpected real module alias type')
    namespace = '\\\\?\\'
    expected = {'kind': kind, 'link': path, 'target': target, 'resolved': target,
                'is_symlink': kind == 'symlink', 'reparse_tag': LINK_KIND[kind] if windows else None,
                'symlink_winerror': 1314 if kind == 'junction' else None}
    raw_targets = {namespace + target, target} if windows and kind == 'symlink' else {
        namespace + target if windows else target}
    require({key: value for key, value in row.items() if key != 'raw_target'} == expected
            and row['is_symlink'] is expected['is_symlink'] and row['raw_target'] in raw_targets, 'Module alias did not resolve to the owned physical target')


def replay_case(originals, row, root, case, target, launchers, files, probe_finished):
    from m3_native_matrix import owned_directory

    windows = target == 'win-x64'
    here = root / case
    local_root = originals.path(str(root))
    owned_directory(originals, root, local_root, here)

    def read(ref, name, limit):
        expected = here / name
        actual = owned_directory(originals, root, local_root, expected.parent) / expected.name
        return read_leaf(originals, ref, expected, actual, files, limit)

    observed = strict_json(read(row['observations'], 'observations.json', 32768))
    require('error' not in observed, observed.get('error'))
    path_kind = PureWindowsPath if windows else PurePosixPath
    live = path_kind(observed['live'])
    require(live.is_absolute() and '..' not in live.parts and re.fullmatch(r'qaplet-format-[a-z0-9_]{8}', live.name)
            and (live.parent == path_kind(str(here)) if windows else str(live.parent) in ('/tmp', '/private/tmp')),
            'Module format OS fixture root differs')
    uid = observed['uid']
    require(uid is None if windows else type(uid) is int and uid > 0, 'Native DAC fixture requires non-root')
    graph = fixture_graph(case, windows)
    require(row['fixtures'].keys() == graph.keys(), 'Original module fixture inventory differs')
    for name, data in graph.items():
        require(read(row['fixtures'][name], 'fixtures/' + name, len(data)) == data,
                'Original module fixture bytes differ: ' + name)
    schedule = [observed['initialized']]
    pending = set(observed['intervals'])
    used_tools, used_variants = set(), set()
    stream_results = {}

    def command(label, raw, cwd, argv):
        start, end = observed['intervals'][label]
        pending.remove(label)
        schedule.extend((start, end))
        require(event_wall(start) <= interval(raw)[0] <= interval(raw)[1] <= event_wall(end),
                'Module format process ran outside its recorded fixture phase')
        elapsed = (end['monotonic_ns'] - start['monotonic_ns']) / 1_000_000_000
        require(0 < raw['leader_observation']['exited_by_seconds'] <= elapsed,
                'Native leader exit falls outside its monotonic capture window')
        require(read(raw['cwd_marker'], cwd + '/' + CWD_MARKER, len(CWD_BYTES)) == CWD_BYTES,
                'Owned module format command directory marker differs')
        return replay_command(originals, raw, root, here / cwd, target, argv, files)

    def tool(label, executable, args):
        item = row['commands'][label]
        program = windows_tool(item, executable)
        stdout, stderr = command('tool/' + label, item, 'tools/' + label, [program, *args])
        require(stdout and not stderr, 'Native Windows module fixture tool failed: ' + label)
        used_tools.add(label)
        return stdout

    def children(name, entry, *, silent=True):
        sides = row['variants'][name]
        require(sides.keys() == launchers.keys(), 'Missing actual module format side: ' + name)
        used_variants.add(name)
        for side, launch in launchers.items():
            label = name + '/' + side
            stdout, stderr = command(label, sides[side], label, [*launch, str(live / entry)])
            require(not stderr and (not stdout if silent else bool(stdout)),
                    'Original module format assertion or output failed: ' + label)
            if not silent:
                stream_results[label] = strict_json(stdout)

    if case == ALIAS:
        require(not row['restored'], 'Alias case has unexpected ACL originals')
        result = replay_alias(observed, live, windows, schedule, tool, children, stream_results)
    else:
        result = replay_permission(observed, live, windows, graph, row['restored'], read, schedule, tool, children,
                                   stream_results)
    require(row['commands'].keys() == used_tools and row['variants'].keys() == used_variants and not pending,
            'Unexpected or missing native module format observation')
    schedule.append(observed['retired'])
    times = [event_wall(item) for item in schedule]
    ticks = [item['monotonic_ns'] for item in schedule]
    require(probe_finished <= times[0] and all(a <= b for a, b in zip(times, times[1:]))
            and all(a < b for a, b in zip(ticks, ticks[1:])),
            'Native module initialization, capture, mutation or cleanup order differs')
    return {'status': 'pass', 'variants': sorted(used_variants), **result}


def event_wall(item):
    require(item.keys() == {'at', 'monotonic_ns'} and type(item['monotonic_ns']) is int
            and item['monotonic_ns'] > 0, 'Native module observation lacks a monotonic timestamp')
    timestamp = datetime.fromisoformat(item['at'])
    require(timestamp.utcoffset() is not None, 'Native module observation lacks a local time offset')
    return timestamp


def replay_alias(observed, live, windows, schedule, tool, children, records):
    links = observed['optional']
    require(links.keys() == LINKS.keys(), 'Missing original optional file alias observations')
    for name, destination in LINKS.items():
        verify_link(links[name], live, name, destination, windows, optional=True)

    def directory_alias(key, label, destination):
        row = observed[key]
        verify_link(row, live, 'linked', destination, windows)
        if row['kind'] == 'junction':
            tool(label, 'cmd.exe', ['/d', '/c', 'mklink', '/J', str(live / 'linked'), str(live / destination)])

    directory_alias('initial', 'initial-junction', 'real')
    schedule.append(observed['aliased'])
    for name, entry in alias_variants(links).items():
        if name == 'alias-missing':
            schedule.append(observed['missing'])
        elif name == 'alias-changed':
            directory_alias('replacement', 'replacement-junction', 'moved')
            schedule.append(observed['changed'])
        children(name, entry, silent=name not in ('alias-initial', 'alias-missing', 'alias-changed'))
    for label, data in records.items():
        variant, _side = label.split('/')
        if variant == 'alias-missing':
            expected = {'error': True, 'name': 'Error', 'code': 'ERR_MODULE_NOT_FOUND',
                        'url': (live / 'linked/target.mjs').as_uri(),
                        'errno': None, 'syscall': None, 'path': None, 'dest': None}
        else:
            moved = variant == 'alias-changed'
            expected = {'filename': (live / ('moved' if moved else 'real') / 'target.mjs').as_posix(),
                        'ordinal': 1, 'moved': moved}
        require(data == expected and all(type(data[key]) is type(value) for key, value in expected.items()),
                'Structured canonical module or missing path fields differ: ' + label)
    return {'directory_aliases': [observed[name]['kind'] for name in ('initial', 'replacement')],
            'optional_file_symlinks': {name: 'not_run_winerror_1314' if record['kind'] == 'not_run' else 'pass'
                                       for name, record in links.items()}}


def replay_permission(observed, live, windows, graph, restored, read, schedule, tool, children, records):
    blocked, denied, recovered = permission_variants(windows)
    entries = observed['permissions']
    require(entries.keys() == restored.keys() == set(blocked), 'Missing native denial or restored file observations')
    sid = sid_from_stdout(tool('whoami', 'whoami.exe', ['/user', '/fo', 'csv', '/nh'])) if windows else None
    for index, name in enumerate(blocked):
        entry = entries[name]
        require(type(entry['errno']) is int and entry['errno'] == errno.EACCES and
                entry['winerror'] in ((None, 5) if windows else (None,)) and
                entry['mode'] == (None if windows else 0) and
                entry['restored_mode'] == (None if windows else 0o600),
                'Native denied read errno or restored mode differs: ' + name)
        if windows:
            tool(f'deny-{index}', 'icacls.exe', acl_args(live / name, sid, True))
        schedule.append(entry['denied'])
    for name in denied:
        children(name, name, silent=not name.startswith('permission-fields.'))
    config_error = {'error': True, 'name': 'Error', 'code': 'ERR_INVALID_PACKAGE_CONFIG'}

    def source_error(name):
        return {'error': True, 'name': 'Error', 'code': 'EPERM' if windows else 'EACCES',
                'errno': -4048 if windows else -13, 'syscall': 'open', 'path': (live / name).as_posix()}

    for label, data in records.items():
        expected = ([source_error('blocked.cjs')] if label.startswith('permission-fields.cjs/')
                    else [source_error('blocked.mjs'), config_error])
        require(data == expected and all(row['error'] is True for row in data),
                'Typed native source or package denial fields differ: ' + label)
    for index, name in enumerate(blocked):
        if windows:
            tool(f'restore-{index}', 'icacls.exe', acl_args(live / name, sid, False))
    for name in blocked:
        schedule.append(entries[name]['restored'])
        require(read(restored[name], 'restored/' + name, len(graph[name])) == graph[name],
                'Restored native module source or metadata differs: ' + name)
    for name in recovered:
        children(name, name)
    return {'denied_files': list(blocked), 'permission_scope': 'own-file ACL' if windows else 'unprivileged POSIX DAC'}
