# SPDX-License-Identifier: MIT
"""Run and replay the CommonJS metadata contract at an owned native root."""
import errno
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import stat
from contextlib import contextmanager
from datetime import timedelta, timezone

from core_gate import interval
from m3_checkpoint_c import (ROOT, checked_sdk, fingerprint, host_logs, record_path, require,
                             selected_file, verify_host, verify_receipt_lineage)
from m3_module_format_os import physical_directory, physical_file
from m3_package_cache_files import CLI, LIMIT, TIMEOUT, checkout, read_leaf, replay_command, strict_json
from m3_package_os import system_tool, windows_tool
from m3_signals_cli import (map_signed_originals, preflight_oracle_profile, stage_oracle, verify_oracle,
                            verify_staged_oracle_host)
from node_buffer_acceptance import NODE_ENVIRONMENT_VARIABLES, node_environment
import node_oracle
from startup import check_ci_commit
from workflow_support import identity, write_json


SCOPE = 'cjs-root-metadata'
CASE = '11-root-metadata'
COLLECTOR = Path('scripts/m3_cjs_root_metadata.py')
# The frozen R52 producer reached the Darwin probe before recording cache ownership was introduced.
R52_COLLECTOR_SHA256 = '94c109e0b5fbff4782e3688e4b38b18db5b582817cdecab7a97ff5694e6fff9e'
FIXTURE = 'tests/fixtures/modules/cjs-root.cjs'
CHILD = 'tests/fixtures/modules/cjs-root-child.cjs'
WINDOWS = 'tests/fixtures/modules/cjs-root-windows.cjs'
ENTRY = 'entry.cjs'
COMPANION = 'cjs-root-child.cjs'
SIDES = ('product', 'oracle')
CHROOT = '/usr/sbin/chroot'
USER_NAMESPACE = ['/usr/bin/unshare', '--user', '--map-root-user', '--mount', '--']
LINUX_LDD = '/usr/bin/ldd'
DYLD = '/usr/lib/dyld'
CACHE_DIRECTORY = '/System/Library/dyld'
CRYPTEX_PREFIXES = ('/System/Volumes/Preboot/Cryptexes/OS', '/private/preboot/Cryptexes/OS',
                    '/System/Cryptexes/OS')
DARWIN_CACHE_DIRECTORIES = (CACHE_DIRECTORY, *(prefix + CACHE_DIRECTORY for prefix in CRYPTEX_PREFIXES))
DARWIN_DYLD_SOURCES = (DYLD, *(prefix + DYLD for prefix in CRYPTEX_PREFIXES))
DARWIN_CACHE_LIMIT = 6 << 30
DARWIN_CUSTODY_LIMIT = 64 << 20
DARWIN_INPUTS = 'system-runtime'
DARWIN_HASH = 'system-runtime-source-hashes'
# Frozen collectors a9d31da9 through b02733b3 used 120 seconds for both phases.
# Replay selects the original policy from Git, never from the command's claim.
DARWIN_FIXED_HASH_COLLECTORS = frozenset({
    '885f4f8951f7721ddd5eca437122cf8f0b98e86ea8c8def582053afb5b6e2130',
    'abd640fc7f6b6c3d61cf22adc30712a6597f8515226751a4aadf282107bdc24f',
    '046fd3587f8c08cbe316e7438d374475e1baec7b8c8c9a82c85a157612d0f9ef',
    '54912ff536b8c548d41462e135bce6c3352404e1ff238fd755a5d93ea402e08c',
    'cefa94fd950d686f0de6d2d5fae17761272af5ed44dd9e57dc7732a2a9435642',
    '63f9ce194a55a6c5ff0a9fc0661364b63f07058d2410f11adae9733aa95e3c90',
})
DARWIN_NATIVE_HASHES = {phase: 'system-runtime-native-' + phase for phase in ('before', 'after')}
DARWIN_OWNER = 'system-cache-ownership'
DARWIN_SIGNATURE = 'root-node-signature'
DARWIN_WARMUP = 'root-node-host-warmup'
DARWIN_RETRY = 'root-probe-retry'
DARWIN_WARM_CONTROLS = (DARWIN_SIGNATURE, DARWIN_WARMUP, DARWIN_RETRY)
DARWIN_DIAGNOSTIC_CONTROLS = ('root-node-version', 'host-node-version', 'root-probe-system-log')
DARWIN_EXTRA_ROOT_CONTROLS = (DARWIN_HASH, DARWIN_OWNER, *DARWIN_NATIVE_HASHES.values(),
                              *DARWIN_WARM_CONTROLS, *DARWIN_DIAGNOSTIC_CONTROLS)
DARWIN_SIGKILL = 9  # Darwin receipts are also replayed on hosts without SIGKILL.
DARWIN_NODE_STAT = ('device', 'inode', 'mtime_ns', 'ctime_ns')
SHASUM = '/usr/bin/shasum'
ENVIRONMENT = {'cleared': list(NODE_ENVIRONMENT_VARIABLES), 'cleared_prefixes': ['LD_', 'DYLD_'],
               'overrides': {'LC_ALL': 'C', 'LANG': 'C'}}
CONTROL_MARKER = 'control-cwd.txt'
PROBE = ("JSON.stringify({cwd:process.cwd(),uid:process.geteuid(),"
         "paths:['/entry.cjs','/cjs-root-child.cjs'].map(p=>require('node:fs').realpathSync(p))})")


def capture(directory, argv, *, cwd=None, timeout=TIMEOUT):
    marker = None
    if cwd is None:
        directory.mkdir()
        marker = directory / CONTROL_MARKER
        marker.write_bytes(str(directory).encode('utf-8'))
    env = {key: value for key, value in node_environment().items()
           if not key.startswith(tuple(ENVIRONMENT['cleared_prefixes']))}
    if argv[0] == SHASUM:
        env = {'PATH': '/usr/bin:/bin'}
    env.update(ENVIRONMENT['overrides'])
    command = node_oracle.supervised(argv, directory, timeout, env, LIMIT, 'regular-files', cwd=cwd)
    if marker is not None:
        command['control_cwd'] = identity(marker)
    return command


def check_control_cwd(originals, command, root, cwd, target, files):
    from m3_native_matrix import owned_directory

    local = owned_directory(originals, root, originals.path(str(root)), cwd)
    expected = native_name(cwd, target).encode('utf-8')
    actual = read_leaf(originals, command['control_cwd'], cwd / CONTROL_MARKER,
                       local / CONTROL_MARKER, files, len(expected))
    require(actual == expected, 'Retained control working directory differs')


def replay_control(originals, command, root, cwd, target, argv, files, *, require_zero=True):
    check_control_cwd(originals, command, root, cwd, target, files)
    return replay_command(originals, command, root, cwd, target, argv, files, require_zero=require_zero)


def read_capture(command):
    require(command['exit_code'] == 0 and command['timed_out'] is False,
            f"Root command failed: {command['argv']!r}. See {command['stderr_log']}")
    return capture_streams(command)


def capture_streams(command):
    return tuple(Path(command[stream + '_log']).read_bytes() for stream in ('stdout', 'stderr'))


def native_name(path, target):
    return str(PureWindowsPath(str(path))) if target == 'win-x64' else str(path)


def fixtures(target):
    return {ENTRY: WINDOWS if target == 'win-x64' else FIXTURE, COMPANION: CHILD}


def root_payload(side, target, product, loader, oracle):
    files = {name: ROOT / source for name, source in fixtures(target).items()}
    if side == 'product':
        files['qaplet.com'] = product
        if loader:
            files['ape'] = Path(loader[0])
    else:
        files['node.exe' if target == 'win-x64' else 'node'] = oracle
    return files


def publish_payload(root, inputs):
    root.mkdir()
    physical_directory(root, root.parent)
    output = {}
    for name, source in inputs.items():
        path = root / name
        shutil.copyfile(source, path)
        if name in ('ape', 'node', 'qaplet.com') and os.name != 'nt':
            path.chmod(0o755)
        physical_file(path, root)
        output[name] = identity(path)
    return output


def root_command(side, target, root, flags, *, drive=None, privilege=None):
    if target == 'win-x64':
        launcher = [native_name(root / ('qaplet.com' if side == 'product' else 'node.exe'), target)]
        entry = drive + '\\' + ENTRY
    else:
        launcher = [*chroot_prefix(target, privilege), str(root)]
        launcher.extend(['/ape', '/qaplet.com'] if side == 'product' else ['/node'])
        entry = '/' + ENTRY
    return [*launcher, *(['run', '--compat=node'] if side == 'product' else flags), entry]


def chroot_prefix(target, privilege):
    mode = privilege['mode']
    if target.startswith('linux-') and mode == 'user-namespace':
        require(privilege == {'mode': mode, 'uid': 0}, 'Unexpected Linux mapped root identity')
        return [*USER_NAMESPACE, CHROOT]
    uid, gid = privilege['uid'], privilege['gid']
    require(type(uid) is int and type(gid) is int and uid > 0 and gid >= 0 and mode == 'sudo-drop',
            'Only a noninteractive chroot with privilege drop is permitted')
    args = ([f'--userspec={uid}:{gid}', '--groups='] if target.startswith('linux-')
            else ['-u', str(uid), '-g', str(gid), '-G', str(gid)])
    return ['/usr/bin/sudo', '-n', '--', CHROOT, *args]


def select_privilege(target, directory, row):
    if target.startswith('linux-'):
        command = row['namespace'] = capture(directory / 'namespace', [*USER_NAMESPACE, '/usr/bin/true'])
        if command['exit_code'] == 0:
            return {'mode': 'user-namespace', 'uid': 0}
    return {'mode': 'sudo-drop', 'uid': os.getuid(), 'gid': os.getgid()}


