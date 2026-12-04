#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare public natural finish traces and actual OS results with fixed Node."""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
from pathlib import Path

from foundation import host_facts
from node_buffer_acceptance import FLAGS, identity
from node_oracle import oracle_binary
from node_package_acceptance import run

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    'hooks.mjs': ('before:1:0\ntick\nmicrotask\nimmediate\nbefore:2:-1\nexit:-1:-1\n', -1, False),
    'unsettled.mjs': ('before:0:undefined\nexit:13:13\n', 13, True),
    'unsettled-zero.mjs': ('exit:13:13\n', 0, True),
    'unsettled-throw.mjs': ('13', 0, True),
    'unsettled-tagged.mjs': ('13', 0, True),
    'settled-tagged.mjs': ('0', 0, False),
    'unsettled-custom.mjs': ('before:-1:-1\nexit:-1:-1\n', -1, False),
    'settled-after-before-exit.mjs': ('before:0:undefined\nsettled\nexit:0:undefined\n', 0, False),
    'natural-signed.cjs': ('exit:0:undefined\nsigned:-2147483648\n', -2147483648, False),
    'exit-throw-unset.cjs': ('exit:0:undefined\n', 1, False),
    'exit-throw-zero.cjs': ('exit:0:0\n', 0, False),
    'exit-throw-seven.cjs': ('exit:7:7\n', 7, False),
    'exit-throw-cleared.cjs': ('exit:7:7\n', 1, False),
}
EXIT_ERRORS = {name: b'natural-exit-hook-failure' for name in CASES if name.startswith('exit-throw-')}
EXIT_ERRORS['unsettled-throw.mjs'] = b'final hook'
TAGGED_EXITS = ('unsettled-tagged.mjs', 'settled-tagged.mjs')
OBSERVED_DIFFERENCE = 'unsettled-custom.mjs'


