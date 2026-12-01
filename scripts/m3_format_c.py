#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and verify ordinary public C module-format cases from the sealed SDK."""
import os
from pathlib import Path
import platform
import stat
import tempfile
from types import SimpleNamespace
from zipfile import ZipFile

import ape_helpers
from build_ape import FORBIDDEN, audit, headers, publish_ape, run as build_command
from foundation import host_facts
from input_lock import check_portable_helper, consume_identity
from m2_fixture_binding import verify_link_inputs
from m3_checkpoint_c import (COMPILE_TIMEOUT, PUBLIC_ARCHIVES, PUBLIC_HEADER, TIMEOUT, blob, bound_file,
                             checked_sdk, fingerprint, record_path, require, selected_file, verify_build_command,
                             verify_host, verify_interval, verify_receipt_lineage)
from native_toolchain import recheck
from node_oracle import supervised
from sdk import check_package
from sdk_link import link_portable
from sdk_node_mixed import require_identity
from startup import check_ci_commit
from workflow_support import identity, workspace, write_json


ROOT = Path(__file__).resolve().parents[1]
BUILD = 'format-c/build.json'
HOST = 'qaplet-node-format-host'
SOURCES = {'sdk/host-node-format.c': 'tests/native/sdk_node_format.c', PUBLIC_HEADER: 'include/qaplet.h'}
INPUTS = (*SOURCES, *PUBLIC_ARCHIVES)
MODES = ('metadata', 'package-count', 'package-json', 'package-bytes', 'native-byte', 'source-byte',
         'source-cache', 'module-count', 'resolver-count', 'resolver-byte', 'pending', 'stop')
CASES = {'12-c-' + mode: mode for mode in MODES}
OUTPUT = b'format public C: pass\n'
OUTPUT_LIMIT = 65536
STREAMS = {'stdin': 'stdin.bin', 'stdout': 'stdout.log', 'stderr': 'stderr.log'}
ENVIRONMENT_KEYS = ('QAPLET_FORMAT_HOST', 'QAPLET_FORMAT_ORACLE')
RESOURCE_FIXTURES = {'entry.mjs', 'large.mjs', 'small.mjs', 'one/a.js', 'one/package.json',
                     'two/b.js', 'two/package.json'}
METADATA_FIXTURES = {'entry.cjs', 'package.json', 'present/one.js', 'present/two.js', 'present/package.json',
                     'absent/one.js', 'absent/two.js', 'absent/package.json', 'invalid/one.js',
                     'invalid/package.json', 'cache/one.js', 'cache/package.json'}
LIFETIME_FIXTURES = {'entry.mjs', 'package.json', 'child.js'}


def toolchain(producer):
    inputs = consume_identity(producer, {})
    helpers = producer['portable_helpers']
    check_portable_helper(helpers, inputs)
    return inputs, helpers


def build(args, producer, handoff_ref, handoff):
    host = host_facts()
    require((host['os'], host['cpu'], host['execution_arch'], host['execution_mode']) ==
            ('Linux', 'x86_64', 'x86_64', 'native') and platform.freedesktop_os_release().get('ID') == 'ubuntu',
            'The format Host must be compiled on native Ubuntu x64')
    supply = args.supply.resolve()
    report_path = supply / BUILD
    output = report_path.parent
    output.mkdir()
    logs = output / 'evidence'
    artifacts = output / 'artifacts'
    for directory in (logs, artifacts):
        directory.mkdir()
    archive = supply / 'sdk/artifacts/qaplet-sdk.zip'
    require_identity(archive, handoff['archive'])
    require_identity(supply / 'sdk/build.json', handoff['supplier'])
    check_package(producer, archive.parent)
    locked, helpers = toolchain(producer)
    native = producer['native_toolchain']
    tree, original_tree = (Path(native[key]) for key in ('tree', 'original_tree'))
    checkouts = [ROOT, Path(workspace(ROOT)['main_checkout'])]
    options = SimpleNamespace(timeout=TIMEOUT, compile_timeout=COMPILE_TIMEOUT)
    report = dict(schema='qaplet-m3-format-c-build.v1', status='fail', host=host, distribution='ubuntu',
                  ci=producer['ci'], lineage=handoff_ref, source=handoff['source'], recipe=handoff['recipe'],
                  sdk=handoff['sdk'], supplier=handoff['supplier'], archive=handoff['archive'],
                  checkout=str(ROOT), commands=[], inputs={}, build_logs={})
    try:
        recheck(native, original_tree, locked.component('cosmocc'))
        with tempfile.TemporaryDirectory(prefix='qaplet-m3-format-c-') as temporary, ZipFile(archive) as sealed:
            external = Path(temporary).resolve()
            require(all(not external.is_relative_to(checkout) for checkout in checkouts),
                    'Compile the format Host outside both source checkouts')
            report['external'] = str(external)
            for name in INPUTS:
                data = sealed.read(name)
                actual, retained = external / name, output / 'inputs' / name
                for path in (actual, retained):
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                report['inputs'][name] = {'actual': identity(actual), 'retained': identity(retained)}
            work = external / 'build'
            (work / 'tmp').mkdir(parents=True)
            env = dict(os.environ, TMPDIR=str(work / 'tmp'), SOURCE_DATE_EPOCH='0', LC_ALL='C', TZ='UTC',
                       BUILDLOG=str(logs / 'cosmocc.log'))
            build_command(report, logs, HOST + '-compile', compile_argv(tree / 'bin', external),
                          COMPILE_TIMEOUT, work, env)
            link_portable(options, report, logs, tree, helpers, HOST, [work / 'host.o', external / PUBLIC_ARCHIVES[0]],
                          work / (HOST + '.com'), work, env)
            cache = Path(workspace(ROOT)['cache_root']) / 'sources/ape-loader'
            publish_ape(work, artifacts, HOST, helpers, ape_helpers.source_cache(cache, 'build'))
            report['artifact'] = audit(options, report, logs, tree, HOST, artifacts)
            for name, record in report['inputs'].items():
                require_identity(external / name, record['actual'])
        report['external_removed'] = not external.exists()
        require_identity(archive, handoff['archive'])
        recheck(native, original_tree, locked.component('cosmocc'))
        for command in report['commands']:
            for stream in ('stdout_log', 'stderr_log'):
                path = Path(command[stream])
                report['build_logs'][path.name] = identity(path)
        report['status'] = 'pass'
    finally:
        write_json(report_path, report)
    return 0


