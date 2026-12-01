#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Collect and replay public CLI contracts specific to the supplied Qaplet product."""
from dataclasses import dataclass
from pathlib import Path

from m3_checkpoint_c import host_logs, selected_file, verify_host
from node_buffer_acceptance import node_environment
from node_oracle import observe
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'product-cli'
TIMEOUT = 30
OUTPUT_LIMIT = 1 << 20
CLI = 'sdk/artifacts/qaplet.com'


@dataclass(frozen=True)
class CliCase:
    source: str
    companions: tuple[str, ...] = ()
    arguments: tuple[str, ...] = ()
    files: tuple[tuple[str, bytes | None], ...] = ()

    def options(self):
        return {'stdio': 'regular-files', 'inputs': list(self.companions),
                'arguments': list(self.arguments), 'files': [name for name, _ in self.files]}


CASES = {
    '05-shape': CliCase('tests/fixtures/modules/node-events-shape.mjs'),
    '17-timer-shape': CliCase('tests/fixtures/node-timers/shape.mjs', ('missing-promise-interval.mjs',)),
    '18-performance-missing.mjs': CliCase('tests/fixtures/node-execution/performance-missing.mjs',
                                          ('performance-missing-export.mjs',)),
    '21-unsupported-exception-modes': CliCase('tests/fixtures/node-exceptions/unsupported.cjs'),
    '23-readable-default-limits': CliCase('tests/fixtures/node-readable/default-limits.mjs',
                                          arguments=('--', 'budget.trace'),
                                          files=(('budget.trace', b'23 default Readable budgets pass\n'),)),
    '29-file-stream-unsupported': CliCase('tests/fixtures/node-oracle/fs-stream-unsupported.mjs',
                                         files=(('must-not-open.txt', None),)),
}


def selected_cases(target):
    from m3_native_matrix import catalog, require

    inventory = catalog()['cases']
    for case_id, case in CASES.items():
        entry = inventory[case_id]
        require(entry['source'] == case.source and entry['route'] is None,
                'Product case differs from the declared capability: ' + case_id)
    return {case_id: case for case_id, case in CASES.items() if target in inventory[case_id]['applicable']}


def verify_result(originals, observed, expected_files):
    from m3_native_matrix import require, verify_differential_execution

    command = observed['command']
    verify_differential_execution(command)
    require(type(command['timeout_seconds']) is int and command['timeout_seconds'] == TIMEOUT,
            'Product CLI command used a different timeout')
    require(command['exit_code'] == 0 and all(not Path(command[f'{stream}_log']).read_bytes()
                                              for stream in ('stdout', 'stderr')),
            'Product CLI requires a silent successful exit')
    for name, expected in expected_files.items():
        actual = observed['files'][name]
        if expected is None:
            reason = 'Unexpected product side-effect file: ' + name
            require(actual == {'exists': False}, reason)
            path = originals.path(command['cwd']) / name
            try:
                path.lstat()
            except FileNotFoundError:
                pass
            else:
                raise ValueError(reason)
        else:
            require(actual.get('exists') is not False and originals.file(actual).read_bytes() == expected,
                    'Product side-effect file differs: ' + name)


