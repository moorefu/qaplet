#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare application exception events through the file CLI and fixed Node."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path, PureWindowsPath

from node_finish_acceptance import product_inputs
from node_package_acceptance import ROOT, package_arguments, package_oracle, run
from workflow_support import identity, write_json

CASES = {
    'root-handled.cjs': (0, [
        ['monitor', True, 'TypeError', 'E_ORIGINAL', 'uncaughtException'],
        ['uncaught', True, 'TypeError', 'E_ORIGINAL', 'uncaughtException'], ['exit', 0],
    ]),
    'channels.cjs': (0, [
        ['sync', 'Error', 'ENOENT', True, 'open', 'missing-ticket-21-entry.data', False],
        ['returned-promise', True],
        ['rejection', 'AbortError', 'ABORT_ERR', True, True, False, False, False],
        ['callback', 'uncaughtException', 'Error', 'ENOENT', True, 'open', 'missing-ticket-21-entry.data', False],
    ]),
}

TRACE_FILE_CASES = {
    'initial-batch.cjs': [
        ['unhandled', 'first', True], ['unhandled', 'second', True], 'second caught',
    ],
    'listener-throw-batch.cjs': [
        ['unhandled', 'first'], ['caught', 'listener threw', 'uncaughtException'],
    ],
    'deleted-error-stack.cjs': [
        ['monitor', False, 'UnhandledPromiseRejection', 'ERR_UNHANDLED_REJECTION', 'unhandledRejection'],
        ['caught', False, 'UnhandledPromiseRejection', 'ERR_UNHANDLED_REJECTION', 'unhandledRejection'],
    ],
    'late-warning-cutoff.cjs': [
        ['unhandled', 'first'], ['unhandled', 'second'], 'first catch', ['handled', 'first'],
        ['handled', 'second'], ['unhandled', 'third'], 'second catch', 'from first handled job',
    ],
}

REFERENCE_INDEX = '4a0e57edb2156d8a59ad546ff0925125fb40a156319637863658662b3f2443cc'
REFERENCE_LOG = b"fs.writeSync(1, JSON.stringify({event,...fields})+'\\n')"
EVENT_FILE_LOG = b"fs.appendFileSync('events.log', JSON.stringify({event,...fields})+'\\n')"
REFERENCE_FS = b"const fs = process.getBuiltinModule('node:fs');"
FILE_IMPORTS = {
    'cjs': b"const fs = require('node:fs');",
    'mjs': b"import * as fs from 'node:fs';",
}
REFERENCE_HEADER = b"log('start',{version:process.version,platform:process.platform,arch:process.arch,flags:process.execArgv});\n"


