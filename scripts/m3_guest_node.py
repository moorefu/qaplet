#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Export and replay M3 Node evidence for the locked full-system ARM64 guest."""

import argparse
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import shlex
import tarfile
import tempfile
import uuid

from arm64_guest import LONG_LIFECYCLE_TIMEOUT
from build_ape import BuildError, identity
from core_gate import Evidence, interval, require, same, verify_guest_transport
from foundation import ROOT, now
from m3_guest_hosted_supply import hosted_supply_roots, product_root, verify_hosted_build
from node_oracle import LOCK as ORACLE_LOCK, oracle_binary
from sdk import check_package
from sdk_node_example import ENTRY, MATRIX, MARKER, DATA, EVENT
from workflow_support import guard_evidence_outputs, write_evidence_report, write_json


LOADER = '/payload/ape-aarch64.elf'
CAPTURE = '/payload/m3-guest-node.sh'
CLI_CAPTURE = '/payload/m3-guest-node-cli.sh'
CLI = '/payload/sdk-dist/qaplet.com'
EXAMPLE = '/payload/sdk-dist/qaplet-node-example.com'
EXAMPLE_ENTRY = '/payload/sdk-dist/' + ENTRY
ENDURANCE = '/payload/endurance/qaplet-node-endurance.com'
ENDURANCE_ENTRY = '/payload/endurance/node-endurance.mjs'
SEED = b'node soak\0bytes\n'
COUNTS = {'lifecycle': 1000, 'mixed': 100}
LIFECYCLE_LANES = tuple(f'lifecycle-{index:02}' for index in range(1, 11))
EXAMPLE_MODES = ('stdout', 'stderr', 'stop', 'abi', 'unset', 'unsafe')
FIXTURES = ROOT / 'tests/fixtures'
APPROVED_ASSERTIONS = {
    'node-format/identity.mjs': 'module URL identity and metadata',
    'node-format/runtime-once.cjs': 'CommonJS exception and side-effect identity',
    'node-package/conditions.mjs': 'real package condition, exports, imports and self resolution',
    'node-interop/sync.cjs': 'require of synchronous ESM identity and module ordering',
    'node-interop/tla.cjs': 'require of asynchronous ESM error',
    'node-buffer/construction.mjs': 'Buffer backing, aliasing, copy and builtin identity',
    'node-abort/event-contract.mjs': 'EventTarget listener ordering, identity and removals',
    'node-fs/basic.mjs': 'real file byte effects and descriptor cursor',
    'node-fs/options.mjs': 'file URL, paths, options and stable native error fields',
    'node-path-url/path-lexical.mjs': 'path lexical results and native dialects',
    'node-checkpoints/root-order.cjs': 'CJS checkpoint ordering',
    'node-checkpoints/root-order.mjs': 'ESM checkpoint ordering',
    'node-timers/identity.cjs': 'timer identity and handle contract',
    'node-timers/unref-exit.cjs': 'unref leaves no app keepalive',
}
# The fixtures fail if execution reaches a forbidden continuation. Exit codes
# are the literals accepted by the shared public Node and strong exit suites.
APPLICATION_EXITS = {'node-exit/async.cjs': 32, 'node-exit/await.mjs': 35, 'node-exit/tick.cjs': 55}
SIDE_EFFECTS = {
    'node-readable/readable.cjs': ('result', ['result']),
    'node-oracle/stream-composition-success.cjs': ('result.json', []),
    'node-readline/redirected.cjs': ('result.json', []),
    'node-writable/lifecycle.cjs': ('result.json', ['async-destroy', 'result.json']),
}
ORACLE_TARGET = 'linux-arm64'
ORACLE_LIBRARY_LOCK = ROOT / 'guests/arm64-m3-oracle-libraries.lock.json'


def checked(path, expected=None):
    actual = identity(path.resolve(strict=True))
    require(expected is None or same(actual, expected), f'Original bytes changed: {path}')
    return actual


def payload(destination, original):
    return {'guest_path': destination, **original}


def replay_evidence(paths):
    return Evidence(json.loads(paths.read_bytes()) if paths else {}, paths.resolve().parent if paths else ROOT)


def command(case, argv, exit_code=0, timeout=30):
    return {'case_id': case, 'argv': argv, 'expected_exit_code': exit_code,
            'expected_stderr': '', 'timeout_seconds': timeout}


def endurance_catalog(lane, development_profile=None):
    if development_profile is not None:
        from ci_profiles import workloads
        require(development_profile == 'full' and lane in ('single-lifecycle', 'mixed'),
                'Development guests require one planned workload per launch')
        lifecycle, mixed = workloads(development_profile)
        mode, count = ('lifecycle', lifecycle) if lane == 'single-lifecycle' else ('mixed', mixed)
        return [(f'{mode}-{count}', mode, count)]
    if lane == 'single-lifecycle':
        return [('lifecycle-1000', 'lifecycle', 1000)]
    if lane in LIFECYCLE_LANES:
        return [(lane + '-' + str(batch), 'lifecycle', 50) for batch in (1, 2)]
    if lane == 'mixed':
        return [('mixed-100', 'mixed', 100)]
    return [(mode, mode, count) for mode, count in COUNTS.items()]


