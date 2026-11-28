#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and run the package-external Readable budget consumer."""
import os
from pathlib import Path
import shutil

import ape_helpers
from build_ape import audit, identity, publish_ape, run
from input_lock import consumption_purpose
from node_package_acceptance import run as run_bounded
from sdk_link import link_portable

NAME = 'qaplet-node-readable'
FIXTURES = ('budget.mjs', 'stop.mjs')
EXPECTED = b'Readable queue budgets and Context retirement: pass\n'


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    work.mkdir()
    (work / 'tmp').mkdir()
    environment = dict(os.environ, TMPDIR=str(work / 'tmp'), SOURCE_DATE_EPOCH='0', LC_ALL='C', TZ='UTC',
                       BUILDLOG=str(output / (NAME + '.build-commands.log')))
    source, archive = sdk / 'host-node-readable.c', sdk / 'lib/libqaplet.a'
    target = work / 'host.o'
    report['external_consumer'].update(source=identity(source), archive=identity(archive))
    run(report, directory, 'readable-compile',
        [tree / 'bin/cosmocc', '-Os', '-D_GNU_SOURCE', '-I' + str(sdk / 'include'), '-c', source, '-o', target],
        args.compile_timeout, work, environment)
    link_portable(args, report, directory, tree, helpers, NAME, [target, archive], work / (NAME + '.com'),
                  work, environment)
    publish_ape(work, output, NAME, helpers,
                ape_helpers.source_cache(args.helper_source_cache.resolve(), consumption_purpose('build', args.controlled_probe)))
    report['artifacts'].append(audit(args, report, directory, tree, NAME, output))
    shutil.copytree(sdk / 'node-readable', output / 'node-readable')


def run_supplied(args, report, directory, output, loader):
    binary = output / (NAME + '.com')
    fixtures = [output / 'node-readable' / name for name in FIXTURES]
    command = run_bounded([*loader, binary, *fixtures], directory, '23-readable-budget')
    report['commands'].append(command)
    passed = (not command['supervisor_reason'] and command['exit_code'] == 0 and
              command['supervisor_cleanup']['complete'] is True and not command['stderr']['size_bytes'] and
              Path(command['stdout_log']).read_bytes().replace(b'\r\n', b'\n') == EXPECTED)
    report['cases'].append({'case_id': '23-readable-budget', 'required': True, 'status': 'pass' if passed else 'fail',
                            'commands': [command], 'artifact': identity(binary),
                            'fixtures': [identity(fixture) for fixture in fixtures],
                            'native_cleanup_complete': passed})
