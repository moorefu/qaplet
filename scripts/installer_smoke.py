# SPDX-License-Identifier: MIT
"""Offline opt-in installer profile smoke test. Supply the single-file tool."""
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile


def vectors(root):
    files = [('a', b'ok'), ('sub/f', b'x' * 70000)]

    def zip_entries(name, rows):
        with zipfile.ZipFile(root / name, 'w') as z:
            for path, data in rows:
                z.writestr(path, data, compress_type=zipfile.ZIP_DEFLATED)

    zip_entries('ok.zip', files)
    zip_entries('bad-case.zip', files + [('A', b'oops')])
    zip_entries('bad-path.zip', files + [('../escape', b'no')])
    zip_entries('bad-reserved.zip', [('aux.txt', b'no')])
    data = bytearray((root / 'ok.zip').read_bytes())
    data[31] ^= 4
    (root / 'bad-crc.zip').write_bytes(data)
    for suffix in ('tar', 'tar.gz', 'tar.xz', 'link', 'outside', 'cycle'):
        link = suffix in ('link', 'outside', 'cycle')
        name = ('bad-' if link and suffix != 'link' else '' if link else 'ok.') + suffix
        file = root / (name + '.tar' if link else name)
        with tarfile.open(file, 'w:' + suffix.partition('.')[2]) as t:
            for path, content in files:
                entry = tarfile.TarInfo(path)
                entry.size = len(content)
                t.addfile(entry, io.BytesIO(content))
            if link:
                entry = tarfile.TarInfo('link')
                entry.type = tarfile.SYMTYPE
                entry.linkname = dict(link='a', outside='../escape', cycle='link')[suffix]
                t.addfile(entry)
        if not link:
            (root / ('bad-short.' + suffix)).write_bytes(file.read_bytes()[:-1])
    (root / 'inputs.json').write_text(json.dumps({
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir() if p.is_file()
    }), encoding='utf-8')


def run(binary):
    exe = Path(binary).resolve(strict=True)
    fixtures = Path(__file__).resolve().parents[1] / 'tests/fixtures/installer'
    with tempfile.TemporaryDirectory(prefix='installer smoke ') as tmp:
        root = Path(tmp)
        vectors(root)
        for name in ['fs', 'codec', 'archive']:
            src = root / (name + '.mjs')
            shutil.copyfile(fixtures / src.name, src)
            args = ['--', 'stream'] if name == 'codec' else []
            cmd = ([] if os.name == 'nt' else ['/bin/bash']) + [exe, 'run', '--compat=node', src.name]
            subprocess.run(cmd + args, cwd=root, timeout=60, check=True)


if __name__ == '__main__':
    run(sys.argv[1])
