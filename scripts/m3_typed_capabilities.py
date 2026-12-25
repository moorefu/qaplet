# SPDX-License-Identifier: MIT
"""Run and independently replay the compiler half of the M3 typed capability contract."""
import base64
import hashlib
import json
from pathlib import PurePosixPath, PureWindowsPath
from zipfile import ZipFile

import capabilities
import node_oracle
import npm_inputs
from core_gate import interval
from m3_builtin_capabilities import ANCHOR, DISCOVERY, sealed_matrix
from m3_checkpoint_c import (ROOT, blob, checked_sdk, fingerprint, host_logs, record_path, require,
                             verify_host, verify_receipt_lineage)
from m3_signals_cli import (map_signed_originals, preflight_oracle_profile, stage_oracle, verify_oracle,
                            verify_staged_oracle_host)
from m3_sync_files import owned_directory as owned_leaf
from node_buffer_acceptance import node_environment
from startup import check_ci_commit, ci_facts
from workflow_support import identity, write_json


SCOPE = 'typed-capabilities'
CASE = '39-typed-capabilities'
ARCHIVE = 'typescript-6.0.3.tgz'
VERSION = '6.0.3'
REGISTRY = 'https://registry.npmjs.org/typescript/' + VERSION
SOURCE = 'https://registry.npmjs.org/typescript/-/' + ARCHIVE
PIN = {'size_bytes': 4515854, 'sha256': '33cd0ee1beaa8c9e9d15a9da836c62ddea4c34a42d7c2d349dbc80d94165d22a'}
SRI = 'sha512-y2TvuxSZPDyQakkFRPZHKFm+KKVqIisdg9/CZwm9ftvKXLP8NRWj38/ODjNbr43SsoXqNuAisEf1GdCxqWcdBw=='
FIXTURES = {
    'buffer': ('node-buffer/types.ts', '278769efe2ceef8b83dee1d3d0f3920422af866fbca93d7bceaa191eb59574bb'),
    'duplex': ('node-duplex/types.ts', '7487cce3d6c59eaf3053a8bc34d1a3e3586ba833e55239517dcdbd99926e8068'),
    'readable': ('node-readable/types.ts', 'd618815735515e410a797bbae84ba24944869f047a9b81d6482cde4879a541ff'),
    'writable': ('node-oracle/writable-types.ts', '1c0495ef5ab11e4b09a721bbca0feb2ae8ca0fcdca742d13a18bf9f8258057f0'),
    'stream-composition': ('node-oracle/stream-composition-types.ts',
                           '75da6d183af77fdadc6c70ef8effdb864877bcc0903583225995238f9ea5e069'),
    'execfile': ('node-oracle/child-process-execfile-types.ts',
                 '8c8bcdd53fd87b7da4b3c2465a482787dd27928d8ec6c06b694fd71799a4ead3'),
}
CHECKS = {'version': None, **{f'{name}-{mode}': (f'tests/fixtures/{path}', mode == 'skip-lib-check')
                             for name, (path, _) in FIXTURES.items() for mode in ('full', 'skip-lib-check')}}
COMPILER = 'compiler/lib/tsc.js'
TIMEOUT = 30
LIMIT = 65536
STDIO = {'stdio': 'regular-files'}
ACQUISITION = 'qaplet-m3-typescript-input.v1'


def compiler_files(path):
    try:
        raw = npm_inputs.original(path, PIN['size_bytes'])
        require(blob(raw) == PIN and 'sha512-' + base64.b64encode(hashlib.sha512(raw).digest()).decode() == SRI,
                'TypeScript archive differs from the official npm SHA-256, size or integrity')
        files = npm_inputs.archive_files(raw, {'expanded_bytes': 26 * 1024 * 1024, 'members': 160})
        manifest = npm_inputs.parse_json(files['package.json'])
    except npm_inputs.InputError as error:
        raise ValueError(str(error)) from error
    require((manifest['name'], manifest['version'], manifest['license'], manifest['bin']['tsc']) ==
            ('typescript', VERSION, 'Apache-2.0', './bin/tsc') and not manifest.get('dependencies'),
            'TypeScript validation package metadata differs')
    return {f'compiler/{name}': data for name, data in files.items()
            if name in ('lib/tsc.js', 'lib/_tsc.js') or name.startswith('lib/lib.') and name.endswith('.d.ts')}


