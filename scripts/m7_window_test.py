# SPDX-License-Identifier: MIT
"""Exercise the actual Installer CLI and a short-lived standalone resource reader."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile


def probe(cli):
    def run(*args, fail=False):
        process = subprocess.run([*argv, *args], cwd=root, capture_output=True, timeout=45)
        record = dict(args=args, exit=process.returncode, stdout=process.stdout.decode(), stderr=process.stderr.decode())
        print(json.dumps(record), flush=True)
        if process.returncode != int(fail) or (fail and (not process.stderr or process.stdout)):
            raise RuntimeError(record)
        return record['stderr'] if fail else json.loads(record['stdout'])

    argv = ([] if os.name == 'nt' else ['bash']) + [str(cli.resolve(strict=True))]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        app = root / 'app'
        app.mkdir()
        source = Path(__file__).resolve().parents[1] / 'tests/fixtures/m7/windows.mjs'
        (app / 'main.mjs').write_bytes(source.read_bytes())
        ui = root / 'ui'
        ui.mkdir()
        app_root = source.parents[3] / 'examples/data-explorer/app'
        (ui / 'test.mjs').write_bytes(source.with_name('explorer-ui.mjs').read_bytes())
        (ui / 'ui.mjs').write_bytes((app_root / 'ui.js').read_bytes())
        (ui / 'search.mjs').write_bytes((app_root / 'search.mjs').read_bytes())
        result = subprocess.run([*argv, 'run', '--compat=node', 'ui/test.mjs'], cwd=root, check=True,
                                timeout=8, capture_output=True, text=True)
        if result.stdout.strip() != 'Reload, cancellation, retry and literal filters ok' or result.stderr:
            raise ValueError('UI regression did not finish')
        print(json.dumps(dict(ui=result.stdout.strip())), flush=True)
        data = bytes(range(256)) * 4097
        nested = app / 'inline'
        nested.mkdir()
        asset = nested / 'records.bin'
        asset.write_bytes(data)
        for cmd, name in [('pack', 'bad.qjb'), ('compile', 'bad.com')]:
            error = run(cmd, 'app', '--store', 'app/inline/records.bin', '-o', name, fail=True)
            if 'outside' not in error or asset.read_bytes() != data or set(root.iterdir()) != {app, ui}:
                raise ValueError('Nested input was copied, removed or modified')
        asset.rename(root / 'data.bin')
        nested.rmdir()
        bundle = run('pack', 'app', '--store', 'data.bin', '-o', 'resource.qjb')
        sidecar = root / 'assets.qap'
        offset = int(bundle['offset'])
        if offset != 65536 or bundle['sha256'] != sha256(data).hexdigest():
            raise ValueError('Unexpected layout')
        with zipfile.ZipFile(root / 'resource.qjb') as qjb:
            if any(n.endswith('records.bin') for n in qjb.namelist()):
                raise ValueError('Unexpected copy of the resource')
        # Generated index must not alter ordinary entry-point selection.
        source = app / 'main.mjs'
        source.unlink()
        run('compile', 'app', '--store', 'data.bin', '-o', 'empty.com', fail=True)
        (app / 'start.mjs').write_text("throw Error('Never execute this app during inspection');\n")
        single = run('compile', 'app', '--store', 'data.bin', '-o', 'single.com')
        (app / 'alternate.mjs').write_text('export {};\n')
        run('compile', 'app', '--store', 'data.bin', '-o', 'ambiguous.com', fail=True)
        run('compile', 'app', '--store', 'data.bin', '--entry', 'start.mjs', '-o', 'chosen.com')
        for file in ('single.com', 'chosen.com'):
            inspected = run('inspect', file, '--assets', '--json')
            verified = run('verify', file, '--assets')
            if (inspected['integrity'] != 'framing-only' or 'sha256' in inspected or
                    verified['integrity'] != 'matches-unsigned-qjb' or verified['sha256'] != bundle['sha256']):
                raise ValueError('Incorrect APE identity')
        exe = root / 'single.com'
        original_ape = exe.read_bytes()
        for position in (0, int(single['offset']) - 1, int(single['offset']) + 1, len(original_ape) - 1):
            bad = bytearray(original_ape)
            bad[position] ^= 1
            exe.write_bytes(bad)
            run('verify', 'single.com', '--assets', fail=True)
            run('inspect', 'single.com', '--assets', fail=position != int(single['offset']) + 1)
        if list(root.glob('.qaplet-inspect-*')):
            raise ValueError('Leftover inspection directory')
        original = sidecar.read_bytes()
        sidecar.rename(root / 'saved.qap')
        run('run', 'resource.qjb', fail=True)
        for option in ('default', 'positional'):
            sidecar.write_bytes(original)
            record = run('run', 'resource.qjb', '--', option)
            if record['readers'] != 2 or record['recovered'] is not True:
                raise ValueError(record)
            changed = bytearray(original)
            changed[offset + 262144] ^= 1
            sidecar.write_bytes(changed)
            run('verify', 'resource.qjb', '--assets', fail=True)
            record = run('run', 'resource.qjb', '--', option, 'corrupt')
            if record['rejections'] != 32 or record['recovered'] is not True:
                raise ValueError(record)


if __name__ == '__main__':
    probe(Path(sys.argv[1]))
