# SPDX-License-Identifier: MIT
"""Network qualification on the Ubuntu supply and two actual x64 consumers."""
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import re
import shutil
import subprocess
import sys
import signal
import tempfile
import threading
import uuid

from workflow_support import workspace

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / 'out/network'
RESULTS = ROOT / 'out/network-results'
APPS = {'connected-local': ['HTTP 200 hello, Qaplet', 'SSE connected', 'WebSocket echo'],
        'local-service': ['4 clients: static, JSON, 404']}
PROFILES = ('network', 'combined')
HOSTS = {'Linux': 'linux-x64', 'Windows': 'win-x64'}
SUITES = ('m4_socket_test', 'm4_client_test', 'm4_ws_test', 'm43_trust_test',
          'm4_abort_trust_test', 'm43_echo')
LOADER = [] if os.name == 'nt' else ['/bin/bash']


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.write('\n')


def identity():
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    require(commit == os.environ['GITHUB_SHA'], 'Unexpected checkout')
    return dict(commit=commit, run=os.environ['GITHUB_RUN_ID'], attempt=os.environ['GITHUB_RUN_ATTEMPT'],
                locks={name: sha(ROOT / 'toolchains' / name) for name in (
                    'qaplet.lock.json', 'm4-tls-candidate.lock.json', 'installer-deps.lock.json')})


def run(*args, cwd=ROOT, timeout=150):
    subprocess.run(args, cwd=cwd, check=True, timeout=timeout)


def acquire(cache):
    from ci_preview import prepare_sources
    from m4_provider import LOCK, checked_archive
    prepare_sources(cache)
    lock = json.loads(LOCK.read_bytes())
    name = 'mbedtls-4.1.2.tar.bz2'
    url = 'https://github.com/Mbed-TLS/mbedtls/releases/download/mbedtls-4.1.2/' + name
    require(lock['url'] == url and lock['archive'] == name, 'Unexpected provider input')
    dest = cache / 'sources/mbedtls-4.1.2' / name
    if not dest.exists():
        dest.parent.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            path = Path(tmp) / name
            run('curl', '-fsSL', '--retry', '2', '--proto', '=https', '--proto-redir', '=https',
                '--max-filesize', str(lock['size_bytes']), '-o', path, url, timeout=240)
            checked_archive(path, lock)
            path.replace(dest)
    checked_archive(dest, lock)


def examples(folder, tool, reference=None):
    actual = {}
    for app, expected in APPS.items():
        with tempfile.TemporaryDirectory(prefix='network input ') as tmp:
            source = Path(tmp) / 'source'
            if app == 'connected-local':
                source.mkdir()
                shutil.copyfile(ROOT / 'examples/connected-local.mjs', source / 'main.mjs')
            else:
                shutil.copytree(ROOT / 'examples/local-service', source)
            package, exe = folder / (app + '.qjb'), folder / (app + '.com')
            def invoke(*args):
                return subprocess.check_output([*LOADER, *args], cwd=folder, timeout=25).decode().splitlines()
            invoke(tool, 'pack', source, '-o', package)
            require(json.loads('\n'.join(invoke(tool, 'inspect', package, '--json'))), 'Empty inspection')
            invoke(tool, 'verify', package, '--portable')
            invoke(tool, 'compile', package, '-o', exe)
        if reference:
            for file in (package, exe):
                require(sha(file) == sha(reference / file.name), 'Build mismatch ' + file.name)
        actual[app] = []
        for command in ((tool, 'run', package), (exe,)):
            actual[app].append(invoke(*command))
            require(actual[app][-1] == expected, 'Unexpected application result ' + app)
    return actual


def inventory():
    return {p.relative_to(KIT).as_posix(): sha(p) for p in KIT.rglob('*')
            if p.is_file() and p != KIT / 'manifest.json'}


def build():
    cache = Path(workspace(ROOT)['cache_root'])
    acquire(cache)
    KIT.mkdir(parents=True)
    scratch = ROOT / 'out/network-build'
    scratch.mkdir()
    sdk = ROOT / 'out/m3-ci/supply/sdk/artifacts/sdk'
    require(json.loads((sdk / 'manifest.json').read_bytes())['source_commit'] == identity()['commit'],
            'Isolation SDK checkout mismatch')
    run('bash', 'scripts/m44/isolation/build.sh', cache, sdk, scratch / 'owners')
    shutil.copy(scratch / 'owners/isolation.com', KIT)
    for profile in PROFILES:
        work = scratch / profile
        optional = ['--installer'] if profile == 'combined' else []
        run(sys.executable, 'scripts/qjb_preview.py', 'build', '--m4-provider', *optional,
            '--check-builtins', '-o', work, timeout=1100)
        dest = KIT / profile
        dest.mkdir()
        for name in ('qaplet-one.com', 'tls-client.com', 'app-host.com', 'matrix.json'):
            shutil.copy(work / name, dest)
        shutil.copytree(work / 'probes', dest / 'probes')
        shutil.copytree(work / 'm4-provider', dest / 'm4-provider')
    combined = KIT / 'combined'
    examples(combined, combined / 'qaplet-one.com')
    files = inventory()
    validate_files(files)
    write(KIT / 'manifest.json', dict(identity(), files=files))
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        print('network-sha256=' + sha(KIT / 'manifest.json'), file=output)


