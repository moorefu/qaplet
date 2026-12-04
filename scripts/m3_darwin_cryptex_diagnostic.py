# SPDX-License-Identifier: MIT
"""Collect hosted Darwin bootstrap observations after the owned-root lane fails."""
import argparse
from contextlib import nullcontext
import hashlib
from itertools import islice
import os
from pathlib import Path
import plistlib
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import time
from xml.parsers.expat import ExpatError

import m3_cjs_root_metadata as root_case
import m3_darwin_native_exit as native_exit
import node_oracle
from startup import ci_facts
from workflow_support import parse_evidence_json, write_json


RUNNERS = {'darwin-arm64': 'macos-15', 'darwin-x64': 'macos-15-intel'}
PREBOOT = Path('/System/Volumes/Preboot')
CRYPTEX = PREBOOT / 'Cryptexes/OS'
CACHE = root_case.CACHE_DIRECTORY.lstrip('/')
DYLD = root_case.DYLD.lstrip('/')
SF_RESTRICTED = 0x80000
HDIUTIL = '/usr/bin/hdiutil'
DISKUTIL = '/usr/sbin/diskutil'
MOUNT_APFS = '/sbin/mount_apfs'
DEVICE = r'/dev/disk[0-9]+(?:s[0-9]+)*'
UUID = r'[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}'
IMAGE_LIMIT = 8 << 30
# The 18-minute workflow step leaves one minute for setup and report delivery.
WORK_SECONDS = 10 * 60
CLEANUP_SECONDS = 7 * 60
# Allow for the supervisor's final process-group scans and leader wait.
COMMAND_RESERVE_SECONDS = 11
DETACH_RETRY_SECONDS = 125
NATIVE_OBSERVER_PATH = 'scripts/m3_darwin_native_exit.py'
NATIVE_OBSERVER_LIMIT = 32 << 10
# Hex doubles the maximum XNU buffer. Keep the receipt below the capture limit.
NATIVE_EXIT_RECEIPT_LIMIT = 1024 + 2 * native_exit.OS_REASON_BUFFER_MAX_SIZE
# XNU-11417.140.69 osfmk/kern/kcdata.h and osfmk/kern/kern_cdata.c.
KCDATA_ITEM = struct.Struct('<IIQ')
KCDATA_BUFFER_BEGIN_OS_REASON = 0x53A20900
KCDATA_TYPE_BUFFER_END = 0xF19158ED
KCDATA_FLAGS_STRUCT_HAS_PADDING = 0x80
KCDATA_FLAGS_STRUCT_PADDING_MASK = 0xF
EXIT_REASON_USER_DESC = 0x1002
EXIT_REASON_USER_DESC_MAX_LEN = 1024
SIGNATURE_CONTROL_SECONDS = 10
APPLE_DEVELOPER_TOOLS = Path('/Library/Developer/CommandLineTools')
OBSERVER_ENV = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def remaining(deadline, reserve=0):
    seconds = deadline - time.monotonic() - reserve
    if seconds <= 0:
        raise TimeoutError('Darwin Cryptex diagnostic deadline exhausted')
    return seconds