def endurance_commands(lane, development_profile=None):
    timeout = LONG_LIFECYCLE_TIMEOUT if lane == 'single-lifecycle' and not development_profile else 300
    return [command('m3-' + case, [CAPTURE, 'endurance', LOADER, ENDURANCE,
                    'path=' + ENDURANCE_ENTRY, 'path=' + ENDURANCE, LOADER, mode, str(count), '0'], timeout=timeout)
            for case, mode, count in endurance_catalog(lane, development_profile)]


def endurance_selection(args, producer):
    selection = supplier_selection(args, producer, endurance=args.endurance)
    if getattr(args, 'development_profile', None):
        from ci_profiles import VERSION
        selection.update(policy_version=VERSION, scope='development', validation_profile=args.development_profile)
    return selection


def endurance_inputs(args, seed):
    from sdk_node_endurance import SOURCE, verify_endurance_source

    producer = json.loads(args.supplier.read_bytes())
    host = json.loads(args.endurance.read_bytes())
    recipe = producer['sdk_recipe']
    require(producer['status'] == 'pass' and producer['host']['os'] == 'Linux' and
            recipe['working_tree_dirty'] is False, 'A successful frozen Ubuntu supply is required')
    require(host['status'] == 'pass' and host['host']['os'] == 'Linux' and
            host['external_directory_removed'] is True and host['host_artifact']['audit']['status'] == 'pass',
            'An audited package-external Ubuntu endurance Host is required')
    require(host['source'] == recipe['git_commit'] and host['recipe'] == recipe['sha256'] and
            same(host['archive'], producer['package']) and same(host['supplier'], checked(args.supplier)),
            'External endurance Host and selected supplier differ')
    verify_endurance_source(host, product_source=getattr(args, 'product_source', None))
    checked(args.endurance.parent / SOURCE.name, host['host_source'])
    require(seed.read_bytes() == SEED, 'Unexpected mixed binary input')
    capture = product_root(args) / 'tests/fixtures/sdk/m3-guest-node.sh'
    files = [payload(CAPTURE, checked(capture)),
             payload(LOADER, checked(args.distribution / 'ape-aarch64.elf', producer['portable_helpers']['loader'])),
             payload(ENDURANCE, checked(args.endurance.parent / 'qaplet-node-endurance.com', host['host_artifact'])),
             payload(ENDURANCE_ENTRY, checked(args.endurance.parent / 'node-endurance.mjs', host['fixture'])),
             payload('/payload/endurance/input.bin', checked(seed))]
    return files, producer


def public_cli_cases(oracle_flags=None):
    cases = []
    for fixture in sorted(set(APPROVED_ASSERTIONS) | set(APPLICATION_EXITS) | set(SIDE_EFFECTS)):
        artifact, arguments = SIDE_EFFECTS.get(fixture, (None, []))
        wrapper = ['exec']
        if fixture == 'node-readline/redirected.cjs':
            wrapper = ['readline']
        elif artifact:
            wrapper = ['sidecar', artifact]
        executable = ['/payload/oracle-node', *oracle_flags] if oracle_flags else [LOADER, CLI, 'run', '--compat=node']
        case_id = ('m3-oracle-' if oracle_flags else 'm3-cli-') + fixture.replace('/', '-')
        argv = [CLI_CAPTURE, *(['oracle'] if oracle_flags else []), *wrapper, *executable, '/payload/fixtures/' + fixture,
                *(['--'] if arguments and not oracle_flags else []), *arguments]
        case = command(case_id, argv, APPLICATION_EXITS.get(fixture, 0))
        if not artifact:
            case['expected_stdout'] = ''
        cases.append((fixture, case))
    return cases


def contract_commands():
    capabilities = command('m3-cli-capabilities', [CLI_CAPTURE, 'exec', LOADER, CLI, 'capabilities', '--json'])
    examples = [command('m3-example-' + mode, [CLI_CAPTURE, 'unsafe', LOADER, EXAMPLE, EXAMPLE_ENTRY, mode]
                        if mode == 'unsafe' else [CAPTURE, 'example', LOADER, EXAMPLE, EXAMPLE_ENTRY, mode])
                for mode in EXAMPLE_MODES]
    return [capabilities, *examples, *(case for _, case in public_cli_cases())]


def legacy_example_inputs(args):
    producer = json.loads(args.supplier.read_bytes())
    example = json.loads(args.example_report.read_bytes())
    require(producer['status'] == 'pass' and producer['host']['os'] == 'Linux' and
            producer['sdk_recipe']['working_tree_dirty'] is False, 'A successful frozen Ubuntu supply is required')
    require(example['status'] == 'pass' and example['host']['os'] == 'Linux' and
            example['scope'] == 'node-example-consume' and example['external_consumer']['directory_removed'] is True and
            same(example['producer_report'], checked(args.supplier)) and example['package'] == producer['package'],
            'An exact Ubuntu package-external Node example is required')
    host, = [row for row in example['artifacts'] if row['name'] == 'qaplet-node-example']
    require(host['audit']['status'] == 'pass', 'An audited package-external example is required')
    check_package(producer, args.distribution)
    members = {member['file']: member for member in producer['package']['members']}
    return producer, checked(args.example_host, host), checked(args.distribution / ENTRY, members[ENTRY])


