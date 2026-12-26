#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and verify public C module-format cases from the sealed SDK."""
import os
from pathlib import Path
import re
import stat

import ape_helpers
from build_ape import audit, publish_ape, run as build_command
from input_lock import consumption_purpose
import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, TIMEOUT, fingerprint, host_logs, native_launcher,
                             record_path, require, selected_file, verify_interval, verify_receipt_lineage)
from node_oracle import supervised
from sdk import digest
from sdk_link import link_portable
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'format-c'
HOST = 'qaplet-node-format-host'
SOURCE = 'host-node-format.c'
SOURCE_REPO = 'sdk_node_format.c'
# The C Host embeds and writes its own fixtures, so no fixture files are extracted.
SPEC = public_c.PackageBuild(SCOPE, 'sdk/node-format', (), {HOST: (SOURCE, SOURCE_REPO, ())},
                            'node_format_consumers')
OUTPUT = b'format public C: pass\n'
OUTPUT_LIMIT = 65536
FIXTURE_LIMIT = 200000  # Largest padded package.json written by the reviewed Host.
TYPELESS_WARNING = re.compile(rb'\[MODULE_TYPELESS_PACKAGE_JSON\] Warning: [^\r\n]+\n')
STREAMS = {'stdin': 'stdin.bin', 'stdout': 'stdout.log', 'stderr': 'stderr.log'}
ENVIRONMENT_KEYS = ('QAPLET_FORMAT_HOST', 'QAPLET_FORMAT_ORACLE')
RESOURCE_FIXTURES = {'entry.mjs', 'large.mjs', 'small.mjs', 'one/a.js', 'one/package.json',
                     'two/b.js', 'two/package.json'}
METADATA_FIXTURES = {'entry.cjs', 'package.json', 'present/one.js', 'present/two.js', 'present/package.json',
                     'absent/one.js', 'absent/two.js', 'absent/package.json', 'invalid/one.js',
                     'invalid/package.json', 'cache/one.js', 'cache/package.json'}
LIFETIME_FIXTURES = {'entry.mjs', 'package.json', 'child.js'}
HELD_FIXTURES = {'entry.mjs', 'small.mjs'}
WARNING_FIXTURES = {'entry.mjs', 'package.json', 'body.js'}
POSIX_PIPE_MODES = ('warning-drain-deadline', 'warning-drain-error', 'warning-drain-stop')
CASE_FIXTURES = {'native-held': HELD_FIXTURES, 'native-held-unhandled': HELD_FIXTURES,
                 'metadata': METADATA_FIXTURES, 'pending': LIFETIME_FIXTURES, 'stop': LIFETIME_FIXTURES,
                 'entry-url': LIFETIME_FIXTURES, 'candidate-close': LIFETIME_FIXTURES,
                 **dict.fromkeys(('warning-throw', 'warning-drain', *POSIX_PIPE_MODES), WARNING_FIXTURES)}
