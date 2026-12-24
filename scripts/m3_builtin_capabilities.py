# SPDX-License-Identifier: MIT
"""Native evidence for the sealed SDK's builtin capability contracts."""
from functools import partial
import json
from pathlib import Path, PurePosixPath
import re
import shutil
from zipfile import ZipFile

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, TIMEOUT, PackageBuild, host_logs,
                             native_launcher, record_path, require, selected_file, verify_receipt_lineage)
from module_format import compile_consumer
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
ATTACHED = '04-real-file-attachment'
DISCOVERY = '04-discovery'
STATIC = '04-cli-static'
RELOCATED = '04-cli-relocated'
REGISTRY = '04-cli-node-builtin-discovery.mjs'
REJECTION = '04-rejection'
FIXTURES = 'sdk/modules'
DISCOVERY_FILE = 'node-builtin-discovery.mjs'
REJECTION_FILE = 'node-builtin-rejection.mjs'
CLI = 'sdk/artifacts/qaplet.com'
MATRIX = 'sdk/compat/matrix.json'
ANCHOR = 'cwd.anchor'
LIMIT = 1 << 20
# The sealed matrix is 549,834 bytes and the compact CLI representation is 404,913 bytes.
STATIC_LIMIT = 1 << 20
QUIET_LIMIT = 64 * 1024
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
CONTRACTS = {'04-budget': (PACKAGE,), '04-sdk-copy': (PACKAGE, ATTACHED)}
DISCOVERY_CASES = (STATIC, RELOCATED, REGISTRY)
QUERY_CASES = (*DISCOVERY_CASES, ATTACHED)
ANCHORED_QUERIES = (STATIC, REGISTRY, ATTACHED)
SCORED = {**CONTRACTS, DISCOVERY: DISCOVERY_CASES, REJECTION: (REJECTION,)}
MARKER = b'M3 copied static/instance capabilities and truthful Node module discovery: pass\n'
ATTACHED_MARKER = b'M3 actual inherited file attachment and Host output survive close: pass'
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


def completed_capture(originals, command, target, cwd, local, *, exact, limit=LIMIT):
    from m3_native_matrix import preflight_complete_capture

    timeout = command['timeout_seconds']
    require(type(timeout) in (int, float) and 0 < timeout <= TIMEOUT and
            (not exact or timeout == TIMEOUT and command['max_output_bytes'] == limit),
            'Builtin command timeout or budget differs')
    require(command['timed_out'] is False and command['supervisor_reason'] is None and
            command['product_cleanup_claimed'] is False, 'Builtin command did not exit under its owned supervisor')
    refs, physical = preflight_capture(originals, command, target, cwd, local, limit)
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


# Match the linker relationship within the diagnostic, independent of stack frames,
# line wrapping and quote style. Bare occurrences of the two names prove nothing.
MODULE_NAME = r"(?<![\w:/])node:module(?![\w:/])"
EXPORT_NAME = r"\b__qaplet_missing_sentinel\b"
SEP = r"""[\s"'\x60“”‘’()\[\],:—–-]{0,16}"""
QUALIFIER = r"(?:(?:the|an?|requested|named|specified|matching)\s+){0,4}"
EXPORT = rf"\bexport\b{SEP}(?:(?:named|called)\s+)?{SEP}{EXPORT_NAME}"
MODULE = rf"\bmodule\b{SEP}{MODULE_NAME}"
SOURCE_MODULE = rf"(?:{MODULE}|{MODULE_NAME})"
MISSING_RELATION = re.compile(
    rf"{MODULE}{SEP}(?:(?:currently|actually|directly|unexpectedly)\s+)?"
    rf"\b(?:(?:does|did)\s+not\s+(?:provide|have|export|define)|lacks|is\s+missing)\b"
    rf"{SEP}{QUALIFIER}{EXPORT}"
    rf"|\b(?:could\s+not|cannot|unable\s+to|failed\s+to)\s+(?:find|resolve|locate)\b"
    rf"{SEP}{QUALIFIER}{EXPORT}{SEP}\b(?:in|from)\b{SEP}{QUALIFIER}{SOURCE_MODULE}"
    rf"|{EXPORT}{SEP}\b(?:is\s+)?(?:missing|absent|unavailable|not\s+(?:found|exported|provided|present))\b"
    rf"{SEP}\b(?:in|from|by)\b{SEP}{QUALIFIER}{SOURCE_MODULE}",
    re.IGNORECASE,
)
CONTRADICTION = re.compile(
    rf"{EXPORT}{SEP}\b(?:exists|is\s+(?:present|provided|exported))\b"
    rf"|\b(?:but|however)\b[^.;!?]{{0,96}}\b(?:exists|is\s+(?:present|provided|exported)|does\s+provide)\b",
    re.IGNORECASE,
)


