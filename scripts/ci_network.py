# SPDX-License-Identifier: MIT
"""Network qualification on the Ubuntu supply and two actual x64 consumers."""
import hashlib
import base64
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import uuid

from network_observations import check_suite
from network_process import capture, run_child
from version import product_version
from workflow_support import acquire_archive, read_json, workspace

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / 'out/network'
OFFLINE = ROOT / 'out/windows-offline'
RESULTS = ROOT / 'out/network-results'
APPS = {'connected-local': ['HTTP 200 hello, Qaplet', 'SSE connected', 'WebSocket echo'],
        'local-service': ['4 clients: static, JSON, 404']}
OFFLINE_APP = {
    'main.mjs': """import { readFileSync } from 'node:fs';
import { URL } from 'node:url';
import { message } from './message.mjs';
const read = name => readFileSync(new URL(name, import.meta.url), 'utf8');
const config = JSON.parse(read('./config.json'));
if (config.resource !== './label.txt' || read(config.resource) !== message) throw Error('embedded resources');
console.log(message);
""",
    'message.mjs': "export const message = 'offline ok';",
    'config.json': '{"resource":"./label.txt"}',
    'label.txt': 'offline ok',
}
PROFILES = ('network', 'combined')
HOSTS = {'Linux': 'linux-x64', 'Windows': 'win-x64'}
SUITES = ('m4_socket_test', 'm4_client_test', 'm4_ws_test', 'm43_trust_test',
          'm4_abort_trust_test', 'm43_echo')
PROFILE_LOCKS = ('qaplet.lock.json', 'm4-tls-candidate.lock.json', 'installer-deps.lock.json')
ISOLATION = 'scripts/m44/isolation/'
WINDOWS_TRIAL = 'scripts/m44/windows.ps1'
TLS_TEST = 'scripts/m4_tls_test.py'
# Track concrete profile inputs, including suites with historical filenames.
PROFILE_INPUTS = {WINDOWS_TRIAL, TLS_TEST, 'scripts/m4_provider.py', 'scripts/m4_application_test.py',
                  'tests/contracts/test_m41_ws.py',
                  *('scripts/' + suite + '.py' for suite in SUITES),
                  *('toolchains/' + name for name in PROFILE_LOCKS)}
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
                locks={name: sha(ROOT / 'toolchains' / name) for name in PROFILE_LOCKS})


def run(*args, cwd=ROOT, timeout=150):
    subprocess.run(args, cwd=cwd, check=True, timeout=timeout)


def acquire(cache, *, installer=True, fetch=True):
    from ci_preview import prepare_sources
    from m4_provider import LOCK
    if installer:
        prepare_sources(cache, fetch=fetch)
    lock = json.loads(LOCK.read_bytes())
    name = 'mbedtls-4.1.2.tar.bz2'
    url = 'https://github.com/Mbed-TLS/mbedtls/releases/download/mbedtls-4.1.2/' + name
    require(lock['url'] == url and lock['archive'] == name, 'Unexpected provider input')
    dest = cache / 'sources/mbedtls-4.1.2' / name
    acquire_archive(dest, lock, fetch=fetch)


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
                result = run_child([*LOADER, *args], cwd=folder, timeout=25, check=True)
                return result.stdout.decode().splitlines()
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


def offline_supply(profile, *, combined):
    """Stage only the Ubuntu CLI, three QJBs, their images and the tiny offline fixture."""
    OFFLINE.mkdir(parents=True)
    tool = OFFLINE / 'qaplet-one.com'
    shutil.copy(profile / tool.name, tool)
    if combined:
        for name in APPS:
            for ext in ('.com', '.qjb'):
                shutil.copyfile(profile / (name + ext), OFFLINE / (name + ext))
    else:
        examples(OFFLINE, tool)
    source = OFFLINE / 'offline-source'
    source.mkdir()
    for name, text in OFFLINE_APP.items():
        (source / name).write_bytes(text.encode())
    for args in (('pack', 'offline-source', '-o', 'offline.qjb'), ('compile', 'offline.qjb', '-o', 'offline.com')):
        run(*LOADER, tool, *args, cwd=OFFLINE)
    manifest = OFFLINE / 'manifest.json'
    write(manifest, dict(identity(), profile='combined' if combined else 'network', files=offline_files()))
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        print('offline-sha256=' + sha(manifest), file=output)


