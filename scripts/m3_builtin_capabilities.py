# SPDX-License-Identifier: MIT
"""Native evidence for the sealed SDK's builtin capability contracts."""
from functools import partial
from pathlib import Path, PurePosixPath

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, TIMEOUT, PackageBuild, host_logs,
                             native_launcher, record_path, require, selected_file, verify_receipt_lineage)
from m3_format_c import compile_consumer
from m3_sync_files import owned_directory, preflight_capture, preflight_file
from node_buffer_acceptance import node_environment
from node_oracle import observe, supervised
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'builtin-capabilities'
SUITE = 'tests/fixtures/node-oracle/capabilities-suite.json'
MISSING = '04-builtin-missing-export'
MISSING_FILE = 'node-builtin-missing.mjs'
MISSING_FIXTURE = 'tests/fixtures/modules/' + MISSING_FILE
MISSING_OBSERVER = '04-missing-observer'
MISSING_OBSERVER_FILE = 'node-builtin-missing-observer.mjs'
HOST = 'qaplet-capabilities-host'
PACKAGE = '04-package-c'
REJECTION = '04-rejection'
FIXTURES = 'sdk/modules'
DISCOVERY_FILE = 'node-builtin-discovery.mjs'
REJECTION_FILE = 'node-builtin-rejection.mjs'
CLI = 'sdk/artifacts/qaplet.com'
ANCHOR = 'cwd.anchor'
LIMIT = 1 << 20
CASE_FIXTURES = {PACKAGE: DISCOVERY_FILE, MISSING_OBSERVER: MISSING_OBSERVER_FILE, REJECTION: REJECTION_FILE}
FALLBACK_ENTRY = 'entry.mjs'
FALLBACK_OBSERVER = (
    b"await import('./node-builtin-rejection.mjs');\n"
    b"if (globalThis.__qaplet_npm_fallback) throw new Error('npm substituted for known unprovided builtin');\n"
)
FALLBACK_PACKAGE = {
    'node_modules/crypto/package.json': b'{"type":"module","exports":"./index.mjs"}',
    'node_modules/crypto/index.mjs': b'globalThis.__qaplet_npm_fallback = true;',
}
CONTRACTS = {'04-budget': (PACKAGE,), '04-sdk-copy': (PACKAGE,)}
SCORED = {**CONTRACTS, REJECTION: (REJECTION,)}
MARKER = b'M3 copied static/instance capabilities and truthful Node module discovery: pass\n'
SPEC = PackageBuild(SCOPE, FIXTURES, (DISCOVERY_FILE, 'node-builtin-heap-limit.mjs',
                                    'node-builtin-host-query.mjs', MISSING_FILE, MISSING_OBSERVER_FILE, REJECTION_FILE),
                    {HOST: ('host-m3-capabilities.c', 'sdk_m3_capabilities.c', ())},
                    'capability_consumers', {HOST: ('-DSDK_STANDALONE',)})
OPTIONS = {'stdio': 'regular-files'}


def build(args, producer, handoff_ref, handoff):
    compiler = partial(compile_consumer, spec=SPEC)
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, compiler)


def verify_build(originals, build_ref, handoff_ref, handoff):
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    return public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC,
                                 driver='scripts/sdk_capabilities.py')


def completed_capture(originals, command, target, cwd, local, *, exact):
    from m3_native_matrix import preflight_complete_capture

    timeout = command['timeout_seconds']
    require(type(timeout) in (int, float) and 0 < timeout <= TIMEOUT and
            (not exact or timeout == TIMEOUT and command['max_output_bytes'] == LIMIT),
            'Builtin command timeout or budget differs')
    require(command['timed_out'] is False and command['supervisor_reason'] is None and
            command['product_cleanup_claimed'] is False, 'Builtin command did not exit under its owned supervisor')
    refs, physical = preflight_capture(originals, command, target, cwd, local, LIMIT)
    # Missing exports return exit 1 normally and still require complete stream counters.
    preflight_complete_capture(command)
    capture = command['capture']
    mechanism = 'polling kill threshold; no OS disk quota' if exact else 'bounded pipe reader'
    require(type(capture['copy_block_bytes']) is int and capture['copy_block_bytes'] == 65536 and
            capture['temporary_write_limit'] == mechanism, 'Builtin capture mechanism or block size differs')
    return refs, physical


