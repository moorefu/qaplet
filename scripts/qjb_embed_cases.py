# SPDX-License-Identifier: MIT
"""Relocatable ZipOS probe and its ten independent read checks."""
from enum import IntEnum
from itertools import count
import os
import shutil
import subprocess
import zipfile

import qjb
import qjb_embed
from qjb_manifest import canonical
from qjb_zip import APP, LOCAL

RESOURCE = 'qaplet/app.qjb'
MISSING_METADATA = '.qaplet/absent.json'  # Never a valid v1 metadata member.


class Status(IntEnum):
    """Probe exit codes from tests/native/qjb_embed.c, before Windows encoding."""
    PROBE_OK = 0
    FIXTURE_ERROR = 2
    ZIP_OPEN_FAILED = 3
    PREAD_FAILED = 4
    DUP_FAILED = 5
    CLOEXEC_FAILED = 6
    INDEX_REJECTED = 7
    MEMBER_MISSING = 8
    READ_FAILED = 9
    ENV_REJECTED = 10


def _prepare_decoys(host, cwd, entry, details):
    # Avoid collisions with a real app member or an implied directory.
    taken = {m['path'].split('/')[1].casefold() for m in details['members']}
    missing = next(f'cwd-only-{n}.mjs' for n in count() if f'cwd-only-{n}.mjs' not in taken)
    source = cwd / 'app'
    path = cwd / entry['path']
    path.parent.mkdir(parents=True)
    bait = b'// cwd entry\n'
    path.write_bytes(bait if entry['size'] != len(bait) else bait + b'\n')
    (source / missing).write_bytes(b'// cwd only\n')
    # Preserve explicit entries (including app/app/...) and module type.
    (source / APP).parent.mkdir()
    (source / APP).write_bytes(canonical(details['manifest']))
    package = cwd / 'app.qjb'
    qjb.pack(source, package)
    for name in (RESOURCE, 'zip/' + RESOURCE):
        path = cwd / name
        path.parent.mkdir(parents=True)
        shutil.copyfile(package, path)
    (cwd / MISSING_METADATA).parent.mkdir()
    (cwd / MISSING_METADATA).write_bytes(b'cwd')
    qjb_embed.embed(host, package, cwd / 'other.com')


def prepare_probe(host, package, directory):
    """Prepare a small replay set from a supplied probe and nonempty entry on Ubuntu."""
    directory.mkdir()
    moved = directory / 'moved host'
    moved.mkdir()
    image = directory / 'probe.com'
    qjb_embed.embed(host, package, image)
    image = image.rename(moved / 'renamed.com')
    shutil.copyfile(host, moved / 'bare.com')
    details = qjb.verify(package)
    entry = next(m for m in details['members'] if m['path'] == details['manifest']['entry'])
    if not entry['size']:
        raise ValueError('need a nonempty member for the CRC case')
    _prepare_decoys(host, directory / 'cwd', entry, details)

    # Read lengths from this member's local header. Another host resource
    # may contain the exact same payload earlier in the file.
    with zipfile.ZipFile(image) as archive:
        offset = archive.getinfo(RESOURCE).header_offset
    data = image.read_bytes()
    name_size, extra_size = LOCAL.unpack_from(data, offset)[-2:]
    start = offset + LOCAL.size + name_size + extra_size
    for name, delta in [('frame', 0), ('crc', entry['dataOffset'])]:
        bad = bytearray(data)
        bad[start + delta] ^= 1
        (moved / (name + '.com')).write_bytes(bad)


def probe_cases(directory, package):
    """Derive independent expectations from the validated inputs."""
    cwd = directory.resolve() / 'cwd'
    moved = directory.resolve() / 'moved host'
    entry = qjb.verify(package)['manifest']['entry']
    alternate = cwd / 'app.qjb'
    if qjb.verify(alternate)['manifest']['entry'] != entry:
        raise ValueError('cwd entry path differs')
    for name in (RESOURCE, 'zip/' + RESOURCE):
        if (cwd / name).read_bytes() != alternate.read_bytes():
            raise ValueError(f'cwd decoy changed: {name}')
    with zipfile.ZipFile(package) as app, zipfile.ZipFile(alternate) as decoy:
        expected = app.read(entry)
        missing, = set(decoy.namelist()) - set(app.namelist())
        bait = decoy.read(entry)
        extra = decoy.read(missing)
    if (bait == expected or not missing.startswith('app/') or not extra or
            (cwd / entry).read_bytes() != bait or (cwd / missing).read_bytes() != extra):
        raise ValueError('invalid cwd controls')

    def case(image, member, code, stdout=b'', **env):
        return image, member, code, stdout, env

    renamed = moved / 'renamed.com'
    bare = moved / 'bare.com'
    # Positive controls prove the alternative package can satisfy both requests.
    yield case(cwd / 'other.com', entry, Status.PROBE_OK, bait)
    yield case(cwd / 'other.com', missing, Status.PROBE_OK, extra)
    yield case(renamed, entry, Status.PROBE_OK, expected)
    yield case(bare, entry, Status.ZIP_OPEN_FAILED)
    yield case(moved / 'frame.com', entry, Status.INDEX_REJECTED)
    yield case(renamed, MISSING_METADATA, Status.MEMBER_MISSING)
    yield case(renamed, missing, Status.MEMBER_MISSING)
    yield case(moved / 'crc.com', entry, Status.READ_FAILED)
    yield case(bare, entry, Status.ENV_REJECTED, COSMOPOLITAN_INIT_ZIPOS='other.com')
    yield case(renamed, entry, Status.ENV_REJECTED, COSMOPOLITAN_DISABLE_ZIPOS='1')


def check_probe(directory, package, loader=None):
    """Replay the same images with an absolute Linux loader or directly on Windows."""
    cwd = directory.resolve() / 'cwd'
    for image, member, code, stdout, env in probe_cases(directory, package):
        cmd = [image, member]
        if loader is not None:
            cmd.insert(0, loader)
        result = subprocess.run(cmd, cwd=cwd, env={**os.environ, **env}, timeout=15, capture_output=True)
        # Cosmo returns the wait status to a native Windows parent.
        status = code << 8 if os.name == 'nt' else int(code)
        print(image.name, member, env, code.name, result.returncode, len(result.stdout))
        if (result.returncode, result.stdout, result.stderr) != (status, stdout, b''):
            raise RuntimeError(f'{image.name}: expected {code.name} ({status}), stderr={result.stderr[:200]!r}')
