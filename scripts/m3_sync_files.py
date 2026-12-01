# SPDX-License-Identifier: MIT
"""Native replay preflight for the original synchronous file fixtures."""
import stat

from m3_checkpoint_c import fingerprint, record_path, require
from m3_format_c import STREAMS


SUITE = 'tests/fixtures/node-oracle/fs-sync-suite.json'
OUTPUT_LIMIT = 1024 * 1024


def ordinary(info, kind):
    return (stat.S_IFMT(info.st_mode) == kind
            and not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def owned_directory(originals, recorded, local):
    info = local.lstat()
    require(ordinary(info, stat.S_IFDIR), f'Nonordinary filesystem evidence directory: {recorded}')
    resolved = originals.path(str(recorded))
    require(resolved == local and resolved.samefile(local), f'Filesystem evidence directory was redirected: {recorded}')
    return local


def preflight_file(originals, ref, recorded, local, limit, *, exact=None):
    require(record_path(ref['path']) == recorded, f'Filesystem original path differs: {recorded}')
    info = local.lstat()
    require(ordinary(info, stat.S_IFREG), f'Nonordinary filesystem original: {recorded}')
    path = originals.path(ref['path'])
    require(path == local and path.samefile(local), f'Filesystem original was redirected: {recorded}')
    require(info.st_nlink == 1, f'Filesystem original aliases another file: {recorded}')
    size = fingerprint(ref)['size_bytes']
    require(size == info.st_size and 0 <= size <= limit and (exact is None or size == exact),
            f'Filesystem original byte length differs or exceeds its bound: {recorded}')
    return info.st_dev, info.st_ino


def preflight_capture(originals, command, target, cwd, local, limit):
    from m3_native_matrix import (DARWIN_CLEANUP_LOG_LIMIT, TARGETS, preflight_successful_capture,
                                  verify_differential_execution)

    require(record_path(command['cwd']) == cwd, 'Filesystem command working directory differs')
    require(type(command['pid']) is int and command['pid'] > 0, 'Filesystem command requires a positive PID')
    verify_differential_execution(command)
    budget = command['max_output_bytes']
    retained = command['capture']['retained_budget_bytes']
    require(type(budget) is int and 0 < budget <= limit and type(retained) is int and retained == budget,
            'Filesystem command output budget differs')
    require(set(command['logs']) == {'stdout', 'stderr'}, 'Filesystem capture stream inventory differs')
    capture = cwd.with_name(cwd.name + '-capture')
    local_capture = owned_directory(originals, capture, local.with_name(capture.name))
    refs = {'stdin': command['stdin'], **command['logs']}
    for stream in command['logs']:
        require(command[stream + '_log'] == refs[stream]['path'], 'Filesystem capture log path differs')
    files = {filename: refs[stream] for stream, filename in STREAMS.items()}
    group = command['supervisor_cleanup'].get('darwin_group')
    if TARGETS[target][0] == 'Darwin':
        for phase in ('before', 'after'):
            logs = group[phase]['logs']
            require(set(logs) == {'stdout', 'stderr'}, 'Filesystem Darwin capture stream inventory differs')
            files.update({f'group-{phase}.{stream}.log': ref for stream, ref in logs.items()})
    else:
        require(group is None, 'Unexpected Darwin filesystem capture')
    require({leaf.name for leaf in local_capture.iterdir()} == files.keys(),
            'Unexpected files in the filesystem capture directory')
    physical = [preflight_file(originals, ref, capture / name, local_capture / name,
                               DARWIN_CLEANUP_LOG_LIMIT if name.startswith('group-') else budget,
                               exact=0 if name == 'stdin.bin' else None) for name, ref in files.items()]
    require(sum(ref['size_bytes'] for ref in command['logs'].values()) <= budget,
            'Filesystem combined capture exceeds its budget')
    preflight_successful_capture(command)
    require(len(set(physical)) == len(physical), 'Filesystem captures share a physical file')
    return refs, set(physical)


def preflight_profile(originals, profile, target, raw, local_raw):
    cwd = raw / 'oracle-profile'
    local = owned_directory(originals, cwd, local_raw / 'oracle-profile')
    _, physical = preflight_capture(originals, profile['probe'], target, cwd, local, 8 * OUTPUT_LIMIT)
    modules = cwd / 'node_modules'
    local_modules = owned_directory(originals, modules, local / 'node_modules')
    package = modules / 'qaplet-oracle-profile'
    local_package = owned_directory(originals, package, local_modules / 'qaplet-oracle-profile')
    inputs = {record_path(ref['path']): ref for ref in profile['profile_inputs']}
    require(len(inputs) == len(profile['profile_inputs']) and
            set(inputs) == {package / leaf for leaf in ('addons.cjs', 'fallback.cjs', 'sync.mjs', 'package.json')},
            'Filesystem Oracle profile input inventory differs')
    for path, ref in inputs.items():
        file_id = preflight_file(originals, ref, path, local_package / path.name, 4096)
        require(file_id not in physical, 'Oracle profile inputs alias a raw capture')
        physical.add(file_id)


def preflight_case(originals, row, case, target, directory, fixture):
    local_raw = originals.path(str(directory.parent))
    local = owned_directory(originals, directory, local_raw / directory.name)
    names = set(case['files'])
    physical = set()
    for role in ('oracle', 'product'):
        side = row[role]
        if 'command' not in side:
            require(side['status'] == 'not_run', f'Missing filesystem {role} command')
            continue
        cwd = directory / role
        local_cwd = owned_directory(originals, cwd, local / role)
        command = side['command']
        _, captured = preflight_capture(originals, command, target, cwd, local_cwd, OUTPUT_LIMIT)
        require(set(side['files']) == names and side['inputs'] == {}, 'Filesystem side-effect inventory differs')
        fixture_path = record_path(side['fixture']['path'])
        require(side['fixture'] == side['fixture_after'], 'Filesystem fixture changed during execution')
        fixture_size = fixture.stat().st_size
        file_id = preflight_file(originals, side['fixture'], cwd / fixture.name, local_cwd / fixture.name,
                                 fixture_size, exact=fixture_size)
        require(file_id not in captured, 'Filesystem fixture aliases a capture')
        captured.add(file_id)
        present = {fixture_path.name}
        for name, ref in side['files'].items():
            if ref == {'exists': False}:
                require(command['exit_code'] != 0 or side['status'] != 'executed',
                        f'Successful filesystem fixture omitted its side effect: {name}')
                continue
            present.add(name)
            file_id = preflight_file(originals, ref, cwd / name, local_cwd / name, 16)
            require(file_id not in captured, 'Filesystem side effect aliases a capture or fixture')
            captured.add(file_id)
        require({leaf.name for leaf in local_cwd.iterdir()} == present, 'Unexpected filesystem case entries')
        require(physical.isdisjoint(captured), 'Oracle and product alias a physical case file')
        physical.update(captured)
