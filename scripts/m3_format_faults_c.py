#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and replay the sealed SDK's controlled C module-format faults."""
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from functools import partial
import os
from pathlib import Path
import shutil
import subprocess

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, TIMEOUT, PackageBuild, bound_leaf,
                             fingerprint, host_logs, native_launcher, record_path, require,
                             selected_file, verify_interval, verify_receipt_lineage)
from m3_format_c import OUTPUT_LIMIT, STREAMS, compile_consumer
from node_buffer_acceptance import node_environment
from node_oracle import supervised
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'format-faults-c'
FIXTURES = 'sdk/node-format'
DRIVER = 'scripts/sdk_node_format.py'
ALLOCATOR = 'controlled-scoped-allocator-null'
REALPATH = 'controlled-named-realpath-enomem'
STREAM_CLOSE = 'controlled-fclose-ownership-uncertain'
CANONICAL_CLOSE = 'controlled-win32-closehandle-ownership-uncertain'
ALLOCATION_HOST = 'qaplet-node-format-faults'
CLOSE_HOST = 'qaplet-node-format-close'
TARGET = 'fault-target.mjs'
PACKAGE = ('fault-package/package.json', 'fault-package/target.js')
ALLOCATED = b'format controlled allocation first cause: pass\n'
RECOVERED = b'format controlled OS ENOMEM recovery: pass\n'
RETAINED = b'format controlled close ownership retained: pass\n'
JUNCTION = 'canonical-link'
# Win32 mount-point reparse tag. POSIX readers also verify archived Windows evidence.
JUNCTION_TAG = 0xA0000003
JUNCTION_COMMAND = ('/d', '/c', 'mklink', '/J', JUNCTION, 'real')
JUNCTION_TIMEOUT = 10


@dataclass(frozen=True)
class Case:
    host: str
    mode: str
    kind: str
    entry: str
    companions: tuple
    stdout: bytes

    def files(self):
        if self.kind == CANONICAL_CLOSE:
            return {'entry.mjs': self.entry, 'real/' + TARGET: TARGET}
        return {name: name for name in (self.entry, *self.companions)}


CASES = {
    '12-c-allocation-calloc': Case(ALLOCATION_HOST, 'calloc', ALLOCATOR, 'host-allocation.mjs', (TARGET,), ALLOCATED),
    '12-c-allocation-malloc': Case(ALLOCATION_HOST, 'malloc', ALLOCATOR, 'host-promise-allocation.mjs', (), ALLOCATED),
    '12-c-allocation-realpath': Case(ALLOCATION_HOST, 'realpath', REALPATH, 'host-os-enomem.mjs', (TARGET,), RECOVERED),
    '12-c-close-package': Case(CLOSE_HOST, 'package', STREAM_CLOSE, 'host-close-package.mjs', PACKAGE, RETAINED),
    '12-c-close-source': Case(CLOSE_HOST, 'source', STREAM_CLOSE, 'host-close-source.mjs', (TARGET,), RETAINED),
    '12-c-close-canonical': Case(CLOSE_HOST, 'canonical', CANONICAL_CLOSE, 'host-close-canonical.mjs', (TARGET,), RETAINED),
}
SPEC = PackageBuild(SCOPE, FIXTURES, tuple(sorted({name for case in CASES.values() for name in case.files().values()})),
                    {ALLOCATION_HOST: ('node-format-faults.c', 'sdk_node_format_faults.c', ('calloc', 'realpath', 'malloc')),
                     CLOSE_HOST: ('node-format-close-faults.c', 'sdk_node_format_close_faults.c', ('fclose', 'CloseHandle'))},
                    'node_format_consumers')


def build(args, producer, handoff_ref, handoff):
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=DRIVER)


