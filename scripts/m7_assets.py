#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build a standalone large-asset example from local, trusted inputs on Ubuntu."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import struct
import subprocess
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'examples/large-assets'
BLOCK = 256 * 1024
ALIGN = 65536
U32 = 0xffffffff
# Keep a single index module within the default 4 MiB source limit.
LIMIT = 8 << 30


def blocks(path):
    with path.open('rb') as handle:
        while chunk := handle.read(BLOCK):
            yield chunk


def scan(path):
    if not path.is_file() or not 0 < path.stat().st_size <= LIMIT:
        raise ValueError('Expected a regular resource of 1 byte to 8 GiB')
    hashes = []
    crc = size = 0
    digest = sha256()
    for chunk in blocks(path):
        size += len(chunk)
        if size > LIMIT:
            raise ValueError('Resource grew beyond limit')
        hashes.append(sha256(chunk).hexdigest())
        digest.update(chunk)
        crc = zlib.crc32(chunk, crc)
    if size != path.stat().st_size or not size:
        raise ValueError('Resource changed during scan')
    return dict(size=size, crc=crc, hashes=hashes, sha256=digest.hexdigest())


def layout(host, inputs, external):
    # The first pass uses the same metadata widths and a dummy prefix. The real
    # host directory moves to the end, leaving every existing member in place.
    prefix = directory = b''
    count = 0
    if host:
        if len(host) < 22:
            raise ValueError('Short host')
        sig, disk, start, count, total, size, at, comment = struct.unpack('<4s4H2IH', host[-22:])
        if (sig != b'PK\x05\x06' or disk or start or count != total or comment
                or at + size != len(host) - 22 or count + len(inputs) >= 65535):
            raise ValueError('Expected a compiled Qaplet ZIP32 host')
        prefix, directory = host[:at], host[at:-22]

    entries, segments = [], []
    cursor = len(prefix)
    central = bytearray()
    version = 45 if external else 20
    for name, (path, record) in inputs.items():
        size = record['size']
        filename = ('assets/' + name).encode('ascii')
        width = U32 if external else size
        if not external and (cursor + size + ALIGN * 2 >= 2 ** 31):
            raise ValueError('Use --external for large assets')
        fields = (version, 0, 0, 0, 33, record['crc'], width, width, len(filename))
        extra = struct.pack('<HHQQ', 1, 16, size, size) if external else b''
        local = struct.pack('<4s5H3I2H', b'PK\x03\x04', *fields, len(extra)) + filename + extra
        gap = (-(cursor + len(local))) % ALIGN
        at = cursor + gap
        offset = at + len(local)
        if external:
            extra = struct.pack('<HHQQQ', 1, 24, size, size, at)
        central.extend(struct.pack('<4s6H3I5H2I', b'PK\x01\x02', 0x32d, *fields,
                                   len(extra), 0, 0, 0, 0o100444 << 16, U32 if external else at))
        central.extend(filename + extra)
        entries.append(dict(name=name, offset=f'{offset:016d}', header=sha256(local).hexdigest(),
                            headerBytes=len(local), **record))
        segments.append((bytes(gap) + local, path, record))
        cursor = offset + size

    count += len(entries)
    directory_size = len(directory) + len(central)
    if external:
        central.extend(struct.pack('<4sQ2H2I4Q', b'PK\x06\x06', 44, 45, 45, 0, 0,
                                   count, count, directory_size, cursor))
        central.extend(struct.pack('<4sIQI', b'PK\x06\x07', 0, cursor + directory_size, 1))
    central.extend(struct.pack('<4s4H2IH', b'PK\x05\x06', 0, 0, count, count,
                               U32 if external else directory_size, U32 if external else cursor, 0))
    length = cursor + len(directory) + len(central)
    if not external and length >= 2 ** 31:
        raise ValueError('Use --external for large assets')
    index = dict(version=1, external=external, entries=entries, length=f'{length:016d}',
                 trailer=sha256(central).hexdigest(), trailerBytes=len(central))
    return index, prefix, segments, directory + central


def emit(output, plan, package):
    # Acquisition is outside the handler so a preexisting path is never removed.
    target = output.open('xb')
    try:
        write_and_verify(target, output, plan, package)
    except BaseException:
        output.unlink(missing_ok=True)
        raise