def offline_files():
    from qjb_offsets import verify_embedded
    files = {p.relative_to(OFFLINE).as_posix(): sha(p) for p in OFFLINE.rglob('*')
             if p.is_file() and not p.is_symlink() and p != OFFLINE / 'manifest.json'}
    expected = {'qaplet-one.com', *('offline-source/' + name for name in OFFLINE_APP)}
    for name in ('offline', *APPS):
        expected.update((name + '.qjb', name + '.com'))
    require(files.keys() == expected and not any(p.is_symlink() for p in OFFLINE.rglob('*')),
            'Incomplete Windows offline originals')
    for name, content in OFFLINE_APP.items():
        require((OFFLINE / 'offline-source' / name).read_bytes() == content.encode(), 'Offline fixture changed')
    for name in ('offline', *APPS):
        embedded = verify_embedded(OFFLINE / (name + '.com'))
        require(embedded['embedded']['packageSha256'] == files[name + '.qjb'], 'Embedded QJB differs')
        if name == 'offline':
            members = {row['path'] for row in embedded['members']}
            require({'app/' + key for key in OFFLINE_APP} <= members, 'Offline QJB lacks required resources')
    return files


def check_offline_supply(digest):
    path = OFFLINE / 'manifest.json'
    require(sha(path) == digest, 'Wrong Windows offline supply digest')
    data = read_json(path)
    require(data['profile'] in PROFILES and data == dict(identity(), profile=data['profile'], files=offline_files()),
            'Windows offline inputs or run differ')
    return data


def build(*, shared=None, fetch=True):
    cache = Path(workspace(ROOT)['cache_root'])
    acquire(cache, fetch=fetch)
    KIT.mkdir(parents=True)
    scratch = ROOT / 'out/network-trial-build'
    scratch.mkdir()
    sdk = ROOT / 'out/m3-ci/supply/sdk/artifacts/sdk'
    require(json.loads((sdk / 'manifest.json').read_bytes())['source_commit'] == identity()['commit'],
            'Isolation SDK checkout mismatch')
    run('bash', ISOLATION + 'build.sh', cache, sdk, scratch / 'owners')
    shutil.copy(scratch / 'owners/isolation.com', KIT)
    for profile in PROFILES:
        work = scratch / profile
        from verification_product import PROFILE
        flags = PROFILE if profile == 'combined' else ('--m4-provider', '--check-builtins')
        if shared and profile == 'network':
            work = shared
        else:
            run(sys.executable, 'scripts/qjb_preview.py', 'build', *flags, '-o', work, timeout=1100)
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


def check_supply(expected=None):
    path = KIT / 'manifest.json'
    digest = sha(path)
    require((expected or os.environ['NETWORK_SHA']) == digest, 'Network manifest mismatch')
    files = inventory()
    require(json.loads(path.read_bytes()) == dict(identity(), files=files), 'Supply bytes or run mismatch')
    validate_files(files)
    return digest


VERSION = f'qaplet {product_version()} (Embed SDK ABI 1)'
PROBES = ('crypto_provider', 'dns_lookup', 'tcp_client', 'tcp_transport')
SSE = 'SSE line, event, UTF-8, CRLF and callback close passed'


def validate_files(files, *, kit=None, root=None):
    kit, root = kit or KIT, root or ROOT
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
    provider = root / 'toolchains/m4-tls-candidate.lock.json'
    for profile in PROFILES:
        prefix = profile + '/m4-provider/'
        require(files[prefix + provider.name] == sha(provider), 'Provider lock mismatch')
        lock = json.loads(provider.read_bytes())
        require(files[prefix + 'sources/' + lock['archive']] == lock['sha256'], 'Provider archive mismatch')
        tracked = json.loads((kit / prefix / 'inventory.json').read_bytes())['sha256']
        require({prefix + name: digest for name, digest in tracked.items()} ==
                {k: v for k, v in files.items() if k.startswith(prefix) and k != prefix + 'inventory.json'},
                'Incomplete provider materials')
        matrix = json.loads((kit / profile / 'matrix.json').read_bytes())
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
    yield 'tls', [sys.executable, TLS_TEST, folder / 'tls-client.com']
    for suite in SUITES:
        yield suite, [sys.executable, 'scripts/' + suite + '.py', tool]
    for name in ('fs', 'archive'):
        yield 'installer/' + name, [*LOADER, tool, 'run', '--compat=node',
                                    'tests/fixtures/network/profile-' + name + '.mjs']
    yield 'isolation', [sys.executable, ISOLATION + 'run.py', folder, KIT / 'isolation.com']


