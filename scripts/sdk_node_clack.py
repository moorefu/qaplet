#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build the package-external Clack C consumer from a frozen Ubuntu SDK ZIP."""
import argparse
import json
import os
from pathlib import Path
import shutil
from zipfile import ZipFile

from build_ape import identity, run
from foundation import ROOT, host_facts
from sdk_link import link_portable
from workflow_support import write_json

MEMBERS = ('sdk/include/qaplet.h', 'sdk/lib/libqaplet.a', 'sdk/lib/.aarch64/libqaplet.a')


def matches(path, expected):
    current = identity(path)
    return all(current[key] == expected[key] for key in ('sha256', 'size_bytes'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--supply', required=True, type=Path)
    parser.add_argument('--work', required=True, type=Path)
    args = parser.parse_args()
    args.compile_timeout, args.timeout = 120, 30
    if os.name != 'posix' or os.uname().sysname != 'Linux' or 'ID=ubuntu' not in Path('/etc/os-release').read_text().splitlines():
        parser.error('the portable consumer is built on Ubuntu')
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    source_report = args.supply.resolve() / 'sdk-build.json'
    producer = json.loads(source_report.read_bytes())
    package = source_report.parent / 'artifacts/qaplet-sdk.zip'
    if producer['status'] != 'pass' or producer['controlled_probe'] or not matches(package, producer['package']):
        raise ValueError('successful frozen SDK ZIP and its exact report are required')
    report = {'status': 'fail', 'host': host_facts(), 'source': producer['sdk_recipe']['git_commit'],
              'frozen_sdk_report': identity(source_report), 'sdk_zip': identity(package), 'commands': []}
    try:
        with ZipFile(package) as archive:
            for member in MEMBERS:
                path = work / member
                path.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as original, path.open('xb') as copy:
                    shutil.copyfileobj(original, copy)
        report['sdk_members'] = [identity(work / member) for member in MEMBERS]
        source = work / 'consumer.c'
        shutil.copyfile(ROOT / 'tests/native/sdk_node_clack.c', source)
        report['consumer_source'] = identity(source)
        tree = Path(producer['native_toolchain']['tree'])
        report['loader'] = identity(tree / 'bin/ape-x86_64.elf')
        environment = dict(os.environ, LC_ALL='C', SOURCE_DATE_EPOCH='0', TZ='UTC')
        obj, binary = work / 'consumer.o', work / 'qaplet-clack.com'
        run(report, work, 'compile', [tree / 'bin/cosmocc', '-Os', '-Wall', '-Wextra', '-Wno-missing-field-initializers',
            '-I' + str(work / 'sdk/include'), '-c', source, '-o', obj], args.compile_timeout, work, environment)
        link_portable(args, report, work, tree, producer['portable_helpers'], 'qaplet-clack',
                      [obj, work / 'sdk/lib/libqaplet.a'], binary, work, environment)
        report.update(status='pass', consumer=identity(binary))
    finally:
        write_json(work / 'consumer.json', report)


if __name__ == '__main__':
    main()