@contextmanager
def canonical_junction(row, here):
    link, target = here / JUNCTION, here / 'real'
    argv = [str(Path(os.environ['SystemRoot']) / 'System32/cmd.exe'), *JUNCTION_COMMAND]
    observation = row['junction'] = dict(argv=argv, cwd=str(here), logs={})
    try:
        result = subprocess.run(argv, cwd=here, capture_output=True, timeout=JUNCTION_TIMEOUT, check=False)
        observation['exit_code'] = result.returncode
        for stream in ('stdout', 'stderr'):
            raw = here / ('junction.' + stream)
            raw.write_bytes(getattr(result, stream))
            observation['logs'][stream] = identity(raw)
        require(result.returncode == 0, 'Actual Windows junction creation failed')
        resolved = link.resolve(strict=True)
        observation.update(tag=link.lstat().st_reparse_tag, resolves_to=str(resolved))
        require(observation['tag'] == JUNCTION_TAG and resolved == target.resolve(),
                'The Windows junction must target the owned fixture subdirectory')
        yield
    finally:
        if os.path.lexists(link) and link.lstat().st_reparse_tag == JUNCTION_TAG:
            link.rmdir()
        observation['removed'] = not os.path.lexists(link)


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    if loader:
        for artifact in artifacts.values():
            artifact.chmod(artifact.stat().st_mode | 0o111)
    environment = node_environment()
    for name, case in CASES.items():
        if case.kind == CANONICAL_CLOSE and report['target'] != 'win-x64':
            continue
        here = output / 'cases' / name
        here.mkdir(parents=True)
        artifact = identity(artifacts[case.host])
        row = report['cases'][name] = dict(kind=case.kind, artifact=artifact, fixtures={})
        for local_name, member in case.files().items():
            staged = here / local_name
            staged.parent.mkdir(exist_ok=True)
            shutil.copyfile(fixtures[f'{FIXTURES}/{member}'], staged)
            row['fixtures'][local_name] = identity(staged)
        entry = 'entry.mjs' if case.kind == CANONICAL_CLOSE else case.entry

        argv = [*loader, artifact['path'], case.mode, str(here / entry)]
        with canonical_junction(row, here) if case.kind == CANONICAL_CLOSE else nullcontext():
            row['command'] = supervised(argv, here, TIMEOUT, environment, OUTPUT_LIMIT, stdio='regular-files')
    results = replay(originals, report, report['lineage'], lineage, report['target'])
    passed = all(outcome['status'] == 'pass' for name, outcome in results['controlled'].items()
                 if CASES[name].kind != CANONICAL_CLOSE or report['target'] == 'win-x64')
    report.update(status='pass' if passed else 'fail', replay=results)


def verify_junction(originals, observation, here, local):
    argv = observation['argv']
    require(record_path(argv[0]).parts[-2:] == ('System32', 'cmd.exe') and argv[1:] == list(JUNCTION_COMMAND)
            and record_path(observation['cwd']) == here and observation['exit_code'] == 0,
            'Canonical close requires actual Windows junction creation')
    require(observation['tag'] == JUNCTION_TAG
            and record_path(observation['resolves_to']) == here / 'real' and observation['removed'] is True
            and not os.path.lexists(local / JUNCTION), 'Windows junction target or retirement differs')
    require(observation['logs'].keys() == {'stdout', 'stderr'}, 'Missing Windows junction creation streams')
    logs = {stream: selected_file(originals, ref, here / ('junction.' + stream))
            for stream, ref in observation['logs'].items()}
    require(logs['stdout'].stat().st_size <= 2048, 'Windows junction creation output exceeded its budget')
    stdout = logs['stdout'].read_bytes()
    require(b'canonical-link <<===>> real' in stdout and not logs['stderr'].stat().st_size,
            'Windows junction creation stdout or stderr differs')
    return tuple(logs.values())


