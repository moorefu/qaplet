# SPDX-License-Identifier: MIT
"""Build and replay the sealed SDK's Node execution consumers."""
from collections import defaultdict
from dataclasses import dataclass
import stat

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HELD, HOST_MEASUREMENT, ORDINARY, host_logs, native_launcher,
                             record_path, require, selected_file, verify_receipt_lineage)
from module_format import OUTPUT_LIMIT, STREAMS
from node_buffer_acceptance import node_environment
from node_oracle import supervised
import sdk_node_execution
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'execution-c'
FIXTURES = 'sdk/node-execution'
CONFIG, DEADLINE, ACTIVE, PROBES = (f'qaplet-node-execution-{role}' for role in
                                    ('config', 'deadline', 'active', 'probes'))
WRAPS = ('clock_gettime', 'JS_ExecutePendingJob', 'poll', 'malloc', 'send')
CONTROLLED = 'controlled-link-wrapped-execution'
OUTPUT = {CONFIG: b'execution config public C: pass\n', DEADLINE: b'application elapsed deadline: pass\n',
          ACTIVE: b'active execution: pass\n', PROBES: b'controlled execution probe: pass\n'}
LEGACY_OUTPUT = b'legacy absolute deadline: pass\n'
DRIVER = 'scripts/sdk_node_execution.py'
LANE_LIMIT = 1024 * 1024
CLEANUP_LIMIT = 1024 * 1024
DARWIN_LOGS = tuple(f'group-{phase}.{stream}.log' for phase in ('before', 'after')
                    for stream in ('stdout', 'stderr'))
CWD_ANCHOR = 'cwd.anchor'


@dataclass(frozen=True)
class Case:
    host: str
    mode: str = ''
    fixture: str = ''
    kind: str = ORDINARY
    timeout: int = 30
    minimum_running: float = 0

    def argv(self, loader, image, fixture):
        return [*loader, image, *([self.mode] if self.mode else []), *([fixture] if self.fixture else [])]

    def stdout(self):
        return LEGACY_OUTPUT if self.mode in ('legacy-m1', 'legacy-m2') else OUTPUT[self.host]


CASES = {
    '18-c-execution-config': Case(CONFIG),
    '18-c-total-wait': Case(DEADLINE, 'wait', 'pending.mjs', minimum_running=1.1),
    '18-c-total-dwell': Case(DEADLINE, 'dwell', 'settled.cjs', minimum_running=2.35),
    '18-c-total-stop-first': Case(DEADLINE, 'stop-first', 'pending.mjs', minimum_running=1.1),
    '18-c-root-ledger': Case(ACTIVE, 'root', 'active-root.mjs'),
    '18-c-callback-ledger': Case(ACTIVE, 'checkpoint', 'active-callback.mjs'),
    '18-c-separate-ledgers': Case(ACTIVE, 'callbacks', 'independent-callback.mjs'),
    '18-c-effective-limits': Case(ACTIVE, 'effective-limits', 'effective-limits.mjs'),
    '18-c-long-host-dwell': Case(ACTIVE, 'long-host-dwell', 'long-host-dwell.mjs', timeout=45, minimum_running=31.5),
    '18-c-infinite-jobs': Case(ACTIVE, 'dispatch', 'infinite-jobs.cjs'),
    '18-c-infinite-ticks': Case(ACTIVE, 'dispatch', 'infinite-ticks.cjs'),
    '18-c-shared-dispatch': Case(ACTIVE, 'shared-dispatch', 'shared-dispatch.mjs'),
    '18-c-owner-js': Case(ACTIVE, 'owner-js', 'owner-js.cjs'),
    '18-c-held-deadline': Case(ACTIVE, 'held-deadline', 'pending.mjs', HELD),
    # The fixture checks the 30 s deadline after a completed 31 s sleep before printing its marker.
    '18-c-legacy-m1': Case(ACTIVE, 'legacy-m1', timeout=45, minimum_running=30),
    '18-c-legacy-m2': Case(ACTIVE, 'legacy-m2', timeout=45, minimum_running=29.8),
    **{f'18-c-probe-{mode}': Case(PROBES, mode, fixture, CONTROLLED) for mode, fixture in (
        ('reference', 'gc-job.mjs'), ('gc', 'gc-job.mjs'), ('clock', 'gc-job.mjs'), ('creation-clock', ''),
        ('performance-reference', 'performance-clock.mjs'), ('performance-clock', 'performance-clock.mjs'),
        ('stop-before-clock', 'pending.mjs'), ('stop-before-allocation', 'allocation-order.mjs'),
        ('allocation-before-stop', 'allocation-order.mjs'), ('control-before-allocation', 'allocation-order.mjs'),
        ('allocation-before-control', 'allocation-order.mjs'),
    )},
}
CONTRACTS = {
    '18-execution-config': ('18-c-execution-config',),
    '18-application-deadline': tuple(name for name, case in CASES.items() if case.host == DEADLINE),
    '18-active-execution': tuple(name for name, case in CASES.items() if case.host == ACTIVE),
    '18-performance-pre-entry': ('18-c-long-host-dwell',),
    '18-controlled-execution': tuple(name for name, case in CASES.items() if case.host == PROBES),
}
SPEC = public_c.PackageBuild(
    SCOPE, FIXTURES, tuple(sorted({case.fixture for case in CASES.values() if case.fixture})),
    {name: (name.replace('qaplet-', 'host-', 1) + '.c',
            'sdk_node_execution_' + name.rsplit('-', 1)[1] + '.c', WRAPS if name == PROBES else ())
     for name in (CONFIG, DEADLINE, ACTIVE, PROBES)},
    'node_execution_consumers',
)
REPLAY_ERRORS = (AttributeError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError)


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    sdk_node_execution.compile_consumers(args, report, directory, tree, helpers, sdk, work, output)
    for consumer in report[SPEC.consumers]:
        require(consumer.pop('header') == report['inputs'][public_c.PUBLIC_HEADER]['actual'],
                'Execution consumer compiled against a different public header')
        consumer['include_directories'] = [str(sdk / 'include')]
        consumer['wrapped_symbols'] = list(consumer['wrapped_symbols'])