EXACT = {
    'server': 'loopback server, chunked echo, keep-alive, event stream and close passed',
    'ws-lifecycle': 'ws lifecycle ok',
    'network/sse-bounds': SSE, 'installer/codec': 'codec ok',
    'installer/fs': 'fs registered', 'installer/archive': 'archive registered',
    'crypto_provider': 'crypto provider vectors passed',
    'dns_lookup': 'M4 DNS local lookup: pass',
    'tcp_client': 'M4.1 DNS to TCP client: pass',
    'tcp_transport': 'M4 TCP loopback: pass',
    'wait_boundary': 'socket wait 63/64 tail readiness and cleanup passed',
    'm43_echo': 'ten 65528-byte binary frames, 2049 short frames and close passed',
}


def check_record(profile, key, record, *, kit=None, version=VERSION):
    require(set(record) == {'exit', 'output'} and type(record['exit']) is int and
            isinstance(record['output'], str) and 0 < len(record['output']) <= 262144, 'Invalid record ' + key)
    absent = key.startswith('installer/') and profile == 'network'
    require(record['exit'] == int(absent), 'Wrong result for ' + key)
    if key == 'version':
        require(record['output'].strip() == version, 'Unexpected version')
    elif key in EXACT:
        expected = 'qaplet: code=6 UNSUPPORTED' if absent else EXACT[key]
        require(record['output'].strip() == expected, 'Unexpected ' + key)
    else:
        check_suite(key, record['output'], kit or KIT, profile)


def inputs(command, files):
    # Derive image bindings from the actual argv, not the observation label.
    result = {}
    for item in command:
        if isinstance(item, Path) and item.suffix == '.com':
            path = item.relative_to(KIT).as_posix()
            result[path] = files[path]
    require(bool(result), 'Missing supplied image')
    return result


def check_records(folder, records, covered=(), *, version=VERSION):
    require(set(records) == {key for key, _ in operations(folder)} - set(covered), 'Incomplete operation logs')
    files = json.loads((folder.parent / 'manifest.json').read_bytes())['files']
    for key, row in records.items():
        # Derive the expected image independently of the producer's command selection.
        image = 'qaplet-one.com'
        if key == 'tls':
            image = 'tls-client.com'
        elif key in PROBES:
            image = 'probes/test-' + key + '.com'
        path = 'isolation.com' if key == 'isolation' else folder.name + '/' + image
        record = row.copy()
        require(record.pop('images', None) == {path: files[path]}, 'Wrong image for ' + key)
        check_record(folder.name, key, record, kit=folder.parent, version=version)


def trial_digest(host, digest, evidence=None):
    if host != 'win-x64':
        return None
    evidence = evidence or RESULTS / host / 'offline.json'
    check_windows(json.loads(evidence.read_bytes()), digest)
    return sha(evidence)


def check_receipt(host, digest, data, *, differential=None, trial=None):
    replay_receipt(host, digest, data, identity(), KIT, differential=differential, trial=trial)


def replay_receipt(host, digest, data, origin, kit, *, differential, trial=None, version=VERSION):
    """Use a separately verified origin and kit for detached readback."""
    profiles = data['profiles']
    require(set(profiles) == set(PROFILES), 'Missing profile')
    if differential is not None:
        files = json.loads((kit / 'manifest.json').read_bytes())['files']
        replay_profile(differential, host, files, version=version)
        covered = set(HOST_CASES[host]) & {key for key, _ in operations(kit / 'network')}
        require(not covered.intersection(profiles['network']), 'Duplicate network execution')
        profiles = {**profiles, 'network': dict(profiles['network'])}
        for key in covered:
            measured = differential['observations'][key]
            profiles['network'][key] = dict(measured['record'], images={measured['image']: measured['sha256']})
    split = host == 'win-x64' and differential is not None and trial is None
    for name in PROFILES:
        check_records(kit / name, profiles[name], ('version',) if split and name == 'combined' else (), version=version)
    require(data == dict(origin, host=host, manifest=digest, profiles=data['profiles'],
                         trial=None if split else trial_digest(host, digest, trial),
                         examples={} if split else {app: [output, output] for app, output in APPS.items()}),
            'Bad receipt ' + host)


