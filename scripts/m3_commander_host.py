# SPDX-License-Identifier: MIT
"""Run and replay Commander Host, controlled engine heap, and legacy CLI evidence."""
from dataclasses import replace
from functools import partial
from pathlib import Path
import shutil
import tarfile

import m3_checkpoint_c as public_c
from module_format import compile_consumer, verify_fixture_tree
from node_buffer_acceptance import node_environment
from node_oracle import supervised
import npm_inputs
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'commander-host'
HOST = 'qaplet-commander-host'
HOST_SOURCE = 'tests/native/sdk_node_commander.c'
APP = 'examples/commander-transform.mjs'
FIXTURES = 'sdk/node-commander'
STACK = 'stack-budget.mjs'
LEGACY = 'stack-legacy.mjs'
LEGACY_SOURCE = 'tests/fixtures/node-commander/' + LEGACY
STACK_SOURCE = 'tests/fixtures/node-commander/' + STACK
FILE_CASE = '40-commander-host'
HEAP_CASE = '40-error-stack-heap'
LEGACY_CASE = '40-error-stack-legacy'
HEAP_KIND = 'controlled-engine-heap'
CONTRACTS = {FILE_CASE: ('missing', 'budget', 'budget-fit', 'stop'),
             HEAP_CASE: ('stack-fit', 'stack-heap'), LEGACY_CASE: ('legacy',)}
EXPECTED = {
    'missing': {},
    'budget': {'input.txt': b'abcd1234\n'},
    'budget-fit': {'input.txt': b'abcd123\n', 'converted.txt': b'ABCD123\n'},
    'stop': {'input.txt': b'abcd1234\n'},
    'stack-fit': {'stack-completed.txt': b'done\n'},
    'stack-heap': {},
    'legacy': {},
}
STDERR = {
    'missing': b'qaplet-transform: ENOENT (open) "missing.txt"\n',
    'budget': b'qaplet-transform: ERR_QAPLET_LIMIT "input.txt"\n',
}
CLI = 'sdk/artifacts/qaplet.com'
TIMEOUT = public_c.TIMEOUT
OUTPUT_LIMIT = 4096
NPM_LOCK_SHA256 = '9a2d9aafbafe4fdb814114ce7fbebcd8298da28f7c4e809b968ab24886acdb95'
APP_SHA256 = '3b2614568af71b4494b32977101d5f73479c8c21dcb84ab6f8895e2ca3be047e'
SPEC = public_c.PackageBuild(
    SCOPE, FIXTURES, (STACK, LEGACY), {HOST: ('host-commander.c', Path(HOST_SOURCE).name, ())},
    'commander_consumers',
    reviewed_inputs={
        'sdk/host-commander.c': 'e97652a8fce1fb5ac4ba814d88e20e32360d0b079ab19627437243002f46c595',
        f'{FIXTURES}/{STACK}': '5767dadaf28d1ed4957ae8e442613ccceeae0eda3e912e191a9f1a3dbe372ed6',
        f'{FIXTURES}/{LEGACY}': '2efe33e2ad5f30af8e67233dbab4a41e07576f2fe8dc57f6e8772945c1ca938c',
    },
)
require = public_c.require

# Replay the published R52 observations with their original 8 MiB Host.
ARCHIVED_R52_SOURCE = 'e0791fc69dedf1f173ed6804a6756c9c09a79b09'
ARCHIVED_R52_SPEC = replace(SPEC, reviewed_inputs={
    **SPEC.reviewed_inputs,
    'sdk/host-commander.c': '1f8b87316cac9338a5535b8d5ec6b0a44bdb4fd2a6649b058baddedeb3d1459e',
})


def build(args, producer, handoff_ref, handoff):
    require(producer['controlled_probe'] is False, 'Commander Host requires the ordinary SDK')
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    from m3_native_matrix import same_actual_leaf

    supply = public_c.record_path(handoff['supplier']['path']).parent.parent
    for name, expected in (('supplier', 'sdk/build.json'), ('archive', 'sdk/artifacts/qaplet-sdk.zip')):
        public_c.selected_file(originals, handoff[name], supply / expected)
    archived = handoff['source'] == ARCHIVED_R52_SOURCE
    spec = ARCHIVED_R52_SPEC if archived else SPEC
    producer, artifacts, fixtures = public_c.verify_build(
        originals, build_ref, handoff_ref, handoff, spec, driver=None, archived_reviewed_inputs=archived)
    require(producer['controlled_probe'] is False
            and same_actual_leaf(originals.file(originals.read(build_ref)['lineage']), originals.file(handoff_ref)),
            'Commander Host was built from a different supply or a controlled SDK')
    return producer, artifacts[HOST], fixtures


def commander_lock():
    require(identity(npm_inputs.LOCK)['sha256'] == NPM_LOCK_SHA256, 'Commander npm lock differs')
    lock = npm_inputs.read_lock(npm_inputs.LOCK)
    package = lock['packages']['commander']
    require(package['version'] == '15.0.0' and not package['dependencies'], 'Commander original closure differs')
    return {**lock, 'packages': {'commander': package}}


