# SPDX-License-Identifier: MIT
"""Private Ubuntu producer for a trusted, freshly linked fat APE and stable QJB."""
import os
from pathlib import Path
import platform
import shutil
import stat
import zipfile

from build_ape import headers
import qjb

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


def embed(ape, package, output):
    """Preserve both input files. Publish only after checking the staged image."""
    if platform.system() != 'Linux' or platform.freedesktop_os_release().get('ID') != 'ubuntu':
        raise RuntimeError('APE production requires Ubuntu')
    ape, package = Path(ape), Path(package)
    output = qjb.publication_target(output)
    before = _stamp(ape), _stamp(package)
    if output.exists():
        qjb.require(not any(output.samefile(p) for p in (ape, package)), 'PATH', 'output aliases input')
    qjb.verify(package)
    # Close both inputs before atomic_output commits the replacement.
    with (qjb.atomic_output(output) as (temp, check),
          ape.open('rb') as host, package.open('rb') as payload):
        shutil.copyfileobj(host, temp, qjb.CHUNK)
        temp.flush()
        # Check the small host before injection. All LOADs must lie in the
        # prefix we compare byte-for-byte after rewriting the ZIP directory.
        slices = headers(Path(temp.name), ())['slices']
        with zipfile.ZipFile(temp, 'r') as archive:
            qjb.require(archive.testzip() is None, 'INTEGRITY', 'damaged host ZIP')
            prefix = archive.start_dir
            names = archive.namelist()
            qjb.require(not any(n.casefold().split('/')[0] == 'qaplet' for n in names),
                        'PATH', 'occupied qaplet resource namespace')
            qjb.require(all(seg['offset'] + seg['size_bytes'] <= prefix
                            for cpu in slices for seg in cpu['load_segments']),
                        'FORMAT', 'ZIP directory overlaps executable')
        check()
        entry = zipfile.ZipInfo(RESOURCE, (1980, 1, 1, 0, 0, 0))
        entry.compress_type = zipfile.ZIP_STORED
        entry.external_attr = 0o100444 << 16
        entry.file_size = os.fstat(payload.fileno()).st_size
        with zipfile.ZipFile(temp, 'a', allowZip64=False) as archive:
            with archive.open(entry, 'w') as member:
                shutil.copyfileobj(payload, member, qjb.CHUNK)
        check()
        temp.seek(0)
        _match(host, temp, prefix)
        with zipfile.ZipFile(temp, 'r') as archive:
            info = archive.getinfo(RESOURCE)
            qjb.require(archive.namelist() == [*names, RESOURCE] and
                        info.compress_type == zipfile.ZIP_STORED and
                        info.file_size == info.compress_size == os.fstat(payload.fileno()).st_size,
                        'INTEGRITY', 'invalid embedded QJB')
            with archive.open(info) as member:
                _match(payload, member, info.file_size)
        qjb.require(before == (_stamp(ape), _stamp(package)), 'INTEGRITY', 'input changed')
        os.fchmod(temp.fileno(), 0o755)