def windows_trial(evidence, *, independent=False):
    cmd = ['pwsh', '-NoProfile', '-File', WINDOWS_TRIAL, '-Evidence', evidence]
    env = dict(os.environ, NETWORK_TRIAL_ID=uuid.uuid4().hex, QAPLET_TRIAL_VERSION=VERSION)

    def cleanup():
        result = capture([*cmd, '-CleanupOnly'], timeout=60, env=env)
        require(result['exit'] == 0, 'Rule cleanup failed ' + result['output'])

    # capture returns or reports a probe failure only after supervisor retirement.
    # Leave blocks on this disposable host if retirement cannot be established.
    if independent:
        from node_oracle import supervised
        cmd[0] = shutil.which('pwsh')
        require(cmd[0], 'environment_failure: PowerShell unavailable')
        cmd.append('-Independent')
        record = supervised(list(map(str, cmd)), evidence.parent / 'offline', 300, env, 262144, cwd=ROOT)
        record['trial_id'] = env['NETWORK_TRIAL_ID']
        if record.get('supervisor_cleanup', {}).get('complete') is not True:
            write(evidence.with_name('supervisor.json'), record)
            raise RuntimeError('Unconfirmed retirement: isolation retained')
        try:
            cleanup()
        finally:
            write(evidence.with_name('supervisor.json'), record)
        require(not record['supervisor_reason'] and record['exit_code'] == 0,
                'Windows isolation failed: see offline-capture logs')
        return
    try:
        trial = capture(cmd, timeout=300, env=env)
    except ValueError:
        cleanup()
        raise
    cleanup()
    require(trial['exit'] == 0, 'Windows isolation failed ' + trial['output'])


def restore_execute(files):
    # Actions ZIP extraction drops mode bits. Restore only owner execution on
    # supplied APEs after validating the complete manifest and content hashes.
    for name in files:
        if name.endswith('.com'):
            path = KIT / name
            require(path.is_file() and not path.is_symlink(), 'Invalid executable ' + name)
            path.chmod(path.stat().st_mode | 0o100)


def test(*, supplement=False):
    digest = check_supply()
    host = HOSTS[platform.system()]
    require(platform.machine().lower() in ('x86_64', 'amd64') and os.environ['NETWORK_TARGET'] == host,
            'Expected native x64 consumer')
    files = json.loads((KIT / 'manifest.json').read_bytes())['files']
    if host == 'linux-x64':
        restore_execute(files)
    split = host == 'win-x64' and supplement
    profiles = {}
    for profile in PROFILES:
        folder = KIT / profile
        records = profiles[profile] = {}
        covered = HOST_CASES[host] if supplement and profile == 'network' else (('version',) if split else ())
        for name, command in operations(folder):
            if name in covered:
                continue
            record = records[name] = dict(capture(command), images=inputs(command, files))
            print(profile, name, record['exit'], record['output'], flush=True)
        check_records(folder, records, covered)
    output = {}
    if not split:
        with tempfile.TemporaryDirectory(prefix='network consumer ') as tmp:
            output = examples(Path(tmp), KIT / 'combined/qaplet-one.com', KIT / 'combined')
    root = RESULTS / host
    if host == 'win-x64' and not split:
        evidence = root / 'offline.json'
        root.mkdir(exist_ok=True, parents=True)
        windows_trial(evidence)
    require(check_supply() == digest, 'Network supply changed during execution')
    write(root / 'receipt.json', dict(identity(), host=host, manifest=digest, profiles=profiles,
                                      trial=None if split else trial_digest(host, digest), examples=output))


def check_windows(data, digest):
    current = identity()
    require({k: v for k, v in data.items() if k != 'trials'} ==
            dict(commit=current['commit'], run=current['run'], attempt=current['attempt'], manifest=digest),
            'Windows trial identity')
    folder = KIT / 'combined'
    check_trial_records(data['trials'], folder / 'qaplet-one.com')
    for name, result in data['trials']['loopback-only']['examples'].items():
        for kind, suffix in [('qjb', '.qjb'), ('ape', '.com')]:
            require(result[kind + '_sha256'] == sha(folder / (name + suffix)), 'Windows rebuild mismatch')