def acquire(args):
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    archive = args.cache.resolve() / ARCHIVE
    archive.parent.mkdir(parents=True, exist_ok=True)
    report = {'schema': ACQUISITION, 'status': 'fail', 'ci': ci_facts(), 'registry': REGISTRY,
              'source': SOURCE, 'integrity': SRI}
    try:
        report['origin'] = 'existing-verified' if archive.is_file() else 'fetched'
        with node_oracle.obtain(SOURCE, archive, args.fetch, PIN['size_bytes']) as candidate:
            compiler_files(candidate)
        report.update(status='pass', archive=identity(archive))
        return 0
    except (OSError, ValueError) as error:
        report['reason'] = str(error)
        return 1
    finally:
        write_json(output / 'acquisition.json', report)


def verified_ci(producer, lane):
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        upstream, native = producer['ci'], lane['ci']
        require(upstream['run_id'] == native['run_id'] and
                1 <= int(upstream['run_attempt']) <= int(native['run_attempt']),
                'TypeScript evidence used a different workflow run or a future attempt')


def selected_compiler(originals, ref, archive, lane):
    from m3_native_matrix import case_file

    path = record_path(ref['path'])
    require(path.name == 'acquisition.json', 'Select the independent TypeScript acquisition.json')
    case_file(originals, ref, path, originals.path(str(path)), limit=LIMIT, single_link=True)
    receipt = originals.read(ref)
    verified_ci(receipt, lane)
    require((receipt['schema'], receipt['status'], receipt['source'], receipt['registry'], receipt['integrity']) ==
            (ACQUISITION, 'pass', SOURCE, REGISTRY, SRI) and fingerprint(receipt['archive']) == PIN and
            receipt['origin'] in ('fetched', 'existing-verified'),
            'TypeScript acquisition does not bind the pinned official archive')
    archive_path = record_path(archive['path'])
    require(archive_path.name == ARCHIVE and fingerprint(archive) == PIN,
            'Select the original official TypeScript archive')
    local = case_file(originals, archive, archive_path, originals.path(str(archive_path)),
                      limit=PIN['size_bytes'], single_link=True)
    return compiler_files(local)


def sdk_files(originals, handoff, lane):
    producer, archive = checked_sdk(originals, handoff)
    verified_ci(producer, lane)
    recipe = {item['path']: fingerprint(item) for item in producer['sdk_recipe']['files']}
    members = {item['file']: fingerprint(item) for item in producer['package']['members']}
    require(recipe['scripts/capabilities.py'] == fingerprint(identity(ROOT / 'scripts/capabilities.py')),
            'TypeScript generator differs from the sealed source recipe')
    matrix = sealed_matrix(originals, producer, handoff)
    with ZipFile(archive) as sealed:
        raw_matrix = sealed.read('sdk/compat/matrix.json')
        names = {name for name in sealed.namelist() if name.startswith('sdk/types/') and not name.endswith('/')}
        generated = {f'sdk/{name}': value.encode('utf-8') for name, value in capabilities.outputs(matrix, raw_matrix).items()
                     if name.startswith('types/')}
        require(names == generated.keys() and len(names) == 21, 'Sealed declarations do not cover the generated inventory')
        inputs = {}
        for name, expected in sorted(generated.items()):
            source = name.removeprefix('sdk/')
            info = sealed.getinfo(name)
            require(info.file_size == len(expected), f'Sealed declaration length differs: {name}')
            data = sealed.read(info)
            require(data == expected and blob(data) == recipe[source] == members[name],
                    f'Sealed declaration differs from the matrix generator or Ubuntu recipe: {name}')
            inputs[source] = data
    for path, digest in FIXTURES.values():
        source = f'tests/fixtures/{path}'
        data = (ROOT / source).read_bytes()
        observed = blob(data)
        require(observed['sha256'] == digest and recipe.get(source, observed) == observed,
                f'TypeScript fixture differs from the reviewed consumer input: {source}')
        inputs[source] = data
    # Keep NodeNext module classification inside the private compiler workspace.
    inputs['package.json'] = b'{"type":"commonjs"}\n'
    return inputs


def project(fixture, skip_lib_check, declarations):
    return (json.dumps({
        'compilerOptions': {'strict': True, 'noEmit': True, 'target': 'ES2022', 'module': 'NodeNext',
                            'moduleResolution': 'NodeNext', 'lib': ['ES2022'], 'types': [],
                            'skipLibCheck': skip_lib_check, 'pretty': False, 'listFiles': True},
        'files': [f'../../inputs/{name}' for name in [fixture, *declarations]],
    }, sort_keys=True) + '\n').encode('utf-8')


def invocation(oracle, directory, name):
    return [*oracle, str(directory / 'inputs' / COMPILER),
            *(['--version'] if name == 'version' else ['--project', 'tsconfig.json'])]


