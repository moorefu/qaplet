# SPDX-License-Identifier: MIT
"""Verify the original Buffer NaN representation profile against same-target Node."""
from pathlib import Path
from zipfile import ZipFile

import node_oracle
from core_gate import interval
from m3_checkpoint_c import (ROOT, blob, checked_sdk, fingerprint, record_path, require, selected_file,
                             verify_host, verify_receipt_lineage)
from m3_signals_cli import stage_oracle, verify_oracle
from node_buffer_acceptance import node_environment
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'numeric-nan-profile'
CASE = '10-numeric-nan-profile'
TARGETS = ('linux-x64', 'win-x64')
CLI = 'sdk/artifacts/qaplet.com'
MEMBER = 'sdk/node-buffer/numeric-nan-profile.mjs'
SOURCE = 'tests/fixtures/node-buffer/numeric-nan-profile.mjs'
FIXTURE = {'sha256': '51a1bd850823ad72fa9b8a26891092cc572b3f636674faa41bbf415acaeaa59d', 'size_bytes': 1248}
STDIO = {'stdio': 'regular-files'}
TIMEOUT = 30
LIMIT = 4096
# These budgets come from the reviewed configured_oracle() probe.
ORACLE_PROBE_TIMEOUT = 30
ORACLE_PROBE_LIMIT = 8 * 1024 * 1024
SIDES = ('product', 'oracle')
# The fixture checks both Number.isNaN and these literal output encodings.
PROFILES = (
    ('FloatLE', '0100c07f', '0000c07f'),
    ('FloatLE', '0100c0ff', '0000c07f'),
    ('FloatBE', '7fc00001', '7fc00000'),
    ('FloatBE', 'ffc00001', '7fc00000'),
    ('DoubleLE', '010000000000f87f', '000000000000f87f'),
    ('DoubleLE', '010000000000f8ff', '000000000000f87f'),
    ('DoubleBE', '7ff8000000000001', '7ff8000000000000'),
    ('DoubleBE', 'fff8000000000001', '7ff8000000000000'),
)


def verified_supply(originals, lane, handoff):
    producer, archive = checked_sdk(originals, handoff)
    recipe = {entry['path']: fingerprint(entry) for entry in producer['sdk_recipe']['files']}
    require(recipe[SOURCE] == FIXTURE and fingerprint(identity(ROOT / SOURCE)) == FIXTURE,
            'NaN profile fixture differs from the reviewed SDK recipe')
    require(recipe['scripts/node_oracle.py'] == fingerprint(identity(node_oracle.__file__)),
            'NaN profile supervisor differs from the reviewed SDK recipe')
    member, = (entry for entry in producer['package']['members'] if entry['file'] == MEMBER)
    with ZipFile(archive) as package:
        require(fingerprint(member) == FIXTURE and blob(package.read(MEMBER)) == FIXTURE,
                'NaN profile fixture differs from the sealed SDK ZIP')
    supply = record_path(lane['lineage']['path']).parent
    actual_cli = selected_file(originals, lane['product'], supply / CLI)
    audited, = (entry for entry in producer['artifacts'] if entry['name'] == 'qaplet')
    primary, = handoff['primary_artifacts']
    require(audited['audit']['status'] == 'pass' and
            fingerprint(lane['product']) == fingerprint(audited) == fingerprint(primary) and
            actual_cli.samefile(originals.file(primary)),
            'NaN profile product differs from the audited Ubuntu CLI')
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'NaN profile used a different workflow supply')
    return supply, archive.parent / MEMBER