PIPE_FIXTURE = 'controlled-posix-pipe'
POSIX_PIPE_REASON = 'The warning Host requires an owned POSIX nonblocking pipe'
WARNING_DRAIN_DIGEST = '76f603fbf512ae6a827748cff4a3922afa03c686d2e62197dc03166d72e82eee'
REVIEWED_HOST_SHA256 = '7514d1a64d96eabef0a3fce20df52c82ca4887627b96910065e9eda82ce8dd2d'
# Sorted relative paths, sizes and SHA-256 values for the final files the C Host
# writes, including the callback replacements and the exact space-padded inputs.
FIXTURE_DIGESTS = {
    'metadata': 'cbc0066cf7a220a35c0f4c9da0033c3bf84d074264a05c102215e1081b6f307a',
    'package-count': 'b52637309afd8204eb5343cb930128bcb14aed8f39a87f6dadd40b93240b9220',
    'package-json': 'f40574daaf8bb5496efef214f699a35a22bf20cb598e5cbc9e6ca04208cda99d',
    'package-bytes': '4260450956e77d1b4cb76dfd39b1d7d5e6398e54f0daf90cb9fe348c0e26f781',
    'module-count': '907f309743a03d451bc0c26cbe64f13b5ebb1cd03c13ebfc980683c4e27a3657',
    'source-byte': 'ffae5624c5d5f45080963ee0e44df8ccb3eef59b06c4c9941c9399af3e60eaf2',
    'source-cache': 'df3775e75db8ce6e6212ea25b2f1d67b36cf5a43fc5ebd8f31ea2f0b93c9edb5',
    'resolver-count': '5516dcc0996ba2dd0f9e7b4d407636f0769dc0efa40e112bfe4e12abb2e4d1b6',
    'resolver-byte': '8b2ca38164bd1215366b0d26fb5444d94a65fcbc29e901843f997392373ac38e',
    'native-byte': 'e3ad5d9f68eb692dd11d0287e6f825f674c62cb9a435cf26022436b1e5831740',
    'native-held': '7997be25567477bb56ecc227ed2d47e509b854d901adc195dfb796bd4531f15c',
    'native-held-unhandled': '515767bd68577754fe73b020d57b086bfb7e0c7d98e570bcc3f597985cd5e31e',
    'pending': '9204c6e5c3b3e2888f2c05d02a15a72fb2ed9d5032eb40203565326bcd23eacd',
    'stop': 'cad6e2427a072e0ac963915bd034154fdb0e8e15ca7a8e72628221f8f518edf4',
    'entry-url': 'dfed0bcb0f86a3de23344251c90a2812cb76e0ca30ddaacc7e669d8ac42eac6f',
    'candidate-close': '349b61dce783d31610f96475ba543d42d966fe20def8ad4ce0a66c70e79f6101',
    'warning-byte': '1208bd45accc26fa4a5860a1812f8ccd9b7b6cb1b755895d4868caa933bffb56',
    'warning-throw': 'dfc2cbff39bd15d91250861db8de5be04d484f54a5293fec2cb69a8ec5fc246a',
    **dict.fromkeys(('warning-drain', *POSIX_PIPE_MODES), WARNING_DRAIN_DIGEST),
}


CASES = {'12-c-' + mode: mode for mode in FIXTURE_DIGESTS}
CASE_KINDS = {**dict.fromkeys(POSIX_PIPE_MODES, PIPE_FIXTURE), 'warning-drain': public_c.HELD}


def applicable_cases(target):
    return {name: mode for name, mode in CASES.items() if target != 'win-x64' or mode not in POSIX_PIPE_MODES}


def reviewed_source():
    require(identity(ROOT / 'tests/native' / SOURCE_REPO)['sha256'] == REVIEWED_HOST_SHA256,
            'Format Host source changed since the fixture graphs were reviewed')


def compile_consumer(args, report, directory, tree, helpers, sdk, work, output, *, spec=SPEC):
    report[spec.consumers] = []
    for host, (source_name, _, wraps) in spec.hosts.items():
        here = work / host
        (here / 'tmp').mkdir(parents=True)
        environment = dict(os.environ, TMPDIR=str(here / 'tmp'), SOURCE_DATE_EPOCH='0', LC_ALL='C', TZ='UTC',
                           BUILDLOG=str(output / f'{host}.build-commands.log'))
        source, include, archive = sdk / source_name, sdk / 'include', sdk / 'lib/libqaplet.a'
        extra = [unit for unit, _ in spec.extra_sources.get(host, ())]
        consumer = dict(source=identity(source), archive=identity(archive), include_directories=[str(include)],
                        private_headers=False, wrapped_symbols=list(wraps))
        if extra:
            consumer['extra_sources'] = [identity(sdk / unit) for unit in extra]
        report[spec.consumers].append(consumer)
        objects = [here / 'host.o', *(here / Path(unit).with_suffix('.o') for unit in extra)]
        labels = ['compile', *('compile-' + unit.removesuffix('.c') for unit in extra)]
        flags = ['-Os', '-D_GNU_SOURCE', *spec.compile_defines.get(host, ()), '-I' + str(include)]
        for label, unit, obj in zip(labels, (source_name, *extra), objects, strict=True):
            build_command(report, directory, host + '-' + label, [tree / 'bin/cosmocc', *flags,
                          '-c', sdk / unit, '-o', obj], args.compile_timeout, here, environment)
        link_portable(args, report, directory, tree, helpers, host, [*objects, archive], here / f'{host}.com',
                      here, environment,
                      libraries=(*('-Wl,--wrap=' + symbol for symbol in wraps), '-lm', '-lpthread'))
        helper_source = ape_helpers.source_cache(args.helper_source_cache.resolve(),
                                                consumption_purpose('build', args.controlled_probe))
        publish_ape(here, output, host, helpers, helper_source)
        report['artifacts'].append(audit(args, report, directory, tree, host, output))


