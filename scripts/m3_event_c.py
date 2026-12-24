#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run and independently replay the sealed EventEmitter C examples."""
from dataclasses import dataclass
from functools import partial
from pathlib import Path
import re

import m3_checkpoint_c as public_c
from sdk_node_events import GC_FLAGS, GC_HOST, GC_MARKER, GC_SCOPE, GC_SOURCE, GC_WRAPS, LISTENER_HOST
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, PackageBuild, host_logs,
                             native_launcher, record_path, require, selected_file, verify_receipt_lineage)
from module_format import compile_consumer
from m3_process_diagnostics import RETIREMENT_MARKER, preflight_command, verify_command
from m3_process_view_c import OUTPUT_LIMIT
from node_buffer_acceptance import node_environment
from node_oracle import supervised
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = 'sdk/modules'
DRIVER = 'scripts/sdk_node_events.py'
WARNING_PREFIX = b'MaxListenersExceededWarning: '
WARNING_LINE = re.compile(WARNING_PREFIX + rb'[^\r\n]+\n')
CONTROLLED = 'controlled-tls-helper-exit'
LISTENERS = '05-sdk-listeners'
RETIREMENT = '05-warning-retirement'
RETIREMENT_HOST = 'qaplet-warning-retirement'

REVIEWED_SOURCES = {
    'sdk_node_events.c': '728b1ee257aa7112262a87a1c285600f81595b56a2e12ebe179497e769378c15',
    'sdk_node_events_gc.c': '2693c0bd8438a312f0a7a6340ae1c96be57c3ca28035646ba5d431ec1bbed9da',
    'sdk_node_warning_retirement.c': '5048535943678de1072535660867670c74770261659bd2a0760ebb2ee619cb80',
}
REVIEWED_FIXTURES = {
    'default-limits': 'b4d28443d0862c03386054e7369d413089629b36123c3582362c71629478f2d1',
    'failed': '298e6a93396ad547158dc00bfd763435fb00181107106a2297a4a4576e366f8b',
    'gc': '41b0b2cfbdebc9683bf9620d9e0f35ea14155a7d0ad87192201028ffc897a3b6',
    'limits': '638c0fdb9c8f4aeb81942a810d9c24596ab21286fb0caa798ac99679c1169a63',
    'once-notifications': '0183c2928c69fecc88a79a5a973fcebce74e836ae482f7d2523f8d57ff6ed78b',
    'remove-all-accounting': '6d56cb18e820fe4457693b0840bb1d37edd3b5de26920fd9375709d32bcc68f5',
    'remove-all-reentry': '78767d467c73a749e87ef78532fb65395f345ac7ace488fef373704aef515a58',
    'remove-all-three': '58b7e55468a322c120635c9f3e34c37553960219c3ab362e452266fd486657e3',
    'stop': '7a66f66487a7c62a72b81288eecbc7f403e9fb3f1e8758bee6bc00159419bfd0',
    'warning-busy': '8beffc6e50e83bf3743e31d60a37ff7591e2cba1a3792ab8b6d3218fa54f6065',
    'warning-data': '2805e54ad380d210664c45d0b982fa1ad92fe910ffe3a6fac0c5eb222eee9a0a',
    'warning-native': '95b1080733f9a655779f91e8cda55012d753d69927e06e63bdcb43d3df2be973',
    'warning-room': '74123fd73791f5770148b6035d467696ab80c8474c95f6bdba2933251ab85857',
    'warning': 'be5bdb5849be5b1f85114614dd684dcc7a4b091f80dd6b0c613f4d601b4c3428',
}


@dataclass(frozen=True)
class EventCase:
    fixture: str
    mode: str | None
    kind: str = ORDINARY
    stdout_prefixes: tuple = (b'',)
    stderr_prefix: bytes = b''
    warnings: int = 0  # -1 means one or more, with the count depending on the actual resource budget.
    target: str | None = None
    companions: tuple = ()
    host: str = LISTENER_HOST

    @property
    def members(self):
        return tuple(f'{FIXTURES}/node-events-{name}.mjs' for name in (self.fixture, *self.companions))

    def arguments(self, launcher, row):
        options = ['--' + self.mode] if self.mode else []
        return [*launcher, row['artifact']['path'], *options, row['fixture']['path']]

    @property
    def stdout(self):
        if self.kind == CONTROLLED:
            return (RETIREMENT_MARKER,)
        if self.kind == GC_SCOPE:
            return (GC_MARKER,)
        marker = (
            f'EventEmitter public C --{self.mode}: listener quota, first cause, no cleanup callbacks, '
            'quiescent destruction: pass\n').encode('ascii')
        return tuple(prefix + marker for prefix in self.stdout_prefixes)

    def verify_streams(self, streams):
        require(streams['stdin'] == b'' and streams['stdout'] in self.stdout,
                'Raw EventEmitter completion and retirement marker differs')
        stderr = streams['stderr']
        require(stderr.startswith(self.stderr_prefix), 'Held standard-stream byte differs')
        stderr = stderr[len(self.stderr_prefix):]
        warnings = WARNING_LINE.findall(stderr)
        require(b''.join(warnings) == stderr
                and (bool(warnings) if self.warnings == -1 else len(warnings) == self.warnings),
                'Raw EventEmitter warning category, framing or count differs')