def preflight_capture(originals, directory, local, cwd, command, target, limit):
    from m3_native_matrix import case_file, owned_directory, preflight_case_cleanup

    capture = cwd.with_name(cwd.name + '-capture')
    physical_capture = owned_directory(originals, directory, local, capture)
    require(set(command['logs']) == {'stdout', 'stderr'}, 'NaN profile requires exact capture streams')
    paths = [case_file(originals, command['stdin'], capture / 'stdin.bin', physical_capture / 'stdin.bin',
                       limit=limit, single_link=True)]
    for stream, ref in command['logs'].items():
        filename = stream + '.log'
        require(command[stream + '_log'] == ref['path'], 'NaN profile capture path differs')
        paths.append(case_file(originals, ref, capture / filename, physical_capture / filename,
                               limit=limit, single_link=True))
    preflight_case_cleanup(originals, command, target, capture, physical_capture, single_link=True)
    return paths


def verified_oracle(originals, lane, directory, target, acquisition):
    from m3_native_matrix import (case_file, distinct_file_ids, observed_leader_running_time, owned_directory,
                                  preflight_complete_capture)

    oracle = lane['oracle']
    staged = oracle['acquisition']
    require(acquisition and fingerprint(staged) == fingerprint(acquisition) and
            not originals.file(acquisition).samefile(originals.file(staged)),
            'NaN profile requires the independently selected signed Oracle acquisition')
    acquired = originals.read(acquisition)
    check_ci_commit(acquired, lane)
    if lane['ci'] is not None:
        require(acquired['ci']['run_id'] == lane['ci']['run_id'],
                'NaN profile used a different workflow acquisition')
    probe = oracle['probe']
    require(type(probe['pid']) is int and probe['pid'] > 0 and
            type(probe['timeout_seconds']) is int and probe['timeout_seconds'] == ORACLE_PROBE_TIMEOUT and
            type(probe['max_output_bytes']) is int and probe['max_output_bytes'] == ORACLE_PROBE_LIMIT,
            'NaN Oracle profile probe PID or finite budget differs')
    require(observed_leader_running_time(probe) <= ORACLE_PROBE_TIMEOUT and
            probe['leader_observation']['exited_by_seconds'] > 0,
            'NaN Oracle profile probe ran outside the watchdog bound')
    preflight_complete_capture(probe)
    local = originals.path(str(directory))
    cwd = directory / 'oracle/profile'
    paths = preflight_capture(originals, directory, local, cwd, probe, target, ORACLE_PROBE_LIMIT)
    package = cwd / 'node_modules/qaplet-oracle-profile'
    physical_package = owned_directory(originals, directory, local, package)
    for ref in oracle['profile_inputs']:
        name = record_path(ref['path']).name
        paths.append(case_file(originals, ref, package / name, physical_package / name,
                               limit=ORACLE_PROBE_LIMIT, single_link=True))
    distinct_file_ids(paths)
    return verify_oracle(originals, oracle, cwd.parent, target)


def run(args, output, supply, loader, report, lineage, originals):
    cli = supply / CLI
    report.update(evidence_directory=str(output), product=identity(cli), host_logs={}, cases={})
    _, fixture = verified_supply(originals, report, lineage)
    if loader:
        cli.chmod(cli.stat().st_mode | 0o111)
    report['oracle'] = stage_oracle(args, output / 'oracle', report['target'], report['host'])
    acquisition = identity(args.oracle_receipt)
    oracle = verified_oracle(originals, report, record_path(output), report['target'], acquisition)
    launch = {'product': [*loader, str(cli), 'run', '--compat=node'], 'oracle': oracle}
    (output / 'cases').mkdir()
    for side in SIDES:
        report['cases'][side] = node_oracle.observe(
            [*launch[side], '{fixture}'], fixture, STDIO, output / 'cases' / side, TIMEOUT, node_environment(), LIMIT)
    report.update(status='pass', replay=replay(originals, report, report['lineage'], lineage, report['target'],
                                               acquisition=acquisition))


