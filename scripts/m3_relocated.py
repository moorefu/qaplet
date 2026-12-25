# SPDX-License-Identifier: MIT
"""Build and replay the portable Node SDK example outside the checkout."""
from functools import partial
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import shutil
import tempfile
from zipfile import ZipFile

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, TIMEOUT, host_logs, native_launcher,
                             record_path, require, selected_file, verify_receipt_lineage)
from module_format import STREAMS, compile_consumer
from m3_sync_files import owned_directory, preflight_file
from node_oracle import supervised
from sdk import check_package
import sdk_node_example as example
from startup import check_ci_commit
from workflow_support import identity, workspace, write_json


SCOPE = 'relocated'
RELOCATION = '43-same-supply-relocated'
ENTRY_BOUNDARY = '03-sdk-entry-boundary'
HOST = example.HOST.removesuffix('.com')
ENTRY_HOST = 'qaplet-node-entry-boundary'
FIXTURES = 'sdk/modules'
MINIMAL = FIXTURES + '/node-minimal.mjs'
ENTRY_FIXTURES = ('node-minimal.mjs', 'node-owner.mjs', 'node-active-wait.mjs', 'node-throw.mjs', 'node-limit.mjs')
MODES = ('stdout', 'stderr', 'stop', 'abi', 'unset', 'unsafe')
EXAMPLE_CASES = (*('host-' + mode for mode in MODES), 'cli-capabilities', 'cli-missing-entry', 'cli-missing-import')
CONTRACTS = {RELOCATION: (*EXAMPLE_CASES, 'cli-file'), ENTRY_BOUNDARY: ('entry-boundary',)}
ENTRY_STDOUT = b'M3 explicit mode, one start, same-application drive, eval rejection and close: pass\n'
TEMP_PREFIX = 'qaplet SDK relocated '
OUTPUT_LIMIT = 2 * 1024 * 1024
DRIVER = 'scripts/sdk_node_example.py'
LAUNCHER_DIRECTORY = 'native-launcher'


class RelocationBuild(public_c.PackageBuild):
    def input_sources(self):
        sources = super().input_sources()
        sources['sdk/application-node.c'] = 'examples/application-node.c'
        return sources


SPEC = RelocationBuild(SCOPE, FIXTURES, ('application-node.mjs', *ENTRY_FIXTURES), {
    HOST: ('application-node.c', 'application-node.c', ()),
    ENTRY_HOST: ('host-m3-runtime.c', 'sdk_m3_runtime.c', ()),
}, 'relocated_consumers', {ENTRY_HOST: ('-DSDK_STANDALONE',)})


def build(args, producer, handoff_ref, handoff):
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=DRIVER)


def run_additional(directory, work, loader, entry_host):
    records = {}
    for name, argv in (('cli-file', ['qaplet.com', 'run', '--compat=node', str(work / MINIMAL)]),
                       ('entry-boundary', [entry_host.name, str(work / MINIMAL)])):
        cwd = work / 'application data' / name
        cwd.mkdir(parents=True)
        environment = example.runtime_environment(cwd)
        command = supervised([*map(str, loader), str(work / argv[0]), *argv[1:]], directory / name,
                             TIMEOUT, environment, OUTPUT_LIMIT, stdio='regular-files', cwd=cwd)
        command['runtime_environment'] = environment
        records[name] = command
    return records


def launcher_destination(package, basename):
    members = {member['file']: member for member in package['members']}
    packaged = members.get(basename)
    if packaged is None:
        return basename, None
    require(all(PurePosixPath(name).parts[0] != LAUNCHER_DIRECTORY for name in members),
            'Relocation launcher directory overlaps the sealed SDK package')
    return f'{LAUNCHER_DIRECTORY}/{basename}', packaged


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), host_logs=host_logs(report['commands']),
                  main_checkout=workspace(public_c.ROOT)['main_checkout'])
    producer, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    archive = supply / 'sdk/artifacts/qaplet-sdk.zip'
    cli = supply / 'sdk/artifacts/qaplet.com'
    suite_dir = output / 'suite'
    suite_dir.mkdir()
    suite = dict(host=report['host'], commands=[], cases=[])
    with tempfile.TemporaryDirectory(prefix=TEMP_PREFIX) as directory:
        work = Path(directory).resolve()
        require(all(not work.is_relative_to(Path(path).resolve()) for path in
                    (report['workspace'], report['main_checkout'], supply, output)), 'Relocation must be external')
        suite['execution_directory'] = str(work)
        with ZipFile(archive) as package:
            package.extractall(work)
        check_package(producer, work, check_archive=False)
        inputs = {path.name: identity(path) for path in artifacts.values()}
        for path in artifacts.values():
            local = work / path.name
            shutil.copyfile(path, local)
            local.chmod(0o755)
        local_inputs = {**inputs, **{name: identity(path) for name, path in fixtures.items()},
                        'qaplet.com': identity(cli)}
        launch = []
        if loader:
            original = Path(loader[0])
            relative, packaged = launcher_destination(producer['package'], original.name)
            local = work / relative
            if packaged is not None:
                local.parent.mkdir()
                local_inputs[original.name] = packaged
            shutil.copyfile(original, local)
            local.chmod(0o755)
            launch = [local]
            local_inputs[relative] = report['loader']
        suite['inputs_before'] = snapshot(work, local_inputs)
        selected = example.selected_inputs(producer['package'], inputs[example.HOST], report['loader'] if launch else None)
        example.run_cases(suite, suite_dir, work, work / example.HOST, launch, TIMEOUT, selected)
        suite['additional'] = run_additional(suite_dir, work, launch, work / (ENTRY_HOST + '.com'))
        check_package(producer, work, check_archive=False)
        suite['inputs_after'] = snapshot(work, local_inputs)
    suite['execution_directory_removed'] = not work.exists()
    example.verify_bytes(archive, producer['package'])
    report['observer'] = identity(example.__file__)
    report['package_reader'] = identity(public_c.ROOT / 'scripts/sdk.py')
    write_json(suite_dir / 'observations.json', suite)
    report['suite'] = identity(suite_dir / 'observations.json')
    result = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(replay=result, status='pass' if all(row['status'] == 'pass' for row in result['contracts'].values())
                  else 'fail')