def open_installed_image(path, flags):
    parts = Path(path).relative_to(PREBOOT).parts
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open(PREBOOT, directory_flags)
    try:
        for part in parts[:-1]:
            child = os.open(part, directory_flags, dir_fd=directory)
            os.close(directory)
            directory = child
        return os.open(parts[-1], flags | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    finally:
        os.close(directory)


def bounded_identity(path, deadline, *, copy_to=None, expected=None, opener=None):
    value = hashlib.sha256()
    destination = copy_to.open('xb') if copy_to is not None else nullcontext()
    if expected is not None and opener is None:
        opener = open_installed_image
    size = 0
    with destination as target, open(path, 'rb', opener=opener) as source:
        if expected is not None:
            require(stat_snapshot(os.fstat(source.fileno())) == stat_snapshot(expected),
                    f'The file changed before reading {path}')
        while True:
            remaining(deadline)
            block = source.read(1 << 20)
            if not block:
                break
            size += len(block)
            if expected is not None:
                require(size <= expected.st_size, f'The file grew while reading {path}')
            value.update(block)
            if target is not None:
                target.write(block)
        if expected is not None:
            require(size == expected.st_size and stat_snapshot(os.fstat(source.fileno())) == stat_snapshot(expected),
                    f'The file changed while reading {path}')
    remaining(deadline)
    if expected is not None:
        return {'path': str(path), 'size_bytes': size, 'sha256': value.hexdigest()}
    return {'path': str(path.resolve()), 'size_bytes': path.stat().st_size, 'sha256': value.hexdigest()}


def read_reference(path, reference, deadline):
    require(path.is_absolute() and path.resolve(strict=True) == path and stat.S_ISREG(path.lstat().st_mode),
            f'Expected a physical regular file at {path}')
    actual = bounded_identity(path, deadline)
    require(actual == reference, f'Staged file identity changed at {path}')
    return actual


def stat_snapshot(info):
    fields = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_size', 'st_mtime_ns')
    # On Windows, which runs the collector tests, lstat and fstat can report
    # different st_ctime values even for the same file.
    change_time = None if hasattr(info, 'st_file_attributes') else info.st_ctime_ns
    return tuple(getattr(info, field) for field in fields) + (change_time, getattr(info, 'st_flags', None))


def unchanged_stat(path, original):
    return stat_snapshot(path.lstat()) == stat_snapshot(original)


def completed(command):
    return (command['timed_out'] is False and command['supervisor_reason'] is None
            and command['supervisor_cleanup']['complete'] is True)


def succeeded(command):
    return completed(command) and command['exit_code'] == 0


def stdout(command):
    return Path(command['stdout_log']).read_bytes()


def prior_failure(lane, target, report, deadline):
    lane = lane.resolve(strict=True)
    path = lane / 'lane.json'
    receipt = parse_evidence_json(path.read_bytes())
    report['lane'] = bounded_identity(path, deadline)
    require((receipt['schema'], receipt['scope'], receipt['target'], receipt['status'], receipt['formal_m3'])
            == ('qaplet-m3-ci-lane.v1', root_case.SCOPE, target, 'fail', False)
            and report['ci'] is not None and receipt['ci'] == report['ci']
            and receipt['host']['runner_label'] == report['runner'],
            'Expected the failed CommonJS owned-root lane from this hosted job')
    root_case.verify_staged_oracle_host(receipt['oracle'], receipt['host'], target)
    case = lane / root_case.CASE
    path = case / 'root-observations.json'
    report['root_observations'] = read_reference(path, receipt['root_observations'], deadline)
    observed = parse_evidence_json(path.read_bytes())
    original_captures = root_case.owned_root_captures(observed, darwin=True)
    require('unretired_root_command' not in observed['details'] and
            not root_case.unretired_captures(original_captures, darwin=True),
            'The prior owned-root process group lacks verified retirement')
    command = observed['commands']['root-probe']
    privilege = {'mode': 'sudo-drop', 'uid': os.getuid(), 'gid': os.getgid()}
    lock = node_oracle.load(node_oracle.LOCK)
    oracle = case / 'oracle'
    require(observed['status'] == 'not_run' and observed['details']['privilege'] == privilege
            and all('command' not in observed['sides'][side] for side in root_case.SIDES)
            and root_case.root_probe_argv(oracle, target, privilege, lock['flags']) == command['argv']
            and command['exit_code'] == -9 and completed(command)
            and all(command['logs'][stream]['size_bytes'] == 0 for stream in ('stdout', 'stderr')),
            'The original root probe did not record an unsupervised SIGKILL before either fixture command')
    version = observed['commands'].get('root-node-version', {})
    report['prior_root_node_version_sigkill'] = (
        version.get('argv') == [*root_case.chroot_prefix(target, privilege), str(oracle), '/node', '--version']
        and version.get('exit_code') == -9 and version.get('timed_out') is False
        and 'supervisor_reason' in version and version['supervisor_reason'] is None
        and version.get('supervisor_cleanup', {}).get('complete') is True
        and version['supervisor_cleanup'].get('group_sigkill_sent') is False
        and all(version.get('logs', {}).get(stream, {}).get('size_bytes') == 0 for stream in ('stdout', 'stderr')))
    inputs = root_case.root_payload('oracle', target, None, [], oracle / 'node')
    retained = {name: read_reference(oracle / name, observed['sides']['oracle']['after'][name], deadline)
                for name in inputs}
    oracle_ref = receipt['oracle']['executable']
    executable = Path(oracle_ref['path'])
    require(executable == lane / 'oracle/cache/executables' / target / 'node',
            'Expected the existing staged signed Node executable')
    read_reference(executable, oracle_ref, deadline)
    for name, source in inputs.items():
        expected = oracle_ref if name == 'node' else bounded_identity(source, deadline)
        require(root_case.fingerprint(retained[name]) == root_case.fingerprint(expected),
                f'The original owned-root payload differs from its staged input at {name}')
    if report['prior_root_node_version_sigkill']:
        report['prior_runtime_members'] = {
            name: root_case.fingerprint(member['source'])
            for name, member in observed['details'].get('runtime', {}).items()
        }
    return {name: oracle / name for name in inputs}, privilege, lock


def capture(output, report, name, argv, timeout=30):
    command = node_oracle.supervised(argv, output / name, timeout, OBSERVER_ENV,
                                     256 << 10, 'regular-files', cwd=output)
    report['commands'][name] = command
    return command


def native_plist(run, name, argv):
    command = run(name, argv)
    require(succeeded(command), f'{name} did not complete')
    return plistlib.loads(stdout(command))


def protected_image_directory(info, device):
    return (stat.S_ISDIR(info.st_mode) and info.st_dev == device
            and info.st_uid == 0 and not info.st_mode & 0o022)


def image_symlink_target(cryptex, alias, device, observed, *, file=False):
    link = os.readlink(alias)
    if file and (link in ('.', '..') or link.endswith(('/', '/.', '/..'))):
        observed['rejected_path_class'] = 'regular_target_directory_suffix'
        return None
    target = alias.parent / link
    if not target.is_relative_to(cryptex):
        observed['rejected_path_class'] = 'outside_cryptex'
        return None
    parts = target.relative_to(cryptex).parts
    directory = cryptex
    for index, part in enumerate(parts):
        if part == '..':
            if directory == cryptex:
                observed['rejected_path_class'] = 'above_cryptex'
                return None
            directory = directory.parent
        else:
            directory /= part
            if index == len(parts) - 1:
                continue
            try:
                info = directory.lstat()
            except OSError:
                observed.update(rejected_path_class='component_unavailable', component=str(directory))
                return None
            if not protected_image_directory(info, device):
                observed.update(rejected_path_class='unprotected_component', component=str(directory),
                                component_stat=image_stat(info))
                return None
    observed['contained_target'] = str(directory)
    return directory


def image_stat(info):
    mode = info.st_mode
    kind = {'-': 'regular', 'd': 'directory', 'l': 'symlink'}.get(stat.filemode(mode)[0], 'other')
    return {'kind': kind, 'uid': info.st_uid, 'mode': stat.S_IMODE(mode), 'device': info.st_dev}


def installed_source(cryptex, observed):
    error = 'The current boot group OS image is not a protected physical regular file'
    current = cryptex / 'current'
    selected = current / 'os.dmg'
    observed.update(selected=str(selected), canonical=None, guards={})
    guards = observed['guards']

    def guard(name, condition):
        guards[name] = bool(condition)
        require(condition, error)

    preboot = PREBOOT.lstat()
    device = preboot.st_dev
    observed['preboot_stat'] = image_stat(preboot)
    guard('physical_preboot', protected_image_directory(preboot, device) and PREBOOT.resolve(strict=True) == PREBOOT)
    group_info = cryptex.parent.lstat()
    observed['boot_group_stat'] = image_stat(group_info)
    guard('physical_boot_group', protected_image_directory(group_info, device))
    cryptex_info = cryptex.lstat()
    observed['cryptex_stat'] = image_stat(cryptex_info)
    guard('physical_cryptex', protected_image_directory(cryptex_info, device))
    current_info = current.lstat()
    observed['current_stat'] = image_stat(current_info)
    guards['current_root_owned'] = current_info.st_uid == 0
    guards['current_on_preboot'] = current_info.st_dev == device
    guard('current_alias_proven', all(guards.values()))
    directory = current
    if stat.S_ISLNK(current_info.st_mode):
        observed['current_link'] = {}
        directory = image_symlink_target(cryptex, current, device, observed['current_link'])
    guard('current_path_proven', directory is not None)
    directory_info = directory.lstat()
    observed['current_directory_stat'] = image_stat(directory_info)
    guard('protected_current_directory', protected_image_directory(directory_info, device))

    alias = directory / 'os.dmg'
    alias_info = alias.lstat()
    observed['selected_stat'] = image_stat(alias_info)
    is_link = stat.S_ISLNK(alias_info.st_mode)
    guards['selected_regular_or_symlink'] = is_link or stat.S_ISREG(alias_info.st_mode)
    guards['selected_root_owned'] = alias_info.st_uid == 0
    guards['selected_on_preboot'] = alias_info.st_dev == device
    guard('selected_alias_proven', all(guards.values()))
    source = alias
    if is_link:
        observed['selected_link'] = {}
        source = image_symlink_target(cryptex, alias, device, observed['selected_link'], file=True)
    guard('source_path_proven', source is not None)
    info = source.lstat()
    observed['source_stat'] = image_stat(info)
    if not stat.S_ISLNK(info.st_mode):
        observed['canonical'] = str(source)
    guards['source_regular'] = stat.S_ISREG(info.st_mode)
    guards['source_root_owned'] = info.st_uid == 0
    guards['source_on_preboot'] = info.st_dev == device
    guards['source_protected_mode'] = not info.st_mode & 0o022
    guards['direct_source_identity'] = is_link or stat_snapshot(alias_info) == stat_snapshot(info)
    require(all(guards.values()), error)
    # Ask the filesystem about the exact selected spelling only after proving its path.
    guards['selected_resolves_to_source'] = False
    guard('selected_resolves_to_source', stat_snapshot(selected.stat()) == stat_snapshot(info))
    return source, info, (stat_snapshot(current_info), stat_snapshot(alias_info))


def installed_image(run, work, report, deadline):
    data = native_plist(run, 'boot-volume-group', [DISKUTIL, 'info', '-plist', '/System/Volumes/Data'])
    group = data.get('APFSVolumeGroupID', '')
    require(re.fullmatch(UUID, group), 'No current APFS volume group UUID')
    directories = list(islice(PREBOOT.iterdir(), 65))
    require(len(directories) <= 64, 'The direct Preboot listing exceeds the discovery budget')
    candidates = [p / 'cryptex1' for p in directories
                  if re.fullmatch(UUID, p.name) and p.name.casefold() == group.casefold()]
    require(len(candidates) == 1, 'Expected one direct Preboot directory for the boot volume group')
    cryptex, = candidates
    observed = report['image'] = {}
    source, info, aliases = installed_source(cryptex, observed)
    work_info = work.lstat()
    guards = observed['guards']
    guards['private_workspace'] = (work.resolve(strict=True) == work and not work.is_relative_to(PREBOOT)
                                   and stat.S_ISDIR(work_info.st_mode) and work_info.st_uid == os.geteuid()
                                   and not work_info.st_mode & 0o077)
    require(guards['private_workspace'], 'Expected a physical private workspace for the OS image')
    guards['workspace_budget'] = (0 < info.st_size <= IMAGE_LIMIT
                                  and shutil.disk_usage(work).free > info.st_size + (1 << 30))
    require(guards['workspace_budget'], 'The current OS image exceeds the bounded workspace budget')
    image = work / 'os.dmg'

    def recheck(stage):
        check = observed[stage] = {}
        guards[stage] = False
        now_source, now_info, now_aliases = installed_source(cryptex, check)
        guards[stage] = now_source == source and now_aliases == aliases and stat_snapshot(now_info) == stat_snapshot(info)
        require(guards[stage], 'The installed OS image or its alias changed around the private copy')

    # Copy the complete image into scratch, preserving its internal filesystem bytes.
    recheck('before_copy')
    observed['original'] = bounded_identity(source, deadline, copy_to=image, expected=info)
    observed['owned'] = bounded_identity(image, deadline)
    recheck('after_copy')
    guards['private_copy_identity'] = root_case.fingerprint(observed['original']) == root_case.fingerprint(observed['owned'])
    require(guards['private_copy_identity'], 'The private OS image differs from the installed image')
    return image


def image_entities(run, name, image):
    info = native_plist(run, name, [HDIUTIL, 'info', '-plist'])
    matching = [item['system-entities'] for item in info['images'] if item['image-path'] == str(image)]
    require(len(matching) <= 1, 'Multiple attachments refer to the owned image')
    return matching[0] if matching else None


def devices():
    return {str(path) for path in Path('/dev').iterdir() if re.fullmatch(DEVICE, str(path))}


def owned_mount(entities, mount, baseline_devices, baseline_mount):
    require(entities is not None, 'The private image has no observed attachment')
    mounted = [entry for entry in entities if 'mount-point' in entry]
    require(len(mounted) == 1 and mounted[0]['mount-point'] == str(mount),
            'The private image did not mount at the exact owned destination')
    entries = {entry['dev-entry'] for entry in entities}
    device = mounted[0]['dev-entry']
    current = root_case.stat_identity(mount)
    require(all(re.fullmatch(DEVICE, entry) for entry in entries)
            and not entries & baseline_devices and entries <= devices()
            and mount.resolve(strict=True) == mount and current[0] != baseline_mount[0],
            'The private image does not have a distinct new mounted device')
    return {'path': str(mount), 'device': device, 'entries': sorted(entries), 'stat': current}


def mount_options(run, name, owned):
    command = run(name, ['/sbin/mount'])
    prefix = f"{owned['device']} on {owned['path']} (".encode()
    entries = [line[len(prefix):-1].split(b', ') for line in stdout(command).splitlines()
               if line.startswith(prefix) and line.endswith(b')')]
    require(succeeded(command) and len(entries) == 1, 'The registered device differs from the observed mount')
    return entries[0]


def cleanup(run, report, image, mount, baseline_devices, baseline_mount, attach, deadline):
    result = {}
    try:
        entries = image_entities(run, 'attachment-before-cleanup', image)
        if entries is None:
            require(mount.resolve(strict=True) == mount and root_case.stat_identity(mount) == baseline_mount
                    and not any(mount.iterdir()) and not devices() - baseline_devices,
                    'Cannot prove the attachment is absent')
        else:
            owned = owned_mount(entries, mount, baseline_devices, baseline_mount)
            require(report.get('mount', owned) == owned, 'The owned attachment identity changed')
            mount_options(run, 'mounted-filesystems-before-detach', owned)
            detach = run('detach', [HDIUTIL, 'detach', owned['device']])
            if (completed(detach) and detach['exit_code'] != 0
                    and b'Resource busy' in Path(detach['stderr_log']).read_bytes()):
                # XNU may retain an unreferenced shared region for two minutes.
                remaining(deadline, DETACH_RETRY_SECONDS)
                time.sleep(DETACH_RETRY_SECONDS)
                again = image_entities(run, 'attachment-before-detach-retry', image)
                require(owned_mount(again, mount, baseline_devices, baseline_mount) == owned,
                        'The owned attachment identity changed before retry')
                mount_options(run, 'mounted-filesystems-before-detach-retry', owned)
                detach = run('detach-retry', [HDIUTIL, 'detach', owned['device']])
            require(succeeded(detach), 'Normal detach did not complete')
            require(image_entities(run, 'attachment-after-cleanup', image) is None
                    and not set(owned['entries']) & devices()
                    and (not mount.exists() or root_case.stat_identity(mount) == baseline_mount),
                    'The newly attached image is still visible')
        result['attachment_absent'] = True
        require(attach is not None and type(attach.get('exit_code')) is int
                and attach.get('supervisor_cleanup', {}).get('complete') is True,
                'Attach process and group retirement are unconfirmed')
        if entries is None:
            require(completed(attach) and attach['exit_code'] != 0,
                    'The attach receipt does not confirm the observed absence')
    except (ExpatError, KeyError, OSError, TypeError, ValueError) as error:
        result.update(complete=False, reason=str(error))
    else:
        result['complete'] = True
    report['cleanup'] = result


def runtime_member(path, volume, file):
    info = path.lstat()
    require(path.resolve(strict=True) == path and info.st_dev == volume
            and (stat.S_ISREG(info.st_mode) if file else stat.S_ISDIR(info.st_mode)),
            f'Expected a physical runtime member inside its volume at {path}')
    return {'path': str(path), 'uid': info.st_uid, 'flags': info.st_flags, 'device': info.st_dev,
            'inode': info.st_ino, 'size_bytes': info.st_size}


def verify_runtime(mount, root, target, report, deadline):
    live = CRYPTEX.resolve(strict=True)
    cache, live_members = root_case.darwin_cache(target)
    actual_cache = mount / CACHE
    require(cache == live / CACHE, 'The existing cache source differs from the installed OS Cryptex')
    original_device = live.stat().st_dev
    mounted_device = mount.stat().st_dev
    runtime = report['runtime'] = {CACHE: {'original': runtime_member(cache, original_device, False),
                                          'mounted': runtime_member(actual_cache, mounted_device, False)}}
    names = [path.name for path in live_members]
    mounted_names = sorted(path.name for path in actual_cache.iterdir()
                           if root_case.darwin_cache_name(path.name, target))
    require(names == mounted_names and 0 < len(names) < 64, 'The native shared cache set is incomplete or differs')
    pairs = [(cache / name, actual_cache / name) for name in names]
    for original, attached in pairs:
        runtime[str(attached.relative_to(mount))] = {
            'original': runtime_member(original, original_device, True),
            'mounted': runtime_member(attached, mounted_device, True),
        }
    require(all(entry['uid'] == 0 for pair in runtime.values() for entry in pair.values()),
            'The original or mounted cache directory or cache member lacks UID 0')
    files = [runtime[str(path.relative_to(mount))] for _, path in pairs]
    require(all(entry['flags'] & SF_RESTRICTED
                for pair in files for entry in pair.values()),
            'The original or mounted shared cache member lacks SF_RESTRICTED')
    require(all(0 < sum(pair[side]['size_bytes'] for pair in files) <= root_case.DARWIN_CACHE_LIMIT
                for side in ('original', 'mounted')), 'The Darwin runtime exceeds the bounded digest budget')
    for pair in files:
        hash_member(pair['original'], deadline)
        hash_member(pair['mounted'], deadline)
        require(root_case.fingerprint(pair['original']) == root_case.fingerprint(pair['mounted']),
                f"The mounted runtime bytes differ at {pair['mounted']['path']}")

    original = Path(root_case.DYLD).resolve(strict=True)
    require(str(original) in root_case.DARWIN_DYLD_SOURCES, 'Unexpected original system loader path')
    loader = report['loader'] = {'original': runtime_member(original, original.stat().st_dev, True)}
    require(loader['original']['uid'] == 0 and 0 < loader['original']['size_bytes'] <= 16 << 20,
            'The original system loader ownership or size differs')
    hash_member(loader['original'], deadline)
    mounted = mount / DYLD
    alias = root / DYLD
    alias.parent.mkdir(parents=True)
    if os.path.lexists(mounted):
        loader.update(provenance='mounted', mounted=runtime_member(mounted, mounted_device, True))
        require(loader['mounted']['uid'] == 0 and loader['mounted']['size_bytes'] == loader['original']['size_bytes']
                and (loader['original']['flags'] & SF_RESTRICTED) == (loader['mounted']['flags'] & SF_RESTRICTED),
                'The mounted system loader ownership, flags or size differs')
        hash_member(loader['mounted'], deadline)
        require(root_case.fingerprint(loader['original']) == root_case.fingerprint(loader['mounted']),
                'The mounted system loader bytes differ from the live loader')
        verified_alias(alias, mounted)
    else:
        # Some OS images supply the shared cache and leave dyld on the system volume.
        # Preserve the unchanged loader bytes and identify their separate provenance.
        bounded_identity(original, deadline, copy_to=alias)
        alias.chmod(0o755)
        loader.update(provenance='copied_installed_loader', reason='mounted_loader_absent',
                      copied=runtime_member(alias, root.stat().st_dev, True))
        hash_member(loader['copied'], deadline)
        require(root_case.fingerprint(loader['original']) == root_case.fingerprint(loader['copied']),
                'The copied system loader bytes differ from the live loader')
    cache_alias = root / CACHE
    cache_alias.parent.mkdir(parents=True)
    verified_alias(cache_alias, actual_cache)


def hash_member(entry, deadline):
    path = Path(entry['path'])
    info = path.lstat()
    require(runtime_member(path, entry['device'], True) == entry,
            f'The Darwin runtime identity changed at {path}')
    entry['sha256'] = bounded_identity(path, deadline)['sha256']
    require(unchanged_stat(path, info), f'The Darwin runtime changed while hashing {path}')


def verified_alias(alias, mounted):
    # The relative alias stays inside the owned root and resolves to the mounted vnode.
    alias.symlink_to(os.path.relpath(mounted, alias.parent), target_is_directory=mounted.is_dir())
    require(alias.resolve(strict=True) == mounted and alias.samefile(mounted), f'Unexpected alias at {alias}')


def controls(run, root, target, privilege, lock, report):
    prefix = [*root_case.chroot_prefix(target, privilege), str(root)]
    command = run('root-node-version', [*prefix, '/node', '--version'])
    report['root_node_version_observed'] = version_observed(command, lock)
    if report['root_node_version_observed']:
        command = run('root-probe', root_case.root_probe_argv(root, target, privilege, lock['flags']))
        report['root_identity_observed'] = (succeeded(command)
                                            and command['logs']['stderr']['size_bytes'] == 0
                                            and parse_evidence_json(stdout(command)) == root_case.probe_result(privilege))
    if completed(command):
        true = root / 'usr/bin/true'
        true.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile('/usr/bin/true', true)
        true.chmod(0o755)
        verified = run('apple-true-signature', ['/usr/bin/codesign', '--verify', '--strict', '-R=anchor apple', str(true)])
        if succeeded(verified):
            run('host-apple-true', [str(true)])
            run('root-apple-true', [*prefix, '/usr/bin/true'])
    if not report.get('root_identity_observed'):
        for name, argv in root_case.darwin_diagnostic_argv(command, root, target, privilege):
            if name == 'root-probe-system-log':
                run(name, argv)


def version_observed(command, lock):
    return (succeeded(command) and command['logs']['stderr']['size_bytes'] == 0
            and stdout(command) == lock['version'].encode() + b'\n')


def observer_git(repo, argv, deadline, *, timeout=5):
    git = subprocess.run(['/usr/bin/git', '--no-replace-objects', '-C', str(repo), *argv],
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         env={**OBSERVER_ENV, 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null',
                              'GIT_NO_LAZY_FETCH': '1', 'GIT_ALLOW_PROTOCOL': ''},
                         timeout=min(timeout, remaining(deadline)))
    require(git.returncode == 0, 'Could not read the pinned local Git observer')
    return git.stdout


def stage_native_exit_observer(source, work, uid, commit, checks, deadline):
    checks['physical'] = source.is_absolute() and source.resolve(strict=True) == source
    require(checks['physical'], 'Expected a physical checked-in native observer path')
    original = source.lstat()
    checks['regular'] = stat.S_ISREG(original.st_mode)
    checks['bounded_size'] = 0 < original.st_size <= NATIVE_OBSERVER_LIMIT
    checks['checkout_expected_owner'] = original.st_uid in (0, uid)
    checks['checkout_non_group_world_writable'] = not original.st_mode & 0o022
    require(checks['regular'] and checks['bounded_size'], 'Expected a bounded checked-in observer file')

    def open_source(path, flags):
        return os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK)

    with open(source, 'rb', opener=open_source) as stream:
        require(stat_snapshot(os.fstat(stream.fileno())) == stat_snapshot(original),
                'The native observer source changed before reading')
        body = stream.read(NATIVE_OBSERVER_LIMIT + 1)
        require(len(body) == original.st_size
                and stat_snapshot(os.fstat(stream.fileno())) == stat_snapshot(original)
                and unchanged_stat(source, original), 'The native observer source changed while reading')

    require(isinstance(commit, str) and re.fullmatch(r'[0-9a-f]{40}', commit),
            'Expected the exact hosted Git commit for the native observer')
    repo = source.parents[1]
    checks['pinned_head'] = observer_git(repo, ['rev-parse', 'HEAD'], deadline, timeout=20) == commit.encode() + b'\n'
    require(checks['pinned_head'], 'The native observer checkout differs from the hosted Git commit')
    entry = observer_git(repo, ['ls-tree', commit, '--', NATIVE_OBSERVER_PATH], deadline)
    blob = re.fullmatch(rb'100(?:644|755) blob ([0-9a-f]{40})\t' + re.escape(NATIVE_OBSERVER_PATH.encode())
                        + rb'\n', entry)
    checks['tracked_regular'] = blob is not None
    require(checks['tracked_regular'], 'Expected a regular tracked native observer at the hosted Git commit')
    checks['exact_bytes'] = body == observer_git(repo, ['cat-file', 'blob', blob[1].decode('ascii')], deadline)
    require(checks['exact_bytes'], 'The checked-in native observer bytes differ from the hosted Git commit')

    directory = work.lstat()
    require(work.resolve(strict=True) == work and stat.S_ISDIR(directory.st_mode)
            and directory.st_uid == uid and stat.S_IMODE(directory.st_mode) == 0o700,
            'Expected a private physical native observer scratch directory')
    destination = work / source.name

    def open_copy(path, flags):
        return os.open(path, flags | os.O_NOFOLLOW, 0o400)

    with open(destination, 'xb', opener=open_copy) as stream:
        stream.write(body)
        stream.flush()
        info = os.fstat(stream.fileno())
        checks['private_copy'] = (destination.resolve(strict=True) == destination
                                  and unchanged_stat(destination, info) and stat.S_ISREG(info.st_mode)
                                  and info.st_uid == uid and stat.S_IMODE(info.st_mode) == 0o400
                                  and info.st_nlink == 1 and info.st_size == len(body))
        require(checks['private_copy'], 'Could not verify the private native observer copy')
    checks['sha256'] = hashlib.sha256(body).hexdigest()
    return destination