def build(args, producer, handoff_ref, handoff):
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, compile_consumers)


def verify_build(originals, build_ref, handoff_ref, handoff):
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    producer, artifacts, fixtures = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC,
                                                          driver=DRIVER)
    require(len({identity(path)['sha256'] for path in artifacts.values()}) == len(SPEC.hosts),
            'Execution roles must use separately linked consumers')
    receipt = originals.read(build_ref)
    logs = supply / SCOPE / 'evidence'
    for host, (_, _, wraps) in SPEC.hosts.items():
        expected = {'__wrap_' + symbol for symbol in wraps}
        for arch in ('x86_64', 'aarch64'):
            filename = f'{host}-{arch}-symbols.stdout.log'
            path = selected_file(originals, receipt['build_logs'][filename], logs / filename)
            symbols = {words[-1] for line in path.read_text(encoding='utf-8').splitlines()
                       if (words := line.split())}
            require(symbols.intersection('__wrap_' + symbol for symbol in WRAPS) == expected,
                    f'Execution wrapper symbol audit differs for {host} {arch}')
    return producer, artifacts, fixtures


def owned(originals, recorded, local, file_type):
    info = local.lstat()
    require(stat.S_IFMT(info.st_mode) == file_type and
            not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            f'Nonordinary execution original: {recorded}')
    resolved = originals.path(str(recorded))
    require(resolved == local and resolved.samefile(local), f'Execution original was redirected: {recorded}')
    return info


def capture_limits(target):
    limits = {'stdin.bin': 0, 'stdout.log': OUTPUT_LIMIT, 'stderr.log': OUTPUT_LIMIT}
    if target.startswith('darwin-'):
        limits.update(dict.fromkeys(DARWIN_LOGS, CLEANUP_LIMIT))
    return limits


def capture_leaf(originals, recorded, local, limit):
    info = owned(originals, recorded, local, stat.S_IFREG)
    require(info.st_ino > 0 and info.st_nlink == 1, f'Execution original aliases another file: {recorded}')
    require(0 <= info.st_size <= limit, f'Execution original exceeds its byte bound: {recorded}')
    return info


