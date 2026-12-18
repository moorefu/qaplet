#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay real POSIX and pinned npm Node cases in the full-system ARM64 guest."""

import argparse
import ast
import base64
import hashlib
from io import BytesIO
import json
import lzma
from pathlib import Path
import shutil
import subprocess
import tarfile
import uuid

from build_ape import BuildError
from commander_acceptance import selected_cases
from core_gate import require, same
from foundation import ROOT, now
from m3_guest_hosted_supply import hosted_supply_roots, product_root, verify_hosted_build
from m3_guest_node import (CLI, FIXTURES, LOADER, checked, command, oracle_inputs, payload, replay_evidence,
                           replay_transport, require_distinct_export_output)
from m3_guest_node_resources import TTY_HOST, TTY_SOURCE
from node_clack_terminal import CASES as CLACK
from node_tty_evidence import READLINE_ROUTES, native_handle_limit_proven, restoration_proven
import npm_inputs
from sdk_node_example import MATRIX
from workflow_support import guard_evidence_outputs, write_evidence_report, write_json


DRIVER = '/payload/platform/run.sh'
RUNTIME = '/payload/platform/python.tar.gz'
APPS = '/payload/platform/apps.tar.gz'
PYTHON_LOCK = ROOT / 'guests/arm64-m3-python.lock.json'
UBUNTU_KEYRING = Path('/usr/share/keyrings/ubuntu-archive-keyring.gpg')
APP_FILES = {'commander-transform.mjs': ROOT / 'examples/commander-transform.mjs',
             'commander-original-imports.mjs': FIXTURES / 'node-oracle/commander-original-imports.mjs',
             'file-error-fields.mjs': FIXTURES / 'node-commander/file-error-fields.mjs',
             **{name: FIXTURES / 'node-clack' / name for name in ('cli.mjs', 'entry.mjs', 'wizard.mjs')}}
SCRIPTS = ('node_tty_pty.py', 'node_tty_evidence.py', 'node_clack_terminal.py', 'commander_acceptance.py',
           'node_oracle.py', 'foundation.py', 'workflow_support.py', 'evidence.py')
TTY = {'unicode': 'tty-unicode.mjs', 'resize': 'tty-resize.mjs', 'stream-close': 'tty-stream-close.mjs',
       'signal-term': 'process-signals.mjs', 'signal-default': 'process-signals.mjs', 'signal-raw': 'process-signals.mjs'}
TTY_PRODUCT_ONLY = {'stream-close'}
PERMISSIONS = ('permissions', 'metadata-permissions')
COMMANDER = tuple(case.name for case in selected_cases())


def observer_scripts(source, side):
    # Older frozen Commander observers ran without the unified input reader.
    # The SDK terminal observer does not import Commander.
    if side != 'sdk':
        observer = source / 'scripts/commander_acceptance.py'
        imports = ast.parse(observer.read_bytes(), filename=str(observer)).body
        if any(isinstance(node, ast.ImportFrom) and node.module == 'input_lock' for node in imports):
            return (*SCRIPTS, 'input_lock.py')
    return SCRIPTS


def scenarios(development_profile):
    if development_profile is None:
        return (('tty', TTY), ('permission', PERMISSIONS), ('commander', COMMANDER), ('clack', CLACK))
    require(development_profile == 'full', 'Unexpected development platform profile')
    # Keep ownership, real permissions, file effects, and a live interactive pair.
    return (('tty', ('unicode', 'stream-close', 'signal-term')), ('permission', PERMISSIONS),
            ('commander', ('transform-files', 'denied-destination')), ('clack', ('success',)))


def commands(flags, backend, development_profile=None):
    setup = command('m3-platform-setup', [DRIVER, 'setup'])
    setup['expected_stdout'] = 'M3 guest test tools staged\n'
    catalog = [setup]
    if backend == 'sdk':
        for name, fixture in (('general', 'tty-sdk.mjs'), ('readline', 'sdk-terminal-held.mjs')):
            catalog.append(command('m3-sdk-terminal-' + name, [DRIVER, 'terminal-host', name, 'product', LOADER,
                           '/payload/platform/' + TTY_HOST + '.com', '/payload/platform/' + fixture,
                           *(['--readline'] if name == 'readline' else [])], timeout=60))
        return catalog
    for side, executable in (('product', [LOADER, CLI, 'run', '--compat=node']), ('oracle', ['/payload/oracle-node', *flags])):
        if backend != 'both' and backend != side:
            continue
        for domain, names in scenarios(development_profile):
            for name in names:
                if domain == 'tty' and side == 'oracle' and name in TTY_PRODUCT_ONLY:
                    continue
                argv = [DRIVER, domain, name, side, *executable]
                if domain == 'tty':
                    argv.append('/payload/platform/' + TTY[name])
                    if side == 'product' and name.startswith('signal-'):
                        argv.append('--')
                    if side == 'oracle' and name == 'unicode':
                        argv.append('manual-restore')
                if domain == 'permission':
                    argv.append('/payload/platform/' + name + '.mjs')
                catalog.append(command(f'm3-{domain}-{name}-{side}', argv, timeout=120 if domain == 'clack' else 60))
    return catalog