def snapshot(work, inputs):
    return {name: example.verify_bytes(work / name, ref) for name, ref in inputs.items()}


def verify_environment(command, target, cwd):
    expected = dict(PATH='', LANG='C.UTF-8', TZ='UTC', TMPDIR=cwd, TEMP=cwd, TMP=cwd)
    environment = command.get('runtime_environment')
    require(isinstance(environment, dict) and all(isinstance(key, str) and isinstance(value, str) and '\0' not in value
            for key, value in environment.items()) and all(environment.get(key) == value for key, value in expected.items()),
            'Relocation requires the frozen host-only environment')
    extras = environment.keys() - expected.keys()
    allowed = {'SYSTEMROOT', 'WINDIR', 'SYSTEMDRIVE'} if target == 'win-x64' else set()
    normalized = {key.upper() for key in extras}
    require(normalized <= allowed and len(extras) == len(normalized),
            'Relocation requires the frozen host-only environment')


def verify_capture(originals, command, directory, name, cwd, target, argv, code, stdin):
    from m3_native_matrix import (DARWIN_CLEANUP_LOG_LIMIT, check_command, check_stdio_cleanup,
                                  observed_leader_running_time, preflight_complete_capture)

    require(command['argv'] == argv and command['cwd'] == cwd and type(command['exit_code']) is int
            and command['exit_code'] == code and command['product_cleanup_claimed'] is False,
            f'Relocation invocation, working directory or exit differs: {name}')
    require(type(command['pid']) is int and command['pid'] > 0 and
            type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT and
            type(command['max_output_bytes']) is int and command['max_output_bytes'] == OUTPUT_LIMIT,
            f'Relocation process or execution bounds differ: {name}')
    require(observed_leader_running_time(command) <= TIMEOUT,
            f'Relocation command exceeded its watchdog bounds: {name}')
    verify_environment(command, target, cwd)
    require(command['logs'].keys() == {'stdout', 'stderr'}, 'Relocation capture stream inventory differs')
    refs = {'stdin': command['stdin'], **command['logs']}
    logs = {filename: refs[stream] for stream, filename in STREAMS.items()}
    group = command['supervisor_cleanup'].get('darwin_group')
    if target.startswith('darwin-'):
        for phase in ('before', 'after'):
            require(group[phase]['logs'].keys() == {'stdout', 'stderr'}, 'Incomplete Darwin cleanup originals')
            logs.update({f'group-{phase}.{stream}.log': ref for stream, ref in group[phase]['logs'].items()})
    else:
        require(group is None, 'Unexpected Darwin cleanup originals')
    capture = directory / (name + '-capture')
    local = owned_directory(originals, capture, originals.path(str(directory)) / capture.name)
    require({path.name for path in local.iterdir()} == logs.keys(), 'Relocation capture file inventory differs')
    for filename, ref in logs.items():
        limit = DARWIN_CLEANUP_LOG_LIMIT if filename.startswith('group-') else OUTPUT_LIMIT
        preflight_file(originals, ref, capture / filename, local / filename, limit,
                       exact=len(stdin) if filename == 'stdin.bin' else None)
    preflight_complete_capture(command)
    check_command(originals, command, passed=True)
    check_stdio_cleanup(originals, command, {'stdio': 'pipes' if name == 'host-unsafe' else 'regular-files',
                                             'stdin_bytes': stdin}, target, cwd, refs['stdin'], capture_dir=capture)
    return tuple(originals.file(refs[stream]).read_bytes() for stream in ('stdout', 'stderr'))


