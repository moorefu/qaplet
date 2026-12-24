#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Collect and replay public process diagnostics with explicit evidence scopes."""
from dataclasses import dataclass
from functools import partial
from pathlib import Path
import re
import shutil
import tarfile
from urllib.parse import unquote, urlsplit
import zipfile

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, TIMEOUT, PackageBuild, fingerprint, host_logs,
                             native_launcher, record_path, require, selected_file, verify_interval,
                             verify_receipt_lineage)
from module_format import compile_consumer
from m3_process_view_c import DRIVER, FIXTURES, HOST, OUTPUT_LIMIT, SOURCE, SOURCE_REPO, STREAMS, SUCCESS
from node_buffer_acceptance import node_environment
import node_oracle
from startup import check_ci_commit
from workflow_support import identity, read_json


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'process-diagnostics'
WARNING = '07-warning-proxy'
NOTIFY = '07-notify'
RETIREMENT = '07-warning-copy-retirement'
NATIVE_STATUS = '07-native-status'
NATIVE_MEMORY = '07-native-status-no-memory'
WARNING_FIXTURE = 'node-process-warning-proxy.mjs'
DIFFERENCES = ROOT / 'tests/fixtures/node-oracle/process-differences.json'
RETIREMENT_HOST = 'qaplet-process-warning-copy-retirement'
NTSTATUS_HOST = 'qaplet-node-process-ntstatus'
WIN_CASES = (NATIVE_STATUS, NATIVE_MEMORY)
PROFILE_INPUTS = ('addons.cjs', 'fallback.cjs', 'package.json', 'sync.mjs')
RETIREMENT_MARKER = (b'controlled warning helper exit: CLOSED releases listeners and JS; owned payload and operation '
                     b'retained until actual TLS exit/join; quiescent destruction: pass\n')


@dataclass(frozen=True)
class ControlledCase:
    host: str
    arguments: tuple
    fixture: str
    kind: str
    companions: tuple = ()
    stdout: bytes = SUCCESS
    native_status: int | None = None

    def argv(self, loader, artifact, fixture):
        return [*loader, artifact, *(fixture if value is None else value for value in self.arguments)]


CONTROLLED = {
    NOTIFY: ControlledCase(HOST, ('--notify', None), 'node-process-notify.mjs', 'controlled-host-notify'),
    RETIREMENT: ControlledCase(RETIREMENT_HOST, (None, '--queued-copy'), 'node-process-warning-print-order.mjs',
                               'controlled-tls-helper-exit', stdout=RETIREMENT_MARKER),
    NATIVE_STATUS: ControlledCase(NTSTATUS_HOST, ('--ntstatus', None), 'node-process-os-native-error.mjs',
                                   'controlled-windows-ntstatus', native_status=-1073741811),
    NATIVE_MEMORY: ControlledCase(NTSTATUS_HOST, ('--ntstatus-memory', None), 'node-process-os-native-memory.mjs',
                                   'controlled-windows-ntstatus', ('node-process-os-native-error.mjs',),
                                   native_status=-1073741801),
}
SPEC = PackageBuild(SCOPE, FIXTURES,
                    (WARNING_FIXTURE, *dict.fromkeys(case.fixture for case in CONTROLLED.values())),
                    {HOST: (SOURCE, SOURCE_REPO, ()),
                     RETIREMENT_HOST: ('node-warning-retirement.c', 'sdk_node_warning_retirement.c', ('pthread_create',)),
                     NTSTATUS_HOST: (SOURCE, SOURCE_REPO, ('GetProcAddress',))},
                    'process_diagnostics_consumers', {NTSTATUS_HOST: ('-DPROCESS_NTSTATUS',)})


def build(args, producer, handoff_ref, handoff):
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=DRIVER)


def definition():
    case, = read_json(DIFFERENCES)['cases']
    require(case['id'] == '07-warning-proxy-safety' and Path(case['fixture']).name == WARNING_FIXTURE
            and case['stdio'] == 'regular-files' and case['contract'] == {'exit_code': 0, 'stdout': 'empty', 'stderr': 'empty'}
            and case['known_difference'], 'Missing declared process warning safety difference')
    return case