def app_sources(args, evidence):
    source = product_root(args)
    receipt = evidence.json(checked(args.npm_report))
    lock_path = source / npm_inputs.LOCK.relative_to(ROOT)
    lock_identity = checked(lock_path, {'sha256': receipt['lock']['sha256'], 'size_bytes': lock_path.stat().st_size})
    require(receipt['status'] == 'pass' and receipt['command'] == 'materialize' and receipt['network'] == 'disabled' and
            receipt['install_scripts'] == 'not_run', 'Need original offline npm materialization with no install hooks')
    lock = npm_inputs.read_lock(lock_path)
    packages = Path(receipt['materialized'])
    npm_inputs.verify_materialized(packages, lock, lock_identity['sha256'])
    checked_graph = {}
    npm_inputs.verify(lock, args.npm_cache, checked_graph)
    require(receipt['graph'] == checked_graph['graph'] and receipt['packages'] == checked_graph['packages'],
            'Original npm archives or package graph differ from offline materialization')
    sources = {path.relative_to(packages).as_posix(): path for path in packages.rglob('*') if path.is_file()}
    return {**sources, **{name: source / path.relative_to(ROOT) for name, path in APP_FILES.items()}}, checked_graph


def verify_python_packages(evidence, metadata, packages, signer, keyring):
    wanted = {(item['name'], item['version']): item for item in packages}
    available = set()
    for group in metadata:
        release = evidence.read(group['release'])
        verification = subprocess.run(['gpgv', '--status-fd=1', '--keyring', str(keyring), '-'],
                                      input=release, capture_output=True, timeout=30)
        valid = [line.split()[2] for line in verification.stdout.splitlines() if line.startswith(b'[GNUPG:] VALIDSIG ')]
        require(verification.returncode == 0 and valid == [signer.encode()],
                'Locked ARM64 Python release signature failed Ubuntu archive key verification')
        index = evidence.read(group['index'])
        expected = [group['index']['sha256'], str(len(index)), 'main/binary-arm64/Packages.xz']
        require(any(line.split() == expected for line in release.decode('utf-8').splitlines()),
                'Locked ARM64 Python index must match its signed Ubuntu release')
        for stanza in lzma.decompress(index).decode('utf-8').split('\n\n'):
            fields = dict(line.split(': ', 1) for line in stanza.splitlines() if ': ' in line and not line[0].isspace())
            key = (fields.get('Package'), fields.get('Version'))
            if key in wanted and fields.get('Architecture') == 'arm64':
                package = wanted[key]
                if (fields.get('Filename'), fields.get('SHA256'), fields.get('Size')) == (
                        package['filename'], package['sha256'], str(package['size_bytes'])):
                    available.add(key)
    require(available == wanted.keys(), 'Locked ARM64 Python packages must belong to the signed Ubuntu indexes')


def verify_python_package_members(package_tar, members):
    with tarfile.open(fileobj=BytesIO(package_tar), mode='r:') as archive:
        for member in members:
            source = archive.extractfile(member['source'])
            require(source is not None, 'Signed ARM64 Python package member is missing: ' + member['source'])
            with source:
                data = source.read()
            require(len(data) == member['size_bytes'] and hashlib.sha256(data).hexdigest() == member['sha256'],
                    'Signed ARM64 Python package member differs from the deployed bundle: ' + member['target'])


