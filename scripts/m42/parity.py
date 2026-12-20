# SPDX-License-Identifier: MIT
"""Complete the supplied M4 application's source and QJB checks after m4_application_test."""
import argparse
import hashlib
import json
from pathlib import Path
import os
import subprocess
import ssl
import sys
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from m4_application_test import credentials, invoke, salt_inputs, server


def check(ok, label):
    if not ok:
        raise RuntimeError(label)


def exercise(tool, apps, cache, root, mode):
    def command_for(name):
        app = apps / (name + '.qjb')
        if mode == 'source':
            # Same source bytes and local packages, no package resolver on disk besides the application.
            folder = root / name
            if not folder.exists():
                with zipfile.ZipFile(app) as z:
                    for f in z.namelist():
                        if f.startswith('app/'):
                            z.extract(f, folder)
            command = ['run', '--compat=node', name + '/app/main.mjs']
        else:
            command = ['run', str(app)]
        return [tool, *command, '--']

    def launch(name, *args):
        timeout = 600 if name == 'onedir-bootstrap' else 120
        return invoke(root, *command_for(name), *args, timeout=timeout)

    (root/'input.txt').write_bytes(b'Hello Qaplet!\n')
    check(launch('commander', '--source', 'input.txt', '--output', 'upper.txt').strip() == b'converted'
          and (root/'upper.txt').read_bytes() == b'HELLO QAPLET!\n', 'commander')
    check(launch('install-bootstrap', 'installed').strip() == b'Installed 2 files', 'installer')
    with zipfile.ZipFile(apps/'install-bootstrap.qjb') as z:
        files = {p.removeprefix('app/assets/'): z.read(p) for p in z.namelist()
                 if p.startswith('app/assets/') and not p.endswith('/')}
    folder = root/'installed'
    installed = {p.relative_to(folder).as_posix(): p.read_bytes()
                 for p in folder.rglob('*') if p.is_file()}
    check(installed == files and len(files) == 2, 'installed tree')
    credentials(root)
    payload = root / 'blob'
    data = bytes(range(256))*16385
    payload.write_bytes(data)
    archives = salt_inputs(root, tool, cache)
    routes = {'/'+path.name: path for path, _ in archives.values()}
    routes['/blob'] = payload
    with server(root, ssl.TLSVersion.TLSv1_3, routes) as base:
        expected = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                        sha512=hashlib.sha512(data).hexdigest())
        rejected = root/'rejected'
        rejected.mkdir()
        for key in ('sha256', 'sha512'):
            wrong = {**expected, key: '0' * len(expected[key])}
            loader = [] if os.name == 'nt' else ['/bin/bash']
            bad = subprocess.run([*loader, *command_for('m4-download'), base+'/blob', 'issuer.pem',
                                  'rejected/copy.bin', wrong['sha256'], wrong['sha512']],
                                 cwd=root, timeout=20, capture_output=True)
            check(bad.returncode == 1 and not bad.stdout and b'Digest mismatch' in bad.stderr and
                  not any(rejected.iterdir()), 'digest rejection and cleanup')
            print('rejected', mode, key, flush=True)
        receipt = launch('m4-download', base+'/blob', 'issuer.pem', 'copy.bin',
                         expected['sha256'], expected['sha512'])
        check(json.loads(receipt) == expected and (root/'copy.bin').read_bytes() == data, 'download')
        for path, digest in archives.values():
            receipt = launch('m4-download', base+'/'+path.name, 'issuer.pem', path.name, digest)
            check(json.loads(receipt)['bytes'] == path.stat().st_size, 'archive size')
    old, new = archives
    for version in archives:
        path, digest = archives[version]
        dest = root/path.name
        with dest.open('rb') as src:
            h = hashlib.sha256()
            for block in iter(lambda: src.read(1 << 20), b''):
                h.update(block)
        check(h.hexdigest() == digest, path)
    for action, current, previous in [('install', old, None), ('upgrade', new, old), ('rollback', old, new)]:
        args = [] if action == 'rollback' else [current, archives[current][0].name]
        for cmd in [(action, 'box', *args), ('health', 'box')]:
            state = json.loads(launch('onedir-bootstrap', *cmd))
            check((state['action'], state['current'], state['previous'], state['pending']) ==
                  (cmd[0], current, previous, None), cmd)
    print('PASS', mode, 'commander install-bootstrap m4-download onedir-bootstrap', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tool', type=Path)
    parser.add_argument('apps', type=Path)
    parser.add_argument('cache', type=Path)
    a = parser.parse_args()
    for mode in ('source', 'qjb'):
        with tempfile.TemporaryDirectory(prefix='network parity ') as d:
            exercise(a.tool.resolve(), a.apps.resolve(), a.cache.resolve(), Path(d), mode)


if __name__ == '__main__':
    main()
