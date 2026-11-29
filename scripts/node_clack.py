#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay the real Clack wizard with sealed inputs and native terminal evidence."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys

from foundation import ROOT, host_facts
from node_clack_terminal import CASES, SDK_CASES, environment
from node_oracle import LOCK, configured_oracle, load
from sdk_node_clack import matches
from workflow_support import identity, write_json

FIXTURES = ('cli.mjs', 'entry.mjs', 'sdk.mjs', 'wizard.mjs')
SDK_COMMON = ('success', 'decline', 'raw-ctrl-c', 'eof', 'save-error')
DIFFERENTIAL_FIELDS = ('exit_code', 'checks')


def inventory(path):
    return {file.relative_to(path).as_posix(): identity(file)['sha256'] for file in sorted(path.rglob('*')) if file.is_file()}


def stage(args, work, report):
    app = work / 'app'
    evidence = work / 'npm-inputs.json'
    replay = work / 'npm-inputs-replayed.json'
    command = [sys.executable, str(ROOT / 'scripts/npm_inputs.py')]
    subprocess.run([*command, 'materialize', '--cache', str(args.npm_cache), '--output', str(app),
                    '--report', str(evidence)], check=True)
    subprocess.run([*command, 'verify', '--cache', str(args.npm_cache), '--materialized', str(app),
                    '--report', str(replay)], check=True)
    report.update(npm_inputs=identity(evidence), npm_replay=identity(replay), fixtures=[])
    for name in FIXTURES:
        shutil.copyfile(ROOT / 'tests/fixtures/node-clack' / name, app / name)
        report['fixtures'].append(identity(app / name))
    return app


def replay(work, case, command, sdk=False):
    path = work / 'report.json'
    runner = [sys.executable, str(ROOT / 'scripts/node_clack_terminal.py'), '--report', str(path), '--case', case]
    if sdk:
        runner.append('--sdk')
    process = subprocess.run([*runner, '--', *map(str, command)], capture_output=True, timeout=65)
    work.mkdir(parents=True, exist_ok=True)
    stdout, stderr = work / 'runner-stdout.bin', work / 'runner-stderr.bin'
    stdout.write_bytes(process.stdout)
    stderr.write_bytes(process.stderr)
    record = {'status': 'fail', 'runner_exit': process.returncode, 'runner_stdout': identity(stdout),
              'runner_stderr': identity(stderr)}
    if path.is_file():
        body = load(path)
        record.update(status=body['status'], report=identity(path), exit_code=body['exit_code'], checks=body['checks'])
        if body['config'] is not None:
            record['config_sha256'] = body['config']['sha256']
    return record


def compare(executor, work, case, oracle, product):
    left = executor.submit(replay, work / 'oracle', case, oracle)
    right = executor.submit(replay, work / 'cli', case, product)
    oracle_result, product_result = left.result(), right.result()
    differences = [field for field in (*DIFFERENTIAL_FIELDS, 'config_sha256')
                   if oracle_result.get(field) != product_result.get(field)]
    passed = oracle_result['status'] == product_result['status'] == 'pass' and not differences
    return {'oracle': oracle_result, 'cli': product_result, 'differences': differences,
            'status': 'pass' if passed else 'fail'}


