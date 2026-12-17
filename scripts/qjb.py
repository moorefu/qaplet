#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Pack, inspect or verify a QJB v1 STORE application without extraction."""
import argparse
import binascii
from contextlib import contextmanager, nullcontext
import errno
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import sys
import tempfile
import threading
from typing import NamedTuple

from qjb_manifest import (BUILD_INFO, canonical, commitment, default_manifest, parse_manifest,
                          resource_index, validate_manifest)
from qjb_zip import (APP, BUILD, MAX_FILE, MAX_MANIFEST, MAX_MEMBERS, METADATA, RESOURCES, Member, QjbError,
                     check_size, read_exact, read_index, require, validate_names, validate_path,
                     write_directory)


CHUNK = 64 << 10
MAX_SOURCE_DIRECTORIES = 8192


def transfer(stream, size, output=None):
    sha = hashlib.sha256()
    crc = 0
    while size:
        data = read_exact(stream, min(CHUNK, size))
        sha.update(data)
        crc = binascii.crc32(data, crc)
        if output is not None:
            output.write(data)
        size -= len(data)
    return crc, sha.hexdigest()


def plain_stat(path):
    info = path.lstat()
    require(not stat.S_ISLNK(info.st_mode) and
            not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            'PATH', 'links and reparse points are forbidden')
    return info


class LockedInputs(NamedTuple):
    stage: Path
    cache_ids: set


def file_id(info):
    return info.st_dev, info.st_ino


def cache_identities(cache):
    """Identify nested bind aliases without following links or reading unrelated contents."""
    pending = [cache]
    seen = set()
    directories = 0
    remaining = MAX_SOURCE_DIRECTORIES + MAX_MEMBERS
    while pending:
        folder = pending.pop()
        key = file_id(plain_stat(folder))
        require(key not in seen, 'PATH', 'repeated npm cache directory')
        seen.add(key)
        directories += 1
        require(directories <= MAX_SOURCE_DIRECTORIES, 'LIMIT', 'npm cache directory budget exceeded')
        with os.scandir(folder) as children:
            for child in children:
                remaining -= 1
                require(remaining >= 0, 'LIMIT', 'npm cache inventory budget exceeded')
                path = Path(child.path)
                info = plain_stat(path)
                if stat.S_ISDIR(info.st_mode):
                    pending.append(path)
                else:
                    seen.add(file_id(info))
    return seen


def scan(root, output_parent, locked=None):
    """Reject output aliases even when a bind mount survives path resolution."""
    ancestors = set()
    for path in (output_parent, *output_parent.parents):
        info = path.stat()
        ancestors.add((info.st_dev, info.st_ino))

    def check_directory(info):
        require((info.st_dev, info.st_ino) not in ancestors, 'PATH', 'output inside source')

    if locked:
        # Never publish the original cache or temporary tree as application data.
        ancestors.add(file_id(locked.stage.stat()))
    check_directory(root.stat())
    config = None
    files = {}
    total = directories = 0
    pending = [(root, '', False)]
    if locked:
        pending.append((locked.stage, '', True))
    while pending:
        folder, prefix, dependency = pending.pop()
        with os.scandir(folder) as children:
            for child in children:
                if locked and not dependency:
                    require(child.name.casefold() != 'node_modules', 'PATH', 'use a clean source without node_modules')
                path = Path(child.path)
                relative = prefix + child.name
                validate_path(relative)
                info = plain_stat(path)
                if locked and not dependency:
                    require(file_id(info) not in locked.cache_ids, 'PATH', 'source aliases the npm cache')
                directory = stat.S_ISDIR(info.st_mode)
                if relative.split('/')[0].casefold() == '.qaplet':
                    require((relative == '.qaplet' and directory) or (relative == APP and not directory),
                            'PATH', 'only .qaplet/app.json may be supplied')
                    name = relative
                else:
                    name = 'app/' + relative
                    validate_path(name)
                if directory:
                    check_directory(info)
                    directories += 1
                    require(directories <= MAX_SOURCE_DIRECTORIES, 'LIMIT', 'too many source directories')
                    pending.append((path, relative + '/', dependency))
                    continue
                require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'PATH', 'expected single-link file')
                if name == APP:
                    # Bound the input separately. Only canonical bytes go into the archive.
                    require(info.st_size <= MAX_MANIFEST, 'LIMIT', 'source app.json too large')
                    config = (path, info)
                    continue
                check_size(name, info.st_size, total)
                total += info.st_size
                files[name] = (path, info)
                require(len(files) + len(METADATA) <= MAX_MEMBERS, 'LIMIT', 'too many members')
    validate_names([*METADATA, *sorted(files)])
    return config, files