def check_trial_records(data, cli, *, root=None, trial_id=None, version=VERSION):
    require(set(data) == {'outbound-any', 'loopback-only'}, 'Missing Windows trial')
    cli_sha = sha(cli) if isinstance(cli, Path) else cli
    require(re.fullmatch('[a-f0-9]{64}', cli_sha), 'Invalid trial CLI digest')
    outside = ['0.0.0.0-126.255.255.255', '128.0.0.0-255.255.255.255',
               '::2-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff']
    for mode, row in data.items():
        require(row['version'] == version and row['cli_sha256'] == cli_sha, 'Wrong trial CLI')
        offline = mode == 'outbound-any'
        expected = {'offline': ['offline ok']} if offline else APPS
        require(set(row['rules']) == {'cli', *expected} and set(row['examples']) == set(expected),
                'Unexpected Windows images')
        folder = PureWindowsPath(row['rules']['cli']['program']).parent
        require(folder.is_absolute() and folder.name.lower() == mode, 'Wrong trial folder')
        if root:
            require(folder == root / mode, 'Trial folder differs from the owned root')
        for key, rule in row['rules'].items():
            name = 'qaplet-one.com' if key == 'cli' else key + '.com'
            target = root / 'Standalone app/renamed offline.com' if root and key == 'offline' else folder / name
            if root:
                require(rule['name'] == f'Qaplet-{trial_id}-{mode}-{key}' and rule['store'] == 'ActiveStore'
                        and rule['state'] == 'OK', 'Rule was not active for ' + key)
            require(PureWindowsPath(rule['program']) == target and rule['enabled'] is True
                    and rule['direction'] == 'Outbound' and rule['action'] == 'Block' and rule['profile'] == 'Any'
                    and sorted(rule['remote_address']) == sorted(['Any'] if offline else outside),
                    'Firewall evidence mismatch for ' + key)
        for name, output in expected.items():
            result = row['examples'][name]
            for kind in ('qjb', 'ape'):
                require(result[kind + '_output'] == output, 'Windows execution mismatch')
                require(re.fullmatch('[a-f0-9]{64}', result[kind + '_sha256']), 'Windows rebuild mismatch')


def windows_offline():
    root = RESULTS / 'win-x64'
    root.mkdir(parents=True, exist_ok=True)
    if not (platform.system() == 'Windows' and platform.machine().lower() == 'amd64'
            and os.environ.get('NETWORK_TARGET') == 'win-x64' and os.environ.get('RUNNER_ARCH') == 'X64'
            and os.environ.get('RUNNER_OS') == 'Windows' and os.environ.get('TRIAL_ENVIRONMENT') == 'github-hosted'
            and os.environ.get('GITHUB_ACTIONS') == 'true'):
        write(root / 'offline.json', dict(status='blocked', reason='environment_failure'))
        raise ValueError('environment_failure: disposable hosted Windows x64 required')
    digest = os.environ['NETWORK_SHA']
    data = check_offline_supply(digest)
    tree = subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'], cwd=ROOT, text=True).strip()
    shutil.copyfile(OFFLINE / 'manifest.json', root / 'offline.manifest.json')
    try:
        windows_trial(root / 'offline.trial.json', independent=True)
    except (OSError, RuntimeError, ValueError) as error:
        write(root / 'offline.json', dict(status='blocked', reason='environment_failure', detail=str(error)))
        raise
    require(check_offline_supply(digest) == data, 'Offline supply changed')
    source = dict(commit=data['commit'], tree=tree, run_id=data['run'], attempt=data['attempt'])
    result = replay_offline(root, source, os.environ['PLAN_ID'], os.environ['PRODUCER_MANIFEST'], digest)
    write(root / 'offline.json', result)