def contract_inputs(args):
    if getattr(args, 'hosted_lineage', None):
        import m3_relocated

        producer, hosts, fixtures = verify_hosted_build(args, args.example_report, m3_relocated.verify_build)
        host_path = hosts[m3_relocated.HOST]
        require(host_path == args.example_host.resolve(strict=True),
                'Select the audited example Host from the same hosted build')
        host, entry = checked(host_path), checked(fixtures[ENTRY])
    else:
        producer, host, entry = legacy_example_inputs(args)
    members = {member['file']: member for member in producer['package']['members']}
    source = product_root(args)
    fixtures = source / FIXTURES.relative_to(ROOT)
    files = [payload(CAPTURE, checked(fixtures / 'sdk/m3-guest-node.sh')),
             payload(CLI_CAPTURE, checked(fixtures / 'sdk/m3-guest-node-cli.sh')),
             payload(LOADER, checked(args.distribution / 'ape-aarch64.elf', producer['portable_helpers']['loader'])),
             payload(CLI, checked(args.distribution / 'qaplet.com', members['qaplet.com'])),
             payload(EXAMPLE, host),
             payload(EXAMPLE_ENTRY, entry)]
    files.extend(fixture_inputs(source))
    return files, producer


def fixture_inputs(product_source=ROOT):
    root = product_source / FIXTURES.relative_to(ROOT)
    fixtures = set()
    for case, _ in public_cli_cases():
        name = Path(case)
        if name.parts[0] in ('node-format', 'node-interop', 'node-package'):
            fixtures.update(item.relative_to(root).as_posix() for item in (root / name.parent).rglob('*') if item.is_file())
        else:
            fixtures.add(case)
    return [payload('/payload/fixtures/' + name, checked(root / name)) for name in sorted(fixtures)]


def supplier_selection(args, producer, **inputs):
    return {'supplier': checked(args.supplier), **{name: checked(path) for name, path in inputs.items()},
            'source': producer['sdk_recipe']['git_commit'], 'recipe': producer['sdk_recipe']['sha256']}


def oracle_selection(args):
    return {'oracle_lock': checked(product_root(args) / ORACLE_LOCK.relative_to(ROOT)),
            'oracle_acquisition': checked(args.oracle_acquisition),
            'oracle_libraries': checked(args.oracle_libraries)}


def contract_selection(args, producer):
    selected = supplier_selection(args, producer, example_report=args.example_report)
    if getattr(args, 'hosted_lineage', None):
        selected.update(hosted_lineage=checked(args.hosted_lineage), example_host=checked(args.example_host))
    return selected


def export_contracts(args):
    guard_evidence_outputs([args.output], [args.supplier, args.example_report, args.example_host],
                           [args.distribution, *hosted_supply_roots(args)])
    require(not args.output.exists(), 'Choose a fresh guest manifest path')
    files, producer = contract_inputs(args)
    write_json(args.output, {'schema_version': 1, 'page_size': 65536, 'files': files, 'commands': contract_commands(),
                             **contract_selection(args, producer)})


def cached_oracle_binary(cache, target):
    archive = cache / target['archive']
    original = checked(archive)
    require(original['sha256'] == target['sha256'], 'Selected Oracle archive differs from the lock')
    binary = cache / 'executables' / ORACLE_TARGET / Path(target['binary']).name
    executable = checked(binary)
    member_name = f"{archive.name.removesuffix('.tar.xz')}/{target['binary']}"
    with tarfile.open(archive, 'r:xz') as package:
        member = package.getmember(member_name)
        require(member.isfile() and member.size == executable['size_bytes'], 'Wrong locked Oracle archive member')
        digest = hashlib.sha256()
        with package.extractfile(member) as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(block)
    require(digest.hexdigest() == executable['sha256'], 'Cached Oracle executable differs from the locked archive')
    return binary, original, executable


def oracle_library_name(member):
    return PurePosixPath(member['path'].replace('\\', '/')).name


def verify_oracle_library_inventory(libraries, lock):
    require(lock['schema_version'] == 1 and libraries['status'] == 'pass' and libraries['snapshot'] == lock['snapshot'],
            'Fixed ARM64 Oracle library snapshot required')
    packages = libraries['packages']
    require(packages.keys() == lock['packages'].keys(), 'ARM64 Oracle library package inventory differs')
    for name, expected in lock['packages'].items():
        observed = packages[name]
        require(observed['version'] == expected['version'] and observed['archive_path'] == expected['archive_path'] and
                same(observed['expected'], expected['archive']) and same(observed['archive'], expected['archive']),
                'ARM64 Oracle library package differs from the pinned signed index: ' + name)
    members = {oracle_library_name(row): {key: value for key, value in row.items() if key != 'path'}
               for row in libraries['members']}
    require(len(members) == len(libraries['members']) and members == lock['members'],
            'ARM64 Oracle library member inventory differs')