def linux_runtime(data):
    result = set()
    for line in data.decode('ascii').splitlines():
        if re.fullmatch(r'\s*linux-(?:vdso|gate)\.so\.1 \((?:0x)?[0-9a-f]+\)\s*', line):
            continue
        match = re.fullmatch(r'\s*(?:[\w.+-]+ => )?(/lib(?:32|64|x32)?/[\w./+-]+)'
                             r' \((?:0x)?[0-9a-f]+\)\s*', line)
        require(match is not None, 'Unexpected host ldd dependency: ' + line)
        path = match[1]
        require('..' not in PurePosixPath(path).parts and path not in result,
                'Invalid or duplicated host runtime member: ' + path)
        result.add(path)
    require(0 < len(result) <= 32 and any('/ld-linux' in path for path in result)
            and any(path.endswith('/libc.so.6') for path in result), 'Incomplete ELF runtime dependencies')
    return sorted(result)


def provision_linux(directory, root, node, row):
    command = capture_posix_root(directory / 'dependencies', [LINUX_LDD, str(node)], row, 'dependencies', row)
    data, errors = read_capture(command)
    require(command['supervisor_reason'] is None and not errors, 'Host ldd supervision or stderr differs')
    runtime = {}
    for name in linux_runtime(data):
        source = Path(name)
        target = root / name.lstrip('/')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        target.chmod(0o755)
        physical_file(target, root)
        original, copied = identity(source.resolve(strict=True)), identity(target)
        require(fingerprint(original) == fingerprint(copied), 'ELF host runtime copy changed')
        runtime[name] = {'source': original, 'before': copied}
    row['runtime'] = runtime


def darwin_cache_name(name, target):
    arch = r'(?:x86_64h|x86_64)' if target == 'darwin-x64' else 'arm64e'
    return re.fullmatch(r'dyld_shared_cache_' + arch + r'(?:\.[A-Za-z0-9_-]+)*', name) and not name.endswith('.symbols')


def darwin_cache(target):
    for name in DARWIN_CACHE_DIRECTORIES:
        directory = Path(name)
        if directory.is_dir():
            canonical = directory.resolve(strict=True)
            if str(canonical) not in DARWIN_CACHE_DIRECTORIES:
                continue
            members = sorted(p for p in canonical.iterdir()
                             if darwin_cache_name(p.name, target) and p.is_file())
            if any('.' not in p.name for p in members):
                return canonical, members
    raise ValueError('Native Darwin shared-cache files are unavailable for the owned-root preflight')


def darwin_custody_names(runtime):
    names = []
    remaining = DARWIN_CUSTODY_LIMIT
    for name in sorted(runtime, key=lambda name: (name != DYLD, name)):
        size = fingerprint(runtime[name]['source'])['size_bytes']
        if size <= remaining:
            names.append(name)
            remaining -= size
    return names


def darwin_hash_argv(runtime, names):
    return [SHASUM, '-a', '256', *(runtime[name]['source']['path'] for name in names)]


def retain_darwin_inputs(directory, runtime, row, controls):
    retained = row['retained_runtime'] = {}
    names = darwin_custody_names(runtime)
    if names:
        for name in names:
            ref = runtime[name]['source']
            path = directory / DARWIN_INPUTS / name.lstrip('/')
            path.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ref['path'], path)
            physical_file(path, directory)
            retained[name] = identity(path)
            require(fingerprint(retained[name]) == fingerprint(ref), 'Darwin retained system input changed: ' + name)
        capture_posix_root(directory / DARWIN_HASH, darwin_hash_argv(runtime, names), controls, DARWIN_HASH, row)


def darwin_owner_argv(root, names):
    return ['/usr/bin/sudo', '-n', '--', '/usr/sbin/chown', '-h', '0',
            *(str(root / name.lstrip('/')) for name in sorted(names))]


def darwin_cache_copy(root, name):
    path = root / name.lstrip('/')
    info = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode) and info.st_nlink == len(SIDES),
            'Darwin shared-cache destination is not an owned regular file')
    return {'uid': info.st_uid, 'flags': info.st_flags, 'device': info.st_dev, 'inode': info.st_ino}


def set_darwin_cache_ownership(directory, roots, names, row, controls):
    # Ordinary XNU shared-cache mappings require UID 0. SIP protection is
    # checked separately by the kernel. Only the copies' owner changes here.
    members = row['cache_ownership'] = {}
    runner = row['privilege']['uid']
    require(runner > 0, 'Darwin cache setup must be supervised by an unprivileged runner')
    for name in names:
        copies = {side: darwin_cache_copy(root, name) for side, root in roots.items()}
        require(copies['oracle'] == copies['product'] and copies['product']['uid'] == runner,
                'Darwin cache copies must be linked within the two owned roots')
        members[name] = {'before': copies['product']}
    argv = darwin_owner_argv(roots['product'], names)
    command = capture_posix_root(directory / DARWIN_OWNER, argv, controls, DARWIN_OWNER, row)
    output, errors = read_capture(command)
    require(not output and not errors and command['supervisor_reason'] is None
            and command['supervisor_cleanup']['complete'] is True,
            'Darwin cache ownership setup did not complete silently')
    for name, member in members.items():
        copies = {side: darwin_cache_copy(root, name) for side, root in roots.items()}
        member['after'] = copies['product']
        require(copies['oracle'] == copies['product'] == {**member['before'], 'uid': 0},
                'Darwin shared-cache copy owner must be UID 0')


def darwin_native_hash_input(runtime, names, phase):
    refs = []
    for name in sorted(names):
        member = runtime[name]
        if phase == 'before':
            refs.append(member['source'])
        refs.append(member[phase]['product'])
    argv = [SHASUM, '-a', '256', *(ref['path'] for ref in refs)]
    output = ''.join(f"{ref['sha256']}  {ref['path']}\n" for ref in refs).encode('utf-8')
    return argv, output


def darwin_native_copies(roots, names):
    return {name: {side: darwin_cache_copy(root, name) for side, root in roots.items()} for name in names}


def darwin_native_timeout(target, phase, *, collector_sha256=None):
    # Intel preflight reads both the host cache and its staged copy (~10 GB).
    # The final check reads only the staged copy.
    if target == 'darwin-x64' and phase == 'before' and collector_sha256 not in DARWIN_FIXED_HASH_COLLECTORS:
        return 240
    return 120


def collect_darwin_native_hashes(directory, roots, detail, controls, target, phase, names):
    copies = darwin_native_copies(roots, names)
    require(all(members['product'] == members['oracle'] for members in copies.values()),
            'Darwin native bootstrap copies must be linked within the two owned roots')
    observations = detail.get('native_runtime_copies', {})
    if phase == 'after':
        require(copies == observations['before'], 'Darwin native bootstrap copy identity changed during execution')
    argv, expected = darwin_native_hash_input(detail['runtime'], names, phase)
    name = DARWIN_NATIVE_HASHES[phase]
    detail.setdefault('native_runtime_copies', {})[phase] = copies
    command = capture_posix_root(directory / name, argv, controls, name, detail,
                                 timeout=darwin_native_timeout(target, phase))
    require(clean_capture(command) and read_capture(command) == (expected, b''),
            'Darwin native bootstrap hashes differ: ' + phase)
    require(darwin_native_copies(roots, names) == copies, 'Darwin native bootstrap copies changed while hashing')


@contextmanager
def darwin_runtime(directory, roots, target, row, controls):
    # Bootstrap copies leave the chroots after execution. Small inputs also
    # have separate raw archive members and a native source hash observation.
    runtime = row['runtime'] = {}
    cache, members = darwin_cache(target)
    row['cache_source_directory'] = str(cache)
    sources = {DYLD: Path(DYLD)}
    sources.update({CACHE_DIRECTORY + '/' + p.name: p for p in members})
    size = sum(p.stat().st_size for p in sources.values())
    require(0 < size <= DARWIN_CACHE_LIMIT and len(sources) <= 64 and shutil.disk_usage(directory).free > size + (1 << 28),
            'Native Darwin runtime exceeds the bounded temporary root budget')
    created = []
    try:
        for name, path in sources.items():
            source = path.resolve(strict=True)
            info = source.stat()
            require(stat.S_ISREG(info.st_mode) and info.st_uid == 0,
                    'Darwin system runtime must be a root-owned regular file')
            if name == DYLD:
                require(str(source) in DARWIN_DYLD_SOURCES, 'Darwin dyld source differs from the system loader')
            else:
                require(source == cache / path.name, 'Darwin shared-cache source escaped the canonical directory')
            original = identity(source)
            before = {}
            for root in roots.values():
                dest = root / name.lstrip('/')
                dest.parent.mkdir(parents=True, exist_ok=True)
                if not before:
                    with source.open('rb') as incoming, dest.open('xb') as output:
                        created.append(dest)
                        shutil.copyfileobj(incoming, output, length=1 << 20)
                    dest.chmod(0o755)
                    physical_file(dest, root)
                    first = dest
                else:
                    os.link(first, dest, follow_symlinks=False)
                    created.append(dest)
                # Both roots refer to the same staging inode. Prove that fact
                # before sharing its digest. Native before/after checks remain independent.
                if before:
                    require(first.samefile(dest), 'Darwin runtime alias changed')
                    before[root.name] = {**next(iter(before.values())), 'path': str(dest.resolve())}
                else:
                    before[root.name] = identity(dest)
                require(fingerprint(before[root.name]) == fingerprint(original), 'Darwin host runtime copy changed')
            runtime[name] = {'source': original, 'before': before,
                             'source_ownership': {'uid': info.st_uid, 'flags': info.st_flags}}
        retain_darwin_inputs(directory, runtime, row, controls)
        set_darwin_cache_ownership(directory, roots, sources.keys() - {DYLD}, row, controls)
        # Verify the large source files and the actual staged inode on their native
        # host without adding operating system binaries to the public originals.
        unretained = sorted(runtime.keys() - row['retained_runtime'].keys())
        if unretained:
            collect_darwin_native_hashes(directory, roots, row, controls, target, 'before', unretained)
        yield
        for name, member in runtime.items():
            member['after'] = {side: identity(root / name.lstrip('/')) for side, root in roots.items()}
            if name != DYLD:
                require(all(darwin_cache_copy(root, name) == row['cache_ownership'][name]['after']
                            for root in roots.values()), 'Darwin shared-cache copy ownership changed during execution')
        if unretained:
            collect_darwin_native_hashes(directory, roots, row, controls, target, 'after', unretained)
    finally:
        if 'unretired_root_command' not in row:
            for path in reversed(created):
                path.unlink(missing_ok=True)
            for root in roots.values():
                for leaf in (root / CACHE_DIRECTORY.lstrip('/'), root / 'usr/lib'):
                    while leaf != root and leaf.is_dir() and not any(leaf.iterdir()):
                        leaf.rmdir()
                        leaf = leaf.parent