def replay_offline(root, source, plan_id, producer, digest, *, version=VERSION):
    """Reconstruct WO01–06 from the original logs, independent of any Windows summary."""
    from input_lock import exact_hash
    for value in (plan_id, producer, digest):
        exact_hash(value)
    exact_hash(source['tree'], 40)
    names = ['offline.trial.json', 'offline.trial.json.cleanup.json', 'supervisor.json', 'offline.manifest.json']
    trial, cleanup, supervisor, supply = (read_json(root / name) for name in names)
    hashes = {name: sha(root / name) for name in names}
    current = dict(commit=source['commit'], run=source['run_id'], attempt=source['attempt'])
    require(hashes['offline.manifest.json'] == digest and supply['profile'] in PROFILES
            and trial['manifest'] == digest and trial['producer_manifest_digest'] == producer
            and trial['plan_id'] == plan_id and all(row[k] == v for k, v in current.items() for row in (trial, supply)),
            'Windows offline candidate or source differs')
    trial_id = trial['trial_id']
    directory = PureWindowsPath(trial['root'])
    runner = trial['runner_identity']
    require(re.fullmatch('[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}', trial_id)
            and directory.is_absolute() and '..' not in directory.parts and directory.name == 'Preview offline ' + trial_id
            and runner == dict(name=runner['name'], os='Windows', arch='X64', environment='github-hosted')
            and runner['name'] and re.fullmatch(r'10\.0\.[0-9]+\.[0-9]+', trial['windows_version'])
            and sorted(trial['profiles']) == ['Domain', 'Private', 'Public'], 'Wrong Windows runner or firewall profiles')
    files = supply['files']
    check_trial_records(trial['trials'], files['qaplet-one.com'], root=directory, trial_id=trial_id, version=version)
    outputs = {'offline': ['offline ok'], **APPS}
    actual, rules = {}, {}
    rows = iter(trial['processes'])

    def process(key, argv, output=None):
        raw = next(rows, None)
        require(raw is not None and raw['argv'] == argv and type(raw['exit']) is int and raw['exit'] == 0
                and type(raw['pid']) is int and raw['pid'] > 0 and raw['stderr'] == ''
                and PureWindowsPath(raw['program']) == PureWindowsPath(row['rules'][key]['program'])
                and PureWindowsPath(raw['cwd']) == PureWindowsPath(raw['program']).parent
                and raw['sha256'] == files['qaplet-one.com' if key == 'cli' else key + '.com'],
                'Wrong Windows program, invocation or process exit')
        text = base64.b64decode(raw['stdout'], validate=True).decode('utf-8')
        require(output is None or text.splitlines() == output, 'Unexpected Windows process output')
        return text

    for mode, apps in (('outbound-any', ('offline',)), ('loopback-only', APPS)):
        row = trial['trials'][mode]
        rules.update({rule['name']: rule for rule in row['rules'].values()})
        process('cli', ['--version'], [version])
        for app in apps:
            package, image = app + '.qjb', app + '.com'
            built = row['examples'][app]
            require(built['qjb_sha256'] == files[package] and built['ape_sha256'] == files[image],
                    'Windows package differs from Ubuntu')
            if app == 'offline':
                require(built['standalone'] == ['renamed offline.com'], 'Missing isolated single-file launch')
            process('cli', ['pack', 'source', '-o', package])
            inspection = json.loads(process('cli', ['inspect', package, '--json']))
            require(inspection['integrity'] == 'verified' and inspection['manifest']['entry'] == 'app/main.mjs',
                    'Missing QJB inspection')
            resources = {item['path']: item['sha256'] for item in inspection['resources']['members']}
            if app == 'offline':
                require(all(resources['app/' + k] == files['offline-source/' + k] for k in OFFLINE_APP),
                        'Embedded module, resource or configuration differs')
            if app == 'local-service':
                require('app/index.html' in resources, 'Missing embedded service page')
            process('cli', ['verify', package, '--portable'])
            process('cli', ['compile', package, '-o', image])
            process('cli', ['run', package], outputs[app])
            actual[app] = process(app, [], outputs[app]).splitlines()
    require(next(rows, None) is None, 'Unexpected Windows process')
    job = supervisor['supervisor_cleanup']
    argv = supervisor['argv']
    require(supervisor['trial_id'] == trial_id and supervisor['supervisor_reason'] is None
            and supervisor['timed_out'] is False and supervisor['exit_code'] == 0
            and supervisor['timeout_seconds'] == 300 and supervisor['capture']['truncated'] is False
            and PureWindowsPath(argv[0]).name.lower() == 'pwsh.exe' and argv[1:5] == ['-NoProfile', '-File', WINDOWS_TRIAL, '-Evidence']
            and argv[5:] == [str(PureWindowsPath(supervisor['cwd']) / 'out/network-results/win-x64/offline.trial.json'), '-Independent']
            and job['scope'] == 'owned non-breakaway Job' and job['created_suspended'] is job['assigned_before_resume'] is True
            and job['active_processes'] == job['retained_processes_before_cleanup'] == 0 and job['complete'] is True
            and job['live_job_members_before_cleanup'] == [] and job['terminate_owned_job'] is True,
            'Offline supervisor failed or retained processes')
    for stream in ('stdout', 'stderr'):
        name = 'offline-capture/' + stream + '.log'
        hashes[name] = sha(root / name)
        size = (root / name).stat().st_size
        require(hashes[name] == supervisor['logs'][stream]['sha256'] and size == supervisor['logs'][stream]['size_bytes']
                and (stream == 'stdout' or not size),
                'Windows supervisor raw logs differ')
    require(cleanup['trial_id'] == trial_id and cleanup['directory'] == trial['root'] and cleanup['directory_removed'] is True
            and sorted(cleanup['removed']) == sorted(rules) and cleanup['remaining_rules'] == cleanup['tcp_listeners']
            == cleanup['udp_endpoints'] == [], 'Windows cleanup incomplete')
    return dict(contract_id='qualification.windows_trial', status='pass', source_commit=source['commit'],
                tested_tree=source['tree'], producer_manifest_digest=producer, consumed_artifact_digest=digest,
                candidate_identity=dict(current, plan_id=plan_id, profile=supply['profile']),
                windows_version=trial['windows_version'], runner_identity=runner, trial_mode=list(trial['trials']),
                program_identity=files, firewall_rules=rules, process_exit=[r['exit'] for r in trial['processes']],
                expected=outputs, actual=actual, cleanup_status=cleanup, originals=hashes)


