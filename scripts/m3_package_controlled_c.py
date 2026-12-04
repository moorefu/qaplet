# SPDX-License-Identifier: MIT
"""Build and replay the sealed public C package resolver allocation fault."""
from functools import partial
import re

import m3_checkpoint_c as public_c
import m3_package_c as package
from node_buffer_acceptance import node_environment
from node_oracle import supervised
from sdk import digest
from sdk_node_package import FAULT_HOST, compile_host
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'package-controlled-c'
CASE = '13-c-fault'
MODE = 'fault'
KIND = 'controlled-native-allocation'
SPEC = public_c.PackageBuild(
    SCOPE, package.FIXTURES, package.SPEC.fixture_files,
    {FAULT_HOST: (package.SOURCE, package.SOURCE_REPO, ('calloc',))},
    package.SPEC.consumers, {FAULT_HOST: ('-DPACKAGE_ALLOCATOR_PROBE',)},
)
FIXTURE_DIRECTORIES = ['fixture-history', 'node_modules', 'node_modules/one', 'node_modules/two']
FIXTURE_FILES = {
    'package.json', 'plain.mjs', 'entry.cjs', 'node_modules/one/package.json', 'node_modules/one/a.cjs',
    'node_modules/two/package.json', 'node_modules/two/a.cjs', 'fixture-history/writes.jsonl',
    *(f'fixture-history/{ordinal:04d}.bin' for ordinal in range(7)),
}
# Final files and exact ordered write journal, confirmed by the sealed Host on Ubuntu and Windows.
FIXTURE_DIGEST = 'e96ffcce36bffe461e0f42af49a2e263d22d57cf0fbad47c4ab9358d187d45df'
FIXTURE_FILE_LIMIT = 1024
require = public_c.require


def build(args, producer, handoff_ref, handoff):
    package.reviewed_source()
    compiler = partial(compile_host, name=FAULT_HOST, probe=True, boundary={'wrapped_symbols': ['calloc']})
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, compiler)


def verify_build(originals, build_ref, handoff_ref, handoff):
    from m3_native_matrix import same_actual_leaf

    package.reviewed_source()
    supply = public_c.record_path(handoff['supplier']['path']).parent.parent
    for key, member in (('supplier', 'sdk/build.json'), ('archive', 'sdk/artifacts/qaplet-sdk.zip')):
        public_c.selected_file(originals, handoff[key], supply / member)
    producer, artifacts, _ = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC,
                                                     driver=package.DRIVER)
    receipt = originals.read(build_ref)
    require(same_actual_leaf(originals.file(receipt['lineage']), originals.file(handoff_ref)),
            'Controlled package build refers to a different supply receipt')
    evidence = supply / SCOPE / 'evidence'
    for arch in ('x86_64', 'aarch64'):
        filename = f'{FAULT_HOST}-{arch}-symbols.stdout.log'
        symbols = public_c.selected_file(originals, receipt['build_logs'][filename], evidence / filename)
        require(re.search(rb'(?m)^[0-9a-fA-F]+ [Tt] __wrap_calloc$', symbols.read_bytes()),
                f'Audited controlled package Host is missing __wrap_calloc on {arch}')
    return producer, artifacts[FAULT_HOST]


def run(output, supply, loader, report, handoff, originals):
    report['host']['measurement'] = public_c.HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={},
                  host_logs=public_c.host_logs(report['commands']))
    _, image = verify_build(originals, build_ref, report['lineage'], handoff)
    if loader:
        image.chmod(image.stat().st_mode | 0o111)
    here = output / 'cases' / MODE
    here.mkdir(parents=True)
    artifact = identity(image)
    argv = [*loader, artifact['path'], MODE, str(supply / SCOPE / 'inputs' / package.FIXTURES), str(here)]
    environment = node_environment()
    environment.pop(package.HOST_ENVIRONMENT_KEY, None)
    command = supervised(argv, here, public_c.TIMEOUT, environment, package.OUTPUT_LIMIT, stdio='regular-files')
    report['cases'][CASE] = dict(kind=KIND, artifact=artifact, command=command, graph=package.fixture_graph(here))
    results = replay(originals, report, report['lineage'], handoff, report['target'])
    report.update(status=results['controlled'][CASE]['status'], replay=results)


