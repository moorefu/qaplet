# SPDX-License-Identifier: MIT
"""Compile a mixed Desktop application and test it with real loopback clients."""
import argparse
from hashlib import sha256
from http.client import IncompleteRead
import json
import os
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import tempfile
import time
from zipfile import ZipFile

from check_large import Client, MIB, ROOT, check, peak_rss

HTML = b'<title>Desktop</title>'
BLOCK = bytes(range(251)) * 1024
SIZE = len(BLOCK) * 64


def reset(conn):
    fmt = 'hh' if os.name == 'nt' else 'ii'
    conn.sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack(fmt, 1, 0))


def wait_for(client, field, value):
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        stats = client.stats()
        if stats[field] == value:
            return stats
        time.sleep(.025)
    raise AssertionError(f'expected {field}={value} but saw {stats[field]}')


def saturated(client, tag):
    with client.open('data.bin') as (_, survivor):
        with client.open('alias.bin') as (conn, victim):
            check(victim.read(128) == BLOCK[:128], 'alias prefix')
            before = wait_for(client, 'externalStreams', 2)
            for path in ('alias.bin', 'data.bin'):
                with client.open(path, status=503, Range='bytes=0-2') as (_, busy):
                    check(not busy.getheader('etag') and not busy.getheader('content-range'), 'busy headers')
            check(client.get('') == HTML, 'other files unavailable')
            reset(conn)
        after = wait_for(client, 'externalStreams', 1)
        check(client.get('alias.bin', status=206, Range='bytes=1-2') == BLOCK[1:3], 'slot reuse')
        digest = sha256()
        while part := survivor.read(65536):
            digest.update(part)
        check('"' + digest.hexdigest() + '"' == tag, 'survivor truncated')
    final = wait_for(client, 'externalStreams', 0)
    check(final['peakExternal'] == 2 and not final['leaked'], 'transfer reservations')
    return dict(saturated=before, disconnected=after, drained=final)


def delayed(client, tag):
    # Hold a full transfer open while the second reader has a pending next().
    with client.open('data.bin') as (_, healthy):
        with client.open('alias.bin', status=206, Range='bytes=111-') as (conn, victim):
            check(victim.read(16) == BLOCK[111:127], 'delayed prefix')
            pending = wait_for(client, 'phase', 'next')
            check(pending['externalStreams'] == 2, 'both transfers started')
            reset(conn)
        read = wait_for(client, 'aborted', True)
        check(read['phase'] == 'next', 'next barrier')
        client.get('data.bin', status=503, Range='bytes=0-1')
        client.get('release', method='POST')
        cleanup = wait_for(client, 'phase', 'return')
        client.get('alias.bin', status=503, Range='bytes=0-1')
        client.get('release', method='POST')
        wait_for(client, 'phase', 'done')
        wait_for(client, 'externalStreams', 1)
        check(client.get('alias.bin', status=206, Range='bytes=0-1') == BLOCK[:2], 'delayed retry')
        digest = sha256()
        while part := healthy.read(65536):
            digest.update(part)
        check('"' + digest.hexdigest() + '"' == tag, 'healthy stream interrupted')
    final = wait_for(client, 'externalStreams', 0)
    return dict(pending=read, returning=cleanup, drained=final)


def close_pending(client):
    # Retire the table, keeping the fixture's control channel available.
    with client.open('alias.bin', status=206, Range='bytes=111-') as (_, victim):
        check(victim.read(16) == BLOCK[111:127], 'close prefix')
        wait_for(client, 'phase', 'next')
        client.get('retire', method='POST')
        waiting = wait_for(client, 'aborted', True)
        check(not waiting['retired'] and waiting['externalStreams'] == 1, 'close skipped next')
        client.get('release', method='POST')
        returning = wait_for(client, 'phase', 'return')
        check(not returning['retired'] and returning['externalStreams'] == 1, 'close skipped return')
        client.get('release', method='POST')
        released = wait_for(client, 'retired', True)
        check(released['phase'] == 'done' and not released['externalStreams'], 'late release')
        client.get('alias.bin', status=503)
    return dict(waiting=waiting, returning=returning, released=released)