def run(args, output, supply, loader, report, lineage, originals):
    refs = {key: identity(path.resolve()) for key, path in
            (('typescript_acquisition', args.typescript_receipt), ('typescript_archive', args.typescript_archive))}
    report.update(evidence_directory=str(output), host_logs=host_logs(report['commands']), inputs={}, cases={}, **refs)
    data = sdk_files(originals, lineage, report)
    compiler = selected_compiler(originals, refs['typescript_acquisition'], refs['typescript_archive'], report)
    for name, contents in (data | compiler).items():
        path = output / 'inputs' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents)
        report['inputs'][name] = identity(path)
    report['oracle'] = stage_oracle(args, output / 'oracle', report['target'], report['host'])
    acquisition = identity(args.oracle_receipt.resolve())
    map_signed_originals(originals, args.oracle_receipt.resolve(), args.oracle_cache.resolve())
    oracle = verified_node(originals, report, record_path(output), report['target'], acquisition)
    declarations = sorted(name for name in data if name.startswith('types/'))
    environment = {**node_environment(), 'NODE_DISABLE_COMPILE_CACHE': '1'}
    for name, check in CHECKS.items():
        cwd = output / 'cases' / name
        cwd.mkdir(parents=True)
        config = cwd / ('tsconfig.json' if check else ANCHOR)
        config.write_bytes(project(*check, declarations) if check else b'')
        row = report['cases'][name] = {'config': identity(config)}
        row['command'] = node_oracle.supervised(invocation(oracle, output, name), cwd, TIMEOUT,
                                                environment, LIMIT, stdio=STDIO['stdio'])
    result = replay(originals, report, report['lineage'], lineage, report['target'], acquisition=acquisition,
                    **refs)
    report.update(status='pass', replay=result)


def verified_node(originals, lane, directory, target, acquisition):
    oracle = lane['oracle']
    staged = oracle['acquisition']
    require(acquisition and fingerprint(acquisition) == fingerprint(staged),
            'Select the independent signed Node acquisition')
    verified_ci(originals.read(acquisition), lane)
    preflight_oracle_profile(originals, oracle, directory, target)
    return verify_oracle(originals, oracle, directory / 'oracle', target, independent_acquisition=acquisition)


def read_lane(originals, ref):
    from m3_native_matrix import case_file

    path = record_path(ref['path'])
    require(path.name == 'lane.json', 'Select the original TypeScript lane.json')
    local = owned_leaf(originals, path.parent, originals.path(str(path.parent.parent)) / path.parent.name)
    case_file(originals, ref, path, local / path.name, limit=512 * 1024, single_link=True)
    return originals.read(ref)


def verify_inputs(originals, directory, refs, expected):
    from m3_native_matrix import case_file, owned_directory

    local = owned_leaf(originals, directory, originals.path(str(directory.parent)) / directory.name)
    directories = {parent for name in expected for parent in PurePosixPath(name).parents}
    names = {PurePosixPath(name) for name in expected}
    require(refs.keys() == expected.keys(), 'TypeScript input inventory differs')
    for parent in directories:
        path = owned_directory(originals, directory, local, directory / parent)
        leaves = {leaf.name for leaf in names | directories if leaf != parent and leaf.parent == parent}
        require({leaf.name for leaf in path.iterdir()} == leaves, f'TypeScript input directory differs: {path}')
    physical = []
    for name, data in expected.items():
        ref, path = refs[name], directory / name
        leaf = case_file(originals, ref, path, local / name, limit=len(data), single_link=True)
        require(fingerprint(ref) == blob(data) and originals.file(ref).read_bytes() == data,
                f'TypeScript input differs from the original: {name}')
        physical.append(leaf)
    return physical


