# SPDX-License-Identifier: MIT
"""Replay the ordered observations emitted by the network loopback suites."""
from collections import deque
import hashlib
import json
import re

CLI = 'qaplet-one.com run --compat=node '
FIXTURES = 'tests/fixtures/network/'
HTTP = 'http://127.0.0.1:'
HTTPS = 'https://localhost:'
PRESSURE_BOUNDARY_RECEIPT = 'pressure boundary 64KiB passed'
EDGES = """pass /chunk
pass /gzip
pass /to
rejected /trickle HTTP timeout
rejected /invalid fetch failed: Invalid or duplicate framing header
rejected /slow fetch failed: HTTP timeout
rejected /hello fetch failed: Invalid or excessive response length
rejected /hello This operation was aborted
gzip, request body cancellation and transport limits passed
small queue pressure, ordered callbacks and buffered abort passed"""
EDGES_WITH_PRESSURE = EDGES + '\n' + PRESSURE_BOUNDARY_RECEIPT


def edge_receipt(has_ca):
    return EDGES if has_ca else EDGES_WITH_PRESSURE


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _port(line, prefix):
    match = re.match(r'[1-9][0-9]{0,4}(?=[ /)])', line.partition(prefix)[2])
    _require(match and int(match[0]) <= 65535, 'Invalid loopback port')
    return match[0]


def _root(line, suffix):
    root, sep, _ = line.replace('\\', '/').partition('/' + suffix)
    _require(sep and re.fullmatch(r'(?:[A-Za-z]:)?/[^:\x00-\x1f]*', root)
             and not re.search(r' (?:-|/|[A-Za-z]:)|\.mjs ', root)
             and not {'.', '..'} & set(root.split('/')), 'Invalid observation path')
    return line[:len(root) + 1]


def _path(root, name):
    return root + name.replace('/', root[-1])


def _invoke(lines, command, result, status=0):
    first, *rest = result.split('\n')
    line = lines.popleft()
    prefix = f'{command} {status} '
    elapsed, _, body = line[len(prefix):].partition(' ')
    _require(line.startswith(prefix) and re.fullmatch(r'(?:0|[1-9][0-9]{0,2})\.[0-9]{1,3}', elapsed)
             and body == first and all(lines.popleft() == s for s in rest),
             'Unexpected execution of ' + command)


def _isolation(lines, kit, profile):
    # check_supply verifies the manifest and inventory. Consumer roots can differ on replay.
    files = json.loads((kit / 'manifest.json').read_bytes()).get('files')
    _require(isinstance(files, dict), 'Missing isolation inventory')
    root = _root(lines[0], 'isolation.com ')
    tool = profile + '/qaplet-one.com'
    scripts = 'scripts/m44/isolation/'.replace('/', root[-1])
    for path, args, result in (
        ('isolation.com', ' ' + scripts + 'owners.mjs',
         'M4.4 concurrent SDK owners, GC, heap limit, cancellation and late retirement: pass'),
        (profile + '/probes/test-dns_work.com', '', 'M4 DNS WorkPool and Loop: pass'),
        (tool, ' run --compat=node tests/fixtures/network/read-ownership.mjs', 'read ownership ok'),
        (tool, ' run --compat=node ' + scripts + 'cancel.mjs', 'pending cancellation ok'),
    ):
        digest = files.get(path)
        _require(isinstance(digest, str) and re.fullmatch('[a-f0-9]{64}', digest)
                 and lines.popleft() == _path(root, path) + ' ' + digest, 'Wrong isolation input ' + path)
        _invoke(lines, path.split('/')[-1] + args, result)


def _disconnect(lines, error):
    # Older Windows logs included a loopback server traceback at these two points.
    bar = '-' * 40
    if lines[0] != bar:
        return
    lines.popleft()
    peer = "Exception occurred during processing of request from ('127.0.0.1', "
    port = _port(lines[0], peer)
    _require(lines.popleft() == peer + port + ')' and lines.popleft() == 'Traceback (most recent call last):'
             and lines[0].startswith('  File "'), 'Invalid disconnect trace')
    while lines[0].startswith('  '):
        lines.popleft()
    _require(lines.popleft().startswith(error + ': ') and lines.popleft() == bar, 'Unexpected HTTP server failure')