def applicable(target):
    return (WARNING, *(name for name in CONTROLLED if target == 'win-x64' or name not in WIN_CASES))


def stage(here, names, fixtures):
    here.mkdir(parents=True)
    for name in names:
        shutil.copyfile(fixtures[f'{FIXTURES}/{name}'], here / name)
    return {name: identity(here / name) for name in names}


def capture(argv, cwd, environment):
    return node_oracle.supervised(argv, cwd, TIMEOUT, environment, OUTPUT_LIMIT, stdio='regular-files')


def verify_oracle_host(host, lane_host, target):
    require(isinstance(host, dict), 'Missing in-process Darwin warning Oracle host evidence')
    node_oracle.require_native_host(host, target)
    facts = ('os', 'cpu', 'execution_arch', 'execution_mode', 'kernel', 'page_size')
    require(all(host[fact] == lane_host[fact] for fact in facts),
            'Darwin warning Oracle host differs from the selected process diagnostic lane')


def setup_oracle(cache, acquisition, output, report, originals, environment, evidence):
    from m3_native_matrix import verify_signed_acquisition
    from sdk_node_mixed import require_identity

    acquired = read_json(acquisition)
    lock = read_json(node_oracle.LOCK)
    evidence.update(lock=identity(node_oracle.LOCK), acquisition={
        'report': identity(acquisition), 'signature': acquired['signature']})
    # The signed acquisition is often from an earlier download job on a different host.
    # Its recorded cache and receipt directory must map to the two supplied directories.
    originals.maps.extend((str(source), str(destination)) for source, destination in (
        (record_path(acquired['checksums']['path']).parent, cache),
        (record_path(acquired['signature']['keyring']['path']).parent, acquisition.parent),
    ))
    originals.maps.sort(key=lambda pair: len(pair[0]), reverse=True)
    target = report['target']
    archive = verify_signed_acquisition(originals, evidence['acquisition']['report'], evidence, lock, target, False)
    require_identity(cache / lock['targets'][target]['archive'], archive)
    host = report['host']
    if node_oracle.TARGETS[target][0] == 'Darwin':
        # Startup's sysctl subprocess cannot report the calling Python process's translation state.
        evidence['host'] = host = node_oracle.measured_host()
        verify_oracle_host(host, report['host'], target)
    return node_oracle.configured_oracle(cache, target, lock, output, environment, evidence, host=host)


def run(output, supply, loader, report, lineage, originals, *, oracle_cache=None, oracle_receipt=None, selected=None):
    from m3_native_matrix import CASE_REPLAY_ERRORS

    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    environment = node_environment()
    for name in applicable(report['target']):
        if selected is not None and name not in selected:
            continue
        if name == WARNING:
            continue
        case = CONTROLLED[name]
        here = output / 'cases' / name
        files = stage(here, (case.fixture, *case.companions), fixtures)
        host = artifacts[case.host]
        if loader:
            host.chmod(host.stat().st_mode | 0o111)
        artifact = identity(host)
        argv = case.argv(loader, artifact['path'], files[case.fixture]['path'])
        report['cases'][name] = dict(kind=case.kind, artifact=artifact, fixtures=files,
                                     command=capture(argv, here, environment))
    if selected is not None and WARNING not in selected:
        report["selection"] = sorted(selected)
    elif oracle_cache and oracle_receipt:
        here = output / 'cases' / WARNING
        evidence = {}
        row = report['cases'][WARNING] = {'kind': 'declared-node-difference', 'definition': definition(), 'oracle': evidence}
        try:
            node = setup_oracle(oracle_cache.resolve(), oracle_receipt.resolve(), here / 'oracle-profile',
                                report, originals, environment, evidence)
            lock = read_json(node_oracle.LOCK)
            for side, argv in (('oracle', [str(node), *lock['flags']]),
                               ('product', [*loader, str(supply / 'sdk/artifacts/qaplet.com'), 'run', '--compat=node'])):
                files = stage(here / side, (WARNING_FIXTURE,), fixtures)
                row[side + '_run'] = dict(fixtures=files, command=capture(
                    [*argv, files[WARNING_FIXTURE]['path']], here / side, environment))
        except (*CASE_REPLAY_ERRORS, tarfile.TarError, zipfile.BadZipFile) as error:
            row['execution_error'] = str(error)
    else:
        report['warning_not_run'] = 'Signed fixed Node cache and acquisition were not supplied'
    acquisition = report['cases'].get(WARNING, {}).get('oracle', {}).get('acquisition', {}).get('report')
    outcomes = replay(originals, report, report['lineage'], lineage, report['target'], acquisition=acquisition, selected=selected)
    passed = all(row['status'] == 'pass' for row in outcomes['contracts'].values())
    report.update(status='pass' if passed else 'fail', replay=outcomes)