@dataclass(frozen=True)
class EventLane:
    spec: PackageBuild
    contract: str
    cases: dict
    kind: str = 'external-public-sdk'

    @property
    def scope(self):
        return self.spec.scope

    def reviewed_inputs(self):
        for name in set(self.spec.input_sources().values()):
            if name.startswith('tests/native/'):
                source = ROOT / name
                require(identity(source)['sha256'] == REVIEWED_SOURCES[source.name],
                        f'Reviewed EventEmitter Host input changed: {source.name}')
        for case in self.cases.values():
            for name, member in zip((case.fixture, *case.companions), case.members, strict=True):
                fixture = ROOT / 'tests/fixtures' / Path(member).relative_to('sdk')
                require(identity(fixture)['sha256'] == REVIEWED_FIXTURES[name],
                        f'Reviewed EventEmitter fixture changed: {fixture.name}')

    def build(self, args, producer, handoff_ref, handoff):
        self.reviewed_inputs()
        spec = self.spec
        return public_c.build(args, producer, handoff_ref, handoff, spec, partial(compile_consumer, spec=spec))

    def verify_build(self, originals, build_ref, handoff_ref, handoff):
        self.reviewed_inputs()
        supply = record_path(handoff['supplier']['path']).parent.parent
        selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
        selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
        return public_c.verify_build(originals, build_ref, handoff_ref, handoff, self.spec, driver=DRIVER)

    def applicable(self, target):
        return {name: case for name, case in self.cases.items() if case.target in (None, target)}

    def run(self, output, supply, loader, report, lineage, originals, *, selected=None):
        report['host']['measurement'] = HOST_MEASUREMENT
        build_ref = identity(supply / self.spec.receipt)
        report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
        _, artifacts, fixtures = self.verify_build(originals, build_ref, report['lineage'], lineage)
        if loader:
            for artifact in artifacts.values():
                artifact.chmod(artifact.stat().st_mode | 0o111)
        artifact_refs = {host: identity(artifact) for host, artifact in artifacts.items()}
        environment = node_environment()
        for name, case in self.applicable(report['target']).items():
            if selected is not None and name not in selected:
                continue
            here = output / 'cases' / name
            here.mkdir(parents=True)
            # The native CI transports archive only files.
            (here / 'case-cwd.txt').write_bytes(b'EventEmitter C working directory.\n')
            fixture, *companions = [identity(fixtures[member]) for member in case.members]
            row = dict(kind=case.kind, artifact=artifact_refs[case.host], fixture=fixture, companions=companions)
            row['command'] = supervised(case.arguments(loader, row), here, TIMEOUT, environment,
                                        OUTPUT_LIMIT, stdio='regular-files')
            report['cases'][name] = row
        outcomes = self.replay(originals, report, report['lineage'], lineage, report['target'], selected=selected)
        status = outcomes['contracts'][self.contract]['status']
        report.update(status='pass' if status == 'pass' else 'fail', replay=outcomes)

    def replay(self, originals, lane, handoff_ref, handoff, target, *, selected=None):
        from m3_native_matrix import (CASE_REPLAY_ERRORS, Originals, case_capture_paths, case_file_ids,
                                      case_preflights, observed_leader_running_time, owned_directory)

        require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', self.scope, target)
                and lane['formal_m3'] is False, 'Select the matching native EventEmitter lane')
        verify_receipt_lineage(lane, handoff_ref, handoff)
        producer, artifacts, fixtures = self.verify_build(originals, lane['build'], handoff_ref, handoff)
        check_ci_commit(producer, lane)
        if lane['ci'] is not None:
            require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                    'EventEmitter lane ran with a different workflow supply')
        directory, build_root, launcher = native_launcher(originals, lane, handoff, target)
        local = originals.path(str(directory))
        cases, recorded = self.applicable(target), lane['cases']
        if selected is not None:
            cases = {name: cases[name] for name in selected}
        require(isinstance(recorded, dict) and recorded.keys() <= cases.keys(), 'Unexpected EventEmitter case inventory')

        inventory_reader = Originals([f'{directory}={local}'])

        def inventory(name):
            here = directory / 'cases' / name
            return case_file_ids(inventory_reader, directory, local, case_capture_paths(here, target))

        def preflight(name):
            if name not in recorded:
                return None
            row, case, here = recorded[name], cases[name], directory / 'cases' / name
            require(row['kind'] == case.kind, 'EventEmitter case scope differs')
            command = row['command']
            require(observed_leader_running_time(command) <= TIMEOUT and
                    command['leader_observation']['exited_by_seconds'] > 0,
                    'EventEmitter case ran outside the watchdog bound')
            owned_directory(originals, directory, local, here)
            return preflight_command(originals, command, directory, local, here, target,
                                     case.arguments(launcher, row), 0,
                                     {'stdin': 0, 'stdout': max(map(len, case.stdout)), 'stderr': OUTPUT_LIMIT if case.warnings else 0})

        prepared, errors = case_preflights(cases, inventory, preflight)
        outcomes = {}
        for name, case in cases.items():
            outcome = outcomes[name] = dict(kind=case.kind, status='not_run')
            if name not in recorded:
                continue
            try:
                require(name not in errors, errors.get(name))
                row, raw, here = recorded[name], prepared[name], directory / 'cases' / name
                artifact = selected_file(originals, row['artifact'], build_root / ARTIFACTS / (case.host + '.com'))
                require(artifact == artifacts[case.host], 'EventEmitter used a different audited Host')
                for ref, member in zip((row['fixture'], *row['companions']), case.members, strict=True):
                    fixture = selected_file(originals, ref, build_root / 'inputs' / member)
                    require(fixture == fixtures[member], 'EventEmitter used a different sealed fixture')
                case.verify_streams(verify_command(originals, row['command'], here, target, raw))
                outcome.update(status='pass', raw=raw)
            except CASE_REPLAY_ERRORS as error:
                outcome.update(status='fail', reason=str(error))

        statuses = {row['status'] for row in outcomes.values()}
        status = 'fail' if 'fail' in statuses else 'not_run' if 'not_run' in statuses else 'pass'
        return {'contracts': {self.contract: {'status': status, 'kind': self.kind,
                                             'observations': outcomes}}}