def source_data(source, *, config=False, output=None):
    path, info = source
    require(os.path.samestat(plain_stat(path), info), 'PATH', 'source changed while packing')
    with path.open('rb') as stream:
        require(os.path.samestat(os.fstat(stream.fileno()), info), 'PATH', 'source replaced while packing')
        result = read_exact(stream, info.st_size) if config else transfer(stream, info.st_size, output)
        require(not stream.read(1), 'INTEGRITY', 'source grew while packing')
        return result


@contextmanager
def atomic_output(output):
    """Defer default interrupts until the temporary path can be cleaned up."""
    pending = None
    previous = {}

    def request_stop(signum, frame):
        nonlocal pending
        if pending is None:
            pending = signum

    def checkpoint():
        if pending is not None:
            raise SystemExit(128 + pending)

    temp = None
    try:
        if threading.current_thread() is threading.main_thread():
            for number in (signal.SIGINT, signal.SIGTERM):
                handler = signal.getsignal(number)
                python_default = number == signal.SIGINT and handler is signal.default_int_handler
                if handler is signal.SIG_DFL or python_default:
                    previous[number] = signal.signal(number, request_stop)
        temp = tempfile.NamedTemporaryFile(dir=output.parent, prefix='.qjb-', delete=False)
        with temp:
            yield temp, checkpoint
        # Once this check passes, the replace result alone decides publication.
        checkpoint()
        os.replace(temp.name, output)
    except BaseException:
        if temp is not None:
            Path(temp.name).unlink(missing_ok=True)
        raise
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)


def resolve_path(path):
    try:
        return path.resolve(strict=True)
    except RuntimeError as exc:
        # Older pathlib versions reported symlink loops as RuntimeError.
        raise QjbError('ERR_QJB_PATH: path resolution loop') from exc


def publication_target(output):
    # Path drops trailing separators and final dot components.
    raw = os.fspath(output)
    require(os.path.basename(raw) not in ('', '.', '..'), 'PATH', 'output must name a file')
    output = Path(raw)
    if os.name == 'nt':
        # A drive in the leaf can redirect a join. Only an absolute drive
        # anchor may contain a colon, never a component or alternate stream.
        parts = output.parts[1:] if output.anchor else output.parts
        require(not (output.drive and not output.root) and all(':' not in part for part in parts),
                'PATH', 'drive-relative output or alternate data stream')
    parent = resolve_path(output.parent)
    target = parent / output.name
    require(output.name and target.parent == parent and target.name == output.name,
            'PATH', 'output changed during resolution')
    require(not target.is_symlink() and (not target.exists() or target.is_file()), 'PATH', 'invalid output')
    return target


def pack(source, output, entry=None, *, writer=None, locked=None):
    source = Path(source)
    require(stat.S_ISDIR(plain_stat(source).st_mode), 'PATH', 'expected source directory')
    source = resolve_path(source)
    output = publication_target(output)
    require(source != output.parent and source not in output.parent.parents, 'PATH', 'output inside source')
    config, files = scan(source, output.parent, locked)
    require(config is None or entry is None, 'MANIFEST', 'choose --entry or .qaplet/app.json')
    if config is not None:
        app = parse_manifest(source_data(config, config=True))
    else:
        app = default_manifest('main.mjs' if entry is None else entry)
    validate_manifest(app, files)
    if locked:
        require(not app['entry'].startswith('app/node_modules/'), 'MANIFEST', 'entry must come from source')

    # The index precedes app/ in the archive. Hash once to construct it, then
    # recheck while copying so changes between passes never get published.
    generated = {APP: canonical(app), BUILD: canonical(BUILD_INFO)}
    digests = {name: commitment(data) for name, data in generated.items()}
    checks = {}
    for name, item in files.items():
        checks[name] = source_data(item)
        digests[name] = (item[1].st_size, checks[name][1])
    generated[RESOURCES] = canonical(resource_index(digests))
    total = sum(item[1].st_size for item in files.values())
    for name, data in generated.items():
        check_size(name, len(data), total)
        total += len(data)

    publication = atomic_output(output) if writer is None else nullcontext(writer)
    with publication as (temp, checkpoint):
        members = []

        def begin_member(name, size, crc):
            checkpoint()
            member = Member(name, size, crc, temp.tell())
            members.append(member)
            temp.write(member.local())

        for name, data in generated.items():
            begin_member(name, len(data), binascii.crc32(data))
            temp.write(data)
        for name in sorted(files):
            begin_member(name, digests[name][0], checks[name][0])
            require(source_data(files[name], output=temp) == checks[name],
                    'INTEGRITY', 'source changed while packing')
        write_directory(temp, members)


