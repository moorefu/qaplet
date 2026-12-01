#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and verify ordinary public C module-format cases from the sealed SDK."""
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
TYPELESS_WARNING = re.compile(rb'\[MODULE_TYPELESS_PACKAGE_JSON\] Warning: [^\r\n]+\n')
STREAMS = {'stdin': 'stdin.bin', 'stdout': 'stdout.log', 'stderr': 'stderr.log'}
ENVIRONMENT_KEYS = ('QAPLET_FORMAT_HOST', 'QAPLET_FORMAT_ORACLE')
RESOURCE_FIXTURES = {'entry.mjs', 'large.mjs', 'small.mjs', 'one/a.js', 'one/package.json',
                     'two/b.js', 'two/package.json'}
METADATA_FIXTURES = {'entry.cjs', 'package.json', 'present/one.js', 'present/two.js', 'present/package.json',
                     'absent/one.js', 'absent/two.js', 'absent/package.json', 'invalid/one.js',
                     'invalid/package.json', 'cache/one.js', 'cache/package.json'}
LIFETIME_FIXTURES = {'entry.mjs', 'package.json', 'child.js'}
WARNING_FIXTURES = {'entry.mjs', 'package.json', 'body.js'}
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
    'pending': '9204c6e5c3b3e2888f2c05d02a15a72fb2ed9d5032eb40203565326bcd23eacd',
    'stop': 'cad6e2427a072e0ac963915bd034154fdb0e8e15ca7a8e72628221f8f518edf4',
    'entry-url': 'dfed0bcb0f86a3de23344251c90a2812cb76e0ca30ddaacc7e669d8ac42eac6f',
    'candidate-close': '349b61dce783d31610f96475ba543d42d966fe20def8ad4ce0a66c70e79f6101',
    'warning-byte': '1208bd45accc26fa4a5860a1812f8ccd9b7b6cb1b755895d4868caa933bffb56',
    'warning-throw': 'dfc2cbff39bd15d91250861db8de5be04d484f54a5293fec2cb69a8ec5fc246a',
    'warning-drain': '76f603fbf512ae6a827748cff4a3922afa03c686d2e62197dc03166d72e82eee',
}


CASES = {'12-c-' + mode: mode for mode in FIXTURE_DIGESTS}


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
        obj, image = here / 'host.o', here / f'{host}.com'
        report[spec.consumers].append(dict(source=identity(source), archive=identity(archive),
                                       include_directories=[str(include)], private_headers=False, wrapped_symbols=list(wraps)))
        build_command(report, directory, host + '-compile',
                      [tree / 'bin/cosmocc', '-Os', '-D_GNU_SOURCE', *spec.compile_defines.get(host, ()),
                       '-I' + str(include), '-c', source, '-o', obj],
                      args.compile_timeout, here, environment)
        link_portable(args, report, directory, tree, helpers, host, [obj, archive], image, here, environment,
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
    outcomes, used = {}, set()
    for name, mode in CASES.items():
        outcome = outcomes[name] = {'status': 'not_run'}
        if name in cases:
            try:
                row = cases[name]
                expected_image = native_build / ARTIFACTS / (HOST + '.com')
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
    streams = {key: checked_case_file(originals, refs[key], capture / filename, used).read_bytes()
               for key, filename in STREAMS.items()}
    stderr = streams['stderr']
    stderr_ok = TYPELESS_WARNING.fullmatch(stderr) is not None if mode == 'warning-drain' else stderr == b''
    require(not streams['stdin'] and streams['stdout'] == OUTPUT and stderr_ok, 'The format Host raw streams differ')
    fixtures = row['fixtures']
    expected = {'metadata': METADATA_FIXTURES, 'pending': LIFETIME_FIXTURES, 'stop': LIFETIME_FIXTURES,
                'entry-url': LIFETIME_FIXTURES, 'candidate-close': LIFETIME_FIXTURES,
                'warning-throw': WARNING_FIXTURES, 'warning-drain': WARNING_FIXTURES}
    expected_files = expected.get(mode, RESOURCE_FIXTURES)
    require(isinstance(fixtures, dict) and set(fixtures) == expected_files, 'The format Host fixture inventory differs')
    expected_dirs = {name.rsplit('/', 1)[0] for name in expected_files if '/' in name}
    files, directories = set(), set()
    for path in local.rglob('*'):
        info = path.lstat()
        require(not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                and (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)),
                'The format Host fixture tree contains a redirected original')
        group = directories if stat.S_ISDIR(info.st_mode) else files
        group.add(path.relative_to(local).as_posix())
    require(files == expected_files and directories == expected_dirs, 'The format Host fixture originals differ')
    observed = {}
    for name, ref in fixtures.items():
        path = checked_case_file(originals, ref, here / name, used)
        observed[name] = fingerprint(identity(path))
    require(digest(observed) == FIXTURE_DIGESTS[mode], 'The fixture bytes differ from the reviewed sealed C source')


def checked_case_file(originals, ref, expected, used):
    path = selected_file(originals, ref, expected)
    info = path.stat()
    physical = (info.st_dev, info.st_ino)
    require(physical not in used, f'The format case file aliases another original: {expected}')
    used.add(physical)
    return path
