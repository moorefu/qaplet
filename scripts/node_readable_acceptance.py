#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare the supplied Readable provider with the fixed Node profile."""
import argparse
import json
import os
from pathlib import Path

from input_lock import InputLock, LOCK as UNIFIED_LOCK
from node_buffer_acceptance import node_environment
from node_oracle import LOCK, configured_oracle, load
from node_writable_acceptance import ROOT, completed, require, run_trace, selected_identity
from sdk import BuildError, check_package
from workflow_support import identity, write_json


def replay(args, output, report):
    source = args.build_report.resolve().parent / 'source'
    build = load(args.build_report)
    recipe = build['sdk_recipe']
    require(build['status'] == 'pass' and not build['controlled_probe'] and
            recipe['git_commit'] == args.source and not recipe['working_tree_dirty'],
            'Expected an ordinary Ubuntu supply built from the named clean source revision')
    artifacts = source.parent / 'artifacts'
    check_package(build, artifacts)
    members = {row['file']: row for row in build['package']['members']}
    files = {row['path']: row for row in recipe['files']}
    target = report['target']
    require(bool(args.loader) == (target == 'linux-x64'), 'Linux needs the locked APE loader')
    loader = [args.loader.resolve()] if args.loader else []
    if loader:
        frozen = InputLock(source / UNIFIED_LOCK.relative_to(ROOT))
        require(frozen.identity() == build['input_lock'], 'Build input lock differs from its frozen source')
        selected_identity(loader[0], next(row for row in frozen.component('cosmocc')['files']
                                         if row['path'] == 'bin/ape-x86_64.elf'))
    executable = artifacts / 'qaplet.com'
    ape = selected_identity(executable, next(row for row in build['artifacts'] if row['name'] == 'qaplet'))
    oracle_configuration = report['oracle_configuration'] = {}
    lock_path = source / LOCK.relative_to(ROOT)
    lock = load(lock_path)
    node = configured_oracle(args.oracle_cache.resolve(), target, lock, output / 'oracle-profile',
                             node_environment(), oracle_configuration)
    require(completed(oracle_configuration['probe']), 'Fixed Node profile probe did not complete')
    report.update(producer=identity(args.build_report), sdk_recipe=recipe['sha256'], sdk=build['sdk']['sha256'],
                  loader=identity(loader[0]) if loader else 'Windows PE CreateProcess', ape=ape,
                  oracle_lock=identity(lock_path), oracle_flags=lock['flags'], npm_inputs=[])
    product_command = [*loader, executable, 'run', '--compat=node']
    oracle_command = [node, *lock['flags']]

    for case, file in (('23-readable-oracle', 'readable.cjs'), ('23-readable-lifecycle', 'lifecycle.cjs'),
                       ('23-readable-default-limits', 'default-limits.mjs')):
        source_path = 'tests/fixtures/node-readable/' + file
        member = 'sdk/node-readable/' + file
        selected_identity(source / source_path, files[source_path])
        fixture = artifacts / member
        row = {'case_id': case, 'fixture': selected_identity(fixture, members[member])}
        selected_identity(fixture, files[source_path])
        execution, product, trace = run_trace(output, case + '-product', [*product_command, fixture, '--'], 'result')
        row.update(execution=execution, product_trace=trace)
        if file != 'default-limits.mjs':
            oracle, expected, trace = run_trace(output, case + '-oracle', [*oracle_command, fixture], 'result')
            row.update(oracle=oracle, oracle_trace=trace)
        else:
            expected = b'23 default Readable budgets pass\n'
        row['status'] = 'pass' if product is not None and product == expected else 'fail'
        report['cases'].append(row)
    selected_identity(executable, ape)
    selected_identity(node, oracle_configuration['executable'])
    return all(case['status'] == 'pass' for case in report['cases'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-report', type=Path, required=True)
    parser.add_argument('--source', required=True)
    parser.add_argument('--oracle-cache', type=Path, required=True)
    parser.add_argument('--loader', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {'report_kind': '23-readable-consumer', 'target': 'win-x64' if os.name == 'nt' else 'linux-x64',
              'source': args.source, 'cases': []}
    try:
        report['status'] = 'pass' if replay(args, output, report) else 'fail'
    except (BuildError, ValueError, KeyError, OSError, StopIteration) as error:
        report.update(status='fail', error=str(error))
    write_json(output / 'report.json', report)
    print(report['status'], output / 'report.json')
    return int(report['status'] != 'pass')


if __name__ == '__main__':
    raise SystemExit(main())
