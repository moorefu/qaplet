# SPDX-License-Identifier: MIT
"""Build and replay the sealed SDK's explicit signal consumers."""
from functools import partial

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, PackageBuild,
                             host_logs, native_launcher, record_path, require, selected_file,
                             verify_interval, verify_receipt_lineage)
from module_format import OUTPUT_LIMIT, STREAMS, compile_consumer
from node_buffer_acceptance import node_environment
from node_oracle import observe
import sdk_node_signals as signals
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'signals-c'
PUBLIC, PROBES = signals.NAME, signals.NAME + '-wake-fault'
FIXTURES = 'sdk/modules'
MEMBER = f'{FIXTURES}/{signals.FIXTURE}'
WRAPS = ('send', 'poll')
SOURCE = ('host-node-signals.c', 'sdk_node_signals.c')
SPEC = PackageBuild(SCOPE, FIXTURES, (signals.FIXTURE,),
                    {PUBLIC: (*SOURCE, ()), PROBES: (*SOURCE, WRAPS)},
                    'node_signal_consumers', {PROBES: ('-DQAPLET_SIGNAL_WAKE_PROBE',)})
DRIVER = 'scripts/sdk_node_signals.py'
EXPLICIT = signals.CASES[0][0]
CONTRACTS = {EXPLICIT: (EXPLICIT,)}
CASES = {name: (expected, probe) for name, expected, probe in signals.CASES}
CONTROLLED = {'--wake-fault': 'controlled-wake-rejection', '--wait-handoff': 'controlled-owner-wait-handoff'}


def build(args, producer, handoff_ref, handoff):
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    producer, artifacts, fixtures = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC,
                                                          driver=DRIVER)
    require(identity(artifacts[PUBLIC])['sha256'] != identity(artifacts[PROBES])['sha256'],
            'Ordinary SDK signals and controlled probes require separately linked images')
    receipt = originals.read(build_ref)
    logs = supply / SCOPE / 'evidence'
    wrapped = {('__wrap_' + symbol).encode() for symbol in WRAPS}
    for host in SPEC.hosts:
        for arch in ('x86_64', 'aarch64'):
            filename = f'{host}-{arch}-symbols.stdout.log'
            path = selected_file(originals, receipt['build_logs'][filename], logs / filename)
            symbols = {fields[-1] for line in path.read_bytes().splitlines() if (fields := line.split())}
            expected = wrapped if host == PROBES else set()
            require(symbols & wrapped == expected,
                    f'SDK signal wrapper audit differs for {host} {arch}')
    return producer, artifacts, fixtures[MEMBER]


def program(probe):
    return PROBES if probe else PUBLIC


def argv(launcher, image, fixture, probe):
    return [*launcher, image, fixture, *([probe] if probe else [])]


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixture = verify_build(originals, build_ref, report['lineage'], lineage)
    if loader:
        for artifact in artifacts.values():
            artifact.chmod(artifact.stat().st_mode | 0o111)
    case_root = output / 'cases'
    case_root.mkdir()
    environment = node_environment()
    for name, (_, probe) in CASES.items():
        artifact = identity(artifacts[program(probe)])
        observed = observe(argv(loader, artifact['path'], '{fixture}', probe), fixture, {'stdio': 'regular-files'},
                           case_root / name, TIMEOUT, environment, OUTPUT_LIMIT)
        report['cases'][name] = dict(kind=CONTROLLED.get(probe, ORDINARY), artifact=artifact,
                                     sealed_fixture=identity(fixture), fixture=observed['fixture'],
                                     fixture_after=observed['fixture_after'], command=observed['command'])
    outcomes = replay(originals, report, report['lineage'], lineage, report['target'])
    all_results = [*outcomes['ordinary'].values(), *outcomes['controlled'].values()]
    report.update(status='pass' if all(result['status'] == 'pass' for result in all_results) else 'fail',
                  replay=outcomes)


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS, case_capture_paths, case_file_ids, case_preflights, same_actual_leaf

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native explicit SDK signals lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane['lineage']), originals.file(handoff_ref)),
            'SDK signals lane refers to a different supply receipt')
    producer, artifacts, fixture = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    require((lane['ci'] is None) == (producer['ci'] is None), 'SDK signals CI provenance differs')
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'SDK signals lane used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= CASES.keys(), 'Unexpected SDK signal case inventory')
    local = originals.path(str(directory))

    def inventory(name):
        cwd = directory / 'cases' / name
        paths = [*case_capture_paths(cwd, target), cwd / signals.FIXTURE]
        return case_file_ids(originals, directory, local, paths)

    def check(name):
        if name in cases:
            return preflight_case(originals, cases[name], name, directory, local, launcher, target)

    prepared, errors = case_preflights(CASES, inventory, check)
    groups = {'ordinary': {}, 'controlled': {}}
    for name, (expected, probe) in CASES.items():
        kind = CONTROLLED.get(probe, ORDINARY)
        group = groups['controlled' if probe else 'ordinary']
        outcome = group[name] = dict(kind=kind, status='not_run')
        if name not in cases:
            continue
        if name in errors:
            outcome.update(status='fail', reason=errors[name])
            continue
        try:
            row = cases[name]
            require(row['kind'] == kind, 'SDK signal publication / controlled probe identity differs')
            binary = program(probe)
            image = selected_file(originals, row['artifact'], native_build / ARTIFACTS / (binary + '.com'))
            sealed = selected_file(originals, row['sealed_fixture'], native_build / 'inputs' / MEMBER)
            require(same_actual_leaf(image, artifacts[binary]) and same_actual_leaf(sealed, fixture),
                    'SDK signal case used different audited image or sealed fixture bytes')
            raw = verify_case(originals, row, target, expected, *prepared[name])
            outcome.update(status='pass', raw=raw, observations=[item.decode('ascii') for item in expected])
        except CASE_REPLAY_ERRORS as error:
            outcome.update(status='fail', reason=str(error))
    return groups