def check_supply():
    path = KIT / 'manifest.json'
    digest = sha(path)
    require(os.environ['NETWORK_SHA'] == digest, 'Network manifest mismatch')
    files = inventory()
    require(json.loads(path.read_bytes()) == dict(identity(), files=files), 'Supply bytes or run mismatch')
    validate_files(files)
    return digest


VERSION = 'qaplet 0.3.0-alpha.1 (Embed SDK ABI 1)'
PROBES = ('crypto_provider', 'dns_lookup', 'tcp_client', 'tcp_transport')
SSE = 'SSE line, event, UTF-8, CRLF and callback close passed'


def validate_files(files):
    required = {'isolation.com', *(f'combined/{app}.{suffix}' for app in APPS for suffix in ('qjb', 'com'))}
    for profile in PROFILES:
        names = ['qaplet-one.com', 'app-host.com', 'tls-client.com', 'matrix.json',
                 'm4-provider/inventory.json', 'm4-provider/NOTICE', 'm4-provider/sbom.cdx.json',
                 'm4-provider/m4-tls-candidate.lock.json', 'm4-provider/sources/mbedtls-4.1.2.tar.bz2']
        names.extend(f'probes/test-{p}.com' for p in (*PROBES, 'dns_work'))
        names.extend(f'm4-provider/licenses/{p}/{d}LICENSE' for p in ('mbedtls', 'tf-psa-crypto')
                     for d in ('', 'framework/'))
        required.update(f'{profile}/{p}' for p in names)
    require(required <= files.keys(), 'Incomplete supply ' + str(sorted(required - files.keys())))
    require(files['network/qaplet-one.com'] != files['combined/qaplet-one.com'], 'Repeated CLI')
    provider = ROOT / 'toolchains/m4-tls-candidate.lock.json'
    for profile in PROFILES:
        prefix = profile + '/m4-provider/'
        require(files[prefix + provider.name] == sha(provider), 'Provider lock mismatch')
        lock = json.loads(provider.read_bytes())
        require(files[prefix + 'sources/' + lock['archive']] == lock['sha256'], 'Provider archive mismatch')
        tracked = json.loads((KIT / prefix / 'inventory.json').read_bytes())['sha256']
        require({prefix + name: digest for name, digest in tracked.items()} ==
                {k: v for k, v in files.items() if k.startswith(prefix) and k != prefix + 'inventory.json'},
                'Incomplete provider materials')
        matrix = json.loads((KIT / profile / 'matrix.json').read_bytes())
        active = {x['id']: x['provider'] for x in matrix['builtins'] if x['registered']}
        for module in ('node:http', 'node:https', 'node:net', 'node:tls'):
            require(active.get(module) == 'network', 'Missing ' + module)
        for module in ('qaplet:archive', 'qaplet:compression', 'qaplet:fs'):
            require(active.get(module) == ('installer' if profile == 'combined' else None),
                    'Wrong profile ' + profile)


def operations(folder):
    tool = folder / 'qaplet-one.com'
    yield 'version', [*LOADER, tool, '--version']
    for name in ('installer/codec', 'network/sse-bounds'):
        yield name, [*LOADER, tool, 'run', '--compat=node', 'tests/fixtures/' + name + '.mjs']
    for probe in PROBES:
        yield probe, [*LOADER, folder / 'probes' / ('test-' + probe + '.com')]
    yield 'tls', [sys.executable, 'scripts/m4_tls_test.py', folder / 'tls-client.com']
    for suite in SUITES:
        yield suite, [sys.executable, 'scripts/' + suite + '.py', tool]
    for name in ('fs', 'archive'):
        yield 'installer/' + name, [*LOADER, tool, 'run', '--compat=node',
                                    'tests/fixtures/network/profile-' + name + '.mjs']
    yield 'isolation', [sys.executable, 'scripts/m44/isolation/run.py', folder, KIT / 'isolation.com']