def verify_fixture(originals, graph, directory, local, here):
    from m3_native_matrix import case_file, owned_directory

    require(graph['directories'] == FIXTURE_DIRECTORIES and graph['files'].keys() == FIXTURE_FILES,
            'Controlled package fixture inventory differs')
    directories = {here, *(here / name for name in FIXTURE_DIRECTORIES)}
    members = directories | {here / name for name in FIXTURE_FILES}
    owned = {path: owned_directory(originals, directory, local, path) for path in directories}
    for path, physical in owned.items():
        require({child.name for child in physical.iterdir()} == {p.name for p in members if p.parent == path},
                'Controlled package fixture has unexpected or missing originals')
    for name, ref in graph['files'].items():
        path = here / name
        case_file(originals, ref, path, owned[path.parent] / path.name, limit=FIXTURE_FILE_LIMIT, single_link=True)
    observed = {'directories': FIXTURE_DIRECTORIES,
                'files': {name: public_c.fingerprint(ref) for name, ref in graph['files'].items()}}
    require(digest(observed) == FIXTURE_DIGEST, 'Controlled package fixture graph differs from the reviewed execution')
    for ref in graph['files'].values():
        originals.file(ref)


def verify_case(originals, row, directory, native_build, launcher, target):
    from m3_native_matrix import (case_capture_paths, case_file, check_command, check_invocation, owned_directory,
                                  preflight_case_cleanup, preflight_complete_capture, verify_bounded_leader_exit)

    local = originals.path(str(directory))
    here = directory / 'cases' / MODE
    capture = here.with_name(MODE + '-capture')
    raw = owned_directory(originals, directory, local, capture)
    require({path.name for path in raw.iterdir()} == {path.name for path in case_capture_paths(here, target)},
            'Unexpected controlled package capture inventory')
    command = row['command']
    argv = command['argv']
    require(argv == [*launcher, row['artifact']['path'], MODE, argv[-2], command['cwd']]
            and public_c.record_path(argv[-2]) == native_build / 'inputs' / package.FIXTURES
            and public_c.record_path(command['cwd']) == here
            and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['pid']) is int and command['pid'] > 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == public_c.TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == package.OUTPUT_LIMIT,
            'Controlled package invocation, bounds or exit differs')
    verify_bounded_leader_exit(command, 'Controlled package Host')
    require(command['logs'].keys() == {'stdout', 'stderr'}, 'Unexpected controlled package stream inventory')
    preflight_complete_capture(command)
    refs = {'stdin': command['stdin'], **command['logs']}
    expected = {'stdin': b'', 'stdout': package.SUCCESS, 'stderr': b''}
    for stream, filename in package.STREAMS.items():
        case_file(originals, refs[stream], capture / filename, raw / filename,
                  limit=len(expected[stream]), single_link=True)
    preflight_case_cleanup(originals, command, target, capture, raw, single_link=True)
    verify_fixture(originals, row['graph'], directory, local, here)
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, command['cwd'])
    require({name: originals.file(ref).read_bytes() for name, ref in refs.items()} == expected,
            'Controlled package public assertion marker or streams differ')
    return refs


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS, same_actual_leaf

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False and lane['host']['measurement'] == public_c.HOST_MEASUREMENT,
            'Select the native controlled package C lane')
    public_c.verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane['lineage']), originals.file(handoff_ref)),
            'Controlled package run refers to a different supply receipt')
    producer, image = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    require((lane['ci'] is None) == (producer['ci'] is None), 'Controlled package CI provenance differs')
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'Controlled package run used a different workflow supply')
    directory, native_build, launcher = public_c.native_launcher(originals, lane, handoff, target)
    rows = lane['cases']
    require(isinstance(rows, dict) and rows.keys() <= {CASE}, 'Unexpected controlled package case inventory')
    outcome = dict(kind=KIND, status='not_run')
    if CASE in rows:
        try:
            row = rows[CASE]
            require(row['kind'] == KIND, 'Controlled package case evidence kind differs')
            expected = native_build / public_c.ARTIFACTS / (FAULT_HOST + '.com')
            require(public_c.selected_file(originals, row['artifact'], expected) == image,
                    'Controlled package case did not use the audited fault Host')
            raw = verify_case(originals, row, directory, native_build, launcher, target)
            outcome.update(status='pass', raw=raw, graph=row['graph'], first_cause='QAPLET_MEMORY_LIMIT',
                           core_lifecycle='FAILED', native_cleanup_complete=True)
        except CASE_REPLAY_ERRORS as error:
            outcome.update(status='fail', reason=str(error))
    return {'controlled': {CASE: outcome}}
