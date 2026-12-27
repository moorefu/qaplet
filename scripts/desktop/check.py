# SPDX-License-Identifier: MIT
"""Exercise the trial over HTTP. This is separate from real browser acceptance."""
import argparse
from contextlib import closing
import hashlib
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import platform
import re
import socket
import stat
import subprocess
import time
from urllib.parse import urlsplit


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def exercise(proc, output):
    deadline = time.monotonic() + 10
    while not re.fullmatch(rb'http://127\.0\.0\.1:\d+/\?token=[a-f0-9]{32}\r?\n', output.read_bytes()):
        check(proc.poll() is None and time.monotonic() < deadline, 'Missing one-use address')
        time.sleep(.03)
    start = urlsplit(output.read_text().strip())
    origin = 'http://' + start.netloc
    local = {'Origin': origin, 'Content-Type': 'application/json'}

    def request(route, status=200, method='GET', fields=None, body=None):
        with closing(HTTPConnection(start.hostname, start.port, timeout=5)) as client:
            client.request(method, route, body, fields or {})
            response = client.getresponse()
            check(response.status == status, (method, response.status, status))
            policy = response.getheader('content-security-policy') or ''
            check("connect-src 'self'" in policy and "frame-src 'none'" in policy and
                  response.getheader('x-dns-prefetch-control') == 'off', 'Page restrictions')
            data = response.read()
            if status == 303:
                return response.getheader('location')
            if response.getheader('content-type', '').startswith('application/json'):
                return json.loads(data)
            return data

    initial = '/?' + start.query
    request(initial, 403, fields={'Host': 'other.invalid'})
    path = request(initial, 303)
    check(re.fullmatch(r'/[a-f0-9]{32}/', path), 'Expected a private relative path')
    request(initial, 403)
    check(b'Desktop Console' in request(path), 'Home page')
    for item in ('console.css', 'console.js'):
        check(request(path + item), 'Missing ' + item)
    request(path + 'config', 403, fields={'Origin': 'null'})
    request(path + '__qaplet/heartbeat', 403, 'POST')
    request(path + '__qaplet/heartbeat', 204, 'POST', local)
    request(path + 'shutdown', 403, 'POST')
    request(path + 'start', 403, 'POST', {'Origin': 'http://other.invalid'})
    initial_config = request(path + 'config')
    request(path + 'config', 413, 'PUT', local, b'x' * 513)
    request(path + 'config', 415, 'PUT', {'Origin': origin, 'Content-Type': 'text/plain'}, b'{}')
    request(path + 'config', 400, 'PUT', local, b'{')
    request(path + 'config', 400, 'PUT', local, b'{"name":"Local","interval":0}')
    check(request(path + 'config') == initial_config, 'Rejected requests must preserve settings')
    request(path + 'unknown-route', 404)
    settings = {'name': 'Local test', 'interval': 1}
    request(path + 'config', 200, 'PUT', local, json.dumps(settings))
    check(request(path + 'config') == settings, 'Settings round trip')
    diagnostics = request(path + 'diagnostics')
    check(diagnostics['settings'] == settings and not diagnostics['running'], 'Hono diagnostics')
    check(request(path + 'start', 200, 'POST', local)['running'], 'Start')
    with closing(HTTPConnection(start.hostname, start.port, timeout=5)) as client:
        client.request('GET', path + 'events')
        response = client.getresponse()
        check(response.status == 200 and response.getheader('content-type') == 'text/event-stream', 'SSE')
        def sample():
            line = response.readline()
            check(line.startswith(b'data: ') and response.readline() == b'\n', 'Event frame')
            return json.loads(line[6:])
        state = sample()
        check(state['versions']['qaplet'] and int(state['usage']['engineBytes']) > 0 and state['logs'],
              'Runtime data')
        check(sample()['completed'] > 0, 'Task progress')
        check(not request(path + 'stop', 200, 'POST', local)['running'], 'Stop')
        request(path + 'shutdown', 200, 'POST', local)
        check(response.read(65536).endswith(b'event: closed\ndata: {}\n\n'), 'SSE shutdown')
    check(proc.wait(timeout=8) == 0 and output.read_bytes().splitlines()[1:] == [b'closed'], 'Shutdown')
    with socket.socket() as probe:
        probe.settimeout(1)
        check(probe.connect_ex((start.hostname, start.port)) != 0, 'Listener still active')
    return {'port': start.port, 'qaplet': state['versions']['qaplet'], 'closed': True,
            'config_round_trip': True, 'invalid_config_preserved': True, 'task_progress': True,
            'sse_closed': True, 'unknown_route': 404}