def verify_case(originals, row, case, directory, name, launcher, target, used, fixtures, case_names):
    from m3_native_matrix import (check_command, check_invocation, distinct_file_ids, preflight_native_c_cleanup,
                                  same_actual_leaf)

    require(row['kind'] == case.kind, 'Format fault scope differs from the fixed controlled case')
    here = directory / 'cases' / name
    local = originals.path(str(directory)) / 'cases' / name
    capture = here.with_name(name + '-capture')
    local_capture = local.with_name(capture.name)
    require(same_actual_leaf(originals.path(str(here)), local)
            and same_actual_leaf(originals.path(str(capture)), local_capture),
            'Format fault case or capture directory was redirected')
    files = case.files()
    require(row['fixtures'].keys() == files.keys(), 'Format fault fixture inventory differs')
    staged = {}
    for name, member in files.items():
        path = selected_file(originals, row['fixtures'][name], here / name)
        require(same_actual_leaf(path, local / name) and not path.samefile(fixtures[f'{FIXTURES}/{member}'])
                and fingerprint(row['fixtures'][name]) == fingerprint(identity(fixtures[f'{FIXTURES}/{member}'])),
                'Staged format fault fixture differs from the sealed member or aliases it')
        staged[name] = path
    if case.kind == CANONICAL_CLOSE:
        fixture_paths = [*staged.values(), *verify_junction(originals, row['junction'], here, local)]
    else:
        require('junction' not in row, 'The format fault case does not use a Windows junction')
        fixture_paths = list(staged.values())
    entry = 'entry.mjs' if case.kind == CANONICAL_CLOSE else case.entry
    command = row['command']
    require(command['argv'] == [*launcher, row['artifact']['path'], case.mode, row['fixtures'][entry]['path']]
            and record_path(command['cwd']) == here and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and command['max_output_bytes'] == OUTPUT_LIMIT and type(command['pid']) is int and command['pid'] > 0,
            'Format fault invocation, timeout or exit differs')
    require(command['logs'].keys() == {'stdout', 'stderr'}, 'Missing format fault raw streams')
    raw = {'stdin': command['stdin'], **command['logs']}
    expected = {'stdin': b'', 'stdout': case.stdout, 'stderr': b''}
    captures = {}
    for stream, filename in STREAMS.items():
        path, info = bound_leaf(originals, raw[stream]['path'], capture / filename)
        require(record_path(raw[stream]['path']) == capture / filename and same_actual_leaf(path, local_capture / filename)
                and fingerprint(raw[stream])['size_bytes'] == info.st_size == len(expected[stream]),
                'Format fault raw stream path or byte length differs')
        captures[stream] = path
    verify_interval(command)
    cleanup = preflight_native_c_cleanup(originals, command, target, capture, local_capture, captures.values(), case_names)
    physical = distinct_file_ids([*captures.values(), *fixture_paths])
    require(used.isdisjoint(physical | cleanup) and physical.isdisjoint(cleanup),
            'Format fault evidence aliases another original')
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, command['cwd'])
    require({stream: path.read_bytes() for stream, path in captures.items()} == expected,
            'Format fault raw stdin, stdout or stderr differs')
    used.update(physical | cleanup)
    return raw


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import same_actual_leaf

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the controlled native Format fault C lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'Format fault C ran with a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= CASES.keys(), 'Unexpected Format fault C case')
    used, outcomes = set(), {}
    for name, case in CASES.items():
        outcome = outcomes[name] = {'kind': case.kind, 'status': 'not_run'}
        applicable = case.kind != CANONICAL_CLOSE or target == 'win-x64'
        if name not in cases:
            if not applicable:
                outcome['reason'] = 'Controlled CloseHandle refusal requires the Windows junction backend'
            continue
        try:
            require(applicable, 'Canonical close cannot be scored outside the Windows junction backend')
            row = cases[name]
            artifact = selected_file(originals, row['artifact'], native_build / ARTIFACTS / (case.host + '.com'))
            require(same_actual_leaf(artifact, artifacts[case.host]), 'Format fault case used a different audited Host')
            raw = verify_case(originals, row, case, directory, name, launcher, target, used, fixtures, cases)
            retained = case.kind in (STREAM_CLOSE, CANONICAL_CLOSE)
            outcome.update(status='pass', raw=raw, unknown_ownership_retained=retained,
                           native_cleanup_complete=not retained)
        except (AttributeError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            outcome.update(status='fail', reason=str(error))
    return {'controlled': outcomes}
