#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and replay the sealed SDK's external public C checkpoint cases."""
from dataclasses import dataclass, field, replace
import hashlib
import platform
import shutil
from pathlib import Path, PurePosixPath
import stat
from types import SimpleNamespace
import tempfile
from zipfile import ZipFile

from build_ape import BuildError, FORBIDDEN, headers
from core_gate import interval
from foundation import decode, host_facts
from input_lock import InputLock, check_portable_helper, consume_identity
from m2_fixture_binding import verify_link_inputs
from native_toolchain import recheck
from sdk import check_package
from node_oracle import TARGETS
import sdk_node_checkpoints
from sdk_node_format import regular_case
from sdk_node_mixed import require_identity
from startup import check_ci_commit
from workflow_support import identity, workspace, write_json


ROOT = Path(__file__).resolve().parents[1]
BUILD = 'checkpoint-c/build.json'
ARTIFACTS = 'artifacts'
FIXTURES = 'sdk/node-checkpoints'
ORDINARY = 'ordinary'
HELD = 'controlled-held-executor'
ALLOCATION = 'controlled-allocation'
TIMEOUT = 30
COMPILE_TIMEOUT = 300
HOST_MEASUREMENT = 'Python platform and native OS page-size API'
HOSTS = {
    'qaplet-node-checkpoints': ('host-node-checkpoints.c', 'sdk_node_checkpoints.c', ()),
    'qaplet-node-checkpoint-faults': ('node-checkpoint-faults.c', 'sdk_node_checkpoints_faults.c', ('calloc', 'malloc')),
}
PUBLIC_HOST, ALLOCATION_HOST = HOSTS
PUBLIC_ARCHIVES = ('sdk/lib/libqaplet.a', 'sdk/lib/.aarch64/libqaplet.a')
PUBLIC_HEADER = 'sdk/include/qaplet.h'
MODES = {
    **{mode: (PUBLIC_HOST, fixture, HELD if mode in ('held-stop', 'held-exception') else ORDINARY)
       for mode, fixture in sdk_node_checkpoints.CASES.items()},
    **{'allocation-' + kind: (ALLOCATION_HOST, 'allocation-' + kind + '.mjs', ALLOCATION)
       for kind in ('native', 'engine')},
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


@dataclass(frozen=True)
class PackageBuild:
    scope: str
    fixtures: str
    fixture_files: tuple
    hosts: dict
    consumers: str
    compile_defines: dict = field(default_factory=dict)
    reviewed_inputs: dict = field(default_factory=dict)
    sealed_files: tuple = ()
    extra_sources: dict = field(default_factory=dict)

    @property
    def receipt(self):
        return self.scope + '/build.json'

    def link_inputs(self, name):
        return (self.hosts[name], self.compile_defines.get(name, ()), self.extra_sources.get(name, ()),
                self.reviewed_inputs.get("sdk/" + self.hosts[name][0]))

    def excluding(self, hosts):
        return replace(self, hosts={k: v for k, v in self.hosts.items() if k not in hosts},
                       extra_sources={k: v for k, v in self.extra_sources.items() if k not in hosts})

    def input_sources(self):
        sources = {f'sdk/{source}': f'tests/native/{repo}' for source, repo, _ in self.hosts.values()}
        for units in self.extra_sources.values():
            sources.update({f'sdk/{source}': f'tests/native/{repo}' for source, repo in units})
        sources[PUBLIC_HEADER] = 'include/qaplet.h'
        for name in self.fixture_files:
            member = PurePosixPath(self.fixtures) / name
            sources[str(member)] = 'tests/fixtures/' + str(member.relative_to('sdk'))
        return sources


CHECKPOINT_BUILD = PackageBuild('checkpoint-c', FIXTURES, tuple(row[1] for row in MODES.values()),
                                HOSTS, 'node_checkpoint_consumers')


def reviewed_input(spec, name, sealed, product_source=ROOT):
    require(name not in sealed.namelist(), f'Standalone consumer input shadows an SDK member: {name}')
    source = spec.input_sources()[name]
    data = (product_source / source).read_bytes()
    require(blob(data)['sha256'] == spec.reviewed_inputs[name],
            f'Standalone consumer input changed since review: {source}')
    return data


def record_path(path):
    return PurePosixPath(str(path).replace('\\', '/'))


def blob(data):
    return {'sha256': hashlib.sha256(data).hexdigest(), 'size_bytes': len(data)}


def fingerprint(record):
    require(type(record['size_bytes']) is int, 'Byte length must be an integer')
    return {key: record[key] for key in ('sha256', 'size_bytes')}


def bound_leaf(originals, recorded, expected):
    """Bind a physical regular file without hashing or reading its contents."""
    reason = f'Unexpected checkpoint original path: {recorded}'
    require(isinstance(recorded, str), reason)
    leaf = originals.path(str(expected.parent)) / expected.name
    info = leaf.lstat()
    require(stat.S_ISREG(info.st_mode) and
            not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT, reason)
    resolved = originals.path(recorded)
    require(resolved == leaf and resolved.samefile(leaf), reason)
    return resolved, info


def bound_file(originals, record, expected):
    fingerprint(record)
    bound_leaf(originals, record['path'], expected)
    return originals.file(record)


def selected_file(originals, record, expected):
    require(record_path(record['path']) == expected, f'Unexpected checkpoint original path: {record["path"]}')
    return bound_file(originals, record, expected)


def verify_interval(record):
    require(all(isinstance(record.get(field), str) for field in ('started_at', 'finished_at')),
            'Checkpoint command timestamps must be strings')
    interval(record)


def verify_receipt_lineage(record, handoff_ref, handoff):
    require(all(record[key] == handoff[key] for key in ('source', 'recipe', 'sdk')) and
            fingerprint(record['lineage']) == fingerprint(handoff_ref),
            'Checkpoint source, recipe, SDK or lineage differs')


def verified_input_lock(originals, producer):
    if not originals.frozen_product_checkout:
        return consume_identity(producer, {})
    locked = InputLock(originals.product_checkout / 'toolchains/qaplet.lock.json')
    require(not producer.get('controlled_probe') and producer['input_lock'] == locked.identity(),
            'Supplied producer resolved different unified v3 inputs')
    return locked


def checked_sdk(originals, handoff):
    producer = originals.read(handoff['supplier'])
    archive = originals.file(handoff['archive'])
    require((producer['report_kind'], producer['scope'], producer['status'], producer['host']['os']) ==
            ('qaplet-sdk', 'build', 'pass', 'Linux'), 'Checkpoint requires a passing Ubuntu SDK producer')
    recipe = producer['sdk_recipe']
    require((recipe['git_commit'], recipe['sha256'], producer['sdk']['sha256']) ==
            (handoff['source'], handoff['recipe'], handoff['sdk']) and recipe['working_tree_dirty'] is False and
            fingerprint(producer['package']) == fingerprint(handoff['archive']),
            'Checkpoint supplier differs from the selected sealed SDK')
    verified_input_lock(originals, producer)
    check_package(producer, archive.parent)
    return producer, archive


def build(args, producer, handoff_ref, handoff, spec=CHECKPOINT_BUILD,
          compile_consumers=sdk_node_checkpoints.compile_consumers):
    host = host_facts()
    host['measurement'] = HOST_MEASUREMENT
    require(host['os'] == 'Linux' and host['execution_arch'] == host['cpu'] == 'x86_64' and
            platform.freedesktop_os_release().get('ID') == 'ubuntu',
            f'{spec.scope} consumers must be compiled on native Ubuntu x64')
    supply = args.supply.resolve()
    report_path = supply / spec.receipt
    output = report_path.parent
    output.mkdir()
    originals = output / 'evidence'
    originals.mkdir()
    shared = getattr(args, 'shared_sdk', None) is producer
    if not shared:
        check_package(producer, supply / 'sdk/artifacts')
    require_identity(supply / 'sdk/build.json', handoff['supplier'])
    archive = supply / 'sdk/artifacts/qaplet-sdk.zip'
    require_identity(archive, handoff['archive'])
    options = SimpleNamespace(controlled_probe=False, timeout=TIMEOUT, compile_timeout=COMPILE_TIMEOUT,
                              helper_source_cache=Path(workspace(ROOT)['cache_root']) / 'sources/ape-loader')
    native = producer['native_toolchain']
    tree = Path(native['tree'])
    helpers = producer['portable_helpers']
    locked = consume_identity(producer, {})
    check_portable_helper(helpers, locked)
    original_tree = Path(native['original_tree'])
    report = dict(schema=f'qaplet-m3-{spec.scope}-build.v1', status='fail', host=host,
                  distribution='ubuntu', ci=producer['ci'], lineage=handoff_ref, source=handoff['source'],
                  recipe=handoff['recipe'], sdk=handoff['sdk'], supplier=handoff['supplier'],
                  archive=handoff['archive'], commands=[], artifacts=[], inputs={}, build_logs={})
    try:
        if not shared:
            recheck(native, original_tree, locked.component('cosmocc'))
        main = Path(workspace(ROOT)['main_checkout'])
        with tempfile.TemporaryDirectory(prefix=f'qaplet-m3-{spec.scope}-') as temporary, ZipFile(archive) as sealed:
            external = Path(temporary).resolve()
            require(not external.is_relative_to(main) and not external.is_relative_to(ROOT),
                    'Compile public C consumers outside the source checkout')
            report['external'] = str(external)
            sources = spec.input_sources()
            require(spec.reviewed_inputs.keys() <= sources.keys(),
                    'Reviewed standalone inputs must be public C source or fixture inputs')
            for name in sorted({*PUBLIC_ARCHIVES, *sources, *spec.sealed_files}):
                data = (reviewed_input(spec, name, sealed) if name in spec.reviewed_inputs
                        else sealed.read(name))
                actual, retained = external / name, output / 'inputs' / name
                for path in (actual, retained):
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                report['inputs'][name] = {'actual': identity(actual), 'retained': identity(retained)}
            artifacts = output / ARTIFACTS
            artifacts.mkdir()
            reused = getattr(args, 'reuse', {})
            if reused:
                report['reused'] = {}
                report['packing'] = []
                for host, (owner, other) in reused.items():
                    original = supply / owner.scope / ARTIFACTS / (other + '.com')
                    local = artifacts / (host + '.com')
                    shutil.copyfile(original, local)
                    report['reused'][host] = dict(scope=owner.scope, host=other, build=identity(supply / owner.receipt),
                                                  image=require_identity(local, identity(original)))
            compile_consumers(options, report, originals, tree, helpers,
                              external / 'sdk', external / 'build', artifacts,
                              **({'spec': spec.excluding(reused)} if reused else {}))
            for name, record in report['inputs'].items():
                require_identity(external / name, record['actual'])
        report['external_removed'] = not external.exists()
        if not shared:
            recheck(native, original_tree, locked.component('cosmocc'))
        require_identity(archive, handoff['archive'])
        for command in report['commands']:
            for stream in ('stdout_log', 'stderr_log'):
                path = Path(command[stream])
                report['build_logs'][path.name] = identity(path)
        report['status'] = 'pass'
    finally:
        write_json(report_path, report)
    return 0


def verify_build_command(originals, record, argv, cwd, logs, directory, label, timeout):
    require(record['argv'] == list(map(str, argv)) and record['cwd'] == str(cwd) and
            type(record['exit_code']) is int and record['exit_code'] == 0 and
            record['timed_out'] is False and type(record['timeout_seconds']) is int and
            record['timeout_seconds'] == timeout, f'Checkpoint build command differs: {label}')
    verify_interval(record)
    result = []
    for stream in ('stdout', 'stderr'):
        filename = f'{label}.{stream}.log'
        recorded = logs[filename]
        require(record[stream + '_log'] == recorded['path'], f'Checkpoint build capture differs: {filename}')
        result.append(selected_file(originals, recorded, directory / filename).read_bytes())
    return result[0]


def verify_build(originals, build_ref, handoff_ref, handoff, spec=CHECKPOINT_BUILD,
                 driver='scripts/sdk_node_checkpoints.py', *, archived_reviewed_inputs=False):
    producer, archive = checked_sdk(originals, handoff)
    supply = record_path(handoff['supplier']['path']).parent.parent
    root = supply / spec.scope
    bound_file(originals, build_ref, root / 'build.json')
    report = originals.read(build_ref)
    verify_receipt_lineage(report, handoff_ref, handoff)
    require((report['schema'], report['status'], report['distribution'], report['host']['os'],
             report['host']['cpu'], report['host']['execution_arch'], report['host']['execution_mode']) ==
            (f'qaplet-m3-{spec.scope}-build.v1', 'pass', 'ubuntu', 'Linux', 'x86_64', 'x86_64', 'native') and
            report['external_removed'] is True and report['supplier'] == handoff['supplier'] and
            report['archive'] == handoff['archive'], 'Missing same-supply Ubuntu checkpoint build evidence')
    check_ci_commit(producer, report)
    require(report['ci'] == producer['ci'], 'Checkpoint build ran outside its SDK supply job')
    external = record_path(report['external'])
    checkout = record_path(handoff['workspace'])
    require(external.is_absolute() and '..' not in external.parts and not external.is_relative_to(checkout)
            and external.name.startswith(f'qaplet-m3-{spec.scope}-'), 'Checkpoint build directory was not external')
    members = {row['file']: row for row in producer['package']['members']}
    sources = spec.input_sources()
    require(spec.reviewed_inputs.keys() <= sources.keys() and not spec.reviewed_inputs.keys() & members.keys(),
            'Reviewed standalone inputs must be public C source or fixture inputs outside the sealed SDK')
    require(set(report['inputs']) == {*PUBLIC_ARCHIVES, *sources, *spec.sealed_files},
            'Public C sealed compiler and fixture input inventory differs')
    retained = {}
    with ZipFile(archive) as sealed:
        for name, record in report['inputs'].items():
            path = selected_file(originals, record['retained'], root / 'inputs' / name)
            if name in spec.reviewed_inputs:
                if archived_reviewed_inputs:
                    data = path.read_bytes()
                    require(blob(data)['sha256'] == spec.reviewed_inputs[name],
                            f'Archived standalone input differs from reviewed bytes: {name}')
                else:
                    data = reviewed_input(spec, name, sealed, originals.product_checkout)
            else:
                data = sealed.read(name)
            expected = blob(data)
            if name not in spec.reviewed_inputs:
                require(expected == fingerprint(members[name]), f'Input differs from the sealed SDK inventory: {name}')
            require(record_path(record['actual']['path']) == external / name and
                    fingerprint(record['actual']) == expected and path.read_bytes() == data,
                    f'Public C compiler or fixture input differs: {name}')
            retained[name] = path
    recipe = {entry['path']: entry for entry in producer['sdk_recipe']['files']}
    for name, source in sources.items():
        if name in spec.reviewed_inputs:
            continue
        require(fingerprint(identity(originals.product_checkout / source)) == fingerprint(recipe[source]) == fingerprint(members[name]),
                f'Checkpoint input differs from the reviewed source recipe: {source}')
    if driver:
        require(fingerprint(identity(originals.product_checkout / driver)) == fingerprint(recipe[driver]),
                'Public C build driver differs from the reviewed source recipe')
    reused = report.get("reused", {})
    artifacts = verify_artifacts(originals, report, producer, root, external, checkout,
                                 spec.excluding(reused) if reused else spec)
    if reused:
        # A borrowed executable must resolve to an independently audited, same-supply build.
        from verification_public_c import CLIENTS, recipe
        owners = {recipe(client).scope: recipe(client) for client in CLIENTS.values()}
        for name, link in reused.items():
            owner, host = owners[link["scope"]], link["host"]
            require(owner.scope != spec.scope and owner.link_inputs(host) == spec.link_inputs(name),
                    "Mismatched public consumer recipe")
            bound_file(originals, link["build"], supply / owner.receipt)
            require(not originals.read(link["build"]).get("reused"), "Chained consumer references are invalid")
            _, compiled, _ = verify_build(originals, link["build"], handoff_ref, handoff, owner, driver=None)
            image = selected_file(originals, link["image"], root / ARTIFACTS / (name + ".com"))
            require_identity(image, identity(compiled[host]))
            artifacts[name] = image
    fixture_members = (str(PurePosixPath(spec.fixtures) / name) for name in spec.fixture_files)
    fixture_inputs = {name: retained[name] for name in fixture_members}
    fixture_inputs.update({name: retained[name] for name in spec.sealed_files})
    return producer, artifacts, fixture_inputs


def verify_artifacts(originals, report, producer, root, external, checkout, spec):
    tree = record_path(producer['native_toolchain']['tree']) / 'bin'
    helpers = producer['portable_helpers']
    locked = verified_input_lock(originals, producer)
    check_portable_helper(helpers, locked)
    compiler = tree / 'cosmocc'
    sdk = external / 'sdk'
    artifacts = {}
    build_dir = root / 'evidence'
    command_count = 7 * len(spec.hosts) + sum(len(units) for units in spec.extra_sources.values())
    require(len(report['commands']) == command_count and len(report['build_logs']) == 2 * command_count,
            'Incomplete checkpoint compiler, repack or audit command inventory')
    offset = 0
    for (name, (source, _, wraps)), artifact, packing, consumer in zip(
            spec.hosts.items(), report['artifacts'], report['packing'], report[spec.consumers], strict=True):
        require(artifact['name'] == packing['name'] == name and artifact['audit']['status'] == 'pass' and
                artifact['audit']['forbidden_service_symbols'] == [], f'Missing audited checkpoint APE: {name}')
        binary = root / ARTIFACTS / (name + '.com')
        path = selected_file(originals, artifact, binary)
        artifacts[name] = path
        work = external / 'build' / name
        ape = work / (name + '.com')
        extra = [unit for unit, _ in spec.extra_sources.get(name, ())]
        units = [source, *extra]
        objects = [work / 'host.o', *(work / Path(unit).with_suffix('.o') for unit in extra)]
        source_inputs = [report['inputs']['sdk/' + unit]['actual'] for unit in units]
        expected_consumer = {'source': source_inputs[0], 'archive': report['inputs'][PUBLIC_ARCHIVES[0]]['actual'],
                             'include_directories': [str(sdk / 'include')], 'private_headers': False,
                             'wrapped_symbols': list(wraps)}
        if extra:
            expected_consumer['extra_sources'] = source_inputs[1:]
        require(consumer == expected_consumer, f'Checkpoint C compile boundary differs: {name}')
        end = offset + len(units) + 6
        *compile_calls, link, repack, pecheck, x64, arm64, imports = report['commands'][offset:end]
        offset = end
        require(packing['commands'] == [link, repack, pecheck] and artifact['audit']['commands'] == [x64, arm64, imports],
                f'Checkpoint build command subjects differ: {name}')
        require(packing['repacked_output']['path'] == str(ape) and
                fingerprint(packing['repacked_output']) == fingerprint(artifact) and
                packing['packer'] == helpers['packer'] and packing['embedded_arm64_loader'] == helpers['loader'],
                f'Checkpoint repack differs from the audited APE: {name}')
        selected_file(originals, packing['original_packer_output'], build_dir / 'packing' / (name + '.original-packer.com'))
        verify_link_inputs(link['argv'], str(compiler), list(map(str, objects)), str(external / PUBLIC_ARCHIVES[0]), wraps)
        require(link['argv'][-1] == str(ape), f'Checkpoint link output differs: {name}')
        sidecars = [binary.with_suffix(suffix) for suffix in ('.com.dbg', '.aarch64.elf')]
        actual_sidecars = [selected_file(originals, record, file) for record, file in
                           zip(artifact['headers']['sidecars'], sidecars, strict=True)]
        observed = headers(path, actual_sidecars)
        for actual, expected in zip(observed['sidecars'], artifact['headers']['sidecars'], strict=True):
            actual['path'] = expected['path']
        require(observed == artifact['headers'], f'Checkpoint portable headers differ: {name}')
        for command, unit, obj in zip(compile_calls, units, objects, strict=True):
            argv_compile = [compiler, '-Os', '-D_GNU_SOURCE', *spec.compile_defines.get(name, ()),
                            '-I' + str(sdk / 'include'), '-c', sdk / unit, '-o', obj]
            label = 'compile' if unit == source else 'compile-' + Path(unit).stem
            verify_build_command(originals, command, argv_compile, work, report['build_logs'], build_dir,
                                 name + '-' + label, COMPILE_TIMEOUT)
        argv_repack = [helpers['packer']['path'], '-V', '-1', '-l', tree / 'ape-x86_64.elf', '-l',
                       helpers['loader']['path'], '-M', tree / 'ape-m1.c', '-o', ape,
                       ape.with_suffix('.com.dbg'), ape.with_suffix('.aarch64.elf')]
        loader = tree / 'ape-x86_64.elf'
        calls = [
            (link, link['argv'], work, 'link', COMPILE_TIMEOUT),
            (repack, argv_repack, work, 'repack', COMPILE_TIMEOUT),
            (pecheck, [tree / 'pecheck', ape], work, 'repacked-pecheck', TIMEOUT),
            (x64, [loader, tree / 'x86_64-linux-cosmo-nm', '-g', '--defined-only', sidecars[0]], checkout, 'x86_64-symbols', TIMEOUT),
            (arm64, [loader, tree / 'aarch64-linux-cosmo-nm', '-g', '--defined-only', sidecars[1]], checkout, 'aarch64-symbols', TIMEOUT),
            (imports, [loader, tree / 'x86_64-linux-cosmo-objdump', '-p', binary], checkout, 'pe-imports', TIMEOUT),
        ]
        streams = [verify_build_command(originals, command, argv, cwd, report['build_logs'], build_dir,
                                        name + '-' + label, budget)
                   for command, argv, cwd, label, budget in calls]
        require(all(stream.strip() for stream in streams[3:5]) and b'DLL Name:' in streams[5],
                f'Incomplete checkpoint link and PE audit: {name}')
        audit_text = streams[3:]
        for arch, item in zip(('x86_64', 'aarch64'), artifact['audit']['maps'], strict=True):
            layout = selected_file(originals, item, root / ARTIFACTS / (name + '.' + arch + '.map')).read_bytes()
            require(b'Linker script and memory map' in layout and b'LOAD ' in layout, f'Missing checkpoint link map: {arch}')
            audit_text.append(layout)
        require(not any(FORBIDDEN.search(data.decode('utf-8', 'replace')) for data in audit_text),
                f'Unexpected checkpoint service symbol: {name}')
    return artifacts


def case_stdout(mode, kind):
    marker = (b'checkpoint controlled allocation first cause; observed NULL: pass\n' if kind == ALLOCATION
              else b'checkpoint public C: pass\n')
    return b'\x11' * 65536 + marker if mode == 'logical-io' else marker


def host_logs(commands):
    captures = {}
    for command in commands:
        for stream in ('stdout_log', 'stderr_log'):
            path = Path(command[stream])
            captures[path.name] = identity(path)
    return captures


def capture_case(case_dir, name, kind, artifact, fixture, argv, expected):
    observed = {'commands': [], 'cases': []}
    row = dict(kind=kind, artifact=identity(artifact), fixture=identity(fixture))
    try:
        regular_case(observed, case_dir, name, argv, expected, TIMEOUT, controlled=kind != ORDINARY)
    except (OSError, UnicodeError, ValueError) as error:
        row['reason'] = str(error)
    if observed['commands']:
        row['command'], = observed['commands']
    row['raw'] = {key: identity(case_dir / name / filename)
                  for key, filename in (('stdin', 'stdin.bin'), ('stdout', 'stdout.log'), ('stderr', 'stderr.log'))
                  if (case_dir / name / filename).is_file()}
    return row


def run(output, supply, loader, report, lineage, originals):
    build_ref = identity(supply / BUILD)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    if loader:
        for artifact in artifacts.values():
            artifact.chmod(artifact.stat().st_mode | 0o111)
    case_dir = output / 'cases'
    case_dir.mkdir()
    for mode, (binary, fixture_file, kind) in MODES.items():
        name = '16-c-' + mode
        fixture = fixtures[FIXTURES + '/' + fixture_file]
        artifact = artifacts[binary]
        argv = [*loader, artifact, mode.removeprefix('allocation-'), fixture]
        report['cases'][name] = capture_case(case_dir, name, kind, artifact, fixture, argv,
                                            case_stdout(mode, kind).decode())
    results = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(status='pass' if all(case['status'] == 'pass' for case in results['ordinary'].values()) else 'fail',
                  replay=results)
    if report['status'] == 'fail':
        report['reason'] = 'One or more public C checkpoint cases failed raw evidence replay'


def verify_host(originals, lane, directory, workspace, target):
    host = lane['host']
    system, arch = TARGETS[target]
    require((host['os'], host['cpu'], host['execution_arch'], host['execution_mode']) ==
            (system, arch, arch, 'native') and isinstance(host['kernel'], str) and host['kernel'] and
            type(host['page_size']) is int and host['page_size'] > 0, 'Checkpoint native OS, CPU or kernel/page facts differ')
    if system != 'Darwin':
        require(lane['commands'] == [] and lane['host_logs'] == {}, 'Unexpected checkpoint host probes')
        return
    require(len(lane['host_logs']) == 4, 'Incomplete native Darwin checkpoint host captures')
    probes = (('sysctl.proc_translated', 0), ('hw.optional.arm64', int(arch == 'aarch64')))
    for command, (key, value) in zip(lane['commands'], probes, strict=True):
        require(command['argv'] == ['/usr/sbin/sysctl', '-n', key] and command['cwd'] == str(workspace) and
                command['timed_out'] is False and type(command['exit_code']) is int and command['timeout_seconds'] == TIMEOUT,
                f'Checkpoint Darwin host invocation differs: {key}')
        verify_interval(command)
        actual = {'exit_code': command['exit_code']}
        for stream in ('stdout', 'stderr'):
            filename = f'{key}.{stream}.log'
            ref = lane['host_logs'][filename]
            require(ref['path'] == command[stream + '_log'], f'Checkpoint Darwin host capture differs: {filename}')
            actual[stream] = decode(selected_file(originals, ref, directory / filename).read_bytes())
        require(actual == host['translation'][key], f'Checkpoint Darwin host observation differs: {key}')
        observed = actual == {'exit_code': 0, 'stdout': f'{value}\n', 'stderr': ''}
        absent_on_intel = arch == 'x86_64' and actual == {
            'exit_code': 1, 'stdout': '', 'stderr': f"sysctl: unknown oid '{key}'\n"}
        require(observed or absent_on_intel, f'Missing native Darwin checkpoint host observation: {key}')


def native_launcher(originals, lane, handoff, target):
    from m3_native_matrix import validate_loader

    directory = record_path(lane['evidence_directory'])
    native_build = record_path(lane['build']['path']).parent
    verify_host(originals, lane, directory, record_path(lane['workspace']), target)
    loader = lane['loader']
    if target == 'win-x64':
        require(loader == {'status': 'not_applicable', 'route': 'Windows PE CreateProcess'} and
                lane.get('loader_manifest') is None, 'Checkpoint Windows requires the direct PE route')
        launcher = []
    else:
        validate_loader(originals, target, lane['host'], handoff, loader, lane.get('loader_manifest'))
        require((loader['os'], loader['arch']) == (lane['host']['os'], lane['host']['execution_arch']),
                'Checkpoint loader metadata differs from native host')
        system, arch = loader['os'], loader['arch']
        official_arm = system == 'Linux' and arch == 'aarch64' and lane['host']['page_size'] != 65536
        loader_dir = native_build.parent / ('official-arm64' if official_arm else 'loaders')
        suffix = '.macho' if system == 'Darwin' else '.elf'
        expected = loader_dir / ('ape-' + arch + suffix)
        selected_file(originals, loader, expected)
        if lane.get('loader_manifest'):
            selected_file(originals, lane['loader_manifest'], native_build.parent / 'loaders/helpers.json')
        launcher = [loader['path']]
    return directory, native_build, launcher


def replay(originals, lane, handoff_ref, handoff, target):
    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', 'checkpoint-c', target)
            and lane['formal_m3'] is False, 'Select the native public C checkpoint lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'Checkpoint native run used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and set(cases) <= {'16-c-' + mode for mode in MODES},
            'Checkpoint cases must be an object with known IDs')
    groups = {'ordinary': {}, 'controlled': {}}
    used = set()
    for mode, (binary, fixture_file, kind) in MODES.items():
        name = '16-c-' + mode
        outcome = {'kind': kind, 'status': 'not_run'}
        if name in cases:
            row = cases[name]
            try:
                require(isinstance(row, dict), 'Checkpoint case must be an object')
                fixture_name = FIXTURES + '/' + fixture_file
                case_artifact = selected_file(originals, row['artifact'], native_build / ARTIFACTS / (binary + '.com'))
                case_fixture = selected_file(originals, row['fixture'], native_build / 'inputs' / fixture_name)
                require(case_artifact == artifacts[binary] and case_fixture == fixtures[fixture_name],
                        'Checkpoint case used different audited image or sealed fixture bytes')
                verify_case(originals, row, mode, kind, directory / 'cases' / name, launcher, used)
                outcome.update(status='pass', raw=row['raw'])
            except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
                outcome.update(status='fail', reason=str(error))
                if isinstance(row, dict):
                    outcome['raw'] = row.get('raw', {})
                    if isinstance(row.get('reason'), str):
                        outcome['reported_reason'] = row['reason']
        groups['ordinary' if kind == ORDINARY else 'controlled'][name] = outcome
    return groups


