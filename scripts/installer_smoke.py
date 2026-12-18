# SPDX-License-Identifier: MIT
"""Offline opt-in installer profile smoke test. Supply the single-file tool."""
import gzip
import hashlib
import lzma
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

    zip_entries('v1.zip', [('version', b'one')])
    zip_entries('v2.zip', [('version', b'two')])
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
                t.addfile(tarfile.TarInfo("end"))
        if not link:
            (root / ('bad-short.' + suffix)).write_bytes(file.read_bytes()[:-1])
    # The second archive starts within read-ahead and extends beyond it.
    tail = (root / 'ok.tar').read_bytes()
    for label, prefix in [('short', tail[:1024] + bytes(1024)), ('long', tail)]:
        for suffix, encode in [('', bytes), ('.gz', gzip.compress), ('.xz', lzma.compress)]:
            (root / ('bad-concat-' + label + '.tar' + suffix)).write_bytes(encode(prefix + tail))
    (root / 'inputs.json').write_text(json.dumps({
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir() if p.is_file()
    }), encoding='utf-8')


def run(binary):
    exe = Path(binary).resolve(strict=True)
    fixtures = Path(__file__).resolve().parents[1] / 'tests/fixtures/installer'
    with tempfile.TemporaryDirectory(prefix='installer smoke ') as tmp:
        root = Path(tmp)
        vectors(root)
        for module in ('journal.mjs', 'transaction.mjs'):
            shutil.copyfile(fixtures.parents[2] / 'examples/onedir-bootstrap' / module, root / module)
        for name in ['fs', 'codec', 'archive', 'transaction-test']:
            src = root / (name + '.mjs')
            shutil.copyfile(fixtures / src.name, src)
            args = ['--', 'stream'] if name == 'codec' else []
            cmd = ([] if os.name == 'nt' else ['/bin/bash']) + [exe, 'run', '--compat=node', src.name]
            subprocess.run(cmd + args, cwd=root, timeout=60, check=True)


def consume(supply, expected):
    """Run the supplier's Installer on both x64 targets, independent of the default SDK."""
    import qjb
    from qjb_preview import compile_app

    binary = supply / 'installer.com'
    if hashlib.sha256(binary.read_bytes()).hexdigest() != expected:
        raise ValueError('Installer executable digest mismatch')
    source = Path(__file__).resolve().parents[1]
    result = {'tool': expected}
    with tempfile.TemporaryDirectory(prefix='installer CLI ') as tmp:
        root = Path(tmp)
        tool = root / 'qaplet.com'
        shutil.copyfile(binary, tool)
        tool.chmod(0o700)
        run(tool)

        def invoke(exe, *args, code=0):
            exe.chmod(0o700)
            loader = [] if os.name == 'nt' else ['/bin/bash']
            p = subprocess.run([*loader, exe, *args], capture_output=True, text=True, cwd=root, timeout=60)
            if p.returncode != code:
                raise ValueError(f'Installer {exe.name}: {p.returncode}: {p.stdout} {p.stderr}')
            return (p.stdout.strip(), p.stderr.strip())

        fixture = source / 'tests/fixtures'
        if invoke(tool, 'run', '--compat=node', fixture / 'modules/runtime-usage.mjs') != ('resourceUsage ok', ''):
            raise ValueError('Runtime resource snapshot failed')
        for name, directory in [('fsync', fixture / 'node-fsync'), ('bootstrap', source / 'examples/onedir-bootstrap')]:
            bundle, app = root / (name + '.qjb'), root / (name + '.com')
            invoke(tool, 'pack', directory, '-o', bundle)
            invoke(tool, 'verify', bundle)
            invoke(tool, 'compile', bundle, '-o', app)
            ref = root / (name + '-reference.qjb')
            qjb.pack(directory, ref, 'main.mjs')
            compile_app(supply / 'app-host.com', ref, ref.with_suffix('.com'))
            for actual in (bundle, app):
                data = actual.read_bytes()
                if data != ref.with_suffix(actual.suffix).read_bytes():
                    raise ValueError('Installer byte mismatch: ' + actual.name)
                result[actual.name] = hashlib.sha256(data).hexdigest()
            if name == 'fsync':
                if (invoke(tool, 'run', bundle, '--', 'data1') != ('fsync ok', '') or
                        invoke(app, 'data2') != ('fsync ok', '')):
                    raise ValueError('File and resource sync failed')
            else:
                expected_error = ('', 'Bootstrap failed: Expected a private bootstrap root')
                if (invoke(tool, 'run', bundle, '--', 'status', 'missing-root', code=1) != expected_error or
                        invoke(app, 'status', 'missing-root', code=1) != expected_error):
                    raise ValueError('Bootstrap private root rejection failed')
                with zipfile.ZipFile(root / 'sample.zip', 'w') as z:
                    z.writestr('salt/version', b'fixture')
                for command in ([tool, 'run', bundle, '--'], [app]):
                    rejection = invoke(*command, 'install', 'box', '3006.23', 'sample.zip', code=1)
                    if 'SHA-256 mismatch' not in rejection[1]:
                        raise ValueError('Unexpected installation failure: ' + str(rejection))
                    state = json.loads(invoke(*command, 'status', 'box')[0])
                    if state['current'] is not None or state['pending'] is not None or state['installed']:
                        raise ValueError('Rejected install changed the selection')
    return result


if __name__ == '__main__':
    run(sys.argv[1])
