#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Locate and validate a STORE QJB in a stable qjb_embed fat APE."""
import argparse
import json
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import zipfile

import build_ape
import qjb
from qjb_embed import RESOURCE, _stamp
from qjb_zip import CENTRAL, END, LOCAL, MAX_ARCHIVE, MAX_MEMBERS, MAX_PATH, QjbError, read_exact, require

WINDOW = 64 << 10


def _check_extra(extra):
    offset = 0
    while offset < len(extra):
        require(offset + 4 <= len(extra), 'FORMAT', 'short host extra field')
        tag, size = struct.unpack_from('<HH', extra, offset)
        offset += 4 + size
        require(tag != 1 and offset <= len(extra), 'FORMAT', 'invalid ZIP32 host extra field')


def _payload_start(raw, info, limit):
    require(0 <= info.header_offset <= limit - LOCAL.size, 'FORMAT', 'invalid host header range')
    require(info.flag_bits in (0, 0x800) and
            (info.compress_type == zipfile.ZIP_DEFLATED or
             info.compress_type == zipfile.ZIP_STORED and info.compress_size == info.file_size),
            'FORMAT', 'unsupported host member framing')
    raw.seek(info.header_offset)
    local = LOCAL.unpack(read_exact(raw, LOCAL.size))
    name_size, extra_size = local[-2:]
    start = raw.tell() + name_size + extra_size
    require(start + info.compress_size <= limit, 'FORMAT', 'overlapping host member')

    # FileHeader may drop the UTF-8 flag on ASCII names. Cosmopolitan keeps
    # that bit and can put different extras in the local and central headers.
    expected = list(LOCAL.unpack_from(info.FileHeader()))
    expected[2] = info.flag_bits
    expected[-1] = extra_size
    require(local == tuple(expected) and info.filename == info.orig_filename and
            read_exact(raw, name_size) == info.filename.encode(),
            'FORMAT', 'host local/central header mismatch')
    _check_extra(read_exact(raw, extra_size))
    return start


def _package_location(raw, *, expected_size=None, expected_crc=None, directory=None):
    with zipfile.ZipFile(raw) as archive:
        entries = archive.infolist()
        require(all(info.volume == 0 for info in entries), 'FORMAT', 'multi-disk host member')
        if directory is not None:
            require((archive.start_dir, len(entries)) == directory, 'FORMAT', 'unexpected host directory')
        names = [i.orig_filename for i in entries if i.filename.split('/')[0].casefold() == 'qaplet']
        require(names == [RESOURCE] and entries[-1].filename == RESOURCE,
                'FORMAT', 'expected one final embedded QJB')
        info = entries[-1]
        size = info.file_size
        require(size <= MAX_ARCHIVE, 'LIMIT', 'embedded archive too large')
        if expected_size is not None:
            require(size == expected_size, 'FORMAT', 'different package size')
            require(info.CRC == expected_crc, 'INTEGRITY', 'embedded package CRC mismatch')
        require(info.compress_type == zipfile.ZIP_STORED and info.flag_bits == 0 and
                info.extract_version == 20 and info.file_size == info.compress_size == size,
                'FORMAT', 'expected a plain STORE resource of the package size')
        require(info.header_offset <= MAX_ARCHIVE, 'LIMIT', 'host too large')
        require(len({i.filename for i in entries}) == len(entries), 'FORMAT', 'duplicate host member')
        # Walk backwards in physical order. Each local header bounds the
        # preceding record, irrespective of central directory order.
        limit = info.header_offset
        for prior in sorted(entries[:-1], key=lambda i: i.header_offset, reverse=True):
            _payload_start(raw, prior, limit)
            limit = prior.header_offset
        start = _payload_start(raw, info, archive.start_dir)
        require(start + size == archive.start_dir, 'FORMAT', 'invalid embedded payload range')

    # Give the existing slice checker only the host prefix. Both LOAD sets must
    # fit before the appended resource, without materializing the QJB.
    raw.seek(0)
    build_ape.headers(SimpleNamespace(read_bytes=lambda: read_exact(raw, info.header_offset)), ())
    return start, size, info.CRC


class _PackageView:
    """Read only the STORE payload. Inner seeks cannot target the host or its directory."""

    def __init__(self, raw, start, size):
        self.raw, self.start, self.size = raw, start, size
        self.seek(0)

    def tell(self):
        return self.raw.tell() - self.start

    def seek(self, offset, whence=0):
        position = (0, self.tell(), self.size)[whence] + offset
        require(0 <= position <= self.size, 'FORMAT', 'seek outside embedded package')
        self.raw.seek(self.start + position)
        return position

    def read(self, count):
        require(0 <= count <= self.size - self.tell(), 'FORMAT', 'read outside embedded package')
        return self.raw.read(count)


