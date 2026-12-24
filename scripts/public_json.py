#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run and replay the ordinary package-external JSON resource contracts."""
from functools import partial
from pathlib import Path

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, fingerprint,
                             host_logs, native_launcher, record_path, require, selected_file,
                             verify_interval, verify_receipt_lineage)
from module_format import OUTPUT_LIMIT, STREAMS, compile_consumer
from m3_package_c import checked_file, fixture_graph
from node_buffer_acceptance import node_environment
from node_oracle import supervised
from sdk import digest
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'json-c'
HOST = 'qaplet-node-json-host'
SOURCE = 'sdk_node_json.c'
DRIVER = 'scripts/sdk_node_format.py'
# This is the existing SDK link contract. In ordinary modes, 'arm' records
# resource snapshots and fault stays NO_FAULT. Only controlled modes set it.
WRAPS = ('malloc', 'fclose', 'fdopen', 'fread', 'ferror')
SPEC = public_c.PackageBuild(SCOPE, 'sdk/node-format', (),
                            {HOST: ('host-node-json.c', SOURCE, WRAPS)}, 'node_format_consumers')
SUCCESS = b'JSON public C: pass\n'
REVIEWED_HOST_SHA256 = 'a472303930d71d7f710b8d52d8cb6281a41ae98940ab166068a9a133851cfd4f'
# Final fixture graphs from the reviewed C source, including rewrites of the
# initially over-limit JSON files to the values used by the recovery assertions.
FIXTURE_DIGESTS = {
    'cache': '5ce626126901531ad93919647566d698dc71679992d38f4636abb933a09ceb99',
    'count': '9d569a5023d4eebf54fbcc892503c6cd08a05c6bb215ec5fe6ba9f1dabd57b2c',
    'default': '19e6c23bf5520166b569026c03c260b8a24717655905519cf5b8ac67d29d73a6',
    'handles': '08c5793a4e999ac47ef76c57ebe0a670eb80e65113c7a272540216b127cc5b16',
    'heap': 'c347dd6031a679b50cb694018e4c7ebf82430de9d9e465d0180b4c2079991c63',
    'json': '5ce626126901531ad93919647566d698dc71679992d38f4636abb933a09ceb99',
    'native': '1d9b959134fe03a8d4e051fc358ac25e0ac5bf0cc904f7790b12c196b32a1433',
    'source': '5ce626126901531ad93919647566d698dc71679992d38f4636abb933a09ceb99',
}
CASES = {'15-c-json-' + mode: mode for mode in FIXTURE_DIGESTS}


def reviewed_source():
    require(identity(ROOT / 'tests/native' / SOURCE)['sha256'] == REVIEWED_HOST_SHA256,
            'JSON Host source changed since the fixture graphs were reviewed')


def build(args, producer, handoff_ref, handoff):
    reviewed_source()
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    reviewed_source()
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    producer, artifacts, _ = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=DRIVER)
    return producer, artifacts[HOST]


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, image = verify_build(originals, build_ref, report['lineage'], lineage)
    if loader:
        image.chmod(image.stat().st_mode | 0o111)
    environment = node_environment()
    for name, mode in CASES.items():
        here = output / 'cases' / mode
        here.mkdir(parents=True)
        artifact = identity(image)
        command = supervised([*loader, artifact['path'], mode], here, TIMEOUT, environment,
                             OUTPUT_LIMIT, stdio='regular-files')
        report['cases'][name] = {'artifact': artifact, 'command': command, 'graph': fixture_graph(here)}
    outcomes = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(status='pass' if all(row['status'] == 'pass' for row in outcomes['ordinary'].values()) else 'fail',
                  replay=outcomes)


def verify_case(originals, row, mode, directory, launcher, target, used):
    from m3_native_matrix import check_command, check_invocation

    here = directory / 'cases' / mode
    local = originals.path(str(directory)) / 'cases' / mode
    require(originals.path(str(here)) == local, 'The JSON case directory was redirected')
    capture = here.with_name(mode + '-capture')
    command = row['command']
    require(command['argv'] == [*launcher, row['artifact']['path'], mode]
            and record_path(command['cwd']) == here and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and command['max_output_bytes'] == OUTPUT_LIMIT, 'The JSON Host actual arguments, timeout or exit differ')
    pid = command.get('pid')
    require(type(pid) is int and pid > 0, 'The JSON Host command requires a positive integer PID')
    verify_interval(command)
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, command['cwd'])
    refs = {'stdin': command['stdin'], **command['logs']}
    require(set(command['logs']) == {'stdout', 'stderr'}, 'The JSON Host raw stream inventory differs')
    streams = {key: checked_file(originals, refs[key], capture / filename, used).read_bytes()
               for key, filename in STREAMS.items()}
    require(streams == {'stdin': b'', 'stdout': SUCCESS, 'stderr': b''}, 'The JSON Host raw streams differ')
    if target.startswith('darwin-'):
        for phase in ('before', 'after'):
            for stream, ref in command['supervisor_cleanup']['darwin_group'][phase]['logs'].items():
                checked_file(originals, ref, capture / f'group-{phase}.{stream}.log', used)

    graph = fixture_graph(local)
    recorded = row['graph']
    require(graph['files'].keys() == recorded['files'].keys() and graph['directories'] == recorded['directories'],
            'The JSON Host fixture inventory differs')
    for name, ref in recorded['files'].items():
        require(checked_file(originals, ref, here / name, used) == local / name,
                'The JSON fixture was redirected outside the case directory')
    observed = {'directories': graph['directories'],
                'files': {name: fingerprint(ref) for name, ref in graph['files'].items()}}
    require(digest(observed) == FIXTURE_DIGESTS[mode], 'The JSON Host fixture bytes differ from the reviewed source')
    return refs


def replay(originals, lane, handoff_ref, handoff, target):
    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native public C JSON lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, image = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'The native JSON case used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= CASES.keys(), 'Unexpected ordinary JSON C case inventory')
    outcomes, used = {}, set()
    for name, mode in CASES.items():
        outcome = outcomes[name] = {'kind': ORDINARY, 'status': 'not_run'}
        if name not in cases:
            continue
        row = cases[name]
        try:
            expected = native_build / ARTIFACTS / (HOST + '.com')
            require(selected_file(originals, row['artifact'], expected) == image,
                    'The case did not use the audited Ubuntu JSON Host')
            physical = set()
            raw = verify_case(originals, row, mode, directory, launcher, target, physical)
            require(used.isdisjoint(physical), 'JSON case evidence aliases another original')
            used.update(physical)
            outcome.update(status='pass', raw=raw, graph=row['graph'])
        except (AttributeError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            outcome.update(status='fail', reason=str(error))
    return {'ordinary': outcomes}