def oracle_inputs(args, evidence, *, allow_extract=False):
    source = product_root(args)
    oracle_ref = checked(source / ORACLE_LOCK.relative_to(ROOT))
    lock = evidence.json(oracle_ref)
    acquired = evidence.json(checked(args.oracle_acquisition))
    libraries = evidence.json(checked(args.oracle_libraries))
    target = acquired['targets'][ORACLE_TARGET]
    require(acquired['status'] == 'pass' and acquired['version'] == lock['version'] and
            same(acquired['lock'], oracle_ref) and acquired['signature']['verification'] == 'verified' and
            set(acquired['signature']['signing_fingerprints']) <= set(lock['signature_primary_fingerprints']) and
            acquired['signature']['signing_fingerprints'] and target['status'] == 'verified',
            'Fixed signed original ARM64 Node acquisition required')
    library_lock = evidence.json(checked(source / ORACLE_LIBRARY_LOCK.relative_to(ROOT)))
    verify_oracle_library_inventory(libraries, library_lock)
    if allow_extract:
        oracle, archive, executable = oracle_binary(args.oracle_cache, ORACLE_TARGET, lock)
    else:
        oracle, archive, executable = cached_oracle_binary(args.oracle_cache, lock['targets'][ORACLE_TARGET])
    require(same(archive, target), 'Selected Oracle archive differs from signed acquisition')
    guest_lock = json.loads((source / 'guests/arm64.lock.json').read_bytes())
    signature = libraries['signature_stdout']
    require(libraries['snapshot'] == guest_lock['snapshot_id'] and
            hashlib.sha256(signature.encode()).hexdigest() == library_lock['signature_status_sha256'] and
            '[GNUPG:] VALIDSIG ' + guest_lock['signer_fingerprint'] + ' ' in signature and
            all(same(libraries['metadata'][name], guest_lock['metadata'][key]) for name, key in (
                ('release', 'noble-updates-InRelease'), ('index', 'noble-updates-main-arm64-Packages.xz'))),
            'Oracle libraries must use the same signed Ubuntu snapshot as the guest')
    for original in (archive, acquired['checksums'], acquired['signature']['original'], *libraries['metadata'].values()):
        evidence.read(original)
    for package in libraries['packages'].values():
        evidence.read(package['archive'])
    files = [payload(CLI_CAPTURE, checked(source / FIXTURES.relative_to(ROOT) / 'sdk/m3-guest-node-cli.sh')),
             payload('/payload/oracle-node', checked(oracle, executable)), *fixture_inputs(source)]
    for member in libraries['members']:
        evidence.read(member)
        retained = {'path': str(evidence.resolve(member['path'])), 'sha256': member['sha256'],
                    'size_bytes': member['size_bytes']}
        files.append(payload('/payload/oracle-libs/' + oracle_library_name(member), retained))
    return files, lock


def oracle_commands(lock):
    expression = 'JSON.stringify({version:process.version,platform:process.platform,arch:process.arch,moduleSync:process.features.require_module})'
    profile = command('m3-oracle-identity', [CLI_CAPTURE, 'oracle', 'exec', '/payload/oracle-node', *lock['flags'], '-p', expression])
    return [profile, *(case for _, case in public_cli_cases(lock['flags']))]


def export_oracle(args):
    guard_evidence_outputs([args.output], [args.oracle_acquisition, args.oracle_libraries, args.paths], [args.oracle_cache])
    require(not args.output.exists(), 'Choose a fresh Oracle guest manifest path')
    files, lock = oracle_inputs(args, replay_evidence(args.paths), allow_extract=True)
    write_json(args.output, {'schema_version': 1, 'page_size': 65536, 'files': files, 'commands': oracle_commands(lock),
                             **oracle_selection(args)})


def require_distinct_export_output(output, sidecar, label):
    output, sidecar = output.resolve(), sidecar.resolve()
    require(output != sidecar and (output.parent != sidecar.parent or output.name.casefold() != sidecar.name.casefold()),
            f'Manifest output collides with the reserved {label} path')


def export_endurance(args):
    seed = args.output.parent / 'input.bin'
    require_distinct_export_output(args.output, seed, 'binary seed')
    guard_evidence_outputs([args.output, seed], [args.supplier, args.endurance], [args.distribution])
    require(not args.output.exists() and not seed.exists(), 'Choose a fresh workload evidence directory')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with seed.open('xb') as stream:
        stream.write(SEED)
    files, producer = endurance_inputs(args, seed)
    commands = endurance_commands(args.lane, getattr(args, 'development_profile', None))
    write_json(args.output, {'schema_version': 1, 'page_size': 65536, 'files': files, 'commands': commands,
                             **endurance_selection(args, producer)})


