# SPDX-License-Identifier: MIT
"""Replay the sealed public C logical file ownership consumer in its full mode."""
from functools import partial

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, host_logs, native_launcher,
                             record_path, require, selected_file, verify_receipt_lineage)
from m3_files_c import FIXTURES, HOST, capture_graph, fixture_name
from module_format import OUTPUT_LIMIT, STREAMS, compile_consumer
from m3_sync_files import (WINDOWS_FILEMAP, WINDOWS_TARGET, owned_directory, preflight_capture, preflight_file)
from node_buffer_acceptance import node_environment
from node_oracle import supervised
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'sync-files-c'
CASE = '26-public-c'
MODES = ('open', 'cross', 'limits', 'directory-limits', 'metadata-work', 'traversal-limits', 'stop',
         'native-handles', 'native-storage', 'windows-open', 'windows-handles', 'windows-view',
         'windows-growth', 'windows-admission')
SPEC = public_c.PackageBuild(SCOPE, FIXTURES, tuple(f'host-{mode}.mjs' for mode in MODES),
                            {HOST: ('host-node-files.c', 'sdk_node_files.c', ())}, 'node_files_consumers')
OUTPUT = b'logical file ownership and retirement: pass\n'
DIRECTORIES = ('after', 'before', 'deep', 'deep/one', 'deep/one/two', 'items', 'names', 'wide')
EFFECTS = {
    'qaplet-fs-26-host.tmp': b'', 'qaplet-fs-26-other.tmp': b'', 'qaplet-fs-26-limits.tmp': b'12345678Z',
    'qaplet-fs-26-stop.tmp': b'safe', 'qaplet-fs-26-native-handles.tmp': b'safe',
    'qaplet-fs-26-native-storage.tmp': b'ok', 'items/a': b'', 'items/b': b'', 'names/abcd': b'',
    'before/file': b'abc', 'after/file': b'later',
}
WINDOWS_EFFECTS = {
    'quota-delete-on-close.tmp': b'existing payload', 'windows-quota.tmp': b'safe', 'single-empty.tmp': b'',
    'windows-view-quota.tmp': b'', 'blocker.tmp': b'safe', 'growth-quota.tmp': b'X',
    'reservation-blocker.tmp': b'safe',
}


def build(args, producer, handoff_ref, handoff):
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    image = artifacts[HOST]
    if loader:
        image.chmod(image.stat().st_mode | 0o111)
    here = output / 'cases' / CASE
    here.mkdir(parents=True)
    artifact = identity(image)
    inputs = {name: identity(path) for name, path in fixtures.items()}
    command = supervised([*loader, artifact['path'], inputs[fixture_name('open')]['path']], here,
                         TIMEOUT, node_environment(), OUTPUT_LIMIT, stdio='regular-files')
    row = report['cases'][CASE] = dict(artifact=artifact, fixtures=inputs, command=command)
    if command['exit_code'] == 0:
        row['graph'] = capture_graph(here)
    outcomes = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(status=outcomes['ordinary'][CASE]['status'], replay=outcomes)


def graph_files(originals, graph, local, here, target, physical):
    from m3_native_matrix import mutation_tree_entries, mutation_zip_bytes

    loose = mutation_tree_entries(local)
    actual = {name for name in loose if not name.endswith('/')}
    survivors = {name for name in actual if name.startswith('wide/')}
    require(len(survivors) == 4 and survivors <= {f'wide/item{i}' for i in range(6)},
            'The traversal budget did not leave four original files')
    expected = {**EFFECTS, **dict.fromkeys(survivors, b'')}
    if target == 'win-x64':
        expected.update(WINDOWS_EFFECTS)
    entries = {**expected, **dict.fromkeys((name + '/' for name in DIRECTORIES), b'')}
    require(graph['directories'] == list(DIRECTORIES) and actual == expected.keys() == graph['files'].keys()
            and loose.keys() <= entries.keys(), 'The public C filesystem effect inventory differs')
    tree_bytes = mutation_zip_bytes(entries)
    tree = here.with_name(here.name + '-tree.zip')
    tree_ref = graph['tree']
    leaves = [(tree_ref, tree, local.with_name(tree.name), tree_bytes)]
    leaves.extend((graph['files'][name], here / name, loose[name], contents) for name, contents in expected.items())
    for ref, recorded, leaf, contents in leaves:
        file_id = preflight_file(originals, ref, recorded, leaf, len(contents), exact=len(contents))
        require(file_id not in physical, 'Public C filesystem effects alias a capture or another effect')
        physical.add(file_id)
    return leaves


def verify_case(originals, row, directory, launcher, target, native_build, image, fixtures):
    from m3_native_matrix import check_command, check_invocation

    expected_artifact = native_build / ARTIFACTS / f'{HOST}.com'
    require(selected_file(originals, row['artifact'], expected_artifact) == image,
            'The full case did not use the audited Ubuntu filesystem Host')
    require(row['fixtures'].keys() == fixtures.keys(), 'The full case fixture inventory differs')
    for name, path in fixtures.items():
        require(selected_file(originals, row['fixtures'][name], native_build / 'inputs' / name) == path,
                'The full case did not use its sealed filesystem fixture: ' + name)
    cases = directory / 'cases'
    local_cases = owned_directory(originals, cases, originals.path(str(directory)) / 'cases')
    here = cases / CASE
    local = owned_directory(originals, here, local_cases / CASE)
    command = row['command']
    require(command['argv'] == [*launcher, row['artifact']['path'], row['fixtures'][fixture_name('open')]['path']]
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == OUTPUT_LIMIT,
            'The full filesystem C arguments or execution bounds differ')
    refs, physical = preflight_capture(originals, command, target, here, local, OUTPUT_LIMIT)
    files = graph_files(originals, row['graph'], local, here, target, physical) if command['exit_code'] == 0 else ()
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, command['cwd'])
    require(command['exit_code'] == 0, f'Public C filesystem consumer exited {command["exit_code"]}')
    expected = {'stdin': b'', 'stdout': OUTPUT, 'stderr': b''}
    require(all(originals.file(refs[stream]).read_bytes() == body for stream, body in expected.items()),
            'The full filesystem C success marker or regular streams differ')
    for ref, _, _, contents in files:
        require(originals.file(ref).read_bytes() == contents, 'The full filesystem C side-effect bytes differ')
    return refs


def replay(originals, lane, handoff_ref, handoff, target):
    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the full native public C filesystem lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    require(lane['ci'] is None or (lane['ci']['commit'] == handoff['source']
                                   and lane['ci']['run_id'] == producer['ci']['run_id']),
            'The full filesystem C case used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= {CASE}, 'Unexpected full filesystem C case inventory')
    outcome = dict(kind=ORDINARY, status='not_run')
    if CASE in cases:
        row = cases[CASE]
        try:
            raw = verify_case(originals, row, directory, launcher, target, native_build, artifacts[HOST], fixtures)
            outcome.update(status='pass', raw=raw, graph=row['graph'])
        except (AttributeError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            outcome.update(status='fail', reason=str(error))
    outcomes = {CASE: outcome}
    if target == WINDOWS_TARGET:
        # The sealed C program checks the public handle snapshots and close/quiesce/destroy
        # before emitting its marker. The verified graph includes the view-limit and growth effects.
        mapped = outcomes[WINDOWS_FILEMAP] = dict(outcome)
        if mapped['status'] == 'pass':
            mapped['fixtures'] = {fixture_name(mode): row['fixtures'][fixture_name(mode)]
                                  for mode in MODES if mode.startswith('windows-')}
    return {'ordinary': outcomes}