def verified_python_runtime(evidence, python_report, keyring=UBUNTU_KEYRING, *, product_source=ROOT):
    runtime = evidence.json(checked(python_report))
    lock = evidence.json(checked(product_source / PYTHON_LOCK.relative_to(ROOT)))
    guest_lock = evidence.json(checked(product_source / 'guests/arm64.lock.json'))
    require(lock['schema_version'] == 1 and runtime['status'] == 'pass' and
            runtime.get('snapshot') == lock['snapshot'] == guest_lock['snapshot_id'] and
            same(runtime['bundle'], lock['bundle']) and same(runtime['source'], lock['source']),
            'Locked ARM64 Python observer receipt and bundle required')
    evidence.read(runtime['source'])
    metadata = runtime['metadata']
    require(len(metadata) == len(lock['metadata']), 'Locked ARM64 Python metadata inventory differs')
    for record, pinned in zip(metadata, lock['metadata']):
        require(all(same(record[key], pinned[key]) for key in ('release', 'index')) and
                hashlib.sha256(record['signature'].encode()).hexdigest() == pinned['signature_status_sha256'],
                'Locked ARM64 Python metadata or original signature status differs')
    packages = runtime['packages']
    require([{key: value for key, value in package.items() if key != 'path'} for package in packages] == lock['packages'],
            'Locked ARM64 Python package inventory differs')
    members = runtime['members']
    inventory = json.dumps(members, sort_keys=True, separators=(',', ':')).encode()
    require(len(members) == lock['members']['count'] and hashlib.sha256(inventory).hexdigest() == lock['members']['inventory_sha256'],
            'Locked ARM64 Python member inventory differs')
    evidence.read(checked(keyring))
    verify_python_packages(evidence, metadata, packages, guest_lock['signer_fingerprint'], keyring.resolve())
    for package in packages:
        original = evidence.read(package)
        process = subprocess.run(['dpkg-deb', '--fsys-tarfile', '-'], input=original, capture_output=True, timeout=60)
        require(process.returncode == 0, 'Cannot read locked ARM64 Python package: ' + package['name'])
        verify_python_package_members(process.stdout, [item for item in members if item['package'] == package['name']])
    expected = {member['target']: member for member in members}
    bundle = runtime['bundle']
    with tarfile.open(fileobj=BytesIO(evidence.read(bundle)), mode='r:gz') as archive:
        archived = archive.getmembers()
        require(len(archived) == len(expected) and {member.name for member in archived} == set(expected),
                'Locked ARM64 Python bundle member inventory differs')
        for member in archived:
            require(member.isfile() and member.size == expected[member.name]['size_bytes'],
                    'Wrong ARM64 Python bundle member: ' + member.name)
            with archive.extractfile(member) as stream:
                require(hashlib.sha256(stream.read()).hexdigest() == expected[member.name]['sha256'],
                        'Changed ARM64 Python bundle member: ' + member.name)
    return bundle


def terminal_host_inputs(args, producer, members, evidence):
    name = TTY_HOST + '.com'
    fixture = 'sdk/node-tty/tty-sdk.mjs'
    if getattr(args, 'hosted_lineage', None):
        import m3_tty

        _, hosts, retained = verify_hosted_build(args, args.tty_host, m3_tty.verify_build)
        artifact = checked(hosts[TTY_HOST])
        general = checked(retained[fixture])
    else:
        host = evidence.json(checked(args.tty_host))
        require(host['status'] == 'pass' and host['external_directory_removed'] is True and host['host_artifact']['audit']['status'] == 'pass' and
                same(host['host_source'], members[TTY_SOURCE]) and same(host['supplier'], checked(args.supplier)) and
                same(host['archive'], producer['package']), 'Audited external terminal Host did not use the selected SDK')
        artifact = checked(args.tty_host.parent / name, host['host_artifact'])
        general = checked(args.distribution / fixture, members[fixture])
    held = 'sdk/node-readline/sdk-terminal-held.mjs'
    return [payload('/payload/platform/' + name, artifact),
            payload('/payload/platform/' + Path(fixture).name, general),
            payload('/payload/platform/' + Path(held).name, checked(args.distribution / held, members[held]))]


