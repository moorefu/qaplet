# SPDX-License-Identifier: MIT
"""Network qualification on the Ubuntu supply and two actual x64 consumers."""
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

from workflow_support import workspace

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / 'out/network'
RESULTS = ROOT / 'out/network-results'
APPS = {'connected-local': ['HTTP 200 hello, Qaplet', 'SSE connected', 'WebSocket echo'],
        'local-service': ['4 clients: static, JSON, 404']}
PROFILES = ('network', 'combined')
HOSTS = {'Linux': 'linux-x64', 'Windows': 'win-x64'}
SUITES = ('m4_socket_test', 'm4_client_test', 'm4_ws_test', 'm43_trust_test', 'm43_echo')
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
        for command in ((tool, 'run', package), (exe,)):
            require(invoke(*command) == expected, 'Unexpected application result ' + app)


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
    write(KIT / 'manifest.json', dict(identity(), files=inventory()))
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        print('network-sha256=' + sha(KIT / 'manifest.json'), file=output)


def check_supply():
    path = KIT / 'manifest.json'
    digest = sha(path)
    require(os.environ['NETWORK_SHA'] == digest, 'Network manifest mismatch')
    files = inventory()
    require(json.loads(path.read_bytes()) == dict(identity(), files=files), 'Supply bytes or run mismatch')
    return digest


TRIALS = ['outbound-any', 'loopback-only']


def receipt(host, digest):
    return dict(identity(), host=host, manifest=digest, status='pass', profiles=list(PROFILES),
                suites=list(SUITES), offline=TRIALS if host == 'win-x64' else [],
                isolation='pass', examples=list(APPS))


def test():
    digest = check_supply()
    host = HOSTS[platform.system()]
    require(platform.machine().lower() in ('x86_64', 'amd64') and os.environ['NETWORK_TARGET'] == host,
            'Expected native x64 consumer')
    for profile in PROFILES:
        folder = KIT / profile
        tool = folder / 'qaplet-one.com'
        version = subprocess.check_output([*LOADER, tool, '--version'], timeout=20).strip()
        require(version == b'qaplet 0.3.0-alpha.1 (Embed SDK ABI 1)', 'Unexpected network CLI')
        for probe in ('crypto_provider', 'dns_lookup', 'tcp_client', 'tcp_transport'):
            run(*LOADER, folder / 'probes' / ('test-' + probe + '.com'), timeout=40)
        run(sys.executable, 'scripts/m4_tls_test.py', folder / 'tls-client.com')
        for suite in SUITES:
            run(sys.executable, 'scripts/' + suite + '.py', tool)
    run(sys.executable, 'scripts/m44/isolation/run.py', KIT / 'combined', KIT / 'isolation.com')
    with tempfile.TemporaryDirectory(prefix='network consumer ') as tmp:
        examples(Path(tmp), tool, KIT / 'combined')
    root = RESULTS / host
    if host == 'win-x64':
        evidence = root / 'offline.json'
        root.mkdir(exist_ok=True, parents=True)
        run('pwsh', '-NoProfile', '-File', 'scripts/m44/windows.ps1', evidence, timeout=220)
        require(json.loads(evidence.read_bytes()) == TRIALS, 'Missing active Windows trials')
    require(check_supply() == digest, 'Network supply changed during execution')
    write(root / 'receipt.json', receipt(host, digest))


def verify():
    digest = check_supply()
    for host in HOSTS.values():
        path = RESULTS / host / 'receipt.json'
        require(json.loads(path.read_bytes()) == receipt(host, digest), 'Bad receipt ' + host)
    trials = RESULTS / 'win-x64/offline.json'
    require(json.loads(trials.read_bytes()) == TRIALS, 'Wrong Windows trials')
    print('Verified Ubuntu supply, Windows and Linux x64 trials', identity(), digest)


if __name__ == '__main__':
    {'build': build, 'test': test, 'verify': verify}[sys.argv[1]]()
