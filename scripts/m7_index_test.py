# SPDX-License-Identifier: MIT
"""Opt-in structural checks for the Installer CLI. No user payload is executed."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile


def probe(cli):
    argv = ([] if os.name == 'nt' else ['bash']) + [str(cli.resolve(strict=True))]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        def invoke(*args):
            return subprocess.run([*argv, *args], cwd=root, capture_output=True, timeout=45)

        source = root / 'app'
        source.mkdir()
        (source / 'main.mjs').write_text("throw Error('Inspection ran an application');\n")
        (root / 'data.bin').write_bytes(bytes(262145))
        invoke('pack', 'app', '--store', 'data.bin', '-o', 'good.qjb').check_returncode()
        with zipfile.ZipFile(root / 'good.qjb') as package:
            text = package.read('app/asset-index.mjs').decode()
        index = json.loads(text.removeprefix('export default ').removesuffix(';\n'))
        entry, = index['entries']
        cases = {
            'valid': entry,
            'missing-table': {k: v for k, v in entry.items() if k != 'hashes'},
            'missing-sha': {k: v for k, v in entry.items() if k != 'sha256'},
            'not-array': dict(entry, hashes={}),
            'empty': dict(entry, hashes=[]),
            'short': dict(entry, hashes=entry['hashes'][:1]),
            'extra': dict(entry, hashes=entry['hashes'] + ['0' * 64]),
            'bad-element': dict(entry, hashes=[entry['hashes'][0], None]),
            'bad-hex': dict(entry, hashes=['j' * 64, entry['hashes'][1]]),
            'bad-sha': dict(entry, sha256='0' * 63),
            'wrong-type': dict(entry, sha256=[entry['sha256']]),
            'wrong-value': dict(entry, sha256='0' * 64),
        }
        errors = []
        for name, record in cases.items():
            modified = json.dumps(dict(index, entries=[record]), separators=(',', ':'))
            (source / 'asset-index.mjs').write_bytes(('export default ' + modified + ';\n').encode())
            file = name + '.qjb'
            invoke('pack', 'app', '-o', file).check_returncode()
            for cmd in ['inspect', 'verify']:
                result = invoke(cmd, file, '--assets')
                expected = name == 'valid' or (cmd == 'inspect' and name == 'wrong-value')
                print(json.dumps(dict(case=name, cmd=cmd, expected=expected, status=result.returncode,
                                      stdout=result.stdout.decode(), stderr=result.stderr.decode())), flush=True)
                if expected:
                    result.check_returncode()
                    output = json.loads(result.stdout)
                    expected_label = 'framing-only' if cmd == 'inspect' else 'matches-unsigned-qjb'
                    if not output['readAt'] or not output['stream'] or output['integrity'] != expected_label:
                        errors.append((name, cmd))
                elif result.returncode != 1 or result.stdout or not result.stderr:
                    errors.append((name, cmd))
        if errors:
            raise RuntimeError('Incorrect STORE claims: ' + repr(errors))


if __name__ == '__main__':
    probe(Path(sys.argv[1]))