def compile_argv(bin_dir, external):
    return [bin_dir / 'cosmocc', '-Os', '-D_GNU_SOURCE', '-I' + str(external / 'sdk/include'),
            '-c', external / 'sdk/host-node-format.c', '-o', external / 'build/host.o']


def verify_build(originals, build_ref, handoff_ref, handoff):
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    producer, archive = checked_sdk(originals, handoff)
    directory = supply / 'format-c'
    bound_file(originals, build_ref, directory / 'build.json')
    report = originals.read(build_ref)
    verify_receipt_lineage(report, handoff_ref, handoff)
    host = report['host']
    require((report['schema'], report['status'], report['distribution'], host['os'], host['cpu'],
             host['execution_arch'], host['execution_mode']) ==
            ('qaplet-m3-format-c-build.v1', 'pass', 'ubuntu', 'Linux', 'x86_64', 'x86_64', 'native')
            and report['external_removed'] is True and report['supplier'] == handoff['supplier']
            and report['archive'] == handoff['archive'], 'A successful matching Ubuntu format Host build is required')
    check_ci_commit(producer, report)
    require(report['ci'] == producer['ci'], 'The format Host build came from a different workflow supply')
    external = record_path(report['external'])
    checkout = record_path(report['checkout'])
    require(external.is_absolute() and '..' not in external.parts and checkout.is_absolute()
            and external.name.startswith('qaplet-m3-format-c-')
            and all(not external.is_relative_to(path) for path in (checkout, record_path(handoff['workspace']))),
            'The format Host compiler inputs must be outside both checkouts')
    require(set(report['inputs']) == set(INPUTS), 'The format Host sealed compiler input inventory differs')
    recipe = {item['path']: item for item in producer['sdk_recipe']['files']}
    members = {item['file']: item for item in producer['package']['members']}
    with ZipFile(archive) as sealed:
        for name, record in report['inputs'].items():
            content = sealed.read(name)
            retained = selected_file(originals, record['retained'], directory / 'inputs' / name)
            observed = blob(content)
            require(record_path(record['actual']['path']) == external / name
                    and fingerprint(record['actual']) == fingerprint(members[name]) == observed
                    and retained.read_bytes() == content, f'Format Host sealed input differs: {name}')
            if name in SOURCES:
                source = SOURCES[name]
                require(fingerprint(identity(ROOT / source)) == fingerprint(recipe[source]) == observed,
                        f'Format Host input differs from the reviewed SDK recipe: {source}')
    return producer, verify_ape(originals, producer, report, directory, external, checkout)