def selected_inputs(args, bundle, evidence, *, allow_extract=False):
    producer = evidence.json(checked(args.supplier))
    require(producer['status'] == 'pass' and producer['host']['os'] == 'Linux' and
            producer['sdk_recipe']['working_tree_dirty'] is False, 'A successful frozen Ubuntu supply is required')
    members = {row['file']: row for row in producer['package']['members']}
    oracle, lock = oracle_inputs(args, evidence, allow_extract=allow_extract)
    source = product_root(args)
    fixtures = source / FIXTURES.relative_to(ROOT)
    runtime = verified_python_runtime(evidence, args.python_report, args.ubuntu_keyring, product_source=source)
    observer = 'm3-guest-node-terminal-host.py' if args.side == 'sdk' else 'm3-guest-node-platform.py'
    files = [payload(DRIVER, checked(fixtures / 'sdk/m3-guest-node-platform.sh')),
             payload(RUNTIME, runtime),
             payload(APPS, checked(bundle)),
             payload('/payload/test-tools/m3-guest-node-platform.py', checked(fixtures / 'sdk' / observer))]
    if args.side == 'sdk':
        files.append(payload(LOADER, checked(args.distribution / 'ape-aarch64.elf', producer['portable_helpers']['loader'])))
        files.extend(terminal_host_inputs(args, producer, members, evidence))
    elif args.side != 'oracle':
        files.extend((payload(LOADER, checked(args.distribution / 'ape-aarch64.elf', producer['portable_helpers']['loader'])),
                      payload(CLI, checked(args.distribution / 'qaplet.com', members['qaplet.com'])),
                      payload('/payload/compat/matrix.json', checked(args.distribution / MATRIX, members[MATRIX]))))
    files.extend(row for row in oracle if row['guest_path'] == '/payload/oracle-libs/libm.so.6' or
                 (args.side in ('oracle', 'both') and row['guest_path'].startswith(('/payload/oracle-node', '/payload/oracle-libs/'))))
    files.extend(payload('/payload/test-tools/' + name, checked(source / 'scripts' / name))
                 for name in observer_scripts(source, args.side))
    files.extend(payload('/payload/platform/' + name, checked(fixtures / 'node-oracle' / name)) for name in sorted(set(TTY.values())))
    files.extend(payload('/payload/platform/' + name + '.mjs', checked(fixtures / 'node-fs' / (name + '.mjs'))) for name in PERMISSIONS)
    return files, commands(lock['flags'], args.side, getattr(args, 'development_profile', None)), producer, lock


def platform_selection(args, producer):
    selection = {'supplier': checked(args.supplier), 'python_report': checked(args.python_report),
                 'npm_report': checked(args.npm_report), 'source': producer['sdk_recipe']['git_commit']}
    if getattr(args, 'development_profile', None):
        from ci_profiles import VERSION
        selection.update(policy_version=VERSION, scope='development', validation_profile=args.development_profile)
    if getattr(args, 'hosted_lineage', None):
        selection.update(hosted_lineage=checked(args.hosted_lineage), tty_host=checked(args.tty_host),
                         recipe=producer['sdk_recipe']['sha256'])
    return selection


def export(args, bundle, evidence):
    inputs = args.output.parent / 'inputs'
    require_distinct_export_output(args.output, bundle, 'app bundle')
    require_distinct_export_output(args.output, inputs, 'inputs')
    require(not args.output.resolve().is_relative_to(inputs.resolve()), 'Manifest output collides with the reserved inputs path')
    require(all(not path.exists() and not path.is_symlink() for path in (bundle, inputs)),
            'Choose fresh POSIX guest input and app bundle paths')
    sources, _ = app_sources(args, evidence)
    inputs.mkdir(parents=True)
    with tarfile.open(bundle, 'x:gz') as archive:
        for name, path in sorted(sources.items()):
            archive.add(path, arcname=name, recursive=False)
    files, catalog, producer, _ = selected_inputs(args, bundle, evidence, allow_extract=True)
    for row in files:
        original = Path(row['path'])
        if original.is_relative_to(ROOT):
            retained = inputs / row['guest_path'].removeprefix('/payload/')
            retained.parent.mkdir(parents=True, exist_ok=True)
            with original.open('rb') as source, retained.open('xb') as destination:
                shutil.copyfileobj(source, destination)
            row.update(checked(retained, row))
    write_json(args.output, {'schema_version': 1, 'page_size': 65536, 'files': files, 'commands': catalog,
                             **platform_selection(args, producer)})


