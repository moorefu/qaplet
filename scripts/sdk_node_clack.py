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
from input_lock import attach
from native_toolchain import RECIPE, recheck
from nightly_toolchain import check_cache, validate_lock
from sdk_link import link_portable
from workflow_support import write_json

MEMBERS = ('sdk/include/qaplet.h', 'sdk/lib/libqaplet.a', 'sdk/lib/.aarch64/libqaplet.a')
CONSUMER_SOURCE = ROOT / 'tests/native/sdk_node_clack.c'


def matches(path, expected):
    current = identity(path)
    return all(current[key] == expected[key] for key in ('sha256', 'size_bytes'))


def pinned_toolchain(producer, cache, *, controlled_probe=False):
    active = attach({}, 'probe' if controlled_probe else 'build')
    lock = active.component('cosmocc')
    native = producer['native_toolchain']
    archive = lock['archive']['sha256']
    if (producer['input_lock']['input_id'] != active.identity()['input_id'] or
            native['recipe'] != RECIPE or native['source_archive_sha256'] != archive):
        raise ValueError('Frozen producer toolchain identity differs from the active lock')
    root = cache.resolve()
    return root / RECIPE / archive / 'tree', root / archive, lock


def locked_loader(tree, lock):
    name = 'bin/ape-x86_64.elf'
    expected = next(item for item in lock['files'] if item['path'] == name)
    path = tree / name
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o222 or not matches(path, expected):
        raise ValueError('Active Linux APE loader differs from the pinned toolchain')
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--supply', required=True, type=Path)
    parser.add_argument('--controlled-probe', action='store_true')
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--toolchain-cache', required=True, type=Path)
    parser.add_argument('--portable-helper-dir', type=Path, help='Relocated frozen APE helper binaries')
    args = parser.parse_args()
    args.compile_timeout, args.timeout = 120, 30
    if os.name != 'posix' or os.uname().sysname != 'Linux' or 'ID=ubuntu' not in Path('/etc/os-release').read_text().splitlines():
        parser.error('the portable consumer is built on Ubuntu')
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    source_report = args.supply.resolve() / 'sdk-build.json'
    producer = json.loads(source_report.read_bytes())
    package = source_report.parent / 'artifacts/qaplet-sdk.zip'
    if (producer['status'] != 'pass' or producer['controlled_probe'] is not args.controlled_probe
            or not matches(package, producer['package'])):
        raise ValueError('successful frozen SDK ZIP and its exact report are required')
    report = {'status': 'fail', 'host': host_facts(), 'source': producer['sdk_recipe']['git_commit'],
              'frozen_sdk_report': identity(source_report), 'sdk_zip': identity(package), 'commands': []}
    try:
        if args.controlled_probe:
            from input_lock import consume_identity
            consume_identity(producer, report, 'probe')
            report['controlled_probe'] = True
        with ZipFile(package) as archive:
            for member in MEMBERS:
                path = work / member
                path.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as original, path.open('xb') as copy:
                    shutil.copyfileobj(original, copy)
        report['sdk_members'] = [identity(work / member) for member in MEMBERS]
        source = work / 'consumer.c'
        shutil.copyfile(CONSUMER_SOURCE, source)
        report['consumer_source'] = identity(source)
        tree, original, lock = pinned_toolchain(producer, args.toolchain_cache, controlled_probe=args.controlled_probe)
        validate_lock(lock)
        check_cache(lock, original, report)
        native = {**producer['native_toolchain'], 'tree': str(tree)}
        recheck(native, original / 'tree', lock)
        report['loader'] = identity(locked_loader(tree, lock))
        report['compiler'] = identity(tree / 'bin/cosmocc')
        report['toolchain_cache'] = {'archive': lock['archive'], 'view': str(tree), 'recipe': RECIPE}
        helpers = producer['portable_helpers']
        if args.portable_helper_dir:
            helpers = dict(helpers)
            for key in ('loader', 'packer'):
                path = args.portable_helper_dir / Path(helpers[key]['path']).name
                helpers[key] = {**helpers[key], 'path': str(path.resolve())}
        environment = dict(os.environ, LC_ALL='C', SOURCE_DATE_EPOCH='0', TZ='UTC')
        obj, binary = work / 'consumer.o', work / 'qaplet-clack.com'
        run(report, work, 'compile', [tree / 'bin/cosmocc', '-Os', '-Wall', '-Wextra', '-Wno-missing-field-initializers',
            '-I' + str(work / 'sdk/include'), '-c', source, '-o', obj], args.compile_timeout, work, environment)
        link_portable(args, report, work, tree, helpers, 'qaplet-clack',
                      [obj, work / 'sdk/lib/libqaplet.a'], binary, work, environment)
        recheck(native, original / 'tree', lock)
        report.update(status='pass', consumer=identity(binary))
    finally:
        write_json(work / 'consumer.json', report)


if __name__ == '__main__':
    main()
