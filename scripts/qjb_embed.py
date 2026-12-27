# SPDX-License-Identifier: MIT
"""Embed a verified QJB into a prebuilt host without invoking a compiler."""
import os
from pathlib import Path
import platform
import shutil
import stat
import zipfile

from build_ape import headers
import qjb
from qjb_zip import CENTRAL, END

RESOURCE = 'qaplet/app.qjb'


def _stamp(path):
    info = qjb.plain_stat(path)
    qjb.require(stat.S_ISREG(info.st_mode), 'PATH', 'expected regular input')
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _match(source, actual, size):
    source.seek(0)
    while size:
        n = min(size, qjb.CHUNK)
        qjb.require(qjb.read_exact(source, n) == qjb.read_exact(actual, n),
                    'INTEGRITY', 'embedded bytes changed')
        size -= n


def _restore_host_directory(host, temp, original, size, resource=RESOURCE):
    # Newer zipfile writers clear the UTF-8 flag on ASCII names when
    # reserializing the central directory. The original local records stay
    # unchanged, so retain the matching original directory bytes as well.
    from qjb_offsets import _host_directory

    temp.flush()
    start, count = _host_directory(temp, os.fstat(temp.fileno()).st_size)
    length = size - END.size - original[0]
    appended = CENTRAL.size + len(resource.encode('ascii'))
    qjb.require(count == original[1] + 1 and
                start + length + appended + END.size == os.fstat(temp.fileno()).st_size,
                'FORMAT', 'unexpected appended directory layout')
    host.seek(original[0])
    temp.seek(start)
    temp.write(qjb.read_exact(host, length))
    temp.flush()


def embed(ape, package, output):
    """Preserve both input files. Publish only after checking the staged image."""
    _attach(ape, package, output, RESOURCE, zipfile.ZIP_STORED)


def embed_builder(cli, worker, output):
    """Install a private CLI-only QJB without occupying the app-host namespace."""
    qjb.check_portable(qjb.verify(worker))
    _attach(cli, worker, output, "tools/resource-cli.qjb", zipfile.ZIP_STORED)


def embed_tool(cli, host, output):
    """Build the optional self-contained tool using the same ZIP layout checks."""
    _attach(cli, host, output, "qaplet/app-host.com", zipfile.ZIP_DEFLATED)


def _attach(ape, package, output, resource, method):
    if platform.system() not in ('Windows', 'Linux'):
        raise RuntimeError('QJB embedding requires Windows or Linux')
    from qjb_offsets import _host_directory, verify_embedded

    ape, package = Path(ape), Path(package)
    output = qjb.publication_target(output)
    before = _stamp(ape), _stamp(package)
    if output.exists():
        qjb.require(not any(output.samefile(p) for p in (ape, package)), 'PATH', 'output aliases input')
    if resource == RESOURCE:
        qjb.verify(package)
    # Close both inputs before atomic_output commits the replacement.
    with (qjb.atomic_output(output) as (temp, check),
          ape.open('rb') as host, package.open('rb') as payload):
        shutil.copyfileobj(host, temp, qjb.CHUNK)
        temp.flush()
        # Check the small host before injection. All LOADs must lie in the
        # prefix we compare byte-for-byte after rewriting the ZIP directory.
        original = _host_directory(host, before[0][2])
        slices = headers(Path(temp.name), ())['slices']
        with zipfile.ZipFile(temp, 'r') as archive:
            qjb.require(archive.testzip() is None, 'INTEGRITY', 'damaged host ZIP')
            prefix = archive.start_dir
            names = archive.namelist()
            qjb.require((prefix, len(names)) == original, 'FORMAT', 'unexpected original directory')
            qjb.require(not any(n.casefold().split('/')[0] == 'qaplet' for n in names),
                        'PATH', 'occupied qaplet resource namespace')
            qjb.require(all(seg['offset'] + seg['size_bytes'] <= prefix
                            for cpu in slices for seg in cpu['load_segments']),
                        'FORMAT', 'ZIP directory overlaps executable')
        check()
        entry = zipfile.ZipInfo(resource, (1980, 1, 1, 0, 0, 0))
        entry.compress_type = method
        # Encode the same POSIX attributes even when the producer runs on Windows.
        entry.create_system = 3
        entry.external_attr = 0o100444 << 16
        entry.file_size = os.fstat(payload.fileno()).st_size
        with zipfile.ZipFile(temp, 'a', allowZip64=False) as archive:
            with archive.open(entry, 'w') as member:
                shutil.copyfileobj(payload, member, qjb.CHUNK)
        check()
        _restore_host_directory(host, temp, original, before[0][2], resource)
        temp.seek(0)
        _match(host, temp, prefix)
        with zipfile.ZipFile(temp, 'r') as archive:
            info = archive.getinfo(resource)
            qjb.require(archive.namelist() == [*names, resource] and
                        info.compress_type == method and
                        (method != zipfile.ZIP_STORED or info.file_size == info.compress_size) and
                        info.file_size == os.fstat(payload.fileno()).st_size,
                        'INTEGRITY', 'invalid embedded QJB')
            with archive.open(info) as member:
                _match(payload, member, info.file_size)
        if resource == RESOURCE:
            verify_embedded(Path(temp.name))
        qjb.require(before == (_stamp(ape), _stamp(package)), 'INTEGRITY', 'input changed')
        if os.name != 'nt':
            os.fchmod(temp.fileno(), 0o755)
