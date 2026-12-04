#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and replay ordinary package-external C resolver cases."""
import os
from pathlib import Path
import stat

from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, PackageBuild, fingerprint,
                             host_logs, native_launcher, record_path, require, selected_file, verify_interval,
                             verify_receipt_lineage)
import m3_checkpoint_c as public_c
from node_buffer_acceptance import node_environment
from node_oracle import supervised
from sdk import digest
from sdk_node_package import HOST, compile_ordinary
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'package-c'
SOURCE = 'host-node-package.c'
SOURCE_REPO = 'sdk_node_package.c'
FIXTURES = 'sdk/node-package'
SPEC = PackageBuild(SCOPE, FIXTURES, ('arguments-driver.mjs', 'budget-driver.mjs', 'cache-driver.mjs',
                                    'cached-miss-quota.mjs', 'legacy-pressure-driver.mjs', 'pending-driver.mjs',
                                    'retention-driver.cjs'),
                    {HOST: (SOURCE, SOURCE_REPO, ())}, 'node_package_consumers')
DRIVER = 'scripts/sdk_node_package.py'
SUCCESS = b'package public C: pass\n'
OUTPUT_LIMIT = 65536
STREAMS = {'stdin': 'stdin.bin', 'stdout': 'stdout.log', 'stderr': 'stderr.log'}
HOST_ENVIRONMENT_KEY = 'QAPLET_PACKAGE_HOST'
REVIEWED_HOST_SHA256 = '33bddf9917b462d965f4f9dca3bdffc6c220ef785e4bf17272d06debeaf934f4'
# Hashes cover both the final tree and the C Host's ordered write journal and blobs.
FIXTURE_DIGESTS = {
    'cache': '00a46d7438258550dfdbe37a33aada5b3b3f8df48034c973fcd7538cec3ef046',
    'isolation': 'cb81365e9c384a55a4168e1c845162ebdd7e104555453cc4925c704648c611fc',
    'arguments': '5a281fdde2dcfa6550c54496442cd01314d30e13ce90678c050d4770f4277ff2',
    'esm-held': '423ef70959188fa0dce60dc9084f0305f62a43cd93241bbdc6680629c645ac55',
    'count': 'e32427e7d368c16cec007d5182dac569bd4765879858806fa40c48d561590ce3',
    'json': 'accdc01c03b273a861f00d18991487117f4fa810c795d28c115629162434b38d',
    'metadata': 'e32427e7d368c16cec007d5182dac569bd4765879858806fa40c48d561590ce3',
    'resolver-count': 'e32427e7d368c16cec007d5182dac569bd4765879858806fa40c48d561590ce3',
    'legacy-held': '11334133fc1ca4beb740edb9ba96541f1b5be5e0ef95d767a6b7dfb8f657a001',
    'resolver-byte': 'e32427e7d368c16cec007d5182dac569bd4765879858806fa40c48d561590ce3',
    'native': 'dd5f559eba61d133b27a7a23b3f55cf74b7c11674bb74b0fbef9fe08e89ed131',
    'cached-miss': '5e81e5670d3db5c2b4c2efa747b38533dcb25d18014b07ed1fe460b7bfd8e201',
    'retention': '9ff6b58216027861d5c55a6784c7272ac4f4a81721d2e8e8cddbf4e67269335d',
    'pending': 'a2184024e8a31d195b0e955e78692867a85aad7bb1ad674589a02c8d32ecc9e6',
    'stop': 'a2184024e8a31d195b0e955e78692867a85aad7bb1ad674589a02c8d32ecc9e6',
    'held': 'a2184024e8a31d195b0e955e78692867a85aad7bb1ad674589a02c8d32ecc9e6',
}
CASES = {'13-c-' + mode: mode for mode in FIXTURE_DIGESTS}


def reviewed_source():
    require(identity(ROOT / 'tests/native' / SOURCE_REPO)['sha256'] == REVIEWED_HOST_SHA256,
            'Package Host source changed since the fixture graphs were reviewed')


def build(args, producer, handoff_ref, handoff):
    reviewed_source()
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, compile_ordinary)


def verify_build(originals, build_ref, handoff_ref, handoff):
    reviewed_source()
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=DRIVER)