def pack_entry(entry, output, packages, cache, *, relative=None):
    """Use the M3 lock and verifier to stage only the requested closure."""
    import npm_inputs

    require(packages and cache is not None, 'MANIFEST', 'use --npm and --npm-cache together')
    info = plain_stat(entry)
    directory = stat.S_ISDIR(info.st_mode)
    if not directory:
        require(relative is None, 'MANIFEST', '--entry requires a source directory')
        require(entry.suffix in ('.js', '.mjs', '.cjs'), 'MANIFEST', 'expected a JavaScript entry file')
        validate_path('app/' + entry.name)
        check_size('app/' + entry.name, info.st_size, 0)
    target = publication_target(output)
    resolved_cache = resolve_path(cache)
    require(resolved_cache.is_dir() and not npm_inputs.inside(target, resolved_cache),
            'PATH', 'invalid cache or output in cache')
    require(target not in (resolve_path(entry), resolve_path(npm_inputs.LOCK)), 'PATH', 'output would replace an input')
    try:
        cache = npm_inputs.plain_path(cache)
        lock = npm_inputs.read_lock(npm_inputs.LOCK)
        selected = set(packages)
        require(selected <= set(lock['roots']), 'MANIFEST', 'expected an npm root in toolchains/npm-m3.lock.json')
        if directory:
            entry = npm_inputs.plain_path(entry)
            require(not npm_inputs.inside(target, entry), 'PATH', 'output inside source')
            require(not npm_inputs.inside(cache, entry) and not npm_inputs.inside(entry, cache),
                    'PATH', 'separate the source directory and npm cache')
            cache_ids = cache_identities(cache)
            require(file_id(info) not in cache_ids and file_id(target.parent.stat()) not in cache_ids and
                    (not target.exists() or file_id(plain_stat(target)) not in cache_ids),
                    'PATH', 'source or output aliases the npm cache')
        # One cancellation scope and one commit point, including staging and cleanup.
        with atomic_output(target) as writer, tempfile.TemporaryDirectory(prefix='qjb-entry-') as temp:
            _, checkpoint = writer
            checkpoint()
            stage = Path(temp)
            if not directory:
                (stage / entry.name).write_bytes(npm_inputs.original(entry, MAX_FILE))
            seen = set()
            while selected:
                checkpoint()
                name = min(selected)
                selected.remove(name)
                package = lock['packages'][name]
                contents, _ = npm_inputs.verify_package(name, package, cache, lock['limits'])
                for package_path, data in contents.items():
                    checkpoint()
                    member = f'node_modules/{name}/{package_path}'
                    validate_path('app/' + member)
                    path = stage / member
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open('xb') as stream:
                        stream.write(data)
                seen.add(name)
                selected.update(set(package['dependencies']) - seen)
            if directory:
                pack(entry, target, relative, writer=writer, locked=LockedInputs(stage, cache_ids))
            else:
                pack(stage, target, entry.name, writer=writer)
    except npm_inputs.InputError as exc:
        category = {'unsafe_path': 'PATH', 'unsafe_input': 'PATH', 'missing_resource': 'IO',
                    'archive_budget': 'LIMIT'}.get(exc.code, 'INTEGRITY')
        raise QjbError(f'ERR_QJB_{category}: {exc.code}: {exc}') from exc
    except QjbError:
        raise
    except (ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError, RecursionError) as exc:
        raise QjbError('ERR_QJB_INTEGRITY: invalid npm lock or metadata') from exc


def verify(package):
    path = Path(package)
    require(stat.S_ISREG(plain_stat(path).st_mode), 'PATH', 'expected regular package file')
    with path.open('rb') as stream:
        return verify_stream(stream)