def product_inputs(receipt, artifact, *, controlled_probe=False):
    raw = receipt.read_bytes()
    build = json.loads(raw)
    recipe = build['sdk_recipe']
    if (build['report_kind'], build['scope'], build['status']) != ('qaplet-sdk', 'build', 'pass'):
        raise ValueError('Expected a successful SDK build receipt')
    if build['controlled_probe'] is not controlled_probe or recipe['working_tree_dirty'] is not False:
        raise ValueError('SDK build scope differs from the requested fixed-source comparison')
    source, recipe_sha, sdk_sha = recipe['git_commit'], recipe['sha256'], build['sdk']['sha256']
    if not re.fullmatch(r'[0-9a-f]{40}', source) or not all(
            re.fullmatch(r'[0-9a-f]{64}', digest) for digest in (recipe_sha, sdk_sha)):
        raise ValueError('Invalid source, recipe, or SDK identity')
    images = [item for item in build['artifacts'] if item['name'] == 'qaplet']
    if len(images) != 1 or any(images[0][key] != artifact[key] for key in ('size_bytes', 'sha256')):
        raise ValueError('The CLI image differs from the SDK build receipt')
    return {'receipt': {'path': str(receipt), 'sha256': hashlib.sha256(raw).hexdigest(), 'size_bytes': len(raw)},
            'source': source, 'recipe_sha256': recipe_sha,
            'sdk_sha256': sdk_sha, 'ape': artifact}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--oracle', type=Path, required=True)
    parser.add_argument('--loader', type=Path)
    parser.add_argument('--build-report', type=Path, required=True,
                        help='Independent ordinary SDK producer receipt for the supplied CLI')
    parser.add_argument('--profile', choices=('ordinary', 'unsettled-custom'), default='ordinary')
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    args.artifact = args.artifact.resolve(strict=True)
    args.oracle = args.oracle.resolve(strict=True)
    args.loader = args.loader.resolve(strict=True) if args.loader else None
    artifact = identity(args.artifact)
    provenance = product_inputs(args.build_report.resolve(strict=True), artifact)
    lock_file = ROOT / 'toolchains/node-oracle.lock.json'
    lock = json.loads(lock_file.read_text(encoding='utf-8'))
    host = host_facts()
    system = {'Linux': 'linux', 'Darwin': 'darwin', 'Windows': 'win'}[host['os']]
    arch = {'x86_64': 'x64', 'aarch64': 'arm64'}[host['execution_arch']]
    target = system + '-' + arch
    _, archive, executable = oracle_binary(args.oracle.parents[2], target, lock)
    oracle = identity(args.oracle)
    if oracle['sha256'] != executable['sha256'] or FLAGS != lock['flags']:
        raise ValueError('Oracle executable/profile differs from the fixed original archive')
    matrix = json.loads((ROOT / 'compat/matrix.json').read_text(encoding='utf-8'))
    diagnostic_difference = next(entry for entry in matrix['entries']
                                 if entry['id'] == '20-node-process-unsettled-custom-diagnostic')
    observe_difference = args.profile == 'unsettled-custom'
    if observe_difference and (target not in diagnostic_difference['platforms'] or
                               '20-unsettled-custom' not in diagnostic_difference['cases']):
        parser.error('The unsettled-custom observation is not registered for this target')
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {'artifact': artifact, 'product_inputs': provenance, 'profile': args.profile,
              'oracle': oracle, 'oracle_lock': identity(lock_file),
              'oracle_archive': archive, 'oracle_flags': FLAGS, 'target': target, 'host': platform.platform(),
              'runner': identity(Path(__file__)), 'cases': []}
    product = [*([args.loader] if args.loader else []), args.artifact, 'run', '--compat=node']
    for name, (expected, signed, warning) in CASES.items():
        if (name == OBSERVED_DIFFERENCE) != observe_difference:
            continue
        original = ROOT / 'tests/fixtures/node-finish' / name
        os_code = signed & (0xffffffff if os.name == 'nt' else 0xff)
        case = {'id': '20-' + Path(name).stem, 'source': identity(original), 'expected_trace': expected,
                'application_code': signed, 'expected_os_code': os_code}
        if observe_difference:
            case['known_difference'] = diagnostic_difference['difference']
        for provider, command in (('product', product), ('oracle', [args.oracle, *FLAGS])):
            directory = output / name / provider
            directory.mkdir(parents=True)
            fixture = directory / name
            shutil.copyfile(original, fixture)
            result = run([*command, fixture], directory, 'command', cwd=directory)
            if name == 'unsettled-throw.mjs' or name in TAGGED_EXITS:
                trace = directory / 'events.log'
            else:
                trace = fixture.with_name(fixture.name + '.trace')
            recorded = trace.read_text(encoding='utf-8') if trace.exists() else None
            stderr = Path(result['stderr']['path']).read_bytes()
            field = b'UNSETTLED_ENTRY' if provider == 'product' else b'Detected unsettled top-level await'
            expected_warning = warning or (observe_difference and provider == 'product')
            expected_fields = []
            if expected_warning:
                expected_fields.append(field)
            if name in EXIT_ERRORS:
                expected_fields.append(EXIT_ERRORS[name])
                if provider == 'product':
                    expected_fields.append(b'code=7 ')
            if name in TAGGED_EXITS:
                expected_fields.append(b'code=6 UNSUPPORTED' if provider == 'product' else b'ERR_UNKNOWN_BUILTIN_MODULE')
            complete = result['reaped'] and result['supervisor_reason'] is None
            diagnostics_match = ((field in stderr) == expected_warning and
                                 (all(part in stderr for part in expected_fields) if expected_fields else not stderr))
            if observe_difference and provider == 'product':
                diagnostics_match = stderr.splitlines() == [b'qaplet: UNSETTLED_ENTRY']
            case[provider] = {**result, 'fixture': identity(fixture), 'trace': recorded,
                              'matches_expected': complete and diagnostics_match and
                              result['exit_code'] == os_code and not result['stdout']['size_bytes'] and recorded == expected,
                              'trace_file': identity(trace) if trace.exists() else None}
        product_result, oracle_result = case['product'], case['oracle']
        passed = product_result['matches_expected'] and oracle_result['matches_expected']
        case['status'] = 'pass' if passed else 'fail'
        if observe_difference:
            if not all(result['reaped'] and result['supervisor_reason'] is None for result in (product_result, oracle_result)):
                case['comparison'] = 'run_failed'
            else:
                left = (product_result['exit_code'], product_result['trace'],
                        product_result['stdout']['sha256'], product_result['stderr']['sha256'])
                right = (oracle_result['exit_code'], oracle_result['trace'],
                         oracle_result['stdout']['sha256'], oracle_result['stderr']['sha256'])
                case['comparison'] = 'mismatch' if left != right else 'match'
            case['observation'] = ('expected_difference' if passed and case['comparison'] == 'mismatch'
                                   else 'unexpected_observation')
            case['status'] = 'unexpected_observation' if case['comparison'] == 'match' else case['comparison']
        report['cases'].append(case)
    if observe_difference:
        report['status'] = report['cases'][0]['status']
        report['observation'] = report['cases'][0]['observation']
    else:
        report['status'] = 'pass' if all(case['status'] == 'pass' for case in report['cases']) else 'fail'
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(report['status'])
    return report['status'] != 'pass'

if __name__ == '__main__':
    raise SystemExit(main())