def preflight_inputs(originals, refs, sizes, cwd, local, physical):
    require(refs.keys() == sizes.keys(), 'Builtin CLI input inventory differs')
    names = {PurePosixPath(name) for name in refs}
    directories = {parent for name in names for parent in name.parents}
    for parent in sorted(directories, key=lambda item: (len(item.parts), item.as_posix())):
        directory = owned_directory(originals, cwd / parent, local / parent) if parent.parts else local
        expected = {item.name for item in names | directories if item != parent and item.parent == parent}
        require({leaf.name for leaf in directory.iterdir()} == expected,
                f'Builtin CLI input directory differs: {cwd / parent}')
    for name, ref in refs.items():
        size = sizes[name]
        file_id = preflight_file(originals, ref, cwd / name, local / name, size, exact=size)
        require(file_id not in physical, 'Builtin CLI input aliases a capture or another input')
        physical.add(file_id)


def observed_fixture(originals, observation, cwd, local, name, size, physical, companions=None):
    companions = companions or {}
    inputs = observation['inputs']
    require(observation['fixture'] == observation['fixture_after'] and observation['files'] == {}
            and inputs.keys() == companions.keys()
            and all(item['before'] == item['after'] for item in inputs.values()),
            'Builtin CLI fixture, companion or effects differ')
    preflight_inputs(originals, {name: observation['fixture'], **{key: item['after'] for key, item in inputs.items()}},
                     {name: size, **companions}, cwd, local, physical)


def preflight_missing(originals, row, case, target, raw, checkout, frozen):
    from m3_native_matrix import owned_directory as owned_tree, same

    fixture, original = ROOT / MISSING_FIXTURE, row['fixture']
    require(case['fixture'] == '../modules/' + fixture.name and
            all(row[key] == case[key] for key in ('api', 'option', 'contract')) and
            same(original, frozen), 'Missing export fixture or contract differs')
    expected = checkout / MISSING_FIXTURE
    parent = owned_tree(originals, checkout, originals.path(str(checkout)), expected.parent)
    preflight_file(originals, original, expected, parent / expected.name,
                   frozen['size_bytes'], exact=frozen['size_bytes'])
    local_raw = owned_directory(originals, raw, originals.path(str(raw.parent)) / raw.name)
    directory = raw / MISSING
    local = owned_directory(originals, directory, local_raw / MISSING)
    for role in ('oracle', 'product'):
        side = row[role]
        require(side['status'] == 'executed', f'Missing executed {role} export rejection')
        cwd = directory / role
        local_cwd = owned_directory(originals, cwd, local / role)
        _, physical = completed_capture(originals, side['command'], target, cwd, local_cwd, exact=False)
        observed_fixture(originals, side, cwd, local_cwd, fixture.name, frozen['size_bytes'], physical)
    require(same(identity(fixture), frozen), 'Reviewed missing export fixture differs from the sealed SDK')


def verify_missing_diagnostics(left, right):
    expected = (
        b"SyntaxError: The requested module 'node:module' does not provide an export named '__qaplet_missing_sentinel'",
        b"qaplet: code=7 Could not find export '__qaplet_missing_sentinel' in module 'node:module'",
    )
    for side, diagnostic in zip((left, right), expected, strict=True):
        data = Path(side['command']['stderr_log']).read_bytes()
        require(diagnostic in data.splitlines() and b'missing export must fail before evaluation' not in data,
                'Missing export did not produce the declared Node SyntaxError and Qaplet evaluation diagnostic')


def fallback_inputs(target, sealed_rejection):
    # Match sdk_capabilities.py's local crypto package, including its native line ending.
    newline = b'\r\n' if target == 'win-x64' else b'\n'
    return {FALLBACK_ENTRY: FALLBACK_OBSERVER, REJECTION_FILE: sealed_rejection.read_bytes(),
            **{name: data + newline for name, data in FALLBACK_PACKAGE.items()}}


def fallback_source(directory):
    return directory.with_name(directory.name + '-inputs')


def observe_rejection(argv, fixture, cwd, target):
    source = fallback_source(cwd)
    source.mkdir()
    inputs = fallback_inputs(target, fixture)
    for name, data in inputs.items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    entry = source / FALLBACK_ENTRY
    options = {**OPTIONS, 'inputs': [REJECTION_FILE, *FALLBACK_PACKAGE]}
    return identity(entry), observe(argv, entry, options, cwd, TIMEOUT, node_environment(), LIMIT)