def verify_stream(stream):
    """Verify one seekable QJB. All offsets are relative to its first byte."""
    members = read_index(stream)
    digests = {}
    for member in members:
        stream.seek(member.data_offset)
        if member.path == APP:
            data = read_exact(stream, member.size)
            crc = binascii.crc32(data)
            digests[APP] = commitment(data)
            app = parse_manifest(data)
            validate_manifest(app, {m.path for m in members})
            require(canonical(app) == data, 'MANIFEST', 'noncanonical app.json')
        else:
            crc, sha = transfer(stream, member.size)
            digests[member.path] = (member.size, sha)
        require(crc == member.crc32, 'INTEGRITY', f'CRC mismatch for {member.path}')
    # Only parse the small app manifest. Reconstruct both other JSON documents
    # from verified inputs instead of allocating objects from untrusted indexes.
    resources = resource_index(digests)
    require(digests[BUILD] == commitment(canonical(BUILD_INFO)), 'INTEGRITY', 'invalid build-info.json')
    require(digests[RESOURCES] == commitment(canonical(resources)), 'INTEGRITY', 'resource index or SHA-256 mismatch')
    return dict(manifest=app, buildInfo=BUILD_INFO, resources=resources,
                members=[dict(path=m.path, dataOffset=m.data_offset, size=m.size, crc32=m.crc32)
                         for m in members], signature='unsigned', integrity='verified')


def check_portable(result):
    """Check known static blockers only, after complete archive verification."""
    manifest = result['manifest']
    for key in ('capabilities', 'platforms'):
        requested = manifest['requirements'][key]
        if requested:
            raise QjbError(f'ERR_QJB_MANIFEST: native reader does not support requirements.{key}: {requested[0]!a}')
    defaults = default_manifest('main.mjs')
    for key in ('name', 'version'):
        require(manifest[key] == defaults[key], 'MANIFEST',
                f'native reader requires default {key} {defaults[key]!a}, got {manifest[key]!a}')
    for member in result['members']:
        path = member['path']
        require(path.isascii(), 'PATH', f'native reader requires ASCII paths: {path!a}')
        require(not path.lower().endswith('.node'), 'MANIFEST', f'unsupported native addon member: {path!a}')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest='command', required=True)
    writer = commands.add_parser('pack', help='pack a source directory or a JS file with locked npm packages')
    writer.add_argument('source', type=Path)
    writer.add_argument('-o', '--output', required=True)
    writer.add_argument('--entry', help='source-relative JS entry without app/ (default main.mjs)')
    writer.add_argument('--npm', action='append', help='locked npm root for a directory or entry file (repeatable)')
    writer.add_argument('--npm-cache', type=Path, help='directory of original M3 npm inputs, offline only')
    for command in ('inspect', 'verify'):
        reader = commands.add_parser(command, help=f'{command} a QJB v1 STORE package')
        reader.add_argument('package', type=Path)
        reader.add_argument('--embedded', action='store_true',
                            help='check the embedded QJB of a fat APE without executing it')
        if command == 'inspect':
            reader.add_argument('--json', action='store_true', help='emit verified index and manifest')
        else:
            reader.add_argument('--portable', action='store_true',
                                help='also check native STORE restrictions and .node files without running JS')
    args = parser.parse_args()
    try:
        if args.command == 'pack':
            if args.npm or args.npm_cache is not None:
                pack_entry(args.source, args.output, args.npm, args.npm_cache, relative=args.entry)
            else:
                pack(args.source, args.output, args.entry)
        else:
            if args.embedded:
                from qjb_offsets import verify_embedded
                result = verify_embedded(args.package)
            else:
                result = verify(args.package)
            label = 'embedded QJB ' if args.embedded else ''
            if args.command == 'verify':
                if args.portable:
                    check_portable(result)
                note = '; static checks only, application not executed' if args.portable else ''
                print(f"verified {label}{result['manifest']['entry']!a} ({len(result['members'])} members, unsigned){note}")
            elif args.json:
                print(json.dumps(result, sort_keys=True))
            else:
                print(f"{label}entry {result['manifest']['entry']!a} (verified, unsigned)")
                for member in result['members']:
                    print(f"{member['size']:>9} bytes at {member['dataOffset']:>9}  {member['path']!a}")
        return 0
    except QjbError as exc:
        print(exc, file=sys.stderr)
    except OSError as exc:
        loop = exc.errno == errno.ELOOP or getattr(exc, 'winerror', None) == 1921
        code = 'ERR_QJB_PATH' if loop else 'ERR_QJB_IO'
        print(f'{code}: {exc}', file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())
