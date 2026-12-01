#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and replay the ordinary package-external C filesystem contracts."""
from functools import partial
from pathlib import Path

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, fingerprint, host_logs,
                             native_launcher, record_path, require, selected_file, verify_interval,
                             verify_receipt_lineage)
from m3_format_c import OUTPUT_LIMIT, STREAMS, compile_consumer
from m3_package_c import checked_file
from node_buffer_acceptance import node_environment
from node_oracle import supervised
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'files-c'
HOST = 'qaplet-node-files'
FIXTURES = 'sdk/node-fs'
CASES = {
    '28-directory-c-limits': 'directory-limits',
    '28-metadata-work-c': 'metadata-work',
    '28-traversal-limits-c': 'traversal-limits',
}
SPEC = public_c.PackageBuild(SCOPE, FIXTURES, tuple(f'host-{mode}.mjs' for mode in CASES.values()),
                            {HOST: ('host-node-files.c', 'sdk_node_files.c', ())}, 'node_files_consumers')
# The case graphs below describe the effects of these reviewed fixtures.
REVIEWED_SOURCES = {
    'tests/native/sdk_node_files.c': '12b0c9cadceee5fd10b1464ddec11d01ff79964ec9f481aadc7fd566a9794ef6',
    'tests/fixtures/node-fs/host-directory-limits.mjs': '2ee2b61835dcda64468c56eae4b88372e11dd70db0047f937efaafd17f32970d',
    'tests/fixtures/node-fs/host-metadata-work.mjs': '2744ae79153574dfa2cb8abb21cfe4ebbb8b0abcd208ea84b4af4d656624a40e',
    'tests/fixtures/node-fs/host-traversal-limits.mjs': '14af8048fe04d811fc9569494b0ac8d26f33c17c9c2c1eeb5d47792ed4d2ae8e',
}


def reviewed_sources():
    for path, digest in REVIEWED_SOURCES.items():
        require(identity(ROOT / path)['sha256'] == digest,
                f'Filesystem C source changed since its case graph was reviewed: {path}')


def build(args, producer, handoff_ref, handoff):
    reviewed_sources()
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    reviewed_sources()
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    producer, artifacts, fixtures = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)
    return producer, artifacts[HOST], fixtures


def fixture_name(mode):
    return f'{FIXTURES}/host-{mode}.mjs'


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, image, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    if loader:
        image.chmod(image.stat().st_mode | 0o111)
    environment = node_environment()
    for name, mode in CASES.items():
        here = output / 'cases' / mode
        here.mkdir(parents=True)
        artifact, fixture = identity(image), identity(fixtures[fixture_name(mode)])
        command = supervised([*loader, artifact['path'], mode, fixture['path']], here, TIMEOUT, environment,
                             OUTPUT_LIMIT, stdio='regular-files')
        report['cases'][name] = dict(artifact=artifact, fixture=fixture, command=command)
        report['cases'][name]['graph'] = capture_graph(here)
    outcomes = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(status='pass' if all(row['status'] == 'pass' for row in outcomes['ordinary'].values()) else 'fail',
                  replay=outcomes)


def capture_graph(here):
    from m3_native_matrix import mutation_tree_entries, mutation_zip_bytes

    entries = mutation_tree_entries(here)
    files = {name: path for name, path in entries.items() if not name.endswith('/')}
    directories = sorted(name for name in entries if name.endswith('/'))
    contents = {name: path.read_bytes() for name, path in files.items()}
    tree = here.with_name(here.name + '-tree.zip')
    with tree.open('xb') as archive:
        archive.write(mutation_zip_bytes({**contents, **dict.fromkeys(directories, b'')}))
    return {'directories': [name.rstrip('/') for name in directories],
            'files': {name: identity(path) for name, path in files.items()}, 'tree': identity(tree)}


