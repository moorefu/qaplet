# SPDX-License-Identifier: MIT
"""Build and verify a mixed APE and ZIP64 pair with the portable Installer."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile


def probe(cli):
    shell = [] if os.name == 'nt' else ['bash']
    cli = cli.resolve(strict=True)

    def run(*args, fail=False, launch=False):
        command = [*shell, root / 'mixed.com' if launch else cli, *args]
        p = subprocess.run(command, cwd=root, capture_output=True, timeout=60, text=True)
        print(json.dumps(dict(args=args, launch=launch, exit=p.returncode, out=p.stdout, error=p.stderr)), flush=True)
        if p.returncode != int(fail) or (fail and (p.stdout or not p.stderr)):
            raise RuntimeError(command)
        if not fail:
            return json.loads(p.stdout)

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        app = root / 'app'
        app.mkdir()
        source = Path(__file__).resolve().parents[1] / 'tests/fixtures/m7/mixed.mjs'
        shutil.copyfile(source, app / 'main.mjs')
        small, large = b'ABCD', bytes(range(256)) * 4096
        (root / 'small').write_bytes(small)
        (root / 'large').write_bytes(large)
        exe, side = root / 'mixed.com', root / 'assets.qap'
        pack = ['compile', 'app', '--store', 'small', '--external', 'large', '--entry', 'main.mjs', '-o']
        run('pack', *pack[1:], 'bad.qjb', fail=True)
        run(*pack[:5], 'app/main.mjs', '-o', 'bad.com', fail=True)
        exe.write_bytes(b'existing')
        run(*pack, 'mixed.com', fail=True)
        if side.exists() or exe.read_bytes() != b'existing':
            raise ValueError('Mixed pair rollback changed an unrelated path')
        exe.unlink()
        built = run(*pack, 'mixed.com')
        verified = run('verify', 'mixed.com', '--assets')
        for report in [built, verified]:
            if (report['sha256'] != sha256(small).hexdigest() or report['store'] != 'APE'
                    or report['sidecar']['sha256'] != sha256(large).hexdigest()
                    or not report['sidecar']['zip64']):
                raise ValueError(report)
        info = run('inspect', 'mixed.com', '--assets', '--json')
        if 'sha256' in info or 'sha256' in info['sidecar']:
            raise ValueError('Inspection claimed a payload digest')
        for path, expected in [(exe, small), (side, large)]:
            with zipfile.ZipFile(path) as archive:
                if archive.read('assets/data') != expected:
                    raise ValueError('Resource in wrong container')
        result = run(launch=True)
        if result != dict(embedded=small.hex(), external=large[-4:].hex(), locations=[False, True]):
            raise ValueError(result)
        original = side.read_bytes()
        run(*pack, 'duplicate.com', fail=True)
        if side.read_bytes() != original or (root / 'duplicate.com').exists():
            raise ValueError('Existing pair changed')
        side.unlink()
        run(launch=True, fail=True)
        run('inspect', 'mixed.com', '--assets', fail=True)
        side.write_bytes(original[:-1])
        run(launch=True, fail=True)
        changed = bytearray(original)
        changed[int(built['sidecar']['offset']) + len(large) - 1] ^= 1
        side.write_bytes(changed)
        run('verify', 'mixed.com', '--assets', fail=True)
        run(launch=True, fail=True)
        side.unlink()
        (root / 'other').write_bytes(b'x' * len(large))
        run('pack', 'other', '--assets', '-o', 'assets.qap')
        run('verify', 'mixed.com', '--assets', fail=True)
        run(launch=True, fail=True)
        side.write_bytes(original)
        if run(launch=True) != result or list(root.glob('*.work-*')):
            raise ValueError('Mixed pair did not recover')


if __name__ == '__main__':
    probe(Path(sys.argv[1]))