def event_lane(scope, contract, cases, hosts, *, kind='external-public-sdk', **build_options):
    fixtures = tuple(dict.fromkeys(Path(member).name for case in cases.values() for member in case.members))
    spec = PackageBuild(scope, FIXTURES, fixtures, hosts, 'event_consumers', **build_options)
    return EventLane(spec, contract, cases, kind)


SDK_LISTENERS = event_lane(
    'event-listeners-c', LISTENERS,
    {case.mode: case for case in (
        EventCase('limits', 'limits'),
        EventCase('default-limits', 'default'),
        EventCase('stop', 'stop'),
        EventCase('failed', 'failed', 'engine-allocation-limit'),
        EventCase('gc', 'gc', GC_SCOPE, host=GC_HOST),
        EventCase('remove-all-accounting', 'remove-all',
                  companions=('remove-all-reentry', 'remove-all-three', 'once-notifications')),
        EventCase('warning-native', 'warning-native', warnings=-1),
        EventCase('warning-data', 'warning-data', warnings=-1),
        # The occupied write can reach stdout before natural cleanup cancels it.
        EventCase('warning-room', 'warning-operation', stdout_prefixes=(b'', b'X')),
        EventCase('warning-busy', 'warning-busy', stderr_prefix=b'W', warnings=1),
        EventCase('warning-room', 'warning-handles', target='win-x64'),
    )},
    {LISTENER_HOST: ('host-node-events.c', 'sdk_node_events.c', ()),
     GC_HOST: ('host-node-events.c', 'sdk_node_events.c', GC_WRAPS)},
    compile_defines={GC_HOST: GC_FLAGS},
    extra_sources={GC_HOST: ((GC_SOURCE, 'sdk_node_events_gc.c'),)},
)
WARNING_RETIREMENT = event_lane(
    'event-warning-retirement', RETIREMENT,
    {'helper-exit': EventCase('warning', None, CONTROLLED, warnings=1, host=RETIREMENT_HOST)},
    {RETIREMENT_HOST: ('node-warning-retirement.c', 'sdk_node_warning_retirement.c', ('pthread_create',))},
    kind=CONTROLLED,
)
