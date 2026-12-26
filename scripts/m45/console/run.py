# SPDX-License-Identifier: MIT
"""Build once on Ubuntu, exercise the same offline Hono console on each host."""
import argparse
from contextlib import closing
import hashlib
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time
from threading import Timer

ROOT = Path(__file__).resolve().parents[3]
EXAMPLE = ROOT / 'examples/m45-console'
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
    adapter = ROOT / 'examples/m44-service/adapter.mjs'
    (source / 'adapter.mjs').write_bytes(adapter.read_bytes())
    for name in ('main.mjs', 'settings.mjs', 'index.html', 'console.css', 'console.js',
                 'sample.csv', 'package.json'):
        (source / name).write_bytes((EXAMPLE / name).read_bytes())
    for name, data in files.items():
        target = source / 'node_modules/hono' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(data)


def exercise(port, results, state, restart):
    origin = f'http://{HOST}:{port}'
    headers = {'Origin': origin, 'Content-Type': 'application/json'}

    def expect(path, status=200, method='GET', body=None, fields=None):
        with closing(HTTPConnection(HOST, port, timeout=5)) as client:
            client.request(method, path, body, fields or {})
            response = client.getresponse()
            data = response.read()
            check(response.status == status, (path, response.status, data[:200]))
            results.append([method, path, status])
            if response.getheader('content-type', '').startswith('application/json'):
                return json.loads(data)
            return data

    saved = {'name': '开发 Runtime', 'interval': 1}
    if restart:
        check(expect('/config') == saved, 'restart persistence')
        expect('/shutdown', method='POST', fields=headers)
        return

    for url, name in [('/', 'index.html'), ('/console.js', 'console.js'),
                      ('/console.css', 'console.css')]:
        check(expect(url) == (EXAMPLE / name).read_bytes(), name)
    expect('/main.mjs', 404)
    expect('/qaplet-console-data/settings.json', 404)
    expect('/', 403, fields={'Host': 'other.invalid'})
    expect('/diagnostics', 403, fields={'Origin': 'null'})
    expect('/events', 403, fields={'Sec-Fetch-Site': 'cross-site'})
    expect('/shutdown', 403, 'POST')
    expect('/shutdown', 403, 'POST', fields={'Origin': 'http://other.invalid'})
    expect('/config', 403, 'PUT', b'{}')
    expect('/config', 415, 'PUT', b'{}', {'Origin': origin})
    for invalid in [b'{', b'null', b'{"name":"test","interval":0}',
                    b'{"name":"test","interval":1,"path":"other"}']:
        expect('/config', 400, 'PUT', invalid, headers)
    expect('/config', 413, 'PUT', b'x' * 513, headers)
    expect('/config', 413, 'PUT', b'x' * 65537, headers)
    check(expect('/config') == {'name': 'Local runtime', 'interval': 2}, 'defaults')
    stats = expect('/diagnostics')
    usage = stats['usage']
    check(int(usage['enginePeakBytes']) >= int(usage['engineBytes']) > 0 and
          int(usage['networkSockets']) > 0 and stats['platform'] and stats['arch'], stats)

    with closing(HTTPConnection(HOST, port, timeout=6)) as client:
        client.request('GET', '/sample.csv')
        response = client.getresponse()
        size = int(response.getheader('x-sample-bytes'))
        sample = EXAMPLE / 'sample.csv'
        check(size == stats['sampleBytes'] == sample.stat().st_size and response.status == 200,
              'sample headers')
        count = 0
        with sample.open('rb') as fixture:
            while chunk := response.read1(16384):
                check(chunk == fixture.read(len(chunk)), 'sample contents')
                count += 1
            check(count > 1 and not fixture.read(1), 'sample delivery')
        results.append(['sample client reads', count, size])

    with closing(HTTPConnection(HOST, port, timeout=6)) as client:
        client.request('GET', '/events')
        stream = client.getresponse()
        check(stream.status == 200 and stream.getheader('content-type') == 'text/event-stream',
              'event headers')

        def snapshot():
            line = stream.readline(16385)
            check(len(line) <= 16384 and line.startswith(b'data: ') and stream.readline(2) == b'\n', line)
            return json.loads(line[6:])

        first = snapshot()
        body = json.dumps(saved, ensure_ascii=False).encode()
        check(expect('/config', 200, 'PUT', body, headers) == saved, 'save')
        check(json.loads(state.read_bytes()) == saved and expect('/config') == saved, 'readback')
        update = snapshot()
        check(update['settings'] == saved and snapshot()['uptimeMs'] > update['uptimeMs']
              >= first['uptimeMs'], 'SSE')
        check(expect('/shutdown', method='POST', fields=headers) == {'draining': True}, 'stop')
        tail = stream.read(65537)
        check(len(tail) <= 65536 and tail.endswith(b'event: closed\ndata: {}\n\n'), 'SSE drain')
        results.append('live updates and EOF')