def verified_pair(domain, name, product, oracle, guest):
    left, right = product['observation'], oracle['observation']
    for side, item in (('product', product), ('oracle', oracle)):
        require((item['domain'], item['case'], item['side']) == (domain, name, side), 'Guest observer identity differs')
    if domain in ('tty', 'clack'):
        for item in (left, right):
            terminal = base64.b64decode(item['raw']['terminal.log'], validate=True)
            recorded = item['transcript']
            require(item['status'] == 'pass' and item['checks'] and all(item['checks'].values()) and
                    item['host']['execution_arch'] == guest['architecture'] and item['host']['page_size'] == guest['page_size'] and
                    bool(terminal) and (len(terminal), hashlib.sha256(terminal).hexdigest()) == (recorded['size_bytes'], recorded['sha256']),
                    'Actual native terminal observation incomplete')
        if domain == 'clack':
            require(left['raw']['config.json'] == right['raw']['config.json'] and left['checks'].keys() == right['checks'].keys(),
                    'Same-fixture Clack config or public outcome differs')
            if name == 'long-wait':
                require(all(any(row['operation'] == 'await input' and row['seconds'] >= 31 for row in item['actions'])
                            for item in (left, right)), 'Clack input wait below real 31-second floor')
    elif domain == 'commander':
        for item in (left, right):
            require(item['checks'] and all(item['checks'].values()) and item['command']['supervisor_reason'] is None,
                    'Original Commander failed its public contract')
        require(left['destination_bytes'] == right['destination_bytes'] and left['error_fields'] == right['error_fields'] and
                (name == 'original-imports' or left['stdout'] == right['stdout']), 'Same-fixture Commander output or error differs')
        if name == 'denied-destination':
            require(left['uid'] == right['uid'] == 65534 and left['permission_rejected_by_host'] == right['permission_rejected_by_host'] == 13,
                    'Commander permission refusal must come from an unprivileged native process')
    else:
        require(left['uid'] == right['uid'] == 65534 and left['exit_code'] == right['exit_code'] == 0 and left['raw'] == right['raw'],
                'Native path permissions or file effects differ')


def verify_app_bundle(bundle, sources):
    with tarfile.open(bundle, 'r:gz') as archive:
        members = archive.getmembers()
        require(len(members) == len(sources) and {entry.name for entry in members} == set(sources), 'Guest app bundle inventory differs')
        for member in members:
            require(member.isfile() and archive.extractfile(member).read() == sources[member.name].read_bytes(),
                    'Guest app bundle changed original bytes: ' + member.name)


