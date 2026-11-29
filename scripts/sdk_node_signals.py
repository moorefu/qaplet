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
WAKE = (b'controlled wake failure: accepted signal, independent ERRNO/EIO core first cause, no late JS, native quiescent',)


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    source, archive = sdk / 'host-node-signals.c', sdk / 'lib/libqaplet.a'
    report['external_consumer'].update(source=identity(source), archive=identity(archive), private_headers=False)
    helper_source = ape_helpers.source_cache(args.helper_source_cache.resolve(),
                                             consumption_purpose('build', args.controlled_probe))
    for built, fault in ((NAME, False), (NAME + '-wake-fault', True)):
        here = work / built
        (here / 'tmp').mkdir(parents=True)
        target = here / 'host.o'
        env = dict(os.environ, TMPDIR=str(here / 'tmp'), SOURCE_DATE_EPOCH='0', LC_ALL='C', TZ='UTC',
                   BUILDLOG=str(output / (built + '.build-commands.log')))
        run(report, directory, built + '-compile',
            [tree / 'bin/cosmocc', '-Os', '-D_GNU_SOURCE', *(['-DQAPLET_SIGNAL_WAKE_PROBE'] if fault else []),
             '-I' + str(sdk / 'include'), '-c', source, '-o', target], args.compile_timeout, here, env)
        link_portable(args, report, directory, tree, helpers, built, [target, archive], here / (built + '.com'),
                      here, env, libraries=(*(['-Wl,--wrap=send'] if fault else []), '-lm', '-lpthread'))
        publish_ape(here, output, built, helpers, helper_source)
        report['artifacts'].append(audit(args, report, directory, tree, built, output))
    shutil.copyfile(sdk / 'modules' / FIXTURE, output / FIXTURE)


def run_supplied(args, report, directory, output, loader):
    fixture = output / FIXTURE
    for case, expected, fault in (('35-explicit-sdk-signals', EXPECTED, False), ('35-signal-wake-fault', WAKE, True)):
        binary = output / (NAME + ('-wake-fault.com' if fault else '.com'))
        result = run_bounded([*loader, binary, fixture, *(['--wake-fault'] if fault else [])], directory, case)
        report['commands'].append(result)
        passed = (not result['supervisor_reason'] and result['exit_code'] == 0 and
                  result['supervisor_cleanup']['complete'] and not result['stderr']['size_bytes'] and
                  tuple(Path(result['stdout_log']).read_bytes().splitlines()) == expected)
        report['cases'].append({'case_id': case, 'required': True, 'status': 'pass' if passed else 'fail',
                                'controlled_system_fixture': fault, 'commands': [result],
                                'artifact': identity(binary), 'fixture': identity(fixture),
                                'native_cleanup_complete': passed})