EXACT = {
    'version': VERSION, 'network/sse-bounds': SSE, 'installer/codec': 'codec ok',
    'installer/fs': 'fs registered', 'installer/archive': 'archive registered',
    'crypto_provider': 'crypto provider vectors passed',
    'dns_lookup': 'M4 DNS local lookup: pass',
    'tcp_client': 'M4.1 DNS to TCP client: pass',
    'tcp_transport': 'M4 TCP loopback: pass',
    'm43_echo': 'ten 65528-byte binary frames, 2049 short frames and close passed',
}


def check_suite(key, output):
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if key == 'm4_ws_test':
        expected = ('ok ws', 'reject-proof ws', 'reject-mask ws', 'ok wss')
        require(len(lines) == len(expected) and all(
            re.fullmatch(prefix + r'://localhost:[1-9]\d{0,4}/ pass', line)
            for line, prefix in zip(lines, expected)), 'Invalid WebSocket results')
    elif key == 'tls':
        cases = []
        for line in lines:
            match = re.fullmatch(r"TLSv1_([23]) (\w+) ([\w.]+) (\w+) b'status=(\d+) tls=-?\d+ verify=\d+ .+'", line)
            require(match, 'Bad TLS observation')
            cases.append(' '.join(match.groups()))
        required = [f'{v} {case}' for v in (2, 3) for case in (
            'ok localhost issuer 0', 'cert wrong.invalid issuer 30', 'cert localhost untrusted 30')]
        required.append('2 ok localhost issuer 0')
        required.extend('3 ' + mode + ' localhost issuer ' + code for mode, code in (
            ('alpn', '30'), ('limit', '24'), ('truncated', '30'), ('deadline', '17'), ('cancel', '23')))
        require(cases == required, 'Incomplete TLS suite')
    elif key == 'm4_client_test':
        for line in ('hello, Qaplet', 'gzip, request body cancellation and transport limits passed',
                     'small queue pressure, ordered callbacks and buffered abort passed'):
            require(lines.count(line) == 3, 'Unexpected HTTP result ' + line)
        require(sum(line.endswith('qaplet: code=7 TLS handshake or certificate verification failed')
                    for line in lines) == 6, 'Unexpected TLS refusals')
    else:
        expected = {
            'm4_socket_test': ['echo 127.0.0.1 131091', 'echo ::1 131091'],
            'm43_trust_test': ['TLS trust checks passed'],
            'm4_abort_trust_test': ['abort and trust passed'],
            'isolation': ['M4.4 concurrent SDK owners, GC, heap limit, cancellation and late retirement: pass',
                          'M4 DNS WorkPool and Loop: pass', 'read ownership ok', 'pending cancellation ok'],
        }[key]
        if key == 'isolation':
            require(len(lines) == 8 and all(re.fullmatch(r'.+\.com [0-9a-f]{64}', line)
                                           for line in lines[::2]), 'Bad isolation inputs')
            lines = lines[1::2]
        require(len(lines) == len(expected) and all(
            re.fullmatch(r'[\w-]+\.com .*?0 [0-9.]+ ' + re.escape(value), line)
            for line, value in zip(lines, expected)), 'Wrong observations ' + key)


def check_record(profile, key, record):
    require(set(record) == {'exit', 'output'} and type(record['exit']) is int and
            isinstance(record['output'], str) and 0 < len(record['output']) <= 262144, 'Invalid record ' + key)
    absent = key.startswith('installer/') and profile == 'network'
    require(record['exit'] == int(absent), 'Wrong result for ' + key)
    if key in EXACT:
        expected = 'qaplet: code=6 UNSUPPORTED' if absent else EXACT[key]
        require(record['output'].strip() == expected, 'Unexpected ' + key)
    else:
        check_suite(key, record['output'])


def capture(command, timeout=150):
    # Drain only up to the cap and one sentinel byte. A full pipe applies
    # backpressure until the owner terminates the process group.
    limit = 262144
    options = {} if os.name == 'nt' else {'start_new_session': True}
    with subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          **options) as child:
        data = bytearray()
        reader = threading.Thread(target=lambda: data.extend(child.stdout.read(limit + 1)), daemon=True)
        reader.start()
        try:
            reader.join(timeout)
            require(not reader.is_alive(), 'Probe timed out')
            require(len(data) <= limit, 'Excessive probe output')
            code = child.wait(timeout=5)
        finally:
            if child.poll() is None:
                if os.name == 'nt':
                    kill = Path(os.environ['SystemRoot']) / 'System32/taskkill.exe'
                    try:
                        subprocess.run([kill, '/PID', str(child.pid), '/T', '/F'], timeout=10)
                    finally:
                        if child.poll() is None:
                            child.kill()
                else:
                    os.killpg(child.pid, signal.SIGKILL)
                child.wait(timeout=10)
            reader.join(5)
        return dict(exit=code, output=data.decode('utf-8', errors='replace'))