def preflight_fixtures(originals, files, names, here, local, sealed):
    from m3_native_matrix import case_file

    require(set(files) == set(names) == {path.name for path in local.iterdir()},
            'Unexpected process diagnostic fixture inventory')
    for name in names:
        original = sealed[f'{FIXTURES}/{name}']
        staged = case_file(originals, files[name], here / name, local / name,
                           limit=original.stat().st_size, single_link=True)
        require(not staged.samefile(original), 'Case fixture aliases its sealed copy')


def verify_fixtures(originals, files, sealed):
    for name, ref in files.items():
        source = sealed[f'{FIXTURES}/{name}']
        require(originals.file(ref).read_bytes() == source.read_bytes(),
                'Process diagnostic fixture differs from the sealed copy')


def preflight_command(originals, command, directory, local, here, target, argv, exit_code, limits, budget=OUTPUT_LIMIT):
    from m3_native_matrix import case_file, owned_directory, preflight_case_cleanup, preflight_complete_capture

    capture_dir = here.with_name(here.name + '-capture')
    local_capture = owned_directory(originals, directory, local, capture_dir)
    require(command['argv'] == argv and record_path(command['cwd']) == here
            and type(command['pid']) is int and command['pid'] > 0
            and type(command['exit_code']) is int and command['exit_code'] == exit_code
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and command['max_output_bytes'] == budget, 'Process diagnostic invocation, timeout or exit differs')
    require(command['logs'].keys() == {'stdout', 'stderr'}, 'Unexpected process diagnostic raw streams')
    preflight_complete_capture(command)
    raw = {'stdin': command['stdin'], **command['logs']}
    for stream, filename in STREAMS.items():
        case_file(originals, raw[stream], capture_dir / filename, local_capture / filename,
                  limit=limits[stream], single_link=True)
    verify_interval(command)
    preflight_case_cleanup(originals, command, target, capture_dir, local_capture, single_link=True)
    return raw


def verify_command(originals, command, here, target, raw):
    from m3_native_matrix import check_command, check_invocation

    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, here)
    return {stream: originals.file(ref).read_bytes() for stream, ref in raw.items()}


def verify_oracle_warning(stderr, version, fixture, target):
    lines = stderr.replace(b'\r\n', b'\n').splitlines()
    marker = b'Error: unsafe diagnostic getter after observer 1'
    require(lines.count(marker) == 1 and lines[-1:] == [b'Node.js ' + version.encode('ascii')],
            'Fixed Node did not throw the expected Proxy diagnostic after one actual observer call')
    patterns = (rb'    at Object\.get \((file://\S+):3:47\)',
                rb'    at process\.onWarning \(node:internal/process/warning:\d+:\d+\)',
                rb'    at process\.emit \(node:events:\d+:\d+\)',
                rb'    at (file://\S+):7:9')
    frames = lines[lines.index(marker) + 1:][:len(patterns)]
    matches = [re.fullmatch(pattern, frame) for pattern, frame in zip(patterns, frames)]
    require(len(matches) == len(patterns) and all(matches),
            'Fixed Node diagnostic did not pass through the default warning printer')

    selected = record_path(fixture).as_posix()
    for index in (0, 3):
        observed = urlsplit(matches[index][1])
        path = unquote(observed.path, errors='strict')
        if target == 'win-x64' and observed.netloc:
            path = f'//{observed.netloc.decode("ascii")}{path}'
        elif target == 'win-x64':
            path = path.removeprefix('/')
        require(path == selected and (not observed.netloc or target == 'win-x64')
                and not observed.query and not observed.fragment,
                'Fixed Node diagnostic frame differs from the selected fixture')


