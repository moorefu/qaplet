# SPDX-License-Identifier: MIT
"""Exercise STORE commands beyond the bounded child stdout capture budget."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def probe(cli):
    argv = ([] if os.name == 'nt' else ['bash']) + [str(cli.resolve(strict=True))]
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        (root / 'app').mkdir()
        (root / 'payload').write_bytes(b'input')
        (root / 'app/start.mjs').write_text("throw Error('Unexpected execution');\n")
        for i in range(2200):
            (root / 'app' / ('a%04d-' % i + 'x' * 170)).write_bytes(b'x')

        def run(*args):
            p = subprocess.run([*argv, *args], cwd=root, capture_output=True, timeout=90)
            print(json.dumps(dict(args=args, code=p.returncode, stdout_bytes=len(p.stdout),
                                  stderr=p.stderr.decode()[:512])), flush=True)
            p.check_returncode()
            return p.stdout

        run('pack', 'app', '-o', 'plain.qjb')
        text = run('inspect', 'plain.qjb', '--json')
        if len(text) <= 1024 * 1024 or len(json.loads(text)['members']) != 2204:
            raise ValueError('Expected a valid large description')
        run('pack', 'app', '--store', 'payload', '-o', 'large.qjb')
        for verb in ('inspect', 'verify'):
            info = json.loads(run(verb, 'large.qjb', '--assets'))
            if info['size'] != 5 or info['store'] != 'assets.qap':
                raise ValueError('Wrong STORE member')
        run('compile', 'app', '--store', 'payload', '-o', 'large.com')
        if json.loads(run('verify', 'large.com', '--assets'))['store'] != 'APE':
            raise ValueError('Wrong host layout')


if __name__ == '__main__':
    probe(Path(sys.argv[1]))