def verify_ape(originals, producer, report, directory, external, checkout):
    artifact = report['artifact']
    (packing,) = report['packing']
    compile_call, link, repack, pecheck, x64, arm64, imports = report['commands']
    audit_row = artifact['audit']
    require(artifact['name'] == packing['name'] == HOST and len(report['build_logs']) == 14
            and audit_row['status'] == 'pass' and audit_row['forbidden_service_symbols'] == []
            and packing['commands'] == [link, repack, pecheck]
            and audit_row['commands'] == [x64, arm64, imports], 'The format Host build or audit inventory differs')
    _, helpers = toolchain(producer)
    bin_dir = record_path(producer['native_toolchain']['tree']) / 'bin'
    binary = directory / 'artifacts' / (HOST + '.com')
    image = selected_file(originals, artifact, binary)
    work = external / 'build'
    ape = work / binary.name
    require(packing['repacked_output']['path'] == str(ape) and fingerprint(packing['repacked_output']) == fingerprint(artifact)
            and packing['packer'] == helpers['packer'] and packing['embedded_arm64_loader'] == helpers['loader'],
            'The format Host differs from the portable repack')
    logs = directory / 'evidence'
    selected_file(originals, packing['original_packer_output'], logs / 'packing' / (HOST + '.original-packer.com'))
    sidecars = [binary.with_suffix(suffix) for suffix in ('.com.dbg', '.aarch64.elf')]
    expected_sidecars = artifact['headers']['sidecars']
    actual = headers(image, [selected_file(originals, record, path)
                             for record, path in zip(expected_sidecars, sidecars, strict=True)])
    for observed, expected in zip(actual['sidecars'], expected_sidecars, strict=True):
        observed['path'] = expected['path']
    require(actual == artifact['headers'], 'Format Host portable image headers differ')
    verify_link_inputs(link['argv'], str(bin_dir / 'cosmocc'), [str(work / 'host.o')],
                       str(external / PUBLIC_ARCHIVES[0]), ())
    require(link['argv'][-1] == str(ape), 'Unexpected format Host link output')
    loader = bin_dir / 'ape-x86_64.elf'
    calls = [
        (compile_call, compile_argv(bin_dir, external), work, 'compile', COMPILE_TIMEOUT),
        (link, link['argv'], work, 'link', COMPILE_TIMEOUT),
        (repack, [helpers['packer']['path'], '-V', '-1', '-l', loader, '-l', helpers['loader']['path'],
                  '-M', bin_dir / 'ape-m1.c', '-o', ape, ape.with_suffix('.com.dbg'), ape.with_suffix('.aarch64.elf')],
         work, 'repack', COMPILE_TIMEOUT),
        (pecheck, [bin_dir / 'pecheck', ape], work, 'repacked-pecheck', TIMEOUT),
        (x64, [loader, bin_dir / 'x86_64-linux-cosmo-nm', '-g', '--defined-only', sidecars[0]],
         checkout, 'x86_64-symbols', TIMEOUT),
        (arm64, [loader, bin_dir / 'aarch64-linux-cosmo-nm', '-g', '--defined-only', sidecars[1]],
         checkout, 'aarch64-symbols', TIMEOUT),
        (imports, [loader, bin_dir / 'x86_64-linux-cosmo-objdump', '-p', binary], checkout, 'pe-imports', TIMEOUT),
    ]
    observed = [verify_build_command(originals, command, argv, cwd, report['build_logs'], logs, HOST + '-' + label,
                                     timeout) for command, argv, cwd, label, timeout in calls][4:]
    require(observed[0].strip() and observed[1].strip() and b'DLL Name:' in observed[2],
            'Format Host linked symbols or PE imports are missing')
    for arch, ref in zip(('x86_64', 'aarch64'), audit_row['maps'], strict=True):
        data = selected_file(originals, ref, binary.parent / (HOST + '.' + arch + '.map')).read_bytes()
        require(b'Linker script and memory map' in data and b'LOAD ' in data, f'Missing format Host link map: {arch}')
        observed.append(data)
    require(not any(FORBIDDEN.search(data.decode('utf-8', 'replace')) for data in observed),
            'Unexpected format Host service symbol')
    return image