def preflight(originals, directory, cases, target):
    from m3_native_matrix import case_file, distinct_file_ids, owned_directory

    local = originals.path(str(directory))
    require(set(cases) == set(SIDES), 'NaN profile requires both product and Oracle executions')
    paths = []
    for side in SIDES:
        row = cases[side]
        cwd = directory / 'cases' / side
        physical_cwd = owned_directory(originals, directory, local, cwd)
        fixture = cwd / Path(MEMBER).name
        require(row['fixture'] == row['fixture_after'] and fingerprint(row['fixture']) == FIXTURE and
                row['inputs'] == row['files'] == {}, 'NaN profile fixture or companions differ')
        paths.append(case_file(originals, row['fixture'], fixture, physical_cwd / fixture.name,
                               limit=FIXTURE['size_bytes'], single_link=True))
        paths.extend(preflight_capture(originals, directory, local, cwd, row['command'], target, LIMIT))
    distinct_file_ids(paths)


def replay(originals, lane, handoff_ref, handoff, target, *, acquisition=None):
    from m3_native_matrix import (check_command, check_invocation, observed_leader_running_time,
                                  preflight_complete_capture, same_actual_leaf, validate_loader)

    require(target in TARGETS and (lane['schema'], lane['scope'], lane['target'], lane['formal_m3']) ==
            ('qaplet-m3-ci-lane.v1', SCOPE, target, False), 'Wrong native NaN profile receipt')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane['lineage']), originals.file(handoff_ref)),
            'NaN profile refers to a different supply receipt')
    directory = record_path(lane['evidence_directory'])
    verify_host(originals, lane, directory, record_path(lane['workspace']), target)
    cases = lane['cases']
    preflight(originals, directory, cases, target)
    supply, _ = verified_supply(originals, lane, handoff)
    loader = lane['loader']
    manifest = lane.get('loader_manifest')
    if target == 'win-x64':
        require(loader == {'status': 'not_applicable', 'route': 'Windows PE CreateProcess'},
                'NaN profile Windows execution requires direct PE')
        validate_loader(originals, target, lane['host'], handoff, None, manifest)
        loader_prefix = []
    else:
        selected_file(originals, manifest, supply / 'loaders/helpers.json')
        selected_file(originals, loader, supply / 'loaders/ape-x86_64.elf')
        validate_loader(originals, target, lane['host'], handoff, loader, manifest)
        loader_prefix = [loader['path']]
    oracle = verified_oracle(originals, lane, directory, target, acquisition)
    launch = {'product': [*loader_prefix, lane['product']['path'], 'run', '--compat=node'], 'oracle': oracle}
    _, previous_end = interval(lane['oracle']['probe'])
    for side in SIDES:
        row, cwd = cases[side], directory / 'cases' / side
        command = row['command']
        fixture = row['fixture']
        originals.file(fixture)
        require(row['status'] == 'executed' and type(row['pid']) is int and row['pid'] > 0 and
                type(command['pid']) is int and row['pid'] == command['pid'] and
                command['argv'] == [*launch[side], fixture['path']] and record_path(command['cwd']) == cwd and
                type(command['exit_code']) is int and command['exit_code'] == 0 and
                type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT and
                type(command['max_output_bytes']) is int and command['max_output_bytes'] == LIMIT,
                f'NaN profile {side} command, exit or finite budget differs')
        start, end = interval(command)
        require(previous_end <= start, f'NaN profile {side} invocation chronology differs')
        previous_end = end
        require(observed_leader_running_time(command) <= TIMEOUT and
                command['leader_observation']['exited_by_seconds'] > 0,
                f'NaN profile {side} ran outside the watchdog bound')
        preflight_complete_capture(command)
        check_command(originals, command, passed=True)
        check_invocation(originals, command, STDIO, target, cwd)
        for stream in ('stdout', 'stderr'):
            ref = command['logs'][stream]
            require(originals.file(ref).read_bytes() == b'', f'NaN profile {side} {stream} is not empty')
    result = dict(status='pass', comparison_status='expected_difference', parity=False,
                  profiles=[{'method': method, 'input': source, 'oracle': source, 'product': product}
                            for method, source, product in PROFILES])
    return {'ordinary': {CASE: result}}