def _http(lines, root):
    fixture = CLI + _path(root, FIXTURES)
    _invoke(lines, fixture + 'read-ownership.mjs', 'read ownership ok')
    _invoke(lines, fixture + 'clone-event.mjs', 'request and event ok')
    v4, v6 = '{"address":"127.0.0.1","family":4}', '{"address":"::1","family":6}'
    dns = 'dns ' + lines[1].partition(' dns ')[2]
    _require(dns in (f'dns [{v4}]', f'dns [{v6},{v4}]', f'dns [{v4},{v6}]'), 'Invalid localhost DNS')
    success = dns + '\nhello, Qaplet\n' + hashlib.sha512(b'abc').hexdigest()
    refusal = dns + ' qaplet: code=7 TLS handshake or certificate verification failed'
    client = fixture + 'client.mjs -- '
    for protocol in ('plain', 'TLSv1_2', 'TLSv1_3'):
        _require(lines.popleft() == 'Transport ' + protocol, 'Wrong HTTP transport')
        scheme = HTTP if protocol == 'plain' else HTTPS
        base = scheme + _port(lines[0], client + scheme)
        ca = ' issuer.pem' if scheme == HTTPS else ''
        _invoke(lines, client + base + ca, success)
        if ca:
            _invoke(lines, client + base + ' untrusted.pem', refusal, 1)
            _invoke(lines, client + base.replace('localhost', '127.0.0.1') + ca, refusal, 1)
        _invoke(lines, CLI + _path(root, 'examples/http-client.mjs') + ' -- ' + base + '/hello' + ca,
                'HTTP 200\n{"message":"hello, Qaplet"}')
        if not ca and root[1:2] == ':':
            _disconnect(lines, 'ConnectionAbortedError')
        _invoke(lines, fixture + 'edges.mjs -- ' + base + ca, edge_receipt(bool(ca)))
        _invoke(lines, fixture + 'agent.mjs -- ' + base + ca, 'agent, concurrent verbs and chunked upload ok')
    for change in ("{'leaf': 'expired.pem'}", "{'protocol': 'h2'}"):
        _require(lines.popleft() == 'Rejecting ' + change, 'Missing HTTP refusal ' + change)
        if 'h2' in change and root[1:2] == ':':
            _disconnect(lines, 'ConnectionResetError')
        _invoke(lines, client + HTTPS + _port(lines[0], client + HTTPS) + ' issuer.pem', refusal, 1)


def _tls(lines):
    from m4_tls_test import REPLY, REQUEST
    aes12 = 'TLSv1.2 TLS-ECDHE-ECDSA-WITH-AES-256-GCM-SHA384'
    aes13 = 'TLSv1.3 TLS1-3-AES-256-GCM-SHA384'
    chacha = 'TLSv1.2 TLS-ECDHE-ECDSA-WITH-CHACHA20-POLY1305-SHA256'

    def case(version, args, status, tls=0, verify=0, negotiated='- -'):
        size = len(REPLY) if status == 0 else 0
        prefix = f"TLSv1_{version} {args} b'status={status} tls={tls} verify={verify} size={size} "
        match = re.fullmatch(re.escape(prefix) + r'read=([0-9]+) write=([0-9]+) ' + re.escape(negotiated) +
                             r' native_before=([0-9]+) native_expected=([0-9]+) native_end=([0-9]+)'
                             r" native_peak=([0-9]+) psa_before=([0-9]+) psa_end=([0-9]+) psa_peak=([0-9]+)'",
                             lines.popleft())
        _require(match, 'Unexpected TLS case ' + args)
        read, write, before, expected, end, peak, psa, live, high = map(int, match.groups())
        _require(0 < end == expected <= before <= peak and (before == end or args.startswith('cancel '))
                 and high >= max(psa, live) and
                 (negotiated == '- -' or (high and read > max(size, len(REPLY)) and write > len(REQUEST) + 1)),
                 'Inconsistent TLS counters ' + args)

    for version, suite in ((2, aes12), (3, aes13)):
        case(version, 'ok localhost issuer', 0, negotiated=suite)
        case(version, 'cert wrong.invalid issuer', 30, -9984, 4)
        case(version, 'cert localhost untrusted', 30, -9984, 8)
    case(2, 'ok localhost issuer', 0, negotiated=chacha)
    case(3, 'alpn localhost issuer', 30, -30080)
    case(3, 'limit localhost issuer', 24, negotiated=aes13)
    case(3, 'truncated localhost issuer', 30, negotiated=aes13)
    case(3, 'deadline localhost issuer', 17, verify=4294967295)
    case(3, 'cancel localhost issuer', 23, verify=4294967295)


def check_suite(key, output, kit, profile):
    _require(profile in ('network', 'combined') and isinstance(output, str) and 0 < len(output) <= 262144,
             'Invalid network observation')
    output = output.replace('\r\n', '\n').removesuffix('\n')
    lines = deque(output.split('\n'))
    try:
        if key == 'isolation':
            _isolation(lines, kit, profile)
        elif key == 'tls':
            _tls(lines)
        elif key == 'm4_ws_test':
            for mode in ('ok ws', 'reject-proof ws', 'reject-mask ws', 'ok wss'):
                prefix = mode + '://localhost:'
                _require(lines[0] == prefix + _port(lines[0], prefix) + '/ pass', 'Invalid WebSocket result')
                lines.popleft()
        else:
            root = _root(lines[0].removeprefix(CLI), FIXTURES)
            fixture = CLI + _path(root, FIXTURES)
            if key == 'm4_client_test':
                _http(lines, root)
            elif key == 'm4_socket_test':
                for host in ('127.0.0.1', '::1'):
                    prefix = fixture + 'socket.mjs -- ' + host + ' '
                    _invoke(lines, prefix + _port(lines[0], prefix), f'echo {host} 131091')
            elif key == 'm43_trust_test':
                _invoke(lines, fixture + 'trust.mjs -- ' + HTTPS + _port(lines[0], HTTPS), 'TLS trust checks passed')
            elif key == 'm4_abort_trust_test':
                urls = HTTP + _port(lines[0], HTTP) + ' ' + HTTPS + _port(lines[0], HTTPS)
                _invoke(lines, fixture + 'abort-trust.mjs -- ' + urls, 'abort and trust passed')
            else:
                raise ValueError('Unknown suite ' + key)
    except IndexError:
        raise ValueError('Incomplete observations for ' + key) from None
    _require(not lines, 'Extra observations for ' + key)
