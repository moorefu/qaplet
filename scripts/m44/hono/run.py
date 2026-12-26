# SPDX-License-Identifier: MIT
"""Build once on Ubuntu, exercise the same offline Hono service on each host."""
import argparse
from contextlib import closing
import hashlib
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import platform
import re
import secrets
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
EXAMPLE = ROOT / 'examples/m44-service'
sys.path.insert(0, str(ROOT / 'scripts/m43/npm'))
from inputs import LOCK, read_package

HOST = '127.0.0.1'
LOADER = [] if os.name == 'nt' else ['/bin/bash']


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def prepare(cache, source):
    manifest, files = read_package(cache, 'node_modules/hono')
    package = json.loads((EXAMPLE / 'package.json').read_bytes())
    check(manifest['version'] == package['dependencies']['hono'] == '4.10.8', 'Hono pin')
    source.mkdir()
    for name in ('main.mjs', 'adapter.mjs', 'index.html', 'package.json'):
        (source / name).write_bytes((EXAMPLE / name).read_bytes())
    for name, data in files.items():
        target = source / 'node_modules/hono' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(data)


def exercise(port, key, results):
    def expect(path, status, expected, body=None, headers=None, method='GET'):
        with closing(HTTPConnection(HOST, port, timeout=5)) as client:
            client.request(method, path, body, headers or {})
            response = client.getresponse()
            data = response.read()
            check(response.status == status, (path, response.status, data[:200]))
            # Oversized bodies are rejected before the handler sees a Request.
            service = None if status == 413 else 'qaplet'
            check(response.getheader('x-service') == service, (path, 'middleware'))
            if path == '/':
                check(response.getheader('content-type', '').startswith('text/html'), path)
            if isinstance(expected, dict):
                check(response.getheader('content-type').startswith('application/json'), path)
                data = json.loads(data)
            check(data == expected, (path, 'unexpected body'))
            results.append([method, path, status])

    expect('/', 200, (EXAMPLE / 'index.html').read_bytes())
    expect('/', 200, b'', method='HEAD')
    expect('/hello/Ada%20L?lang=zh%20CN', 200, {'name': 'Ada L', 'lang': 'zh CN'})
    expect('/hello/world', 200, {'name': 'world', 'lang': 'en'})
    headers = {'Content-Type': 'application/json; charset=utf-8'}
    payload = {'message': '你好', 'items': [1, True, None]}
    expect('/echo', 201, {'data': payload}, json.dumps(payload, ensure_ascii=False).encode(),
           headers, 'POST')
    # The envelope on the echo response crosses node:http's 64 KiB write boundary.
    full = 'x' * 65534
    expect('/echo', 201, {'data': full}, json.dumps(full).encode(), headers, 'POST')
    expect('/echo', 413, b'', b'x' * 65537, headers, 'POST')
    expect('/echo', 400, {'error': 'invalid JSON'}, b'{', headers, 'POST')
    expect('/echo', 415, {'error': 'expected JSON'}, b'text', method='POST')
    expect('/main.mjs', 404, {'error': 'not found'})
    expect('/error', 500, {'error': 'internal error'})
    expect('/shutdown', 404, {'error': 'not found'}, method='POST')
    with closing(HTTPConnection(HOST, port, timeout=5)) as client:
        client.request('GET', '/events')
        stream = client.getresponse()
        check(stream.status == 200 and stream.getheader('content-type') == 'text/event-stream'
              and stream.getheader('x-service') == 'qaplet', 'event headers')
        first = b'id: 1\ndata: ready\n\n'
        check(stream.read(len(first)) == first, 'first SSE event')
        expect('/shutdown', 200, {'draining': True}, headers={'x-shutdown-key': key}, method='POST')
        check(stream.read() == b'id: 2\ndata: done\n\n', 'SSE drain')
        results.append(['GET', '/events', 200])


def trial(directory, command, cwd, results):
    directory.mkdir()
    key = secrets.token_hex(16)
    output = directory / 'stdout'
    errors = directory / 'stderr'
    with output.open('wb') as stdout, errors.open('wb') as stderr:
        proc = subprocess.Popen([*LOADER, *command, key], cwd=cwd, stdin=subprocess.DEVNULL,
                                stdout=stdout, stderr=stderr)
        try:
            deadline = time.monotonic() + 10
            while True:
                ready = re.fullmatch(rb'http://127\.0\.0\.1:(\d+)\r?\n', output.read_bytes())
                if ready:
                    break
                check(proc.poll() is None and time.monotonic() < deadline,
                      ('startup', proc.returncode, output.read_bytes(), errors.read_bytes()))
                time.sleep(.025)
            exercise(int(ready[1]), key, results)
            check(proc.wait(timeout=5) == 0, ('exit', proc.returncode))
            events = output.read_bytes().splitlines()[1:]
            check(events == [b'draining', b'events finished', b'closed'],
                  ('expected SSE finish before server.close callback', events))
            check(not errors.read_bytes(), errors.read_bytes())
            results.append('closed')
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()


def main(args):
    out, artifacts = args.out, args.artifacts
    out.mkdir(parents=True)
    source = out / 'source'
    prepare(args.cache, source)
    bundle, app = artifacts / 'service.qjb', artifacts / 'service.com'
    manifest = artifacts / 'identity.json'
    if args.build:
        check(sys.platform == 'linux' and platform.freedesktop_os_release()['ID'] == 'ubuntu',
              'Build only on Ubuntu')
        artifacts.mkdir(parents=True)
        for command in [('pack', 'source', '-o', bundle), ('inspect', bundle, '--json'),
                        ('verify', bundle, '--portable'), ('compile', bundle, '-o', app)]:
            with (out / (command[0] + '.log')).open('wb') as log:
                subprocess.run([*LOADER, args.tool, *command], cwd=out, check=True, timeout=30,
                               stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
    identity = {name: digest(path) for name, path in [
        ('cli', args.tool), ('qjb', bundle), ('ape', app), ('lock', LOCK),
        ('runner', Path(__file__)), ('hono-4.10.8.tgz', args.cache / 'hono-4.10.8.tgz')]}
    identity.update({path.name: digest(path) for path in source.iterdir() if path.is_file()})
    if args.build:
        save(manifest, identity)
    check(identity == json.loads(manifest.read_bytes()), 'Inputs or artifacts differ from build')
    report = {'platform': platform.platform(), 'sha256': identity, 'tests': {}, 'passed': False}
    for mode, command in [('source', [args.tool, 'run', '--compat=node', 'main.mjs', '--']),
                          ('qjb', [args.tool, 'run', bundle, '--']), ('ape', [app])]:
        directory = out / mode if mode != 'source' else out / 'source-log'
        results = report['tests'][mode] = []
        try:
            trial(directory, command, source if mode == 'source' else directory, results)
        finally:
            save(out / 'report.json', report)
        print(platform.system(), mode, 'passed', flush=True)
    report['passed'] = True
    save(out / 'report.json', report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('tool', 'cache', 'artifacts', 'out'):
        parser.add_argument('--' + option, required=True, type=lambda name: Path(name).resolve())
    parser.add_argument('--build', action='store_true')
    main(parser.parse_args())