def case_inventory(originals, directory, target, *, case_names=CASES, anchor=CWD_ANCHOR):
    local = originals.path(str(directory.parent)) / directory.name
    owned(originals, directory, local, stat.S_IFDIR)
    base, local_base = directory / 'cases', local / 'cases'
    owned(originals, base, local_base, stat.S_IFDIR)
    limits = capture_limits(target)
    inventory = {}
    owners = defaultdict(list)
    for name in case_names:
        # Continue checking every surviving expected leaf even when a sibling is absent.
        errors = []
        here, capture = base / name, base / (name + '-capture')
        local_here, local_capture = local_base / name, local_base / capture.name
        # Detect aliases even when a fixed peer directory fails its own validation.
        for leaf in (local_here / anchor, *(local_capture / filename for filename in limits)):
            try:
                info = leaf.lstat()
            except OSError:
                continue
            if stat.S_ISREG(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                owners[info.st_dev, info.st_ino].append((name, leaf.name))
        try:
            owned(originals, here, local_here, stat.S_IFDIR)
            capture_leaf(originals, here / anchor, local_here / anchor, 0)
            require({leaf.name for leaf in local_here.iterdir()} == {anchor},
                    f'Unexpected execution case effects: {here}')
        except REPLAY_ERRORS as error:
            errors.append(str(error))
        try:
            owned(originals, capture, local_capture, stat.S_IFDIR)
        except REPLAY_ERRORS as error:
            errors.append(str(error))
            inventory[name] = errors
            continue
        try:
            extras = {leaf.name for leaf in local_capture.iterdir()} - limits.keys()
            require(not extras, f'Unexpected execution capture files: {capture}: {sorted(extras)}')
        except REPLAY_ERRORS as error:
            errors.append(str(error))
        for filename, limit in limits.items():
            try:
                capture_leaf(originals, capture / filename, local_capture / filename, limit)
            except REPLAY_ERRORS as error:
                errors.append(str(error))
        if errors:
            inventory[name] = errors
    for matches in owners.values():
        if len(matches) > 1:
            for name, filename in matches:
                inventory.setdefault(name, []).append(f'Execution original aliases another case file: {filename}')
    return {name: '; '.join(errors) for name, errors in inventory.items()}


def preflight_lane(originals, receipt, target):
    path = record_path(receipt['path'])
    require(path.name == 'lane.json' and '..' not in path.parts, 'Select the original execution lane.json')
    # Derive the expected capture locations from the fixed cases, before parsing the receipt.
    return case_inventory(originals, path.parent, target)


def read_lane(originals, receipt):
    path = record_path(receipt['path'])
    local = originals.path(str(path.parent)) / path.name
    info = capture_leaf(originals, path, local, LANE_LIMIT)
    require(info.st_size == public_c.fingerprint(receipt)['size_bytes'], 'Execution lane receipt byte length differs')
    return originals.read(receipt)


def run(output, supply, loader, report, lineage, originals, *, selected=None):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']))
    _, artifacts, fixtures = verify_build(originals, build_ref, report['lineage'], lineage)
    images = {}
    for host, image in artifacts.items():
        if loader:
            image.chmod(image.stat().st_mode | 0o111)
        images[host] = identity(image)
    inputs = {name: identity(path) for name, path in fixtures.items()}
    for name, case in CASES.items():
        if selected is not None and name not in selected:
            continue
        here = output / 'cases' / name
        here.mkdir(parents=True)
        anchor = here / CWD_ANCHOR
        anchor.touch(exist_ok=False)
        cwd_anchor = identity(anchor)
        image = images[case.host]
        fixture = inputs[f'{FIXTURES}/{case.fixture}'] if case.fixture else None
        argv = case.argv(loader, image['path'], fixture['path'] if fixture else None)
        command = supervised(argv, here, case.timeout, node_environment(), OUTPUT_LIMIT, stdio='regular-files')
        report['cases'][name] = dict(kind=case.kind, artifact=image, fixture=fixture, cwd_anchor=cwd_anchor,
                                     command=command)
    results = replay(originals, report, report['lineage'], lineage, report['target'], selected=selected)
    report.update(status='pass' if all(row['status'] == 'pass' for row in results['contracts'].values()) else 'fail',
                  replay=results)


def verify_captures(originals, command, here, target):
    from m3_native_matrix import check_command, check_invocation

    require(type(command['pid']) is int and command['pid'] > 0 and command['product_cleanup_claimed'] is False,
            'Execution command lacks owned leader or claims unobserved product cleanup')
    require(set(command['logs']) == {'stdout', 'stderr'}, 'Execution capture stream inventory differs')
    refs = {'stdin': command['stdin'], **command['logs']}
    leaves = {filename: refs[stream] for stream, filename in STREAMS.items()}
    group = command['supervisor_cleanup'].get('darwin_group')
    if target.startswith('darwin-'):
        for phase in ('before', 'after'):
            logs = group[phase]['logs']
            require(set(logs) == {'stdout', 'stderr'}, 'Darwin execution capture inventory differs')
            leaves.update({f'group-{phase}.{stream}.log': ref for stream, ref in logs.items()})
    else:
        require(group is None, 'Unexpected Darwin execution cleanup on this host')
    capture = here.with_name(here.name + '-capture')
    limits = capture_limits(target)
    local = originals.path(str(here.parent)) / capture.name
    for filename, ref in leaves.items():
        path = capture / filename
        require(record_path(ref['path']) == path, f'Execution capture path differs: {path}')
        info = capture_leaf(originals, path, local / filename, limits[filename])
        require(info.st_size == public_c.fingerprint(ref)['size_bytes'], f'Execution capture byte length differs: {path}')
    observed = {stream: refs[stream]['size_bytes'] for stream in ('stdout', 'stderr')}
    expected = dict(retained_budget_bytes=OUTPUT_LIMIT, observed_temporary_bytes=observed,
                    observed_overshoot_bytes=0, truncated=False, copy_block_bytes=65536,
                    temporary_write_limit='polling kill threshold; no OS disk quota')
    capture_record = command['capture']
    require(capture_record == expected and all(type(value) is int for value in (
        *capture_record['observed_temporary_bytes'].values(), capture_record['retained_budget_bytes'],
        capture_record['observed_overshoot_bytes'], capture_record['copy_block_bytes']))
        and capture_record['truncated'] is False and sum(observed.values()) <= OUTPUT_LIMIT,
        'Execution capture counters do not match the original retained bytes')
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, str(here))
    return refs


