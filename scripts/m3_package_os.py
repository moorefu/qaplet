# SPDX-License-Identifier: MIT
"""Run #13's original OS fixture bytes with independent alias and permission observations."""
import ast
import csv
from datetime import datetime
import errno
import io
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import stat
import tempfile
from threading import Event, Thread

from core_gate import interval
from foundation import now
from m3_checkpoint_c import ROOT, require
from node_buffer_acceptance import node_environment
from node_oracle import supervised
from workflow_support import identity, write_json


CASE = '13-os-packages'
ORIGINAL = 'scripts/node_package_os_acceptance.py'
REGULAR = ('alias.cjs', 'alias.mjs', 'broken.cjs', 'broken.mjs')
FILE_ALIAS = 'file-alias-driver.mjs'
PERMISSIONS = ('permission.cjs', 'permission.mjs')
CONFIG = 'node_modules/denied/package.json'
READY = 'permission-ready'
RECOVERED = 'restored-package.json'
CWD_MARKER = 'cwd.marker'
CWD_BYTES = b'Owned native package command directory\n'
LINKS = {
    'node_modules/alias': 'real',
    'node_modules/broken': 'absent-target',
    'file-alias.mjs': 'real/esm.mjs',
}
LINK_KIND = {'symlink': 0xA000000C, 'junction': 0xA0000003}


def fixed_graph():
    # The original helper is separately matched to the SDK recipe. Its literal
    # fixture graph is data, so it can be reused without executing the helper.
    tree = ast.parse((ROOT / ORIGINAL).read_bytes())
    main, = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'main']
    graph, = [node.value for node in main.body if isinstance(node, ast.Assign)
              and any(isinstance(lhs, ast.Name) and lhs.id == 'sources' for lhs in node.targets)]
    return {name: content.encode('utf-8') for name, content in ast.literal_eval(graph).items()}


def observe_link(path, target, kind, error=None):
    info = path.lstat()
    try:
        resolved = str(path.resolve(strict=True))
    except FileNotFoundError:
        resolved = None
    expected = None if target.name == 'absent-target' else str(target)
    require(resolved == expected, 'Actual package alias did not resolve to the expected target')
    return {'kind': kind, 'link': str(path), 'target': str(target), 'resolved': resolved,
            'raw_target': os.readlink(path), 'is_symlink': stat.S_ISLNK(info.st_mode),
            'reparse_tag': getattr(info, 'st_reparse_tag', None), 'symlink_winerror': error}


def system_tool(tool):
    return str(Path(os.environ['SystemRoot']) / 'System32' / tool)


def capture(directory, argv):
    from m3_package_cache_files import LIMIT, TIMEOUT

    directory.mkdir(parents=True)
    # Artifact transport omits empty working directories.
    marker = directory / CWD_MARKER
    marker.write_bytes(CWD_BYTES)
    return {**supervised(argv, directory, TIMEOUT, node_environment(), LIMIT, 'regular-files'),
            'cwd_marker': identity(marker)}


def require_exit(command):
    require(command['exit_code'] == 0 and command['supervisor_reason'] is None,
            'OS fixture command failed: ' + str(command['argv']))


def create_link(path, target, directory, commands):
    try:
        os.symlink(target, path, target_is_directory=path.name != 'file-alias.mjs')
    except OSError as error:
        if os.name != 'nt' or getattr(error, 'winerror', None) != 1314:
            raise
        if path.name == 'file-alias.mjs':
            require(not os.path.lexists(path), 'Optional Windows file alias unexpectedly exists')
            return {'kind': 'not_run', 'link': str(path), 'target': str(target),
                    'symlink_winerror': error.winerror}
        label = path.name + '-junction'
        command = capture(directory / label, [system_tool('cmd.exe'), '/d', '/c', 'mklink', '/J',
                                                str(path), str(target)])
        commands[label] = command
        require_exit(command)
        return observe_link(path, target, 'junction', error.winerror)
    return observe_link(path, target, 'symlink')


def sid_from_stdout(data):
    _, sid = next(csv.reader(io.StringIO(data.decode('utf-8', errors='replace'))))
    require(re.fullmatch(r'S-1-(?:[0-9]+-)+[0-9]+', sid), 'Expected an actual Windows user SID')
    return sid


