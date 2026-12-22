# SPDX-License-Identifier: MIT
"""Verify the original Buffer NaN representation profile against same-target Node."""
from pathlib import Path
from zipfile import ZipFile

import node_oracle
from core_gate import interval
from m3_checkpoint_c import (ROOT, blob, checked_sdk, fingerprint, host_logs, loader_helpers_path,
                             record_path, require, selected_file, verify_host, verify_receipt_lineage)
from m3_signals_cli import map_signed_originals, preflight_oracle_profile, stage_oracle, verify_oracle
from node_buffer_acceptance import node_environment
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'numeric-nan-profile'
CASE = '10-numeric-nan-profile'
TARGETS = tuple(node_oracle.TARGETS)
CLI = 'sdk/artifacts/qaplet.com'
MEMBER = 'sdk/node-buffer/numeric-nan-profile.mjs'
SOURCE = 'tests/fixtures/node-buffer/numeric-nan-profile.mjs'
FIXTURE = {'sha256': '51a1bd850823ad72fa9b8a26891092cc572b3f636674faa41bbf415acaeaa59d', 'size_bytes': 1248}
STDIO = {'stdio': 'regular-files'}
TIMEOUT = 30
LIMIT = 4096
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
    supervisor = originals.product_checkout / 'scripts/node_oracle.py'
    require(recipe['scripts/node_oracle.py'] == fingerprint(identity(supervisor)),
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


def verified_oracle(originals, lane, directory, target, acquisition):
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
    preflight_oracle_profile(originals, oracle, directory, target)
    return verify_oracle(originals, oracle, directory / 'oracle', target, independent_acquisition=acquisition)


def run(args, output, supply, loader, report, lineage, originals):
    cli = supply / CLI
    report.update(evidence_directory=str(output), product=identity(cli), host_logs=host_logs(report['commands']), cases={})
    _, fixture = verified_supply(originals, report, lineage)
    if loader:
        cli.chmod(cli.stat().st_mode | 0o111)
    report['oracle'] = stage_oracle(args, output / 'oracle', report['target'], report['host'])
    map_signed_originals(originals, args.oracle_receipt.resolve(), args.oracle_cache.resolve())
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
    from m3_native_matrix import case_file, distinct_file_ids, owned_directory, preflight_regular_capture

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
        paths.extend(preflight_regular_capture(originals, directory, local, cwd, row['command'], target, LIMIT))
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
        host = lane['host']
        system, arch = node_oracle.TARGETS[target]
        require((loader['os'], loader['arch']) == (system, arch), 'NaN profile loader metadata differs from native host')
        selected_file(originals, manifest, loader_helpers_path(supply, manifest))
        # Derive the expected loader route from the measured target and page
        # size.  Trusting loader['path'] here would allow a replay to select a
        # different loader and would make the path contract ineffective.
        official_arm = target == 'linux-arm64' and host['page_size'] != 65536
        if official_arm:
            loader_dir = supply / 'official-arm64'
        elif manifest and 'loader-bundle' in record_path(manifest['path']).parts:
            loader_dir = record_path(manifest['path']).parent
        else:
            loader_dir = supply / 'loaders'
        suffix = '.macho' if system == 'Darwin' else '.elf'
        expected = loader_dir / ('ape-' + arch + suffix)
        selected_file(originals, loader, expected)
        validate_loader(originals, target, host, handoff, loader, manifest)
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
