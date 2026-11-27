#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replay the original Writable observations at the public product boundary."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import time

parser = argparse.ArgumentParser()
parser.add_argument('--build-report', type=Path, required=True)
parser.add_argument('--reference', type=Path, required=True)
parser.add_argument('--fixtures', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--source', required=True)
parser.add_argument('--loader', type=Path)
parser.add_argument('--c-report', type=Path)
parser.add_argument('--default-fixture', type=Path)
args = parser.parse_args()
windows = os.name == 'nt'
target = 'win-x64' if windows else 'linux-x64'
key_names = ('NODE_OPTIONS', 'NODE_PATH', 'NODE_EXTRA_CA_CERTS', 'NODE_ICU_DATA')
environment = {key: value for key, value in os.environ.items() if key not in key_names}

def identity(path):
    path = path.resolve()
    return {'path': str(path), 'size_bytes': path.stat().st_size,
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}

def read(path):
    return json.loads(path.read_bytes())

def matches(actual, expected):
    return all(actual[key] == expected[key] for key in ('size_bytes', 'sha256'))

def run_case(name, argv):
    work = output / name
    work.mkdir()
    stdin, stdout, stderr = (work / (stream + '.bin') for stream in ('stdin','stdout','stderr'))
    stdin.write_bytes(b'')
    started = time.time()
    with stdin.open('rb') as source, stdout.open('wb') as out, stderr.open('wb') as err:
        process = subprocess.Popen(list(map(str, argv)), cwd=work, stdin=source, stdout=out, stderr=err,
                                   env=environment, creationflags=subprocess.CREATE_NO_WINDOW if windows else 0)
        timed_out = False
        try:
            code = process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            code = process.wait(timeout=10)
    return {
        'argv': list(map(str, argv)), 'cwd': str(work), 'duration_seconds': time.time() - started,
        'exit_code': code, 'timed_out': timed_out, 'pid': process.pid, 'reaped': process.returncode is not None,
        'regular_stdio': {p.stem: identity(p) for p in (stdin, stdout, stderr)},
        'flags': 'CREATE_NO_WINDOW' if windows else 'supplied native loader',
    }, stdout.read_bytes(), stderr.read_bytes()

output = args.output.resolve()
output.mkdir(parents=True, exist_ok=False)
build = read(args.build_report)
assert build['status'] == 'pass' and build['scope'] == 'build' and not build['controlled_probe']
assert build['sdk_recipe']['git_commit'] == args.source and not build['sdk_recipe']['working_tree_dirty']
directory = args.build_report.resolve().parent / 'artifacts'
ape = directory / 'qaplet.com'
assert matches(identity(ape), next(artifact for artifact in build['artifacts'] if artifact['name'] == 'qaplet'))
package = directory / 'qaplet-sdk.zip'
assert matches(identity(package), build['package'])
members = {row['file']: row for row in build['package']['members']}
matrix_path = directory / 'sdk/compat/matrix.json'
declared_type = directory / 'sdk/types/node-stream.d.ts'
for shipped in (matrix_path, declared_type):
    assert matches(identity(shipped), members[shipped.relative_to(directory).as_posix()])

assert bool(args.loader) != windows
loader = [args.loader.resolve()] if args.loader else []
if loader:
    lock_path = args.build_report.resolve().parent / 'source/toolchains/cosmocc.lock.json'
    assert matches(identity(lock_path), build['toolchain_lock'])
    helper = next(row for row in read(lock_path)['files'] if row['path'] == 'bin/ape-x86_64.elf')
    assert matches(identity(loader[0]),helper)

sealed_path = args.reference / f'final-{target}.json'
sealed = read(sealed_path)
audit_path = args.reference.parent / '22-root-verification.json'
verified = read(audit_path)
assert verified['status'] == 'pass' and matches(identity(sealed_path), next(
    entry for entry in verified['checked_files'] if entry['path'].replace('\\','/').endswith('/'+sealed_path.name)))
assert sealed['all_cases_pass'] and sealed['all_supervised_reaped'] and sealed['inputs_unchanged'] and not sealed['product_run']
fixture_refs = read(args.reference / 'fixture-index.json')
fixtures = args.fixtures.resolve()
for row in fixture_refs['files']:
    assert matches(identity(fixtures / row['path'].replace('\\','/').rsplit('/', 1)[1]), row)

report = {
    'report_kind': '22-writable-exact-consumer', 'target': target, 'host': platform.platform(),
    'machine': platform.machine(), 'source': args.source, 'producer': identity(args.build_report),
    'sdk_recipe': build['sdk_recipe']['sha256'], 'sdk': build['sdk']['sha256'], 'package': identity(package),
    'consumer': identity(Path(__file__)), 'shipped_matrix': identity(matrix_path), 'shipped_types': identity(declared_type),
    'ape': identity(ape), 'loader': identity(loader[0]) if loader else 'Windows PE CreateProcess',
    'reference_audit': identity(audit_path), 'reference': identity(sealed_path),
    'oracle_executable': sealed['executable_before'], 'oracle_archive': sealed['archive_before'],
    'oracle_flags': sealed['flags'], 'npm_inputs': 'No npm modules used', 'cases': [],
    'ambient_node_options_absent': all(key not in environment for key in key_names),
}

# The fixed Node probe intentionally used numeric stdio and static ESM->CJS
# to explore its complete environment. Adapt only transport and module linkage
# to public seams of the product under test. Re-run pinned Node with the same
# adaptation to verify it preserves every original case body observation.
generated = output / 'fixtures'
generated.mkdir()
source = (fixtures / 'writable.cjs').read_bytes()
cjs_prelude = b"'use strict';\nconst {Writable}=require('node:stream');\n"
assert source.startswith(cjs_prelude) and source.count(b'module.exports=async function') == 1
esm_body = b"import {Writable} from 'node:stream';\n" + source[len(cjs_prelude):].replace(
    b'module.exports=async function', b'export default async function', 1)
assert esm_body[esm_body.index(b'run(group)'):] == source[source.index(b'run(group)'):]
(generated/'writable.cjs').write_bytes(source)
(generated/'writable.mjs').write_bytes(esm_body)
envelope = b'''const write = result => writeFileSync(process.argv[3], JSON.stringify({
  marker: 'QAPLET22_PUBLIC_WRITABLE', platform: process.platform, arch: process.arch,
  ambient: Object.fromEntries(['NODE_OPTIONS', 'NODE_PATH', 'NODE_EXTRA_CA_CERTS', 'NODE_ICU_DATA'].map(
    key => [key, Object.hasOwn(process.env, key)])),
  result
}), 'utf8');
'''
(generated/'driver.cjs').write_bytes(
    b"const {writeFileSync}=require('node:fs');const run=require('./writable.cjs');\n" + envelope +
    b"run(process.argv[2]).then(write);\n")
(generated/'driver.mjs').write_bytes(
    b"import {writeFileSync} from 'node:fs';import run from './writable.mjs';\n" + envelope +
    b"write(await run(process.argv[2]));\n")
node = Path(sealed['executable_before']['path'])
assert matches(identity(node), sealed['executable_before'])
assert matches(identity(Path(sealed['archive_before']['path'])), sealed['archive_before'])
report['adaptation'] = {
    'product_and_oracle_share_exact_adapted_inputs': True,
    'reasons': ['Attach the trace to a logical owned file; numeric fd1 mapping depends on M3 30.',
                'Load the identical JS case body via a direct ESM Writable import; ESM->CJS execution depends on M3 14.'],
    'files': list(map(identity, sorted(generated.iterdir()))),
}
for reference in sealed['cases']:
    driver = generated / ('driver.' + reference['format'])
    cid = reference['id']
    record = {'case_id': cid, 'fixture': identity(driver), 'expected': reference['trace']['result']}
    for kind, command in (
        ('adapter_oracle', [node, *sealed['flags'], driver, reference['group']]),
        ('execution', [*loader, ape, 'run', '--compat=node', driver, '--', reference['group']])):
        work = output / (cid if kind == 'execution' else 'oracle-' + cid)
        trace_file = work / 'trace.json'
        execution, stdout, stderr = run_case(work.name, [*command, trace_file])
        record[kind] = execution
        trace, passed = None, False
        if not execution['timed_out'] and execution['exit_code'] == 0 and not stderr and not stdout and trace_file.is_file():
            try:
                trace = read(trace_file)
                passed = (trace['marker'] == 'QAPLET22_PUBLIC_WRITABLE' and not any(trace['ambient'].values()) and
                          trace['platform'] == reference['trace']['platform'] and trace['arch'] == reference['trace']['arch'] and
                          trace['result'] == reference['trace']['result'])
            except (ValueError, KeyError, UnicodeError):
                pass
        record[kind+'_trace'] = trace
        record[kind+'_trace_file'] = identity(trace_file) if trace_file.is_file() else None
        record[kind+'_status'] = 'match' if passed and execution['reaped'] else 'fail'
    record['status'] = 'match' if record['adapter_oracle_status'] == record['execution_status'] == 'match' else 'fail'
    report['cases'].append(record)
    print(cid, record['adapter_oracle_status'], record['execution_status'], flush=True)

identity_fixture = generated / 'identity.mjs'
identity_input = fixtures / 'identity.mjs'
assert matches(identity(identity_input), members['sdk/node-writable/identity.mjs'])
identity_source = identity_input.read_bytes()
identity_fixture.write_bytes(identity_source.replace(b'writeSync', b'writeFileSync').replace(b'writeFileSync(1,', b'writeFileSync(process.argv[2],'))
trace_file = output / 'identity' / 'trace.txt'
execution, stdout, stderr = run_case('identity', [*loader, ape, 'run', '--compat=node', identity_fixture, '--', trace_file])
passed = execution['exit_code'] == 0 and not execution['timed_out'] and not stderr and not stdout and (
    trace_file.is_file() and trace_file.read_bytes() == b'22-stream-identity\n')
report['cases'].append({'case_id': '22-stream-identity', 'status': 'pass' if passed else 'fail',
                        'fixture': identity(identity_fixture), 'execution': execution})
execution, stdout, stderr = run_case('capabilities', [*loader, ape, 'capabilities', '--json'])
passed = False
if execution['exit_code'] == 0 and not execution['timed_out'] and not stderr:
    matrix = json.loads(stdout)
    expected = {**read(matrix_path), 'matrix_sha256': identity(matrix_path)['sha256']}
    module = next(item for item in matrix['builtins'] if item['id']=='node:stream')
    siblings = [item for item in matrix['builtins'] if item['id'].startswith('node:stream/')]
    entries = [item for item in matrix['entries'] if item['module']=='node:stream']
    exports = {item['path'] for item in entries if item['dimension']=='export'}
    passed = matrix == expected and module['registered'] and module['bare'] and module['provider']=='stream' and (
        not any(sibling['registered'] for sibling in siblings)) and exports == {'default','Stream','Writable'}
report['cases'].append({'case_id': '22-static-capability-shape', 'status': 'pass' if passed else 'fail', 'execution': execution})

if args.default_fixture:
    trace = output / 'default-hard-limits' / 'trace.txt'
    execution, stdout, stderr = run_case('default-hard-limits', [*loader, ape, 'run', '--compat=node',
                                                               args.default_fixture.resolve(), '--', trace])
    passed = execution['exit_code'] == 0 and not execution['timed_out'] and not stderr and not stdout and (
        trace.is_file() and trace.read_bytes() == b'22 default Writable budgets pass\n')
    report['cases'].append({'case_id': '22-writable-default-limits', 'status': 'pass' if passed else 'fail',
                            'execution': execution, 'fixture': identity(args.default_fixture),
                            'trace': identity(trace) if trace.is_file() else None})

if args.c_report:
    c_report = read(args.c_report)
    assert c_report['status'] == 'pass' and c_report['scope'] == 'node-writable-consume'
    assert c_report['sdk_recipe']['sha256'] == build['sdk_recipe']['sha256']
    c_expect = next(artifact for artifact in c_report['artifacts'] if artifact['name']=='qaplet-node-writable')
    c_ape = args.c_report.resolve().parent / 'artifacts' / 'qaplet-node-writable.com'
    assert matches(identity(c_ape), c_expect)
    paths = [c_ape.parent / 'node-writable' / name for name in ('budget.mjs', 'stop.mjs')]
    for path in paths:
        member = next(row for row in build['package']['members'] if row['file'] == 'sdk/node-writable/' + path.name)
        assert matches(identity(path), member)
    execution, stdout, stderr = run_case('budget-c', [*loader, c_ape, *paths])
    passed = execution['exit_code'] == 0 and not execution['timed_out'] and not stderr and (
        stdout.rstrip(b'\r\n') == b'Writable budget and retirement: pass')
    report['cases'].append({'case_id': '22-writable-budget', 'status': 'pass' if passed else 'fail',
                            'execution': execution, 'helper': identity(c_ape), 'inputs': list(map(identity, paths)),
                            'c_report': identity(args.c_report), 'actual_cleanup_complete': passed})
assert report['ape'] == identity(ape) and report['package'] == identity(package)
assert matches(identity(node), sealed['executable_before'])
assert matches(identity(Path(sealed['archive_before']['path'])), sealed['archive_before'])
report['status'] = 'pass' if all(c['status'] in ('match','pass') and c['execution']['reaped'] for c in report['cases']) else 'fail'
(output / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'status':report['status'],'target':target,'report':str(output/'report.json'),
                  'cases':len(report['cases'])}))
raise SystemExit(report['status'] != 'pass')