def verify_checks(originals, lane, directory, target, oracle, declarations, compiler, physical):
    from m3_native_matrix import (case_file, check_command, check_invocation, distinct_file_ids, owned_directory,
                                  preflight_complete_capture, preflight_regular_capture, verify_bounded_leader_exit)

    require(lane['cases'].keys() == CHECKS.keys(), 'Missing or extra TypeScript executions')
    local = originals.path(str(directory))
    previous_end = interval(lane['oracle']['probe'])[1]
    for name, check in CHECKS.items():
        row = lane['cases'][name]
        cwd = directory / 'cases' / name
        work = owned_directory(originals, directory, local, cwd)
        config = 'tsconfig.json' if check else ANCHOR
        data = project(*check, declarations) if check else b''
        ref = row['config']
        physical.append(case_file(originals, ref, cwd / config, work / config, limit=len(data), single_link=True))
        require({leaf.name for leaf in work.iterdir()} == {config} and originals.file(ref).read_bytes() == data,
                'TypeScript project or working directory differs')
        command = row['command']
        require(command['argv'] == invocation(oracle, native_recorded_path(directory, target), name)
                and record_path(command['cwd']) == cwd and type(command['pid']) is int and command['pid'] > 0
                and type(command['exit_code']) is int and command['exit_code'] == 0
                and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
                and type(command['max_output_bytes']) is int and command['max_output_bytes'] == LIMIT,
                f'TypeScript {name} command, exit or finite budget differs')
        start, end = interval(command)
        require(previous_end <= start, f'TypeScript {name} command chronology differs')
        previous_end = end
        physical.extend(preflight_regular_capture(originals, directory, local, cwd, command, target, LIMIT))
        preflight_complete_capture(command)
        verify_bounded_leader_exit(command, f'TypeScript {name}')
        check_command(originals, command, passed=True)
        check_invocation(originals, command, STDIO, target, cwd)
        require(originals.file(command['logs']['stderr']).read_bytes() == b'', f'TypeScript {name} printed stderr')
        out = originals.file(command['logs']['stdout']).read_bytes().decode('utf-8').splitlines()
        if check:
            inputs = directory / 'inputs'
            observed = {record_path(path) for path in out}
            required = {inputs / item for item in (check[0], *declarations, 'compiler/lib/lib.es2022.d.ts')}
            allowed = required | {inputs / item for item in compiler if item.endswith('.d.ts')}
            require(len(out) == len(observed) and required <= observed <= allowed,
                    f'TypeScript {name} did not report exactly the sealed SDK and its pinned library inputs')
        else:
            require(out == [f'Version {VERSION}'], 'TypeScript reported another compiler version')
    distinct_file_ids(physical)


def native_recorded_path(path, target):
    return PureWindowsPath(path.as_posix()) if target == 'win-x64' else path


def replay(originals, lane, handoff_ref, handoff, target, *, acquisition, typescript_acquisition, typescript_archive):
    from m3_native_matrix import same_actual_leaf

    require((lane['schema'], lane['scope'], lane['target'], lane['formal_m3']) ==
            ('qaplet-m3-ci-lane.v1', SCOPE, target, False), 'Wrong native TypeScript receipt')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane['lineage']), originals.file(handoff_ref)),
            'TypeScript lane refers to a different Ubuntu supply receipt')
    for key, selected in (('typescript_acquisition', typescript_acquisition), ('typescript_archive', typescript_archive)):
        require(selected and fingerprint(lane[key]) == fingerprint(selected), f'Select the independent {key} original')
    directory = record_path(lane['evidence_directory'])
    owned_leaf(originals, directory, originals.path(str(directory.parent)) / directory.name)
    verify_host(originals, lane, directory, record_path(lane['workspace']), target)
    verify_staged_oracle_host(lane['oracle'], lane['host'], target)
    oracle = verified_node(originals, lane, directory, target, acquisition)
    sdk = sdk_files(originals, handoff, lane)
    compiler = selected_compiler(originals, typescript_acquisition, typescript_archive, lane)
    physical = verify_inputs(originals, directory / 'inputs', lane['inputs'], sdk | compiler)
    declarations = sorted(name for name in sdk if name.startswith('types/'))
    verify_checks(originals, lane, directory, target, oracle, declarations, compiler, physical)
    return {'compiler': {'status': 'pass', 'version': VERSION, 'declarations': declarations,
                         'checks': list(CHECKS), 'ci': lane['ci']}}


def score(row):
    required = row['cases']
    if CASE not in required['not_run']:
        return
    ts, builtin = row.get('typed_capabilities', {}), row.get('builtin_capabilities', {})
    absent = {'status': 'not_run'}
    result = {'compiler': ts.get('compiler', {'status': 'invalid', 'reason': ts['error']}
                                 if 'error' in ts else absent)}
    for name in (DISCOVERY, '04-sdk-copy'):
        result[name] = builtin.get('contracts', {}).get(
            name, {'status': 'invalid', 'reason': builtin['error']} if 'error' in builtin else absent)
    statuses = {item['status'] for item in result.values()}
    if statuses == {'pass'} and ts['compiler']['ci'] != builtin['ci']:
        result['reason'] = 'TypeScript and builtin evidence did not run on the same CI job attempt'
        statuses.add('invalid')
    if statuses - {'pass', 'not_run'}:
        required['not_run'].remove(CASE)
        required['nonpassing'][CASE] = result
    elif statuses == {'pass'}:
        required['not_run'].remove(CASE)
        required['pass'].append(CASE)
