# SPDX-License-Identifier: MIT
"""Drive two live Installer instances compiled from the same private runtime archive."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile


def probe(cli, factory):
    shell = [] if os.name == 'nt' else ['bash']
    with TemporaryDirectory() as folder:
        root = Path(folder)
        app = root / 'app'
        app.mkdir()
        shutil.copyfile(Path(__file__).resolve().parents[1] / 'tests/fixtures/m7/runtime.mjs', app / 'main.mjs')
        (root / 'input').write_bytes(bytes(range(256)) * 4096)
        subprocess.run([*shell, cli.resolve(strict=True), 'pack', 'app', '--store', 'input', '-o', 'reader.qjb'],
                       cwd=root, timeout=45, check=True)
        with zipfile.ZipFile(root / 'reader.qjb') as archive:
            (root / 'asset-index.mjs').write_bytes(archive.read('app/asset-index.mjs'))
            (root / 'runtime.mjs').write_bytes(archive.read('app/main.mjs'))
        receipt = subprocess.run([*shell, factory.resolve(strict=True), '--resource-runtimes'],
                                 cwd=root, stdout=subprocess.PIPE, timeout=45, check=True, text=True)
        expected = [f'{name} returned {code}, peer read after GC, both quiescent'
                    for name, code in [('cancel', 0), ('abandon', 7), ('exhaust', 11)]]
        if receipt.stdout.splitlines() != expected:
            raise ValueError(receipt.stdout)
        print(receipt.stdout, end='')


if __name__ == '__main__':
    probe(*map(Path, sys.argv[1:]))