def posix_root_retired(command):
    cleanup = command.get('supervisor_cleanup') or {}
    live = cleanup.get('live_group_members_after')
    return cleanup.get('complete') is True and type(live) is int and live == 0 and type(command.get('exit_code')) is int


def owned_root_captures(record, *, darwin):
    controls = ('root-probe', *DARWIN_EXTRA_ROOT_CONTROLS) if darwin else ('root-probe',)
    commands = {name: command for name, command in record['commands'].items() if name in controls}
    for side in SIDES:
        if 'command' in (row := record['sides'].get(side, {})):
            commands[side] = row['command']
    if not darwin and 'dependencies' in record['details']:
        commands['dependencies'] = record['details']['dependencies']
    return commands


def unretired_captures(commands, *, darwin):
    unretired = {}
    for name, command in commands.items():
        reason = command.get('supervisor_reason')
        retired = posix_root_retired(command)
        observed = 'live_group_members_after' in (command.get('supervisor_cleanup') or {})
        if (reason == 'incomplete_supervisor_cleanup' or (observed and not retired)
                or (reason == 'descendant_observation_unavailable' and (darwin or not retired))):
            unretired[name] = command
    return unretired


def capture_posix_root(directory, argv, records, name, detail, *, cwd=None, timeout=TIMEOUT):
    detail['unretired_root_command'] = str(directory)
    command = records[name] = capture(directory, argv, cwd=cwd, timeout=timeout)
    require(posix_root_retired(command),
            'Owned-root process group retirement could not be verified: ' + directory.name)
    del detail['unretired_root_command']
    return command


def root_probe_argv(root, target, privilege, flags):
    return [*chroot_prefix(target, privilege), str(root), '/node', *flags, '-p', PROBE]


def darwin_warm_argv(root, probe_argv):
    node = str(root / 'node')
    return {DARWIN_SIGNATURE: ['/usr/bin/codesign', '--verify', '--strict', node],
            DARWIN_WARMUP: [node, '--version'], DARWIN_RETRY: probe_argv}


def clean_capture(command):
    cleanup = command.get('supervisor_cleanup', {})
    return (command.get('supervisor_reason', False) is None and command.get('timed_out') is False
            and cleanup.get('complete') is True and cleanup.get('group_sigkill_sent') is False
            and cleanup.get('retained_processes_before_cleanup') == 0
            and command.get('capture', {}).get('truncated') is False)


def darwin_cold_sigkill(command):
    return command['exit_code'] == -DARWIN_SIGKILL and clean_capture(command)


def darwin_warm_succeeded(name, command, streams, privilege):
    output, errors = streams
    if command['exit_code'] != 0 or not clean_capture(command) or errors:
        return False
    if name == DARWIN_SIGNATURE:
        return not output
    if name == DARWIN_WARMUP:
        return output == node_oracle.load(node_oracle.LOCK)['version'].encode('ascii') + b'\n'
    try:
        return matches_root_probe(output, privilege)
    except ValueError:
        return False


def warm_node_identity(root):
    node = root / 'node'
    before = physical_file(node, root)
    ref = identity(node)
    after = physical_file(node, root)
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            'Darwin staged Node changed while checking its identity')
    return {**ref, 'device': before.st_dev, 'inode': before.st_ino,
            'mtime_ns': before.st_mtime_ns, 'ctime_ns': before.st_ctime_ns}


def collect_darwin_warm_retry(directory, root, privilege, probe, before, commands, detail):
    # A clean cold SIGKILL on the signed copy can precede a successful host
    # launch. Keep the failed probe and retry the same root identity check once.
    samples = detail['warm_node'] = {'before': before, 'root-probe': warm_node_identity(root)}
    require(samples['root-probe'] == before, 'Darwin warm retry Node identity differs')
    for name, argv in darwin_warm_argv(root, probe['argv']).items():
        command = capture_posix_root(directory / name, argv, commands, name, detail)
        samples[name] = warm_node_identity(root)
        require(samples[name] == before, 'Darwin warm retry Node identity differs')
        require(darwin_warm_succeeded(name, command, capture_streams(command), privilege),
                f'Darwin warm retry control failed: {name}')


def darwin_diagnostic_argv(probe, root, target, privilege, retry=None):
    node = str(root / 'node')
    yield 'root-node-version', [*chroot_prefix(target, privilege), str(root), '/node', '--version']
    yield 'host-node-version', [node, '--version']
    # Query the original and retry window after both controls so logs have time to
    # arrive. Match the owned Node path even when sudo has a separate PID.
    pids = {command['pid'] for command in (probe, retry) if command is not None and 'pid' in command}
    if pids:
        start, end = interval(probe)
        if retry is not None:
            end = max(end, interval(retry)[1])
        first = (start - timedelta(seconds=1)).astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S%z')
        last = (end + timedelta(seconds=2)).astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S%z')
        path = json.dumps(node, ensure_ascii=False)
        kernel = ''.join(f' OR (process == "kernel" AND eventMessage CONTAINS "[{pid}(node)]")' for pid in sorted(pids))
        predicate = f'processImagePath == {path} OR eventMessage CONTAINS {path}' + kernel
        yield 'root-probe-system-log', [
            '/usr/bin/log', 'show', '--no-pager', '--style', 'ndjson', '--info', '--debug',
            '--start', first, '--end', last, '--predicate', predicate,
        ]


def darwin_probe_diagnostics(directory, root, target, privilege, commands, detail):
    for name, argv in darwin_diagnostic_argv(commands['root-probe'], root, target, privilege, commands.get(DARWIN_RETRY)):
        capture_posix_root(directory / name, argv, commands, name, detail)


def stat_identity(path):
    info = path.stat()
    return [info.st_dev, info.st_ino]


def alias_observation(alias, root, names):
    expected = {name: stat_identity(root / name) for name in ('.', *names)}
    observed = {name: stat_identity(alias / name) for name in expected}
    require(observed == expected and all((alias / name).samefile(root / name) for name in expected),
            'Windows root alias must point at the owned fixture and exact file copies')
    return {'alias': observed, 'owned': expected}


def drive_absent(alias):
    return str(alias) not in os.listdrives() and not os.path.lexists(alias)


def windows_case(directory, row, root, names, flags, used):
    tool = system_tool('subst.exe')
    side = root.name
    for letter in 'ZYXWVUTSRQPONMLKJIHGFED':
        drive = letter + ':'
        alias = Path(drive + '\\')
        if drive not in used and drive_absent(alias):
            break
    else:
        raise ValueError('No unused drive letter for a bounded Windows root fixture')
    used.add(drive)
    row['drive'] = drive
    row['absent_before'] = drive_absent(alias)
    require(row['absent_before'], 'The selected drive became occupied before setup')
    try:
        row['map'] = capture(directory / (side + '-map'), [tool, drive, str(root)])
        read_capture(row['map'])
        row['mapped_before'] = alias_observation(alias, root, names)
        row['command'] = capture(root, root_command(side, 'win-x64', root, flags, drive=drive), cwd=root)
        row['mapped_after'] = alias_observation(alias, root, names)
    finally:
        try:
            if alias.exists() and alias.samefile(root):
                row['revoke'] = capture(directory / (side + '-revoke'), [tool, drive, '/D'])
        finally:
            row['absent_after'] = drive_absent(alias)
            require(row['absent_after'], 'Windows root alias is still present after cleanup')


def collect(directory, target, product, loader, oracle, flags):
    directory.mkdir(mode=0o700 if target.startswith('darwin-') else 0o777)
    rows = {}
    detail = {}
    commands = {}
    roots = {side: directory / side for side in SIDES}
    status = 'pass'
    try:
        for side, root in roots.items():
            rows[side] = {'before': publish_payload(root, root_payload(side, target, product, loader, oracle))}
        if target == 'win-x64':
            used = set()
            for side, root in roots.items():
                windows_case(directory, rows[side], root, sorted(rows[side]['before']), flags, used)
        else:
            privilege = detail['privilege'] = select_privilege(target, directory, commands)
            node = roots['oracle'] / 'node'
            if target.startswith('linux-'):
                provision_linux(directory, roots['oracle'], node, detail)
                collect_posix(directory, target, roots, rows, flags, privilege, commands, detail)
                for name, member in detail['runtime'].items():
                    member['after'] = identity(roots['oracle'] / name.lstrip('/'))
            else:
                with darwin_runtime(directory, roots, target, detail, commands):
                    collect_posix(directory, target, roots, rows, flags, privilege, commands, detail)
        # Classify the outcomes after retaining both assertions and the runtime custody observations.
        if hashes := commands.get(DARWIN_HASH):
            read_capture(hashes)
            require(hashes['supervisor_reason'] is None, 'Darwin source hash supervision did not complete')
        for side, row in rows.items():
            command = row['command']
            output, errors = read_capture(command)
            require(command['supervisor_reason'] is None and not output and not errors,
                    f'Owned-root {side} assertions must complete silently')
    except (OSError, ValueError) as error:
        detail['failure'] = str(error)
        status = 'not_run' if not any('command' in row for row in rows.values()) else 'fail'
    finally:
        for side, row in rows.items():
            row['after'] = {name: identity(roots[side] / name) for name in row['before']}
    path = directory / 'root-observations.json'
    write_json(path, dict(status=status, details=detail, commands=commands, sides=rows))
    return identity(path)


