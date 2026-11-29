#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay sealed Writable observations through the public product boundary."""
import argparse
import json
import os
from pathlib import Path
import re
import stat

from input_lock import InputLock, LOCK as UNIFIED_LOCK
from node_buffer_acceptance import NODE_ENVIRONMENT_VARIABLES, node_environment
from node_oracle import LOCK, configured_oracle, load
from node_package_acceptance import run
from sdk import BuildError, CLI_CASES, check_package
from sdk_node_writable import C_STDOUT
from workflow_support import identity, write_json

ROOT = Path(__file__).resolve().parents[1]
TRACE_LIMIT = 1024 * 1024
C_FIXTURES = ('budget.mjs', 'stop.mjs')
DEFAULT_FIXTURE_SOURCE = 'tests/fixtures/node-oracle/writable-default-hard-limits.mjs'
DEFAULT_FIXTURE_MEMBER = 'sdk/node-writable/default-hard-limits.mjs'
LIFECYCLE_FIXTURE_SOURCE = 'tests/fixtures/node-writable/lifecycle.cjs'
LIFECYCLE_FIXTURE_MEMBER = 'sdk/node-writable/lifecycle.cjs'
LIFECYCLE_CASES = {
    'sync-open': ['before end', 'final', 'after end', 'error', 'end callback'],
    'async-open': ['before end', 'final', 'after end', 'before completion', 'end callback', 'error',
                   'after completion'],
    'sync-destroy': ['before end', 'final', 'destroy', 'after end', 'error', 'close', 'end callback'],
    'async-destroy': ['before end', 'final', 'after end', 'before completion', 'end callback', 'destroy',
                      'after completion', 'error', 'close'],
    'abort-final': ['final', 'after end', 'destroy', 'after abort', 'end callback', 'error', 'close',
                    'before completion', 'after completion'],
    'throw-after-close': [['write', 'abc'], ['close', 5], ['before completion', 5], 'active callback',
                          ['after completion', 2]],
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def same(actual, expected):
    return all(actual[key] == expected[key] for key in ('size_bytes', 'sha256'))


def selected_identity(path, expected):
    actual = identity(path)
    require(same(actual, expected), 'Input differs from its sealed identity: ' + str(path))
    return actual


def completed(execution):
    return (execution['exit_code'] == 0 and execution['supervisor_reason'] is None and not execution['timed_out']
            and execution.get('supervisor_cleanup', {}).get('complete') is True
            and execution.get('parent_fstat_regular') == [True, True, True]
            and not execution.get('capture', {}).get('truncated', True))


def run_trace(output, name, command, trace_name):
    trace = output / name / trace_name
    execution = run([*command, trace], output, name)
    # The shared supervisor already bounds and freezes stdout/stderr. The
    # fixture-owned result is separate and may be read only after retirement.
    if not completed(execution) or any(row['size_bytes'] for row in execution['logs'].values()):
        return execution, None, None
    try:
        state = trace.lstat()
        if not stat.S_ISREG(state.st_mode) or state.st_size > TRACE_LIMIT:
            return execution, None, {'size_bytes': state.st_size, 'status': 'refused_result_file'}
        with trace.open('rb') as stream:
            body = stream.read(TRACE_LIMIT + 1)
    except OSError:
        return execution, None, None
    if len(body) > TRACE_LIMIT:
        return execution, None, {'size_bytes': len(body), 'status': 'refused_result_file'}
    return execution, body, identity(trace)


def generate_adapters(generated, fixtures):
    generated.mkdir()
    source = (fixtures / 'writable.cjs').read_bytes()
    prelude = b"'use strict';\nconst {Writable}=require('node:stream');\n"
    require(source.startswith(prelude) and source.count(b'module.exports=async function') == 1,
            'Unexpected shape of sealed Writable case source')
    esm_body = b"import {Writable} from 'node:stream';\n" + source[len(prelude):].replace(
        b'module.exports=async function', b'export default async function', 1)
    require(esm_body[esm_body.index(b'run(group)'):] == source[source.index(b'run(group)'):],
            'An adapter changed the sealed case body')
    (generated / 'writable.cjs').write_bytes(source)
    (generated / 'writable.mjs').write_bytes(esm_body)
    envelope = b'''const write = result => writeFileSync(process.argv[3], JSON.stringify({
  marker: 'QAPLET22_PUBLIC_WRITABLE', platform: process.platform, arch: process.arch,
  ambient: Object.fromEntries(['NODE_OPTIONS', 'NODE_PATH', 'NODE_EXTRA_CA_CERTS', 'NODE_ICU_DATA'].map(
    key => [key, Object.hasOwn(process.env, key)])),
  result
}), 'utf8');
'''
    (generated / 'driver.cjs').write_bytes(
        b"const {writeFileSync}=require('node:fs');const run=require('./writable.cjs');\n" + envelope +
        b"run(process.argv[2]).then(write);\n")
    (generated / 'driver.mjs').write_bytes(
        b"import {writeFileSync} from 'node:fs';import run from './writable.mjs';\n" + envelope +
        b"write(await run(process.argv[2]));\n")
    return [identity(path) for path in sorted(generated.iterdir())]


def replay_lifecycle(output, fixture, oracle, product):
    for scenario, expected in LIFECYCLE_CASES.items():
        record = {'case_id': '22-' + scenario, 'fixture': identity(fixture), 'expected': expected}
        for kind, command in (
            ('oracle', [*oracle, fixture, scenario]),
            ('execution', [*product, fixture, '--', scenario]),
        ):
            execution, body, trace_file = run_trace(output, kind + '-' + scenario, command, 'trace.json')
            try:
                trace = json.loads(body) if body is not None else None
            except (ValueError, UnicodeError):
                trace = None
            record.update({kind: execution, kind + '_trace': trace, kind + '_trace_file': trace_file,
                           kind + '_status': 'match' if trace == expected else 'fail'})
        record['status'] = 'match' if record['oracle_status'] == record['execution_status'] == 'match' else 'fail'
        yield record


def matches_reference(body, reference):
    if body is None:
        return False, None
    try:
        trace = json.loads(body)
        expected_ambient = dict.fromkeys(NODE_ENVIRONMENT_VARIABLES, False)
        matches = (trace['marker'] == 'QAPLET22_PUBLIC_WRITABLE' and trace['ambient'] == expected_ambient
                   and trace['platform'] == reference['platform'] and trace['arch'] == reference['arch']
                   and trace['result'] == reference['result'])
        return matches, trace
    except (TypeError, ValueError, KeyError):
        return False, None


def c_supply(c_path, producer_path, build, members):
    report = load(c_path)
    require(report.get('report_kind') == 'qaplet-sdk' and report.get('scope') == 'node-writable-consume'
            and report['status'] == 'pass' and not report['controlled_probe']
            and report['host']['os'] == 'Linux' and report['host']['execution_arch'] == 'x86_64',
            'An ordinary Ubuntu Writable SDK consumer receipt is required')
    require(same(identity(producer_path), report['producer_report']) and
            all(report[key] == build[key] for key in ('sdk_recipe', 'sdk', 'package')),
            'C consumer used a different SDK producer, package, or recipe')

    external = report['external_consumer']
    require(not external['private_headers'] and same(external['package'], build['package'])
            and external['include_directories'] == [external['directory'] + '/sdk/include'],
            'C consumer did not use only the supplied SDK header path')
    retained = {row['package_member']['file']: row for row in external['retained_inputs']}
    require(len(retained) == len(external['retained_inputs']) and
            set(retained) == {name for name in members if name.startswith('sdk/')},
            'C consumer retained inputs do not cover the sealed SDK package')
    report_id = report['report_id']
    require(re.fullmatch(r'[0-9a-f-]{36}', report_id), 'Invalid C evidence directory identity')
    snapshot = c_path.resolve().parent / 'evidence' / report_id / 'external-inputs'
    inputs = {}
    for name in ('sdk/include/qaplet.h', 'sdk/lib/libqaplet.a', 'sdk/lib/.aarch64/libqaplet.a',
                 'sdk/host-node-writable.c', *('sdk/node-writable/' + name for name in C_FIXTURES)):
        row = retained[name]
        require(row['package_member'] == members[name] and same(row['original'], row['package_member'])
                and same(row['retained'], row['package_member']),
                'C retained compile input differs from the sealed package: ' + name)
        inputs[name] = selected_identity(snapshot / name, members[name])
    require(same(external['archive'], inputs['sdk/lib/libqaplet.a'])
            and same(external['source'], inputs['sdk/host-node-writable.c']),
            'C compile receipt references different source or archive bytes')

    artifact, = (row for row in report['artifacts'] if row['name'] == 'qaplet-node-writable')
    case, = (row for row in report['cases'] if row['case_id'] == '22-writable-budget')
    require(artifact['audit']['status'] == 'pass' and case['status'] == 'pass'
            and case['native_cleanup_complete'] and same(artifact, case['artifact'])
            and len(case['commands']) == 1 and completed(case['commands'][0]),
            'C consumer lacks an audited APE or a retired, passing bounded execution')
    command = case['commands'][0]
    original_logs = c_path.resolve().parent / 'evidence' / report_id / '22-writable-budget-capture'
    stdout = selected_identity(original_logs / 'stdout.log', command['logs']['stdout'])
    stderr = selected_identity(original_logs / 'stderr.log', command['logs']['stderr'])
    require(stdout['size_bytes'] <= TRACE_LIMIT and not stderr['size_bytes']
            and Path(stdout['path']).read_bytes().replace(b'\r\n', b'\n') == C_STDOUT,
            'C receipt does not retain the exact lifetime and direct-close outcomes')
    distribution = c_path.resolve().parent / 'artifacts'
    binary = distribution / 'qaplet-node-writable.com'
    selected_identity(binary, artifact)
    fixtures = [distribution / 'node-writable' / name for name in C_FIXTURES]
    for fixture, expected in zip(fixtures, case['fixtures'], strict=True):
        selected_identity(fixture, members['sdk/node-writable/' + fixture.name])
        selected_identity(fixture, expected)
    require(command['argv'][-3:] == [case['artifact']['path'], *(row['path'] for row in case['fixtures'])],
            'C execution argv does not bind the supplied helper and fixtures')
    return binary, fixtures, inputs


def replay(args, report):
    output = args.output.resolve()
    windows = os.name == 'nt'
    producer = args.build_report.resolve()
    build = load(producer)
    require(build.get('report_kind') == 'qaplet-sdk' and build['status'] == 'pass' and build['scope'] == 'build'
            and not build['controlled_probe'] and build['sdk_recipe']['git_commit'] == args.source
            and not build['sdk_recipe']['working_tree_dirty'], 'An exact ordinary Ubuntu SDK report is required')
    distribution = producer.parent / 'artifacts'
    check_package(build, distribution)
    members = {row['file']: row for row in build['package']['members']}
    recipe = {row['path']: row for row in build['sdk_recipe']['files']}
    ape = distribution / 'qaplet.com'
    selected_identity(ape, next(row for row in build['artifacts'] if row['name'] == 'qaplet'))
    package = distribution / 'qaplet-sdk.zip'
    matrix_path = distribution / 'sdk/compat/matrix.json'
    type_path = distribution / 'sdk/types/node-stream.d.ts'
    fixtures = distribution / 'sdk/node-writable'
    default_fixture = distribution / DEFAULT_FIXTURE_MEMBER
    canonical_default = producer.parent / 'source' / DEFAULT_FIXTURE_SOURCE
    default_source = selected_identity(canonical_default, recipe[DEFAULT_FIXTURE_SOURCE])
    selected_identity(default_fixture, default_source)
    selected_identity(default_fixture, members[DEFAULT_FIXTURE_MEMBER])
    lifecycle_fixture = distribution / LIFECYCLE_FIXTURE_MEMBER
    lifecycle_source = selected_identity(producer.parent / 'source' / LIFECYCLE_FIXTURE_SOURCE,
                                         recipe[LIFECYCLE_FIXTURE_SOURCE])
    selected_identity(lifecycle_fixture, lifecycle_source)
    selected_identity(lifecycle_fixture, members[LIFECYCLE_FIXTURE_MEMBER])
    consumer = selected_identity(Path(__file__), recipe['scripts/node_writable_acceptance.py'])
    sdk_catalog = selected_identity(ROOT / 'scripts/sdk.py', recipe['scripts/sdk.py'])
    require(bool(args.loader) != windows, 'Linux requires its locked native loader; Windows uses PE')
    loader = [args.loader.resolve()] if args.loader else []
    if loader:
        frozen_inputs = InputLock(producer.parent / 'source' / UNIFIED_LOCK.relative_to(ROOT))
        require(frozen_inputs.identity() == build['input_lock'], 'Producer selected different unified inputs')
        selected_identity(loader[0], next(row for row in frozen_inputs.component('cosmocc')['files']
                                          if row['path'] == 'bin/ape-x86_64.elf'))

    target = report['target']
    sealed_path = args.reference / f'final-{target}.json'
    fixtures_path = args.reference / 'fixture-index.json'
    audit_path = args.reference.parent / '22-root-verification.json'
    audit = load(audit_path)
    require(audit['status'] == 'pass', 'Original Node identity audit did not pass')
    for path in (sealed_path, fixtures_path):
        original = next(row for row in audit['checked_files']
                        if row['path'].replace('\\', '/').endswith('/22-writable-exploration/' + path.name))
        selected_identity(path, original)
    sealed = load(sealed_path)
    fixture_index = load(fixtures_path)
    require(sealed['all_cases_pass'] and sealed['all_supervised_reaped'] and sealed['inputs_unchanged']
            and not sealed['product_run'] and sealed['target'] == target, 'Original Node observation is incomplete')
    cases = sealed['cases']
    require([(row['group'], row['format']) for row in cases] ==
            [(group, extension) for group in fixture_index['groups'] for extension in ('cjs', 'mjs')]
            and all(row['id'] == row['group'] + '-' + row['format'] and re.fullmatch('[a-z0-9-]+', row['id'])
                    for row in cases), 'Unexpected set of fixed Writable cases')
    for row in fixture_index['files']:
        name = row['path'].replace('\\', '/').rsplit('/', 1)[1]
        selected_identity(fixtures / name, row)

    lock_path = producer.parent / 'source' / LOCK.relative_to(ROOT)
    selected_identity(lock_path, identity(LOCK))
    lock = load(LOCK)
    require(lock['flags'] == sealed['flags'], 'Oracle flags differ from the fixed observation')
    oracle_evidence = report['oracle_configuration'] = {}
    node_path = Path(sealed['executable_before']['path'])
    node = configured_oracle(node_path.parents[2], target, lock, output / 'oracle-profile',
                             node_environment(), oracle_evidence, executable_override=node_path)
    require(completed(oracle_evidence['probe']) and
            same(oracle_evidence['executable'], sealed['executable_before']) and
            same(oracle_evidence['archive'], sealed['archive_before']), 'Oracle profile or input identity differs')
    report.update(producer=identity(producer), sdk_recipe=build['sdk_recipe']['sha256'], sdk=build['sdk']['sha256'],
                  package=identity(package), ape=identity(ape), consumer=consumer, sdk_catalog=sdk_catalog,
                  loader=identity(loader[0]) if loader else 'Windows PE CreateProcess',
                  shipped_matrix=identity(matrix_path), shipped_types=identity(type_path),
                  reference_audit=identity(audit_path), reference=identity(sealed_path),
                  oracle_flags=lock['flags'], npm_inputs=[])

    # Keep the original case body, use a logical file for the trace, and load
    # each root directly in its actual module format.
    generated = output / 'fixtures'
    report['adapter_inputs'] = generate_adapters(generated, fixtures)
    product = [*loader, ape, 'run', '--compat=node']
    for case in cases:
        driver = generated / ('driver.' + case['format'])
        cid = case['id']
        expected = case['trace']
        record = {'case_id': cid, 'fixture': identity(driver), 'expected': expected['result']}
        for kind, case_name, command in (
            ('adapter_oracle', 'oracle-' + cid, [node, *lock['flags'], driver, case['group']]),
            ('execution', cid, [*product, driver, '--', case['group']]),
        ):
            execution, body, trace_identity = run_trace(output, case_name, command, 'trace.json')
            match, trace = matches_reference(body, expected)
            record.update({kind: execution, kind + '_trace': trace, kind + '_trace_file': trace_identity,
                           kind + '_status': 'match' if match else 'fail'})
        record['status'] = 'match' if record['adapter_oracle_status'] == record['execution_status'] == 'match' else 'fail'
        report['cases'].append(record)
        print(cid, record['adapter_oracle_status'], record['execution_status'], flush=True)

    report['cases'].extend(replay_lifecycle(output, lifecycle_fixture, [node, *lock['flags']], product))

    identity_fixture = generated / 'identity.mjs'
    identity_source = (fixtures / 'identity.mjs').read_bytes()
    identity_fixture.write_bytes(identity_source.replace(b'writeSync', b'writeFileSync').replace(
        b'writeFileSync(1,', b'writeFileSync(process.argv[2],'))
    execution, body, trace = run_trace(output, 'identity', [*product, identity_fixture, '--'], 'trace.txt')
    report['cases'].append({'case_id': '22-stream-identity', 'status': 'pass' if body == b'22-stream-identity\n' else 'fail',
                            'fixture': identity(identity_fixture), 'execution': execution, 'trace': trace})
    execution = run([*loader, ape, 'capabilities', '--json'], output, 'capabilities')
    passed = False
    if completed(execution) and not execution['logs']['stderr']['size_bytes']:
        matrix = load(execution['stdout_log'])
        expected = {**load(matrix_path), 'matrix_sha256': identity(matrix_path)['sha256']}
        module = next(item for item in matrix['builtins'] if item['id'] == 'node:stream')
        promises = next(item for item in matrix['builtins'] if item['id'] == 'node:stream/promises')
        exports = {entry['path'] for entry in matrix['entries']
                   if entry['module'] == 'node:stream' and entry['dimension'] == 'export'}
        promise_exports = {entry['path'] for entry in matrix['entries']
                           if entry['module'] == 'node:stream/promises' and entry['dimension'] == 'export'}
        passed = (matrix == expected and module['registered'] and module['bare'] and module['provider'] == 'stream'
                  and {'default', 'Stream', 'Writable', 'pipeline', 'finished', 'promises'} <= exports
                  and promises['registered'] and promises['bare'] and promises['provider'] == 'stream'
                  and {'default', 'pipeline', 'finished'} <= promise_exports
                  and not any(item['registered'] for item in matrix['builtins']
                              if item['id'] in ('node:stream/consumers', 'node:stream/web')))
    report['cases'].append({'case_id': '22-static-capability-shape', 'status': 'pass' if passed else 'fail',
                            'execution': execution})

    execution, body, trace = run_trace(output, 'default-hard-limits', [*product, default_fixture, '--'], 'trace.txt')
    report['cases'].append({'case_id': '22-writable-default-limits',
                            'status': 'pass' if body == b'22 default Writable budgets pass\n' else 'fail',
                            'execution': execution, 'fixture': identity(default_fixture),
                            'known_source': default_source, 'trace': trace})
    for case, argv, code, stdout, stderr in CLI_CASES:
        if case not in ('eval-string-nul', 'run-argv'):
            continue
        args_for_case = [arg.replace('{modules}', str(distribution / 'sdk/modules')) for arg in argv]
        execution = run([*loader, ape, *args_for_case], output, 'legacy-' + case)
        passed = (completed(execution) and execution['exit_code'] == code and not stderr
                  and not execution['logs']['stderr']['size_bytes']
                  and Path(execution['stdout_log']).read_bytes() == stdout.encode('utf-8'))
        report['cases'].append({'case_id': '22-legacy-' + case, 'status': 'pass' if passed else 'fail',
                                'execution': execution, 'expected_stdout_hex': stdout.encode('utf-8').hex()})

    report['c_validation'] = 'not_run'
    if args.c_report:
        binary, c_fixtures, c_inputs = c_supply(args.c_report, producer, build, members)
        execution = run([*loader, binary, *c_fixtures], output, 'budget-c')
        passed = (completed(execution) and not execution['logs']['stderr']['size_bytes']
                  and Path(execution['stdout_log']).read_bytes().replace(b'\r\n', b'\n') == C_STDOUT)
        report['c_validation'] = 'pass' if passed else 'fail'
        report['cases'].append({'case_id': '22-writable-budget', 'status': report['c_validation'],
                                'execution': execution, 'helper': identity(binary),
                                'inputs': list(map(identity, c_fixtures)), 'compile_inputs': c_inputs,
                                'c_report': identity(args.c_report), 'actual_cleanup_complete': passed})
    for path, expected in ((ape, report['ape']), (package, report['package']),
                           (node, sealed['executable_before']), (Path(sealed['archive_before']['path']), sealed['archive_before'])):
        selected_identity(path, expected)
    return all(case['status'] in ('match', 'pass') for case in report['cases'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-report', type=Path, required=True)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source', required=True)
    parser.add_argument('--loader', type=Path)
    parser.add_argument('--c-report', type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {'report_kind': '22-writable-exact-consumer', 'target': 'win-x64' if os.name == 'nt' else 'linux-x64',
              'source': args.source, 'cases': []}
    try:
        report['status'] = 'pass' if replay(args, report) else 'fail'
    except (BuildError, ValueError, KeyError, OSError, StopIteration) as error:
        report.update(status='fail', error=str(error))
    path = output / 'report.json'
    write_json(path, report)
    print(json.dumps({'status': report['status'], 'report': str(path), 'cases': len(report['cases'])}))
    return int(report['status'] != 'pass')


if __name__ == '__main__':
    raise SystemExit(main())