def verified_product(args, report):
    build = args.supply / 'sdk-build.json'
    producer = load(build)
    if producer['status'] != 'pass' or producer['controlled_probe']:
        raise ValueError('Need a successful frozen ordinary SDK producer')
    path = args.supply / 'artifacts/qaplet.com'
    artifact = next(item for item in producer['artifacts'] if item['name'] == 'qaplet')
    package = args.supply / 'artifacts/qaplet-sdk.zip'
    if not matches(path, artifact) or not matches(package, producer['package']):
        raise ValueError('Supplied CLI or SDK differs from the pinned artifact')
    report.update(sdk_report=identity(build), cli=identity(path), sdk_zip=identity(package),
                  source_commit=producer['sdk_recipe']['git_commit'], sdk_recipe=producer['sdk_recipe']['sha256'])
    loader = []
    if os.name != 'nt':
        loader = [Path(producer['native_toolchain']['tree']) / 'bin/ape-x86_64.elf']
        report['loader'] = identity(loader[0])
    return loader, path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('work', 'npm-cache', 'oracle-cache', 'oracle-acquisition', 'supply'):
        parser.add_argument('--' + name, required=True, type=lambda path: Path(path).resolve())
    parser.add_argument('--consumer', type=lambda path: Path(path).resolve(), help='Optional qaplet-clack.com Ubuntu output')
    parser.add_argument('--case', choices=CASES, action='append', help='Run only selected differential cases')
    args = parser.parse_args()
    work = args.work
    work.mkdir(parents=True, exist_ok=False)
    host = host_facts()
    cases = args.case or CASES
    report = {'status': 'fail', 'host': host,
              'differential': {case: {'status': 'not_run'} for case in CASES},
              'sdk': {case: {'status': 'not_run'} for case in (*SDK_COMMON, *SDK_CASES)}, 'oracle': {},
              'drivers': [identity(ROOT / 'scripts' / name) for name in
                          ('node_clack.py', 'node_clack_terminal.py', 'node_clack_console.py')],
              'other_hosts': 'not_run', 'normalization': ['Console screen rows joined at hard wraps',
              'compare exit status, individual public assertions and exact configuration digest']}
    try:
        target = {'Linux': 'linux-x64', 'Windows': 'win-x64'}[host['os']]
        lock = load(LOCK)
        acquisition = load(args.oracle_acquisition)
        if acquisition['status'] != 'pass' or acquisition['lock']['sha256'] != identity(LOCK)['sha256']:
            raise ValueError('Oracle acquisition receipt does not match the original fixed lock')
        report['oracle'].update(lock=identity(LOCK), flags=lock['flags'], profile=lock['profile'], target=target,
                                acquisition=identity(args.oracle_acquisition), signature=acquisition['signature'])
        try:
            oracle = configured_oracle(args.oracle_cache, target, lock, work / 'oracle-profile', environment(), report['oracle'])
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            report['status'] = 'blocked'
            raise
        loader, product = verified_product(args, report)
        app = stage(args, work, report)
        before = inventory(app)
        report['application_inputs'] = before
        with ThreadPoolExecutor(max_workers=2) as executor:
            for case in cases:
                if os.name == 'nt' and case == 'sigterm':
                    report['differential'][case] = {'status': 'not_run', 'reason': 'native Windows Console SIGINT only'}
                    continue
                report['differential'][case] = compare(executor, work / case, case, [oracle, *lock['flags'], app / 'cli.mjs'],
                                                       [*loader, product, 'run', '--compat=node', app / 'cli.mjs', '--'])
        if args.consumer:
            path = args.consumer.parent / 'consumer.json'
            producer = load(path)
            if (producer['status'] != 'pass' or producer['sdk_zip']['sha256'] != report['sdk_zip']['sha256'] or
                    not matches(args.consumer, producer['consumer'])):
                raise ValueError('Consumer is not the supplied SDK ZIP’s verified C build')
            report['consumer'] = {'producer': identity(path), 'binary': identity(args.consumer)}
            for case in (*SDK_COMMON, *SDK_CASES):
                report['sdk'][case] = replay(work / 'sdk' / case, case, [*loader, args.consumer, app / 'sdk.mjs', case], sdk=True)
        report['application_inputs_unchanged'] = inventory(app) == before
        outcomes = [*report['differential'].values(), *report['sdk'].values()]
        report['status'] = 'pass' if report['application_inputs_unchanged'] and all(
            item['status'] in ('pass', 'not_run') for item in outcomes) else 'fail'
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        report['error'] = str(error)
    finally:
        write_json(work / 'clack.json', report)
    return report['status'] != 'pass'


if __name__ == '__main__':
    raise SystemExit(main())