def collect_posix(directory, target, roots, rows, flags, privilege, commands, detail):
    darwin = target.startswith('darwin-')
    oracle_root = roots['oracle']
    before = warm_node_identity(oracle_root) if darwin else None
    if darwin:
        require(rows['oracle']['before']['node'] == {key: before[key] for key in ('path', 'size_bytes', 'sha256')},
                'Darwin staged Node differs from the published payload')
    argv = root_probe_argv(oracle_root, target, privilege, flags)
    probe = capture_posix_root(directory / 'root-probe', argv, commands, 'root-probe', detail)
    warm = darwin and darwin_cold_sigkill(probe) and capture_streams(probe) == (b'', b'')
    try:
        if warm:
            collect_darwin_warm_retry(directory, oracle_root, privilege, probe, before, commands, detail)
        else:
            output, errors = read_capture(probe)
            require(probe['supervisor_reason'] is None and not errors and matches_root_probe(output, privilege),
                    'Native owned-root capability probe did not establish root paths and execution identity')
    except (OSError, ValueError):
        if darwin and 'unretired_root_command' not in detail:
            try:
                signature = commands.get(DARWIN_SIGNATURE)
                if not warm or (signature and darwin_warm_succeeded(
                        DARWIN_SIGNATURE, signature, capture_streams(signature), privilege)
                        and warm_node_identity(oracle_root) == before):
                    darwin_probe_diagnostics(directory, oracle_root, target, privilege, commands, detail)
            except (OSError, ValueError) as error:
                detail['diagnostic_failure'] = str(error)
        raise
    for side, root in roots.items():
        argv = root_command(side, target, root, flags, privilege=privilege)
        capture_posix_root(root, argv, rows[side], 'command', detail, cwd=root)


def probe_result(privilege):
    return {'cwd': '/', 'uid': privilege['uid'], 'paths': ['/' + ENTRY, '/' + COMPANION]}


def matches_root_probe(output, privilege):
    observed = strict_json(output)
    return observed == probe_result(privilege) and type(observed['uid']) is int


def read_lane(originals, reference):
    return strict_json(originals.file(reference).read_bytes())


def run(args, output, supply, loader, report, lineage, originals):
    product = supply / CLI
    collector = output / Path(__file__).name
    shutil.copyfile(__file__, collector)
    report.update(evidence_directory=str(output), host_logs=host_logs(report['commands']),
                  consumer=checkout(), collector=identity(collector), environment=ENVIRONMENT,
                  oracle=stage_oracle(args, output / 'oracle', report['target'], report['host']))
    flags = node_oracle.load(node_oracle.LOCK)['flags']
    evidence = collect(output / CASE, report['target'], product, loader,
                       Path(report['oracle']['executable']['path']), flags)
    report['root_observations'] = evidence
    map_signed_originals(originals, args.oracle_receipt.resolve(), args.oracle_cache.resolve())
    results = replay(originals, report, report['lineage'], lineage, report['target'],
                     acquisition=identity(args.oracle_receipt))
    report.update(status='pass' if results['ordinary'][CASE]['status'] == 'pass' else 'fail', replay=results)


def replay(originals, lane, handoff_ref, handoff, target, *, acquisition=None):
    from m3_native_matrix import CASE_REPLAY_ERRORS, same_actual_leaf, validate_loader

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the original CommonJS root metadata lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane['lineage']), originals.file(handoff_ref)),
            'CommonJS root metadata lane refers to a different supply')
    producer, _ = checked_sdk(originals, handoff)
    check_ci_commit(producer, lane)
    consumer = lane['consumer']
    require(re.fullmatch('[0-9a-f]{40}', consumer['commit']) and consumer['working_tree_dirty'] is False,
            'CommonJS root metadata evidence requires a clean consumer checkout')
    staged = lane['oracle']['acquisition']
    require(acquisition and fingerprint(staged) == fingerprint(acquisition)
            and not originals.file(staged).samefile(originals.file(acquisition)),
            'CommonJS root metadata requires an independently selected signed Node acquisition')
    acquired = originals.read(acquisition)
    check_ci_commit(acquired, lane)
    if ci := lane['ci']:
        require(consumer['commit'] == ci['commit'] == handoff['source']
                and all(ci[key] == producer['ci'][key] == acquired['ci'][key] for key in ('run_id', 'workflow')),
                'CommonJS root metadata lane, Ubuntu supply and signed Node must come from the same workflow run')
    root = record_path(lane['evidence_directory'])
    verify_host(originals, lane, root, record_path(lane['workspace']), target)
    verify_staged_oracle_host(lane['oracle'], lane['host'], target)
    require(lane['environment'] == ENVIRONMENT, 'CommonJS root metadata environment differs')
    collector = lane['collector']
    selected_file(originals, collector, root / COLLECTOR.name)
    frozen = fingerprint(identity(originals.product_checkout / COLLECTOR))
    require(fingerprint(collector) == frozen, 'CommonJS root metadata collector differs from frozen product source')
    recipe = {row['path']: fingerprint(row) for row in producer['sdk_recipe']['files']}
    fixture_sources = fixtures(target)
    fixtures_by_name = {name: identity(originals.product_checkout / filename)
                        for name, filename in fixture_sources.items()}
    for name, filename in fixture_sources.items():
        require(recipe.get(filename) == fingerprint(fixtures_by_name[name]), 'Original root fixture changed: ' + filename)
    audited, = [row for row in producer['artifacts'] if row['name'] == 'qaplet']
    member, = [row for row in producer['package']['members'] if row['file'] == 'qaplet.com']
    product, = handoff['primary_artifacts']
    selected_file(originals, product, record_path(handoff['supplier']['path']).parent.parent / CLI)
    require(audited['audit']['status'] == 'pass' and fingerprint(product) == fingerprint(audited) == fingerprint(member),
            'CommonJS root metadata requires the audited CLI archive member')
    loader = lane['loader']
    if target == 'win-x64':
        require(loader == {'status': 'not_applicable', 'route': 'Windows PE CreateProcess'}
                and 'loader_manifest' not in lane, 'CommonJS root metadata requires native Windows PE')
        loader = None
    else:
        validate_loader(originals, target, lane['host'], handoff, loader, lane.get('loader_manifest'))
    preflight_oracle_profile(originals, lane['oracle'], root, target)
    node, *flags = verify_oracle(originals, lane['oracle'], root / 'oracle', target, independent_acquisition=acquisition)
    require(node == lane['oracle']['executable']['path'], 'Root Node identity differs from the verified archive member')
    try:
        result = replay_case(originals, lane, root, target, flags, product, loader,
                             fixtures_by_name=fixtures_by_name, legacy_darwin=frozen['sha256'] == R52_COLLECTOR_SHA256)
    except CASE_REPLAY_ERRORS as error:
        result = {'status': 'invalid', 'reason': str(error)}
    result['root_observations'] = lane['root_observations']
    return {'ordinary': {CASE: result}}


def replay_case(originals, lane, root, target, flags, product, loader, *, fixtures_by_name=None, legacy_darwin=False):
    from m3_native_matrix import owned_directory, verify_suite_capture_uniqueness

    directory = root / CASE
    file = selected_file(originals, lane['root_observations'], directory / 'root-observations.json')
    record = strict_json(file.read_bytes())
    detail, controls, rows = record['details'], record['commands'], record['sides']
    require(record['status'] in ('pass', 'fail', 'not_run'), 'Unknown owned-root execution outcome')
    local_root = originals.path(str(root))
    local_directory = owned_directory(originals, root, local_root, directory)
    files = set()
    payloads = {side: dict(fixtures_by_name or {}) for side in SIDES}
    payloads['product']['qaplet.com'] = product
    if loader is not None:
        payloads['product']['ape'] = loader
    if 'oracle' in lane or 'oracle' in rows:
        payloads['oracle']['node.exe' if target == 'win-x64' else 'node'] = lane['oracle']['executable']
    if record['status'] != 'pass':
        return replay_nonpassing(originals, lane, root, directory, local_directory, target, flags,
                                 record, payloads, files, legacy_darwin)
    require(rows.keys() == set(SIDES) and not {'failure', 'unretired_root_command'} & detail.keys(),
            'Both owned-root sides must have actual observations')
    require(target.startswith('darwin-') or
            (not {'warm_node', 'native_runtime_copies'} & detail.keys()
             and not any(name in controls for name in (*DARWIN_WARM_CONTROLS, *DARWIN_NATIVE_HASHES.values()))),
            'Unexpected Darwin root observations')
    tool_commands, modes, alias_ids, provisioning = [], {}, set(), None
    if target != 'win-x64':
        if target.startswith('darwin-'):
            reconcile_nonpassing_captures(local_directory, target, detail, controls, rows)
        tool_commands, provisioning = replay_posix(originals, root, directory, target, detail, controls, rows, flags,
                                                  lane['oracle']['probe'], files)
    else:
        require(not detail and not controls and rows['product']['drive'] != rows['oracle']['drive'],
                'Windows fixture must reserve independent drive aliases')
    for side, row in rows.items():
        cwd = directory / side
        local = owned_directory(originals, root, local_root, cwd)
        expected = payloads[side]
        replay_payload(originals, cwd, local, row, expected, detail['runtime'] if
                       side == 'oracle' and target.startswith('linux-') else {}, files)
        if target == 'win-x64':
            tool_commands.extend(replay_windows(originals, root, directory, target, cwd, row, expected, files, alias_ids))
        argv = root_command(side, target, cwd, flags, drive=row.get('drive'), privilege=detail.get('privilege'))
        command = row['command']
        modes[side] = replay_assertions(originals, command, root, cwd, target, argv, files)
        require(interval(lane['oracle']['probe'])[1] <= interval(command)[0],
                'Root fixture executed before signed Node profile verification')
    verify_root_side_order(rows, windows=target == 'win-x64')
    verify_suite_capture_uniqueness(originals, [lane['oracle']['probe'], *tool_commands,
                                                *(row['command'] for row in rows.values())])
    route = 'owned drive aliases' if target == 'win-x64' else detail['privilege']['mode']
    result = {'status': 'pass', 'route': route, 'modes': modes}
    if failed := [side for side, mode in modes.items() if mode['status'] == 'fail']:
        result.update(status='fail', reason='Owned-root assertions failed: ' + ', '.join(failed))
    if provisioning is not None:
        result['provisioning'] = provisioning
        if provisioning['missing'] and result['status'] == 'pass':
            result.update(status='fail', reason='Missing independently retained Darwin bootstrap inputs')
    return result