def preflight_case(originals, row, name, directory, local, launcher, target):
    from m3_native_matrix import case_file, owned_directory, preflight_case_cleanup, preflight_complete_capture

    expected, probe = CASES[name]
    cwd = directory / 'cases' / name
    capture = cwd.with_name(name + '-capture')
    local_cwd = owned_directory(originals, directory, local, cwd)
    local_capture = owned_directory(originals, directory, local, capture)
    fixture = row['fixture']
    require(fixture == row['fixture_after'] and public_c.fingerprint(fixture) == public_c.fingerprint(row['sealed_fixture']),
            'SDK signal fixture differs from unchanged sealed bytes')
    case_file(originals, fixture, cwd / signals.FIXTURE, local_cwd / signals.FIXTURE, limit=64 * 1024, single_link=True)
    require({leaf.name for leaf in local_cwd.iterdir()} == {signals.FIXTURE}, 'Unexpected SDK signal side effect')
    command = row['command']
    require(command['argv'] == argv(launcher, row['artifact']['path'], fixture['path'], probe)
            and record_path(command['cwd']) == cwd and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == OUTPUT_LIMIT
            and type(command['pid']) is int and command['pid'] > 0,
            'SDK signal argv, cwd, exit, timeout, leader, or capture budget differs')
    verify_interval(command)
    require(set(command['logs']) == {'stdout', 'stderr'}, 'SDK signal raw stream inventory differs')
    preflight_complete_capture(command)
    raw = {'stdin': command['stdin'], **command['logs']}
    bounds = {'stdin': 0, 'stdout': sum(len(line) + 2 for line in expected), 'stderr': 0}
    paths = {}
    for stream, filename in STREAMS.items():
        ref, path = raw[stream], capture / filename
        require(record_path(ref['path']) == path and (stream == 'stdin' or command[stream + '_log'] == ref['path']),
                'SDK signal raw stream path differs')
        paths[stream] = case_file(originals, ref, path, local_capture / filename, limit=bounds[stream], single_link=True)
    preflight_case_cleanup(originals, command, target, capture, local_capture, single_link=True)
    return cwd, raw, paths


def verify_case(originals, row, target, expected, cwd, raw, paths):
    from m3_native_matrix import check_command, check_invocation

    originals.file(row['fixture'])
    command = row['command']
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, str(cwd))
    data = paths['stdout'].read_bytes()
    allowed = (b'\n'.join(expected) + b'\n', b'\r\n'.join(expected) + b'\r\n')
    require(data in allowed and not paths['stdin'].read_bytes() and not paths['stderr'].read_bytes(),
            'SDK signal owner, first cause or native retirement transcript differs')
    return raw