def verify_case(originals, row, mode, kind, directory, launcher, used):
    argv = [*launcher, row['artifact']['path'], mode.removeprefix('allocation-'), row['fixture']['path']]
    captures = case_captures(originals, row, kind, directory, argv, used)
    require(captures['stdout'] == case_stdout(mode, kind), 'Checkpoint case raw stdin, stdout or stderr differs')


def case_captures(originals, row, kind, directory, argv, used):
    require(row['kind'] == kind, 'Checkpoint evidence scope differs from the fixed case')
    local_case = originals.path(str(directory.parent.parent)) / directory.parent.name / directory.name
    require(originals.path(str(directory)) == local_case, 'Checkpoint case directory is outside its evidence root')
    command = row['command']
    require(command['argv'] == argv and record_path(command['cwd']) == directory and
            command['stdio'] == 'actual regular files' and command['timed_out'] is False and
            type(command['exit_code']) is int and command['exit_code'] == 0 and
            type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT,
            'Checkpoint case invocation, timeout or exit differs')
    verify_interval(command)
    require(set(row['raw']) == {'stdin', 'stdout', 'stderr'}, 'Incomplete checkpoint case captures')
    bytes_by_stream = {}
    for key, filename in (('stdin', 'stdin.bin'), ('stdout', 'stdout.log'), ('stderr', 'stderr.log')):
        record = row['raw'][key]
        reported = command['stdin']['path'] if key == 'stdin' else command[key + '_log']
        require(record['path'] == reported, 'Checkpoint command capture path differs')
        path = selected_file(originals, record, directory / filename)
        stat = path.stat()
        physical = (stat.st_dev, stat.st_ino)
        require(physical not in used, 'Checkpoint capture aliases another case stream')
        used.add(physical)
        bytes_by_stream[key] = path.read_bytes()
    require(row['raw']['stdin'] == command['stdin'] and bytes_by_stream['stdin'] == bytes_by_stream['stderr'] == b'',
            'Checkpoint case raw stdin, stdout or stderr differs')
    return bytes_by_stream