def verify():
    digest = check_supply()
    for host in HOSTS.values():
        path = RESULTS / host / 'receipt.json'
        check_receipt(host, digest, json.loads(path.read_bytes()))
    print('Verified Ubuntu supply, Windows and Linux x64 trials', identity(), digest)

# Stable case IDs name product behavior. Historical observer names stay private.
PROTOCOLS = {
    'dns_lookup': 'dns.local', 'tcp_client': 'dns.connect', 'tcp_transport': 'tcp.ownership',
    'tls': 'tls.handshake_cleanup', 'm4_socket_test': 'tcp.dual_stack',
    'm4_client_test': 'http.framing_timeout_backpressure', 'm4_abort_trust_test': 'http.abort',
    'm43_trust_test': 'https.trust', 'network/sse-bounds': 'sse.bounds',
    'm4_ws_test': 'websocket.upgrade', 'm43_echo': 'websocket.backpressure',
    'server': 'http.server_stream_close', 'ws-lifecycle': 'websocket.lifecycle',
    'download': 'https.download', 'wait_boundary': 'socket.windows_wait_boundary',
}
HOST_CASES = {
    'linux-x64': tuple(key for key in PROTOCOLS if key != 'wait_boundary'),
    'win-x64': ('tcp_transport', 'wait_boundary', 'm4_socket_test', 'm4_abort_trust_test'),
    'linux-arm64': ('tcp_client', 'tls'),
}


def build_profile(supply, *, qualification=False, fetch=True, windows_offline=False):
    """Build the standalone network profile once. Keep installer trials in qualification."""
    cache = Path(workspace(ROOT)['cache_root'])
    acquire(cache, installer=False, fetch=fetch)
    work = supply.parent / 'network-build'
    run(sys.executable, 'scripts/qjb_preview.py', 'build', '--m4-provider',
        '--check-builtins', '-o', work, timeout=1100)
    if qualification:
        from verification_product import FILES, inspect_product
        build(shared=work, fetch=fetch)
        # Stage the actual extended product in the sealed supply for every native consumer.
        combined = KIT / 'combined'
        inspect_product(combined)
        (supply / 'product').mkdir()
        for name in FILES:
            shutil.copyfile(combined / name, supply / 'product' / name)
    if windows_offline:
        offline_supply(KIT / 'combined' if qualification else work, combined=qualification)
    profile = supply / 'network'
    (profile / 'probes').mkdir(parents=True)
    for name in ('qaplet-one.com', 'tls-client.com', 'matrix.json',
                 'probes/test-tcp_client.com', 'probes/test-tcp_transport.com', 'probes/test-dns_lookup.com'):
        shutil.copyfile(work / name, profile / name)
    shutil.copytree(work / 'm4-provider', profile / 'm4-provider')


def websocket_fixture():
    template = (ROOT / 'tests/fixtures/network/ws-lifecycle.mjs').read_text(encoding='utf-8')
    factory = (ROOT / 'src/network_ws.js').read_text(encoding='utf-8')
    require(template.count('/*INSERT_WS_FACTORY*/') == 1, 'Missing WebSocket factory insertion point')
    return template.replace('/*INSERT_WS_FACTORY*/', factory)