def verify_rejection_inputs(originals, row, directory, local_directory, fixture, target, physical):
    source = fallback_source(directory)
    local = owned_directory(originals, source, local_directory / source.name)
    entry = row['entry']
    inputs = row['observation']['inputs']
    data = fallback_inputs(target, fixture)
    sources = {FALLBACK_ENTRY: entry, **{name: item['source'] for name, item in inputs.items()}}
    sizes = {name: len(value) for name, value in data.items()}
    preflight_inputs(originals, sources, sizes, source, local, physical)
    require(all(originals.file(sources[name]).read_bytes() == value for name, value in data.items()),
            'Builtin rejection entry or same-name crypto package bytes differ')
    return entry, {name: size for name, size in sizes.items() if name != FALLBACK_ENTRY}


def verify_cli(originals, ref, supply, handoff):
    from m3_native_matrix import same, same_actual_leaf

    expected = supply / CLI
    require(record_path(ref['path']) == expected and same(ref, handoff['primary_artifacts'][0])
            and same_actual_leaf(originals.file(ref), originals.path(str(supply)) / CLI),
            'Builtin case did not use the sealed product CLI')


def run(output, supply, loader, report, lineage, originals):
    build_ref = identity(supply / SPEC.receipt)
    report['host']['measurement'] = HOST_MEASUREMENT
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    host, cli = artifacts[HOST], supply / CLI
    if loader:
        host.chmod(host.stat().st_mode | 0o111)
    work = output / 'cases' / PACKAGE
    work.mkdir(parents=True)
    anchor = work / ANCHOR
    anchor.touch(exist_ok=False)
    fixture = fixtures[f'{FIXTURES}/{DISCOVERY_FILE}']
    command = supervised([*loader, str(host), str(fixture)], work, TIMEOUT, node_environment(),
                         LIMIT, stdio=OPTIONS['stdio'])
    report['cases'][PACKAGE] = dict(artifact=identity(host), fixture=identity(fixture),
                                    anchor=identity(anchor), command=command)
    argv = [*loader, str(cli), 'run', '--compat=node', '{fixture}']
    fixture = fixtures[f'{FIXTURES}/{MISSING_OBSERVER_FILE}']
    options = {**OPTIONS, 'inputs': [MISSING_FILE]}
    observation = observe(argv, fixture, options, output / 'cases' / MISSING_OBSERVER, TIMEOUT, node_environment(), LIMIT)
    report['cases'][MISSING_OBSERVER] = dict(artifact=identity(cli), fixture=identity(fixture), observation=observation)
    fixture = fixtures[f'{FIXTURES}/{REJECTION_FILE}']
    entry, observation = observe_rejection(argv, fixture, output / 'cases' / REJECTION, report['target'])
    report['cases'][REJECTION] = dict(artifact=identity(cli), fixture=identity(fixture), entry=entry, observation=observation)
    results = replay(originals, report, report['lineage'], lineage, report['target'])
    outcomes = [*results['contracts'].values(), *results['observers'].values()]
    report.update(status='pass' if all(row['status'] == 'pass' for row in outcomes) else 'fail', replay=results)


def preflight_oracle_report(originals, index_ref, receipt):
    index = record_path(index_ref['path'])
    require(index.name == 'index.json', 'Select the original builtin Oracle index')
    path = index.parent / 'node-oracle-capabilities-suite.json'
    local = originals.path(str(index.parent)) / path.name
    preflight_file(originals, receipt, path, local, LIMIT)


def read_lane(originals, receipt):
    path = record_path(receipt['path'])
    require(path.name == 'lane.json' and '..' not in path.parts, 'Select the original builtin lane.json')
    local = owned_directory(originals, path.parent, originals.path(str(path.parent.parent)) / path.parent.name)
    preflight_file(originals, receipt, path, local / path.name, LIMIT)
    return originals.read(receipt)