def replay_assertions(originals, command, root, cwd, target, argv, files):
    output = replay_command(originals, command, root, cwd, target, argv, files, require_zero=False)
    status = 'pass' if command['exit_code'] == 0 and output == (b'', b'') else 'fail'
    return {'status': status, 'exit_code': command['exit_code'], 'logs': command['logs']}


def replay_darwin_warm_retry(originals, root, directory, target, detail, controls, rows, argv, files):
    node = rows['oracle']['before']['node']
    observed = [name for name in DARWIN_WARM_CONTROLS if name in controls]
    interrupted = observed and detail.get('unretired_root_command') == str(directory / observed[-1])
    names = ['root-probe', *(observed[:-1] if interrupted else observed)]
    samples = detail['warm_node']
    require(observed == list(DARWIN_WARM_CONTROLS[:len(observed)])
            and samples.keys() == {'before', *names}, 'Incomplete Darwin warm retry observations')
    before = samples['before']
    require(before.keys() == node.keys() | set(DARWIN_NODE_STAT)
            and all(before[key] == value for key, value in node.items())
            and all(samples[name] == before for name in names)
            and all(type(sample[key]) is int and sample[key] > 0 for sample in samples.values()
                    for key in (*DARWIN_NODE_STAT, 'size_bytes')), 'Darwin warm retry Node identity differs')

    probe = controls['root-probe']
    streams = replay_control(originals, probe, root, directory / 'root-probe', target, argv, files, require_zero=False)
    require(darwin_cold_sigkill(probe) and streams == (b'', b''), 'Darwin warm retry requires a clean cold SIGKILL')
    commands, succeeded = [probe], True
    warm_argv = darwin_warm_argv(directory / 'oracle', argv)
    for name in observed:
        command = controls[name]
        require(succeeded and interval(commands[-1])[1] <= interval(command)[0],
                'Darwin warm retry control order differs')
        work = directory / name
        if command['supervisor_reason'] is None:
            streams = replay_control(originals, command, root, work, target, warm_argv[name], files, require_zero=False)
            succeeded = darwin_warm_succeeded(name, command, streams, detail['privilege'])
        else:
            replay_observed_command(originals, command, root, work, target, warm_argv[name], files, control=True)
            replay_interrupted_darwin_cleanup(originals, command)
            require(sum(ref['size_bytes'] for ref in command['logs'].values()) <= LIMIT,
                    'Darwin warm retry capture exceeds its output budget')
            succeeded = False
        commands.append(command)
    return commands, succeeded and DARWIN_RETRY in controls


def replay_interrupted_darwin_cleanup(originals, command):
    # The regular capture preflight has bound each sample to its exact path and size.
    cleanup = command.get('supervisor_cleanup') or {}
    group = cleanup.get('darwin_group')
    if group is None:
        require(cleanup.get('complete') is not True, 'Darwin process-group raw observation is missing')
        return

    pid, runner_pid = command.get('pid'), group['runner_pid']
    require(type(pid) is int and pid > 0 and type(runner_pid) is int and runner_pid > 0
            and cleanup['scope'] == 'owned POSIX process group'
            and cleanup['escaped_sessions_claimed'] is False and cleanup['descendants_reaped_by_runner'] is False,
            'Darwin process-group identity differs')
    states = {}
    for phase in ('before', 'after'):
        sample = group[phase]
        code = sample['exit_code']
        require(sample['argv'] == list(node_oracle.DARWIN_PS) and (code is None or type(code) is int),
                'Darwin process-group observation command differs')
        stdout, stderr = (originals.file(sample['logs'][stream]).read_bytes() for stream in ('stdout', 'stderr'))
        states[phase] = node_oracle.darwin_group_state(stdout, pid, runner_pid) if code == 0 and not stderr else (None, None)
    exited, retained = states['before']
    live = states['after'][1]
    signal_error = cleanup['group_signal_errno']
    require(signal_error is None or (type(signal_error) is int and signal_error > 0),
            'Darwin process-group signal error differs')
    complete = None
    if retained is not None and live is not None and signal_error in (None, errno.ESRCH, errno.EPERM):
        complete = live == 0
    must_signal = not exited or retained != 0
    require(type(cleanup['retained_processes_before_cleanup']) is type(retained)
            and cleanup['retained_processes_before_cleanup'] == retained
            and type(cleanup['live_group_members_after']) is type(live) and cleanup['live_group_members_after'] == live
            and cleanup['complete'] is complete
            and cleanup['group_sigkill_sent'] is (must_signal and signal_error is None)
            and (must_signal or signal_error is None), 'Darwin process-group raw observation differs from cleanup')