def capture(raw, expected):
    lines = raw.splitlines()
    require(lines[:1] == [b'M3G 1'] and raw.endswith(b'\n'), 'Missing complete guest product capture')
    result = {}
    for line in lines[1:]:
        name, separator, value = line.partition(b' ')
        key = name.decode('ascii')
        require(separator and key in expected and key not in result, 'Unexpected or duplicate captured guest file')
        result[key] = base64.b64decode(value, validate=True)
    require(set(result) == set(expected), 'Missing guest product capture sidecar')
    return result


def examples(mode, raw, matrix):
    active = mode in ('stdout', 'stderr', 'stop')
    sidecars = ['capture.stdout', 'capture.stderr', 'host.jsonl', 'instance-closed.json']
    if active:
        sidecars.append('instance-open.json')
    records = capture(raw, sidecars)
    trace = [json.loads(line) for line in records['host.jsonl'].splitlines()]
    prefix = [] if active else ['refused']
    if mode == 'unsafe':
        prefix.append('rollback-input-survived')
    order = [*prefix, 'create']
    if active:
        order.extend(('open', 'entry', 'event-accepted'))
        order.extend(('event-delivered', 'application', 'execution-result') if mode != 'stop' else ('application',))
    order.extend(('close', 'quiesce', 'retired', 'destroy', 'host-survived'))
    require([row['stage'] for row in trace] == order, f'Public Host lifecycle order differs: {mode}')
    rows = {row['stage']: row for row in trace}
    require(all(rows[key]['code'] == 0 for key in ('create', 'close', 'quiesce', 'destroy')) and
            rows['quiesce']['reason'] == 6, 'Public Host close/quiesce/destroy did not complete')
    retirement = ('operations', 'operation_data_bytes', 'io_endpoints', 'helpers', 'stream_objects', 'stream_bytes')
    require(all(rows['retired'][name] == 0 for name in retirement), 'Host retains managed/native resources')
    closed = json.loads(records['instance-closed.json'])
    require((closed['matrix_sha256'], closed['lifecycle'], closed['native_state'], closed['native_handles']) ==
            (matrix, 4, 2, 0) and not any(row['attached'] or row['physical_operation'] or row['helper_retained']
                                          for row in closed['stdio']), 'Closed Host retained native routes')
    if active:
        attached = [False, False, True] if mode == 'stderr' else [True, True, False]
        opened = json.loads(records['instance-open.json'])
        require(opened['matrix_sha256'] == matrix and opened['mode'] == 'node' and opened['lifecycle'] == 0 and
                [row['attached'] for row in opened['stdio']] == attached and
                all(row['kind'] == 2 and row['route_supported'] for row in opened['stdio'] if row['attached']),
                'Public Host did not attach the requested regular file routes')
        require(rows['entry']['code'] == 0 and rows['entry']['phase'] == 2 and
                rows['event-accepted']['next_code'] == rows['event-accepted']['diagnostic_code'] == 21,
                'Public entry or bounded event admission differs')
        app = rows['application']
        fields = ('drive_code', 'reason', 'exit_code', 'root_settled', 'lifecycle', 'first_cause', 'cleanup_reason')
        expected = (23, 3, 0, 0, 2, 23, 0) if mode == 'stop' else (0, 6, 17, 1, 0, 0, 0)
        require(tuple(app[key] for key in fields) == expected, 'Host application result or first cause differs')
        if mode != 'stop':
            require(rows['event-delivered']['bytes'] == list(EVENT) and rows['execution-result']['code'] == 0,
                    'Copied Native-to-JS event or execution result differs')
    else:
        refused = rows['refused']
        code = {'abi': 2, 'unset': 1, 'unsafe': 6}[mode]
        require(refused['code'] == refused['primary'] == code and refused['runtime_returned'] == 0 and
                refused['rollback'] == 1 and refused['native_state'] == 2 and refused['cleanup_reason'] == 0 and
                bool(refused['domain']) == bool(refused['native_error']), 'Factory refusal or rollback differs')
    expected = {'stdout': (b'JS:' + DATA + EVENT + MARKER, MARKER),
                'stderr': (MARKER, b'JS:' + EVENT + MARKER), 'unsafe': (b'', b'')}.get(mode, (MARKER, MARKER))
    require((records['capture.stdout'], records['capture.stderr']) == expected, 'External Host route bytes differ')
    return trace


