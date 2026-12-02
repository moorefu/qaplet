#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay package-external Path/URL C ownership on the five native targets."""
import os
import re

import ape_helpers
from build_ape import audit, publish_ape, run as run_build_command
from input_lock import consumption_purpose
import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, capture_case, case_captures, host_logs,
                             native_launcher, require, selected_file, verify_receipt_lineage)
from sdk_link import link_portable
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'path-url-c'
HOST = 'qaplet-node-path-url'
FIXTURES = 'sdk/node-path-url'
SOURCE = 'host-node-path-url.c'
MODES = {f'08-c-{mode}': (mode, f'host-{mode}.mjs', HOST, ORDINARY, None)
         for mode in ('limits', 'native', 'isolation', 'pending', 'stop')}
SPEC = public_c.PackageBuild(SCOPE, FIXTURES, tuple(row[1] for row in MODES.values()),
                            {HOST: (SOURCE, 'sdk_node_path_url.c', ())}, 'path_url_consumers')
RETIREMENT = b'Path/URL public ownership and quiescent retirement: pass\n'
SNAPSHOT = re.compile(
    rb'Path/URL snapshot: engine_current=([0-9]{1,20}) engine_peak=([0-9]{1,20}) '
    rb'native_current=([0-9]{1,20}) native_peak=([0-9]{1,20}) '
    rb'heap_limit=([0-9]{1,20}) native_limit=([0-9]{1,20})\n'
    + re.escape(RETIREMENT)
)


def compile_consumer(args, report, directory, tree, helpers, sdk, work, output, *, spec=SPEC):
    helper_source = ape_helpers.source_cache(args.helper_source_cache.resolve(),
                                             consumption_purpose('build', args.controlled_probe))
    include, archive = sdk / 'include', sdk / 'lib/libqaplet.a'
    report[spec.consumers] = []
    for name, (source, _, wraps) in spec.hosts.items():
        here = work / name
        (here / 'tmp').mkdir(parents=True)
        environment = dict(os.environ, TMPDIR=str(here / 'tmp'), SOURCE_DATE_EPOCH='0', LC_ALL='C', TZ='UTC',
                           BUILDLOG=str(output / f'{name}.build-commands.log'))
        extras = [sdk / unit for unit, _ in spec.extra_sources.get(name, ())]
        units = [sdk / source, *extras]
        objects = [here / 'host.o', *(here / unit.with_suffix('.o').name for unit in extras)]
        consumer = dict(source=identity(units[0]), archive=identity(archive), include_directories=[str(include)],
                        private_headers=False, wrapped_symbols=list(wraps))
        if extras:
            consumer['extra_sources'] = [identity(unit) for unit in extras]
        report[spec.consumers].append(consumer)
        for unit, obj in zip(units, objects, strict=True):
            label = 'compile' if unit == units[0] else 'compile-' + unit.stem
            run_build_command(report, directory, name + '-' + label,
                              [tree / 'bin/cosmocc', '-Os', '-D_GNU_SOURCE', *spec.compile_defines.get(name, ()),
                               '-I' + str(include), '-c', unit, '-o', obj], args.compile_timeout, here, environment)
        libraries = (*(f'-Wl,--wrap={symbol}' for symbol in wraps), '-lm', '-lpthread')
        link_portable(args, report, directory, tree, helpers, name, [*objects, archive], here / f'{name}.com',
                      here, environment, libraries=libraries)
        publish_ape(here, output, name, helpers, helper_source)
        report['artifacts'].append(audit(args, report, directory, tree, name, output))


def build(args, producer, handoff_ref, handoff):
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, compile_consumer)


def verify_build(originals, build_ref, handoff_ref, handoff):
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)


def run(output, supply, loader, report, lineage, originals, *, spec=SPEC, modes=MODES,
        verify=verify_build, group='ordinary'):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / spec.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixtures = verify(originals, build_ref, report['lineage'], lineage)
    if loader:
        for artifact in artifacts.values():
            artifact.chmod(artifact.stat().st_mode | 0o111)
    case_dir = output / 'cases'
    case_dir.mkdir()
    for case_id, (mode, fixture_file, binary, kind, _) in modes.items():
        artifact = artifacts[binary]
        fixture = fixtures[f'{FIXTURES}/{fixture_file}']
        argv = [*loader, artifact, '--' + mode, fixture]
        # Public counters vary by host; replay validates the actual snapshot and retirement marker.
        report['cases'][case_id] = capture_case(case_dir, case_id, kind, artifact, fixture, argv, None)
    results = replay(originals, report, report['lineage'], lineage, report['target'], spec=spec, modes=modes,
                     verify=verify, group=group)
    report.update(status='pass' if all(case['status'] == 'pass' for case in results[group].values()) else 'fail',
                  replay=results)
    if report['status'] == 'fail':
        report['reason'] = 'One or more public Path/URL C cases failed raw evidence replay'


def replay(originals, lane, handoff_ref, handoff, target, *, spec=SPEC, modes=MODES, verify=None, group='ordinary'):
    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', spec.scope, target)
            and lane['formal_m3'] is False, 'Select the native Path/URL public C lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, fixtures = (verify or verify_build)(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'Path/URL C native run used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= modes.keys(), f'Unknown {group} Path/URL C case')
    outcomes = {}
    used = set()
    for case_id, (mode, fixture_file, binary, kind, required_heap) in modes.items():
        outcome = outcomes[case_id] = {'kind': kind, 'status': 'not_run'}
        if case_id not in cases:
            continue
        row = cases[case_id]
        try:
            require(isinstance(row, dict), 'Path/URL C case must be an object')
            fixture_file = f'{FIXTURES}/{fixture_file}'
            artifact = selected_file(originals, row['artifact'], native_build / ARTIFACTS / (binary + '.com'))
            fixture = selected_file(originals, row['fixture'], native_build / 'inputs' / fixture_file)
            require(artifact == artifacts[binary] and fixture == fixtures[fixture_file],
                    'Path/URL C case used different audited image or sealed fixture bytes')
            argv = [*launcher, row['artifact']['path'], '--' + mode, row['fixture']['path']]
            captures = case_captures(originals, row, kind, directory / 'cases' / case_id, argv, used)
            snapshot = SNAPSHOT.fullmatch(captures['stdout'])
            require(snapshot, 'Path/URL C stdout must contain the public snapshot and completed retirement')
            engine, engine_peak, native, native_peak, heap_limit, native_limit = map(int, snapshot.groups())
            require(0 < engine <= engine_peak <= heap_limit < 2**64 and
                    0 < native <= native_peak <= native_limit < 2**64,
                    'Path/URL C public snapshot violates its configured budget')
            require(required_heap is None or heap_limit == required_heap,
                    'Path/URL C snapshot differs from the fixed engine heap budget')
            require(mode != 'native' or native_limit - native < 524288,
                    'Path/URL C snapshot did not exercise the tight native headroom')
            outcome.update(status='pass', raw=row['raw'])
        except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            outcome.update(status='fail', reason=str(error))
            if isinstance(row, dict):
                outcome['raw'] = row.get('raw', {})
                if isinstance(row.get('reason'), str):
                    outcome['reported_reason'] = row['reason']
    return {group: outcomes}