def npm_filenames(lock):
    package = lock['packages']['commander']
    return [package[field]['file'] for field in ('archive', 'registry')]


def verified_npm(cache, lock):
    files, _ = npm_inputs.verify_package('commander', lock['packages']['commander'], cache, lock['limits'])
    return files


def case_entry(mode):
    if mode in CONTRACTS[FILE_CASE]:
        return Path(APP).name
    return LEGACY if mode == 'legacy' else STACK


def case_argv(launcher, row, mode):
    command = [*launcher, row['artifact']['path']]
    return [*command, 'run' if mode == 'legacy' else mode, row['files'][case_entry(mode)]['path']]


def run(args, output, supply, loader, report, handoff, originals):
    report['host']['measurement'] = public_c.HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={},
                  host_logs=public_c.host_logs(report['commands']))
    _, host, fixtures = verify_build(originals, build_ref, report['lineage'], handoff)
    cli = supply / CLI
    if loader:
        for image in (host, cli):
            image.chmod(image.stat().st_mode | 0o111)
    npm = output / 'npm-originals'
    npm.mkdir()
    lock = commander_lock()
    # Verify the archives before making independent copies for file-only replay.
    verified_npm(args.npm_cache.resolve(), lock)
    for name in npm_filenames(lock):
        shutil.copyfile(args.npm_cache / name, npm / name)
    contents = verified_npm(npm, lock)
    report['npm'] = {name: identity(npm / name) for name in npm_filenames(lock)}
    app = ROOT / APP
    require(identity(app)['sha256'] == APP_SHA256, 'Commander application fixture differs')
    environment = {name: value for name, value in node_environment().items() if name.upper() != 'PATH'}
    environment['PATH'] = ''
    for modes in CONTRACTS.values():
        for mode in modes:
            here = output / 'cases' / mode
            entry = case_entry(mode)
            if mode in CONTRACTS[FILE_CASE]:
                npm_inputs.materialize(here, {'commander': contents}, lock, NPM_LOCK_SHA256)
                source = app
            else:
                here.mkdir(parents=True)
                source = fixtures[f'{FIXTURES}/{entry}']
            shutil.copyfile(source, here / entry)
            if 'input.txt' in EXPECTED[mode]:
                (here / 'input.txt').write_bytes(EXPECTED[mode]['input.txt'])
            row = report['cases'][mode] = dict(artifact=identity(cli if mode == 'legacy' else host),
                                               files={entry: identity(here / entry)})
            row['command'] = supervised(case_argv(loader, row, mode), here, TIMEOUT, environment,
                                        OUTPUT_LIMIT, stdio='regular-files')
            row['files'].update({name: identity(here / name) for name in EXPECTED[mode] if (here / name).is_file()})
    results = replay(originals, report, report['lineage'], handoff, report['target'])
    report.update(status='pass' if all(row['status'] == 'pass' for row in results['contracts'].values()) else 'fail',
                  replay=results)


def read_npm(originals, lane, directory, local, lock):
    from m3_native_matrix import case_file, owned_directory

    cache = directory / 'npm-originals'
    actual = owned_directory(originals, directory, local, cache)
    filenames = npm_filenames(lock)
    verify_fixture_tree(actual, set(filenames), 'Commander npm originals')
    require(lane['npm'].keys() == set(filenames), 'Commander npm original inventory differs')
    package = lock['packages']['commander']
    for key, name in zip(('archive', 'registry'), filenames, strict=True):
        ref = lane['npm'][name]
        case_file(originals, ref, cache / name, actual / name,
                  limit=package[key]['size_bytes'], single_link=True)
        originals.file(ref)
    verified_npm(actual, lock)


def raw_output(mode):
    if mode in CONTRACTS[FILE_CASE]:
        result = 'matches' if mode == 'budget-fit' else 'absent'
        return f'Commander {mode}: destination {result}, application finished, native resources retired, host alive\n'.encode()
    if mode == 'legacy':
        return b''
    return f'Commander {mode}: heap ceiling honored, terminal cause preserved, resources retired\n'.encode()