def replay(args, bundle, evidence, report, *, bind_transport=None):
    sources, npm = app_sources(args, evidence)
    verify_app_bundle(bundle, sources)
    files, catalog, producer, lock = selected_inputs(args, bundle, evidence)
    selections = platform_selection(args, producer)
    if bind_transport:
        files = bind_transport(args.manifest, files, selections)
    guest, cases = replay_transport(evidence, report, args.guest_report, args.manifest, files, catalog,
                                    selections=selections, product_source=product_root(args))
    if args.side == 'sdk':
        observed = {}
        for name in ('general', 'readline'):
            case = cases['m3-sdk-terminal-' + name]
            body = evidence.json(case['stdout_log'])['observation']
            modes = base64.b64decode(body['raw']['tty-sdk-modes.ndjson'], validate=True).splitlines()
            routes = READLINE_ROUTES if name == 'readline' else {'natural', 'exception', 'exit', 'stop', 'failed', 'close', 'stream-close', 'limits'}
            require(body['status'] == 'pass' and all(body['checks'].values()) and
                    restoration_proven([json.loads(line) for line in modes], routes), 'External Host terminal restoration failed')
            if name == 'general':
                handles = json.loads(base64.b64decode(body['raw']['tty-sdk-native-handle-limit.json'], validate=True))
                require(native_handle_limit_proven(handles, windows=False), 'External Host quota rollback/recovery missing')
            observed[name] = case['stdout_log']
        report.update(status='pass', evidence_verified=True, product_guest=guest, source=producer['sdk_recipe']['git_commit'],
                      recipe=producer['sdk_recipe']['sha256'], cases=observed, tty_host=checked(args.tty_host),
                      guest_report=evidence.reference(args.guest_report))
        if 'hosted_lineage' in selections:
            report['hosted_supply'] = selections
        return
    oracle_guest = guest
    if args.side == 'product':
        require(args.oracle_manifest and args.oracle_guest_report, 'A separately completed Oracle POSIX capture is required')
        other = argparse.Namespace(**{**vars(args), 'side': 'oracle'})
        oracle_bundle = args.oracle_manifest.parent / 'apps.tar.gz'
        verify_app_bundle(oracle_bundle, sources)
        oracle_files, oracle_catalog, _, _ = selected_inputs(other, oracle_bundle, evidence)
        if bind_transport:
            oracle_files = bind_transport(args.oracle_manifest, oracle_files, selections)
        oracle_guest, other_cases = replay_transport(evidence, report, args.oracle_guest_report, args.oracle_manifest,
                                                    oracle_files, oracle_catalog, selections=selections,
                                                    product_source=product_root(args))
        cases.update(other_cases)
    observations = {}
    for domain, names in scenarios(getattr(args, 'development_profile', None)):
        for name in names:
            if domain == 'tty' and name in TTY_PRODUCT_ONLY:
                product = cases[f'm3-{domain}-{name}-product']
                result = evidence.json(product['stdout_log'])['observation']
                require(result['status'] == 'pass' and all(result['checks'].values()), 'Borrowed terminal output retired early')
                observations[domain + '-' + name] = {'product': product['stdout_log'],
                    'oracle_scope': 'Qaplet ownership contract. Fixed Node retains the input isRaw property on directional close.'}
                continue
            records = {side: cases[f'm3-{domain}-{name}-{side}'] for side in ('product', 'oracle')}
            results = {side: evidence.json(record['stdout_log']) for side, record in records.items()}
            verified_pair(domain, name, results['product'], results['oracle'], guest)
            observations[domain + '-' + name] = {side: record['stdout_log'] for side, record in records.items()}
    report.update(status='pass', evidence_verified=True, product_guest=guest, oracle_guest=oracle_guest, oracle_flags=lock['flags'],
                  source=producer['sdk_recipe']['git_commit'], recipe=producer['sdk_recipe']['sha256'],
                  windows_console_backend='not_applicable',
                  npm_receipt=checked(args.npm_report), npm_graph=npm['graph'], cases=observations,
                  python_harness=checked(args.python_report), guest_report=evidence.reference(args.guest_report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('export', 'verify'))
    parser.add_argument('--side', choices=('both', 'product', 'oracle', 'sdk'), default='both')
    parser.add_argument('--development-profile', choices=('full',))
    for name in ('output', 'supplier', 'distribution', 'npm-report', 'npm-cache', 'python-report', 'oracle-cache',
                 'oracle-libraries', 'oracle-acquisition'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--guest-report', type=Path)
    parser.add_argument('--oracle-manifest', type=Path)
    parser.add_argument('--oracle-guest-report', type=Path)
    parser.add_argument('--tty-host', type=Path)
    parser.add_argument('--hosted-lineage', type=Path, help='Original Ubuntu supply lineage.json for a hosted TTY build')
    parser.add_argument('--paths', type=Path)
    parser.add_argument('--ubuntu-keyring', type=Path, default=UBUNTU_KEYRING)
    args = parser.parse_args()
    if args.development_profile and args.operation != 'export':
        parser.error('Development platform samples require the dedicated development reader')
    if args.hosted_lineage and args.side != 'sdk':
        parser.error('--hosted-lineage requires --side sdk')
    if args.operation == 'verify' and not (args.manifest and args.guest_report):
        parser.error('verify requires --manifest and --guest-report')
    if args.operation == 'verify' and args.side == 'oracle':
        parser.error('select the product guest for paired verification')
    if args.side == 'sdk' and not args.tty_host:
        parser.error('SDK terminal validation requires the audited --tty-host receipt')
    guard_evidence_outputs([args.output], [args.supplier, args.npm_report, args.python_report, args.oracle_libraries,
                                          args.oracle_acquisition, args.manifest, args.guest_report, args.oracle_manifest,
                                          args.oracle_guest_report, args.tty_host, args.paths],
                           [args.distribution, *hosted_supply_roots(args)], files=[args.ubuntu_keyring])
    require(not args.output.exists(), 'Choose a new POSIX guest output')
    bundle = (args.output if args.operation == 'export' else args.manifest).parent / 'apps.tar.gz'
    evidence = replay_evidence(args.paths)
    if args.operation == 'export':
        export(args, bundle, evidence)
        return 0
    report = {'schema_version': 1, 'report_kind': 'm3-actual64k-node-posix', 'report_id': str(uuid.uuid4()),
              'started_at': now(), 'status': 'fail', 'evidence_verified': False, 'release_ready': False}
    try:
        replay(args, bundle, evidence, report)
    except (BuildError, KeyError, OSError, TypeError, ValueError, tarfile.TarError, subprocess.SubprocessError) as error:
        report.update(reason=str(error))
    report.update(finished_at=now(), evidence_index=list(evidence.index.values()))
    write_evidence_report(args.output, report)
    print(json.dumps({key: report[key] for key in ('status', 'evidence_verified')}))
    return report['status'] != 'pass'


if __name__ == '__main__':
    raise SystemExit(main())