def hosted_observer_python(uid, checks):
    checks['python_3_13'] = sys.version_info[:2] == (3, 13)
    candidate = Path(sys.executable)
    try:
        python = candidate.resolve(strict=True)
        info = python.lstat()
    except (OSError, RuntimeError):
        checks['resolved_absolute'] = False
        return None
    checks['resolved_absolute'] = candidate.is_absolute()
    checks['regular'] = stat.S_ISREG(info.st_mode)
    checks['expected_owner'] = info.st_uid in (0, uid)
    checks['safe_mode'] = not info.st_mode & 0o6022 and bool(info.st_mode & 0o100)
    return python if all(checks.values()) else None


def protected_apple_path(path):
    for member in (path, *path.parents):
        info = member.lstat()
        file = member == path
        if (info.st_uid != 0 or info.st_mode & 0o022
                or (file and (not stat.S_ISREG(info.st_mode) or info.st_mode & 0o6000
                              or not info.st_mode & 0o100))
                or (not file and not stat.S_ISDIR(info.st_mode))):
            return False
    return True


def stock_observer_python(checks, deadline):
    expected = APPLE_DEVELOPER_TOOLS / 'usr/bin/python3'
    checks['fixed_developer_path'] = str(expected)
    python = expected.resolve(strict=True)
    checks['resolved_interpreter'] = str(python)
    checks['confined_to_developer_tools'] = APPLE_DEVELOPER_TOOLS in python.parents
    require(checks['confined_to_developer_tools'], 'The Apple developer Python resolves outside Command Line Tools')
    checks['protected_interpreter'] = protected_apple_path(python)
    require(checks['protected_interpreter'], 'Expected physical root-owned Apple developer Python')
    signed = subprocess.run(['/usr/bin/codesign', '--verify', '--strict', '-R=anchor apple', str(python)],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            env=OBSERVER_ENV, timeout=min(5, remaining(deadline)))
    checks['apple_signature'] = signed.returncode == 0
    require(checks['apple_signature'], 'The protected developer Python lacks a valid Apple signature')
    return python