def retained_bytes(path, expected):
    raw = path.read_bytes()
    actual = {'path': str(path), 'size_bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    if any(expected[key] != actual[key] for key in expected):
        raise ValueError('Retained reference evidence differs: ' + path.name)
    return raw, actual


def retained_payload(directory, name, index):
    matches = [item for item in index if PureWindowsPath(item['path']).name == name]
    if len(matches) != 1:
        raise ValueError('Expected one retained index entry for ' + name)
    return retained_bytes(directory / name, {key: matches[0][key] for key in ('size_bytes', 'sha256')})


def reference_cases(directory, report):
    index_raw, index = retained_bytes(directory / 'index.json', {'sha256': REFERENCE_INDEX})
    files = json.loads(index_raw)['files']
    target = report['oracle_configuration']['target']
    reference_raw, observation = retained_payload(directory, target + '.json', files)
    fixture_raw, fixture_index = retained_payload(directory, 'fixture-index.json', files)
    reference = json.loads(reference_raw)
    if (reference['target'] != target or reference['flags'] != report['flags'] or
            reference['executable_before']['sha256'] != report['oracle']['sha256'] or
            not reference['all_supervised_reaped'] or not reference['inputs_unchanged']):
        raise ValueError('Reference provider differs from the currently verified fixed Node')
    report['reference'] = {'index': index, 'observation': observation, 'fixture_index': fixture_index}
    fixture_entries = json.loads(fixture_raw)
    by_id = {(item['case'], item['format']): item for item in fixture_entries}
    observation_ids = {(item['case'], item['format']) for item in reference['cases']}
    if len(fixture_entries) != 32 or len(reference['cases']) != 32 or len(by_id) != 32 or by_id.keys() != observation_ids:
        raise ValueError('Expected the same 32 identities in the retained fixture index and host report')
    for case in reference['cases']:
        name = case['case'] + '.' + case['format']
        source = directory / 'fixtures' / name
        original, source_identity = retained_payload(source.parent, name, files)
        fixture = by_id[case['case'], case['format']]
        for key in ('size_bytes', 'sha256'):
            if source_identity[key] != case['fixture'][key] or source_identity[key] != fixture[key]:
                raise ValueError('Reference fixture differs from the retained raw observation: ' + name)
        if any(original.count(fragment) != 1 for fragment in (REFERENCE_FS, REFERENCE_LOG, REFERENCE_HEADER)):
            raise ValueError('Cannot apply the exact event-file transport to ' + name)
        shared = (original.replace(REFERENCE_FS, FILE_IMPORTS[case['format']])
                  .replace(REFERENCE_LOG, EVENT_FILE_LOG).replace(REFERENCE_HEADER, b''))
        if not case['trace'] or case['trace'][0]['event'] != 'start':
            raise ValueError('Missing reference start observation: ' + name)
        expected_code = case['observation']['exit_code']
        expected_trace = case['trace'][1:]
        marker = None
        if expected_code:
            marker = ('listener-marker' if 'throws' in name else
                      'string-marker' if 'string' in name else 'original-marker')
        yield name, source, source_identity, shared, expected_code, expected_trace, marker


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    package_arguments(parser)
    parser.add_argument('--build-report', type=Path, required=True)
    parser.add_argument('--controlled-probe', action='store_true')
    repository_cases = {**CASES, **{name: (0, trace) for name, trace in TRACE_FILE_CASES.items()}}
    parser.add_argument('--case', action='append', choices=repository_cases)
    parser.add_argument('--reference-dir', type=Path,
                        help='Compare the 32 retained exception fixtures using a shared real event file')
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

    if args.reference_dir:
        if args.case:
            parser.error('--case applies only to repository fixtures')
        try:
            fixtures = list(reference_cases(args.reference_dir.resolve(strict=True), report))
        except (KeyError, TypeError, ValueError, OSError) as error:
            report.update(status='fail', reason=str(error))
            write_json(output / 'report.json', report)
            print(report['reason'])
            return 1
    else:
        fixtures = ((name, ROOT / 'tests/fixtures/node-exceptions' / name, None, None, *repository_cases[name], None)
                    for name in args.case or repository_cases)
    for name, source, bound_source, shared, expected_code, expected_trace, marker in fixtures:
        case = {'id': name, 'source': bound_source or identity(source), 'expected_code': expected_code,
                'expected_trace': expected_trace, 'stderr_marker': marker}
        for provider, command in (('product', product), ('oracle', oracle)):
            directory = output / name / provider
            directory.mkdir(parents=True)
            fixture = directory / name
            if shared is None:
                shutil.copyfile(source, fixture)
            else:
                fixture.write_bytes(shared)
            trace = directory / ('trace.json' if name in TRACE_FILE_CASES else 'events.log')
            tail = []
            if name in TRACE_FILE_CASES:
                tail = ['--', trace] if provider == 'product' else [trace]
            result = run([*command, fixture, *tail], directory, 'command', cwd=directory)
            observed, trace_error = [], None
            if trace.exists():
                try:
                    raw_trace = trace.read_text(encoding='utf-8')
                    observed = (json.loads(raw_trace) if name in TRACE_FILE_CASES else
                                [json.loads(line) for line in raw_trace.splitlines()])
                except (ValueError, UnicodeError) as exc:
                    trace_error = str(exc)
            stderr = Path(result['stderr_log']).read_bytes()
            passed = (trace_error is None and observed == expected_trace and result['exit_code'] == expected_code
                      and result['supervisor_reason'] is None and result.get('supervisor_cleanup', {}).get('complete')
                      and (marker.encode() in stderr if marker else not stderr))
            case[provider] = {'fixture': identity(fixture), 'trace': observed,
                              'trace_file': identity(trace) if trace.exists() else None, 'trace_error': trace_error,
                              'observation': result, 'passed': passed}
        case['status'] = 'pass' if all(case[p]['passed'] for p in ('product', 'oracle')) else 'fail'
        report['cases'].append(case)
        print(name, case['status'])
    report['status'] = 'pass' if all(case['status'] == 'pass' for case in report['cases']) else 'fail'
    write_json(output / 'report.json', report)
    return report['status'] != 'pass'


if __name__ == '__main__':
    raise SystemExit(main())
