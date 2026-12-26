# SPDX-License-Identifier: MIT
"""Build a Desktop Console trial from a supplied network CLI and locked Hono."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / 'examples/desktop-console'
WEB = ROOT / 'examples/m45-console'
sys.path.insert(0, str(ROOT / 'scripts/m43/npm'))
from inputs import LOCK, read_package


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(cache, target):
    manifest, files = read_package(cache, 'node_modules/hono')
    package = WEB / 'package.json'
    if json.loads(package.read_bytes())['dependencies']['hono'] != manifest['version']:
        raise ValueError('Expected the same locked Hono as the Web Console')
    target.mkdir()
    for path in [package, WEB / 'settings.mjs', ROOT / 'examples/desktop-shared/http.mjs', *(EXAMPLE / name for name in
                 ('main.mjs', 'index.html', 'console.js', 'console.css'))]:
        shutil.copyfile(path, target / path.name)
    for name, data in files.items():
        path = target / 'node_modules/hono' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as out:
            out.write(data)


def build(args):
    if sys.platform != 'linux' or platform.freedesktop_os_release()['ID'] != 'ubuntu':
        raise RuntimeError('Build on Ubuntu only')
    out = args.out.resolve()
    out.mkdir(parents=True)
    trial = out / 'trial'
    trial.mkdir()
    prepare(args.cache, trial / 'source')
    tool = trial / 'qaplet.com'
    shutil.copy(args.tool, tool)
    shutil.copyfile(EXAMPLE / 'README.md', trial / 'README.md')
    shutil.copyfile(ROOT / 'LICENSE', trial / 'LICENSE')
    shutil.copyfile(ROOT / 'THIRD_PARTY_NOTICES.md', trial / 'THIRD_PARTY_NOTICES.md')
    for command in [('pack', 'source', '-o', 'desktop.qjb'), ('inspect', 'desktop.qjb', '--json'),
                    ('verify', 'desktop.qjb', '--portable'),
                    ('compile', 'desktop.qjb', '-o', 'desktop.com')]:
        with (out / (command[0] + '.log')).open('wb') as log:
            subprocess.run(['/bin/bash', tool, *command], cwd=trial, check=True, timeout=45,
                           stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
    identity = {path.relative_to(trial).as_posix(): digest(path)
                for path in sorted(trial.rglob('*')) if path.is_file()}
    (trial / 'identity.json').write_text(json.dumps({
        'sha256': identity, 'npm_lock_sha256': digest(LOCK), 'builder_sha256': digest(Path(__file__))
    }, sort_keys=True, indent=2) + '\n')
    receipt = digest(trial / 'identity.json') + '  identity.json'
    (out / 'identity.sha256').write_text(receipt + '\n', encoding='ascii')
    print(receipt)
    archive = out / 'desktop-console.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(trial.rglob('*')):
            if path.is_file():
                member = zipfile.ZipInfo(path.relative_to(trial).as_posix())
                member.external_attr = (0o100755 if path.suffix == '.com' else 0o100644) << 16
                bundle.writestr(member, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    for path in (tool, trial / 'desktop.qjb', trial / 'desktop.com', archive):
        print(digest(path), path.name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('tool', 'cache', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    build(parser.parse_args())