def stage_native_exit_runtime(root, target, privilege, run_control, deadline, *, prior_members):
    cache, members = root_case.darwin_cache(target)
    dyld = root_case.DYLD
    sources = {dyld: Path(dyld).resolve(strict=True)}
    sources.update({root_case.CACHE_DIRECTORY + '/' + path.name: path for path in members})
    require(sources.keys() == prior_members.keys(), 'The native exit runtime membership differs from the prior root')
    snapshots = {name: source.lstat() for name, source in sources.items()}
    size = sum(info.st_size for info in snapshots.values())
    require(0 < size <= root_case.DARWIN_CACHE_LIMIT and len(sources) <= 64
            and shutil.disk_usage(root).free > size + (1 << 28),
            'The native exit runtime exceeds the bounded scratch budget')
    require(str(sources[dyld]) in root_case.DARWIN_DYLD_SOURCES
            and all(source.parent == cache and source.resolve(strict=True) == source for source in members)
            and all(stat.S_ISREG(info.st_mode) and info.st_uid == 0 for info in snapshots.values()),
            'The native exit runtime source differs from the live system files')
    cache_modes = {}
    for name, source in sources.items():
        destination = root / name.lstrip('/')
        destination.parent.mkdir(parents=True, exist_ok=True)
        original = bounded_identity(source, deadline, copy_to=destination)
        destination.chmod(0o755)
        copied = bounded_identity(destination, deadline)
        require(root_case.fingerprint(original) == prior_members[name],
                f'The native exit runtime fingerprint differs from the prior root at {name}')
        require(unchanged_stat(source, snapshots[name])
                and root_case.fingerprint(original) == root_case.fingerprint(copied),
                'The native exit runtime copy differs from its source')
        if name != dyld:
            info = destination.lstat()
            require(stat.S_ISREG(info.st_mode) and info.st_uid == privilege['uid'] and info.st_nlink == 1,
                    'Expected an owned native exit cache copy')
            cache_modes[name] = (info.st_dev, info.st_ino, info.st_mode, info.st_flags, info.st_size)

    remaining(deadline, COMMAND_RESERVE_SECONDS)
    ownership = run_control('native-exit-cache-ownership', root_case.darwin_owner_argv(root, cache_modes))
    require(succeeded(ownership) and all(ownership['logs'][stream]['size_bytes'] == 0
                                         for stream in ('stdout', 'stderr')),
            'Native exit cache ownership did not complete silently')
    for name, before in cache_modes.items():
        info = (root / name.lstrip('/')).lstat()
        require(info.st_uid == 0 and (info.st_dev, info.st_ino, info.st_mode, info.st_flags, info.st_size) == before,
                'The native exit cache copy changed during ownership setup')
    return {'files': len(sources), 'bytes': size}


