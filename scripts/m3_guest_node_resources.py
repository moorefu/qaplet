#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise the supplied SDK's public Node mixed-resource C Host on ARM64/64K."""

import argparse
import json
from pathlib import Path
import uuid

from build_ape import BuildError
from core_gate import require, same
from foundation import ROOT, now
from m3_guest_hosted_supply import hosted_supply_roots, product_root, verify_hosted_build
from m3_guest_node import (CLI_CAPTURE, FIXTURES, LOADER, capture, checked, command, payload, replay_evidence,
                           replay_transport, require_distinct_export_output)
from sdk_node_checkpoints import CASES as CHECKPOINTS
from sdk_node_mixed import CASES, DATA, compile_host
from workflow_support import guard_evidence_outputs, write_evidence_report, write_json


DRIVER = '/payload/resources/run.sh'
HOST = '/payload/resources/qaplet-node-mixed.com'
ENTRY = '/payload/resources/node-mixed-sdk.mjs'
SEED = '/payload/resources/input.bin'
OUT = 'path=output.bin'
CHECKPOINT_HOST = 'qaplet-node-checkpoints'
CHECKPOINT_SOURCE = 'sdk/host-node-checkpoints.c'
TTY_HOST = 'qaplet-node-tty'
TTY_SOURCE = 'sdk/host-node-tty.c'


def compile_public_host(args, name, source_member, fixture_member):
    producer = json.loads(args.supplier.read_bytes())
    require(producer['status'] == 'pass' and producer['host']['os'] == 'Linux' and
            producer['sdk_recipe']['working_tree_dirty'] is False, 'Need the frozen Ubuntu SDK package')
    package = checked(args.distribution / producer['package']['file'], producer['package'])
    members = {row['file']: row for row in producer['package']['members']}
    source = args.distribution / source_member
    fixture = args.distribution / fixture_member
    checked(source, members[source_member])
    checked(fixture, members[fixture_member])
    directory = args.output.parent.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    report = {'status': 'fail', 'supplier': checked(args.supplier), 'archive': package, 'commands': []}
    try:
        compile_host(producer, Path(package['path']), directory, report, name=name,
                     source_path=source, fixture_path=fixture)
        report['status'] = 'pass'
    finally:
        write_evidence_report(args.output, report)


def legacy_checkpoint_inputs(args):
    producer = json.loads(args.supplier.read_bytes())
    host = json.loads(args.host.read_bytes())
    require(producer['status'] == host['status'] == 'pass' and host['external_directory_removed'] is True and
            host['host_artifact']['audit']['status'] == 'pass' and same(host['supplier'], checked(args.supplier)) and
            same(host['archive'], producer['package']), 'Require the audited external checkpoint Host for this SDK')
    members = {row['file']: row for row in producer['package']['members']}
    require(same(host['host_source'], members[CHECKPOINT_SOURCE]), 'External Host source differs from sealed package')
    artifact = checked(args.host.parent / (CHECKPOINT_HOST + '.com'), host['host_artifact'])
    fixtures = {name: checked(args.distribution / name, members[name]) for name in checkpoint_members()}
    return producer, artifact, fixtures, host['host_artifact']


def checkpoint_members():
    return ['sdk/node-checkpoints/' + name for name in sorted(set(CHECKPOINTS.values()))]


def checkpoint_inputs(args):
    if getattr(args, 'hosted_lineage', None):
        import m3_checkpoint_c

        producer, images, retained = verify_hosted_build(args, args.host, m3_checkpoint_c.verify_build)
        host = artifact = checked(images[CHECKPOINT_HOST])
        fixtures = {name: checked(retained[name]) for name in checkpoint_members()}
    else:
        producer, artifact, fixtures, host = legacy_checkpoint_inputs(args)
    guest_host = '/payload/checkpoints/' + CHECKPOINT_HOST + '.com'
    fixtures_root = product_root(args) / FIXTURES.relative_to(ROOT)
    files = [payload(CLI_CAPTURE, checked(fixtures_root / 'sdk/m3-guest-node-cli.sh')),
             payload(LOADER, checked(args.distribution / 'ape-aarch64.elf', producer['portable_helpers']['loader'])),
             payload(guest_host, artifact)]
    for member, original in fixtures.items():
        files.append(payload('/payload/checkpoints/' + Path(member).name, original))
    catalog = []
    for case, fixture in CHECKPOINTS.items():
        record = command('m3-checkpoint-' + case, [CLI_CAPTURE, 'exec', LOADER, guest_host, case,
                                                  '/payload/checkpoints/' + fixture], timeout=60)
        record['expected_stdout'] = ('\x11' * 65536 if case == 'logical-io' else '') + 'checkpoint public C: pass\n'
        catalog.append(record)
    return files, catalog, producer, host


