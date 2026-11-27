#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build the package-external natural finish C Host and consume its supplied image."""
import argparse
import json
import os
from pathlib import Path
import shutil

import ape_helpers
from build_ape import audit, identity, publish_ape, run
from input_lock import consumption_purpose
from sdk_link import link_portable
from sdk_node_format import regular_case

NAME = 'qaplet-node-finish'
MODES = ('revive', 'unsettled', 'unsettled-throw', 'ref', 'held', 'budget', 'stop', 'close')

def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    (work / 'tmp').mkdir(parents=True)
    env = dict(os.environ, TMPDIR=str(work / 'tmp'), SOURCE_DATE_EPOCH='0', LC_ALL='C',
               TZ='UTC', BUILDLOG=str(output / (NAME + '.build-commands.log')))
    source = sdk / 'host-node-finish.c'
    archive = sdk / 'lib/libqaplet.a'
    report['node_finish_consumer'] = {'source': identity(source),
                                      'header': identity(sdk / 'include/qaplet.h'),
                                      'archive': identity(archive), 'private_headers': False}
    host = work / 'host.o'
    run(report, directory, NAME + '-compile',
        [tree / 'bin/cosmocc', '-Os', '-D_GNU_SOURCE', '-I' + str(sdk / 'include'),
         '-c', source, '-o', host], args.compile_timeout, work, env)
    for arch, obj in (('x86_64', host), ('aarch64', work / '.aarch64/host.o')):
        retained = directory / ('host-node-finish-' + arch + '.o')
        shutil.copyfile(obj, retained)
        report['node_finish_consumer'][arch] = identity(retained)
    link_portable(args, report, directory, tree, helpers, NAME, [host, archive],
                  work / (NAME + '.com'), work, env)
    publish_ape(work, output, NAME, helpers,
                ape_helpers.source_cache(args.helper_source_cache.resolve(),
                                         consumption_purpose('build', args.controlled_probe)))
    report['artifacts'].append(audit(args, report, directory, tree, NAME, output))

def run_cases(report, directory, image, loader, timeout):
    for mode in MODES:
        regular_case(report, directory, '20-c-' + mode, [*loader, image, mode],
                     'natural finish ' + mode + ': pass\n', timeout,
                     controlled=mode in ('ref', 'held', 'budget'))
        case = report['cases'][-1]
        fixture = directory / case['case_id'] / 'entry.mjs'
        case['generated_fixture'] = identity(fixture) if fixture.is_file() else None

def run_supplied(args, report, directory, output, loader):
    run_cases(report, directory, output / (NAME + '.com'), loader, args.timeout)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--loader', type=Path)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {'artifact': identity(args.artifact), 'runner': identity(Path(__file__)),
              'commands': [], 'cases': []}
    run_cases(report, output, args.artifact.resolve(), [args.loader.resolve()] if args.loader else [], 15)
    report['status'] = 'pass' if all(case['status'] == 'pass' for case in report['cases']) else 'fail'
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(report['status'])
    return report['status'] != 'pass'

if __name__ == '__main__':
    raise SystemExit(main())