def write_and_verify(target, output, plan, package):
    index, prefix, segments, tail = plan
    with target as f:
        f.write(prefix)
        for header, path, record in segments:
            f.write(header)
            digest = sha256()
            for chunk in blocks(path):
                if f.tell() + len(chunk) > int(index['length']):
                    raise ValueError('Resource grew during copy')
                digest.update(chunk)
                f.write(chunk)
            if digest.hexdigest() != record['sha256']:
                raise ValueError('Resource changed during copy')
        f.write(tail)
        if f.tell() != int(index['length']):
            raise ValueError('Incorrect output length')
    with zipfile.ZipFile(output) as outer:
        if len(set(outer.namelist())) != len(outer.filelist):
            raise ValueError('Duplicate ZIP members')
        if not index['external'] and outer.read('qaplet/app.qjb') != package.read_bytes():
            raise ValueError('Embedded QJB changed')
        for entry in index['entries']:
            info = outer.getinfo('assets/' + entry['name'])
            if (info.compress_type != zipfile.ZIP_STORED or info.file_size != entry['size']
                    or info.CRC != entry['crc'] or info.header_offset + entry['headerBytes'] != int(entry['offset'])):
                raise ValueError('Unexpected STORE extent')


def build(cli, output, kind, inputs, external=False, entry=None):
    output.mkdir(parents=True)
    src = output / 'source'
    src.mkdir()
    if kind == 'viewer':
        for name in ('viewer.html', 'viewer.css', 'viewer.js'):
            shutil.copyfile(APP / name, src / name)
    else:
        shutil.copyfile(APP / 'output.mjs', src / 'output.mjs')
    if kind == 'setup':
        shutil.copyfile(APP / 'readers.mjs', src / 'readers.mjs')
        for name in ['transaction.mjs', 'journal.mjs', 'salt.mjs']:
            shutil.copyfile(APP.parent / 'onedir-bootstrap' / name, src / name)
    shutil.copyfile(entry or APP / (kind + '.mjs'), src / 'main.mjs')

    def compile_app(stem, index):
        text = json.dumps(index, separators=(',', ':'))
        (src / 'index.mjs').write_text('export default ' + text + ';\n', encoding='utf-8')
        package = output / (stem + '.qjb')
        exe = output / (stem + '.com')
        for args in [['pack', src, '-o', package], ['verify', package], ['compile', package, '-o', exe]]:
            subprocess.run(['bash', cli.resolve(), *args], check=True)
        return package, exe

    records = {name: (path, scan(path)) for name, path in inputs.items()}
    if sum(r["size"] for _, r in records.values()) > LIMIT:
        raise ValueError("Combined resource budget exceeded")
    plan = layout(None, records, external)
    final = output / (kind + '.com')
    if external:
        package, _ = compile_app(kind, plan[0])
        emit(output / 'assets.qap', plan, package)
    else:
        # Layout depends on the exact existing host and on the length of the QJB.
        # No temporary executable is a deliverable.
        _, probe = compile_app('layout', plan[0])
        plan = layout(probe.read_bytes(), records, False)
        package, host = compile_app('host', plan[0])
        actual = layout(host.read_bytes(), records, False)
        if actual[0] != plan[0]:
            raise ValueError('QJB layout did not stabilize')
        emit(final, actual, package)
        final.chmod(0o755)
        probe.unlink()
        host.unlink()
        (output / 'layout.qjb').unlink()
    return final


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cli', type=Path)
    parser.add_argument('output', type=Path, help='new directory')
    parser.add_argument('--external', action='store_true')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--salt', type=Path, help='directory containing original 3006.23 archives')
    mode.add_argument('--raster', type=Path, help='raw 8-bit grayscale raster or binary file')
    mode.add_argument('--viewer', type=Path, help='desktop viewer over a binary file')
    args = parser.parse_args()
    if args.salt:
        kind = 'setup'
        inputs = {'linux-x64': args.salt / 'salt-3006.23-onedir-linux-x86_64.tar.xz',
                  'win32-x64': args.salt / 'salt-3006.23-onedir-windows-amd64.zip'}
    elif args.viewer:
        kind, inputs = 'viewer', {'data': args.viewer}
    else:
        kind, inputs = 'raster', {'data': args.raster}
    print(build(args.cli, args.output, kind, inputs, args.external))