def replay_nonpassing(originals, lane, root, directory, local, target, flags, record, payloads, files, legacy_darwin):
    from m3_native_matrix import mutation_tree_entries, owned_directory, verify_suite_capture_uniqueness

    detail, controls, rows = record['details'], record['commands'], record['sides']
    failure = detail['failure']
    require(isinstance(failure, str) and failure and rows.keys() <= set(SIDES) and
            (record['status'] == 'fail') == any('command' in row for row in rows.values()),
            'Missing owned-root failure observation or contradictory case execution')
    result = {'status': record['status'], 'reason': failure}
    commands, expected, diagnostics = [], {}, {}
    probe = controls.get('root-probe')
    retry = controls.get(DARWIN_RETRY)
    asserted = any('command' in row for row in rows.values())
    linux = target.startswith('linux-')
    windows = target == 'win-x64'
    darwin = target.startswith('darwin-')
    unretired = detail.get('unretired_root_command')
    pending_capture = None
    captured_roots = owned_root_captures(record, darwin=darwin) if not windows else {}
    observed_unretired = unretired_captures(captured_roots, darwin=darwin)
    require(not observed_unretired or (len(observed_unretired) == 1
            and unretired == str(directory / next(iter(observed_unretired)))),
            'Recorded process-group retirement failure requires its owned-root marker')
    if unretired is not None:
        names = (*SIDES, 'root-probe')
        if darwin:
            names += DARWIN_EXTRA_ROOT_CONTROLS
        if linux:
            names += ('dependencies',)
        require(not windows and unretired in {str(directory / name) for name in names},
                'Unrecognized unretired owned-root command')
        name = PurePosixPath(unretired).name
        pending_capture = captured_roots.get(name)
        require(pending_capture is None or not posix_root_retired(pending_capture),
                'Unretired owned-root command claims completed retirement')
        require(name != 'product' or 'command' not in rows.get('oracle', {}),
                'Oracle root assertion followed an unretired product assertion')
        require(not darwin or 'retained_runtime' in detail, 'Unretired Darwin command requires staged runtime custody')
    warm = 'warm_node' in detail or any(name in controls for name in DARWIN_WARM_CONTROLS)
    require(not warm or (darwin and probe is not None), 'Unexpected Darwin warm retry observations')
    native_reached = 'native_runtime_copies' in detail or bool(controls.keys() & DARWIN_NATIVE_HASHES.values())
    require(not native_reached or darwin, 'Unexpected Darwin native bootstrap hashes')
    preflight = probe
    warm_captures = []
    reached_setup = controls or detail.keys() - {'failure'} or any(
        row.keys() - {'before', 'after'} for row in rows.values())
    require(not reached_setup or rows.keys() == set(SIDES), 'Both owned-root payloads must precede setup')
    require('oracle' not in rows or 'product' in rows, 'Owned root payload publication order differs')
    both_asserted = 'command' in rows.get('oracle', {})
    require(not both_asserted or 'command' in rows['product'], 'Owned root Oracle assertions must follow product assertions')
    if not windows and not both_asserted:
        require(all('after' not in member for member in detail.get('runtime', {}).values()),
                'Runtime after-copies require actual root assertions')
    reconcile_nonpassing_captures(local, target, detail, controls, rows)
    linux_partial = ()
    if linux:
        expected['namespace'] = [*USER_NAMESPACE, '/usr/bin/true']
        linux_partial = replay_nonpassing_linux(originals, root, directory, local, target, detail,
                                               controls.get('namespace'), probe, commands, files)
    if not windows:
        require(not asserted or probe is not None, 'Owned root assertions require successful provisioning')
    if not windows and probe is not None:
        privilege = detail['privilege']
        expected['root-probe'] = root_probe_argv(directory / 'oracle', target, privilege, flags)
        if warm:
            warm_captures, succeeded = replay_darwin_warm_retry(
                originals, root, directory, target, detail, controls, rows, expected['root-probe'], files)
            require(not asserted or succeeded, 'Owned root assertions require a successful Darwin warm retry')
            require(interval(lane['oracle']['probe'])[1] <= interval(probe)[0],
                    'Darwin cold probe ran before signed Node profile verification')
            preflight = warm_captures[-1]
            commands.extend(warm_captures)
            controls = {name: value for name, value in controls.items()
                        if name not in {'root-probe', *DARWIN_WARM_CONTROLS}}
        if darwin and not asserted and (not warm or not succeeded):
            diagnostics = dict(darwin_diagnostic_argv(probe, directory / 'oracle', target, privilege, retry))
            observed = [name for name in diagnostics if name in controls]
            if warm and observed:
                signature = warm_captures[1] if len(warm_captures) > 1 else {}
                require(signature.get('exit_code') == 0 and clean_capture(signature)
                        and not any(ref['size_bytes'] for ref in signature['logs'].values()),
                        'Darwin warm retry diagnostics require a successful Node signature check')
            require(observed == list(diagnostics)[:len(observed)], 'Darwin root diagnostics execution order differs')
            prior = preflight
            for name in observed:
                require(interval(prior)[1] <= interval(controls[name])[0],
                        'Darwin root diagnostics execution order differs')
                prior = controls[name]
            expected.update(diagnostics)
        if asserted and not warm:
            output, stderr = replay_control(originals, probe, root, directory / 'root-probe',
                                            target, expected['root-probe'], files)
            require(not stderr and matches_root_probe(output, privilege),
                    'Owned root assertions require successful provisioning')
            commands.append(probe)
            controls = {name: value for name, value in controls.items() if name != 'root-probe'}
    if darwin:
        if detail.keys() - {'failure'} or controls:
            chroot_prefix(target, detail['privilege'])
        runtime = detail.get('runtime', {})
        owner_reached = DARWIN_OWNER in controls or 'cache_ownership' in detail
        hashes = None
        if probe is not None or DARWIN_HASH in controls or owner_reached or unretired is not None:
            _, hashes = verify_darwin_runtime(originals, root, directory, target, detail, controls, files,
                                             retired=False, allow_failed_hash=True)
        elif 'retained_runtime' in detail:
            verify_darwin_runtime(originals, root, directory, target, detail, controls, files,
                                  retired=False, partial_retention=True)
        else:
            require(not any(path.name.casefold() == DARWIN_INPUTS for path in local.iterdir()),
                    'Unrecorded retained Darwin runtime')
        if hashes is not None:
            following = controls.get(DARWIN_OWNER) or probe
            require(following is None or interval(hashes)[1] <= interval(following)[0],
                    'Darwin source hashes must precede cache ownership and the provisioning probe')
            commands.append(hashes)
            controls = {name: value for name, value in controls.items() if name != DARWIN_HASH}
        if DARWIN_OWNER in controls:
            expected[DARWIN_OWNER] = darwin_owner_argv(directory / 'product', runtime.keys() - {DYLD})
            require(detail.get('cache_ownership', {}).keys() == runtime.keys() - {DYLD},
                    'Missing Darwin cache ownership observations')
        if native_reached or unretired == str(directory / DARWIN_OWNER) or (
                probe is not None and (not legacy_darwin or owner_reached)):
            owner = replay_darwin_ownership(originals, root, directory, target, detail, controls, files)
            require(probe is None or interval(owner)[1] <= interval(probe)[0],
                    'Darwin cache ownership must precede the provisioning probe')
            commands.append(owner)
            controls = {name: value for name, value in controls.items() if name != DARWIN_OWNER}
        if native_reached:
            native, verified = replay_darwin_native_hashes(
                originals, root, directory, target, detail, controls, rows, files,
                owner=owner, probe=probe, signed_probe=lane['oracle']['probe'], passing=False)
            commands.extend(native.values())
            controls = {name: value for name, value in controls.items() if name not in DARWIN_NATIVE_HASHES.values()}
            result['native_hashes'] = verified
    for name, command in controls.items():
        require(name in expected, 'Unexpected owned-root control: ' + name)
        replay_observed_command(originals, command, root, directory / name, target, expected[name], files, control=True)
        commands.append(command)
    for side in SIDES:
        row = rows.get(side)
        cwd = directory / side
        if row is None and not any(path.name.casefold() == side for path in local.iterdir()):
            continue
        side_root = owned_directory(originals, root, originals.path(str(root)), cwd)
        members = payloads[side]
        runtime = detail.get('runtime', {}) if side == 'oracle' and linux else {}
        if row is None:
            require(side == 'product' or 'product' in rows, 'Owned root payload publication order differs')
            verify_partial_copy_tree(side_root, (), list(members), 'Unexpected retained owned root member')
            continue
        replay_payload_files(originals, cwd, side_root, row, members, files)
        replay_linux_payload(originals, cwd, side_root, runtime, files)
        occupied = set(members) | {name.lstrip('/') for name in runtime}
        if darwin and unretired is not None:
            # A live group may still own the Darwin runtime on the runner. Its
            # staged copies stay in place and are excluded from artifact upload.
            bootstrap = {name.lstrip('/') for name in detail.get('runtime', {})}
            occupied |= bootstrap & mutation_tree_entries(side_root).keys()
        verify_partial_copy_tree(side_root, occupied, linux_partial if side == 'oracle' else (),
                                 'Unexpected retained owned root member')
        if windows:
            if side == 'oracle' and row.keys() - {'before', 'after'}:
                require({'map', 'mapped_before', 'command', 'mapped_after'} <= rows['product'].keys()
                        and rows['product'].get('absent_after') is True,
                        'Windows Oracle setup must follow product drive cleanup')
            require('mapped_before' not in row or 'map' in row,
                    'Windows alias observations require an actual mapped drive')
            require('command' not in row or 'mapped_before' in row,
                    'Windows root assertions require an observed mapped drive')
            require('mapped_after' not in row or 'command' in row,
                    'Windows post-execution alias observation requires an actual root assertion')
            for action in ('map', 'revoke'):
                if action in row:
                    command = row[action]
                    tool = windows_tool(command, 'subst.exe')
                    drive = row['drive']
                    require(re.fullmatch('[D-Z]:', drive) and row['absent_before'] is True,
                            'Invalid Windows root drive')
                    destination = native_name(cwd, target) if action == 'map' else '/D'
                    argv = [tool, drive, destination]
                    work = directory / (side + '-' + action)
                    if action == 'map' and 'mapped_before' in row:
                        replay_control(originals, command, root, work, target, argv, files)
                        require('command' not in row or interval(command)[1] <= interval(row['command'])[0],
                                'Windows root assertions require an actual mapped drive')
                    else:
                        replay_observed_command(originals, command, root, work, target, argv, files, control=True)
                    commands.append(command)
            prior = row.get('command') or row.get('map')
            if prior is not None and 'revoke' in row:
                require(interval(prior)[1] <= interval(row['revoke'])[0],
                        'Windows drive alias execution order differs')
        if 'command' in row:
            command = row['command']
            if preflight is not None:
                require(interval(preflight)[1] <= interval(command)[0],
                        'Owned root assertions ran before runtime provisioning preflight')
            argv = root_command(side, target, cwd, flags, drive=row.get('drive'), privilege=detail.get('privilege'))
            if command['supervisor_reason'] is None:
                replay_assertions(originals, command, root, cwd, target, argv, files)
            else:
                replay_observed_command(originals, command, root, cwd, target, argv, files)
            commands.append(command)
    verify_root_side_order(rows, windows=windows)
    verify_suite_capture_uniqueness(originals, [lane['oracle']['probe'], *commands] if 'oracle' in lane else commands)
    if pending_capture is not None:
        require(all(command is pending_capture or interval(command)[1] <= interval(pending_capture)[0]
                    for command in commands), 'Owned-root command ran after an unretired process')
        if darwin:
            replay_interrupted_darwin_cleanup(originals, pending_capture)
    if probe is not None:
        result['probe'] = {key: probe[key] for key in ('exit_code', 'logs')}
    if warm_captures:
        result['warm_retry'] = [{'exit_code': command['exit_code'], 'logs': command['logs']}
                                for command in warm_captures[1:]]
    if observed := diagnostics.keys() & controls.keys():
        result['diagnostics'] = {name: {key: controls[name][key] for key in ('exit_code', 'logs')}
                                 for name in diagnostics if name in observed}
    return result


def verify_root_side_order(rows, *, windows):
    product, oracle = (rows.get(side, {}) for side in SIDES)
    if windows:
        if 'command' in product and 'map' in oracle:
            cleanup = product.get('revoke', product['command'])
            require(interval(cleanup)[1] <= interval(oracle['map'])[0],
                    'Windows Oracle setup must follow product drive cleanup')
    elif 'command' in oracle:
        require(interval(product['command'])[1] <= interval(oracle['command'])[0],
                'Owned root Oracle assertions must follow product assertions')


def replay_nonpassing_linux(originals, root, directory, local, target, detail, namespace, probe, commands, files):
    dependencies = detail.get('dependencies')
    runtime = detail.get('runtime')
    require(probe is None or (dependencies is not None and runtime),
            'Linux root probe requires a complete runtime and dependency inspection')
    require(runtime is None or dependencies is not None, 'Linux runtime requires dependency inspection')
    require('privilege' not in detail or namespace is not None, 'Linux privilege requires namespace inspection')
    if dependencies is None:
        return ()

    privilege = detail['privilege']
    require(interval(namespace)[1] <= interval(dependencies)[0] and
            (namespace['exit_code'] == 0) == (privilege['mode'] == 'user-namespace'),
            'Linux dependency inspection must follow privilege selection')
    chroot_prefix(target, privilege)
    if runtime is not None:
        verify_linux_runtime(originals, root, directory, target, detail, commands, files)
        require(probe is None or interval(dependencies)[1] <= interval(probe)[0],
                'Linux dependencies must precede the provisioning probe')
        return ()

    work = directory / 'dependencies'
    argv = [LINUX_LDD, str(directory / 'oracle/node')]
    commands.append(dependencies)
    known_runtime = {'lib', 'lib32', 'lib64', 'libx32'}
    if any(path.name.casefold() in known_runtime for path in (local / 'oracle').iterdir()):
        data, errors = replay_control(originals, dependencies, root, work, target, argv, files)
        require(not errors, 'ELF dependency inspection differs')
        return [name.lstrip('/') for name in linux_runtime(data)]
    replay_observed_command(originals, dependencies, root, work, target, argv, files, control=True)
    return ()


def tree_parents(names):
    return {parent.as_posix() + '/' for name in names for parent in PurePosixPath(name).parents if parent.parts}


def verify_partial_copy_tree(local, published, attempted, message):
    from m3_native_matrix import mutation_tree_entries

    entries = mutation_tree_entries(local).keys()
    raw_files = {name for name in entries if not name.endswith('/')}
    published = set(published)
    extras = raw_files - published
    require(published <= raw_files and extras == set(attempted[:len(extras)]), message)
    # Parent directories can survive an interrupted copy of the next member.
    possible = raw_files | set(attempted[len(extras):len(extras) + 1])
    require(entries <= possible | tree_parents(possible), message)