def check_records(folder, records):
    require(set(records) == {key for key, _ in operations(folder)}, 'Incomplete operation logs')
    for key, record in records.items():
        check_record(folder.name, key, record)


def trial_digest(host, digest):
    if host != 'win-x64':
        return None
    evidence = RESULTS / host / 'offline.json'
    check_windows(json.loads(evidence.read_bytes()), digest)
    return sha(evidence)


def check_receipt(host, digest, data):
    profiles = data['profiles']
    require(set(profiles) == set(PROFILES), 'Missing profile')
    for name in PROFILES:
        check_records(KIT / name, profiles[name])
    require(data == dict(identity(), host=host, manifest=digest, profiles=profiles,
                         trial=trial_digest(host, digest), examples={app: [output, output] for app, output in APPS.items()}),
            'Bad receipt ' + host)


def test():
    digest = check_supply()
    host = HOSTS[platform.system()]
    require(platform.machine().lower() in ('x86_64', 'amd64') and os.environ['NETWORK_TARGET'] == host,
            'Expected native x64 consumer')
    profiles = {}
    for profile in PROFILES:
        folder = KIT / profile
        records = profiles[profile] = {}
        for name, command in operations(folder):
            record = records[name] = capture(command)
            print(profile, name, record['exit'], record['output'], flush=True)
        check_records(folder, records)
    with tempfile.TemporaryDirectory(prefix='network consumer ') as tmp:
        output = examples(Path(tmp), KIT / 'combined/qaplet-one.com', KIT / 'combined')
    root = RESULTS / host
    if host == 'win-x64':
        evidence = root / 'offline.json'
        root.mkdir(exist_ok=True, parents=True)
        cmd = ['pwsh', '-NoProfile', '-File', 'scripts/m44/windows.ps1', '-Evidence', evidence]
        env = dict(os.environ, NETWORK_TRIAL_ID=uuid.uuid4().hex)
        try:
            subprocess.run(cmd, check=True, env=env)
        finally:
            subprocess.run([*cmd, '-CleanupOnly'], check=True, env=env, timeout=60)
    require(check_supply() == digest, 'Network supply changed during execution')
    write(root / 'receipt.json', dict(identity(), host=host, manifest=digest, profiles=profiles,
                                      trial=trial_digest(host, digest), examples=output))


def check_windows(data, digest):
    current = identity()
    require({k: v for k, v in data.items() if k != 'trials'} ==
            dict(commit=current['commit'], run=current['run'], attempt=current['attempt'], manifest=digest),
            'Windows trial identity')
    data = data['trials']
    outside = ['0.0.0.0-126.255.255.255', '128.0.0.0-255.255.255.255',
               '::2-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff']
    require(set(data) == {'outbound-any', 'loopback-only'}, 'Missing Windows trial')
    tool = KIT / 'combined/qaplet-one.com'
    for mode, row in data.items():
        require(row['version'] == VERSION and row['cli_sha256'] == sha(tool), 'Wrong trial CLI')
        offline = mode == 'outbound-any'
        expected = {'offline': ['offline ok']} if offline else APPS
        require(set(row['rules']) == {'cli', *expected} and set(row['examples']) == set(expected),
                'Unexpected Windows images')
        folder = PureWindowsPath(row['rules']['cli']['program']).parent
        require(folder.is_absolute() and folder.name.lower() == mode, 'Wrong trial folder')
        for key, rule in row['rules'].items():
            name = tool.name if key == 'cli' else key + '.com'
            require(PureWindowsPath(rule['program']) == folder / name and rule['enabled'] is True
                    and rule['direction'] == 'Outbound' and rule['action'] == 'Block' and rule['profile'] == 'Any'
                    and sorted(rule['remote_address']) == sorted(['Any'] if offline else outside),
                    'Firewall evidence mismatch for ' + key)
        for name, output in expected.items():
            result = row['examples'][name]
            for kind, suffix in [('qjb', '.qjb'), ('ape', '.com')]:
                digest = result[kind + '_sha256']
                require(result[kind + '_output'] == output, 'Windows execution mismatch')
                require(re.fullmatch('[a-f0-9]{64}', digest) and
                        (offline or digest == sha(tool.parent / (name + suffix))), 'Windows rebuild mismatch')


def verify():
    digest = check_supply()
    for host in HOSTS.values():
        path = RESULTS / host / 'receipt.json'
        check_receipt(host, digest, json.loads(path.read_bytes()))
    print('Verified Ubuntu supply, Windows and Linux x64 trials', identity(), digest)

if __name__ == '__main__':
    {'build': build, 'test': test, 'verify': verify}[sys.argv[1]]()