def legacy_mixed_inputs(args):
    producer = json.loads(args.supplier.read_bytes())
    host = json.loads(args.host.read_bytes())
    require(producer['status'] == 'pass' and producer['host']['os'] == 'Linux' and
            producer['sdk_recipe']['working_tree_dirty'] is False and host['status'] == 'pass' and
            host['host']['os'] == 'Linux' and host['host_artifact']['audit']['status'] == 'pass' and
            host['external_directory_removed'] is True and same(host['supplier'], checked(args.supplier)) and
            same(host['archive'], producer['package']), 'Require the audited Ubuntu mixed Host for the selected SDK')
    artifact = checked(args.host.parent / 'qaplet-node-mixed.com', host['host_artifact'])
    fixture = checked(args.host.parent / 'node-mixed-sdk.mjs', host['fixture'])
    return producer, artifact, fixture, host['host_artifact']


def selected_inputs(args, seed):
    if getattr(args, 'hosted_lineage', None):
        import m3_resource_termination_c

        producer, image, entry = verify_hosted_build(args, args.host, m3_resource_termination_c.verify_build)
        host = artifact = checked(image)
        fixture = checked(entry)
    else:
        producer, artifact, fixture, host = legacy_mixed_inputs(args)
    require(seed.read_bytes() == DATA, 'Original mixed input bytes differ')
    fixtures_root = product_root(args) / FIXTURES.relative_to(ROOT)
    files = [payload(DRIVER, checked(fixtures_root / 'sdk/m3-guest-node-resources.sh')),
             payload(LOADER, checked(args.distribution / 'ape-aarch64.elf', producer['portable_helpers']['loader'])),
             payload(HOST, artifact),
             payload(ENTRY, fixture),
             payload(SEED, checked(seed))]
    commands = [command('m3-c-' + case, [DRIVER, 'mixed', LOADER, HOST, 'path=' + ENTRY, 'path=' + HOST,
                                       LOADER, case, 'path=' + SEED, OUT], timeout=60) for case in CASES]
    return files, commands, producer, host


def resource_selection(args, producer):
    selected = {'supplier': checked(args.supplier), 'host': checked(args.host)}
    if getattr(args, 'hosted_lineage', None):
        selected.update(hosted_lineage=checked(args.hosted_lineage), source=producer['sdk_recipe']['git_commit'],
                        recipe=producer['sdk_recipe']['sha256'])
    return selected


def export(args, seed):
    if args.profile == 'checkpoint':
        files, commands, producer, _ = checkpoint_inputs(args)
        write_json(args.output, {'schema_version': 1, 'page_size': 65536, 'files': files, 'commands': commands,
                                 **resource_selection(args, producer)})
        return
    require_distinct_export_output(args.output, seed, 'binary seed')
    require(not seed.exists(), 'Choose a new original seed path')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with seed.open('xb') as out:
        out.write(DATA)
    files, commands, producer, _ = selected_inputs(args, seed)
    write_json(args.output, {'schema_version': 1, 'page_size': 65536, 'files': files, 'commands': commands,
                             **resource_selection(args, producer)})


