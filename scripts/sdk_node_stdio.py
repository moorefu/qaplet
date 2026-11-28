#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Validate standard streams through the published Embed SDK."""
import os
import shutil
from pathlib import Path

import ape_helpers
from build_ape import audit, identity, publish_ape, run
from input_lock import consumption_purpose
from node_package_acceptance import run as run_bounded
from sdk_link import link_portable


NAME = 'qaplet-node-stdio'
EXPECTED = b'A\x00\xc3\xa9\xff\nB\nborrowed handle intact\n'
INPUT = b'\x00\xc3\xa9\xffA\x00\xe4\xb8\xad\n'
FAULT_NAME = NAME + '-held'


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    work.mkdir()
    (work / 'tmp').mkdir()
    environment = dict(os.environ, TMPDIR=str(work / 'tmp'), SOURCE_DATE_EPOCH='0',
                       LC_ALL='C', TZ='UTC', BUILDLOG=str(output / f'{NAME}.build-commands.log'))
    archive = sdk / 'lib/libqaplet.a'
    report['external_consumer']['archive'] = identity(archive)
    for name, unit, flags in ((NAME, 'host-node-stdio.c', ()),
                               (FAULT_NAME, 'host-node-stdio-faults.c', ('-Wl,--wrap=write', '-Wl,--wrap=WriteFile'))):
        source, target = sdk / unit, work / f'{name}.o'
        report['external_consumer'][unit] = identity(source)
        build_environment = dict(environment, BUILDLOG=str(output / f'{name}.build-commands.log'))
        run(report, directory, f'{name}-compile',
            [tree / 'bin/cosmocc', '-Os', '-D_GNU_SOURCE', '-I' + str(sdk / 'include'), '-c', source, '-o', target],
            args.compile_timeout, work, build_environment)
        link_portable(args, report, directory, tree, helpers, name, [target, archive], work / f'{name}.com',
                      work, build_environment, libraries=(*flags, '-lm', '-lpthread'))
        publish_ape(work, output, name, helpers,
                    ape_helpers.source_cache(args.helper_source_cache.resolve(), consumption_purpose('build', args.controlled_probe)))
        report['artifacts'].append(audit(args, report, directory, tree, name, output))
    shutil.copytree(sdk / 'node-stdio', output / 'node-stdio')


def run_supplied(args, report, directory, output, loader):
    binary = output / f'{NAME}.com'
    fixtures = [output / 'node-stdio' / name for name in ('ignore.mjs', 'attach.mjs', 'exit.mjs', 'input.mjs')]
    command = run_bounded([*loader, binary, *fixtures], directory, '30-sdk-stdio', stdin_bytes=INPUT)
    report['commands'].append(command)
    passed = (not command['supervisor_reason'] and command['exit_code'] == 0 and
              command['supervisor_cleanup']['complete'] and not command['stderr']['size_bytes'] and
              Path(command['stdout_log']).read_bytes() == EXPECTED)
    report['cases'].append({'case_id': '30-sdk-stdio', 'required': True, 'status': 'pass' if passed else 'fail',
                            'commands': [command], 'artifact': identity(binary),
                            'fixtures': [identity(fixture) for fixture in fixtures],
                            'native_cleanup_complete': passed})
    for mode in ('stop', 'close'):
        binary = output / f'{FAULT_NAME}.com'
        fixture = output / 'node-stdio/held.mjs'
        case_id = f'30-controlled-held-{mode}'
        command = run_bounded([*loader, binary, mode, fixture], directory, case_id)
        report['commands'].append(command)
        passed = (not command['supervisor_reason'] and command['exit_code'] == 0 and
                  command['supervisor_cleanup']['complete'] and not command['stderr']['size_bytes'] and
                  Path(command['stdout_log']).read_bytes() == b'held native output\n')
        report['cases'].append({'case_id': case_id, 'required': True, 'status': 'pass' if passed else 'fail',
                                'controlled_native_fixture': True, 'commands': [command], 'artifact': identity(binary),
                                'fixtures': [identity(fixture)], 'native_cleanup_complete': passed})