def verify_missing_diagnostics(left, right):
    headers = (r"^SyntaxError\b\s*[:\-]?\s*", r"^qaplet\s*:\s*code\s*=\s*7\b(?!\.\d)\s*[:\-]?\s*")
    for side, header in zip((left, right), headers, strict=True):
        data = Path(side['command']['stderr_log']).read_bytes().decode('utf-8', errors='replace')
        matches = list(re.finditer(header, data, re.MULTILINE))
        body = data[matches[0].end():] if len(matches) == 1 else ''
        body = re.split(r'(?m)^\s*(?:at\s|Node\.js\b)', body, maxsplit=1)[0]
        statement = ' '.join(body.split())
        require(MISSING_RELATION.search(statement) and not CONTRADICTION.search(statement)
                and 'missing export must fail before evaluation' not in ' '.join(data.split()),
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


def unique_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), 'Duplicate capability JSON members')
    return result


def sealed_matrix(originals, producer, handoff):
    supply = record_path(handoff['supplier']['path']).parent.parent
    archive = selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    recipe, = [row for row in producer['sdk_recipe']['files'] if row['path'] == 'compat/matrix.json']
    member, = [row for row in producer['package']['members'] if row['file'] == MATRIX]
    with ZipFile(archive) as sealed:
        require(sealed.getinfo(MATRIX).file_size <= STATIC_LIMIT, 'Sealed capability matrix exceeds its byte limit')
        raw = sealed.read(MATRIX)
    digest = public_c.blob(raw)
    require(digest == public_c.fingerprint(recipe) == public_c.fingerprint(member),
            'Capability matrix differs from the sealed Ubuntu SDK member and recipe')
    return {**json.loads(raw, object_pairs_hook=unique_object), 'matrix_sha256': digest['sha256']}


def query_argv(case, launcher, image, fixture, matrix):
    argv = [*launcher, image]
    if case == ATTACHED:
        return [*argv, '--attached']
    if case == REGISTRY:
        names = [item['id'][5:] if item['bare'] else item['id'] for item in matrix['builtins'] if item['registered']]
        return [*argv, 'run', '--compat=node', fixture, '--', json.dumps(names, separators=(',', ':'))]
    return [*argv, 'capabilities', '--json']


def query_limit(case):
    return STATIC_LIMIT if case in (STATIC, RELOCATED) else QUIET_LIMIT


def collect_queries(rows, output, launcher, cli, host, fixture, matrix):
    for case in QUERY_CASES:
        directory = output / 'cases' / case
        directory.mkdir()
        image = host if case == ATTACHED else cli
        row = rows[case] = {'artifact': identity(image)}
        if case in ANCHORED_QUERIES:
            # Artifact uploads carry files and omit empty working directories.
            anchor = directory / ANCHOR
            anchor.touch(exist_ok=False)
            row['anchor'] = identity(anchor)
        if case == RELOCATED:
            copy = directory / cli.name
            shutil.copyfile(cli, copy)
            if launcher:
                copy.chmod(copy.stat().st_mode | 0o111)
            row['relocated'] = identity(copy)
            image = copy
        if case == REGISTRY:
            row['fixture'] = identity(fixture)
        row['command'] = supervised(query_argv(case, launcher, str(image), str(fixture), matrix), directory,
                                    TIMEOUT, node_environment(), query_limit(case), stdio=OPTIONS['stdio'])
        if case == REGISTRY:
            row['fixture_after'] = identity(fixture)


def run(output, supply, loader, report, lineage, originals):
    build_ref = identity(supply / SPEC.receipt)
    report['host']['measurement'] = HOST_MEASUREMENT
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    producer, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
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
    collect_queries(report['cases'], output, loader, cli, host, fixture, sealed_matrix(originals, producer, lineage))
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