def acl_args(path, sid, deny):
    return [str(path), *(['/deny', '*' + sid + ':(RD)'] if deny else ['/remove:d', '*' + sid])]


def permission_case(directory, live, variant, side, launcher, graph, sid, commands):
    from m3_package_cache_files import await_ready

    label = variant + '-' + side
    denied = live / CONFIG
    marker = live / READY
    if marker.exists():
        require(marker.resolve(strict=True) == marker and marker.is_relative_to(live),
                'Unexpected permission marker path')
        marker.unlink()

    def permission(deny, operation):
        if sid is None:
            denied.chmod(0 if deny else 0o600)
        else:
            item = label + '-' + operation
            record = capture(directory / 'tools' / item, [system_tool('icacls.exe'), *acl_args(denied, sid, deny)])
            commands[item] = record
            require_exit(record)

    stop, errors = Event(), []
    observed = {}
    permission(True, 'deny')
    try:
        try:
            denied.read_bytes()
        except PermissionError as denial:
            observed.update(denied_at=now(), errno=denial.errno, winerror=getattr(denial, 'winerror', None),
                            mode=None if sid else stat.S_IMODE(denied.stat().st_mode))
        else:
            raise ValueError('Package metadata must deny an actual OS read')

        def restore():
            try:
                await_ready(marker, stop)
                observed['ready_at'] = now()
                permission(False, 'restore')
                observed['restored_at'] = now()
                restored = denied.read_bytes()
                require(restored == graph[CONFIG], 'Restored metadata bytes differ')
                (directory / variant / side / RECOVERED).write_bytes(restored)
                observed['restored_mode'] = None if sid else stat.S_IMODE(denied.stat().st_mode)
            except (OSError, ValueError) as error:
                errors.append(str(error))

        thread = Thread(target=restore)
        thread.start()
        try:
            cmd = capture(directory / variant / side, [*launcher, str(live / variant)])
        finally:
            stop.set()
            thread.join()
        if marker.is_file():
            shutil.copyfile(marker, directory / variant / side / READY)
    finally:
        permission(False, 'final-restore')
    require(denied.read_bytes() == graph[CONFIG], 'Metadata read permission was not restored')
    return cmd, {'observed': observed, 'errors': errors}


def collect(directory, launchers):
    graph = fixed_graph()
    directory.mkdir()
    (directory / 'tools').mkdir()
    retained = {}
    for name, contents in graph.items():
        path = directory / 'fixtures' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents)
        retained[name] = identity(path)
    windows = os.name == 'nt'
    temp_root = directory.resolve() if windows else Path('/tmp').resolve(strict=True)
    live = Path(tempfile.mkdtemp(dir=temp_root, prefix='qaplet-package-os-')).resolve(strict=True)
    require(live.parent == temp_root, 'OS fixture was not created in its owned temporary directory')
    links, commands, rows = {}, {}, {}
    evidence = {'live': str(live), 'links': links, 'uid': None if windows else os.geteuid(), 'permissions': {}}
    try:
        for name, data in graph.items():
            path = live / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        for name, destination in LINKS.items():
            links[name] = create_link(live / name, live / destination, directory / 'tools', commands)
        variants = [*REGULAR]
        if links['file-alias.mjs']['kind'] != 'not_run':
            variants.append(FILE_ALIAS)
        for variant in variants:
            rows[variant] = {side: capture(directory / variant / side, [*launch, str(live / variant)])
                             for side, launch in launchers.items()}
        sid = None
        if windows:
            commands['whoami'] = capture(directory / 'tools/whoami', [system_tool('whoami.exe'), '/user', '/fo',
                                                                       'csv', '/nh'])
            require_exit(commands['whoami'])
            sid = sid_from_stdout(Path(commands['whoami']['stdout_log']).read_bytes())
        if not windows and evidence['uid'] == 0:
            raise ValueError('Actual DAC read denial requires a non-root execution user')
        for variant in PERMISSIONS:
            rows[variant] = {}
            for side, launch in launchers.items():
                cmd, result = permission_case(directory, live, variant, side, launch, graph, sid, commands)
                rows[variant][side] = cmd
                evidence['permissions'][variant + '-' + side] = result
    except (OSError, ValueError) as error:
        evidence['error'] = str(error)
    finally:
        require(live.resolve(strict=True) == live and live.parent == temp_root,
                'Temporary package OS fixture escaped its owned root')
        shutil.rmtree(live)
        evidence['retired'] = not os.path.lexists(live)
    original = directory / 'observations.json'
    write_json(original, evidence)
    markers = {variant + '-' + side: identity(directory / variant / side / READY)
               for variant in PERMISSIONS for side in launchers
               if (directory / variant / side / READY).is_file()}
    restored = {variant + '-' + side: identity(directory / variant / side / RECOVERED)
                for variant in PERMISSIONS for side in launchers
                if (directory / variant / side / RECOVERED).is_file()}
    return {'fixtures': retained, 'observations': identity(original), 'commands': commands,
            'cases': rows, 'markers': markers, 'restored': restored}