def trial(directory, command, results, restart=False):
    prefix = 'restart-' if restart else ''
    output = directory / (prefix + 'stdout')
    errors = directory / (prefix + 'stderr')
    state = directory / 'qaplet-console-data/settings.json'
    with output.open('wb') as stdout, errors.open('wb') as stderr:
        proc = subprocess.Popen([*LOADER, *command], cwd=directory, stdin=subprocess.DEVNULL,
                                stdout=stdout, stderr=stderr)
        # Socket inactivity deadlines alone cannot stop an endless active SSE.
        watchdog = None
        try:
            timer = Timer(35, proc.kill)
            timer.start()
            watchdog = timer
            deadline = time.monotonic() + 10
            while True:
                ready = re.fullmatch(rb'http://127\.0\.0\.1:(\d+)\r?\n', output.read_bytes())
                if ready:
                    break
                check(proc.poll() is None and time.monotonic() < deadline,
                      ('startup', proc.returncode, output.read_bytes(), errors.read_bytes()))
                time.sleep(.025)
            exercise(int(ready[1]), results, state, restart)
            check(proc.wait(timeout=6) == 0, ('exit', proc.returncode))
            check(output.read_bytes().splitlines()[1:] == [b'closed'], 'server.close callback')
            check(not errors.read_bytes(), errors.read_bytes())
            results.append('closed')
        finally:
            if watchdog is not None:
                watchdog.cancel()
                watchdog.join()
            if proc.poll() is None:
                proc.kill()
                proc.wait()


def reject_link(directory, command, results):
    # Keep the prior run's saved settings intact and try to adopt a linked copy.
    root = directory / 'linked'
    data = root / 'qaplet-console-data'
    data.mkdir(parents=True)
    target = root / 'outside.json'
    target.write_bytes((directory / 'qaplet-console-data/settings.json').read_bytes())
    link = data / 'settings.json'
    if os.name == 'nt':
        os.link(target, link)  # Does not require Windows symlink privileges.
    else:
        link.symlink_to(target)
    process = subprocess.run([*LOADER, *command], cwd=root, stdin=subprocess.DEVNULL,
                             capture_output=True, timeout=10)
    check(process.returncode != 0 and not process.stdout and
          b'Unsafe console file' in process.stderr, ('linked settings', process.stderr))
    results.append('linked settings refused')


def main(args):
    out, artifacts = args.out, args.artifacts
    out.mkdir(parents=True)
    source = out / 'source'
    prepare(args.cache, source)
    modes = [('source', [args.tool, 'run', '--compat=node', source / 'main.mjs', '--'])]
    if not args.source_only:
        bundle, app = artifacts / 'console.qjb', artifacts / 'console.com'
        manifest = artifacts / 'identity.json'
        modes.extend([('qjb', [args.tool, 'run', bundle, '--']), ('ape', [app])])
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
        ('cli', args.tool), ('lock', LOCK),
        ('runner', Path(__file__)), ('hono-4.10.8.tgz', args.cache / 'hono-4.10.8.tgz')]}
    identity.update({path.name: digest(path) for path in source.iterdir() if path.is_file()})
    if not args.source_only:
        identity.update(qjb=digest(bundle), ape=digest(app))
        if args.build:
            save(manifest, identity)
        check(identity == json.loads(manifest.read_bytes()), 'Inputs or artifacts differ from build')
    report = {'platform': platform.platform(), 'sha256': identity, 'tests': {}, 'passed': False}
    for mode, command in modes:
        directory = out / (mode + '-log')
        directory.mkdir()
        results = report['tests'][mode] = []
        try:
            trial(directory, command, results)
            trial(directory, command, results, restart=True)
            reject_link(directory, command, results)
        finally:
            save(out / 'report.json', report)
        print(platform.system(), mode, 'passed', flush=True)
    report['passed'] = True
    save(out / 'report.json', report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('tool', 'cache', 'out'):
        parser.add_argument('--' + option, required=True, type=lambda name: Path(name).resolve())
    parser.add_argument('--artifacts', type=lambda name: Path(name).resolve())
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--build', action='store_true')
    mode.add_argument('--source-only', action='store_true')
    args = parser.parse_args()
    if not args.artifacts and not args.source_only:
        parser.error('--artifacts is required unless using --source-only')
    main(args)