def replay_transport(evidence, report, path, manifest, files, commands, *, selections, failed_exits=None,
                     long_lifecycle=False, product_source=ROOT):
    reference = evidence.reference(path)
    if failed_exits:
        guest = evidence.json(reference)
        require(guest['schema_version'] == 1 and guest['report_kind'] == 'arm64-guest' and guest['status'] == 'fail',
                'Selected mixed rescue requires the original nonpassing combined guest report')
    else:
        guest = evidence.report(reference, 'arm64-guest')
    require(guest['guest']['page_size'] == 65536, 'Actual 64 KiB kernel pages are required')
    require(guest['qemu'].get('protocol', {}).get('version') == 2, 'Sealed guest evidence journal is required')
    require(same(guest['manifest'], evidence.reference(manifest)), 'Guest ran a different input manifest')
    selection = evidence.json(guest['manifest'])
    require(type(selection.get('schema_version')) is int and selection['schema_version'] == 1 and
            type(selection.get('page_size')) is int and selection['page_size'] == 65536 and
            set(selection) == {'schema_version', 'page_size', 'files', 'commands', *selections},
            'Original manifest schema or page size differs')
    for name, expected in selections.items():
        declared = selection[name]
        if isinstance(expected, dict):
            require(isinstance(declared, dict) and type(declared.get('size_bytes')) is int and same(declared, expected),
                    'Original manifest selection differs: ' + name)
            evidence.read(declared)
        else:
            require(declared == expected, 'Original manifest selection differs: ' + name)
    expected_files = {row['guest_path']: row for row in files}
    manifest_files = {row['guest_path']: row for row in selection['files']}
    require(selection['commands'] == commands and len(selection['files']) == len(manifest_files) and
            set(manifest_files) == set(expected_files) and
            all(same(row, expected_files[name]) for name, row in manifest_files.items()), 'Original manifest catalog differs')
    actual_files, actual_cases = verify_guest_transport(evidence, guest, report, observed_failed_exits=failed_exits,
                                                       long_lifecycle=long_lifecycle, product_source=product_source)
    require(set(actual_files) == {item['guest_path'] for item in files}, 'Guest payload inventory differs')
    for item in files:
        observed = actual_files[item['guest_path']]
        require(same(observed, item), 'Guest digest or size differs: ' + item['guest_path'])
        evidence.read(observed)
    for name in ('rootfs', 'kernel', 'compressed_kernel', 'config', 'executable'):
        evidence.read(guest['qemu'][name])
    for original in guest['inputs']:
        evidence.read(original)
    init = evidence.read(guest['qemu']['init']).decode('utf-8').splitlines()
    require(set(actual_cases) == {item['case_id'] for item in commands}, 'Missing or unknown actual guest contract')
    for expected in commands:
        case = actual_cases[expected['case_id']]
        start, end = interval(case)
        invocation = '/bin/busybox timeout -s KILL ' + str(case['timeout_seconds']) + ' ' + shlex.join(expected['argv'])
        starts = [line for line, recorded in enumerate(init) if f" CASE {case['case_id']} START " in recorded]
        require(len(starts) == 1 and init[starts[0] + 1] == invocation + ' >/tmp/stdout 2>/tmp/stderr',
                'Guest PID 1 did not bind the expected invocation: ' + case['case_id'])
        require(case['argv'] == expected['argv'] and case['cwd'] == '/' and
                case['timeout_seconds'] == expected['timeout_seconds'] and
                (end - start).total_seconds() <= case['timeout_seconds'], 'Guest command or deadline differs: ' + case['case_id'])
        if failed_exits and case['case_id'] in failed_exits:
            continue
        require(case['exit_code'] == expected['expected_exit_code'] and case['exit_code'] != 137,
                'Unexpected exit: ' + case['case_id'])
        for stream in ('stdout', 'stderr'):
            assertion = expected.get('expected_' + stream)
            if assertion is not None:
                require(evidence.read(case[stream + '_log']) == assertion.encode(), stream + ' differs: ' + case['case_id'])
    return guest['guest'], actual_cases