def verify_links(links, live, windows):
    require(links.keys() == LINKS.keys(), 'Actual package alias inventory differs')
    for name, dest in LINKS.items():
        link, target = str(live / name), str(live / dest)
        record = links[name]
        kind = record['kind']
        if kind == 'not_run':
            require(windows and name == 'file-alias.mjs' and record == {
                'kind': kind, 'link': link, 'target': target, 'symlink_winerror': 1314,
            }, 'Optional Windows file symlink requires actual privilege error 1314')
            continue
        require(kind == 'symlink' or (kind == 'junction' and windows and name != 'file-alias.mjs'),
                'Wrong actual alias type for ' + name)
        namespace = '\\\\?\\' if windows else ''
        require(record == {'kind': kind, 'link': link, 'target': target,
                           'resolved': None if name == 'node_modules/broken' else target,
                           'raw_target': namespace + target, 'is_symlink': kind == 'symlink',
                           'reparse_tag': LINK_KIND[kind] if windows else None,
                           'symlink_winerror': 1314 if kind == 'junction' else None},
                'Actual alias observation differs: ' + name)
    return links['file-alias.mjs']['kind'] != 'not_run'


def windows_tool(command, tool):
    path = PureWindowsPath(command['argv'][0])
    require(path.is_absolute() and path.name == tool and path.parent.name == 'System32',
            'Expected the native Windows fixture setup tool: ' + tool)
    return str(path)


