# SPDX-License-Identifier: MIT
"""Canonical QJB STORE framing and bounded, seekable index validation."""
from dataclasses import dataclass
import os
import re
from struct import Struct
import unicodedata


APP = '.qaplet/app.json'
BUILD = '.qaplet/build-info.json'
RESOURCES = '.qaplet/resources.json'
METADATA = (APP, BUILD, RESOURCES)
MAX_MEMBERS = 8192
MAX_PATH = 512
MAX_FILE = 16 << 20
MAX_TOTAL = 256 << 20
MAX_MANIFEST = 64 << 10
LOCAL = Struct('<4s5H3I2H')
CENTRAL = Struct('<4s6H3I5H2I')
END = Struct('<4s4H2IH')
MAX_ARCHIVE = MAX_TOTAL + MAX_MEMBERS * (LOCAL.size + CENTRAL.size + 2 * MAX_PATH) + END.size
DEVICE = re.compile(r'(con|prn|aux|nul|conin\$|conout\$|(?:com|lpt)[0-9¹²³])', re.I)


class QjbError(ValueError):
    pass


def require(condition, code, message):
    if not condition:
        raise QjbError(f'ERR_QJB_{code}: {message}')


def validate_path(path):
    try:
        length = len(path.encode('utf-8'))
    except UnicodeError as exc:
        raise QjbError('ERR_QJB_PATH: invalid Unicode') from exc
    parts = path.split('/')
    require(length <= MAX_PATH and len(parts) <= 32, 'LIMIT', 'member path too long')
    require(unicodedata.normalize('NFC', path) == path and path.isprintable() and
            not re.search(r'[\x00-\x1f\x7f\\:*?"<>|#%]', path), 'PATH', 'invalid name')
    for part in parts:
        require(part and not part.endswith(('.', ' ')) and
                not DEVICE.fullmatch(part.split('.')[0].rstrip(' ')), 'PATH', 'unsafe path component')


def validate_names(names):
    """Fold by component so adjacent paths expose collisions even in implied directories."""
    previous = ()
    for parts in sorted((name.split('/') for name in names), key=lambda p: tuple(s.casefold() for s in p)):
        for left, right in zip(previous, parts):
            if left.casefold() != right.casefold():
                break
            require(left == right, 'PATH', 'case alias')
        else:
            require(not previous, 'PATH', 'duplicate or file/directory conflict')
        previous = parts
    require(names == sorted(names), 'FORMAT', 'unordered members')
    require(tuple(names[:3]) == METADATA and all(p.startswith('app/') for p in names[3:]),
            'FORMAT', 'expected QJB v1 metadata and app/ members')


def check_size(name, size, total):
    limit = MAX_MANIFEST if name == APP else MAX_FILE
    require(size <= limit and total + size <= MAX_TOTAL, 'LIMIT', 'member or content budget exceeded')


@dataclass(frozen=True)
class Member:
    path: str
    size: int
    crc32: int
    offset: int

    @property
    def data_offset(self):
        return self.offset + LOCAL.size + len(self.path.encode())

    def fields(self):
        # Version 2.0, UTF-8 even for ASCII, STORE, DOS epoch, no extras.
        return 20, 0x800, 0, 0, 33, self.crc32, self.size, self.size, len(self.path.encode()), 0

    def local(self):
        return LOCAL.pack(b'PK\3\4', *self.fields()) + self.path.encode()

    def central(self):
        return CENTRAL.pack(b'PK\1\2', 0x0314, *self.fields(), 0, 0, 0, 0o100644 << 16,
                            self.offset) + self.path.encode()


def write_directory(stream, members):
    start = stream.tell()
    for member in members:
        stream.write(member.central())
    stream.write(END.pack(b'PK\5\6', 0, 0, len(members), len(members), stream.tell() - start, start, 0))


def read_exact(stream, size):
    data = stream.read(size)
    require(len(data) == size, 'FORMAT', 'truncated QJB')
    return data


def read_index(stream):
    """Reject ambiguous framing before consuming payloads. Offsets are absolute."""
    length = stream.seek(0, os.SEEK_END)
    require(length >= END.size, 'FORMAT', 'missing QJB end record')
    require(length <= MAX_ARCHIVE, 'LIMIT', 'archive too large')
    end = stream.seek(-END.size, os.SEEK_END)
    magic, disk, start_disk, on_disk, count, size, start, comment = END.unpack(read_exact(stream, END.size))
    require(magic == b'PK\5\6' and disk == start_disk == comment == 0 and on_disk == count,
            'FORMAT', 'invalid single-disk ZIP32 end record')
    require(count <= MAX_MEMBERS, 'LIMIT', 'too many members')
    require(start + size == end and count * CENTRAL.size <= size <= count * (CENTRAL.size + MAX_PATH),
            'FORMAT', 'invalid central directory range')
    stream.seek(start)
    members = []
    offset = total = 0
    for _ in range(count):
        require(stream.tell() + CENTRAL.size <= end, 'FORMAT', 'missing central record')
        raw = read_exact(stream, CENTRAL.size)
        crc, compressed, unpacked, name_size = CENTRAL.unpack(raw)[7:11]
        require(name_size <= MAX_PATH, 'LIMIT', 'member name too long')
        require(stream.tell() + name_size <= end and compressed == unpacked, 'FORMAT', 'invalid STORE size')
        name = read_exact(stream, name_size)
        try:
            path = name.decode('utf-8')
        except UnicodeError as exc:
            raise QjbError('ERR_QJB_PATH: invalid UTF-8') from exc
        validate_path(path)
        check_size(path, unpacked, total)
        total += unpacked
        # Recompute the entire record including the next legal local offset. This
        # rules out gaps, aliases, overlaps and unrecognised flags or attributes.
        member = Member(path, unpacked, crc, offset)
        require(raw + name == member.central(), 'FORMAT', 'noncanonical central record or offset')
        offset = member.data_offset + unpacked
        require(offset <= start, 'FORMAT', 'payload crosses directory')
        members.append(member)
    require(stream.tell() == end and offset == start, 'FORMAT', 'unaccounted bytes')
    validate_names([m.path for m in members])
    for member in members:
        stream.seek(member.offset)
        header = member.local()
        require(read_exact(stream, len(header)) == header, 'FORMAT', 'local/central header mismatch')
    return members
