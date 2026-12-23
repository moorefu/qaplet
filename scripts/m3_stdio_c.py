#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run and replay the sealed public C standard-stream contracts."""
from dataclasses import dataclass
from functools import partial
import os
from pathlib import Path

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, PackageBuild, bound_leaf, fingerprint,
                             host_logs, native_launcher, record_path, require, selected_file, verify_interval,
                             verify_receipt_lineage)
from module_format import STREAMS, compile_consumer
from node_oracle import supervised
from sdk_node_stdio import EXPECTED, FAULT_NAME, INPUT, NAME
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'stdio-c'
FIXTURES = 'sdk/node-stdio'
OUTPUT_LIMIT = 65536
CWD_ANCHOR = 'case-cwd.txt'
DRIVER = 'scripts/sdk_node_stdio.py'
WRAPS = ('write', 'WriteFile')
FILE_FIXTURES = ('ignore.mjs', 'attach.mjs', 'exit.mjs', 'input.mjs')
SPEC = PackageBuild(SCOPE, FIXTURES, (*FILE_FIXTURES, 'held.mjs'),
                    {NAME: ('host-node-stdio.c', 'sdk_node_stdio.c', ()),
                     FAULT_NAME: ('host-node-stdio-faults.c', 'sdk_node_stdio_faults.c', WRAPS)},
                    'stdio_consumers')
REVIEWED_INPUTS = {
    'tests/native/sdk_node_stdio.c': '616d5be407169d0f444703fa5ee928a3305ca4f2b804e2ea269caa74f4c19d5a',
    'tests/native/sdk_node_stdio_faults.c': 'adc50774fcb90d9ebc68119090c1d45f636a61271b70a7bc0b62ef536468d699',
    'tests/fixtures/node-stdio/ignore.mjs': 'ae99b95022f920807190ce7a0b558bc844d264515582d995f5d318cbbdd446d4',
    'tests/fixtures/node-stdio/attach.mjs': '8a3d5235291d1870acff12ba30daf8a0a515eb7c7828776a6ab5def967812942',
    'tests/fixtures/node-stdio/exit.mjs': '24f9992d7ad209ec78faba5764626ee047e834854bd75fb6e058b999f3b41fec',
    'tests/fixtures/node-stdio/input.mjs': '2c47f2a54b4501cdf53d612718a2ff2df4141425fa7cf9642181683452380679',
    'tests/fixtures/node-stdio/held.mjs': 'a2e2b06e6d54e10c3338e8817be06cec0200ca88eb60c209b733df7f3ba5833d',
}


@dataclass(frozen=True)
class Route:
    host: str
    options: tuple
    fixtures: tuple
    stdout: bytes
    stdin: bytes = b''

    def arguments(self, loader, artifact, fixtures):
        return [*loader, artifact['path'], *self.options, *(ref['path'] for ref in fixtures)]


ROUTES = {
    'file-and-ignore': Route(NAME, (), FILE_FIXTURES, EXPECTED, INPUT),
    'borrowed-pipe': Route(NAME, ('--borrowed-pipe',), ('attach.mjs',),
                           b'borrowed stdout pipe bytes, Host reuse and flags verified; wrong-direction refused\n'),
    **{f'held-{mode}': Route(FAULT_NAME, (mode,), ('held.mjs',), b'held native output\n')
       for mode in ('close', 'stop')},
}
CASES = {
    '30-sdk-stdio': (ORDINARY, ('file-and-ignore', 'borrowed-pipe')),
    '30-controlled-held-close': ('controlled-held-close', ('held-close',)),
    '30-controlled-held-stop': ('controlled-held-stop', ('held-stop',)),
}


def review_inputs():
    for file, expected in REVIEWED_INPUTS.items():
        require(identity(ROOT / file)['sha256'] == expected, 'Stdio assertions changed: ' + file)


def build(args, producer, handoff_ref, handoff):
    review_inputs()
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    review_inputs()
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    producer, artifacts, fixtures = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=DRIVER)
    receipt = originals.read(build_ref)
    directory = supply / SCOPE / 'evidence'
    relevant = {'__wrap_' + symbol for symbol in WRAPS}
    for host, (_, _, wraps) in SPEC.hosts.items():
        for arch in ('x86_64', 'aarch64'):
            name = f'{host}-{arch}-symbols.stdout.log'
            symbols = selected_file(originals, receipt['build_logs'][name], directory / name).read_text(encoding='utf-8')
            defined = {words[-1] for line in symbols.splitlines() if (words := line.split())}
            require(defined & relevant == {'__wrap_' + symbol for symbol in wraps},
                    f'Stdio write gate symbol audit differs: {host} {arch}')
    return producer, artifacts, fixtures


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    for artifact in artifacts.values():
        if loader:
            artifact.chmod(artifact.stat().st_mode | 0o111)
    for case_id, (_, routes) in CASES.items():
        rows = report['cases'][case_id] = {}
        for name in routes:
            route = ROUTES[name]
            work = output / 'cases' / name
            work.mkdir(parents=True)
            (work / CWD_ANCHOR).touch(exist_ok=False)
            artifact = identity(artifacts[route.host])
            inputs = [identity(fixtures[f'{FIXTURES}/{fixture}']) for fixture in route.fixtures]
            command = supervised(route.arguments(loader, artifact, inputs), work, TIMEOUT, os.environ,
                                 OUTPUT_LIMIT, stdio='regular-files', stdin_bytes=route.stdin)
            rows[name] = dict(artifact=artifact, fixtures=inputs, command=command)
    results = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(status='pass' if all(row['status'] == 'pass' for row in results['contracts'].values()) else 'fail',
                  replay=results)


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native public C stdio lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'The stdio lane used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= CASES.keys(), 'Unexpected stdio case inventory')
    outcomes = {}
    for case_id, (kind, routes) in CASES.items():
        outcome = outcomes[case_id] = dict(kind=kind, status='not_run')
        if case_id not in cases:
            continue
        try:
            rows = cases[case_id]
            require(isinstance(rows, dict) and rows.keys() == set(routes), 'Incomplete stdio route inventory')
            raw = {}
            for name in routes:
                route, row = ROUTES[name], rows[name]
                verify_subjects(originals, row, route, native_build, artifacts, fixtures)
                raw[name] = verify_capture(originals, row, route, directory, name, launcher, target)
            outcome.update(status='pass', raw=raw)
        except CASE_REPLAY_ERRORS as error:
            outcome.update(status='fail', reason=str(error))
    return {'contracts': outcomes}


