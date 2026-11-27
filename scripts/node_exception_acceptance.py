#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare application exception events through the file CLI and fixed Node."""
import argparse
import json
import shutil
from pathlib import Path

from node_finish_acceptance import product_inputs
from node_package_acceptance import ROOT, package_arguments, package_oracle, run
from workflow_support import identity, write_json

CASES = {
    'root-handled.cjs': (0, [
        ['monitor', True, 'TypeError', 'E_ORIGINAL', 'uncaughtException'],
        ['uncaught', True, 'TypeError', 'E_ORIGINAL', 'uncaughtException'], ['exit', 0],
    ]),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    package_arguments(parser)
    parser.add_argument('--build-report', type=Path, required=True)
    parser.add_argument('--controlled-probe', action='store_true')
    parser.add_argument('--case', action='append', choices=CASES)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    product = [*([args.loader.resolve()] if args.loader else []),
               args.artifact.resolve(), 'run', '--compat=node']
    report = {'scope': 'public Node exception events', 'cases': [],
              'controlled_probe': args.controlled_probe,
              'product_inputs': product_inputs(args.build_report.resolve(), identity(args.artifact),
                                               controlled_probe=args.controlled_probe),
              'runner': identity(__file__)}
    oracle = package_oracle(args, output, report)
    if oracle is None:
        return 1

    for name in args.case or CASES:
        source = ROOT / 'tests/fixtures/node-exceptions' / name
        expected_code, expected_trace = CASES[name]
        case = {'id': name, 'source': identity(source), 'expected_code': expected_code,
                'expected_trace': expected_trace}
        for provider, command in (('product', product), ('oracle', oracle)):
            directory = output / name / provider
            directory.mkdir(parents=True)
            fixture = directory / name
            shutil.copyfile(source, fixture)
            result = run([*command, fixture], directory, 'command', cwd=directory)
            trace = directory / 'events.log'
            observed = [json.loads(line) for line in trace.read_text(encoding='utf-8').splitlines()] if trace.exists() else []
            passed = (observed == expected_trace and result['exit_code'] == expected_code
                      and result['supervisor_reason'] is None and result['supervisor_cleanup']['complete'])
            case[provider] = {'fixture': identity(fixture), 'trace': observed,
                              'observation': result, 'passed': passed}
        case['status'] = 'pass' if all(case[p]['passed'] for p in ('product', 'oracle')) else 'fail'
        report['cases'].append(case)
        print(name, case['status'])
    report['status'] = 'pass' if all(case['status'] == 'pass' for case in report['cases']) else 'fail'
    write_json(output / 'report.json', report)
    return report['status'] != 'pass'


if __name__ == '__main__':
    raise SystemExit(main())