def fixture_graph(root):
    files, directories = {}, []
    for path in sorted(root.rglob('*')):
        info = path.lstat()
        require(not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                and (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)),
                'The package fixture contains a redirected original')
        name = path.relative_to(root).as_posix()
        if stat.S_ISDIR(info.st_mode):
            directories.append(name)
        else:
            files[name] = identity(path)
    return {'directories': sorted(directories), 'files': files}


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, _ = verify_build(originals, build_ref, report['lineage'], lineage)
    image = artifacts[HOST]
    if loader:
        image.chmod(image.stat().st_mode | 0o111)
    fixture_input = supply / SCOPE / 'inputs' / FIXTURES
    environment = node_environment(os.environ)
    environment.pop(HOST_ENVIRONMENT_KEY, None)
    report['host_environment_removed'] = HOST_ENVIRONMENT_KEY
    for name, mode in CASES.items():
        here = output / 'cases' / mode
        here.mkdir(parents=True)
        artifact = identity(image)
        argv = [*loader, artifact['path'], mode, str(fixture_input), str(here)]
        command = supervised(argv, here, TIMEOUT, environment, OUTPUT_LIMIT, stdio='regular-files')
        report['cases'][name] = {'artifact': artifact, 'command': command, 'graph': fixture_graph(here)}
    outcomes = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(status='pass' if all(row['status'] == 'pass' for row in outcomes['ordinary'].values()) else 'fail',
                  replay=outcomes)


def checked_file(originals, ref, expected, used):
    path = selected_file(originals, ref, expected)
    info = path.stat()
    physical = (info.st_dev, info.st_ino)
    require(physical not in used, 'Package case evidence aliases another original')
    used.add(physical)
    return path


def verify_graph(originals, recorded, local, directory, mode, used):
    graph = fixture_graph(local)
    require(graph['files'].keys() == recorded['files'].keys() and graph['directories'] == recorded['directories'],
            'The package fixture graph inventory differs from the recorded originals')
    for name, ref in recorded['files'].items():
        path = checked_file(originals, ref, directory / name, used)
        require(path == local / name, 'The package fixture file is outside its case directory')
    observed = {'directories': graph['directories'],
                'files': {name: fingerprint(ref) for name, ref in graph['files'].items()}}
    require(digest(observed) == FIXTURE_DIGESTS[mode], 'The package fixture graph differs from the reviewed C Host')


def verify_case(originals, row, mode, directory, launcher, target, native_build, used):
    from m3_native_matrix import check_command, check_invocation

    here = directory / 'cases' / mode
    local = originals.path(str(directory)) / 'cases' / mode
    capture = here.with_name(mode + '-capture')
    require(originals.path(str(here)) == local and originals.path(str(capture)) == local.with_name(capture.name),
            'The package case or capture directory was redirected')
    command = row['command']
    argv = command['argv']
    require(argv == [*launcher, row['artifact']['path'], mode, argv[-2], command['cwd']]
            and record_path(argv[-2]) == native_build / 'inputs' / FIXTURES and record_path(command['cwd']) == here
            and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and command['max_output_bytes'] == OUTPUT_LIMIT, 'The package Host actual arguments, timeout or exit differ')
    verify_interval(command)
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, command['cwd'])
    refs = {'stdin': command['stdin'], **command['logs']}
    require(set(refs) == set(STREAMS), 'The package Host raw stream inventory differs')
    require({name: checked_file(originals, refs[name], capture / filename, used).read_bytes()
             for name, filename in STREAMS.items()} == {'stdin': b'', 'stdout': SUCCESS, 'stderr': b''},
            'The package Host raw streams differ')
    verify_graph(originals, row['graph'], local, here, mode, used)
    return refs


def replay(originals, lane, handoff_ref, handoff, target):
    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native package public C lane')
    require(lane['host_environment_removed'] == HOST_ENVIRONMENT_KEY, 'The package Host environment differs')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, _ = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'The native package case used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= CASES.keys(), 'Unexpected ordinary package C case')
    outcomes, used = {}, set()
    for name, mode in CASES.items():
        outcome = outcomes[name] = {'kind': ORDINARY, 'status': 'not_run'}
        if name not in cases:
            continue
        row = cases[name]
        try:
            expected = native_build / ARTIFACTS / (HOST + '.com')
            require(selected_file(originals, row['artifact'], expected) == artifacts[HOST],
                    'The case did not use the audited Ubuntu package Host')
            physical = set()
            raw = verify_case(originals, row, mode, directory, launcher, target, native_build, physical)
            require(used.isdisjoint(physical), 'Package case evidence aliases another original')
            used.update(physical)
            outcome.update(status='pass', raw=raw, graph=row['graph'])
        except (AttributeError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            outcome.update(status='fail', reason=str(error))
    return {'ordinary': outcomes}