def verify_graph(originals, recorded, local, directory, mode, used):
    from m3_native_matrix import mutation_tree_entries, mutation_zip_bytes, same_actual_leaf

    loose = mutation_tree_entries(local)
    files = {name for name in loose if not name.endswith('/')}
    if mode == 'directory-limits':
        directories = ['items', 'names']
        expected = {'items/a': b'', 'items/b': b'', 'names/abcd': b''}
    elif mode == 'metadata-work':
        directories = ['after', 'before']
        expected = {'before/file': b'abc', 'after/file': b'later'}
    else:
        directories = ['deep', 'deep/one', 'deep/one/two', 'wide']
        # The traversal budget includes the root. Two of six files are removed before refusal.
        # Native directory enumeration order may differ between filesystems.
        require(len(files) == 4 and files <= {f'wide/item{i}' for i in range(6)},
                'The traversal fixture graph did not retain four of the original six files')
        expected = dict.fromkeys(files, b'')
    entries = {**expected, **dict.fromkeys((name + '/' for name in directories), b'')}
    require(recorded['directories'] == directories and files == expected.keys() == recorded['files'].keys()
            and loose.keys() <= entries.keys(), 'The filesystem fixture graph differs from the reviewed case')
    # File-only native artifact uploads can omit the entire empty depth-limit subtree.
    canonical = mutation_zip_bytes(entries)
    tree_name = mode + '-tree.zip'
    tree = checked_file(originals, recorded['tree'], directory.with_name(tree_name), used)
    require(same_actual_leaf(tree, local.with_name(tree_name)), 'The filesystem fixture archive is outside its case')
    require(tree.stat().st_size == len(canonical) and tree.read_bytes() == canonical,
            'The filesystem fixture archive differs from the canonical tree')
    for name, contents in expected.items():
        path = checked_file(originals, recorded['files'][name], directory / name, used)
        require(same_actual_leaf(path, loose[name]) and path.stat().st_size == len(contents)
                and path.read_bytes() == contents,
                'The filesystem fixture graph contains different file contents')


def verify_case(originals, row, mode, directory, launcher, target, used):
    from m3_native_matrix import check_command, check_invocation, same_actual_leaf

    here = directory / 'cases' / mode
    local = originals.path(str(directory)) / 'cases' / mode
    capture = here.with_name(mode + '-capture')
    require(same_actual_leaf(originals.path(str(here)), local), 'The filesystem C case directory was redirected')
    command = row['command']
    require(command['argv'] == [*launcher, row['artifact']['path'], mode, row['fixture']['path']]
            and record_path(command['cwd']) == here and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == OUTPUT_LIMIT,
            'The filesystem C actual arguments, working directory, timeout or exit differ')
    require(type(command['pid']) is int and command['pid'] > 0, 'The filesystem C command requires a positive integer PID')
    verify_interval(command)
    require(set(command['logs']) == {'stdout', 'stderr'}, 'The filesystem C raw stream inventory differs')
    refs = {'stdin': command['stdin'], **command['logs']}
    expected = {'stdin': b'', 'stdout': f'file public C {mode}: pass\n'.encode(), 'stderr': b''}
    local_capture = local.with_name(capture.name)
    for key, filename in STREAMS.items():
        path, info = public_c.bound_leaf(originals, refs[key]['path'], capture / filename)
        require(same_actual_leaf(path, local_capture / filename), 'The filesystem C capture was redirected')
        require(info.st_size == len(expected[key]), 'The filesystem C raw streams differ')
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, command['cwd'])
    streams = {key: checked_file(originals, refs[key], capture / filename, used)
               for key, filename in STREAMS.items()}
    require(all(path.read_bytes() == expected[key] for key, path in streams.items()),
            'The filesystem C raw streams differ')
    if target.startswith('darwin-'):
        for phase in ('before', 'after'):
            for stream, ref in command['supervisor_cleanup']['darwin_group'][phase]['logs'].items():
                checked_file(originals, ref, capture / f'group-{phase}.{stream}.log', used)
    verify_graph(originals, row['graph'], local, here, mode, used)
    return refs


def replay(originals, lane, handoff_ref, handoff, target):
    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native public C filesystem lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, image, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'The native filesystem C case used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= CASES.keys(), 'Unexpected ordinary filesystem C case inventory')
    outcomes, used = {}, set()
    for name, mode in CASES.items():
        outcome = outcomes[name] = dict(kind=ORDINARY, status='not_run')
        if name not in cases:
            continue
        row = cases[name]
        try:
            expected_image = native_build / ARTIFACTS / f'{HOST}.com'
            fixture = fixture_name(mode)
            require(selected_file(originals, row['artifact'], expected_image) == image
                    and selected_file(originals, row['fixture'], native_build / 'inputs' / fixture) == fixtures[fixture],
                    'The case did not use the audited Ubuntu filesystem Host and sealed fixture')
            physical = set()
            raw = verify_case(originals, row, mode, directory, launcher, target, physical)
            require(used.isdisjoint(physical), 'Filesystem C case evidence aliases another original')
            used.update(physical)
            outcome.update(status='pass', raw=raw, graph=row['graph'])
        except (AttributeError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            outcome.update(status='fail', reason=str(error))
    return {'ordinary': outcomes}