def verify_query(originals, case, row, directory, target, native_build, artifacts, fixtures, launcher,
                 handoff, matrix):
    from m3_native_matrix import check_command, check_invocation, same

    parent = directory.parent
    local_parent = owned_directory(originals, parent, originals.path(str(parent.parent)) / parent.name)
    local = owned_directory(originals, directory, local_parent / directory.name)
    command = row['command']
    refs, physical = completed_capture(originals, command, target, directory, local, exact=True,
                                       limit=query_limit(case))
    image = row['artifact']
    image_path, fixture_path = image['path'], None
    expected_files = set()
    if case in ANCHORED_QUERIES:
        require('anchor' in row, 'Missing builtin query working directory anchor')
        anchor = row['anchor']
        file_id = preflight_file(originals, anchor, directory / ANCHOR, local / ANCHOR, 0, exact=0)
        require(file_id not in physical, 'Builtin query working directory anchor aliases a capture')
        originals.file(anchor)
        refs['anchor'] = anchor
        expected_files.add(ANCHOR)
    if case == ATTACHED:
        require(selected_file(originals, image, native_build / ARTIFACTS / f'{HOST}.com') == artifacts[HOST],
                'Attached builtin C did not run the audited Ubuntu consumer')
    else:
        verify_cli(originals, image, native_build.parent, handoff)
    if case == RELOCATED:
        require('anchor' not in row, 'Unexpected builtin relocated query anchor')
        copy = row['relocated']
        expected = directory / Path(CLI).name
        file_id = preflight_file(originals, copy, expected, local / expected.name, image['size_bytes'],
                                 exact=image['size_bytes'])
        require(file_id not in physical and same(copy, image), 'Relocated capability CLI differs from sealed product')
        originals.file(copy)
        image_path = copy['path']
        expected_files.add(expected.name)
        refs['relocated'] = copy
    if case == REGISTRY:
        member = f'{FIXTURES}/{DISCOVERY_FILE}'
        fixture = row['fixture']
        require(fixture == row['fixture_after'] and
                selected_file(originals, fixture, native_build / 'inputs' / member) == fixtures[member],
                'Builtin registry fixture differs from unchanged sealed bytes')
        fixture_path = fixture['path']
        refs['fixture'] = fixture
    require({leaf.name for leaf in local.iterdir()} == expected_files, 'Unexpected builtin query working directory')
    require(command['argv'] == query_argv(case, launcher, image_path, fixture_path, matrix)
            and type(command['exit_code']) is int and command['exit_code'] == 0,
            'Builtin query invocation or exit differs')
    check_command(originals, command, passed=True)
    check_invocation(originals, command, OPTIONS, target, str(directory))
    require(originals.file(refs['stderr']).read_bytes() == b'', 'Builtin query wrote unexpected stderr')
    stdout = originals.file(refs['stdout']).read_bytes()
    if case in (STATIC, RELOCATED):
        actual = json.loads(stdout, object_pairs_hook=unique_object)
        require(json.dumps(actual, sort_keys=True) == json.dumps(matrix, sort_keys=True),
                'CLI capabilities JSON differs from the exact sealed matrix and raw matrix digest')
    elif case == ATTACHED:
        require(stdout in (ATTACHED_MARKER + b'\n', ATTACHED_MARKER + b'\r\n'),
                'Attached builtin C Host did not observe regular-file stdout attachment')
    else:
        require(stdout == b'', 'Builtin registry fixture wrote unexpected stdout')
    return refs


def contract_outcome(names, outcomes):
    cases = {name: outcomes[name] for name in names}
    statuses = {row['status'] for row in cases.values()}
    status = 'invalid' if 'invalid' in statuses else 'not_run' if 'not_run' in statuses else 'pass'
    return {'status': status, 'cases': cases}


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
    expected = {*CASE_FIXTURES, *QUERY_CASES}
    require(isinstance(rows, dict) and rows.keys() <= expected, 'Unexpected builtin case inventory')
    matrix = sealed_matrix(originals, producer, handoff) if rows.keys() & set(DISCOVERY_CASES) else None
    outcomes = {}
    for case in (*CASE_FIXTURES, *QUERY_CASES):
        result = outcomes[case] = {'status': 'not_run'}
        if case not in rows:
            continue
        try:
            cwd = directory / 'cases' / case
            if case in QUERY_CASES:
                refs = verify_query(originals, case, rows[case], cwd, target, native_build, artifacts, fixtures,
                                    launcher, handoff, matrix)
            else:
                refs = verify_case(originals, case, rows[case], cwd, target,
                                   native_build, artifacts, fixtures, launcher, handoff)
            result.update(status='pass', raw=refs)
        except CASE_REPLAY_ERRORS as error:
            result.update(status='invalid', reason=str(error))
    return {'contracts': {name: contract_outcome(cases, outcomes) for name, cases in SCORED.items()},
            'observers': {MISSING_OBSERVER: outcomes[MISSING_OBSERVER]}}


def score_discovery(row):
    required = row['cases']
    if DISCOVERY not in required['not_run']:
        return
    absent = {'status': 'not_run'}
    differential = row.get('oracle', {}).get('builtin_discovery', absent)
    lane = row.get('builtin_capabilities', {})
    native = (dict(status='invalid', reason=lane['error']) if 'error' in lane
              else lane.get('contracts', {}).get(DISCOVERY, absent))
    statuses = {differential['status'], native['status']}
    if 'not_run' in statuses and statuses <= {'pass', 'not_run'} and (not lane or native['status'] == 'pass'):
        return
    required['not_run'].remove(DISCOVERY)
    if statuses == {'pass'}:
        required['pass'].append(DISCOVERY)
    else:
        required['nonpassing'][DISCOVERY] = {'fixed_node_differential': differential, 'sealed_cli': native}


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
