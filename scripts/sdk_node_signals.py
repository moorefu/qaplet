#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and replay an outside-source consumer of explicit SDK signals."""
import argparse
import json
import os
from pathlib import Path
import shutil

import ape_helpers
from build_ape import audit, identity, publish_ape, run
from foundation import host_facts
from input_lock import consumption_purpose
from node_package_acceptance import run as run_bounded
from sdk_link import link_portable
from workflow_support import write_json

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


def run_supplied(_args, report, directory, output, loader):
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-report', type=Path, required=True)
    parser.add_argument('--artifact-dir', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    host = host_facts()
    if host['os'] != 'Windows':
        raise ValueError('This entry replays the Ubuntu-built consumer on native Windows')
    producer = json.loads(args.build_report.read_text())
    if (producer['report_kind'], producer['scope'], producer['status'], producer['host']['os']) != (
            'qaplet-sdk', 'node-signals-consume', 'pass', 'Linux'):
        raise ValueError('Successful Ubuntu Node signals consumer required')
    cases = {row['case_id']: row for row in producer['cases']}
    directory = args.report.resolve().with_suffix('')
    directory.mkdir(parents=True, exist_ok=False)
    output = args.artifact_dir.resolve()
    for case, filename in (('35-explicit-sdk-signals', NAME + '.com'),
                           ('35-signal-wake-fault', NAME + '-wake-fault.com')):
        row = cases[case]
        for path, original in ((output / filename, row['artifact']), (output / FIXTURE, row['fixture'])):
            observed = identity(path)
            if any(observed[key] != original[key] for key in ('size_bytes', 'sha256')):
                raise ValueError(f'Consumer input differs from the Ubuntu producer: {path}')
    report = {'scope': 'node-signals-consume-replay', 'host': host, 'producer_report': identity(args.build_report),
              'sdk': producer['sdk'], 'sdk_recipe': producer['sdk_recipe'], 'commands': [], 'cases': []}
    run_supplied(args, report, directory, output, [])
    report['status'] = 'pass' if all(row['status'] == 'pass' for row in report['cases']) else 'fail'
    write_json(args.report, report)
    return report['status'] != 'pass'


if __name__ == '__main__':
    raise SystemExit(main())