def working_directories(here):
    return (here / 'product', here / 'oracle', here / 'oracle-profile') if here.name == WARNING else (here,)


def preflight_warning(originals, row, directory, local, here, target, launcher, sealed, cli_path, lock):
    from m3_native_matrix import case_file, owned_directory

    require(row['kind'] == 'declared-node-difference' and row['definition'] == definition(),
            'Process warning difference declaration differs')
    oracle = row['oracle']
    product, node, profile = working_directories(here)
    raw = {}
    for side, cwd, argv, exit_code, stderr_limit in (
            ('product', product, [*launcher, cli_path, 'run', '--compat=node'], 0, 0),
            ('oracle', node, [oracle['executable']['path'], *lock['flags']], 1, 8192)):
        run = row[side + '_run']
        local_cwd = owned_directory(originals, directory, local, cwd)
        files = run['fixtures']
        preflight_fixtures(originals, files, (WARNING_FIXTURE,), cwd, local_cwd, sealed)
        raw[side] = preflight_command(originals, run['command'], directory, local, cwd, target,
                                      [*argv, files[WARNING_FIXTURE]['path']], exit_code,
                                      {'stdin': 0, 'stdout': 0, 'stderr': stderr_limit})
    package = profile / 'node_modules/qaplet-oracle-profile'
    local_package = owned_directory(originals, directory, local, package)
    inputs = {record_path(ref['path']): ref for ref in oracle['profile_inputs']}
    require(len(oracle['profile_inputs']) == len(PROFILE_INPUTS)
            and set(inputs) == {package / filename for filename in PROFILE_INPUTS},
            'Unexpected fixed Node profile files')
    for filename in PROFILE_INPUTS:
        case_file(originals, inputs[package / filename], package / filename, local_package / filename,
                  limit=512, single_link=True)
    probe = oracle['probe']
    raw['profile'] = preflight_command(originals, probe, directory, local, profile, target,
                                       probe['argv'], 0, {'stdin': 0, 'stdout': 256, 'stderr': 0}, 8 * 1024 * 1024)
    return raw


def verify_warning(originals, row, here, target, raw, sealed, producer, cli_path, handoff, lock, acquisition):
    from m3_native_matrix import verify_profile_probe, verify_signed_acquisition

    cli, = [item for item in producer['artifacts'] if item['name'] == 'qaplet']
    require(cli['audit']['status'] == 'pass' and fingerprint(cli) == fingerprint(handoff['primary_artifacts'][0]),
            'Process warning product differs from the sealed audited CLI')
    selected_file(originals, {**cli, 'path': cli_path}, record_path(cli_path))
    oracle = row['oracle']
    require(fingerprint(oracle['lock']) == fingerprint(identity(node_oracle.LOCK)), 'Wrong fixed Node lock')
    require(acquisition and fingerprint(oracle['acquisition']['report']) == fingerprint(acquisition),
            'Process warning needs the independently selected signed Node acquisition')
    signed = verify_signed_acquisition(originals, acquisition, oracle, lock, target, False)
    require(fingerprint(oracle['archive']) == fingerprint(signed), 'Wrong signed Node archive')
    expected = record_path(oracle['archive']['path']).parent / 'executables' / target / Path(lock['targets'][target]['binary']).name
    require(record_path(oracle['executable']['path']) == expected, 'Wrong fixed Node executable path')
    originals.oracle_executable(oracle['archive'], oracle['executable'], lock['targets'][target])
    product, node, profile = working_directories(here)
    verify_profile_probe(originals, oracle, lock, target, profile)
    for side, cwd in (('product', product), ('oracle', node)):
        run = row[side + '_run']
        verify_fixtures(originals, run['fixtures'], sealed)
        streams = verify_command(originals, run['command'], cwd, target, raw[side])
        if side == 'oracle':
            verify_oracle_warning(streams['stderr'], lock['version'], run['fixtures'][WARNING_FIXTURE]['path'], target)
        else:
            require(not any(streams.values()), 'Product warning printer must leave raw streams empty')