def reconcile_nonpassing_captures(local, target, detail, controls, rows):
    from m3_native_matrix import mutation_tree_entries

    if target == 'win-x64':
        recorded = {side + '-' + action: action in rows.get(side, {})
                    for side in SIDES for action in ('map', 'revoke')}
    else:
        names = ('root-probe',)
        if target.startswith('linux-'):
            names += ('namespace',)
        else:
            names += DARWIN_EXTRA_ROOT_CONTROLS
        recorded = {name: name in controls for name in names}
        if target.startswith('linux-'):
            recorded['dependencies'] = 'dependencies' in detail

    captures = {name + '-capture': present for name, present in recorded.items()}
    captures.update({side + '-capture': 'command' in rows.get(side, {}) for side in SIDES})
    for child in local.iterdir():
        name = child.name.casefold()
        if name in recorded and not recorded[name]:
            require(not mutation_tree_entries(child), 'Unrecorded owned-root capture: ' + name)
        if name in captures:
            require(captures[name], 'Unrecorded owned-root capture: ' + name)


def replay_observed_command(originals, command, root, cwd, target, argv, files, *, control=False, timeout=TIMEOUT):
    from m3_native_matrix import (check_command, check_invocation, owned_directory, preflight_complete_capture,
                                  preflight_regular_capture, verify_bounded_leader_exit)

    require(command['argv'] == argv and command['cwd'] == native_name(cwd, target) and
            command['timeout_seconds'] == timeout and command['max_output_bytes'] == LIMIT and
            command['product_cleanup_claimed'] is False and type(command['timed_out']) is bool and
            (type(command['exit_code']) is int or command['exit_code'] is None),
            'Owned-root command or supervision bounds differ')
    interval(command)
    local = originals.path(str(root))
    owned_directory(originals, root, local, cwd)
    if control:
        check_control_cwd(originals, command, root, cwd, target, files)
    complete = command['supervisor_reason'] is None
    preflight_regular_capture(originals, root, local, cwd, command, target, LIMIT, complete=complete)
    require(sum(ref['size_bytes'] for ref in command['logs'].values()) <= LIMIT,
            'Owned-root capture exceeds its combined output budget')
    check_command(originals, command, passed=False)
    if complete:
        require(type(command['exit_code']) is int and command['timed_out'] is False, 'Owned-root exit observation differs')
        preflight_complete_capture(command)
        check_invocation(originals, command, {'stdio': 'regular-files'}, target, cwd)
        verify_bounded_leader_exit(command, 'Owned-root command')


def replay_payload(originals, cwd, local, row, expected, runtime, files):
    from m3_native_matrix import mutation_tree_entries

    occupied = set(expected) | {name.lstrip('/') for name in runtime}
    require(mutation_tree_entries(local).keys() == occupied | tree_parents(occupied),
            'Unexpected retained owned root member')
    replay_payload_files(originals, cwd, local, row, expected, files)
    replay_linux_payload(originals, cwd, local, runtime, files, retired=True)


def replay_payload_files(originals, cwd, local, row, expected, files):
    require(row['before'].keys() == row['after'].keys() == expected.keys(), 'Owned root payload inventory changed')
    for name, ref in expected.items():
        before, after = row['before'][name], row['after'][name]
        require(before == after and fingerprint(after) == fingerprint(ref), 'Owned root payload bytes differ: ' + name)
        read_leaf(originals, after, cwd / name, local / name, files, ref['size_bytes'])


def replay_linux_payload(originals, cwd, local, runtime, files, *, retired=False):
    for name, member in runtime.items():
        require(name == str(PurePosixPath(name)) and name.startswith(('/lib/', '/lib64/', '/lib32/', '/libx32/'))
                and '..' not in PurePosixPath(name).parts, 'Invalid ELF runtime destination: ' + name)
        before = member['before']
        require(fingerprint(before) == fingerprint(member['source']), 'ELF host runtime source differs: ' + name)
        if retired or 'after' in member:
            require(member['after'] == before, 'ELF host runtime identities differ: ' + name)
        path = name.lstrip('/')
        read_leaf(originals, before, cwd / path, local / path, files, 32 << 20)


def replay_windows(originals, root, directory, target, cwd, row, expected, files, alias_ids):
    drive = row['drive']
    require(re.fullmatch('[D-Z]:', drive) and row['absent_before'] is True and row['absent_after'] is True,
            'Windows fixture requires an initially unused and finally revoked owned drive')
    before, after = row['mapped_before'], row['mapped_after']
    require(before == after and before['alias'] == before['owned'] and before['owned'].keys() == expected.keys() | {'.'},
            'Windows alias and owned payload must have matching volume/file identities')
    ids = list(before['owned'].values())
    require(all(type(pair) is list and len(pair) == 2 and all(type(part) is int and part > 0 for part in pair)
                for pair in ids), 'Invalid Windows root file identity')
    observed_ids = set(map(tuple, ids))
    require(len(observed_ids) == len(ids) and alias_ids.isdisjoint(observed_ids),
            'Windows product and Oracle root file identities must be distinct')
    alias_ids.update(observed_ids)
    commands = []
    for action, arguments in (('map', [drive, native_name(cwd, target)]), ('revoke', [drive, '/D'])):
        command = row[action]
        commands.append(command)
        executable = windows_tool(command, 'subst.exe')
        observed = replay_control(originals, command, root, directory / (cwd.name + '-' + action), target,
                                  [executable, *arguments], files)
        require(observed == (b'', b''), 'Windows drive mapping command must finish silently')
    require(interval(commands[0])[1] <= interval(row['command'])[0]
            <= interval(row['command'])[1] <= interval(commands[1])[0], 'Windows drive alias execution order differs')
    return commands


def replay_posix(originals, root, directory, target, detail, controls, rows, flags, signed_probe, files):
    privilege = detail['privilege']
    commands = []
    if target.startswith('linux-'):
        verify_linux_runtime(originals, root, directory, target, detail, commands, files)
        namespace = controls['namespace']
        commands.append(namespace)
        argv = [*USER_NAMESPACE, '/usr/bin/true']
        work = directory / 'namespace'
        if privilege['mode'] == 'user-namespace':
            observed = replay_control(originals, namespace, root, work, target, argv, files)
            require(observed == (b'', b''), 'Linux mapped namespace preflight must be silent')
        else:
            replay_namespace_rejection(originals, namespace, root, work, target, argv, files)
    provisioning = None
    if target.startswith('darwin-'):
        provisioning, hashes = verify_darwin_runtime(originals, root, directory, target, detail, controls, files)
        if hashes is not None:
            commands.append(hashes)
        ownership = replay_darwin_ownership(originals, root, directory, target, detail, controls, files)
        commands.append(ownership)
    probe = controls['root-probe']
    argv = root_probe_argv(directory / 'oracle', target, privilege, flags)
    preflight = probe
    warm = provisioning is not None and ('warm_node' in detail or any(name in controls for name in DARWIN_WARM_CONTROLS))
    if provisioning is not None:
        expected = {DARWIN_OWNER, 'root-probe'}
        if hashes is not None:
            expected.add(DARWIN_HASH)
        if warm:
            expected.update(DARWIN_WARM_CONTROLS)
        native, verified = replay_darwin_native_hashes(
            originals, root, directory, target, detail, controls, rows, files,
            owner=ownership, probe=probe, signed_probe=signed_probe, passing=True)
        if native:
            expected.update(native)
            commands.extend(native.values())
            provisioning.update(native_hashes=verified, missing=[])
        require(controls.keys() == expected and 'diagnostic_failure' not in detail,
                'Unexpected Darwin controls on successful owned-root assertions')
    if warm:
        warm_captures, succeeded = replay_darwin_warm_retry(
            originals, root, directory, target, detail, controls, rows, argv, files)
        require(succeeded, 'Owned root assertions require a successful Darwin warm retry')
        require(interval(signed_probe)[1] <= interval(probe)[0],
                'Darwin cold probe ran before signed Node profile verification')
        commands.extend(warm_captures)
        preflight = warm_captures[-1]
        provisioning['warm_retry'] = {name: controls[name]['logs'] for name in DARWIN_WARM_CONTROLS}
    else:
        commands.append(probe)
        output, errors = replay_control(originals, probe, root, directory / 'root-probe', target, argv, files)
        require(not errors and matches_root_probe(output, privilege), 'Native root provisioning probe differs')
    require(all(interval(preflight)[1] <= interval(row['command'])[0] for row in rows.values()),
            'Owned root assertions ran before runtime provisioning preflight')
    if provisioning is not None:
        require(hashes is None or interval(hashes)[1] <= interval(ownership)[0],
                'Darwin source hashes must precede cache ownership')
        require(interval(ownership)[1] <= interval(probe)[0], 'Darwin cache ownership must precede the provisioning probe')
        provisioning['cache_ownership'] = ownership['logs']
        provisioning['root_probe'] = probe['logs']
    return commands, provisioning


def replay_namespace_rejection(originals, command, root, work, target, argv, files):
    from m3_native_matrix import (check_command, check_invocation, preflight_complete_capture,
                                  preflight_regular_capture, verify_bounded_leader_exit)

    require(command['argv'] == argv and command['cwd'] == str(work)
            and type(command['exit_code']) is int and command['exit_code'] != 0
            and command['timeout_seconds'] == TIMEOUT and command['max_output_bytes'] == LIMIT,
            'Linux privileged fallback requires an actual namespace rejection')
    check_control_cwd(originals, command, root, work, target, files)
    preflight_regular_capture(originals, root, originals.path(str(root)), work, command, target, LIMIT)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, work)
    check_command(originals, command, passed=True)
    preflight_complete_capture(command)
    verify_bounded_leader_exit(command, 'User namespace preflight')


def verify_linux_runtime(originals, root, directory, target, detail, commands, files):
    row = detail['dependencies']
    commands.append(row)
    node = directory / 'oracle/node'
    data, errors = replay_control(originals, row, root, directory / 'dependencies', target, [LINUX_LDD, str(node)], files)
    require(not errors and set(linux_runtime(data)) == detail['runtime'].keys(), 'ELF dependency inspection differs')
    for name, item in detail['runtime'].items():
        source = record_path(item['source']['path'])
        require(source.is_absolute() and source.parts[1] in ('lib', 'lib64', 'usr') and
                (source.parts[1] != 'usr' or len(source.parts) > 3 and source.parts[2] in ('lib', 'lib64')),
                'ELF dependency source is not a system library: ' + name)


