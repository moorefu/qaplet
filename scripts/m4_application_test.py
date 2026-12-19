# SPDX-License-Identifier: MIT
"""Exercise opt-in M4 applications over loopback TLS, then consume the downloads offline."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile

import npm_inputs
from m4_client_test import credentials, invoke, server

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'
SALT_VERSIONS = ('3006.23', '3008.6')


def build(root, tool, output, name, source, *options):
    bundle = output / (name + '.qjb')
    app = output / (name + '.com')
    invoke(root, tool, 'pack', source, *options, '-o', bundle)
    invoke(root, tool, 'verify', bundle, '--portable')
    invoke(root, tool, 'compile', bundle, '-o', app)
    return app


def salt_inputs(root, tool, cache):
    # Let the real profile choose its host and pins without duplicating the manifest.
    shutil.copyfile(EXAMPLES / 'onedir-bootstrap/salt.mjs', root / 'salt.mjs')
    (root / 'profile.mjs').write_text(
        "import {salt} from './salt.mjs';\nconsole.log(JSON.stringify(salt));\n", encoding='utf-8')
    profile = json.loads(invoke(root, tool, 'run', '--compat=node', 'profile.mjs'))
    suffix = {
        'salt-onedir/win32-x64': 'windows-amd64.zip',
        'salt-onedir/linux-x64': 'linux-x86_64.tar.xz',
        'salt-onedir/linux-arm64': 'linux-arm64.tar.xz',
    }[profile['id']]
    releases = profile['releases']
    if tuple(item['version'] for item in releases) != SALT_VERSIONS:
        raise RuntimeError('Unexpected Salt release order')
    archives = {}
    for item in releases:
        version = item['version']
        name = f'salt-{version}-onedir-{suffix}'
        archives[version] = (cache / 'sources' / f'salt-{version}' / name, item['sha256'])
    return archives


def reject_digest(root, app, url, dest, sha256, sha512):
    # invoke(ok=False) specifically requires a TLS error. Here TLS must succeed.
    loader = [] if os.name == 'nt' else ['/bin/bash']
    for bad256, bad512 in [('0' * 64, sha512), (sha256, '0' * 128)]:
        result = subprocess.run([*loader, app, url, 'issuer.pem', dest, bad256, bad512],
                                cwd=root, capture_output=True, timeout=20)
        if result.returncode != 1 or result.stdout or b'Digest mismatch' not in result.stderr:
            raise RuntimeError(('Expected digest rejection', result.returncode,
                                result.stdout, result.stderr))
        if any((root / dest).parent.iterdir()):
            raise RuntimeError('Rejected download left files in the received npm cache')
    print('Rejected incorrect SHA-256 and SHA-512 without residue', flush=True)


def download(root, app, url, dest, size, sha256, sha512=None):
    args = [url, 'issuer.pem', dest, sha256]
    if sha512 is not None:
        args.append(sha512)
    receipt = json.loads(invoke(root, app, *args, timeout=120))
    # Check the bytes actually written, independently of the JS streaming hashes.
    target = root / dest
    a, b = hashlib.sha256(), hashlib.sha512()
    with target.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            a.update(chunk)
            b.update(chunk)
    if (target.stat().st_size != size or a.hexdigest() != sha256 or
            (sha512 is not None and b.hexdigest() != sha512) or
            receipt != dict(bytes=size, sha256=sha256, sha512=b.hexdigest())):
        raise RuntimeError(f'Incorrect download or receipt for {dest}')


def receive(root, tool, cache, app, salt):
    commander = npm_inputs.read_lock(npm_inputs.LOCK)['packages']['commander']
    if commander['version'] != '15.0.0':
        raise RuntimeError('Expected Commander 15.0.0')
    record = commander['archive']
    sha256 = record['sha256']
    sha512 = base64.b64decode(record['integrity'].removeprefix('sha512-'), validate=True).hex()
    name = record['file']
    archives = salt_inputs(root, tool, cache) if salt else {}
    files = {'/' + name: cache / 'npm-m3-02' / name}
    for path, _ in archives.values():
        files['/' + path.name] = path
    for path in files.values():
        if not path.is_file():
            raise FileNotFoundError(path)

    credentials(root)
    (root / 'npm').mkdir()
    with server(root, ssl.TLSVersion.TLSv1_3, files=files) as base:
        url, dest = base + '/' + name, 'npm/' + name
        reject_digest(root, app, url, dest, sha256, sha512)
        download(root, app, url, dest, record['size_bytes'], sha256, sha512)
        for path, digest in archives.values():
            download(root, app, base + '/' + path.name, path.name, path.stat().st_size, digest)
    return {version: path.name for version, (path, _) in archives.items()}


def offline_commander(root, tool, output):
    source = root / 'transform'
    source.mkdir()
    shutil.copyfile(EXAMPLES / 'commander-transform.mjs', source / 'main.mjs')
    app = build(root, tool, output, 'commander', source, '--npm', 'commander', '--npm-cache', 'npm')
    (root / 'input.txt').write_bytes(b'Hello Qaplet!\n')
    result = invoke(root, app, '--source', 'input.txt', '--output', 'upper.txt')
    if result.strip() != b'converted' or (root / 'upper.txt').read_bytes() != b'HELLO QAPLET!\n':
        raise RuntimeError('Standalone Commander transform failed')


def offline_install(root, tool, output):
    source = EXAMPLES / 'install-bootstrap'
    app = build(root, tool, output, 'install-bootstrap', source)
    result = invoke(root, app, 'installed')

    def contents(directory):
        return {p.relative_to(directory): p.read_bytes() for p in directory.rglob('*') if p.is_file()}

    expected = contents(source / 'assets')
    if (not expected or contents(root / 'installed') != expected or
            result.strip() != f'Installed {len(expected)} files'.encode()):
        raise RuntimeError('Offline bootstrap did not install the packaged assets')


def offline_salt(root, tool, output, archives):
    app = build(root, tool, output, 'onedir-bootstrap', EXAMPLES / 'onedir-bootstrap')
    old, new = SALT_VERSIONS
    for action, current, previous in [('install', old, None), ('upgrade', new, old),
                                      ('rollback', old, new)]:
        args = [] if action == 'rollback' else [current, archives[current]]
        for command in [(action, 'box', *args), ('health', 'box')]:
            state = json.loads(invoke(root, app, *command, timeout=600))
            if (state['action'] != command[0] or state['current'] != current or
                    state['previous'] != previous or state['pending'] is not None):
                raise RuntimeError(('Unexpected Salt selection', state))


def suite(tool, cache, output, salt):
    output.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix='m4-') as tmp:
        root = Path(tmp)
        app = build(root, tool, output, 'm4-download', EXAMPLES / 'm4-download')
        archives = receive(root, tool, cache, app, salt)
        # The TLS listener is closed. Only received inputs are passed to the applications.
        offline_commander(root, tool, output)
        offline_install(root, tool, output)
        if salt:
            offline_salt(root, tool, output, archives)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tool', type=Path)
    parser.add_argument('--cache', required=True, type=Path, help='repository .cache directory')
    parser.add_argument('--output', required=True, type=Path, help='new directory for QJB and APE files')
    parser.add_argument('--salt', action='store_true', help='exercise the real Salt Onedir archives')
    args = parser.parse_args()
    suite(args.tool.resolve(strict=True), args.cache.resolve(strict=True), args.output.resolve(), args.salt)
