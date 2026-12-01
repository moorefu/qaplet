#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and replay ordinary package-external Abort/EventTarget C cases."""
import os

import ape_helpers
from build_ape import audit, publish_ape, run as run_build_command
from input_lock import consumption_purpose
import m3_checkpoint_c as public_c
from sdk_link import link_portable
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'abort-c'
HOST = 'qaplet-node-abort'
SOURCE = 'host-node-abort.c'
FIXTURES = 'sdk/node-abort'
CASES = {
    '06-event-target-public-budget': ('listener-budget.mjs', ()),
    '06-timeout-public-owner': ('timeout-host.mjs', ('timeout',)),
    '06-signal-public-budget': ('signal-budget.mjs', ('signal',)),
    '06-shared-ee-et-budget': ('mixed-listener-budget.mjs', ('mixed',)),
    '06-stop-no-listeners': ('stop-host.mjs', ('stop',)),
    '06-close-pending': ('close-host.mjs', ('close',)),
    '06-default-hard-cap-isolation': ('default-isolation.mjs', ('defaults',)),
    '06-listener-exception-channel': ('listener-error-host.mjs', ('exception',)),
}
SPEC = public_c.PackageBuild(SCOPE, FIXTURES, tuple(fixture for fixture, _ in CASES.values()),
                            {HOST: (SOURCE, 'sdk_node_abort.c', ())}, 'abort_consumers')
SUCCESS = b'Node Abort public resources: per-object/shared limits, intrinsic errors, owner delivery and retired cleanup: pass\n'


def compile_consumer(args, report, directory, tree, helpers, sdk, work, output):
    here = work / HOST
    (here / 'tmp').mkdir(parents=True)
    environment = dict(os.environ, TMPDIR=str(here / 'tmp'), SOURCE_DATE_EPOCH='0', LC_ALL='C', TZ='UTC',
                       BUILDLOG=str(output / f'{HOST}.build-commands.log'))
    source, include, archive = sdk / SOURCE, sdk / 'include', sdk / 'lib/libqaplet.a'
    obj, ape = here / 'host.o', here / f'{HOST}.com'
    report[SPEC.consumers] = [dict(source=identity(source), archive=identity(archive),
                                   include_directories=[str(include)], private_headers=False, wrapped_symbols=[])]
    run_build_command(report, directory, HOST + '-compile',
                      [tree / 'bin/cosmocc', '-Os', '-D_GNU_SOURCE', '-I' + str(include), '-c', source, '-o', obj],
                      args.compile_timeout, here, environment)
    link_portable(args, report, directory, tree, helpers, HOST, [obj, archive], ape, here, environment)
    helper_source = ape_helpers.source_cache(args.helper_source_cache.resolve(),
                                             consumption_purpose('build', args.controlled_probe))
    publish_ape(here, output, HOST, helpers, helper_source)
    report['artifacts'].append(audit(args, report, directory, tree, HOST, output))


def build(args, producer, handoff_ref, handoff):
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, compile_consumer)


def verify_build(originals, build_ref, handoff_ref, handoff):
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = public_c.HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={},
                  host_logs=public_c.host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    artifact = artifacts[HOST]
    if loader:
        artifact.chmod(artifact.stat().st_mode | 0o111)
    case_dir = output / 'cases'
    case_dir.mkdir()
    for case_id, (fixture_file, mode) in CASES.items():
        fixture = fixtures[f'{FIXTURES}/{fixture_file}']
        argv = [*loader, artifact, fixture, *mode]
        report['cases'][case_id] = public_c.capture_case(case_dir, case_id, public_c.ORDINARY,
                                                        artifact, fixture, argv, SUCCESS.decode())
    results = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(status='pass' if all(result['status'] == 'pass' for result in results['ordinary'].values()) else 'fail',
                  replay=results)
    if report['status'] == 'fail':
        report['reason'] = 'One or more public Abort/EventTarget C cases failed raw evidence replay'


def replay(originals, lane, handoff_ref, handoff, target):
    require = public_c.require
    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native Abort/EventTarget public C lane')
    public_c.verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'Abort/EventTarget C native run used a different workflow supply')
    directory, native_build, launcher = public_c.native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= CASES.keys(), 'Unknown ordinary Abort/EventTarget C case')
    outcomes = {}
    used = set()
    for case_id, (fixture_file, mode) in CASES.items():
        outcome = outcomes[case_id] = {'kind': public_c.ORDINARY, 'status': 'not_run'}
        if case_id not in cases:
            continue
        row = cases[case_id]
        try:
            require(isinstance(row, dict), 'Abort/EventTarget C case must be an object')
            fixture_name = f'{FIXTURES}/{fixture_file}'
            artifact = public_c.selected_file(originals, row['artifact'], native_build / public_c.ARTIFACTS / (HOST + '.com'))
            fixture = public_c.selected_file(originals, row['fixture'], native_build / 'inputs' / fixture_name)
            require(artifact == artifacts[HOST] and fixture == fixtures[fixture_name],
                    'Abort/EventTarget C case used different audited image or sealed fixture bytes')
            argv = [*launcher, row['artifact']['path'], row['fixture']['path'], *mode]
            captures = public_c.case_captures(originals, row, public_c.ORDINARY, directory / 'cases' / case_id, argv, used)
            require(captures['stdout'] == SUCCESS, 'Abort/EventTarget C stdout differs from the completion receipt')
            outcome.update(status='pass', raw=row['raw'])
        except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            outcome.update(status='fail', reason=str(error))
            if isinstance(row, dict):
                outcome['raw'] = row.get('raw', {})
                if isinstance(row.get('reason'), str):
                    outcome['reported_reason'] = row['reason']
    return {'ordinary': outcomes}
