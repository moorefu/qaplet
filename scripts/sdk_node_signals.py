#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and replay an outside-source consumer of explicit SDK signals."""
import os
from pathlib import Path
import shutil

import ape_helpers
from build_ape import audit, identity, publish_ape, run
from input_lock import consumption_purpose
from node_package_acceptance import run as run_bounded
from sdk_link import link_portable

NAME = 'qaplet-node-signals'
FIXTURE = 'node-signals-sdk.mjs'
EXPECTED = (
    b'explicit SIGINT/SIGTERM: coalesced identities on owner, full queue FIFO, second Runtime isolated',
    b'default SDK SIGTERM: application 143, no hooks, no core first cause, native quiescent',
    b'stop before claim: application stop and core first cause preserved with full queue',
    b'close during accepted notification: destroy busy until publisher exits, no late JS; Host handler preserved',
)


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    (work / 'tmp').mkdir(parents=True)
    source, archive, target = sdk / 'host-node-signals.c', sdk / 'lib/libqaplet.a', work / 'host.o'
    env = dict(os.environ, TMPDIR=str(work / 'tmp'), SOURCE_DATE_EPOCH='0', LC_ALL='C', TZ='UTC',
               BUILDLOG=str(output / (NAME + '.build-commands.log')))
    report['external_consumer'].update(source=identity(source), archive=identity(archive), private_headers=False)
    run(report, directory, NAME + '-compile',
        [tree / 'bin/cosmocc', '-Os', '-D_GNU_SOURCE', '-I' + str(sdk / 'include'), '-c', source,
         '-o', target], args.compile_timeout, work, env)
    link_portable(args, report, directory, tree, helpers, NAME, [target, archive], work / (NAME + '.com'),
                  work, env)
    publish_ape(work, output, NAME, helpers,
                ape_helpers.source_cache(args.helper_source_cache.resolve(),
                                         consumption_purpose('build', args.controlled_probe)))
    report['artifacts'].append(audit(args, report, directory, tree, NAME, output))
    shutil.copyfile(sdk / 'modules' / FIXTURE, output / FIXTURE)


def run_supplied(args, report, directory, output, loader):
    binary, fixture = output / (NAME + '.com'), output / FIXTURE
    result = run_bounded([*loader, binary, fixture], directory, '35-explicit-sdk-signals')
    report['commands'].append(result)
    passed = (not result['supervisor_reason'] and result['exit_code'] == 0 and
              result['supervisor_cleanup']['complete'] and not result['stderr']['size_bytes'] and
              tuple(Path(result['stdout_log']).read_bytes().splitlines()) == EXPECTED)
    report['cases'].append({'case_id': '35-explicit-sdk-signals', 'required': True,
                            'status': 'pass' if passed else 'fail', 'commands': [result],
                            'artifact': identity(binary), 'fixture': identity(fixture),
                            'native_cleanup_complete': passed})