def verify_case(originals, case, row, directory, target, native_build, artifacts, fixtures, launcher, handoff):
    from m3_native_matrix import check_command, check_invocation, raw_side

    local_directory = owned_directory(originals, directory.parent,
                                      originals.path(str(directory.parent.parent)) / directory.parent.name)
    local = owned_directory(originals, directory, local_directory / case)
    fixture_member = f'{FIXTURES}/{CASE_FIXTURES[case]}'
    fixture = row['fixture']
    sealed = selected_file(originals, fixture, native_build / 'inputs' / fixture_member)
    require(sealed == fixtures[fixture_member], 'Builtin case did not use its sealed fixture')
    image = row['artifact']
    if case == PACKAGE:
        command = row['command']
        refs, physical = completed_capture(originals, command, target, directory, local, exact=True)
        file_id = preflight_file(originals, row['anchor'], directory / ANCHOR, local / ANCHOR, 0, exact=0)
        require(file_id not in physical and {leaf.name for leaf in local.iterdir()} == {ANCHOR},
                'Public builtin C working directory aliases a capture or has unexpected effects')
        require(selected_file(originals, image, native_build / ARTIFACTS / f'{HOST}.com') == artifacts[HOST],
                'Builtin C did not run the audited Ubuntu consumer')
        require(command['argv'] == [*launcher, image['path'], fixture['path']], 'Builtin C invocation differs')
        originals.file(row['anchor'])
        check_command(originals, command, passed=True)
        check_invocation(originals, command, OPTIONS, target, str(directory))
    else:
        side = row['observation']
        command = side['command']
        refs, physical = completed_capture(originals, command, target, directory, local, exact=True)
        if case == REJECTION:
            entry, companions = verify_rejection_inputs(originals, row, directory, local_directory, sealed,
                                                        target, physical)
        else:
            entry = fixture
            companions = {MISSING_FILE: fixtures[f'{FIXTURES}/{MISSING_FILE}'].stat().st_size}
        name = record_path(entry['path']).name
        observed_fixture(originals, side, directory, local, name, entry['size_bytes'], physical, companions)
        verify_cli(originals, image, native_build.parent, handoff)
        options = {**OPTIONS, 'inputs': list(companions)}
        expected = {**entry, 'path': str(originals.file(entry))}
        raw_side(originals, side, options, expected, entry, [*launcher, image['path'], 'run', '--compat=node'], [],
                 target, directory)
        refs.update(entry_source=entry, fixture=side['fixture'], inputs=side['inputs'], sealed_fixture=fixture)
    require(type(command['exit_code']) is int and command['exit_code'] == 0, 'Builtin case did not exit successfully')
    require(originals.file(refs['stderr']).read_bytes() == b'' and
            originals.file(refs['stdout']).read_bytes() == (MARKER if case == PACKAGE else b''),
            'Builtin case raw result differs')
    return refs


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native builtin capabilities lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    require(lane['ci'] is None or lane['ci']['run_id'] == producer['ci']['run_id'],
            'Builtin capability lane used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    owned_directory(originals, directory, originals.path(str(directory.parent)) / directory.name)
    rows = lane['cases']
    require(isinstance(rows, dict) and rows.keys() <= CASE_FIXTURES.keys(), 'Unexpected builtin case inventory')
    outcomes = {}
    for case in CASE_FIXTURES:
        result = outcomes[case] = {'status': 'not_run'}
        if case not in rows:
            continue
        try:
            refs = verify_case(originals, case, rows[case], directory / 'cases' / case, target,
                               native_build, artifacts, fixtures, launcher, handoff)
            result.update(status='pass', raw=refs)
        except CASE_REPLAY_ERRORS as error:
            result.update(status='invalid', reason=str(error))
    return {'contracts': {name: {'status': outcomes[cases[0]]['status'],
                                 'cases': {case: outcomes[case] for case in cases}}
                          for name, cases in SCORED.items()},
            'observers': {MISSING_OBSERVER: outcomes[MISSING_OBSERVER]}}


def score_missing(row, contract):
    case_id = '04-missing'
    required = row['cases']
    if case_id not in required['not_run']:
        return
    differential = row.get('oracle', {}).get('builtin_missing', {'status': 'not_run'})
    route = contract['native_route']
    observer, = route['modes']
    product = row.get(route['lane'], {}).get('observers', {}).get(observer, {'status': 'not_run'})
    statuses = {differential['status'], product['status']}
    if 'not_run' in statuses and statuses <= {'pass', 'not_run'}:
        return
    required['not_run'].remove(case_id)
    if statuses == {'pass'}:
        required['pass'].append(case_id)
    else:
        required['nonpassing'][case_id] = {'fixed_node_differential': differential, 'product_observer': product}