def exit_reason_description(raw):
    # XNU emits a flat OS reason buffer, aligned to its 16-byte item headers.
    header_size = KCDATA_ITEM.size
    end = len(raw) - header_size
    require(len(raw) >= 2 * header_size and len(raw) % header_size == 0
            and KCDATA_ITEM.unpack_from(raw) == (KCDATA_BUFFER_BEGIN_OS_REASON, 0, KCDATA_FLAGS_STRUCT_HAS_PADDING)
            and KCDATA_ITEM.unpack_from(raw, end) == (KCDATA_TYPE_BUFFER_END, 0, 0),
            'Invalid OS reason kcdata framing')
    offset = header_size
    description = None
    seen = set()
    while offset < end:
        kind, size, flags = KCDATA_ITEM.unpack_from(raw, offset)
        offset += header_size
        padding = flags & KCDATA_FLAGS_STRUCT_PADDING_MASK
        require(0x1000 <= kind < 0x1040 and kind not in seen
                and 0 < size <= end - offset and size % header_size == 0
                and flags == (KCDATA_FLAGS_STRUCT_HAS_PADDING | padding),
                'Invalid OS reason kcdata item')
        seen.add(kind)
        body_end = offset + size
        data_end = body_end - padding
        require(not any(raw[data_end:body_end]), 'Invalid OS reason kcdata padding')
        if kind == EXIT_REASON_USER_DESC:
            data = raw[offset:data_end]
            text, nul, trailing = data.partition(b'\0')
            require(0 < len(data) <= EXIT_REASON_USER_DESC_MAX_LEN and text and nul and not any(trailing),
                    'Invalid OS reason kcdata description')
            description = text.decode('utf-8')
        offset = body_end
    return description


def read_native_exit(command, privilege):
    def integer(value, minimum, limit):
        return type(value) is int and minimum <= value < limit

    def short_result(value, size):
        return (isinstance(value, dict) and value.keys() == {'returned_bytes', 'errno'}
                and integer(value['returned_bytes'], 0, size) and integer(value['errno'], 0, 1 << 31))

    def read_payload(payload, payload_size):
        invalid = 'The native exit receipt has an invalid reason payload'
        require(isinstance(payload, dict) and payload_size > 0, invalid)
        status = payload.get('status')
        if payload_size > native_exit.OS_REASON_BUFFER_MAX_SIZE:
            require(payload == {'status': 'size-out-of-range'}, invalid)
        elif status in ('unsupported-abi', 'metadata-mismatch'):
            require(payload.keys() == {'status'}, invalid)
        elif status == 'unavailable':
            require(payload.keys() == {'status', 'returned_bytes', 'errno'}
                    and integer(payload['returned_bytes'], -(1 << 31), 1 << 31)
                    and payload['returned_bytes'] != native_exit.FULL_REASON.size
                    and integer(payload['errno'], 0, 1 << 31), invalid)
        else:
            require(status == 'captured' and payload.keys() == {'status', 'kcdata_hex'}, invalid)
            encoded = payload['kcdata_hex']
            require(isinstance(encoded, str) and len(encoded) == payload_size * 2
                    and re.fullmatch(r'[0-9a-f]+', encoded), invalid)
            try:
                description = exit_reason_description(bytes.fromhex(encoded))
            except ValueError:
                payload['status'] = 'malformed'
            else:
                payload['status'] = 'description-absent' if description is None else 'parsed'
                if description is not None:
                    payload['user_description'] = description

    def credentials(values):
        return (isinstance(values, list) and len(values) == 3
                and all(integer(value, 0, 1 << 32) for value in values))

    require(type(command['exit_code']) is int and succeeded(command), 'The native exit observer did not complete')
    child_stdout, marker, raw = stdout(command).rpartition(native_exit.RECORD)
    require(marker and len(raw) <= NATIVE_EXIT_RECEIPT_LIMIT and raw.endswith(b'\n'),
            'The native exit receipt is missing or oversized')
    observation = parse_evidence_json(raw)
    fields = {'pid', 'signal', 'exit_code', 'observer_timeout', 'reason', 'identity',
              'dropped_node_image_observed', 'stdout_bytes', 'stderr_bytes'}
    require(isinstance(observation, dict) and observation.keys() == fields,
            'The native exit receipt has unexpected fields')
    pid, signum, exit_code = observation['pid'], observation['signal'], observation['exit_code']
    timed_out = observation['observer_timeout']
    dropped = observation['dropped_node_image_observed']
    # Darwin wait status carries a signal below NSIG or an eight-bit exit code.
    require(integer(pid, 1, 1 << 31) and type(timed_out) is bool and type(dropped) is bool
            and ((integer(signum, 1, 32) and exit_code is None)
                 or (signum is None and integer(exit_code, 0, 256))),
            'The native exit receipt does not identify a reaped child')

    reason, identity = observation['reason'], observation['identity']
    if timed_out:
        require(reason is None and identity is None and not dropped,
                'The native exit receipt attributes an observer-induced timeout')
    else:
        widths = {'namespace': 32, 'code': 64, 'flags': 64, 'payload_size': 32}
        kernel_reason = (isinstance(reason, dict) and reason.keys() - {'payload'} == widths.keys()
                         and all(integer(reason[key], 0, 1 << bits) for key, bits in widths.items()))
        require(kernel_reason or short_result(reason, native_exit.BASIC_REASON.size),
                'The native exit receipt has an invalid reason')
        if kernel_reason and (reason['payload_size'] > 0 or 'payload' in reason):
            read_payload(reason.get('payload'), reason['payload_size'])
        child_identity = (isinstance(identity, dict) and identity.keys() == {'pid', 'ppid', 'node_name', 'uids', 'gids'}
                          and type(identity['pid']) is int and identity['pid'] == pid
                          and integer(identity['ppid'], 1, 1 << 31) and identity['ppid'] != pid
                          and type(identity['node_name']) is bool
                          and credentials(identity['uids']) and credentials(identity['gids']))
        require(child_identity or short_result(identity, native_exit.SHORT_BSD_INFO.size),
                'The native exit receipt has an invalid child identity')
        require(not dropped or (child_identity and identity['node_name']
                                and identity['uids'] == [privilege['uid']] * 3
                                and identity['gids'] == [privilege['gid']] * 3),
                'The native exit receipt does not support the dropped Node image observation')

    stdout_bytes, stderr_bytes = observation['stdout_bytes'], observation['stderr_bytes']
    require(type(stdout_bytes) is int and len(child_stdout) == stdout_bytes
            and type(stderr_bytes) is int and Path(command['stderr_log']).stat().st_size == stderr_bytes,
            'The native exit receipt does not match the captured stream boundary')
    silent = not timed_out and signum == 9 and not stdout_bytes and not stderr_bytes
    observation.update(silent_sigkill=silent, same_silent_sigkill=silent and dropped)
    return observation