def profile_commands(folder, target, output):
    commands = dict(operations(folder))
    commands['wait_boundary'] = [*commands['tcp_transport'], '--wait-boundary']
    if 'ws-lifecycle' in HOST_CASES[target]:
        generated = output.with_suffix('.ws-lifecycle.mjs')
        generated.write_text(websocket_fixture(), encoding='utf-8')
        launch = [*LOADER, folder / 'qaplet-one.com', 'run', '--compat=node']
        commands['server'] = [*launch, 'tests/fixtures/network/server.mjs']
        commands['ws-lifecycle'] = [*launch, generated]
    commands['download'] = [*commands['tls'], '--commander-cache', folder.parent / 'npm',
                            '--received', output]
    return {key: commands[key] for key in HOST_CASES[target]}


def profile_image(key):
    if key == 'wait_boundary':
        return 'probes/test-tcp_transport.com'
    return ('probes/test-' + key + '.com' if key in PROBES else
            'tls-client.com' if key in ('tls', 'download') else 'qaplet-one.com')


def check_profile_case(key, record, *, version=VERSION):
    if key == 'download':
        from npm_inputs import LOCK, read_lock
        archive = read_lock(LOCK)['packages']['commander']['archive']
        expected = 'Verified local HTTPS {} {} {}'.format(archive['file'], archive['size_bytes'], archive['sha256'])
        lines = record['output'].splitlines()
        require(record['exit'] == 0 and len(lines) == 10 and lines[-1] == expected, 'Incomplete TLS transfer')
        # The transfer observer checks process exits 41/42 separately.
        # Every connection here has already negotiated valid TLS.
        for line in lines[:-1]:
            require(line.startswith("TLSv1_3 archive localhost issuer b'status=0 tls=0 verify=0 "),
                    'Wrong transfer verdict')
    else:
        check_record('network', key, record, version=version)


def replay_profile(raw, target, digests, *, version=VERSION):
    records = raw['observations']
    require(raw['target'] == target and set(records) == set(HOST_CASES[target]), 'Network selection mismatch')
    for key, row in records.items():
        image = 'network/' + profile_image(key)
        require(row['image'] == image and row['sha256'] == digests[image], 'Network executable mismatch')
        if key == 'wait_boundary':
            require(row['argv'][-1] == '--wait-boundary', 'Wait observer was not selected')
        check_profile_case(key, row['record'], version=version)
    require(raw['cases'] == {PROTOCOLS[k]: 'pass' for k in HOST_CASES[target]}, 'Network case mismatch')


def run_profile(supply, target, report):
    from foundation import host_facts
    host = host_facts()
    raw = dict(status='fail', target=target, host=host, cases={}, observations={})
    try:
        require((host['os'], host['execution_arch']) == {
            'linux-x64': ('Linux', 'x86_64'), 'win-x64': ('Windows', 'x86_64'),
            'linux-arm64': ('Linux', 'aarch64')}[target], 'Unexpected network host')
        folder = supply / 'network'
        for key, cmd in profile_commands(folder, target, report.with_suffix('')).items():
            image = folder / profile_image(key)
            require(image in cmd, 'Missing network image')
            if os.name != 'nt':
                image.chmod(image.stat().st_mode | 0o100)
            row = dict(image=image.relative_to(supply).as_posix(), sha256=sha(image), argv=list(map(str, cmd)))
            raw['observations'][key] = row
            raw['cases'][PROTOCOLS[key]] = 'fail'
            row['record'] = capture(cmd)
            check_profile_case(key, row['record'])
            require(sha(image) == row['sha256'], 'Network image changed')
            raw['cases'][PROTOCOLS[key]] = 'pass'
        raw['status'] = 'pass'
    except (KeyError, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        raw['reason'] = str(error)
    write(report, raw)
    return int(raw['status'] != 'pass')


if __name__ == '__main__':
    if sys.argv[1] == 'run-profile':
        sys.exit(run_profile(Path(sys.argv[2]).resolve(), sys.argv[3], Path(sys.argv[4])))
    {'build': build, 'test': test, 'verify': verify, 'windows-offline': windows_offline,
     'supplement': lambda: test(supplement=True)}[sys.argv[1]]()