def _host_directory(raw, length):
    # Bound zipfile's metadata allocation before parsing. qjb_embed emits ZIP32
    # with absolute offsets and no comment. No ZIP64 locator is needed.
    require(length <= 2 * MAX_ARCHIVE, 'LIMIT', 'image too large')
    require(length >= END.size + 20, 'FORMAT', 'missing host directory')
    raw.seek(length - END.size - 20)
    require(not read_exact(raw, 20).startswith(b'PK\x06\x07'), 'FORMAT', 'unexpected ZIP64 locator')
    magic, disk, first, here, count, size, start, comment = END.unpack(read_exact(raw, END.size))
    require(magic == b'PK\x05\x06' and disk == first == comment == 0 and here == count and
            count and start + size == length - END.size, 'FORMAT', 'expected ZIP32 host directory')
    require(count <= MAX_MEMBERS and size <= MAX_MEMBERS * (CENTRAL.size + MAX_PATH),
            'LIMIT', 'host directory exceeds budget')
    # zipfile can accept a short final variable-length field. Account for
    # every central record within the declared directory before opening it.
    end = start + size
    raw.seek(start)
    for _ in range(count):
        require(raw.tell() + CENTRAL.size <= end, 'FORMAT', 'short host directory record')
        record = CENTRAL.unpack(read_exact(raw, CENTRAL.size))
        name_size, extra_size, comment_size = record[10:13]
        following = raw.tell() + name_size + extra_size + comment_size
        require(record[0] == b'PK\x01\x02' and following <= end,
                'FORMAT', 'invalid host directory record')
        require(0xffffffff not in (record[8], record[9], record[16]) and record[13] == 0
                and not comment_size, 'FORMAT', 'expected comment-free ZIP32 host member')
        raw.seek(name_size, 1)
        _check_extra(read_exact(raw, extra_size))
    require(raw.tell() == end, 'FORMAT', 'unexpected host directory bytes')
    return start, count


def verify_embedded(ape):
    """Check the embedded package without trusting, executing or unpacking the host."""
    path = Path(ape)
    before = _stamp(path)
    with path.open('rb') as raw:
        directory = _host_directory(raw, before[2])
        try:
            start, size, expected = _package_location(raw, directory=directory)
        except QjbError:
            raise
        except (build_ape.BuildError, zipfile.BadZipFile, NotImplementedError, ValueError, struct.error,
                OverflowError) as exc:
            raise QjbError('ERR_QJB_FORMAT: invalid APE or outer ZIP') from exc
        require(before[2] - size <= MAX_ARCHIVE, 'LIMIT', 'host too large')
        view = _PackageView(raw, start, size)
        crc, digest = qjb.transfer(view, size)
        require(crc == expected, 'INTEGRITY', 'embedded package CRC mismatch')
        result = qjb.verify_stream(view)
    require(before == _stamp(path), 'INTEGRITY', 'image changed during verification')
    result['embedded'] = dict(resource=RESOURCE, packageOffset=start, packageSize=size, packageSha256=digest)
    return result


def _compare(raw, package, physical, relative, size):
    raw.seek(physical)
    package.seek(relative)
    while size:
        n = min(size, qjb.CHUNK)
        require(read_exact(raw, n) == read_exact(package, n), 'INTEGRITY', 'physical bytes differ')
        size -= n


def measure(ape, package):
    ape, package = Path(ape), Path(package)
    ape_stamp, package_stamp = _stamp(ape), _stamp(package)
    # verify returns the data offsets from qjb_zip.read_index after checking
    # all content, including the manifest and resource digests.
    members = qjb.verify(package)['members']
    size = package_stamp[2]
    # Bound the host separately from the verified package, using the same budget.
    require(ape_stamp[2] - size <= MAX_ARCHIVE, 'LIMIT', 'host too large for this probe')
    rows = []
    with ape.open('rb') as raw, package.open('rb') as source:
        crc, digest = qjb.transfer(source, size)
        start, _, _ = _package_location(raw, expected_size=size, expected_crc=crc)
        _compare(raw, source, start, 0, size)
        for member in members:
            relative, length = member['dataOffset'], member['size']
            physical = start + relative
            skew = physical % WINDOW
            base = physical - skew
            _compare(raw, source, base + skew, relative, length)
            rows.append(dict(path=member['path'], physicalOffset=physical, size=length,
                             windowBase=base, skew=skew))
    require(ape_stamp == _stamp(ape) and package_stamp == _stamp(package), 'INTEGRITY', 'input changed')
    return dict(resource=RESOURCE, packageOffset=start, packageSize=size,
                packageSha256=digest, windowSize=WINDOW, members=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ape', type=Path)
    parser.add_argument('package', type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(measure(args.ape, args.package), sort_keys=True))
        return 0
    except QjbError as exc:
        print(exc, file=sys.stderr)
    except OSError as exc:
        print(f'ERR_QJB_IO: {exc}', file=sys.stderr)
    except (build_ape.BuildError, zipfile.BadZipFile, NotImplementedError, ValueError, struct.error) as exc:
        print(f'ERR_QJB_FORMAT: {exc}', file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())
