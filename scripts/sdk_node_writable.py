#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build a package-external C Writable consumer on Ubuntu."""
import os
import shutil

import ape_helpers
from build_ape import audit, identity, publish_ape, run
from node_package_acceptance import run as run_bounded
from input_lock import consumption_purpose
from sdk_link import link_portable
from pathlib import Path

C_STDOUT = b"Writable direct close with held writes: pass\nWritable budget and retirement: pass\n"


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    work.mkdir()
    (work / 'tmp').mkdir()
    name = 'qaplet-node-writable'
    environment = dict(os.environ, TMPDIR=str(work / 'tmp'), SOURCE_DATE_EPOCH='0',
                       LC_ALL='C', TZ='UTC', BUILDLOG=str(output / (name + '.build-commands.log')))
    source, archive = sdk / 'host-node-writable.c', sdk / 'lib/libqaplet.a'
    target = work / 'host.o'
    report['external_consumer'].update(source=identity(source), archive=identity(archive))
    run(report, directory, 'writable-compile',
        [tree / 'bin/cosmocc', '-Os', '-D_GNU_SOURCE', '-I' + str(sdk / 'include'), '-c', source, '-o', target],
        args.compile_timeout, work, environment)
    link_portable(args, report, directory, tree, helpers, name, [target, archive], work / (name + '.com'),
                  work, environment)
    publish_ape(work, output, name, helpers,
                ape_helpers.source_cache(args.helper_source_cache.resolve(), consumption_purpose('build', args.controlled_probe)))
    report['artifacts'].append(audit(args, report, directory, tree, name, output))
    shutil.copytree(sdk / 'node-writable', output / 'node-writable')


def run_supplied(args, report, directory, output, loader):
    binary = output / 'qaplet-node-writable.com'
    fixtures = [output / 'node-writable' / name for name in ('budget.mjs', 'stop.mjs')]
    command = run_bounded([*loader, binary, *fixtures], directory, '22-writable-budget')
    report['commands'].append(command)
    passed = (not command['supervisor_reason'] and command['exit_code'] == 0 and
              command['supervisor_cleanup']['complete'] is True and not command['stderr']['size_bytes'] and
              Path(command['stdout_log']).read_bytes().replace(b'\r\n', b'\n') == C_STDOUT)
    report['cases'].append({'case_id': '22-writable-budget', 'required': True, 'status': 'pass' if passed else 'fail',
                            'commands': [command], 'artifact': identity(binary),
                            'fixtures': [identity(fixture) for fixture in fixtures],
                            'native_cleanup_complete': passed})
