# SPDX-License-Identifier: MIT
"""Build once on Ubuntu, then check the loopback mirror on each host."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import ssl
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
WINDOWS = os.name == 'nt'
LOADER = [] if WINDOWS else ['/bin/bash']


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def execute(out, label, cwd, command):
    cmd = [str(x) for x in LOADER + command]
    print(label, *cmd, flush=True)
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=15)
    except subprocess.TimeoutExpired as exc:
        proc = subprocess.CompletedProcess(cmd, 'timeout', exc.stdout or b'', exc.stderr or b'')
    (out / (label + '.stdout')).write_bytes(proc.stdout)
    (out / (label + '.stderr')).write_bytes(proc.stderr)
    save(out / (label + '.json'), dict(command=cmd, cwd=str(cwd), exit=proc.returncode))
    if proc.returncode:
        raise RuntimeError((label, proc.returncode, proc.stderr))
    return proc.stdout


def prepare(args, root):
    bundle = args.artifacts / 'mirror.qjb'
    app = args.artifacts / 'mirror.com'
    manifest = args.artifacts / 'identity.json'
    source = root / 'source' / 'main.mjs'
    source.parent.mkdir()
    shutil.copyfile(HERE / 'mirror' / 'main.mjs', source)
    if args.build:
        if sys.platform != 'linux' or platform.freedesktop_os_release()['ID'] != 'ubuntu':
            raise RuntimeError('Build on Ubuntu')
        args.artifacts.mkdir(parents=True)
        execute(args.out, 'pack', root, [args.tool, 'pack', 'source', '-o', bundle])
        execute(args.out, 'verify', root, [args.tool, 'verify', bundle, '--portable'])
        execute(args.out, 'compile', root, [args.tool, 'compile', bundle, '-o', app])
    hashes = {p.name: digest(p.read_bytes()) for p in (args.tool, source, bundle, app)}
    if args.build:
        save(manifest, hashes)
    elif hashes != json.loads(manifest.read_bytes()):
        raise ValueError('Runtime, source or application digest differs from build')
    helpers = ['m4_client_test.py', 'm4_tls_test.py', 'm41/layers/fixture.py']
    save(args.out / 'meta.json', dict(
        platform=platform.platform(), python=sys.version, openssl=ssl.OPENSSL_VERSION,
        sha256=hashes, runner=digest(Path(__file__).read_bytes()), argv=sys.argv,
        helpers={p: digest((args.repo / 'scripts' / p).read_bytes()) for p in helpers}))
    return {'source': [args.tool, 'run', '--compat=node', 'main.mjs', '--'],
            'qjb': [args.tool, 'run', bundle, '--'], 'ape': [app]}


async def run(args, root):
    sys.path.insert(0, str(args.repo / 'scripts'))
    from m4_client_test import credentials
    from m41.layers.fixture import Fixture, payload, response

    data = {'alpha.bin': payload(131073), 'beta.bin': payload(98311)[::-1]}
    names = list(data)
    pins = [digest(body) for body in data.values()]
    events = names + ['ready']
    expected = dict(
        entries=[dict(name=name, bytes=len(body), sha256=digest(body),
                      discarded=8192 if name == 'alpha.bin' else 0) for name, body in data.items()],
        reads=[','.join(names), *pins], catalogConnections=1,
        watchers=['ready'] * 3, watcherConnections=3, sse=events, ws=events)
    receipt = (json.dumps(expected, separators=(',', ':')) + '\n').encode()

    class Origin(Fixture):
        def __init__(self):
            super().__init__('https', 0, root)
            self.trace = []
            self.active = set()
            self.both = asyncio.Event()
            self.dropped = False

        async def exchange(self, reader, writer, index):
            if writer.get_extra_info('ssl_object').selected_alpn_protocol() != 'http/1.1':
                raise ValueError('wrong ALPN')
            request = await reader.readuntil(b'\r\n\r\n')
            name = next(n for n in names if request.startswith(f'GET /{n} HTTP/1.1\r\n'.encode()))
            self.requests_per_connection[index] += 1
            packet = response(data[name], b'application/octet-stream')
            cut = len(packet) - len(data[name]) + 8192
            writer.write(packet[:cut])
            await writer.drain()
            if name == 'alpha.bin' and not self.dropped:
                self.dropped = True
                self.trace.append([index, name, 'disconnect', 8192])
                return  # Fixture closes TLS before the advertised Content-Length.
            self.active.add(name)
            self.trace.append([index, name, 'waiting', 8192])
            if self.active == set(names):
                self.both.set()
            await self.both.wait()
            writer.write(packet[cut:])
            await writer.drain()
            self.trace.append([index, name, 'sent', len(data[name])])

    commands = prepare(args, root)
    if WINDOWS and 'OPENSSL_CONF' not in os.environ:
        config = root / 'openssl.cnf'
        config.write_text('[req]\ndistinguished_name=dn\n[dn]\n')
        os.environ['OPENSSL_CONF'] = str(config)
    credentials(root)
    for mode, command in commands.items():
        work = root / mode
        if mode != 'source':
            work.mkdir()
        shutil.copyfile(root / 'issuer.pem', work / 'issuer.pem')
        origin = Origin()
        try:
            async with await origin.start() as server:
                port = server.sockets[0].getsockname()[1]
                stdout = await asyncio.to_thread(execute, args.out, mode, work,
                                                 [*command, str(port), *pins])
        finally:
            save(args.out / (mode + '-tls.json'), dict(trace=origin.trace, errors=origin.errors,
                 requests=origin.requests_per_connection, overlap=origin.both.is_set()))
        if (origin.errors or origin.requests_per_connection != [1, 1, 1] or
                not origin.both.is_set() or not origin.dropped or len(origin.trace) != 5):
            raise ValueError('Wrong TLS connection history')
        readback = {name: digest((work / name).read_bytes()) for name in names}
        save(args.out / (mode + '-files.json'), readback)
        if list(readback.values()) != pins or stdout != receipt:
            raise ValueError('File or receipt mismatch: ' + mode)
        print(mode, 'PASS', digest(stdout))
    save(args.out / 'summary.json', dict(passed=list(commands), stdout_sha256=digest(receipt)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=HERE.parents[2])
    parser.add_argument('--tool', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    parser.add_argument('--build', action='store_true', help='create new QJB and APE on Ubuntu')
    parser.add_argument('--scratch', type=Path)
    args = parser.parse_args()
    for key in ('repo', 'tool', 'out', 'artifacts'):
        setattr(args, key, getattr(args, key).resolve())
    args.out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=args.scratch or args.out) as tmp:
        work = Path(tmp).resolve()
        os.environ.update(TMPDIR=str(work), TEMP=str(work), TMP=str(work), HOME=str(work))
        asyncio.run(run(args, work))
