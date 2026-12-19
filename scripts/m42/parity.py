# SPDX-License-Identifier: MIT
"""Complete the supplied M4 application's source and QJB checks after m4_application_test."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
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
    def launch(name, *args):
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
        return invoke(root, tool, *command, '--', *args, timeout=120)

    (root/'input.txt').write_bytes(b'Hello Qaplet!\n')
    check(launch('commander', '--source', 'input.txt', '--output', 'upper.txt').strip() == b'converted'
          and (root/'upper.txt').read_bytes() == b'HELLO QAPLET!\n', 'commander')
    check(launch('install-bootstrap', 'installed').strip() == b'Installed 2 files', 'installer')
    with zipfile.ZipFile(apps/'install-bootstrap.qjb') as z:
        for path in ('config/default.json', 'welcome.txt'):
            check((root/'installed'/path).read_bytes() == z.read('app/assets/' + path), path)
    credentials(root)
    payload = root / 'blob'
    data = bytes(range(256))*16385
    payload.write_bytes(data)
    with server(root, ssl.TLSVersion.TLSv1_3, {'/blob': payload}) as base:
        expected = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                        sha512=hashlib.sha512(data).hexdigest())
        receipt = launch('m4-download', base+'/blob', 'issuer.pem', 'copy.bin',
                         expected['sha256'], expected['sha512'])
        check(json.loads(receipt) == expected and (root/'copy.bin').read_bytes() == data, 'download')
    archives = salt_inputs(root, tool, cache)
    old, new = archives
    for version in archives:
        path, digest = archives[version]
        dest = root/path.name
        shutil.copyfile(path, dest)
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