def build(args, producer, handoff_ref, handoff):
    reviewed_source()
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, compile_consumer)


def verify_build(originals, build_ref, handoff_ref, handoff):
    reviewed_source()
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    producer, artifacts, _ = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)
    return producer, artifacts[HOST]


def run(output, supply, loader, report, lineage, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, image = verify_build(originals, build_ref, report['lineage'], lineage)
    if loader:
        image.chmod(image.stat().st_mode | 0o111)
    environment = {name: value for name, value in os.environ.items() if name not in ENVIRONMENT_KEYS}
    report['environment_removed'] = list(ENVIRONMENT_KEYS)
    applicable = applicable_cases(report['target'])
    for name, mode in applicable.items():
        here = output / 'cases' / name
        here.mkdir(parents=True)
        artifact = identity(image)
        command = supervised([*loader, artifact['path'], mode, str(here)], here, TIMEOUT, environment,
                             OUTPUT_LIMIT, stdio='regular-files')
        fixtures = {path.relative_to(here).as_posix(): identity(path) for path in sorted(here.rglob('*')) if path.is_file()}
        report['cases'][name] = dict(artifact=artifact, command=command, fixtures=fixtures)
    outcomes = replay(originals, report, report['lineage'], lineage, report['target'])
    passed = all(outcomes[name]['status'] == 'pass' for name in applicable)
    report.update(status='pass' if passed else 'fail', replay=outcomes)


def replay(originals, lane, handoff_ref, handoff, target):
    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native public C format lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    require(lane['environment_removed'] == list(ENVIRONMENT_KEYS), 'The format Host environment differs')
    producer, image = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'The native format case used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane['cases']
    require(isinstance(cases, dict) and cases.keys() <= CASES.keys(), 'Unexpected format C case inventory')
    from m3_native_matrix import CASE_REPLAY_ERRORS, case_capture_paths, case_file_ids, case_preflights

    local = originals.path(str(directory))
    applicable = applicable_cases(target)

    def inventory(name):
        here = directory / 'cases' / name
        expected = CASE_FIXTURES.get(applicable[name], RESOURCE_FIXTURES)
        paths = [*case_capture_paths(here, target), *(here / filename for filename in expected)]
        return case_file_ids(originals, directory, local, paths)

    def check(name):
        if name in cases:
            return preflight_case(originals, cases[name], name, applicable[name], directory, local, launcher, target)

    prepared, errors = case_preflights(applicable, inventory, check)
    outcomes = {}
    for name, mode in CASES.items():
        kind = CASE_KINDS.get(mode, public_c.ORDINARY)
        outcome = outcomes[name] = dict(kind=kind, status='not_run')
        if name not in applicable:
            outcome['reason'] = POSIX_PIPE_REASON
            continue
        if name not in cases:
            continue
        if name in errors:
            outcome.update(status='fail', reason=errors[name])
        else:
            try:
                row = cases[name]
                expected_image = native_build / ARTIFACTS / (HOST + '.com')
                require(selected_file(originals, row['artifact'], expected_image) == image,
                        'The case did not use the audited Ubuntu format Host')
                verify_case(originals, row, mode, target, *prepared[name])
                outcome.update(status='pass', raw={'stdin': row['command']['stdin'], **row['command']['logs']},
                               fixtures=row['fixtures'], supervisor_cleanup=row['command']['supervisor_cleanup'])
            except CASE_REPLAY_ERRORS as error:
                outcome.update(status='fail', reason=str(error))
    return outcomes


def preflight_case(originals, row, name, mode, directory, local, launcher, target):
    from m3_native_matrix import case_file, owned_directory, preflight_case_cleanup, preflight_complete_capture

    here = directory / 'cases' / name
    capture = here.with_name(name + '-capture')
    local_cwd = owned_directory(originals, directory, local, here)
    local_capture = owned_directory(originals, directory, local, capture)
    command = row['command']
    require(command['argv'] == [*launcher, row['artifact']['path'], mode, command['cwd']]
            and record_path(command['cwd']) == here and type(command['exit_code']) is int and command['exit_code'] == 0
            and type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT
            and type(command['max_output_bytes']) is int and command['max_output_bytes'] == OUTPUT_LIMIT,
            'The format Host actual arguments, timeout or exit differ')
    require(type(command['pid']) is int and command['pid'] > 0, 'The format Host requires a positive integer PID')
    verify_interval(command)
    require(set(command['logs']) == {'stdout', 'stderr'}, 'The format Host raw stream inventory differs')
    preflight_complete_capture(command)
    refs = {'stdin': command['stdin'], **command['logs']}
    limits = {'stdin': 0, 'stdout': len(OUTPUT),
              'stderr': OUTPUT_LIMIT - len(OUTPUT) if mode == 'warning-drain' else 0}
    streams = {key: case_file(originals, refs[key], capture / filename, local_capture / filename, limit=limits[key])
               for key, filename in STREAMS.items()}
    preflight_case_cleanup(originals, command, target, capture, local_capture)
    fixtures = row['fixtures']
    expected_files = CASE_FIXTURES.get(mode, RESOURCE_FIXTURES)
    require(isinstance(fixtures, dict) and set(fixtures) == expected_files, 'The format Host fixture inventory differs')
    verify_fixture_tree(local_cwd, expected_files, 'The format Host')
    for name, ref in fixtures.items():
        case_file(originals, ref, here / name, local_cwd / name, limit=FIXTURE_LIMIT)
    return here, streams


def verify_fixture_tree(directory, expected_files, label):
    expected_dirs = {name.rsplit('/', 1)[0] for name in expected_files if '/' in name}
    files, directories = set(), set()
    for path in directory.rglob('*'):
        info = path.lstat()
        require(not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                and (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)),
                label + " fixture tree contains a redirected original")
        group = directories if stat.S_ISDIR(info.st_mode) else files
        group.add(path.relative_to(directory).as_posix())
    require(files == expected_files and directories == expected_dirs, label + " fixture originals differ")


def verify_case(originals, row, mode, target, here, paths):
    from m3_native_matrix import check_command, check_invocation

    command = row['command']
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, str(here))
    streams = {key: path.read_bytes() for key, path in paths.items()}
    stderr = streams['stderr']
    stderr_ok = TYPELESS_WARNING.fullmatch(stderr) is not None if mode == 'warning-drain' else stderr == b''
    require(not streams['stdin'] and streams['stdout'] == OUTPUT and stderr_ok, 'The format Host raw streams differ')
    for ref in row['fixtures'].values():
        originals.file(ref)
    observed = {name: fingerprint(ref) for name, ref in row['fixtures'].items()}
    require(digest(observed) == FIXTURE_DIGESTS[mode], 'The fixture bytes differ from the reviewed sealed C source')