def verify_case(originals, row, case, here, target, native_build, artifacts, fixtures, launcher):
    from m3_native_matrix import observed_leader_running_time

    require(row['kind'] == case.kind, 'Execution case scope differs from its declared role')
    image = row['artifact']
    expected_image = native_build / ARTIFACTS / f'{case.host}.com'
    require(selected_file(originals, image, expected_image) == artifacts[case.host],
            'Execution case did not use its role-specific audited Ubuntu image')
    fixture = row['fixture']
    if case.fixture:
        name = f'{FIXTURES}/{case.fixture}'
        require(selected_file(originals, fixture, native_build / 'inputs' / name) == fixtures[name],
                'Execution case did not use its sealed fixture')
    else:
        require(fixture is None, 'Execution case must not use a fixture')
    selected_file(originals, row['cwd_anchor'], here / CWD_ANCHOR)
    command = row['command']
    require(command['argv'] == case.argv(launcher, image['path'], fixture['path'] if fixture else None)
            and record_path(command['cwd']) == here and type(command['timeout_seconds']) is int
            and command['timeout_seconds'] == case.timeout and type(command['max_output_bytes']) is int
            and command['max_output_bytes'] == OUTPUT_LIMIT, 'Execution case invocation or bounds differ')
    running = observed_leader_running_time(command)
    require(case.minimum_running <= running <= case.timeout, 'Actual execution timing is outside the case bound')
    refs = verify_captures(originals, command, here, target)
    require(command['exit_code'] == 0 and originals.file(refs['stdout']).read_bytes() == case.stdout()
            and originals.file(refs['stderr']).read_bytes() == b'', 'Execution result or exact marker differs')
    return refs


def replay(originals, lane, handoff_ref, handoff, target, capture_preflight=None, *, selected=None):
    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the native public C execution lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, artifacts, fixtures = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    require(lane['ci'] is None or lane['ci']['run_id'] == producer['ci']['run_id'],
            'Execution lane used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    if capture_preflight is None:
        capture_preflight = case_inventory(originals, directory, target, case_names=selected or CASES)
    rows = lane['cases']
    require(isinstance(rows, dict) and rows.keys() <= CASES.keys(), 'Unexpected execution case inventory')
    outcomes = {}
    for name, case in CASES.items():
        if selected is not None and name not in selected:
            continue
        result = outcomes[name] = {'kind': case.kind, 'status': 'not_run'}
        if name not in rows:
            continue
        try:
            require(name not in capture_preflight, capture_preflight.get(name))
            refs = verify_case(originals, rows[name], case, directory / 'cases' / name, target,
                               native_build, artifacts, fixtures, launcher)
            result.update(status='pass', raw=refs)
        except REPLAY_ERRORS as error:
            result.update(status='fail', reason=str(error))
    contracts = {}
    for contract, names in CONTRACTS.items():
        variants = {name: outcomes[name] for name in names if selected is None or name in selected}
        if not variants:
            continue
        statuses = {case['status'] for case in variants.values()}
        status = 'fail' if 'fail' in statuses else 'pass' if statuses == {'pass'} else 'not_run'
        contracts[contract] = {'status': status, 'cases': variants}
    return {'contracts': contracts}