def verify_sidecars(originals, row, name, directory):
    expected = {'host.jsonl', 'instance-closed.json'}
    if name in ('host-stdout', 'host-stderr', 'host-stop'):
        expected.update(('instance-open.json', 'static.json'))
    sidecars = directory / (name + '-files')
    local = owned_directory(originals, sidecars, originals.path(str(directory)) / sidecars.name)
    files = {record_path(item['path']).name: item for item in row['local_files']}
    require(len(row['local_files']) == len(expected) and files.keys() == expected and
            {path.name for path in local.iterdir()} == expected, 'Relocation sidecar inventory differs')
    for filename, item in files.items():
        preflight_file(originals, item, sidecars / filename, local / filename, OUTPUT_LIMIT)
    for line in originals.file(files['host.jsonl']).read_bytes().splitlines():
        event = json.loads(line)
        require(isinstance(event.pop('stage'), str) and all(type(value) is int or
                (isinstance(value, list) and all(type(item) is int for item in value))
                for value in event.values()), 'Relocation Host observations require integer fields')


def verify_relocation(originals, ref, suite, directory, work, target, handoff, producer, host, loader, launch):
    from m3_native_matrix import replay_relocation_cases

    missing = suite['missing_import_fixture']
    missing_path = directory / 'missing import.mjs'
    preflight_file(originals, missing, missing_path, originals.path(str(directory)) / missing_path.name, 64)
    replay_relocation_cases(originals, ref, suite, target, handoff, producer, host, loader, EXAMPLE_CASES, current=True)
    verify_additional(originals, suite, directory, work, target, launch, 'cli-file')


def verify_additional(originals, suite, directory, work, target, launch, name):
    if name == 'cli-file':
        argv, expected = [str(work / 'qaplet.com'), 'run', '--compat=node', str(work / MINIMAL)], b''
    else:
        argv, expected = [str(work / (ENTRY_HOST + '.com')), str(work / MINIMAL)], ENTRY_STDOUT
    actual = verify_capture(originals, suite['additional'][name], directory, name,
                            str(work / 'application data' / name), target, launch + argv, 0, b'')
    require(actual == (expected, b''), f'Relocation raw result differs: {name}')


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the current native relocation lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    require(lane['ci'] is None or lane['ci']['run_id'] == producer['ci']['run_id'], 'Relocation used another workflow')
    lane_dir, native_build, launch_source = native_launcher(originals, lane, handoff, target)
    producer_supply = record_path(handoff['supplier']['path']).parent.parent
    require(originals.path(str(native_build)) == originals.path(str(producer_supply / SCOPE)),
            'Relocation executable supply is outside the selected directory')
    for name, source in (('observer', DRIVER), ('package_reader', 'scripts/sdk.py')):
        recorded = lane[name]
        recipe, = [row for row in producer['sdk_recipe']['files'] if row['path'] == source]
        require(public_c.fingerprint(recorded) == public_c.fingerprint(recipe) ==
                public_c.fingerprint(identity(public_c.ROOT / source)) and
                record_path(recorded['path']) == record_path(lane['workspace']) / source,
                'Relocation observer or package reader differs from the sealed recipe')
    ref = lane['suite']
    directory = lane_dir / 'suite'
    selected_file(originals, ref, directory / 'observations.json')
    suite = originals.read(ref)
    path_type = PureWindowsPath if target == 'win-x64' else PurePosixPath
    work = path_type(suite['execution_directory'])
    require(work.is_absolute() and '..' not in work.parts and str(work) == suite['execution_directory']
            and work.name.startswith(TEMP_PREFIX) and suite['execution_directory_removed'] is True
            and all(not work.is_relative_to(path_type(root)) for root in
                    (lane['workspace'], lane['main_checkout'], str(native_build.parent), str(lane_dir)))
            and suite['host'] == lane['host'], 'Relocation directory or native host observation differs')
    loader = lane['loader'] if launch_source else None
    launch = []
    inputs = {path.name: identity(path) for path in artifacts.values()}
    inputs.update({name: identity(path) for name, path in fixtures.items()})
    inputs['qaplet.com'], = [row for row in producer['package']['members'] if row['file'] == 'qaplet.com']
    if loader:
        basename = record_path(loader['path']).name
        relative, packaged = launcher_destination(producer['package'], basename)
        if packaged is not None:
            inputs[basename] = packaged
        inputs[relative] = loader
        launch = [str(work / relative)]
    for phase in ('inputs_before', 'inputs_after'):
        require(suite[phase].keys() == inputs.keys(), 'Relocation copied input inventory differs')
        for name, expected in inputs.items():
            actual = suite[phase][name]
            require(actual['path'] == str(work / name) and public_c.fingerprint(actual) == public_c.fingerprint(expected),
                    f'Relocation copied path or input bytes differ: {name}')
    require(suite['additional'].keys() == {'cli-file', 'entry-boundary'}, 'Relocation direct entry inventory differs')
    outcomes = {}
    for case_id, check in (
        (RELOCATION, partial(verify_relocation, originals, ref, suite, directory, work, target, handoff, producer,
                             inputs[example.HOST], loader, launch)),
        (ENTRY_BOUNDARY, partial(verify_additional, originals, suite, directory, work, target, launch, 'entry-boundary')),
    ):
        try:
            check()
            outcomes[case_id] = {'status': 'pass', 'cases': list(CONTRACTS[case_id])}
        except CASE_REPLAY_ERRORS as error:
            outcomes[case_id] = {'status': 'fail', 'reason': str(error)}
    return {'contracts': outcomes}