def native_exit_node_identity(path, reference, deadline):
    root = path.parent
    root_identity = root_case.stat_identity(root)
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and path.resolve(strict=True) == path,
            'Expected the physical staged Node executable')

    def open_node(name, flags):
        return os.open(name, flags | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))

    identity = bounded_identity(path, deadline, expected=info, opener=open_node)
    require(identity == reference and unchanged_stat(path, info) and root_case.stat_identity(root) == root_identity,
            'The staged Node bytes, vnode or root changed while reading')
    return dict(identity, root_device=root_identity[0], root_inode=root_identity[1],
                device=info.st_dev, inode=info.st_ino, mode=info.st_mode, uid=info.st_uid,
                gid=info.st_gid, mtime_ns=info.st_mtime_ns, ctime_ns=info.st_ctime_ns,
                flags=getattr(info, 'st_flags', None))


def signature_rejection(command, child, privilege):
    # XNU: OS_REASON_CODESIGNING / CODESIGNING_EXIT_REASON_TASKGATED_INVALID_SIG.
    # The exec can fail before the kernel records the new image name.
    reason, identity = child['reason'] or {}, child['identity'] or {}
    return (child['silent_sigkill'] and command['supervisor_cleanup'].get('group_sigkill_sent') is False
            and (reason.get('namespace'), reason.get('code')) == (3, 1)
            and identity.get('uids') == [privilege['uid']] * 3
            and identity.get('gids') == [privilege['gid']] * 3)


def native_exit_signature_controls(run_control, run_observer, root, target, privilege, lock,
                                   staged, initial, report, deadline):
    node = root / 'node'
    identities = report['node_identity'] = {'before_cold': initial}

    def check_node(phase):
        identity = identities[phase] = native_exit_node_identity(node, staged['node'], deadline)
        require(identity == initial, f'The staged Node vnode changed at {phase}')
        remaining(deadline, COMMAND_RESERVE_SECONDS)

    check_node('after_cold')
    command = run_control('native-exit-node-signature',
                          ['/usr/bin/codesign', '--verify', '--strict', str(node)], SIGNATURE_CONTROL_SECONDS)
    check_node('after_codesign')
    report['signature_verified'] = succeeded(command)
    if not report['signature_verified']:
        return

    command = run_control('native-exit-host-node-version', [str(node), '--version'], SIGNATURE_CONTROL_SECONDS)
    check_node('after_host_version')
    report['host_version_observed'] = version_observed(command, lock)
    if not report['host_version_observed']:
        return

    command, child = run_observer('native-exit-observer-retry')
    report['retry_child'] = child
    check_node('after_retry')
    report['retry_signature_rejection'] = signature_rejection(command, child, privilege)
    child_stdout, _, _ = stdout(command).rpartition(native_exit.RECORD)
    report['root_version_observed'] = (
        command['supervisor_cleanup'].get('group_sigkill_sent') is False
        and not child['observer_timeout'] and child['exit_code'] == 0 and child['dropped_node_image_observed']
        and child['stderr_bytes'] == 0 and child_stdout == lock['version'].encode() + b'\n')
    if report['root_version_observed']:
        for name, reference in staged.items():
            if name != 'node':
                read_reference(root / name, reference, deadline)
        remaining(deadline, COMMAND_RESERVE_SECONDS)
        probe = run_control('native-exit-root-probe', root_case.root_probe_argv(root, target, privilege, lock['flags']),
                            SIGNATURE_CONTROL_SECONDS)
        check_node('after_root_probe')
        for name, reference in staged.items():
            if name != 'node':
                read_reference(root / name, reference, deadline)
        report['root_identity_observed'] = (
            succeeded(probe) and probe['supervisor_cleanup'].get('group_sigkill_sent') is False
            and probe['logs']['stderr']['size_bytes'] == 0
            and parse_evidence_json(stdout(probe)) == root_case.probe_result(privilege))


def live_apfs_eligible(image):
    if image.get('guards') != {'physical_preboot': True, 'physical_boot_group': False}:
        return False
    group = image['boot_group_stat']
    return (group['kind'] == 'directory' and group['device'] == image['preboot_stat']['device']
            and (group['uid'] != 0 or bool(group['mode'] & 0o022)))


def live_cryptex_path():
    def protected_parents(path):
        for directory in reversed(path.parents):
            info = directory.lstat()
            require(protected_image_directory(info, info.st_dev), 'Unprotected live OS Cryptex ancestry')

    protected_parents(CRYPTEX)
    info = CRYPTEX.lstat()
    if not stat.S_ISLNK(info.st_mode):
        return CRYPTEX
    require(info.st_uid == 0, 'The live OS Cryptex alias lacks UID 0')
    link = os.readlink(CRYPTEX)
    known = [Path(path) for path in root_case.CRYPTEX_PREFIXES if Path(path) != CRYPTEX]
    matches = [path for path in known if link in (str(path), os.path.relpath(path, CRYPTEX.parent))]
    require(len(matches) == 1, 'The live OS Cryptex alias did not name an exact system path')
    live, = matches
    protected_parents(live)
    require(not stat.S_ISLNK(live.lstat().st_mode), 'Unexpected chained live OS Cryptex alias')
    return live


def native_mount_rows(run, name):
    # Darwin mount without operands reports the kernel's mounted filesystem list.
    command = run(name, ['/sbin/mount'])
    require(succeeded(command), 'The native mount table did not complete')
    rows = []
    for line in stdout(command).splitlines():
        fields, suffix, options = line.rpartition(b' (')
        source, on, target = fields.partition(b' on ')
        spelling = os.fsdecode(target)
        path = Path(spelling)
        require(on and b' on ' not in target and suffix and options.endswith(b')') and path.is_absolute()
                and str(path) == spelling and '..' not in path.parts,
                'Unrecognized native mount table entry')
        rows.append((os.fsdecode(source), path, os.fsdecode(options[:-1]).split(', ')))
    require(rows, 'The native mount table was empty')
    return rows


def apfs_mount_identity(row, parent_device):
    source, path, options = row
    require(options[0] == 'apfs' and 'read-only' in options
            and not {'noowners', 'snapshot', 'union', 'fskit'}.intersection(options)
            and not any(option.startswith('mounted by ') for option in options)
            and re.fullmatch(DEVICE, source), 'Expected a root-mounted read-only APFS volume and native device')
    device = Path(source)
    disk = device.lstat()
    require(stat.S_ISBLK(disk.st_mode) and disk.st_uid == 0 and disk.st_rdev > 0
            and not disk.st_mode & 0o022 and device.resolve(strict=True) == device,
            'The live APFS source is not a physical root-owned block device')
    info = path.lstat()
    require(protected_image_directory(info, info.st_dev) and info.st_dev != parent_device
            and path.resolve(strict=True) == path, 'The exact mount root is not a physical root-owned volume')
    vfs_flags = os.statvfs(path).f_flag
    require(vfs_flags & os.ST_RDONLY and unchanged_stat(path, info) and unchanged_stat(device, disk),
            'The physical APFS mount is writable or changed during observation')
    return {'path': str(path), 'device': source, 'options': options, 'mount_uid': 0,
            'stat': stat_snapshot(info), 'statvfs_flags': vfs_flags,
            'block_device': {'kind': 'block', 'stat': stat_snapshot(disk), 'rdev': disk.st_rdev}}