def verify_subjects(originals, row, route, build, artifacts, fixtures):
    host_path = build / ARTIFACTS / (route.host + '.com')
    require(selected_file(originals, row['artifact'], host_path) == artifacts[route.host],
            'Stdio case did not use its audited Host')
    require(isinstance(row['fixtures'], list) and len(row['fixtures']) == len(route.fixtures),
            'Stdio case fixture inventory differs')
    for ref, fixture in zip(row['fixtures'], route.fixtures, strict=True):
        member = f'{FIXTURES}/{fixture}'
        require(selected_file(originals, ref, build / 'inputs' / member) == fixtures[member],
                'Stdio case did not use its sealed fixture')


def require_single_link(info, path):
    require(info.st_ino > 0 and info.st_nlink == 1, f'Stdio original aliases another file: {path}')


def verify_capture(originals, row, route, directory, name, launcher, target):
    from m3_native_matrix import (DARWIN_CLEANUP_LOG_LIMIT, TARGETS, case_capture_paths, check_command, check_invocation,
                                  observed_leader_running_time, owned_directory, preflight_complete_capture,
                                  preflight_native_c_cleanup, same_actual_leaf)

    local = originals.path(str(directory.parent)) / directory.name
    work = directory / 'cases' / name
    capture = work.with_name(name + '-capture')
    local_work = owned_directory(originals, directory.parent, local.parent, work)
    local_capture = owned_directory(originals, directory.parent, local.parent, capture)
    _, anchor = bound_leaf(originals, str(work / CWD_ANCHOR), work / CWD_ANCHOR)
    require_single_link(anchor, work / CWD_ANCHOR)
    require(anchor.st_size == 0 and {path.name for path in local_work.iterdir()} == {CWD_ANCHOR},
            'Unexpected stdio case working files')
    require({path.name for path in local_capture.iterdir()} == {path.name for path in case_capture_paths(work, target)},
            'Unexpected stdio raw capture files')
    command = row['command']
    require(command['argv'] == route.arguments(launcher, row['artifact'], row['fixtures'])
            and record_path(command['cwd']) == work and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == OUTPUT_LIMIT,
            'Stdio command invocation, bounds or exit differs')
    require(type(command['pid']) is int and command['pid'] > 0 and command['product_cleanup_claimed'] is False,
            'Stdio command needs an observed leader and independent SDK cleanup')
    verify_interval(command)
    require(observed_leader_running_time(command) <= TIMEOUT, 'Stdio command exceeded its watchdog bounds')
    require(set(command['logs']) == {'stdout', 'stderr'}, 'Unexpected stdio stream inventory')
    raw = {'stdin': command['stdin'], **command['logs']}
    expected = {'stdin': route.stdin, 'stdout': route.stdout, 'stderr': b''}
    paths = {}
    for stream, filename in STREAMS.items():
        ref = raw[stream]
        subject = capture / filename
        require(record_path(ref['path']) == subject
                and (stream == 'stdin' or command[f'{stream}_log'] == ref['path']),
                f'Stdio {stream} capture path differs')
        path, info = bound_leaf(originals, ref['path'], subject)
        require(same_actual_leaf(path, local_capture / filename), f'Stdio {stream} capture was redirected')
        require_single_link(info, subject)
        require(fingerprint(ref)['size_bytes'] == info.st_size == len(expected[stream]), f'Stdio {stream} length differs')
        paths[stream] = path
    if TARGETS[target][0] == 'Darwin':
        for subject in list(case_capture_paths(work, target))[len(STREAMS):]:
            _, info = bound_leaf(originals, str(subject), subject)
            require_single_link(info, subject)
            require(info.st_size <= DARWIN_CLEANUP_LOG_LIMIT, 'Stdio Darwin cleanup capture exceeds its byte bound')
    preflight_native_c_cleanup(originals, command, target, capture, local_capture, paths.values(), ROUTES)
    preflight_complete_capture(command)
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files', 'stdin_bytes': route.stdin}, target, str(work))
    require(all(paths[stream].read_bytes() == data for stream, data in expected.items()),
            'Stdio original bytes differ from the expected host route')
    return raw