def replay_darwin_ownership(originals, root, directory, target, detail, controls, files):
    runtime = detail['runtime']
    names = runtime.keys() - {DYLD}
    members = detail.get('cache_ownership', {})
    require(members.keys() == names, 'Missing Darwin cache ownership observations')
    for member in runtime.values():
        source = member['source_ownership']
        require(type(source['uid']) is int and source['uid'] == 0 and
                type(source['flags']) is int and source['flags'] >= 0,
                'Darwin runtime source ownership differs')
    work = directory / DARWIN_OWNER
    interrupted = detail.get('unretired_root_command') == str(work)
    inodes = set()
    for member in members.values():
        before = member['before']
        require(before.keys() == {'uid', 'flags', 'device', 'inode'} and
                all(type(value) is int and value >= 0 for value in before.values()) and
                before['uid'] == detail['privilege']['uid'], 'Darwin cache ownership source differs')
        after = member.get('after')
        require((after is None if interrupted else isinstance(after, dict) and
                 all(type(value) is int for value in after.values()) and after == {**before, 'uid': 0}),
                'Darwin cache ownership transfer differs')
        inodes.add((before['device'], before['inode']))
    require(len(inodes) == len(names), 'Darwin cache inputs must have distinct copied inodes')
    command = controls[DARWIN_OWNER]
    argv = darwin_owner_argv(directory / 'product', names)
    if interrupted:
        replay_observed_command(originals, command, root, work, target, argv, files, control=True)
    else:
        require(replay_control(originals, command, root, work, target, argv, files) == (b'', b''),
                'Darwin cache ownership setup must finish silently')
    return command


def replay_darwin_native_hashes(originals, root, directory, target, detail, controls, rows, files, *,
                                owner, probe, signed_probe, passing):
    commands = {phase: controls[name] for phase, name in DARWIN_NATIVE_HASHES.items() if name in controls}
    if not commands and 'native_runtime_copies' not in detail:
        return {}, {}
    copies = detail['native_runtime_copies']
    runtime = detail['runtime']
    names = runtime.keys() - detail['retained_runtime'].keys()
    require(names and 'before' in commands and copies.keys() == commands.keys(),
            'Darwin native bootstrap observation inventory differs')
    require(not passing or commands.keys() == DARWIN_NATIVE_HASHES.keys(),
            'Successful owned-root assertions require both Darwin native bootstrap hash phases')

    before = commands['before']
    require(max(interval(owner)[1], interval(signed_probe)[1]) <= interval(before)[0]
            and (probe is None or interval(before)[1] <= interval(probe)[0]),
            'Darwin native bootstrap hashes must follow ownership and precede provisioning')
    if 'after' in commands:
        after = commands['after']
        require(all('command' in row and interval(row['command'])[1] <= interval(after)[0] for row in rows.values())
                and rows.keys() == set(SIDES) and copies['after'] == copies['before'],
                'Darwin native bootstrap after hashes require both owned-root assertions and unchanged copies')

    verified = {}
    collector_sha256 = identity(originals.product_checkout / COLLECTOR)['sha256']
    for phase, command in commands.items():
        members = copies[phase]
        require(members.keys() == names, 'Darwin native bootstrap copy inventory differs')
        inodes = set()
        for name, sides in members.items():
            require(sides.keys() == set(SIDES), 'Darwin native bootstrap copy sides differ')
            for copy in sides.values():
                require(copy.keys() == {'uid', 'flags', 'device', 'inode'}
                        and all(type(value) is int and value >= 0 for value in copy.values())
                        and min(copy['device'], copy['inode']) > 0, 'Darwin native bootstrap copy identity differs')
            staged = sides['product']
            require(staged == sides['oracle'] and (staged['uid'] == detail['privilege']['uid'] if name == DYLD else
                    staged == detail['cache_ownership'][name]['after']), 'Darwin native bootstrap copy identity differs')
            inodes.add((staged['device'], staged['inode']))
        require(len(inodes) == len(names), 'Darwin native bootstrap inputs must have distinct copied inodes')

        argv, expected = darwin_native_hash_input(runtime, names, phase)
        work = directory / DARWIN_NATIVE_HASHES[phase]
        budget = darwin_native_timeout(target, phase, collector_sha256=collector_sha256)
        replay_observed_command(originals, command, root, work, target, argv, files,
                                control=True, timeout=budget)
        if command['supervisor_reason'] is not None:
            replay_interrupted_darwin_cleanup(originals, command)
        require(sum(ref['size_bytes'] for ref in command['logs'].values()) <= LIMIT,
                'Darwin native bootstrap hash capture exceeds its output budget')
        output, errors = (originals.file(command['logs'][stream]).read_bytes() for stream in ('stdout', 'stderr'))
        succeeded = command['exit_code'] == 0 and clean_capture(command) and output == expected and not errors
        require(succeeded or (not passing and (phase == 'after' or probe is None)),
                'Darwin native bootstrap hashes differ: ' + phase)
        if succeeded:
            verified[phase] = command['logs']
    return {DARWIN_NATIVE_HASHES[phase]: command for phase, command in commands.items()}, verified


def verify_darwin_runtime(originals, root, directory, target, detail, controls, files, *, retired=True,
                          partial_retention=False, allow_failed_hash=False):
    from m3_native_matrix import mutation_tree_entries, owned_directory

    source_directory = detail['cache_source_directory']
    require(source_directory in DARWIN_CACHE_DIRECTORIES,
            'Darwin native shared cache is outside the system runtime directories')
    runtime = detail['runtime']
    require(DYLD in runtime and 1 < len(runtime) <= 64, 'Missing Darwin dyld or native cache members')
    sizes = []
    for name, row in runtime.items():
        if name != DYLD:
            path = PurePosixPath(name)
            require(str(path.parent) == CACHE_DIRECTORY and darwin_cache_name(path.name, target)
                    and row['source']['path'] == source_directory + '/' + path.name,
                    'Darwin native cache member differs')
        else:
            require(row['source']['path'] in DARWIN_DYLD_SOURCES, 'Darwin dyld source differs from the system loader')
        ref = fingerprint(row['source'])
        require(re.fullmatch('[0-9a-f]{64}', ref['sha256']) and ref['size_bytes'] > 0,
                'Darwin runtime source identity must include size and SHA-256')
        sizes.append(ref['size_bytes'])
        before = row['before']
        require(before.keys() == set(SIDES), 'Missing Darwin runtime copy identities')
        if retired or 'after' in row:
            require(row['after'] == before, 'Darwin runtime staging identities differ')
            require(all(fingerprint(copy) == ref for copy in row['after'].values()),
                    'Darwin runtime staging identities differ')
        for side, copied in before.items():
            require(fingerprint(copied) == ref and record_path(copied['path']) == directory / side / name.lstrip('/'),
                    'Darwin runtime staging identities differ')
    require(0 < sum(sizes) <= DARWIN_CACHE_LIMIT and
            any('.' not in PurePosixPath(name).name for name in runtime if name != DYLD),
            'Darwin runtime copy budget or base cache proof differs')
    retained = detail.get('retained_runtime', {})
    command = controls.get(DARWIN_HASH)
    observed = {'retained': retained, 'missing': sorted(runtime.keys() - retained.keys())}
    if 'retained_runtime' not in detail:
        require(retired and command is None, 'Darwin source hashes do not bind retained runtime bytes')
        return observed, None
    names = darwin_custody_names(runtime)
    if partial_retention:
        require(command is None and retained.keys() == set(names[:len(retained)]),
                'Darwin retained runtime source inventory differs')
    else:
        require(retained.keys() == set(names) and (command is not None) == bool(names),
                'Darwin retained runtime source inventory differs')
    raw = directory / DARWIN_INPUTS
    local_root = originals.path(str(root))
    raw_exists = any(path.name.casefold() == DARWIN_INPUTS
                     for path in owned_directory(originals, root, local_root, directory).iterdir())
    if not retained and not raw_exists:
        return observed, None
    local = owned_directory(originals, root, local_root, raw)
    occupied = {name.lstrip('/') for name in retained}
    if partial_retention:
        remaining = names[len(retained):len(retained) + 1]
        verify_partial_copy_tree(local, occupied, [name.lstrip('/') for name in remaining],
                                 'Unexpected retained Darwin runtime member')
    else:
        require(mutation_tree_entries(local).keys() == occupied | tree_parents(occupied),
                'Unexpected retained Darwin runtime member')
    replay_retained_darwin_inputs(originals, directory, local, target, runtime, retained, files)
    if command is None:
        return observed, None
    argv = darwin_hash_argv(runtime, names)
    cwd = directory / DARWIN_HASH
    # Collection records the attempt and proceeds to ownership regardless of the hash exit.
    if allow_failed_hash and (command['exit_code'] != 0 or command['supervisor_reason'] is not None):
        replay_observed_command(originals, command, root, cwd, target, argv, files, control=True)
        require(sum(ref['size_bytes'] for ref in command['logs'].values()) <= LIMIT,
                'Darwin source hash capture exceeds its output budget')
        return observed, command
    output, stderr = replay_control(originals, command, root, cwd, target, argv, files)
    expected = ''.join(f"{runtime[name]['source']['sha256']}  {runtime[name]['source']['path']}\n"
                       for name in names).encode('ascii')
    require(output == expected and not stderr, 'Darwin system source hash observation differs')
    observed['source_hashes'] = command['logs']
    return observed, command


def replay_retained_darwin_inputs(originals, directory, local, target, runtime, retained, files):
    for name, ref in retained.items():
        path = PurePosixPath(name)
        require(name == str(path) and (name == DYLD or
                str(path.parent) == CACHE_DIRECTORY and darwin_cache_name(path.name, target)) and
                fingerprint(ref) == fingerprint(runtime[name]['source']), 'Darwin retained input identity differs')
        leaf = path.relative_to('/')
        read_leaf(originals, ref, directory / DARWIN_INPUTS / leaf, local / leaf, files, DARWIN_CUSTODY_LIMIT)