def diagnose_live_apfs(run, args, work, root, payload, privilege, lock, report, work_deadline,
                       *, run_control, require_control_retirement):
    reason = 'live_apfs_source_unproven'
    detail = report['live_apfs'] = {}
    mount = root / CRYPTEX.relative_to('/')
    native_cryptex_targets = {Path(path) for path in root_case.CRYPTEX_PREFIXES}

    def workspace_mounts(rows):
        return [row for row in rows if row[1].is_relative_to(work) or row[0] == str(mount)]

    def empty_workspace_table(stage):
        report['cleanup'] = {'complete': False, 'reason': 'An empty private mount namespace is unproven'}
        rows = native_mount_rows(run, 'live-apfs-' + stage)
        if workspace_mounts(rows):
            message = 'An existing mount overlaps the private workspace'
            report['cleanup']['reason'] = message
            raise ValueError(message)
        detail['native_cryptex_os_mount_absent'] = (detail.get('native_cryptex_os_mount_absent', True)
                                                   and all(path not in native_cryptex_targets for _, path, _ in rows))
        del report['cleanup']
        return rows

    try:
        empty_workspace_table('before-destination')
        live_path = live_cryptex_path()
        try:
            work_info = work.lstat()
            require(work.resolve(strict=True) == work and not work.is_relative_to(PREBOOT)
                    and stat.S_ISDIR(work_info.st_mode) and work_info.st_uid == privilege['uid']
                    and not work_info.st_mode & 0o077,
                    'Expected a physical private workspace for the live APFS diagnostic')

            def private_directory(directory):
                info = directory.lstat()
                require(stat.S_ISDIR(info.st_mode) and info.st_dev == work_info.st_dev
                        and info.st_uid == privilege['uid'] and not info.st_mode & 0o022,
                        'Unprotected private APFS destination ancestry')
                return (info.st_dev, info.st_ino, info.st_mode, info.st_uid)

            def private_ancestry():
                return [private_directory(path) for path in reversed(mount.parents) if path.is_relative_to(work)]

            directory = root
            for part in mount.relative_to(root).parts:
                private_directory(directory)
                directory /= part
                directory.mkdir(mode=0o700)
            baseline = mount.lstat()
            ancestors = private_ancestry()
        finally:
            before = empty_workspace_table('before')

        def private_empty():
            return (private_ancestry() == ancestors
                    and mount.resolve(strict=True) == mount and stat.S_ISDIR(baseline.st_mode)
                    and baseline.st_dev == work_info.st_dev and baseline.st_uid == privilege['uid']
                    and unchanged_stat(mount, baseline) and not any(mount.iterdir()))

        def inspect(read, stage, *, rows=None, expected_live=None):
            if rows is None:
                rows = native_mount_rows(read, 'live-apfs-' + stage)
            scoped = workspace_mounts(rows)
            require(private_ancestry() == ancestors and len(scoped) <= 1
                    and all(row[1] == mount and row[0] != str(mount) for row in scoped),
                    'Unexpected mount or ancestry inside the private workspace')

            observation = detail[stage] = {}
            current = None
            try:
                exact = [row for row in rows if row[1] == live_path]
                require(live_cryptex_path() == live_path and len(exact) == 1,
                        'The kernel did not identify one exact live OS Cryptex mount')
                current = apfs_mount_identity(exact[0], live_path.parent.lstat().st_dev)
            except (OSError, ValueError) as error:
                if expected_live is None:
                    raise
                observation['live_error'] = str(error)
            observation['live'] = current

            reference = current if expected_live is None else expected_live
            if any(row[0] == reference['device'] and row[1] not in (live_path, mount) for row in rows):
                message = 'The live APFS device has an unexpected mount destination'
                require(expected_live is not None and report.get('mount') is not None, message)
                observation['live_error'] = message
                current = None
            owned = None
            if scoped:
                require(scoped[0][0] == reference['device'] and 'nobrowse' in scoped[0][2],
                        'The private mount does not identify the expected APFS device and options')
                owned = apfs_mount_identity(scoped[0], baseline.st_dev)
                require(owned['block_device'] == reference['block_device'] and owned['stat'][1] == reference['stat'][1],
                        'The private mount does not identify the same volume root as the live Cryptex')
            observation['private'] = owned
            return current, owned

        live, owned = inspect(run, 'before', rows=before)
        require(owned is None and private_empty(), 'Expected a fresh empty physical live APFS destination')
        detail['destination'] = {'path': str(mount), 'unmounted_stat': stat_snapshot(baseline)}
        reason = 'live_apfs_mount_unproven'
        report['cleanup'] = {'complete': False, 'reason': 'Live APFS cleanup has not been observed'}
        attach = None
        try:
            argv = ['/usr/bin/sudo', '-n', '--', MOUNT_APFS, '-o', 'rdonly,nobrowse,nofollow',
                    live['device'], str(mount)]
            attach = run('mount-live-apfs', argv, 150)
            current, owned = inspect(run, 'after')
            require(current == live, 'The original live OS Cryptex mount changed')
            require(succeeded(attach), 'The native read-only APFS mount did not complete')
            require(owned is not None, 'The private read-only APFS mount is absent')
            report['mount'] = owned
            reason = 'mounted_runtime_unproven'
            verify_runtime(mount, root, args.target, report, work_deadline)
            require(inspect(run, 'after-runtime') == (live, owned),
                    'The live or private mount changed while verifying the runtime')
            reason = 'control_evidence_invalid'
            controls(run_control, root, args.target, privilege, lock, report)
            for name, reference in payload.items():
                read_reference(root / name, reference, work_deadline)
            require(inspect(run, 'after-controls') == (live, owned),
                    'The live or private mount changed while running the controls')
            report.update(status='observed', reason=None)
        finally:
            cleanup_deadline = min(time.monotonic(), work_deadline) + CLEANUP_SECONDS

            def run_cleanup(name, argv, timeout=30):
                return run(name, argv, timeout, deadline=cleanup_deadline)

            result = {}
            try:
                require_control_retirement()
                current, owned = inspect(run_cleanup, 'before-cleanup', expected_live=live)
                result['original_live_unchanged'] = current == live
                require(attach is not None and type(attach.get('exit_code')) is int
                        and attach.get('supervisor_cleanup', {}).get('complete') is True,
                        'Mount process and group retirement are unconfirmed')
                if owned is None:
                    require(private_empty() and completed(attach) and attach['exit_code'] != 0,
                            'The mount receipt does not confirm the observed absence')
                else:
                    pinned = report.get('mount')
                    # A previously proven private mount can be retired if the separate live view is lost.
                    require((pinned is None and current == live) or pinned == owned,
                            'The private mount identity is not proven for cleanup')
                    unmount = ['/usr/bin/sudo', '-n', '--', '/sbin/umount', str(mount)]
                    detached = run_cleanup('unmount-live-apfs', unmount)
                    if (completed(detached) and detached['exit_code'] != 0
                            and b'Resource busy' in Path(detached['stderr_log']).read_bytes()):
                        remaining(cleanup_deadline, DETACH_RETRY_SECONDS)
                        time.sleep(DETACH_RETRY_SECONDS)
                        retry = inspect(run_cleanup, 'before-cleanup-retry', expected_live=live)
                        result['original_live_unchanged'] &= retry[0] == live
                        require(retry[1] == owned and (pinned == owned or result['original_live_unchanged']),
                                'The live or private mount changed before normal unmount retry')
                        detached = run_cleanup('unmount-live-apfs-retry', unmount)
                    require(succeeded(detached), 'Normal unmount of the private APFS path did not complete')
                current, residue = inspect(run_cleanup, 'after-cleanup', expected_live=live)
                result['original_live_unchanged'] &= current == live
                require(residue is None and private_empty(), 'The restored empty private directory could not be proven')
                result['attachment_absent'] = True
                require(result['original_live_unchanged'], 'The original live OS Cryptex mount is unproven')
                result['complete'] = True
            except (KeyError, OSError, TypeError, ValueError) as error:
                result.update(complete=False, reason=str(error))
            report['cleanup'] = result
    except (KeyError, OSError, TypeError, ValueError) as error:
        report['reason'] = {'code': reason, 'detail': str(error)}