def unique_fields(pairs):
    result = dict(pairs)
    check(len(result) == len(pairs), 'Duplicate identity field')
    return result


def trial_members(trial):
    """Inventory the whole extraction without traversing symlinks or junctions."""
    pending = [trial]
    members = {}
    while pending:
        path = pending.pop()
        info = path.lstat()
        check(not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
              'Unexpected reparse point')
        if stat.S_ISDIR(info.st_mode):
            children = list(path.iterdir())
            check(children, 'Unexpected empty trial directory')
            pending.extend(children)
        else:
            check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'Expected a plain trial file')
            members[path.relative_to(trial).as_posix()] = path
    return members


def verify(trial, identity_sha256):
    members = trial_members(trial)
    check('identity.json' in members, 'Missing trial identity')
    raw = members.pop('identity.json').read_bytes()
    check(hashlib.sha256(raw).hexdigest() == identity_sha256, 'Identity does not match the build receipt')
    identity = json.loads(raw, object_pairs_hook=unique_fields)
    check(isinstance(identity, dict) and set(identity) == {'sha256', 'builder_sha256', 'npm_lock_sha256'},
          'Invalid trial identity')
    hashes = identity['sha256']
    check(isinstance(hashes, dict) and hashes.keys() == members.keys(), 'Unexpected trial inventory')
    required = {'qaplet.com', 'desktop.com', 'desktop.qjb', 'README.md', 'LICENSE',
                'THIRD_PARTY_NOTICES.md', 'source/main.mjs', 'source/http.mjs', 'source/settings.mjs', 'source/package.json',
                'source/console.js', 'source/index.html', 'source/console.css',
                'source/node_modules/hono/package.json', 'source/node_modules/hono/LICENSE'}
    check(required <= hashes.keys(), 'Incomplete trial')
    for digest in (identity['builder_sha256'], identity['npm_lock_sha256'], *hashes.values()):
        check(isinstance(digest, str) and re.fullmatch('[0-9a-f]{64}', digest), 'Invalid trial digest')
    for name, path in members.items():
        check(hashlib.sha256(path.read_bytes()).hexdigest() == hashes[name], 'Changed trial member ' + name)
    return hashes


def main(trial, out, identity_sha256):
    hashes = verify(trial, identity_sha256)
    trial = trial.resolve()
    out.mkdir(parents=True)
    report = {'identity_sha256': identity_sha256, 'platform': platform.platform(), 'tests': {}, 'sha256': {
        key: hashes[key] for key in ('qaplet.com', 'desktop.qjb', 'desktop.com')}}
    loader = [] if os.name == 'nt' else ['/bin/bash']
    cli = trial / 'qaplet.com'
    for form, command in [
        ('source', [cli, 'run', '--compat=node', trial / 'source/main.mjs', '--']),
        ('qjb', [cli, 'run', trial / 'desktop.qjb', '--']),
        ('ape', [trial / 'desktop.com'])
    ]:
        directory = out / form
        directory.mkdir()
        output = directory / 'stdout'
        errors = directory / 'stderr'
        with output.open('wb') as stdout, errors.open('wb') as stderr:
            proc = subprocess.Popen([*loader, *command, '--mode=headless'], cwd=directory,
                                    stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr)
            try:
                report['tests'][form] = exercise(proc, output)
                check(not errors.read_bytes(), errors.read_bytes()[:300])
                print(form, 'HTTP passed')
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                (out / 'http.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trial', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--identity-sha256', required=True,
                        help='Trusted digest of identity.json from the external Ubuntu build receipt')
    args = parser.parse_args()
    main(args.trial, args.out, args.identity_sha256)