def corrupt(client):
    # Populate the partial-window cache before discovering a damaged first block.
    offset = 524288 % len(BLOCK)
    check(client.get('alias.bin', status=206, Range='bytes=524288-524295') == BLOCK[offset:offset+8],
          'authenticated cache seed')
    warm = client.stats()['external']['cachedBytes']
    check(warm > 0, 'cache was empty before integrity failure')
    with client.open('alias.bin', status=206, Range='bytes=262144-') as (_, sibling):
        check(sibling.read(16) == BLOCK[262144 % len(BLOCK):262144 % len(BLOCK) + 16], 'other window')
        with client.open('data.bin', status=502, Range='bytes=0-1') as (_, response):
            check(not response.getheader('etag') and not response.getheader('content-range'),
                  'bad asset advertised a valid representation')
        try:
            sibling.read()
        except (IncompleteRead, ConnectionResetError):
            pass
        else:
            raise AssertionError('integrity failure did not interrupt the sibling')
    retired = wait_for(client, 'externalStreams', 0)
    check(retired['external']['closing'] and not retired['external']['cachedBytes'], 'reader retirement')
    for path in ('data.bin', 'alias.bin'):
        client.get(path, status=502, Range='bytes=524288-524289')
        client.get(path, status=502, method='HEAD')
        client.get(path, status=502, **{'If-None-Match': '*'})
    check(client.stats()['external']['reads'] == retired['external']['reads'], 'retired reader reused')
    check(client.get('') == HTML and client.get('app.js', status=206, Range='bytes=0-1') == BLOCK[:2],
          'unrelated assets interrupted')
    return {'corruptionRejected': True, 'cachedBefore': warm, 'retired': retired}


def exercise(client):
    client.get('', status=403, Origin='null')
    client.get('', status=403, Host='localhost')
    client.get('', status=403, **{'Sec-Fetch-Site': 'cross-site'})
    client.get('../index.html', status=400)
    client.get('./index.html', status=400)
    client.get('missing.css', status=404, Accept='text/html')
    client.get('route', status=404)
    client.get('plain/route', status=404, Accept='text/html')
    client.get('', method='POST', status=405)
    client.get('', body=b'x', status=400)
    with client.open('plain/') as (_, response):
        check(not response.getheader('etag'), 'unexpected etag')
    for name in ('', 'sub/', 'route'):
        with client.open(name, Accept='text/html,application/xhtml+xml') as (_, response):
            check(response.read() == HTML and response.getheader('content-type').startswith('text/html'),
                  'HTML route')
            check("default-src 'self'" in response.getheader('content-security-policy', '')
                  and response.getheader('x-content-type-options') == 'nosniff'
                  and response.getheader('cache-control') == 'no-store', 'policy headers')
    with client.open('site.css') as (_, response):
        check(response.read() == b'' and response.getheader('content-type').startswith('text/css'), 'empty')
    for name, mime in (('font.woff', 'font/woff'), ('app.json', 'application/json'),
                       ('photo.webp', 'image/webp'), ('icon.svg', 'image/svg+xml')):
        with client.open(name) as (_, response):
            check(response.getheader('content-type') == mime and response.read() == HTML, name)
    check(client.get('bundle.js') == b'*' * 65537, 'in-memory response over 64 KiB')
    client.get('site.css', status=416, Range='bytes=0-')
    tag = '"' + sha256(BLOCK * 64).hexdigest() + '"'
    for path in ('app.js', 'data.bin'):
        with client.open(path, method='HEAD', Range='bytes=1-2') as (_, response):
            check(response.getheader('etag') == tag and response.getheader('content-length') == str(SIZE)
                  and not response.read(), 'metadata')
            if path == 'app.js':
                check(response.getheader('content-type').startswith('text/javascript'), 'js')
        client.get(path, status=304, **{'If-None-Match': 'W/' + tag})
        for value in ('-0', '3-1', '1-4,6-7', 'abc', str(SIZE) + '-', '9007199254740992-'):
            with client.open(path, status=416, Range='bytes=' + value) as (_, response):
                check(response.getheader('content-range') == f'bytes */{SIZE}', 'range rejection')
        for value, start, count in [('65535-262147', 65535, 196613), ('-7', SIZE - 7, 7),
                                    (f'{SIZE-5}-', SIZE - 5, 5), ('0-0', 0, 1)]:
            with client.open(path, status=206, Range='bytes=' + value, **{'If-Range': tag}) as (_, response):
                expected = f'bytes {start}-{start+count-1}/{SIZE}'
                check(response.getheader('content-range') == expected and
                      response.getheader('content-length') == str(count), 'partial framing')
                offset = start % len(BLOCK)
                check(response.read() == (BLOCK * 2)[offset:offset + count], 'partial bytes')
    check(client.stats()['external']['loaded'] < SIZE, 'unbounded range')
    with client.open('data.bin', Range='bytes=0-3', **{'If-Range': '"old"'}) as (_, response):
        digest = sha256()
        while part := response.read(65536):
            digest.update(part)
            time.sleep(.001)
        check('"' + digest.hexdigest() + '"' == tag, 'full digest')
    before = client.stats()
    with client.open('app.js') as (conn, response):
        check(response.read(1024) == BLOCK[:1024], 'disconnect prefix')
        time.sleep(.08)
        check(client.get('') == HTML, 'blocked event loop')
        reset(conn)
    for _ in range(80):
        after = client.stats()
        if not after['active']:
            break
        time.sleep(.025)
    check(after['embedded']['returnedBytes'] - before['embedded']['returnedBytes'] < SIZE,
          'disconnect did not stop transfer')
    check(after['blocked'] > before['blocked'] and not after['leaked'] and not after['active'], 'drain')
    check(client.get('app.js', status=206, Range='bytes=0-1') == BLOCK[:2], 'retry')
    return {'sha256': digest.hexdigest(), 'beforeReset': before, 'afterReset': after,
            'concurrency': saturated(client, tag), 'delayed': delayed(client, tag)}