def verify_endurance(args, evidence, report):
    import sdk_node_endurance

    seed = args.manifest.parent / 'input.bin'
    files, producer = endurance_inputs(args, seed)
    original_mixed = args.lane == 'original-mixed'
    profile = getattr(args, 'development_profile', None)
    failed_exits = {'m3-lifecycle': 137} if original_mixed else None
    report['guest'], cases = replay_transport(evidence, report, args.guest_report, args.manifest, files,
                                               endurance_commands(args.lane, profile), failed_exits=failed_exits,
                                               selections=endurance_selection(args, producer),
                                               long_lifecycle=args.lane == 'single-lifecycle' and profile is None,
                                               product_source=product_root(args))
    report['lane'] = args.lane
    report['reader'] = checked(Path(sdk_node_endurance.__file__))
    if original_mixed:
        report['excluded_lifecycle_failure'] = cases['m3-lifecycle']
    report['workloads'] = {}
    for name, mode, count in endurance_catalog(args.lane, profile):
        if original_mixed and mode != 'mixed':
            continue
        case = cases['m3-' + name]
        streams = capture(evidence.read(case['stdout_log']), ('capture.stdout', 'capture.stderr', 'progress.ndjson', 'barriers.ndjson'))
        require(not streams['capture.stderr'], 'Endurance Host emitted an unexpected stderr diagnostic')
        with tempfile.TemporaryDirectory(prefix='qaplet-m3-guest-replay-') as temporary:
            for filename, raw in streams.items():
                (Path(temporary) / filename).write_bytes(raw)
            result = sdk_node_endurance.verify_logs(Path(temporary) / 'barriers.ndjson', Path(temporary) / 'progress.ndjson',
                                                   Path(temporary) / 'capture.stdout', mode, count, 0, 'Linux')
        start, end = interval(case)
        # The sealed PID 1 journal logs whole wall-clock seconds around the
        # launch and capture. Either endpoint can lose a fractional second.
        sdk_node_endurance.verify_outer_elapsed(result, (end - start).total_seconds() * 1000, rounding_ms=1000)
        if profile:
            require(result['warmup_count'] == 3 and result['count'] == result['final']['completed'] == count,
                    'Short guest workload did not complete the planned measured cycles')
            if mode == 'mixed':
                require(result['measured_workloads'] == dict.fromkeys(('load', 'cancel', 'error'), count // 3),
                        'Short guest mixed workload did not exercise every measured branch')
            report.update(scope='development', validation_profile=profile)
        report['workloads'][name] = result
    return producer


def verify_lifecycle_batches(args, evidence, report):
    groups = {}
    producer = None
    for lane in LIFECYCLE_LANES:
        directory = args.batch_root / lane
        manifest, guest_report = directory / 'manifest.json', directory / 'guest.json'
        inputs = argparse.Namespace(**{**vars(args), 'manifest': manifest, 'guest_report': guest_report, 'lane': lane})
        group = {'guest_report': checked(guest_report), 'manifest': checked(manifest)}
        producer = verify_endurance(inputs, evidence, group)
        groups[lane] = group
    observations = [row for group in groups.values() for row in group['workloads'].values()]
    require(len(observations) == 20 and sum(row['count'] for row in observations) == COUNTS['lifecycle'],
            'Lifecycle batches did not physically complete 1000 measured cycles')
    baselines = {tuple((key, row['resource_baseline'][key]) for key in ('source', 'handles', 'threads')) for row in observations}
    require(len(baselines) == 1, 'Lifecycle process baselines differ among guest batches')
    report.update(groups=groups, measured_lifecycles=COUNTS['lifecycle'], measured_processes=len(observations),
                  warmups_per_process=3, baseline=dict(baselines.pop()), single_process=False)
    return producer


def verify_contracts(args, evidence, report):
    files, producer = contract_inputs(args)
    selections = contract_selection(args, producer)
    report['guest'], cases = replay_transport(evidence, report, args.guest_report, args.manifest, files, contract_commands(),
                                               selections=selections, product_source=product_root(args))
    if 'hosted_lineage' in selections:
        report['hosted_supply'] = selections
    matrix_file = next(item for item in producer['package']['members'] if item['file'] == MATRIX)
    expected = {**evidence.json(checked(args.distribution / MATRIX, matrix_file)), 'matrix_sha256': matrix_file['sha256']}
    require(json.loads(evidence.read(cases['m3-cli-capabilities']['stdout_log'])) == expected,
            'Supplied CLI capability output differs from relocated SDK matrix')
    report['example'] = {mode: examples(mode, evidence.read(cases['m3-example-' + mode]['stdout_log']), matrix_file['sha256'])
                         for mode in EXAMPLE_MODES}
    fixtures = product_root(args) / FIXTURES.relative_to(ROOT)
    report['product_cli'] = {name: {**cases[contract['case_id']], 'fixture': checked(fixtures / name)}
                             for name, contract in public_cli_cases()}
    return producer


def verify_differential(args, evidence, report):
    producer = verify_contracts(argparse.Namespace(**{**vars(args), 'manifest': args.product_manifest,
                                                       'guest_report': args.product_report}), evidence, report)
    files, lock = oracle_inputs(args, evidence)
    oracle_guest, cases = replay_transport(evidence, report, args.guest_report, args.manifest, files, oracle_commands(lock),
                                           selections=oracle_selection(args), product_source=product_root(args))
    runtime = json.loads(evidence.read(cases['m3-oracle-identity']['stdout_log']))
    require(runtime == {'version': lock['version'], 'platform': 'linux', 'arch': 'arm64', 'moduleSync': True},
            'Actual Oracle runtime identity/profile differs from the fixed executable')
    report['oracle'] = {'guest': oracle_guest, 'runtime': runtime, 'flags': lock['flags'],
                        'acquisition': checked(args.oracle_acquisition), 'libraries': checked(args.oracle_libraries),
                        'report': evidence.reference(args.guest_report), 'product_report': evidence.reference(args.product_report),
                        'cases': {}}
    for fixture, contract in public_cli_cases(lock['flags']):
        oracle = cases[contract['case_id']]
        product = report['product_cli'][fixture]
        left = evidence.read(product['stdout_log'])
        right = evidence.read(oracle['stdout_log'])
        if fixture in SIDE_EFFECTS:
            left, right = json.loads(left), json.loads(right)
        require(left == right and product['exit_code'] == oracle['exit_code'], 'Same-fixture result differs: ' + fixture)
        report['oracle']['cases'][fixture] = {'status': 'match', 'oracle': oracle['stdout_log'],
                                               'product': product['stdout_log'], 'exit_code': product['exit_code']}
    return producer


def replay(args, verify):
    guard_evidence_outputs([args.output], [args.supplier, args.endurance, args.example_report, args.example_host,
                                          args.manifest, args.guest_report, args.oracle_acquisition, args.oracle_libraries,
                                          args.product_manifest, args.product_report, args.paths],
                           [args.distribution, *hosted_supply_roots(args)],
                           [path for lane in LIFECYCLE_LANES for path in (
                               args.batch_root / lane / 'manifest.json', args.batch_root / lane / 'guest.json')]
                           if args.batch_root else ())
    require(not args.output.exists(), 'Choose a fresh guest verification report path')
    evidence = replay_evidence(args.paths)
    report = {'schema_version': 1, 'report_kind': 'm3-actual64k-node', 'report_id': str(uuid.uuid4()),
              'scope': args.operation, 'started_at': now(), 'status': 'fail', 'evidence_verified': False,
              'execution_mode': 'emulated-system', 'native_arm64_slot': False, 'release_ready': False,
              'evaluator': checked(Path(__file__))}
    try:
        producer = verify(args, evidence, report)
        original_tree = PurePosixPath(producer['native_toolchain']['original_tree'])
        original_zip = str(original_tree.parent / 'archive.zip')
        provider_zip = checked(evidence.resolve(original_zip), producer['toolchain']['archive'])
        provider_zip['original_path'] = original_zip
        report.update(status='pass', evidence_verified=True,
                      source=producer['sdk_recipe']['git_commit'], recipe=producer['sdk_recipe']['sha256'],
                      supplier=checked(args.supplier), archive=checked(args.distribution / producer['package']['file'], producer['package']),
                      provider_zip=provider_zip)
        if args.guest_report:
            report['guest_report'] = checked(args.guest_report)
    except BuildError as error:
        report.update(status=error.status, reason=str(error))
    except (OSError, ValueError, KeyError, TypeError, ImportError, tarfile.TarError) as error:
        report.update(reason=str(error))
    report.update(finished_at=now(), evidence_index=list(evidence.index.values()))
    write_evidence_report(args.output, report)
    print(json.dumps({key: report[key] for key in ('status', 'scope', 'evidence_verified')}))
    return report['status'] != 'pass'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('export-endurance', 'verify-endurance', 'export-contracts', 'verify-contracts',
                                              'export-oracle', 'verify-differential', 'verify-lifecycle-batches'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--lane', choices=('unbatched', 'mixed', 'original-mixed', 'single-lifecycle', *LIFECYCLE_LANES), default='unbatched')
    parser.add_argument('--development-profile', choices=('full',))
    for name in ('supplier', 'distribution', 'endurance', 'example-report', 'example-host', 'manifest', 'guest-report',
                 'oracle-cache', 'oracle-acquisition', 'oracle-libraries', 'product-manifest', 'product-report', 'batch-root', 'paths'):
        parser.add_argument('--' + name, type=Path)
    parser.add_argument('--hosted-lineage', type=Path, help='Original Ubuntu supply lineage.json for a hosted example build')
    args = parser.parse_args()
    if args.hosted_lineage and not args.operation.endswith(('contracts', 'differential')):
        parser.error('--hosted-lineage requires a contract operation')
    if args.operation != 'export-oracle' and not (args.supplier and args.distribution):
        parser.error('Product operations require --supplier and --distribution')
    if args.operation in ('export-oracle', 'verify-differential') and not (args.oracle_cache and args.oracle_acquisition and args.oracle_libraries):
        parser.error('Oracle operations require --oracle-cache, --oracle-acquisition and --oracle-libraries')
    if args.operation == 'export-oracle':
        return export_oracle(args)
    if args.operation == 'verify-lifecycle-batches':
        if not (args.batch_root and args.endurance):
            parser.error('Batch verification requires --batch-root and --endurance')
        return replay(args, verify_lifecycle_batches)
    if args.development_profile and args.operation != 'export-endurance':
        parser.error('Development workloads require the dedicated development reader')
    if args.operation.endswith('endurance') and not args.endurance:
        parser.error('Endurance operations require --endurance')
    if args.operation.endswith(('contracts', 'differential')) and not (args.example_report and args.example_host):
        parser.error('Contract operations require --example-report and --example-host')
    if args.operation.startswith('verify') and not (args.manifest and args.guest_report):
        parser.error('Verification requires --manifest and --guest-report')
    if args.operation == 'verify-endurance':
        return replay(args, verify_endurance)
    if args.operation == 'verify-contracts':
        return replay(args, verify_contracts)
    if args.operation == 'verify-differential':
        if not (args.product_manifest and args.product_report):
            parser.error('Differential verification requires --product-manifest and --product-report')
        return replay(args, verify_differential)
    if args.operation == 'export-endurance':
        return export_endurance(args)
    return export_contracts(args)


if __name__ == '__main__':
    raise SystemExit(main())