def run(output, supply, loader, report, lineage, originals):
    executable = identity(supply / CLI)
    report.update(cli=executable, evidence_directory=str(output), host_logs=host_logs(report['commands']), cases={})
    host = report['host']
    if host['os'] == 'Darwin' or (report['target'] == 'linux-arm64' and host['page_size'] == 65536):
        report['loader_manifest'] = identity(supply / 'loaders/helpers.json')
    parent = output / 'cases'
    parent.mkdir()
    argv = [*loader, executable['path'], 'run', '--compat=node', '{fixture}']
    environment = node_environment()
    for case_id, case in selected_cases(report['target']).items():
        fixture = ROOT / case.source
        try:
            observed = observe(argv, fixture, case.options(), parent / case_id, TIMEOUT, environment, OUTPUT_LIMIT)
            report['cases'][case_id] = {'source': identity(fixture), 'observation': observed}
        except (OSError, ValueError) as error:
            report['cases'][case_id] = {'reason': str(error)}
    results = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(status='pass' if all(row['status'] == 'pass' for row in results['ordinary'].values()) else 'fail',
                  replay=results)


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import (distinct_file_ids, load_supply, raw_side, recorded_path, require, same,
                                  same_actual_leaf, validate_loader)

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native product-only CLI receipt')
    require(all(lane[key] == handoff[key] for key in ('source', 'recipe', 'sdk')) and
            same(lane['lineage'], handoff_ref), 'Product CLI source, recipe, SDK or lineage differs')
    directory = recorded_path(lane['evidence_directory'])
    verify_host(originals, lane, directory, recorded_path(lane['workspace']), target)
    supply = recorded_path(lane['lineage']['path']).parent
    selected_cli = selected_file(originals, lane['cli'], supply / CLI)
    load_supply(originals.file(handoff_ref), selected_cli)
    loader = lane['loader']
    if target == 'win-x64':
        require(loader == {'status': 'not_applicable', 'route': 'Windows PE CreateProcess'},
                'Windows product CLI requires direct PE execution')
        loader = None
    validate_loader(originals, target, lane['host'], handoff, loader, lane.get('loader_manifest'))
    argv = ([loader['path']] if loader else []) + [lane['cli']['path'], 'run', '--compat=node']
    producer = originals.read(handoff['supplier'])
    check_ci_commit(producer, lane)
    if lane['ci'] is not None:
        require(producer['ci'] is not None and producer['ci']['run_id'] == lane['ci']['run_id'],
                'Product CLI used a different workflow supply')
    frozen = {entry['path']: entry for entry in producer['sdk_recipe']['files']}
    declaration = Path(__file__).resolve()
    require(same(frozen[declaration.relative_to(ROOT).as_posix()], identity(declaration)),
            'Product CLI catalog differs from the supplied SDK recipe')
    rows = lane['cases']
    selected = selected_cases(target)
    require(isinstance(rows, dict) and rows.keys() <= selected.keys(), 'Unexpected product CLI case inventory')
    outcomes, used = {}, set()
    for case_id, case in selected.items():
        outcome = outcomes[case_id] = {'status': 'not_run'}
        if case_id not in rows:
            continue
        try:
            row = rows[case_id]
            require('observation' in row, row.get('reason', 'Missing product command'))
            fixture = ROOT / case.source
            for required in (fixture, *(fixture.parent / name for name in case.companions)):
                reference = frozen.get(required.relative_to(ROOT).as_posix())
                require(reference and same(reference, identity(required)), 'Product fixture differs from the supplied SDK recipe')
            source = row['source']
            require(same_actual_leaf(originals.file(source), fixture), 'Product case references a different fixture')
            checked = raw_side(originals, row['observation'], case.options(), identity(fixture), source, argv, [],
                               target, directory / 'cases' / case_id)
            require(all('sha256' in value['after'] and same(value['source'], value['after'])
                        for value in checked['inputs'].values()), 'Product companion changed during execution')
            verify_result(originals, checked, dict(case.files))
            command = checked['command']
            captures = (checked['fixture'], command['stdin'], *command['logs'].values(), *checked['files'].values(),
                        *(entry['after'] for entry in checked['inputs'].values()))
            physical = distinct_file_ids(originals.file(item) for item in captures if item.get('exists') is not False)
            require(used.isdisjoint(physical), 'Product cases share a physical capture')
            used.update(physical)
            outcome.update(status='pass', raw=checked['command']['logs'], files=checked['files'])
        except (KeyError, OSError, TypeError, ValueError) as error:
            outcome.update(status='invalid', reason=str(error))
    return {'ordinary': outcomes}