def replay(originals, row, root, target, launchers, files):
    from m3_native_matrix import owned_directory
    from m3_package_cache_files import read_leaf, replay_command, strict_json

    windows = target == 'win-x64'
    here = root / CASE
    local_root = originals.path(str(root))
    local = owned_directory(originals, root, local_root, here)
    evidence = strict_json(read_leaf(originals, row['observations'], here / 'observations.json',
                                     local / 'observations.json', files, 16384))
    require('error' not in evidence, evidence.get('error'))
    require(evidence['retired'] is True, 'Temporary OS package fixtures were not retired')
    live_path = PureWindowsPath if windows else PurePosixPath
    live = live_path(evidence['live'])
    require(live.is_absolute() and '..' not in live.parts and live.name.startswith('qaplet-package-os-') and
            (str(live.parent) == str(live_path(here.as_posix())) if windows
             else str(live.parent) in ('/tmp', '/private/tmp')),
            'OS package fixture root differs')
    require(evidence['uid'] is None if windows else type(evidence['uid']) is int and evidence['uid'] > 0,
            'Actual OS permission checks require a native Windows or unprivileged POSIX user')
    graph = fixed_graph()
    require(row['fixtures'].keys() == graph.keys(), 'Retained original OS fixture inventory differs')
    for name, expected in graph.items():
        require(read_leaf(originals, row['fixtures'][name], here / 'fixtures' / name, local / 'fixtures' / name,
                          files, len(expected)) == expected, 'Original OS fixture changed: ' + name)
    file_supported = verify_links(evidence['links'], live, windows)
    variants = [*REGULAR, *([FILE_ALIAS] if file_supported else []), *PERMISSIONS]
    require(row['cases'].keys() == set(variants), 'Missing actual OS package variants')
    labels = {variant + '-' + side for variant in PERMISSIONS for side in launchers}
    require(row['markers'].keys() == labels == evidence['permissions'].keys() == row['restored'].keys(),
            'Missing actual permission recovery markers')
    tools = row['commands']
    used = set()

    def tool(label, filename, args):
        command = tools[label]
        exe = windows_tool(command, filename)
        stdout, stderr = replay_child(command, here / 'tools' / label, [exe, *args])
        require(stdout and not stderr, 'Missing native Windows tool result: ' + label)
        used.add(label)
        return stdout

    def replay_child(command, cwd, argv):
        actual = owned_directory(originals, root, local_root, cwd)
        require(read_leaf(originals, command['cwd_marker'], cwd / CWD_MARKER, actual / CWD_MARKER, files,
                          len(CWD_BYTES)) == CWD_BYTES, 'Owned native package command directory marker differs')
        return replay_command(originals, command, root, cwd, target, argv, files)

    sid = sid_from_stdout(tool('whoami', 'whoami.exe', ['/user', '/fo', 'csv', '/nh'])) if windows else None
    for name, dest in LINKS.items():
        if evidence['links'][name]['kind'] == 'junction':
            tool(Path(name).name + '-junction', 'cmd.exe',
                 ['/d', '/c', 'mklink', '/J', str(live / name), str(live / dest)])
    for variant in variants:
        sides = row['cases'][variant]
        require(sides.keys() == launchers.keys(), 'Missing native OS package product or Node result')
        for side, launcher in launchers.items():
            command = sides[side]
            stdout, stderr = replay_child(command, here / variant / side, [*launcher, str(live / variant)])
            require(stdout == stderr == b'', 'Original OS package assertion failed: ' + variant + ' ' + side)
            if variant not in PERMISSIONS:
                continue
            label = variant + '-' + side
            recovery = evidence['permissions'][label]
            observed = recovery['observed']
            require(recovery['errors'] == [] and observed['errno'] == errno.EACCES and
                    observed['winerror'] in ((None, 5) if windows else (None,)) and
                    (observed['mode'], observed['restored_mode']) == ((None, None) if windows else (0, 0o600)),
                    'Actual permission error or restored mode differs: ' + label)
            start, finish = interval(command)
            denied, ready, restored = (datetime.fromisoformat(observed[field])
                                       for field in ('denied_at', 'ready_at', 'restored_at'))
            # The successful child asserts the read recovered in its own process.
            # The observer can record the restored bytes after that leader exits.
            require(denied <= start <= ready <= min(restored, finish),
                    'Metadata read denial and restoration must straddle the same live CLI entry')
            require(read_leaf(originals, row['markers'][label], here / variant / side / READY,
                              local / variant / side / READY, files, 5) == b'ready',
                    'Same-process permission recovery marker differs')
            require(read_leaf(originals, row['restored'][label], here / variant / side / RECOVERED,
                              local / variant / side / RECOVERED, files, len(graph[CONFIG])) == graph[CONFIG],
                    'Restored metadata bytes differ')
            if windows:
                for name, deny in [('deny', True), ('restore', False), ('final-restore', False)]:
                    tool(label + '-' + name, 'icacls.exe', acl_args(live / CONFIG, sid, deny))
                deny_interval, recovery_interval, final_interval = (
                    interval(tools[label + '-' + name]) for name in ('deny', 'restore', 'final-restore'))
                require(deny_interval[1] <= denied and ready <= recovery_interval[0] <= finish
                        and recovery_interval[1] <= restored
                        and finish <= final_interval[0], 'ACL mutation tool did not run in the recorded phase')
    require(tools.keys() == used, 'Unexpected native Windows fixture commands')
    return {'status': 'pass', 'variants': variants,
            'optional_file_symlink': 'pass' if file_supported else 'not_run_winerror_1314',
            'directory_aliases': [evidence['links'][name]['kind'] for name in ('node_modules/alias',
                                                                              'node_modules/broken')]}
