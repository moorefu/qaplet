# SPDX-License-Identifier: MIT
"""Network qualification must reject contradictory or incomplete suite output."""
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from m4_client_test import Handler, RAW_PRESSURE_BLOCK, RAW_PRESSURE_SIZE
from network_observations import check_suite, edge_receipt

CLI = 'qaplet-one.com run --compat=node '
FIXTURE = CLI + '/work tree/tests/fixtures/network/'


class NetworkObservations(unittest.TestCase):
    @unittest.skipUnless(shutil.which('pwsh'), 'PowerShell required for cleanup serialization')
    def test_trial_cleanup_preserves_observed_empty_arrays_and_excludes_other_rules(self):
        import ci_network as ci
        token = '12345678123441238123123456789abc'
        script = (ci.ROOT / ci.WINDOWS_TRIAL).read_text(encoding='utf-8')
        # Bind every network operation to a fixture function, even on Windows.
        script = script.split('if (!$Evidence)')[0].replace('Get-Net', 'Get-Fixture').replace('Remove-Net', 'Remove-Fixture')
        fixtures = """
$script:owned = $true
function Get-FixtureFirewallRule($PolicyStore) {
    if ($script:owned) { [pscustomobject]@{ Name = "Qaplet-$trialId-outbound-any-cli" } }
    [pscustomobject]@{ Name = 'unrelated' }
}
function Remove-FixtureFirewallRule($PolicyStore, $Name) {
    if ($Name -ne "Qaplet-$trialId-outbound-any-cli") { throw 'Unexpected removal' }
    $script:owned = $false
}
function Get-FixtureTCPConnection {}
function Get-FixtureUDPEndpoint {}
"""
        with tempfile.TemporaryDirectory() as tmp:
            path, original = Path(tmp) / 'cleanup.ps1', Path(tmp) / 'trial.json'
            path.write_text(script.replace('function Remove-PreviewRules', fixtures + 'function Remove-PreviewRules'),
                            encoding='utf-8')
            original.write_text('{"processes":[{"pid":123}]}', encoding='utf-8')
            env = dict(os.environ, NETWORK_TRIAL_ID=token, RUNNER_TEMP=tmp, RUNNER_OS='Windows',
                       TRIAL_ENVIRONMENT='github-hosted')
            subprocess.run(['pwsh', '-NoProfile', '-NonInteractive', '-File', path, '-Evidence', original,
                            '-Independent', '-CleanupOnly'], check=True, timeout=30, env=env)
            cleanup = json.loads(Path(str(original) + '.cleanup.json').read_bytes())
            self.assertEqual(cleanup['removed'], [f'Qaplet-{token}-outbound-any-cli'])
            for key in ('remaining_rules', 'tcp_listeners', 'udp_endpoints'):
                self.assertEqual(cleanup[key], [])

    def check_mutations(self, key, output, changes, kit=None):
        check_suite(key, output, kit, 'network')
        for old, new in changes:
            with self.subTest(key=key, old=old, new=new):
                self.assertIn(old, output)
                with self.assertRaises(ValueError):
                    check_suite(key, output.replace(old, new, 1), kit, 'network')
        for bad in (output + '\nfailed', output + '\n' + output, output[:-1]):
            with self.assertRaises(ValueError):
                check_suite(key, bad, kit, 'network')

    def test_exact_cli_status_and_time(self):
        output = CLI + r'C:\work tree\tests\fixtures\network\trust.mjs -- https://localhost:2345 0 0.01 TLS trust checks passed'
        self.check_mutations('m43_trust_test', output, [
            ('qaplet-one.com', 'wrong.com'), ('trust.mjs', 'other.mjs'), (' -- ', ' --extra -- '),
            (' 0 ', ' 10 '), (' 0 ', ' -10 '), ('0.01', '1..2'), ('0.01', 'nan'), ('0.01', '-1.0'),
        ])
        with self.assertRaises(ValueError):
            check_suite('m43_trust_test', 'wrong.com 10 0.01 TLS trust checks passed', None, 'network')

    def test_invoke_does_not_emit_an_empty_stream_separator(self):
        import m4_client_test as client
        process = type('Process', (), {'returncode': 0, 'stdout': b'ok\n', 'stderr': b''})()
        output = io.StringIO()
        with patch.object(client, 'run_child', return_value=process), \
                patch.object(client.time, 'monotonic', side_effect=(1.0, 1.1)), \
                redirect_stdout(output):
            self.assertEqual(client.invoke(Path('/tmp'), Path('/tmp/qaplet-one.com'), 'run'), b'ok\n')
        self.assertEqual(output.getvalue(), 'qaplet-one.com run 0 0.1 ok\n')

    def test_loopback_arguments(self):
        tcp = '\r\n'.join(FIXTURE + f'socket.mjs -- {ip} 1234 0 0.2 echo {ip} 131091' for ip in ('127.0.0.1', '::1'))
        self.check_mutations('m4_socket_test', tcp, [('::1', '127.0.0.1'), ('131091', '131090'), ('1234', '0')])
        abort = FIXTURE + 'abort-trust.mjs -- http://127.0.0.1:23 https://localhost:42 0 0.3 abort and trust passed'
        self.check_mutations('m4_abort_trust_test', abort, [('https:', 'http:'), (' 0 ', ' 20 ')])
        ws = '\n'.join(f'{mode}://localhost:65535/ pass' for mode in ('ok ws', 'reject-proof ws', 'reject-mask ws', 'ok wss'))
        self.check_mutations('m4_ws_test', ws, [('65535', '65536'), ('reject-mask', 'ok'), ('wss', 'ws')])

    def test_raw_pressure_frame_boundary(self):
        for size, prefix in ((len(RAW_PRESSURE_BLOCK), b''), (len(RAW_PRESSURE_BLOCK) + 1,
                                                               b'HTTP/1.1 414 ')):
            handler = object.__new__(Handler)
            handler.rfile = io.BytesIO(bytes(size))
            handler.wfile = io.BytesIO()
            handler.close_connection = False
            handler.handle_one_request()
            output = handler.wfile.getvalue()
            self.assertTrue(output.startswith(prefix))
            if size == RAW_PRESSURE_SIZE:
                self.assertTrue(handler.close_connection)
                self.assertEqual(output, b'')
            else:
                headers, separator, body = output.partition(b'\r\n\r\n')
                self.assertTrue(separator)
                lines = headers.split(b'\r\n')
                self.assertEqual(lines[0].split()[:2], [b'HTTP/1.1', b'414'])
                length = next(line for line in lines if line.startswith(b'Content-Length: '))
                self.assertEqual(int(length.split(b':', 1)[1]), len(body))

    def test_raw_pressure_socket_closes_without_http_write(self):
        errors = []
        server = socketserver.TCPServer(('127.0.0.1', 0), Handler)
        server.timeout = 1
        thread = threading.Thread(target=lambda: self._serve_one(server, errors))
        thread.start()
        try:
            with socket.create_connection(server.server_address, timeout=2) as peer:
                peer.sendall(RAW_PRESSURE_BLOCK)
                peer.shutdown(socket.SHUT_WR)
                self.assertEqual(peer.recv(1), b'')
        finally:
            server.server_close()
            thread.join(timeout=2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])

    @staticmethod
    def _serve_one(server, errors):
        try:
            server.handle_request()
        except Exception as error:
            errors.append(error)

    def test_isolation_relocated_kit(self):
        with tempfile.TemporaryDirectory() as folder:
            kit = Path(folder)
            paths = ('isolation.com', 'network/probes/test-dns_work.com', 'network/qaplet-one.com')
            files = {path: hashlib.sha256(path.encode()).hexdigest() for path in paths}
            (kit / 'manifest.json').write_text(json.dumps(dict(files=files)), encoding='utf-8')
            host, dns, cli = [f'/other root/{path} {files[path]}\n' for path in paths]
            output = (host + 'isolation.com scripts/m44/isolation/owners.mjs 0 0.12 '
                      'M4.4 concurrent SDK owners, GC, heap limit, cancellation and late retirement: pass\n'
                      + dns + 'test-dns_work.com 0 3.1 M4 DNS WorkPool and Loop: pass\n'
                      + cli + CLI + 'tests/fixtures/network/read-ownership.mjs 0 0.2 read ownership ok\n'
                      + cli + CLI + 'scripts/m44/isolation/cancel.mjs 0 0.2 pending cancellation ok')
            self.check_mutations('isolation', output, [
                (files[paths[2]], 'a' * 64), ('network/probes', 'combined/probes'), ('owners.mjs', 'cancel.mjs'),
                ('test-dns_work.com 0', 'wrong.com 0'), ('cancel.mjs 0', 'cancel.mjs 10'), ('/other root', '/different'),
            ], kit)
            with self.assertRaises(ValueError):
                check_suite('isolation', output, kit, 'combined')

    def test_raw_pressure_block_is_not_an_http_exchange(self):
        handler = object.__new__(Handler)
        with patch('http.server.BaseHTTPRequestHandler.parse_request', side_effect=BrokenPipeError) as parse:
            handler.raw_requestline = bytes(RAW_PRESSURE_SIZE)
            self.assertFalse(handler.parse_request())
            self.assertTrue(handler.close_connection)
            parse.assert_not_called()
            for other in (bytes(RAW_PRESSURE_SIZE - 1), bytes(RAW_PRESSURE_SIZE - 1) + b'x',
                          bytes(RAW_PRESSURE_SIZE) + b'x',
                          b'GET / HTTP/1.1\r\n', b'bad'):
                handler.raw_requestline = other
                with self.assertRaises(BrokenPipeError):
                    handler.parse_request()

    def test_only_peer_disconnects_are_silent(self):
        handler = object.__new__(Handler)
        with patch('http.server.BaseHTTPRequestHandler.handle') as handle:
            for error in (ConnectionAbortedError, ConnectionResetError):
                handle.side_effect = error
                handler.handle()
            handle.side_effect = OSError
            with self.assertRaises(OSError):
                handler.handle()

    def test_trial_cleanup_after_retirement_only(self):
        import ci_network as ci
        for error in (RuntimeError('unconfirmed'), ValueError('timed out')):
            with patch.object(ci, 'capture', side_effect=[error, dict(exit=0, output='')]) as probe:
                with self.assertRaises(type(error)):
                    ci.windows_trial('result.json')
                if isinstance(error, RuntimeError):
                    probe.assert_called_once()
                else:
                    self.assertEqual(probe.call_count, 2)
                    self.assertEqual(probe.call_args.args[0][-1], '-CleanupOnly')
                    self.assertEqual(probe.call_args.kwargs['env'], probe.call_args_list[0].kwargs['env'])

    def test_independent_trial_never_removes_rules_before_job_retirement(self):
        import ci_network as ci
        for complete in (False, True):
            with tempfile.TemporaryDirectory() as tmp, patch.object(ci.shutil, 'which', return_value='pwsh.exe'), \
                    patch('node_oracle.supervised', return_value=dict(supervisor_cleanup=dict(complete=complete),
                          supervisor_reason='timeout', exit_code=None)), patch.object(
                          ci, 'capture', return_value=dict(exit=0, output='')) as cleanup:
                with self.assertRaises(ValueError if complete else RuntimeError):
                    ci.windows_trial(Path(tmp) / 'offline.trial.json', independent=True)
                self.assertEqual(cleanup.call_count, int(complete))
                if complete:
                    self.assertEqual(cleanup.call_args.args[0][-2:], ['-Independent', '-CleanupOnly'])

    def test_trial_active_rule_and_full_image_path_are_required(self):
        import ci_network as ci
        token = 'ab' * 16
        root = PureWindowsPath('C:/temp') / ('Preview offline ' + token)
        digest = 'ab' * 32
        trials = {}
        for mode, apps in (('outbound-any', {'offline': ['offline ok']}), ('loopback-only', ci.APPS)):
            ranges = ['Any'] if mode == 'outbound-any' else [
                '0.0.0.0-126.255.255.255', '128.0.0.0-255.255.255.255', '::2-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff']
            rules = {}
            for key in ('cli', *apps):
                path = root / mode / ('qaplet-one.com' if key == 'cli' else key + '.com')
                if key == 'offline':
                    path = root / 'Standalone app/renamed offline.com'
                rules[key] = dict(program=str(path), name=f'Qaplet-{token}-{mode}-{key}', state='OK',
                                  store='ActiveStore', enabled=True, action='Block', profile='Any',
                                  direction='Outbound', remote_address=ranges)
            examples = {k: dict(qjb_sha256=digest, ape_sha256=digest, qjb_output=v, ape_output=v) for k, v in apps.items()}
            trials[mode] = dict(cli_sha256=digest, version=ci.VERSION, rules=rules, examples=examples)
        ci.check_trial_records(trials, digest, root=root, trial_id=token)
        image = trials['outbound-any']['rules']['offline']
        for change in (dict(enabled=False), dict(state='Error'), dict(store='PersistentStore'),
                       dict(program=str(root / 'other/renamed offline.com')), dict(direction='Inbound'),
                       dict(remote_address=[]), dict(name='other')):
            with patch.dict(image, change), self.assertRaises(ValueError):
                ci.check_trial_records(trials, digest, root=root, trial_id=token)

    @unittest.skipUnless(sys.platform == 'linux', 'Actions POSIX consumer')
    def test_extracted_apes_only(self):
        import ci_network as ci
        with tempfile.TemporaryDirectory() as tmp, patch.object(ci, 'KIT', Path(tmp)):
            for name in ('test.com', 'data.qjb', 'other.com'):
                (ci.KIT / name).touch(mode=0o600)
            before = ci.inventory()
            ci.restore_execute({'test.com', 'data.qjb'})
            self.assertEqual(before, ci.inventory())
            for name in before:
                self.assertEqual((ci.KIT / name).stat().st_mode & 0o111, 0o100 if name == 'test.com' else 0)

    def test_profile_images(self):
        import ci_network as ci
        with tempfile.TemporaryDirectory() as tmp, patch.object(ci, 'KIT', Path(tmp)):
            files = {f'{name}/qaplet-one.com': 'a' * 64 for name in ci.PROFILES}
            ci.write(ci.KIT / 'manifest.json', dict(files=files))
            network = [('version', [ci.KIT / 'network/qaplet-one.com'])]
            combined = [('version', [ci.KIT / 'combined/qaplet-one.com'])]
            records = {'version': dict(exit=0, output=ci.VERSION, images=ci.inputs(network[0][1], files))}
            with patch.object(ci, 'operations', return_value=network):
                ci.check_records(ci.KIT / 'network', records)
                with self.assertRaisesRegex(ValueError, 'Wrong image'):
                    ci.check_records(ci.KIT / 'combined', records)
            with patch.object(ci, 'operations', return_value=combined), self.assertRaisesRegex(ValueError, 'Wrong image'):
                ci.check_records(ci.KIT / 'combined', records)

    def test_http_executions(self):
        ownership = FIXTURE + 'read-ownership.mjs 0 0.1 read ownership ok'
        lines = [ownership, FIXTURE + 'clone-event.mjs 0 0.2 request and event ok']
        client = FIXTURE + 'client.mjs -- '
        dns = 'dns [{"address":"127.0.0.1","family":4}]'
        refused = ' 1 0.3 ' + dns + ' qaplet: code=7 fetch failed: TLS handshake or certificate verification failed'
        for url in ('http://127.0.0.1:1234', 'https://localhost:1235', 'https://localhost:1236'):
            lines.append('Transport ' + {'1234': 'plain', '1235': 'TLSv1_2', '1236': 'TLSv1_3'}[url[-4:]])
            ca = ' issuer.pem' if url.startswith('https:') else ''
            lines.append(client + url + ca + ' 0 0.1 ' + dns + '\nhello, Qaplet\n' + hashlib.sha512(b'abc').hexdigest())
            if ca:
                lines.append(client + url + ' untrusted.pem' + refused)
                lines.append(client + url.replace('localhost', '127.0.0.1') + ca + refused)
            lines.extend([CLI + '/work tree/examples/http-client.mjs -- ' + url + '/hello' + ca +
                          ' 0 0.1 HTTP 200\n{"message":"hello, Qaplet"}',
                          FIXTURE + 'edges.mjs -- ' + url + ca + ' 0 0.1 ' +
                          edge_receipt(bool(ca)),
                          FIXTURE + 'agent.mjs -- ' + url + ca + ' 0 0.1 agent, concurrent verbs and chunked upload ok'])
        for port, change in enumerate(({'leaf': 'expired.pem'}, {'protocol': 'h2'}), 1237):
            lines.extend([f'Rejecting {change}', client + f'https://localhost:{port} issuer.pem' + refused])
        check_suite('m4_client_test', '\n'.join(lines).replace(':1236', ':1235'), None, 'network')
        self.check_mutations('m4_client_test', '\n'.join(lines), [
            ('Transport TLSv1_3', 'Transport TLSv1_2'),
            ('code=7 fetch failed: ', 'code=7 '),
            ('code=7 fetch failed: ', 'code=6 fetch failed: '),
            ('TLS handshake or certificate verification failed', 'TLS handshake failed'),
            (ownership + '\n', ''), (ownership, ownership + '\n' + ownership), ('untrusted.pem 1', 'untrusted.pem 0'),
            ('1235/hello', '1236/hello'), ('1234 0', '1234 10'), ('hello, Qaplet\n', 'hello, Qaplet\nfailure\n'),
            ('/trickle HTTP timeout', '/trickle success'), ('expired.pem', 'issuer.pem'), ('HTTP 200', 'HTTP 500'),
            ('pressure boundary 64KiB passed', 'pressure boundary 64KiB passed '),
        ])

    def test_tls_observations(self):
        lines = []
        aes = 'TLSv1.3 TLS1-3-AES-256-GCM-SHA384'

        def add(version, args, status, error=0, flags=0, suite='- -'):
            lines.append(f"TLSv1_{version} {args} b'status={status} tls={error} verify={flags} "
                         f"size={0 if status else 85} read=900 write=500 {suite} native_before=5 "
                         "native_expected=5 native_end=5 native_peak=8 psa_before=0 psa_end=2 psa_peak=4'")

        for version, suite in ((2, 'TLSv1.2 TLS-ECDHE-ECDSA-WITH-AES-256-GCM-SHA384'), (3, aes)):
            add(version, 'ok localhost issuer', 0, suite=suite)
            add(version, 'cert wrong.invalid issuer', 30, -9984, 4)
            add(version, 'cert localhost untrusted', 30, -9984, 8)
        add(2, 'ok localhost issuer', 0, suite='TLSv1.2 TLS-ECDHE-ECDSA-WITH-CHACHA20-POLY1305-SHA256')
        add(3, 'alpn localhost issuer', 30, -30080)
        add(3, 'limit localhost issuer', 24, suite=aes)
        add(3, 'truncated localhost issuer', 30, suite=aes)
        add(3, 'deadline localhost issuer', 17, flags=4294967295)
        add(3, 'cancel localhost issuer', 23, flags=4294967295)
        for name in ('limit', 'truncated'):
            case = next(line for line in lines if line.startswith('TLSv1_3 ' + name + ' '))
            self.check_mutations('tls', '\n'.join(lines), [
                (case, case.replace('read=900', 'read=0')), (case, case.replace('write=500', 'write=0'))])
        self.check_mutations('tls', '\n'.join(lines), [
            ('status=0', 'status=10'), ('verify=4', 'verify=0'), ('native_end=5', 'native_end=6'),
            ('CHACHA20', 'AES'), ('psa_peak=4', 'psa_peak=1'), ('size=85', 'size=0'), ('write=500', 'write=0'),
        ])


if __name__ == '__main__':
    unittest.main()