def replay(args, seed, report, *, evidence=None):
    if evidence is None:
        evidence = replay_evidence(args.paths)
    try:
        if args.profile == 'checkpoint':
            files, commands, producer, host = checkpoint_inputs(args)
            selections = resource_selection(args, producer)
            guest, cases = replay_transport(evidence, report, args.guest_report, args.manifest, files, commands,
                                            selections=selections, product_source=product_root(args))
            report.update(status='pass', evidence_verified=True, guest=guest, sdk=producer['sdk'],
                          source=producer['sdk_recipe']['git_commit'], recipe=producer['sdk_recipe']['sha256'],
                          abi_host=host, guest_report=evidence.reference(args.guest_report),
                          cases={name: {'raw': row['stdout_log'], 'argv': row['argv'], 'status': 'pass',
                                        'controlled_worker_fixture': name in ('m3-checkpoint-held-stop', 'm3-checkpoint-held-exception')}
                                 for name, row in cases.items()})
            if 'hosted_lineage' in selections:
                report['hosted_supply'] = selections
            return
        files, commands, producer, host = selected_inputs(args, seed)
        selections = resource_selection(args, producer)
        guest, cases = replay_transport(evidence, report, args.guest_report, args.manifest, files, commands,
                                       selections=selections, product_source=product_root(args))
        checks = {}
        controlled = {'stop-before-claim', 'stop-after-claim', 'strong-exit', 'core-failure', 'pending-close'}
        for name in CASES:
            case = cases['m3-c-' + name]
            required = ['capture.stdout', 'capture.stderr', 'owner.log']
            if name in ('saturation', 'stop-after-claim', 'strong-exit', 'core-failure'):
                required.append('output.bin')
            observed = capture(evidence.read(case['stdout_log']), required)
            success = f'mixed Node SDK {name}: pass'.encode()
            require(not observed['capture.stderr'] and observed['owner.log'].splitlines()[-1:] == [success],
                    'Mixed Host did not establish physical retirement: ' + name)
            if name == 'saturation':
                require(observed['capture.stdout'] == b'stdio\n' and observed['output.bin'] == DATA,
                        'Mixed file or output byte effect differs')
            if name in ('shared-operation-limit', 'shared-data-limit'):
                require(observed['capture.stdout'] == b'OK', 'Mixed shared producer admission/cleanup differs')
            checks[name] = {'status': 'pass', 'controlled_worker_fixture': name in controlled,
                            'raw': case['stdout_log'], 'argv': case['argv']}
        report.update(status='pass', evidence_verified=True, guest=guest, sdk=producer['sdk'],
                      source=producer['sdk_recipe']['git_commit'], recipe=producer['sdk_recipe']['sha256'],
                      abi_host=host, guest_report=evidence.reference(args.guest_report), cases=checks)
        if 'hosted_lineage' in selections:
            report['hosted_supply'] = selections
    finally:
        report['evidence_index'] = list(evidence.index.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('compile-checkpoint', 'compile-tty', 'export', 'verify'))
    parser.add_argument('--profile', choices=('mixed', 'checkpoint'), default='mixed')
    for name in ('supplier', 'distribution', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    parser.add_argument('--host', type=Path)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--guest-report', type=Path)
    parser.add_argument('--paths', type=Path)
    parser.add_argument('--hosted-lineage', type=Path, help='Original Ubuntu supply lineage.json for a hosted C build')
    args = parser.parse_args()
    if args.hosted_lineage and args.operation not in ('export', 'verify'):
        parser.error('--hosted-lineage requires export or verify')
    if args.operation == 'verify' and not (args.manifest and args.guest_report):
        parser.error('verify requires --manifest and --guest-report')
    if args.operation in ('export', 'verify') and not args.host:
        parser.error('export and verify require an audited --host receipt')
    seed = (args.output if args.operation == 'export' else args.manifest or args.output).parent / 'input.bin'
    guard_evidence_outputs([args.output], [args.supplier, args.host, args.manifest, args.guest_report, args.paths],
                           [args.distribution, *hosted_supply_roots(args)])
    require(not args.output.exists(), 'Choose a new mixed resource report path')
    if args.operation == 'compile-checkpoint':
        return compile_public_host(args, CHECKPOINT_HOST, CHECKPOINT_SOURCE, 'sdk/node-checkpoints/exact.cjs')
    if args.operation == 'compile-tty':
        return compile_public_host(args, TTY_HOST, TTY_SOURCE, 'sdk/node-tty/tty-sdk.mjs')
    if args.operation == 'export':
        export(args, seed)
        return 0
    report = {'schema_version': 1, 'report_kind': 'm3-actual64k-node-resources', 'profile': args.profile, 'report_id': str(uuid.uuid4()),
              'started_at': now(), 'status': 'fail', 'evidence_verified': False, 'release_ready': False}
    try:
        replay(args, seed, report)
    except (BuildError, OSError, KeyError, TypeError, ValueError) as error:
        report.update(reason=str(error))
    report['finished_at'] = now()
    write_evidence_report(args.output, report)
    print(json.dumps({key: report[key] for key in ('status', 'evidence_verified')}))
    return report['status'] != 'pass'


if __name__ == '__main__':
    raise SystemExit(main())