def verify_case(originals, row, mode, target, directory, local, launcher, entry_ref, lock):
    from m3_native_matrix import (case_capture_paths, case_file, check_command, check_invocation, owned_directory,
                                  preflight_complete_capture, preflight_regular_capture, verify_bounded_leader_exit)

    here = directory / 'cases' / mode
    cwd = owned_directory(originals, directory, local, here)
    command = row['command']
    require(command['argv'] == case_argv(launcher, row, mode) and public_c.record_path(command['cwd']) == here
            and type(command['pid']) is int and command['pid'] > 0
            and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == OUTPUT_LIMIT
            and command['product_cleanup_claimed'] is False, 'Commander invocation, bounds or exit differs')
    public_c.verify_interval(command)
    verify_bounded_leader_exit(command)
    preflight_complete_capture(command)
    preflight_regular_capture(originals, directory, local, here, command, target, OUTPUT_LIMIT)
    capture = owned_directory(originals, directory, local, here.with_name(mode + '-capture'))
    verify_fixture_tree(capture, {path.name for path in case_capture_paths(here, target)}, 'Commander raw captures')
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, str(here))

    entry = case_entry(mode)
    expected = {entry: entry_ref, **{name: public_c.blob(data) for name, data in EXPECTED[mode].items()}}
    require(row['files'].keys() == expected.keys(), 'Commander retained observation inventory differs')
    for name, ref in row['files'].items():
        case_file(originals, ref, here / name, cwd / name, limit=expected[name]['size_bytes'], single_link=True)
        require(public_c.fingerprint(ref) == public_c.fingerprint(expected[name]), f'Commander observation differs: {name}')
        originals.file(ref)
    if mode in CONTRACTS[FILE_CASE]:
        npm_inputs.verify_materialized(cwd, lock, NPM_LOCK_SHA256, case_files=expected)
    else:
        verify_fixture_tree(cwd, expected.keys(), 'Commander stack fixture')
    stdout, stderr = (originals.file(command['logs'][stream]).read_bytes() for stream in ('stdout', 'stderr'))
    if target == 'win-x64':
        stdout, stderr = stdout.replace(b'\r\n', b'\n'), stderr.replace(b'\r\n', b'\n')
    require(stdout == raw_output(mode) and stderr == STDERR.get(mode, b''), 'Commander stdout or stderr differs')
    return {'stdin': command['stdin'], **command['logs']}


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS, same_actual_leaf

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False and lane['host']['measurement'] == public_c.HOST_MEASUREMENT,
            'Select the native Commander Host and stack lane')
    public_c.verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane['lineage']), originals.file(handoff_ref)),
            'Commander run used a different supply receipt')
    producer, host, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    require((lane['ci'] is None) == (producer['ci'] is None), 'Commander run CI provenance differs')
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'Commander run used a different workflow supply')
    directory, native_build, launcher = public_c.native_launcher(originals, lane, handoff, target)
    cli_ref, = handoff['primary_artifacts']
    cli, = (item for item in producer['artifacts'] if item['name'] == 'qaplet')
    source_supply = public_c.record_path(handoff['supplier']['path']).parent.parent
    cli_path = public_c.selected_file(originals, cli_ref, source_supply / CLI)
    require(cli['audit']['status'] == 'pass' and public_c.fingerprint(cli) == public_c.fingerprint(cli_ref)
            and not same_actual_leaf(host, cli_path), 'Commander legacy route requires the audited product CLI')
    local = originals.path(str(directory))
    lock = commander_lock()
    app = identity(ROOT / APP)
    require(app['sha256'] == APP_SHA256, 'Commander application fixture differs')
    rows = lane['cases']
    require(isinstance(rows, dict) and rows.keys() <= {mode for modes in CONTRACTS.values() for mode in modes},
            'Unexpected Commander mode')
    errors = (*CASE_REPLAY_ERRORS, npm_inputs.InputError, tarfile.TarError)
    npm_error = None
    if rows.keys() & set(CONTRACTS[FILE_CASE]):
        try:
            read_npm(originals, lane, directory, local, lock)
        except errors as error:
            npm_error = str(error)
    ordinary, controlled, contracts = {}, {}, {}
    for contract, modes in CONTRACTS.items():
        results = controlled if contract == HEAP_CASE else ordinary
        kind = HEAP_KIND if contract == HEAP_CASE else public_c.ORDINARY
        for mode in modes:
            outcome = results[mode] = dict(kind=kind, status='not_run')
            if mode not in rows:
                continue
            try:
                row = rows[mode]
                if contract == FILE_CASE:
                    require(npm_error is None, npm_error)
                    entry = app
                else:
                    entry = identity(fixtures[f'{FIXTURES}/{case_entry(mode)}'])
                expected = native_build.parent / CLI if mode == 'legacy' else native_build / public_c.ARTIFACTS / (HOST + '.com')
                artifact = cli_path if mode == 'legacy' else host
                require(public_c.selected_file(originals, row['artifact'], expected) == artifact,
                        'Commander mode used a different audited image')
                raw = verify_case(originals, row, mode, target, directory, local, launcher, entry, lock)
                outcome.update(status='pass', raw=raw, files=row['files'],
                               supervisor_cleanup=row['command']['supervisor_cleanup'])
            except errors as error:
                outcome.update(status='fail', reason=str(error))
        statuses = {results[mode]['status'] for mode in modes}
        status = 'fail' if 'fail' in statuses else 'not_run' if 'not_run' in statuses else 'pass'
        contracts[contract] = dict(status=status, modes=list(modes), kind=kind)
    return dict(ordinary=ordinary, controlled=controlled, contracts=contracts)
