#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile a package-external exception Host on Ubuntu and replay its supplied bytes."""
import argparse
import json
import os
from pathlib import Path
import sys
from zipfile import ZipFile

from foundation import command, host_facts
from node_package_acceptance import ROOT, run
from workflow_support import identity, write_json

CASES = ('diagnostic', 'getter', 'proxy', 'rejection-shape', 'late', 'budget', 'allocation',
         'stop', 'close', 'held-close')
FAULTS = ('engine', 'native', 'control')
MEMBERS = ('sdk/include/qaplet.h', 'sdk/lib/libqaplet.a', 'sdk/lib/.aarch64/libqaplet.a')


def produce(args, output, report):
    if sys.platform != 'linux' or 'ID=ubuntu' not in Path('/etc/os-release').read_text().splitlines():
        raise ValueError('The C Host producer must run on Ubuntu')
    build = json.loads(args.build_report.read_bytes())
    archive = identity(args.sdk_archive)
    if (build['report_kind'], build['scope'], build['status']) != ('qaplet-sdk', 'build', 'pass'):
        raise ValueError('Expected a successful SDK producer receipt')
    if build['sdk_recipe']['working_tree_dirty']:
        raise ValueError('The package must come from fixed clean source')
    zip_record = next(row for row in build['distribution'] if row['file'] == 'qaplet-sdk.zip')
    if any(zip_record[key] != archive[key] for key in ('sha256', 'size_bytes')):
        raise ValueError('The supplied SDK ZIP differs from the producer receipt')
    contents = {row['file']: row for row in build['distribution']}
    package = output / 'package'
    with ZipFile(args.sdk_archive) as supplied:
        for member in MEMBERS:
            unpacked = Path(supplied.extract(member, package))
            check = identity(unpacked)
            if any(contents[member][key] != check[key] for key in ('sha256', 'size_bytes')):
                raise ValueError('Unpacked SDK member differs from the producer receipt: ' + member)
    root = package / 'sdk'
    consumer = ROOT / ('tests/native/sdk_node_exception_faults.c' if args.faults else
                       'tests/native/sdk_node_exceptions.c')
    image = output / 'qaplet-node-exceptions.com'
    compiler = args.compiler.resolve(strict=True)
    report.update(package={'archive': archive, 'receipt': identity(args.build_report),
                           'source': build['sdk_recipe']['git_commit'],
                           'recipe_sha256': build['sdk_recipe']['sha256'],
                           'sdk_sha256': build['sdk']['sha256'],
                           'controlled_probe': build['controlled_probe'],
                           'members': [identity(package / member) for member in MEMBERS]},
                  consumer=identity(consumer), compiler=identity(compiler),
                  controlled_faults=args.faults)
    wraps = ('-Wl,--wrap=malloc', '-Wl,--wrap=calloc', '-Wl,--wrap=clock_gettime') if args.faults else ()
    argv = [str(path) for path in (compiler, '-Os', '-D_GNU_SOURCE', '-I' + str(root / 'include'),
             consumer, root / 'lib/libqaplet.a', *wraps, '-lm', '-lpthread', '-o', image)]
    environment = dict(os.environ, SOURCE_DATE_EPOCH='0', LC_ALL='C', TZ='UTC', BUILDLOG=str(output / 'build.log'))
    result, _, _ = command(argv, output, 'compile', 180, cwd=output, env=environment)
    report['compile'] = result
    if result['exit_code'] != 0 or result['timed_out']:
        return 'fail'
    report['artifact'] = identity(image)
    return 'pass'


def consume(args, output, report):
    producer = json.loads(args.consumer_build_report.read_bytes())
    image = identity(args.artifact)
    if producer['status'] != 'pass' or any(
            producer['artifact'][key] != image[key] for key in ('sha256', 'size_bytes')):
        raise ValueError('The supplied public C image differs from the Ubuntu producer')
    report.update(artifact=image, producer=identity(args.consumer_build_report),
                  package=producer['package'], consumer=producer['consumer'],
                  controlled_faults=producer['controlled_faults'], cases=[])
    product = [*([args.loader.resolve()] if args.loader else []), args.artifact.resolve()]
    kind = 'controlled' if producer['controlled_faults'] else 'public C'
    for case in FAULTS if producer['controlled_faults'] else CASES:
        observed = run([*product, case], output, case)
        raw = Path(observed['stdout_log']).read_bytes()
        passed = (observed['supervisor_reason'] is None and observed['exit_code'] == 0 and
                  observed.get('supervisor_cleanup', {}).get('complete') and
                  not Path(observed['stderr_log']).read_bytes() and
                  raw.replace(b'\r\n', b'\n') == (f'exception {kind} {case}: pass\n').encode())
        directory = Path(observed['cwd'])
        evidence = [identity(directory / filename) for filename in
                    ('entry.cjs', 'entry.mjs', 'trace.log', 'forbidden.log', 'held-observation.json')
                    if (directory / filename).is_file()]
        report['cases'].append({'id': case, 'observation': observed, 'files': evidence, 'passed': bool(passed)})
        print(case, 'pass' if passed else 'fail')
    return 'pass' if all(case['passed'] for case in report['cases']) else 'fail'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    build = modes.add_parser('build')
    build.add_argument('--compiler', type=Path, required=True)
    build.add_argument('--build-report', type=Path, required=True)
    build.add_argument('--sdk-archive', type=Path, required=True)
    build.add_argument('--faults', action='store_true', help='Build the separate link-controlled fault consumer')
    replay = modes.add_parser('run')
    replay.add_argument('--artifact', type=Path, required=True)
    replay.add_argument('--consumer-build-report', type=Path, required=True)
    replay.add_argument('--loader', type=Path)
    for mode in (build, replay):
        mode.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {'scope': args.mode + ' package-external exception C Host',
              'host': host_facts(), 'runner': identity(__file__)}
    try:
        report['status'] = produce(args, output, report) if args.mode == 'build' else consume(args, output, report)
    except (ValueError, OSError, KeyError, StopIteration) as exc:
        report.update(status='fail', reason=str(exc))
    write_json(output / 'report.json', report)
    print(report['status'], report.get('reason', ''))
    return report['status'] != 'pass'


if __name__ == '__main__':
    raise SystemExit(main())