def run(output, supply, loader, report, lineage, originals):
    build_ref = identity(supply / BUILD)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs={})
    _, image = verify_build(originals, build_ref, report['lineage'], lineage)
    if loader:
        image.chmod(image.stat().st_mode | 0o111)
    for command in report['commands']:
        for stream in ('stdout_log', 'stderr_log'):
            path = Path(command[stream])
            report['host_logs'][path.name] = identity(path)
    environment = {name: value for name, value in os.environ.items() if name not in ENVIRONMENT_KEYS}
    report['environment_removed'] = list(ENVIRONMENT_KEYS)
    for name, mode in CASES.items():
        here = output / 'cases' / name
        here.mkdir(parents=True)
        artifact = identity(image)
        command = supervised([*loader, artifact['path'], mode, str(here)], here, TIMEOUT, environment,
                             OUTPUT_LIMIT, stdio='regular-files')
        fixtures = {path.relative_to(here).as_posix(): identity(path) for path in sorted(here.rglob('*')) if path.is_file()}
        report['cases'][name] = dict(artifact=artifact, command=command, fixtures=fixtures)
    outcomes = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(status='pass' if all(row['status'] == 'pass' for row in outcomes.values()) else 'fail',
                  replay=outcomes)


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import validate_loader

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', 'format-c', target)
            and lane['formal_m3'] is False, 'Select the native public C format lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    require(lane['environment_removed'] == list(ENVIRONMENT_KEYS), 'The format Host environment differs')
    producer, image = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'The native format case used a different workflow supply')
    directory = record_path(lane['evidence_directory'])
    native_supply = record_path(lane['build']['path']).parent.parent
    verify_host(originals, lane, directory, record_path(lane['workspace']), target)
    launcher = []
    loader = lane['loader']
    if target == 'win-x64':
        require(loader == {'status': 'not_applicable', 'route': 'Windows PE CreateProcess'}
                and lane.get('loader_manifest') is None, 'The format Host must use Windows direct PE execution')
    else:
        validate_loader(originals, target, lane['host'], handoff, loader, lane.get('loader_manifest'))
        host = lane['host']
        require((loader['os'], loader['arch']) == (host['os'], host['execution_arch']), 'The format Host loader differs')
        official_arm = loader['os'] == 'Linux' and loader['arch'] == 'aarch64' and host['page_size'] != 65536
        suffix = '.macho' if loader['os'] == 'Darwin' else '.elf'
        selected_file(originals, loader, native_supply / ('official-arm64' if official_arm else 'loaders')
                      / ('ape-' + loader['arch'] + suffix))
        if lane.get('loader_manifest'):
            selected_file(originals, lane['loader_manifest'], native_supply / 'loaders/helpers.json')
        launcher = [loader['path']]
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= CASES.keys(), 'Unexpected format C case inventory')
    outcomes, used = {}, set()
    for name, mode in CASES.items():
        outcome = outcomes[name] = {'status': 'not_run'}
        if name in cases:
            try:
                row = cases[name]
                expected_image = native_supply / 'format-c/artifacts' / (HOST + '.com')
                require(selected_file(originals, row['artifact'], expected_image) == image,
                        'The case did not use the audited Ubuntu format Host')
                verify_case(originals, row, name, mode, directory, launcher, target, used)
                outcome.update(status='pass', raw={'stdin': row['command']['stdin'], **row['command']['logs']},
                               fixtures=row['fixtures'])
            except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
                outcome.update(status='fail', reason=str(error))
    return outcomes


def verify_case(originals, row, name, mode, directory, launcher, target, used):
    from m3_native_matrix import check_command, check_invocation

    here = directory / 'cases' / name
    local = originals.path(str(directory)) / 'cases' / name
    capture = here.with_name(name + '-capture')
    for recorded, expected in ((here, local), (capture, local.with_name(capture.name))):
        require(originals.path(str(recorded)) == expected, 'The format case or capture directory was redirected')
    command = row['command']
    require(command['argv'] == [*launcher, row['artifact']['path'], mode, command['cwd']]
            and record_path(command['cwd']) == here and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and command['max_output_bytes'] == OUTPUT_LIMIT, 'The format Host actual arguments, timeout or exit differ')
    verify_interval(command)
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, command['cwd'])
    refs = {'stdin': command['stdin'], **command['logs']}
    require(set(refs) == set(STREAMS), 'The format Host raw stream inventory differs')
    require({key: checked_case_file(originals, refs[key], capture / filename, used).read_bytes()
             for key, filename in STREAMS.items()} == {'stdin': b'', 'stdout': OUTPUT, 'stderr': b''},
            'The format Host raw streams differ')
    fixtures = row['fixtures']
    expected = {'metadata': METADATA_FIXTURES, 'pending': LIFETIME_FIXTURES, 'stop': LIFETIME_FIXTURES}
    expected_files = expected.get(mode, RESOURCE_FIXTURES)
    require(set(fixtures) == expected_files, 'The format Host fixture inventory differs')
    files = set()
    for path in local.rglob('*'):
        info = path.lstat()
        require(not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                and (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)),
                'The format Host fixture tree contains a redirected original')
        if stat.S_ISREG(info.st_mode):
            files.add(path.relative_to(local).as_posix())
    require(files == expected_files, 'The format Host fixture originals differ')
    for name, ref in fixtures.items():
        checked_case_file(originals, ref, here / name, used)


def checked_case_file(originals, ref, expected, used):
    path = selected_file(originals, ref, expected)
    info = path.stat()
    physical = (info.st_dev, info.st_ino)
    require(physical not in used, f'The format case file aliases another original: {expected}')
    used.add(physical)
    return path
