# SPDX-License-Identifier: MIT
"""Drive two live Installer instances compiled from the same private runtime archive."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile


def probe(cli, factory, *, archive=None):
    shell = [] if os.name == 'nt' else ['bash']
    with TemporaryDirectory() as folder:
        root = Path(folder)
        app = root / 'app'
        app.mkdir()
        repo = Path(__file__).resolve().parents[1]
        fixture = 'installer/archive-runtime.mjs' if archive else 'm7/runtime.mjs'
        shutil.copyfile(repo / 'tests/fixtures' / fixture, app / 'main.mjs')
        shutil.copyfile(repo / 'examples/data-explorer/app/reference.mjs', root / 'reference.mjs')
        if archive:
            shutil.copyfile(archive, root / 'input')
        else:
            (root / 'input').write_bytes(bytes(range(256)) * 4096)
        subprocess.run([*shell, cli.resolve(strict=True), 'pack', 'app', '--store', 'input', '-o', 'reader.qjb'],
                       cwd=root, timeout=45, check=True)
        with zipfile.ZipFile(root / 'reader.qjb') as archive:
            (root / 'asset-index.mjs').write_bytes(archive.read('app/asset-index.mjs'))
            (root / 'runtime.mjs').write_bytes(archive.read('app/main.mjs'))
        # The builder copies the probe without its executable bit. The APE
        # loader needs execute permission, even when invoked through Bash.
        probe_exe = root / 'builtin-factory.com'
        shutil.copyfile(factory.resolve(strict=True), probe_exe)
        probe_exe.chmod(0o700)
        receipt = subprocess.run([*shell, probe_exe, '--resource-runtimes'],
                                 cwd=root, stdout=subprocess.PIPE, timeout=45, check=True, text=True)
        expected = [f'{name} returned {code}, peer read after GC, both quiescent'
                    for name, code in [('cancel', 0), ('abandon', 7), ('exhaust', 11)]]
        if receipt.stdout.splitlines() != expected:
            raise ValueError(receipt.stdout)
        print(receipt.stdout, end='')


if __name__ == '__main__':
    probe(*map(Path, sys.argv[1:]))
