#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise archive profiles using a supplied Ubuntu-built Installer and factory."""
import argparse
from hashlib import sha256
import io
import json
import lzma
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory
import zipfile

import installer_smoke
import m7_runtimes

FIXTURES = Path(__file__).resolve().parents[1] / 'tests/fixtures/installer'
MIB = 1 << 20


class Zeroes:
    def read(self, n):
        return bytes(n)


def vectors(root):
    installer_smoke.vectors(root)
    with tarfile.open(root / 'large.gz', 'w:gz', compresslevel=1) as archive:
        item = tarfile.TarInfo('file')
        item.size = 257 * MIB
        archive.addfile(item, Zeroes())
    (root / 'large.xz').write_bytes(lzma.compress((root / 'ok.tar').read_bytes(), preset=7))
    with tarfile.open(root / 'many.tar', 'w') as archive:
        for i in range(12004):
            archive.addfile(tarfile.TarInfo(f'entry-{i}'))
    (root / 'many.sha').write_text(sha256((root / 'many.tar').read_bytes()).hexdigest())
    with tarfile.open(root / 'deep.tar', 'w') as archive:
        archive.addfile(tarfile.TarInfo('d/' * 32 + 'a'))
    # One link, two shallow paths. Only the number of target components varies.
    hashes = {}
    for n in (32, 33):
        path = root / f'components-{n}.tar'
        with tarfile.open(path, 'w', format=tarfile.USTAR_FORMAT) as archive:
            archive.addfile(tarfile.TarInfo('file'))
            link = tarfile.TarInfo('alias')
            link.type = tarfile.SYMTYPE
            link.linkname = './' * (n - 1) + 'file'
            archive.addfile(link)
        hashes[path.name] = sha256(path.read_bytes()).hexdigest()
    (root / 'components.json').write_text(json.dumps(hashes), encoding='ascii')
    with zipfile.ZipFile(root / 'inner-zip64.zip', 'w') as archive:
        with archive.open('file', 'w', force_zip64=True) as member:
            member.write(b'abc')
    with zipfile.ZipFile(root / 'extra-zip64.zip', 'w') as archive:
        item = zipfile.ZipInfo('file')
        item.extra = bytes([1, 0, 0, 0])
        archive.writestr(item, b'abc')
    with tarfile.open(root / 'resource.tar', 'w') as archive:
        for name, count in [('data', MIB), ('last', 1)]:
            item = tarfile.TarInfo(name)
            item.size = count
            archive.addfile(item, io.BytesIO(bytes(count)))


def run(binary, factory, large):
    cli = binary.resolve(strict=True)
    shell = [] if os.name == 'nt' else ['bash']
    with TemporaryDirectory(prefix='archive profile ') as tmp:
        root = Path(tmp)
        vectors(root)

        def invoke(*args):
            subprocess.run([*shell, cli, *args], cwd=root, timeout=120, check=True)

        # Exercise the exact factory source with injected stat failures.
        source = FIXTURES.parents[2] / 'src/install_archive.js'
        (root / 'factory.mjs').write_text('export default ' + source.read_text(encoding='utf-8'),
                                          encoding='utf-8')
        shutil.copyfile(FIXTURES / 'archive-owner.mjs', root / 'owner.mjs')
        (root / 'probe.json').write_text(json.dumps(large), encoding='ascii')
        invoke('run', '--compat=node', 'owner.mjs')
        # Inject faults only at the transaction's imports. Use the actual
        # journal, extractor and test archives for both installed versions.
        example = FIXTURES.parents[2] / 'examples/onedir-bootstrap'
        shutil.copyfile(example / 'journal.mjs', root / 'journal.mjs')
        for name in ('transaction-owner.mjs', 'transaction-faults.mjs'):
            shutil.copyfile(FIXTURES / name, root / name)
        transaction = (example / 'transaction.mjs').read_text(encoding='utf-8')
        for service in ('node:fs', 'qaplet:archive'):
            transaction = transaction.replace(f"from '{service}'", "from './transaction-faults.mjs'")
        (root / 'transaction.mjs').write_text(transaction, encoding='utf-8')
        invoke('run', '--compat=node', 'transaction-owner.mjs')
        shutil.copyfile(example.parent / 'large-assets/readers.mjs', root / 'readers.mjs')
        shutil.copyfile(FIXTURES / 'reader-close.mjs', root / 'reader-close.mjs')
        invoke('run', '--compat=node', 'reader-close.mjs')
        shutil.copyfile(FIXTURES / 'archive-budget.mjs', root / 'budget.mjs')

        def budget(*args):
            invoke('run', '--compat=node', 'budget.mjs', '--', *args)

        limits = [1024*MIB, 2048*MIB, 512*MIB, 32768, 48, 32*MIB] if large else [
            128*MIB, 256*MIB, 64*MIB, 12000, 32, 16*MIB]
        for key, value in zip(['maxInputBytes', 'maxDecodedBytes', 'maxFileBytes', 'maxEntries',
                               'maxDepth', 'maxXzMemoryBytes'], limits):
            budget('forbidden', key, str(value + 1))
        budget('components', '48' if large else '32')
        for mode in ['operation', 'nodes', 'reentry', 'default']:
            budget(mode)
        if large:
            budget('large')
        (root / 'app').mkdir()
        shutil.copyfile(FIXTURES / 'archive-resource.mjs', root / 'app/main.mjs')
        invoke('pack', 'app', '--store', 'resource.tar', '-o', 'reader.qjb')
        invoke('run', 'reader.qjb')
        with zipfile.ZipFile(root / 'reader.qjb') as package:
            module = package.read('app/asset-index.mjs').decode()
            index = json.loads(module.split('default', 1)[1].strip().rstrip(';'))
        with (root / 'assets.qap').open('r+b') as f:
            f.seek(int(index['entries'][0]['offset']) + 500000)
            f.write(b'X')
        invoke('run', 'reader.qjb', '--', 'corrupt')
        m7_runtimes.probe(cli, factory, archive=root / 'resource.tar')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cli', type=Path)
    parser.add_argument('factory', type=Path)
    parser.add_argument('--large', action='store_true')
    args = parser.parse_args()
    run(args.cli, args.factory, args.large)