def serve(root, shell, damaged=False, fail_close=False, pending=False):
    args = ['--fail-close'] if fail_close else []
    with subprocess.Popen([*shell, root / 'static.com', '--private-pipe', *args], cwd=root,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        try:
            ticket = proc.stdout.readline().strip()
            if not ticket:
                raise RuntimeError(proc.stderr.read().decode(errors='replace'))
            client = Client(ticket)
            if damaged or pending:
                report = corrupt(client) if damaged else close_pending(client)
                client.get('close', method='POST')
            else:
                report = exercise(client)
                report['peakRss'] = peak_rss(proc)
                with client.open('data.bin') as (_, response), client.open('alias.bin') as (_, peer):
                    check(response.read(32) == BLOCK[:32], 'shutdown prefix')
                    check(peer.read(32) == BLOCK[:32], 'shutdown peer prefix')
                    wait_for(client, 'externalStreams', 2)
                    client.get('close', method='POST')
            out, err = proc.communicate(timeout=12)
            check(not proc.returncode and not err, 'server exit ' + err.decode(errors='replace'))
            report['closed'] = json.loads(out)
            check(report['closed']['observed'] == int(fail_close), 'close failure observation')
            for key in ('embedded', 'external'):
                stats = report['closed'][key]
                budget = MIB if key == 'embedded' else 2 * MIB
                check(stats['closing'] and not stats['active'] and not stats['cachedBytes'] and
                      not stats['inFlightBytes'] and stats['peakInFlightBytes'] <= budget, 'reader cleanup')
            return report
        finally:
            if proc.poll() is None:
                proc.kill()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cli', type=Path, help='Network + Installer CLI')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--supply', type=Path, help='Save pristine Ubuntu outputs in a new directory')
    group.add_argument('--consume', type=Path, help='Verify and test trusted supplied files in a disposable copy')
    args = parser.parse_args()
    if os.name == 'nt' and not args.consume:
        parser.error('Use --consume with the trusted Ubuntu supply')
    cli = args.cli.resolve(strict=True)
    shell = [] if os.name == 'nt' else ['bash']
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        names = ('static.com', 'assets.qap')
        if args.consume:
            for name in names:
                shutil.copyfile(args.consume / name, root / name)
        else:
            app = root / 'app'
            app.mkdir()
            for module in ('static.mjs', 'http.mjs'):
                shutil.copyfile(ROOT / 'examples/desktop-shared' / module, app / module)
            shutil.copyfile(ROOT / 'tests/fixtures/network/desktop-static.mjs', app / 'main.mjs')
            for name in ('inside', 'outside'):
                with (root / name).open('wb') as data:
                    for _ in range(64):
                        data.write(BLOCK)
            subprocess.run([*shell, cli, 'compile', 'app', '--store', 'inside',
                            '--external', 'outside', '--entry', 'main.mjs', '-o', 'static.com'], cwd=root, check=True,
                           stdout=subprocess.PIPE, timeout=90)
        identity = {name: sha256((root / name).read_bytes()).hexdigest() for name in names}
        identity['cli'] = sha256(cli.read_bytes()).hexdigest()
        if args.consume:
            check(identity == json.loads((args.consume / 'inputs.json').read_bytes()), 'supply identity')
        if args.supply:
            args.supply.mkdir()
            for name in names:
                shutil.copyfile(root / name, args.supply / name)
            (args.supply / 'inputs.json').write_text(json.dumps(identity, indent=2), encoding='ascii')
        report = dict(os=os.name, identity=identity, bytes=SIZE,
                      transfers=serve(root, shell), pending=serve(root, shell, pending=True))
        with ZipFile(root / 'assets.qap') as sidecar:
            header = sidecar.getinfo('assets/data').header_offset
        with (root / 'assets.qap').open('r+b') as file:
            file.seek(header + 26)
            name, extra = struct.unpack('<HH', file.read(4))
            offset = header + 30 + name + extra
            file.seek(offset)
            check(file.read(32) == BLOCK[:32], 'payload offset')
            file.seek(offset)
            file.write(b'\xff')
        report['integrity'] = serve(root, shell, damaged=True)
        report['cleanup'] = serve(root, shell, damaged=True, fail_close=True)
        print(json.dumps(report))


if __name__ == '__main__':
    main()