def replay(originals, lane, handoff_ref, handoff, target, *, acquisition=None, selected=None):
    from m3_native_matrix import (CASE_REPLAY_ERRORS, Originals, case_capture_paths, case_file_ids,
                                  case_preflights, owned_directory, same_actual_leaf)

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native process diagnostics lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, sealed = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'Process diagnostic ran with a different workflow supply')
    directory, build_root, launcher = native_launcher(originals, lane, handoff, target)
    local = originals.path(str(directory))
    names, cases = applicable(target), lane['cases']
    if selected is not None:
        require(set(selected) == (set(WIN_CASES) if target == 'win-x64' else set(names)),
                'Unexpected diagnostic selection')
        names = tuple(name for name in names if name in selected)
    require(isinstance(cases, dict) and set(cases) <= set(names), 'Unexpected or nonapplicable process diagnostic case')
    lock = read_json(node_oracle.LOCK)
    cli = build_root.parent / 'sdk/artifacts/qaplet.com'
    cli_path = str(cli).replace('/', '\\') if target == 'win-x64' else str(cli)
    # Inventory the physical archive, ignoring narrower path maps. Even a missing
    # receipt or redirected row cannot lend surviving artifacts to another row.
    inventory_reader = Originals([f'{directory}={local}'])

    def inventory(name):
        here = directory / 'cases' / name
        paths = [path for cwd in working_directories(here) for path in case_capture_paths(cwd, target)]
        if name == WARNING:
            product, node, profile = working_directories(here)
            paths += [product / WARNING_FIXTURE, node / WARNING_FIXTURE]
            paths += [profile / 'node_modules/qaplet-oracle-profile' / name for name in PROFILE_INPUTS]
        else:
            case = CONTROLLED[name]
            paths += [here / filename for filename in (case.fixture, *case.companions)]
        return case_file_ids(inventory_reader, directory, local, paths)

    def preflight(name):
        if name not in cases:
            return None
        row, here = cases[name], directory / 'cases' / name
        if name == WARNING:
            require('execution_error' not in row, row.get('execution_error'))
            if node_oracle.TARGETS[target][0] == 'Darwin':
                verify_oracle_host(row['oracle'].get('host'), lane['host'], target)
            return preflight_warning(originals, row, directory, local, here, target, launcher, sealed, cli_path, lock)
        own = owned_directory(originals, directory, local, here)
        case = CONTROLLED[name]
        require(row['kind'] == case.kind, 'Controlled process provider scope differs')
        files = row['fixtures']
        preflight_fixtures(originals, files, (case.fixture, *case.companions), here, own, sealed)
        return preflight_command(originals, row['command'], directory, local, here, target,
                                 case.argv(launcher, row['artifact']['path'], files[case.fixture]['path']), 0,
                                 {'stdin': 0, 'stdout': len(case.stdout), 'stderr': 0})

    prepared, errors = case_preflights(names, inventory, preflight)
    outcomes = {}
    for name in names:
        case = CONTROLLED.get(name)
        outcome = outcomes[name] = {'kind': case.kind if case else 'declared-node-difference', 'status': 'not_run'}
        if name not in cases:
            continue
        try:
            require(name not in errors, errors.get(name))
            row, raw, here = cases[name], prepared[name], directory / 'cases' / name
            if name == WARNING:
                verify_warning(originals, row, here, target, raw, sealed, producer, cli_path, handoff, lock, acquisition)
                outcome.update(comparison_status='expected_difference', difference=row['definition']['known_difference'])
            else:
                artifact = selected_file(originals, row['artifact'], build_root / ARTIFACTS / (case.host + '.com'))
                require(same_actual_leaf(artifact, artifacts[case.host]), 'Wrong controlled process Host')
                verify_fixtures(originals, row['fixtures'], sealed)
                streams = verify_command(originals, row['command'], here, target, raw)
                require(streams == {'stdin': b'', 'stdout': case.stdout, 'stderr': b''},
                        'Controlled process diagnostic raw output differs')
                if case.native_status is not None:
                    outcome['native_status'] = case.native_status
            outcome.update(status='pass', raw=raw)
        except (*CASE_REPLAY_ERRORS, tarfile.TarError, zipfile.BadZipFile) as error:
            outcome.update(status='fail', reason=str(error))
    return {'contracts': outcomes}