def collect(args, output, report):
    work_deadline = time.monotonic() + WORK_SECONDS
    reason = 'unsupported_runner'
    work = None
    control_retirement_error = None
    try:
        require(RUNNERS.get(args.target) == args.runner, 'Expected a matching Darwin target and macOS 15 runner')
        host = node_oracle.measured_host()
        node_oracle.require_native_host(host, args.target)
        report['host'] = host
        report['ci'] = ci_facts()
        reason = 'prior_sigkill_unproven'
        inputs, privilege, lock = prior_failure(args.lane, args.target, report, work_deadline)

        def run(name, argv, timeout=30, *, deadline=work_deadline):
            return capture(output, report, name, argv, min(timeout, remaining(deadline, COMMAND_RESERVE_SECONDS)))

        def run_control(name, argv, timeout=30):
            nonlocal control_retirement_error
            # Capture may raise after launching a process that uses the private root.
            control_retirement_error = f'{name} process and group retirement are unconfirmed'
            command = run(name, argv, timeout)
            receipt = command.get('supervisor_cleanup')
            require(type(command.get('exit_code')) is int and isinstance(receipt, dict)
                    and receipt.get('complete') is True, control_retirement_error)
            control_retirement_error = None
            return command

        def require_control_retirement():
            require(control_retirement_error is None, control_retirement_error)

        reason = 'host_version_unproven'
        version = run('os-build', ['/usr/bin/sw_vers'])
        # Preserve the runner's SIP observation without making its configuration a prerequisite.
        run('sip-status', ['/usr/bin/csrutil', 'status'])
        require(succeeded(version) and re.search(rb'(?m)^ProductVersion:[ \t]+15(?:\.[0-9]+)+$', stdout(version)),
                'Could not establish macOS 15 from the native sw_vers observation')
        reason = 'owned_scratch_unavailable'
        scratch = args.scratch.resolve(strict=True)
        require(os.environ.get('RUNNER_TEMP') and scratch == Path(os.environ['RUNNER_TEMP']).resolve(strict=True)
                and not scratch.is_relative_to(output.parent) and not output.is_relative_to(scratch),
                'Expected the hosted scratch directory outside results')
        work = Path(tempfile.mkdtemp(prefix='m3-cryptex-', dir=scratch))
        root = work / 'root'
        remaining(work_deadline)
        payload = report['payload'] = root_case.publish_payload(root, inputs)
        reason = 'host_node_control_failed'
        command = run_control('host-node-version', [str(root / 'node'), '--version'])
        require(version_observed(command, lock), 'The unchanged copied Node did not start on the host')
        reason = 'installed_image_unproven'
        try:
            image = installed_image(run, work, report, work_deadline)
        except ValueError:
            if not live_apfs_eligible(report.get('image', {})):
                raise
            diagnose_live_apfs(run, args, work, root, payload, privilege, lock, report, work_deadline,
                               run_control=run_control, require_control_retirement=require_control_retirement)
            if (report['reason'] and report['reason']['code'] == 'live_apfs_source_unproven'
                    and report.get('live_apfs', {}).get('native_cryptex_os_mount_absent') is True
                    and report.get('cleanup', {}).get('complete', True) is True
                    and report.get('prior_root_node_version_sigkill') is True):
                observation = report['native_exit'] = {'status': 'not_run'}
                try:
                    require_control_retirement()
                    hosted = observation['hosted_python'] = {}
                    source = observation['checked_in_observer'] = {}
                    python = hosted_observer_python(privilege['uid'], hosted)
                    helper = stage_native_exit_observer(
                        Path(__file__).absolute().with_name(Path(NATIVE_OBSERVER_PATH).name),
                        work, privilege['uid'], report['ci']['commit'], source, work_deadline)
                    if python is None:
                        stock = observation['apple_python'] = {}
                        python = stock_observer_python(stock, work_deadline)
                    observer_root = work / 'native-exit-root'
                    remaining(work_deadline)
                    staged = root_case.publish_payload(observer_root, inputs)
                    require({name: root_case.fingerprint(ref) for name, ref in staged.items()}
                            == {name: root_case.fingerprint(ref) for name, ref in payload.items()},
                            'The native exit payload differs from the host control')
                    observation['copied_runtime'] = stage_native_exit_runtime(
                        observer_root, args.target, privilege, run_control, work_deadline,
                        prior_members=report.get('prior_runtime_members', {}))
                    initial = native_exit_node_identity(observer_root / 'node', staged['node'], work_deadline)
                    argv = ['/usr/bin/sudo', '-n', '--', str(python), '-I', '-B', '-S', str(helper),
                            str(scratch), str(observer_root), str(privilege['uid']), str(privilege['gid'])]

                    def run_observer(name):
                        nonlocal control_retirement_error
                        remaining(work_deadline, native_exit.OUTER_SECONDS + COMMAND_RESERVE_SECONDS)
                        control_retirement_error = f'{name} observer and direct chroot retirement are unconfirmed'
                        command = run(name, argv, native_exit.OUTER_SECONDS)
                        child = read_native_exit(command, privilege)
                        control_retirement_error = None
                        return command, child

                    command, child = run_observer('native-exit-observer')
                    observation.update(status='observed', child=child)
                    if signature_rejection(command, child, privilege):
                        signature = observation['signature_controls'] = {}
                        try:
                            native_exit_signature_controls(
                                run_control, run_observer, observer_root, args.target, privilege, lock,
                                staged, initial, signature, work_deadline)
                        except (KeyError, OSError, RuntimeError, subprocess.TimeoutExpired, TypeError, ValueError) as error:
                            signature['detail'] = str(error)
                except (KeyError, OSError, RuntimeError, subprocess.TimeoutExpired, TypeError, ValueError) as error:
                    observation['detail'] = str(error)
            return
        mount = root / CRYPTEX.relative_to('/')
        mount.mkdir(parents=True)
        baseline_mount = root_case.stat_identity(mount)
        reason = 'attachment_unproven'
        require(mount.resolve(strict=True) == mount and mount.lstat().st_uid == privilege['uid']
                and baseline_mount[0] == root.stat().st_dev and not any(mount.iterdir())
                and image_entities(run, 'attachment-before', image) is None,
                'Expected a fresh empty physical mount destination and an unattached owned image')
        baseline_devices = devices()
        report['cleanup'] = {'complete': False, 'reason': 'Attachment cleanup has not been observed'}
        attach = None
        try:
            attach = run('attach', [HDIUTIL, 'attach', '-readonly', '-owners', 'on', '-nobrowse',
                                    '-noautoopen', '-noautofsck', '-mountpoint', str(mount), '-plist', str(image)], 150)
            report['mount'] = owned_mount(image_entities(run, 'attachment-after', image), mount,
                                          baseline_devices, baseline_mount)
            require(succeeded(attach), 'The read-only attachment did not complete')
            attached = plistlib.loads(stdout(attach))['system-entities']
            require(owned_mount(attached, mount, baseline_devices, baseline_mount) == report['mount'],
                    'The attachment result does not identify the registered mount')
            options = mount_options(run, 'mounted-filesystems', report['mount'])
            require(options[0] == b'apfs' and b'read-only' in options and b'noowners' not in options,
                    'The exact mounted filesystem did not prove read-only APFS with owners honored')
            reason = 'mounted_runtime_unproven'
            verify_runtime(mount, root, args.target, report, work_deadline)
            reason = 'control_evidence_invalid'
            controls(run_control, root, args.target, privilege, lock, report)
            for name, reference in payload.items():
                read_reference(root / name, reference, work_deadline)
            remaining(work_deadline)
            report.update(status='observed', reason=None)
        finally:
            # Capture can fail after hdiutil has already attached the image.
            # Cleanup gets its own time even when diagnostic work exhausted its deadline.
            cleanup_deadline = min(time.monotonic(), work_deadline) + CLEANUP_SECONDS

            def run_cleanup(name, argv, timeout=30):
                return run(name, argv, timeout, deadline=cleanup_deadline)

            if control_retirement_error is None:
                cleanup(run_cleanup, report, image, mount, baseline_devices, baseline_mount, attach, cleanup_deadline)
    except (ExpatError, KeyError, OSError, TypeError, ValueError) as error:
        report['reason'] = {'code': reason, 'detail': str(error)}
    finally:
        if control_retirement_error is not None:
            report.setdefault('cleanup', {}).update(complete=False, reason=control_retirement_error)
        if work is not None and report.get('cleanup', {}).get('complete', True):
            try:
                shutil.rmtree(work)
            except OSError as error:
                report.setdefault('cleanup', {}).update(complete=False, reason=str(error))
        if report.get('cleanup', {}).get('complete') is False:
            report.update(status='not_run', reason={'code': 'cleanup_unconfirmed', 'prior': report['reason'],
                                                    'detail': report['cleanup']['reason']}, retained_scratch=str(work))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', required=True)
    parser.add_argument('--runner', required=True)
    for name in ('lane', 'output', 'scratch'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    report = {'schema': 'qaplet-m3-darwin-cryptex-diagnostic.v1', 'target': args.target, 'runner': args.runner,
              'status': 'not_run', 'reason': None, 'acceptance_evidence': False, 'commands': {}}
    try:
        collect(args, output, report)
    finally:
        write_json(output / 'observations.json', report)
    reason = report['reason']['code'] if report['reason'] else 'none'
    loader = report.get('loader', {}).get('provenance', 'none')
    print(f"Darwin Cryptex diagnostic {report['status']} reason={reason} loader={loader} "
          f"node_version={report.get('root_node_version_observed', False)} "
          f"root_identity={report.get('root_identity_observed', False)}")
    return int(report.get('cleanup', {}).get('complete') is False)


if __name__ == '__main__':
    raise SystemExit(main())
