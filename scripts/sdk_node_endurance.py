#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and verify a package-external Node lifecycle and OPEN endurance Host."""
import argparse
import json
import math
import os
from pathlib import Path
import time

import ci_profiles
from build_ape import identity
from foundation import host_facts
from input_lock import loader_inputs, check_loader_bundle, check_portable_helper, consume_identity, consume_scoped_identity
from node_oracle import DARWIN_PS, darwin_group_state, measured_host, require_native_host, supervised
from sdk_m2_soak import observe_command, sample_summary, validate_duration
from sdk_node_mixed import compile_host, require_identity
from sdk_node_stdio import run_cli_cleanup
from startup_loaders import macho_facts
from workflow_support import write_json


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'tests/native/sdk_node_endurance.c'
FIXTURE = ROOT / 'tests/native/node-endurance.mjs'
HOST = 'qaplet-node-endurance'
DATA = b'node soak\0bytes\n'
# Retained workload bytes are scoped to their original frozen product supplies.
HISTORICAL_WORKLOADS = {
    'fd68b868b21509b7d935659ee33de2b3eb30e3b2': (
        ('b316c6e31de9ff8039548761885c93ae55c17a131392bbc13c7533291b2db1ba', 47870),
        ('c2c047b2c7a0f5ed2e0a3439551904f9b468fb8623deadd89d07842077a7abf4', 3729),
    ),
    '5fb8cacba47ee68d1279b97fccd84b6641831004': (
        ('56c74a1dc29dc22ffdbc2de7f9277ec97ad746bfbe42d639bc68e4fa28573613', 46341),
        ('c2c047b2c7a0f5ed2e0a3439551904f9b468fb8623deadd89d07842077a7abf4', 3729),
    ),
    '619fa225dd0e1f2b4147130b142bccd1092c4792': (
        ('2bc325f3053a277268727e9f7747fab96b372f4d82d31d65413faa867afe5f63', 45181),
        ('c2c047b2c7a0f5ed2e0a3439551904f9b468fb8623deadd89d07842077a7abf4', 3729),
    ),
    '0fb9b96bd5f8cd2ab2e86525c12636f73a15bbdf': (
        ('1dad9909a9f38c9136a9ec2367de1123d68ca9eea02f59e43b1a37d907a5f3b6', 39901),
        ('c2c047b2c7a0f5ed2e0a3439551904f9b468fb8623deadd89d07842077a7abf4', 3729),
    ),
    'c14a46e92de10f2e9b138cf235b7bedef0b04793': (
        ('7a9358f482141d695e577a02631df18db23b0affe039ba6c50dce03f3dde83a0', 38829),
        ('c2c047b2c7a0f5ed2e0a3439551904f9b468fb8623deadd89d07842077a7abf4', 3729),
    ),
    'e559ef433e78275b27721786c6f25191239d3f6b': (
        ('7fc68d26560ec0f09cdcd722e8e8e8b9ec9bea345d1cb27ee7dc49c394913223', 34361),
        ('7653d6a037e41c66ae64b16173a091fbd66e12c6f57f5e16817356ebff970389', 3731),
    ),
    '48b9423453335ac6f687aa8d0cb4355dc42f77ce': (
        ('042c2c6b474d9362f00694b2f67ad4d03690b1111dc3eaa75e3c67fb73e4aa60', 34355),
        ('c2c047b2c7a0f5ed2e0a3439551904f9b468fb8623deadd89d07842077a7abf4', 3729),
    ),
}
MODE_LIMITS = {'lifecycle': 1000, 'mixed': 10000, 'soak': 3600}
PLATFORM_LIMITS = {'lifecycle': 1000, 'mixed': 100}
DEVELOPMENT_PROFILES = ('fast', 'integration', 'full')
OUTCOMES = ('load', 'cancel', 'error')
DARWIN_RESOURCE_SOURCE = 'XNU proc_info(PROC_PIDLISTFDS+PROC_PIDLISTTHREADIDS+PROC_PIDTASKINFO)'


def check_open_identity(expected, actual):
    keys = ('application_id', 'process_id', 'owner_thread_id')
    if any(actual[key] != expected[key] for key in keys):
        raise ValueError('The measured application identity changed')
    keys = ('lifecycle', 'application', 'application_reason', 'root_settled', 'tokens', 'started', 'ledger')
    if tuple(actual[key] for key in keys) != (0, 1, 0, 0, 1, 1, 1):
        raise ValueError('Expected one OPEN, running application with an active ledger and unsettled root')



def probe_inputs(workflow, supply, supplier, archive):
    """Bind a frozen dev.py workflow without manufacturing a formal CI handoff."""
    command = workflow['commands'][-1]
    argv = command['argv']
    recipe = supply['sdk_recipe']
    require(workflow['report_kind'] == 'workflow-command' and workflow['status'] == 'pass' and
            workflow['controlled_probe'] is True and supply['controlled_probe'] is True and
            supply['report_kind'] == 'qaplet-sdk' and supply['scope'] == 'build' and supply['status'] == 'pass' and
            recipe['working_tree_dirty'] is False and workflow['source_snapshot']['commit'] == recipe['git_commit'] and
            command['exit_code'] == 0 and command['timed_out'] is False and '--controlled-probe' in argv and
            argv.count('--report') == 1 and argv[argv.index('--report') + 1] == supplier['path'],
            'Expected the exact frozen controlled SDK producer')
    cli, = (row for row in supply['artifacts'] if row['name'] == 'qaplet')
    require(cli['audit']['status'] == 'pass' and
            values(archive, ('sha256', 'size_bytes')) == values(supply['package'], ('sha256', 'size_bytes')),
            'Controlled SDK ZIP or CLI differs from the audited producer')
    return dict(status='pass', source=recipe['git_commit'], recipe=recipe['sha256'], sdk=supply['sdk']['sha256'],
                primary_artifacts=[cli], supplier=supplier, archive=archive)


def build(args):
    directory = args.output_dir.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    handoff = json.loads(args.handoff.read_bytes())
    supply = json.loads(args.supplier.read_bytes())
    locked = consume_scoped_identity(supply, {}, args.controlled_probe)
    if args.controlled_probe:
        from native_toolchain import recheck
        from nightly_toolchain import check_cache
        from sdk import check_package
        handoff = probe_inputs(handoff, supply, identity(args.supplier), identity(args.archive))
        check_portable_helper(supply['portable_helpers'], locked)
        check_package(supply, args.archive.resolve().parent)
        native = supply['native_toolchain']
        original = Path(native['original_tree'])
        toolchain = locked.component('cosmocc')
        cache_facts = {}
        check_cache(toolchain, original.parent, cache_facts)
        recheck(native, original, toolchain)
        for key in ('loader', 'packer'):
            entry = supply['portable_helpers'][key]
            require_identity(Path(entry['path']), entry)
    require_identity(args.supplier, handoff['supplier'])
    status = (handoff['status'], supply['status'], supply['host']['os'], supply['sdk_recipe']['working_tree_dirty'])
    if status != ('pass', 'pass', 'Linux', False):
        raise ValueError('Expected the passing frozen Ubuntu #42 supplier')
    archive = require_identity(args.archive, handoff['archive'])
    require_identity(args.archive, supply['package'])
    if supply['sdk_recipe']['git_commit'] != handoff['source'] or supply['sdk_recipe']['sha256'] != handoff['recipe']:
        raise ValueError('Supplier source or recipe differs from #42')
    report = dict(schema='qaplet-node-endurance-build.v1', host=host_facts(), status='fail',
                  handoff=identity(args.handoff), supplier=identity(args.supplier), archive=archive,
                  source=handoff['source'], recipe=handoff['recipe'], sdk=handoff['sdk'],
                  cli=next(row for row in handoff['primary_artifacts'] if row['path'].endswith('qaplet.com')),
                  commands=[], input_lock=locked.identity())
    try:
        if args.controlled_probe:
            report.update(controlled_probe=True,
                          filesystem_permissions=cache_facts['filesystem_permissions'])
        compile_host(supply, Path(archive['path']), directory, report, name=HOST, source_path=SOURCE, fixture_path=FIXTURE)
        if args.controlled_probe:
            recheck(native, original, toolchain)
        source_copy = directory / SOURCE.name
        source_copy.write_bytes(SOURCE.read_bytes())
        report['host_source'] = require_identity(source_copy, report['host_source'])
        report['status'] = 'pass'
    finally:
        write_json(directory / 'report.json', report)
    print(report['status'], directory / 'report.json')
    return report['status'] != 'pass'


QUIET = (
    'uncertain', 'timers', 'referenced_timers', 'operations', 'data', 'io_operations', 'io_data',
    'io_results', 'io_handoffs', 'work_operations', 'work_queued', 'work_running', 'work_results',
    'work_handoffs', 'work_data', 'processes', 'process_refs', 'process_results', 'process_helpers',
    'stream_bytes', 'stream_items', 'queue', 'dropped', 'primary', 'cleanup',
)
PERSISTENT = ('handles', 'reactor', 'endpoints', 'workers', 'worker_stack', 'helpers', 'helper_stack')
PROCESS = ('process_id', 'owner_thread_id')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def values(row, keys):
    return tuple(row[key] for key in keys)


def verify_endurance_source(producer, *, product_source=None):
    root = ROOT if product_source is None else product_source
    expected = tuple(values(identity(root / path.relative_to(ROOT)), ('sha256', 'size_bytes')) for path in (SOURCE, FIXTURE))
    supplied = tuple(values(producer[name], ('sha256', 'size_bytes')) for name in ('host_source', 'fixture'))
    require(supplied == expected or (product_source is None and supplied == HISTORICAL_WORKLOADS.get(producer['source'])),
            'Producer must use the reviewed endurance Host source and JavaScript fixture')


def unique_pairs(entries):
    row = {}
    for key, value in entries:
        require(key not in row, f'Duplicate JSON field: {key}')
        row[key] = value
    return row


def read_json(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_pairs)


def ndjson(path):
    data = path.read_bytes()
    require(not data or data.endswith(b'\n'), f'Incomplete raw line: {path}')
    return [json.loads(row, object_pairs_hook=unique_pairs) for row in data.splitlines()]


class Barriers:
    def __init__(self, rows, identity, last_ms):
        self.rows = iter(rows)
        self.next = next(self.rows, None)
        self.identity = identity
        self.time = identity['at_ms']
        self.last_ms = last_ms

    def peek(self):
        return self.next or {}

    def take(self, kind, application=None):
        row = self.peek()
        self.next = next(self.rows, None)
        require(row.get('type') == kind, f'Missing or misordered {kind} barrier')
        if application is not None:
            require(values(row, PROCESS) == values(self.identity, PROCESS) and row['application_id'] == application,
                    f'{kind} barrier changed application identity')
        if 'at_ms' in row:
            require(type(row['at_ms']) is int and self.time <= row['at_ms'] <= self.last_ms,
                    'Barrier clock regressed or fell outside the Host monotonic span')
            self.time = row['at_ms']
        return row

    def end(self):
        require(self.next is None, 'Unexpected extra barrier')


def open_state(row, tokens=0, baseline=None):
    if tokens:
        check_open_identity(baseline or row, row)
    else:
        keys = ('lifecycle', 'application', 'application_reason', 'root_settled', 'tokens', 'started', 'ledger')
        require(values(row, keys) == (0, 1, 0, 0, 0, 1, 1), 'Cycle lacked OPEN Node execution')
    require(values(row, ('active_ms', 'dispatch_limit', 'total_timeout_ms')) == (120000, 500000, 0),
            'Unexpected application execution budget')
    require(0 < row['dispatches'] < row['dispatch_limit'], 'No observed active dispatch budget')
    require(not any(values(row, QUIET)) and row['accepted'] == row['consumed'],
            'OPEN barrier contains outstanding resources or unconsumed events')
    if baseline:
        require(values(row, PERSISTENT) == values(baseline, PERSISTENT), 'OPEN resource baseline drift')


def verify_batch(raw, app, phase, index, tokens=0, baseline=None):
    first = raw.peek()['at_ms']
    if phase == 'cancel':
        retained = raw.take('retained', app)
        # Only the operation-specific fields of this row are observations.
        # The common snapshot slots are reserved until the following batch barrier.
        keys = ('phase', 'batch', 'work_code', 'physical_pending', 'pending_handoff',
                'charged_operations', 'charged_bytes', 'competing_code')
        require(values(retained, keys) == ('cancel', index, 28, 1, 1, 1, 65537, 24),
                'Cancellation lacked real physical retention or finite admission refusal')
    row = raw.take('batch', app)
    expected = row['phase'] in ('load', 'error') if phase == 'load-or-error' else row['phase'] == phase
    require(expected and row['batch'] == index, 'Wrong mixed outcome or duplicated batch')
    keys = ('previous_events', 'accepted', 'consumed', 'rejected', 'marks', 'bounded_queue',
            'reliable_handoff', 'child_retired')
    require(values(row, keys) == ((index - 1) * 8, index * 8, index * 8, 1 + index * 2, 31, 8, 1, 1),
            'Missing copied FIFO, completion, refusal, async output or native child retirement')
    open_state(row, tokens, baseline)
    elapsed = row['elapsed_ms']
    require(type(elapsed) is int and elapsed >= 0, 'Mixed batch latency must be a nonnegative integer')
    return row, (elapsed, first, row['at_ms'])


def verify_finished(raw, app, expected_events):
    row = raw.take('finished', app)
    require(values(row, ('lifecycle', 'application', 'application_reason', 'exit_code', 'root_settled',
                        'tokens', 'started', 'ledger', 'accepted', 'consumed', 'hooks')) ==
            (0, 2, 6, 0, 1, 0, 1, 0, expected_events, expected_events, ['beforeExit', 'exit']) and
            not any(values(row, QUIET)), 'Expected natural application completion with ordered exit hooks')
    row = raw.take('quiescent', app)
    require('at_ms' in row, 'The quiescent barrier requires a monotonic timestamp')
    require(values(row, ('lifecycle', 'native_state', 'application', 'application_reason',
                        'exit_code', 'started', 'ledger', 'accepted', 'consumed')) ==
            (4, 2, 2, 6, 0, 1, 0, expected_events, expected_events) and
            not any(values(row, QUIET + PERSISTENT + ('tokens', 'engine', 'stream_objects', 'backing_bytes'))),
            'Native quiescence or closed engine/resource retirement missing')
    return row['at_ms']


def verify_cycle(raw, app, index, phase, outcome, baseline=None):
    first_ms, prior = raw.peek()['at_ms'], raw.time
    mixed = None
    if outcome != 3:
        mixed, timing = verify_batch(raw, app, OUTCOMES[outcome], 1)
        finished_ms = raw.peek()['at_ms']
    quiescent_ms = verify_finished(raw, app, 1 if outcome == 3 else 9)
    row = raw.take('cycle', app)
    require(type(row['index']) is int and type(row['outcome']) is int and
            values(row, ('phase', 'index', 'outcome')) == (phase, index, outcome),
            'Cycle order or result changed')
    if baseline:
        verify_os_baseline(baseline, row)
    latest_start = first_ms
    if mixed is not None:
        batch_start = verify_cycle_batch_timing(timing, prior, finished_ms, quiescent_ms, row['elapsed_ms'])
        latest_start = min(first_ms, batch_start)
    return row, mixed, (row['elapsed_ms'], latest_start, quiescent_ms)


def verify_sequential_timings(operations, start_ms, end_ms, reason):
    """Check that non-overlapping operations could contain their observed barriers."""
    earliest_end, total = start_ms, 0
    for elapsed, latest_start, earliest_finish in operations:
        require(type(elapsed) is int and elapsed >= 0 and earliest_end <= latest_start <= earliest_finish, reason)
        earliest_end = max(earliest_finish, earliest_end + elapsed)
        require(earliest_end <= min(latest_start + elapsed, end_ms), reason)
        total += elapsed
    return earliest_end, total


def verify_cycle_batch_timing(timing, prior_ms, finished_ms, quiescent_ms, cycle_elapsed):
    reason = 'Mixed cycle batch timing exceeds its capture window'
    verify_sequential_timings((timing,), prior_ms, finished_ms, reason)
    # Natural finish and quiescence occur after the batch inside the same cycle.
    elapsed, first, _ = timing
    require(elapsed + quiescent_ms - finished_ms <= cycle_elapsed, reason)
    # A later cycle cannot start after its nested batch must already be running.
    return min(first, finished_ms - elapsed)


def verify_cycle_timings(cycles, ready_ms, checkpoints):
    require(checkpoints, 'Progress did not enclose all measured cycles')
    earliest_origin, latest_origin = ready_ms, checkpoints[0][1]
    origin_reason = 'Cycle progress cannot share one stopwatch origin'
    offset, previous_stamp, previous_elapsed = 0, ready_ms, 0
    for index, (stop, sampled_ms, elapsed_ms) in enumerate(checkpoints):
        segment = cycles[offset:stop]
        earliest_end, total = verify_sequential_timings(segment, previous_stamp, sampled_ms,
                                                         'Individual cycle latency exceeds its monotonic window')
        require(total <= elapsed_ms - previous_elapsed, 'Cumulative cycle latency exceeds its progress window')
        if index == 0:
            # The shared stopwatch starts before the first cycle. Every prior
            # duration also has to fit before the next cycle's latest start.
            preceding_ms = 0
            for duration, latest_start, _ in segment:
                latest_origin = min(latest_origin, latest_start - preceding_ms)
                preceding_ms += duration
        # C samples elapsed after completing the segment and before stamping progress.
        earliest_origin = max(earliest_origin, earliest_end - elapsed_ms)
        latest_origin = min(latest_origin, sampled_ms - elapsed_ms)
        require(earliest_origin <= latest_origin, origin_reason)
        offset, previous_stamp, previous_elapsed = stop, sampled_ms, elapsed_ms
    require(offset == len(cycles), 'Progress did not enclose all measured cycles')


def verify_os_baseline(baseline, row):
    for key in ('handles', 'threads'):
        require(type(row[key]) is int and 0 < row[key] <= baseline[key],
                f'Post-destroy native {key} exceeds the fixed warm baseline')


def verify_darwin_samples(warmup, baseline, measured, ready):
    rows = [*warmup, baseline, *measured]
    pid, owner = values(ready, PROCESS)
    require(all(type(value) is int and value > 0 for value in (pid, owner)), 'Invalid Darwin process or owner ID')
    for row in rows:
        require(values(row, PROCESS) == (pid, owner), 'Darwin resource sample changed process or owner identity')
        descriptors, threads = row.get('file_descriptors'), row.get('native_thread_ids')
        for inventory, count, floor in ((descriptors, row['handles'], 0), (threads, row['threads'], 1)):
            require(isinstance(inventory, list) and type(count) is int and 0 < count < 256 and
                    all(type(item) is int and item >= floor for item in inventory) and
                    len(set(inventory)) == len(inventory) == count, 'Incomplete Darwin descriptor or thread inventory')
        require(owner in threads and {0, 1, 2}.issubset(descriptors), 'Darwin owner or standard descriptors are absent')
        require(type(row.get('rss_bytes')) is int and row['rss_bytes'] > 0 and
                type(row.get('cpu_microseconds')) is int and row['cpu_microseconds'] >= 0,
                'Missing Darwin resident memory or CPU observations')
    cpu = [row['cpu_microseconds'] for row in rows]
    require(cpu == sorted(cpu), 'Darwin cumulative CPU time regressed')
    ranges = {}
    for key in ('rss_bytes', 'handles', 'threads'):
        counts = [row[key] for row in rows]
        ranges[key] = dict(first=counts[0], last=counts[-1], minimum=min(counts), maximum=max(counts))
    return dict(source=[DARWIN_RESOURCE_SOURCE, 'getrusage(RUSAGE_SELF)'], sample_count=len(rows),
                owner_thread_id=owner, cpu_seconds_delta=(cpu[-1] - cpu[0]) / 1000000, ranges=ranges,
                scope='Native snapshots after each destroy and at the fixed warmup baseline')


def verify_wait(raw, app, baseline, round_no, phase_ms):
    row = raw.take('wait', app)
    open_state(row, 1, baseline)
    require(values(row, ('phase', 'round', 'requested_ms', 'drive_reason', 'drive_progressed', 'drive_code')) ==
            ('idle', round_no, phase_ms, 2, 0, 0), 'Idle window did not enter a genuine native wait')
    start, end = values(row, ('start_ms', 'end_ms'))
    require(type(start) is int and type(end) is int and start < end <= row['at_ms'] and
            end - start + 10 >= phase_ms and row['waits'] - row['waits_before'] == 1,
            'Idle window returned early or lacked a single native wait')
    return row


def verify_open_end_clock(end, previous_end, final_ms):
    require(type(end['end_ms']) is int and previous_end <= end['end_ms'] <= end['at_ms'] <= final_ms,
            'OPEN end clock falls outside its final phase and observed barrier')


def verify_open(raw, final, phase_ms, count, start_rows, os_baseline, warmup_start):
    app = 4
    warmup = [verify_batch(raw, app, phase, i, 1) for i, phase in enumerate(('load', 'cancel', 'error'), 1)]
    batches, warmup_timings = map(list, zip(*warmup))
    baseline = raw.take('open', app)
    # Completed lifecycle warmups must finish before persistent batches start.
    verify_sequential_timings(warmup_timings, warmup_start, baseline['at_ms'],
                              'OPEN warmup batch timing exceeds its sequential window')
    open_state(baseline, 1)
    require(values(baseline, ('phase_ms', 'warmup_batches')) == (phase_ms, 3), 'Invalid fixed OPEN warmup')
    require(values(baseline, PERSISTENT) == values(batches[-1], PERSISTENT), 'OPEN warmup baseline drift')
    require(len(start_rows) == final['completed'] * 3, 'Missing or extra OPEN phase starts')
    waits = []
    start = baseline['start_ms']
    require(type(start) is int and baseline['at_ms'] <= start <= final['at_ms'],
            'OPEN start clock falls outside its baseline and final observation')
    previous_end = start
    dispatches = baseline['dispatches']
    for round_no in range(1, final['completed'] + 1):
        for phase_number, phase in enumerate(('idle', 'load', 'cancel')):
            label = start_rows[(round_no - 1) * 3 + phase_number]
            require(values(label, PROCESS) == values(baseline, PROCESS) and
                    values(label, ('type', 'application_id', 'phase', 'completed')) ==
                    ('progress', app, phase, round_no), 'Phase start reused an application or changed order')
            before_count = len(batches)
            timings = []
            if phase == 'idle':
                waits.append(verify_wait(raw, app, baseline, round_no, phase_ms))
            else:
                # Each productive phase has a first batch; additional batches are bounded and individually verified.
                expected = 'cancel' if phase == 'cancel' else 'load-or-error'
                while True:
                    batch, timing = verify_batch(raw, app, expected, len(batches) + 1, 1, baseline)
                    batches.append(batch)
                    timings.append(timing)
                    if raw.peek()['type'] == 'phase':
                        break
            row = raw.take('phase', app)
            open_state(row, 1, baseline)
            require(values(row, ('round', 'phase', 'batches')) == (round_no, phase, len(batches) - before_count),
                    'Wrong phase order or batch total')
            phase_start, phase_end = values(row, ('start_ms', 'end_ms'))
            require(type(phase_start) is int and type(phase_end) is int and
                    previous_end <= phase_start <= label['at_ms'] <= row['at_ms'] <= phase_end <= final['at_ms'] and
                    label['elapsed_ms'] == row['start_ms'] - start and
                    row['end_ms'] - row['start_ms'] + 10 >= phase_ms and row['dispatches'] >= dispatches,
                    'OPEN phase clocks or active ledger regressed')
            if phase == 'idle':
                wait = waits[-1]
                require(label['at_ms'] <= wait['start_ms'] < wait['end_ms'] <= wait['at_ms'] <= row['at_ms'] and
                        row['dispatches'] == dispatches, 'Idle window dispatched work or fell outside the recorded phase')
            else:
                require(row['dispatches'] > dispatches, 'Mixed work did not dispatch inside its phase')
                verify_sequential_timings(timings, label['at_ms'], row['at_ms'],
                                          'OPEN batch timing exceeds its sequential phase window')
            dispatches, previous_end = row['dispatches'], row['end_ms']
    end = raw.take('open-end', app)
    open_state(end, 1, baseline)
    verify_open_end_clock(end, previous_end, final['at_ms'])
    elapsed = end['end_ms'] - start
    require(elapsed >= count * 1000 and elapsed == final['elapsed_ms'] and values(end, ('rounds', 'batches', 'dispatches')) ==
            (final['completed'], len(batches), dispatches), 'Measured single OPEN span differs from the requested run')
    row = raw.take('root-settled', app)
    require(values(row, ('lifecycle', 'application', 'root_settled', 'tokens', 'accepted', 'consumed')) ==
            (0, 1, 1, 1, 8 * len(batches) + 1, 8 * len(batches) + 1), 'Root did not settle while token was retained')
    verify_finished(raw, app, 8 * len(batches) + 1)
    destroyed = raw.take('destroyed', app)
    verify_os_baseline(os_baseline, destroyed)
    return waits, batches, elapsed



def prepare_executable(executable, *, immutable_supply):
    if not os.access(executable, os.X_OK):
        require(not immutable_supply, 'Host needs execute permission on immutable supply')
        # Artifact transport can drop the execute bits from the verified Host.
        executable.chmod(executable.stat().st_mode | 0o111)


def check_workload(scope, mode, count, phase_ms, development_profile):
    require(type(count) is int and count > 0, 'Invalid workload count')
    if development_profile is not None:
        require(scope == 'development' and development_profile in DEVELOPMENT_PROFILES,
                'Expected a development workload')
        lifecycle, mixed = ci_profiles.workloads(development_profile)
        require(phase_ms == 0 and count == {'lifecycle': lifecycle, 'mixed': mixed}.get(mode),
                'Workload differs from the development profile')
        return
    minimum = PLATFORM_LIMITS if scope == 'platform' else MODE_LIMITS
    require(scope in ('local', 'platform', 'sensitivity') and mode in minimum, 'Invalid workload scope and mode')
    require(scope == 'sensitivity' or (count >= minimum[mode] and (mode != 'soak' or phase_ms == 10000)),
            'Workload is below the selected minimum')


def run_host(args, *, immutable_supply=False):
    profile = getattr(args, 'development_profile', None)
    require(sum((args.short, args.platform, profile is not None)) <= 1, 'Conflicting workload scopes')
    scope = 'sensitivity' if args.short else 'platform' if args.platform else 'local'
    if profile:
        scope = 'development'
    phase_ms = args.phase_ms if args.mode == 'soak' else 0
    count = args.count
    check_workload(scope, args.mode, count, phase_ms, profile)
    selection = args.producer.resolve(strict=True)
    producer = json.loads(selection.read_bytes())
    consume_scoped_identity(producer, {}, args.controlled_probe)
    if (producer['schema'], producer['status'], producer['host']['os'],
            producer['host_artifact']['audit']['status']) != ('qaplet-node-endurance-build.v1', 'pass', 'Linux', 'pass'):
        raise ValueError('A successful Ubuntu portable Host build is required')
    verify_endurance_source(producer)
    host = require_identity(selection.parent / (HOST + '.com'), producer['host_artifact'])
    fixture = require_identity(selection.parent / FIXTURE.name, producer['fixture'])
    source = require_identity(selection.parent / SOURCE.name, producer['host_source'])
    loader = identity(args.loader.resolve(strict=True)) if args.loader else None
    measured = measured_host()
    darwin = measured['os'] == 'Darwin'
    manifest = identity(args.loader_manifest.resolve(strict=True)) if args.loader_manifest else None
    if darwin:
        require(args.mode in PLATFORM_LIMITS, 'Darwin supports lifecycle and mixed platform evidence')
        darwin_loader_route({'host': measured, 'loader': loader, 'loader_manifest': manifest}, Path,
                            controlled_probe=args.controlled_probe)
    else:
        require(manifest is None, 'Only Darwin workloads select a loader manifest')
        # A short sensitivity run may use a native Linux test script without an APE loader.
        if measured['os'] != 'Linux' or loader or not args.short:
            authority = producer
            if measured['os'] == 'Linux' and measured['execution_arch'] == 'aarch64' and measured['page_size'] == 65536:
                # CI stages Ubuntu originals beside the transported endurance directory.
                sdk = selection.parent.parent / 'sdk/build.json'
                if not sdk.is_file():
                    sdk = Path(producer['supplier']['path'])
                require_identity(sdk, producer['supplier'])
                authority = read_json(sdk)
            loader_route({'host': measured, 'loader': loader}, authority, Path,
                         controlled_probe=args.controlled_probe)
    directory = args.output_dir.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    seed = directory / 'input.bin'
    seed.write_bytes(DATA)
    argv = [*([loader['path']] if loader else []), host['path'], 'path=' + fixture['path'], 'path=' + host['path'],
            loader['path'] if loader else '-', args.mode, str(count), str(phase_ms)]
    report = dict(schema='qaplet-node-endurance-run.v1', status='running', scope=scope,
                  supplier=producer['supplier'], handoff=producer['handoff'], archive=producer['archive'],
                  source=producer['source'], recipe=producer['recipe'], sdk=producer['sdk'], cli=producer['cli'],
                  producer=identity(selection), host_artifact=host, host_source=source, fixture=fixture, loader=loader,
                  driver=identity(Path(__file__)), host=measured, mode=args.mode, requested=count, phase_ms=phase_ms,
                  argv=argv, input=identity(seed), cwd=str(directory))
    if darwin:
        report['loader_manifest'] = manifest
    if profile:
        report.update(validation_profile=profile, policy_version=ci_profiles.VERSION)
    report['input_lock'] = producer['input_lock']
    if args.controlled_probe:
        report.update(controlled_probe=True)
    driver_copy = directory / 'run-driver.py'
    driver_copy.write_bytes(Path(__file__).read_bytes())
    report['driver_snapshot'] = require_identity(driver_copy, report['driver'])
    write_json(directory / 'started.json', report)
    try:
        if immutable_supply:
            report['started_capture'] = identity(directory / 'started.json')
        executable = Path(host['path'])
        if os.name != 'nt':
            prepare_executable(executable, immutable_supply=immutable_supply)
        # Short workloads can finish before the external sampler attaches.
        # Supervise the process tree and verify the Host's per-cycle OS observations.
        if darwin or profile:
            start = time.monotonic()
            command = supervised(argv, directory / 'command', args.timeout, os.environ.copy(), 65536,
                                 stdio='regular-files', cwd=directory)
            command['elapsed_seconds'] = time.monotonic() - start
            passed = darwin_command_passed(command) if darwin else development_command_passed(command, measured['os'])
        else:
            command = observe_command(argv, directory, directory / 'command', args.timeout, args.interval,
                                      target_progress=directory / 'progress.ndjson')
            passed = command['exit_code'] == 0 and not command['timed_out']
        report['command'] = command
        for item in (report['producer'], host, source, fixture, loader, manifest, report['input']):
            if item:
                require_identity(Path(item['path']), item)
        captured = dict(barriers=directory / 'barriers.ndjson', progress=directory / 'progress.ndjson',
                        stdout=Path(command['stdout_log']), stderr=Path(command['stderr_log']),
                        output=directory / 'output.bin')
        if not darwin and not profile:
            captured.update(samples=Path(command['samples_log']),
                            native_samples=directory / 'command/windows-native-samples.ndjson')
        report['raw'] = {name: identity(path) if path.is_file() else None for name, path in captured.items()}
        if immutable_supply:
            require_identity(directory / 'started.json', report['started_capture'])
        report['status'] = 'observed' if passed else 'fail'
    finally:
        write_json(directory / 'report.json', report)
    print(report['status'], directory / 'report.json')
    return report['status'] != 'observed'



def verify_logs(barriers_path, progress_path, stdout_path, mode, count, phase_ms, native_os):
    """Replay the same Host protocol from native or sealed full-system guest originals."""
    darwin = native_os == 'Darwin'
    require(not darwin or mode in PLATFORM_LIMITS, 'Darwin supports lifecycle and mixed platform evidence')
    progress = ndjson(progress_path)
    require(len(progress) >= 2 and values(progress[0], ('type', 'phase', 'application_id', 'completed')) ==
            ('ready', mode, 0, 0), 'Missing Host ready observation')
    ready, final = progress[0], progress[-1]
    require(values(final, ('type', 'phase', 'application_id')) ==
            ('final', 'complete', 4 if mode == 'soak' else 0), 'Missing Host final observation')
    require(all(type(item) is int and item > 0 for item in values(ready, PROCESS)) and
            all(values(row, PROCESS) == values(ready, PROCESS) and type(row['requested']) is int and
                row['requested'] == count and type(row['completed']) is int for row in progress),
            'Host process, owner, or requested count changed')
    clocks = [row['at_ms'] for row in progress]
    require(all(type(clock) is int and clock >= 0 for clock in clocks) and clocks == sorted(clocks),
            'Invalid or regressing Host monotonic clocks')
    raw = Barriers(ndjson(barriers_path), ready, final['at_ms'])
    batches, cycle_timings, warmup = [], [], []
    for i in range(3):
        cycle, row, timing = verify_cycle(raw, i + 1, i + 1, 'warmup', 3 if mode == 'lifecycle' else i)
        warmup.append(cycle)
        cycle_timings.append(timing)
        if row:
            batches.append(row)
    baseline = raw.take('os-baseline')
    source = {'Linux': '/proc/self/fd+/proc/self/task', 'Windows': 'GetProcessHandleCount+Toolhelp32Threads',
              'Darwin': DARWIN_RESOURCE_SOURCE}
    require(native_os in source and baseline['source'] == source[native_os] and
            all(type(item) is int and item > 0 for item in values(baseline, ('handles', 'threads'))),
            'Missing native post-warmup resource baseline')
    waits, measured = [], []
    if mode == 'soak':
        opening = raw.peek()['at_ms']
        completed_end, _ = verify_sequential_timings(cycle_timings, ready['at_ms'], opening,
                                                       'OPEN setup cycle timing exceeds its sequential window')
        waits, open_batches, measured_ms = verify_open(raw, final, phase_ms, count, progress[1:-1], baseline,
                                                         completed_end)
        batches.extend(open_batches)
        measured = open_batches[3:]
    else:
        require(final['completed'] == count, 'Incorrect number of actual destroyed applications')
        expected_progress = list(range(100, count + 1, 100))
        require([row['completed'] for row in progress[1:-1]] == expected_progress and
                all(values(row, ('type', 'phase', 'application_id')) == ('progress', mode, 0)
                    for row in progress[1:-1]), 'Missing or extra measured cycle progress')
        for i in range(count):
            cycle, row, timing = verify_cycle(raw, i + 4, i + 1, 'measured', 3 if mode == 'lifecycle' else i % 3, baseline)
            cycle_timings.append(timing)
            if row:
                batches.append(row)
            measured.append(cycle)
        checkpoints = [(3 + row['completed'], row['at_ms'], row['elapsed_ms']) for row in progress[1:]]
    raw.end()
    progress_times = [row['elapsed_ms'] for row in progress]
    require(all(type(row['elapsed_ms']) is int and 0 <= row['elapsed_ms'] <= row['at_ms'] - ready['at_ms']
                for row in progress) and progress_times == sorted(progress_times),
            'Progress elapsed clocks disagree with the Host monotonic span')
    if mode != 'soak':
        verify_cycle_timings(cycle_timings, ready['at_ms'], checkpoints)
        # The final Host stopwatch also includes warmup and baseline setup.
        measured_ms = sum(row['elapsed_ms'] for row in measured)
    require(stdout_path.read_bytes() == b'stdio\n' * len(batches), 'STDOUT differs from acknowledged native writes')
    result = dict(mode=mode, count=len(measured), measured_ms=measured_ms, batches=len(batches),
                  workloads={phase: sum(row['phase'] == phase for row in batches) for phase in OUTCOMES},
                  latency_ms={stat: function(row['elapsed_ms'] for row in measured)
                              for stat, function in (('minimum', min), ('maximum', max))},
                  resource_baseline=baseline, idle_waits=waits, ready=ready, final=final)
    if mode != 'soak':
        result.update(warmup_count=len(warmup), warmup_ms=sum(row['elapsed_ms'] for row in warmup),
                      measured_workloads={phase: sum(row['phase'] == phase for row in batches[len(warmup):])
                                          for phase in OUTCOMES})
    if darwin:
        result['native_observations'] = verify_darwin_samples(warmup, baseline, measured, ready)
    return result


def verify_outer_elapsed(result, outer_ms, *, rounding_ms):
    measured_ms = result['final']['elapsed_ms']
    span_ms = result['final']['at_ms'] - result['ready']['at_ms']
    require(type(measured_ms) is int and 0 <= measured_ms <= span_ms,
            'Reported workload duration exceeds the Host monotonic span')
    require(math.isfinite(outer_ms) and 0 <= outer_ms and span_ms <= outer_ms + rounding_ms,
            'Host monotonic span exceeds the outer observation')


def inspect_idle_samples(command, waits, ready, allow_short):
    sampled = ndjson(Path(command['samples_log']))
    if command['native_samples_log']:
        native = ndjson(Path(command['native_samples_log']))
        require([dict((k, v) for k, v in row.items() if k != 'progress') for row in sampled] == native,
                'Windows observations differ from the collected native originals')
    active = [row for row in sampled if 'resources' in row]
    # The first sample after native ready provides an upper bound on ready
    # relative to the Python observer start. A sample inside both possible
    # ends of a wait interval remains inside under any alignment in that range.
    upper_ready_seconds = active[0]['elapsed_seconds']
    matches = []
    for wait in waits:
        lower = (wait['start_ms'] - ready['at_ms']) / 1000 + upper_ready_seconds + .050
        upper = (wait['end_ms'] - ready['at_ms']) / 1000 - .050
        inside = [row for row in active if lower < row['elapsed_seconds'] < upper]
        evidence = []
        for row in inside:
            for thread in row['resources']['thread_waits']:
                if thread['tid'] != ready['owner_thread_id'] or thread['state'] not in ('Wait', 'S', 'D'):
                    continue
                reason = thread.get('wait_reason') or thread.get('wchan')
                if reason and reason != '0':
                    evidence.append(dict(elapsed_seconds=row['elapsed_seconds'], reason=reason))
        matches.append(dict(round=wait['round'], samples=evidence))
    if not allow_short:
        require(all(row['samples'] for row in matches), 'A full idle window lacked an independent native owner wait sample')
    return matches


def path_resolver(maps):
    prefixes = []
    for argument in maps:
        old, separator, new = argument.partition('=')
        require(separator and old and new, 'Expected --path-map RECORDED=LOCAL')
        prefixes.append((old.replace('\\', '/').rstrip('/'), Path(new)))
    prefixes.sort(key=lambda row: len(row[0]), reverse=True)

    def resolve(name):
        normalized = name.replace('\\', '/')
        for prefix, target in prefixes:
            if normalized == prefix or normalized.startswith(prefix + '/'):
                return target / normalized[len(prefix):].lstrip('/')
        return Path(name)

    return resolve


def selected_file(record, resolve):
    path = resolve(record['path'])
    require_identity(path, record)
    return path


def verify_darwin_bundle(bundle, *, controlled_probe):
    require(values(bundle, ('schema_version', 'report_kind', 'operation', 'status')) ==
            (1, 'ape-loaders', 'build', 'pass'), 'A passing native loader build manifest is required')
    require(bundle.get('controlled_probe', False) is controlled_probe, 'Darwin loader probe scope differs')
    locked = consume_identity(bundle, {}, 'probe' if controlled_probe else 'build')
    check_loader_bundle(bundle, locked)


def darwin_loader_route(receipt, resolve, *, controlled_probe=False):
    host = receipt['host']
    arch = host['execution_arch']
    target = {'x86_64': 'darwin-x64', 'aarch64': 'darwin-arm64'}.get(arch)
    require(target, 'Unsupported native Darwin architecture')
    require_native_host(host, target)
    loader, manifest = receipt.get('loader'), receipt.get('loader_manifest')
    require(loader and manifest, 'Darwin requires explicit Mach-O loader and audited loader manifest')
    bundle = read_json(selected_file(manifest, resolve))
    verify_darwin_bundle(bundle, controlled_probe=controlled_probe)
    expected, = [row for row in bundle['helpers'] if (row['os'], row['arch']) == ('Darwin', arch)]
    path = selected_file(loader, resolve)
    require(values(loader, ('sha256', 'size_bytes')) == values(expected, ('sha256', 'size_bytes')),
            'Native Darwin loader differs from the audited bundle')
    if arch == 'aarch64':
        require(macho_facts(path) == expected['inspection'], 'Mach-O ARM64 loader audit differs from actual bytes')
    return [loader['path']], expected['origin']


def development_command_passed(command, system):
    if command['supervisor_reason'] is not None or command['timed_out'] is not False or command['exit_code'] != 0:
        return False
    cleanup = command['supervisor_cleanup']
    if system == 'Windows':
        retired = (cleanup['scope'] == 'owned non-breakaway Job' and cleanup['created_suspended'] is True and
                   cleanup['assigned_before_resume'] is True and cleanup['active_processes'] == 0)
    else:
        retired = (system == 'Linux' and cleanup['scope'] == 'owned POSIX process group' and
                   cleanup['live_group_members_after'] == 0 and cleanup['escaped_sessions_claimed'] is False)
    return (retired and cleanup['complete'] is True and type(cleanup['retained_processes_before_cleanup']) is int and
            cleanup['retained_processes_before_cleanup'] == 0 and
            command['parent_fstat_regular'] == [True] * 3 and command['capture']['truncated'] is False)


def darwin_command_passed(command):
    cleanup = command.get('supervisor_cleanup', {})
    return (command['exit_code'] == 0 and command['timed_out'] is False and
            command['supervisor_reason'] is None and cleanup.get('complete') is True and
            type(cleanup.get('retained_processes_before_cleanup')) is int and
            type(cleanup.get('live_group_members_after')) is int and
            cleanup.get('retained_processes_before_cleanup') == cleanup.get('live_group_members_after') == 0 and
            cleanup.get('group_sigkill_sent') is False and cleanup.get('group_signal_errno') is None)


def verify_darwin_command(command, resolve):
    require(darwin_command_passed(command), 'Darwin launch failed or required supervisor intervention')
    cleanup = command['supervisor_cleanup']
    require(cleanup['scope'] == 'owned POSIX process group' and cleanup['escaped_sessions_claimed'] is False and
            command['parent_fstat_regular'] == [True] * 3 and command['capture']['truncated'] is False,
            'Darwin supervision scope or stdio capture differs from the native workload contract')
    group = cleanup['darwin_group']
    root = command['cwd'].replace('\\', '/').rstrip('/') + '/command-capture/'
    for phase in ('before', 'after'):
        sample = group[phase]
        require(values(sample, ('argv', 'exit_code')) == (list(DARWIN_PS), 0),
                'Darwin process-group observation did not execute its native command')
        streams = {}
        for stream in ('stdout', 'stderr'):
            log = sample['logs'][stream]
            require(log['path'].replace('\\', '/') == root + f'group-{phase}.{stream}.log',
                    'Darwin process-group original is outside its capture')
            streams[stream] = selected_file(log, resolve).read_bytes()
        require(not streams['stderr'] and
                darwin_group_state(streams['stdout'], command['pid'], group['runner_pid']) == (True, 0),
                'Darwin process-group originals do not establish native exit')


def loader_route(receipt, supplier, resolve, *, controlled_probe=False):
    host = receipt['host']
    system, arch, page = values(host, ('os', 'execution_arch', 'page_size'))
    require(host['execution_mode'] == 'native' and host['kernel'] and type(page) is int and
            page > 0 and page & (page - 1) == 0, 'Missing native OS, kernel, architecture or page facts')
    require(system in ('Linux', 'Windows', 'Darwin') and arch in ('x86_64', 'aarch64'),
            'Host is outside the supported native evidence scope')
    locked = consume_identity(supplier, {}, 'probe' if controlled_probe else 'build')
    if system == 'Darwin':
        return darwin_loader_route(receipt, resolve, controlled_probe=controlled_probe)
    if system == 'Windows':
        require(arch == 'x86_64' and receipt['loader'] is None, 'Windows x64 must launch the supplied PE directly')
        return [], 'Windows PE CreateProcess'
    require(receipt['loader'] is not None, 'The native Linux loader must be selected explicitly')
    loader = receipt['loader']
    selected_file(loader, resolve)
    name = f'ape-{arch}.elf'
    official = loader_inputs(locked.component('cosmocc'))['bin/' + name]
    if arch == 'aarch64' and page == 65536:
        portable = supplier['portable_helpers']
        check_portable_helper(portable, locked)
        expected, origin = portable['loader'], 'SDK 64 KiB compatible loader'
    else:
        expected, origin = official, 'official cosmocc loader'
    require(values(loader, ('sha256', 'size_bytes')) == values(expected, ('sha256', 'size_bytes')),
            'Native loader differs from its lock')
    state = 'pinned' if not controlled_probe and locked.value['lock_state'] == 'pinned' else 'selected'
    return [loader['path']], f'{state} {origin}'


def verify_application_loader(report, supplier, loader, manifest):
    """Apply the native endurance loader contract to a controlled CLI consumer."""
    require(supplier.get('controlled_probe') is True and report.get('controlled_probe') is True,
            'Controlled application and SDK required')
    if manifest:
        require(report['host']['os'] == 'Darwin', 'Only Darwin selects a separate Mach-O manifest')
        report['loader_manifest'] = identity(manifest)
    receipt = dict(host=report['host'], loader=identity(loader) if loader else None,
                   loader_manifest=report.get('loader_manifest'))
    _, report['loader_route'] = loader_route(receipt, supplier, Path, controlled_probe=True)
    if loader:
        report['loader'] = receipt['loader']



def inspect_run(run_path, resolve, allow_short=False, expected_source=None, expected_handoff=None, *,
                historical_driver=None, controlled_probe=False, development_profile=None):
    receipt = read_json(run_path)
    require(receipt.get('controlled_probe', False) is controlled_probe, 'Endurance run scope differs')
    require(values(receipt, ('schema', 'status')) == ('qaplet-node-endurance-run.v1', 'observed'),
            'Incomplete or failed workload')
    short = receipt['scope'] == 'sensitivity'
    require(not short or allow_short, 'Sensitivity does not qualify as a full workload')
    require(receipt.get('validation_profile') == development_profile and
            (development_profile is None or (not allow_short and receipt.get('policy_version') == ci_profiles.VERSION)),
            'Endurance development profile differs')
    mode, count, phase_ms = values(receipt, ('mode', 'requested', 'phase_ms'))
    check_workload(receipt['scope'], mode, count, phase_ms, development_profile)
    command = receipt['command'].copy()
    require(command['argv'] == receipt['argv'] and command['cwd'] == receipt['cwd'],
            'Workload launch differs from the selected command')
    darwin = receipt['host']['os'] == 'Darwin'
    sampled = not darwin and development_profile is None
    if darwin:
        require(mode in PLATFORM_LIMITS and phase_ms == 0, 'Invalid Darwin platform workload')
        verify_darwin_command(command, resolve)
    elif development_profile:
        require(development_command_passed(command, receipt['host']['os']),
                'Development launch failed or required supervisor intervention')
    else:
        require(values(command, ('exit_code', 'timed_out', 'supervisor_terminated', 'sampler_exit_code')) ==
                (0, False, False, 0),
            'Workload launch failed or required supervisor intervention')
    producer_path = selected_file(receipt['producer'], resolve)
    producer = read_json(producer_path)
    driver = receipt.get('driver_snapshot') or historical_driver
    driver_path = selected_file(driver, resolve) if driver else producer_path.parent / 'run-driver.py'
    require_identity(driver_path, receipt['driver'])
    handoff = read_json(selected_file(receipt['handoff'], resolve))
    supplier = read_json(selected_file(receipt['supplier'], resolve))
    require(all(row.get('controlled_probe', False) is controlled_probe for row in (producer, supplier, handoff)),
            'Endurance input scope differs')
    if not controlled_probe and (supplier['input_lock'].get('validation_scope') or 'input_lock' in producer):
        require(receipt.get('input_lock') == producer.get('input_lock') == supplier['input_lock'],
                'Endurance validation identity differs')
    if controlled_probe:
        require(receipt['input_lock'] == producer['input_lock'] == supplier['input_lock'] and
                receipt['handoff'] == producer['handoff'] and receipt['supplier'] == producer['supplier'],
                'Controlled endurance lineage differs')
        handoff = probe_inputs(handoff, supplier, receipt['supplier'], receipt['archive'])
        require(producer['cli'] == handoff['primary_artifacts'][0], 'Controlled CLI differs from the SDK')
    for label in ('source', 'recipe', 'sdk'):
        require(receipt[label] == producer[label] == handoff[label], f'Mismatched supplied {label} identity')
    require(supplier['sdk_recipe']['git_commit'] == receipt['source'] and
            supplier['sdk_recipe']['sha256'] == receipt['recipe'], 'Supplier recipe mismatch')
    expected = ('qaplet-node-endurance-build.v1', 'pass', 'Linux', 'pass')
    require((producer['schema'], producer['status'], producer['host']['os'],
             producer['host_artifact']['audit']['status']) == expected and handoff['status'] == 'pass',
            'Missing audited Ubuntu supply')
    verify_endurance_source(producer)
    for label, expected_input in (('archive', handoff['archive']), ('cli', producer['cli']),
                                  ('host_artifact', producer['host_artifact']), ('host_source', producer['host_source']),
                                  ('fixture', producer['fixture']), ('supplier', handoff['supplier'])):
        actual = receipt[label]
        require(values(actual, ('sha256', 'size_bytes')) == values(expected_input, ('sha256', 'size_bytes')),
                f'{label} differs from the selected supply')
        selected_file(actual, resolve)
    if expected_source:
        require(receipt['source'] == expected_source, 'Receipt differs from the selected product source')
    if expected_handoff:
        require(receipt['handoff']['sha256'] == expected_handoff, 'Receipt differs from the selected #42 handoff')
    launcher, route = loader_route(receipt, supplier, resolve, controlled_probe=controlled_probe)
    artifact, fixture = (receipt[key]['path'] for key in ('host_artifact', 'fixture'))
    expected_argv = [*launcher, artifact, 'path=' + fixture, 'path=' + artifact,
                     launcher[0] if launcher else '-', mode, str(count), str(phase_ms)]
    require(command['argv'] == expected_argv, 'Native command does not match the selected loader and Host bytes')
    require(selected_file(receipt['input'], resolve).read_bytes() == DATA, 'Wrong fixed binary seed')
    records = receipt['raw']
    raw = {name: selected_file(record, resolve) if record else None for name, record in records.items()}
    logs = [('stdout_log', 'stdout'), ('stderr_log', 'stderr')]
    if sampled:
        logs += [('samples_log', 'samples'), ('native_samples_log', 'native_samples'), ('progress_log', 'progress')]
    for field, name in logs:
        require(command[field] == (records[name]['path'] if records[name] else None), f'Mismatched raw {name} path')
        command[field] = str(raw[name]) if raw[name] else None
    require(raw['stderr'].read_bytes() == b'', 'Unexpected product stderr')
    if mode != 'lifecycle':
        expected_output = b'' if mode == 'mixed' and count % 3 == 0 else DATA
        require(raw['output'] and raw['output'].read_bytes() == expected_output,
                'Final output differs from the final file workload')
    result = verify_logs(raw['barriers'], raw['progress'], raw['stdout'], mode, count, phase_ms, receipt['host']['os'])
    observer_seconds = command['elapsed_seconds']
    process_seconds = command['process_elapsed_seconds'] if sampled else observer_seconds
    require(all(type(seconds) in (int, float) and math.isfinite(seconds) for seconds in (process_seconds, observer_seconds))
            and 0 < process_seconds <= observer_seconds, 'Invalid supervisor monotonic clock observations')
    verify_outer_elapsed(result, process_seconds * 1000, rounding_ms=1)
    target_pid = command['target_pid'] if sampled else command['pid']
    require(result['ready']['process_id'] == command['pid'] == target_pid,
            'The sampled process identity differs from the actual native Host')
    if mode == 'soak':
        validate_duration(command, result['final'], count)
        result['native_observations'] = sample_summary(command)
        result['native_idle_samples'] = inspect_idle_samples(command, result['idle_waits'], result['ready'], short)
    elif sampled and not short and mode == 'mixed':
        result['native_observations'] = sample_summary(command)
    if development_profile:
        result.update(validation_profile=development_profile, policy_version=ci_profiles.VERSION, release_ready=False)
    result.update(status='pass', scope=receipt['scope'], source=receipt['source'], recipe=receipt['recipe'],
                  sdk=receipt['sdk'], host=receipt['host'], producer=receipt['producer'], loader_route=route,
                  run=identity(run_path))
    if 'input_lock' in receipt:
        result.update(input_lock=receipt['input_lock'], release_ready=False)
    if controlled_probe:
        result.update(controlled_probe=True)
    return result


def verify_run(args):
    require(not args.report.exists(), 'Verification report path already exists')
    result = inspect_run(args.run, path_resolver(args.path_map), args.allow_short,
                         args.expect_source, args.expect_handoff, controlled_probe=args.controlled_probe,
                         development_profile=args.development_profile)
    write_json(args.report, result)
    print(result['status'], args.report)
    return 0


def verify_local_full(args):
    require(not args.report.exists(), 'Verification report path already exists')
    require(len(args.run) == 4 and len({path.resolve() for path in args.run}) == 4,
            'Select four independent original workloads')
    resolve = path_resolver(args.path_map)
    workloads = [inspect_run(path, resolve, False, args.expect_source, args.expect_handoff) for path in args.run]
    expected = {(system, mode) for system in ('Linux', 'Windows') for mode in ('mixed', 'soak')}
    require({(row['host']['os'], row['mode']) for row in workloads} == expected and
            all(row['scope'] == 'local' and row['host']['execution_arch'] == 'x86_64'
                and row['host']['execution_mode'] == 'native' for row in workloads),
            'Select native Linux and Windows x64 mixed and OPEN receipts')
    require(len({row['producer']['sha256'] for row in workloads}) == 1,
            'The four workloads consumed different Ubuntu Host supplies')
    write_json(args.report, {'status': 'pass', 'scope': 'local Linux and Windows Full workloads',
                             'source': args.expect_source, 'handoff_sha256': args.expect_handoff,
                             'formal_ci': None, 'workloads': workloads})
    print('pass', args.report)
    return 0



def run_cleanup_boundaries(args):
    """Compare the stock CLI and a separately audited retained-native probe."""
    handoff = read_json(args.handoff)
    build_receipt = read_json(args.controlled_build)
    supplier = read_json(args.supplier)
    require_identity(args.supplier, handoff['supplier'])
    require(handoff['status'] == 'pass' and build_receipt['sdk_recipe']['git_commit'] == handoff['source'] and
            build_receipt['sdk_recipe']['sha256'] == handoff['recipe'] and build_receipt['sdk'] == supplier['sdk'],
            'The controlled CLI must use the selected product and sealed SDK')
    require_identity(args.cli, next(row for row in handoff['primary_artifacts'] if row['path'].endswith('qaplet.com')))
    audited = next(row for row in build_receipt['artifacts'] if row['path'].endswith('qaplet-node-cli-stdio-probe.com'))
    require(audited['audit']['status'] == 'pass', 'Controlled CLI is missing its portable audit')
    require_identity(args.probe, audited)
    fixture_member = next(row for row in supplier['package']['members'] if row['file'] == 'sdk/node-stdio/cleanup.mjs')
    require_identity(args.fixture, fixture_member)
    measured = host_facts()
    loader = identity(args.loader.resolve(strict=True)) if args.loader else None
    launcher, route = loader_route({'host': measured, 'loader': loader}, supplier, Path)
    directory = args.output_dir.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    report = dict(schema='qaplet-node-endurance-cleanup.v1', status='running', host=measured,
                  source=handoff['source'], recipe=handoff['recipe'], sdk=handoff['sdk'],
                  handoff=identity(args.handoff), controlled_build=identity(args.controlled_build),
                  supplier=identity(args.supplier), loader=loader, route=route,
                  original_cli=identity(args.cli), controlled_cli=identity(args.probe),
                  fixture=identity(args.fixture), cases=[])
    write_json(directory / 'started.json', report)
    try:
        for code in (0, 17):
            for mode, binary in (('ordinary', args.cli), ('budget', args.probe)):
                report['cases'].append(run_cli_cleanup(directory / f'{mode}-{code}', binary.resolve(),
                                                       args.fixture.resolve(), launcher, mode, code, args.timeout))
        if measured['os'] == 'Windows':
            report['cases'].append(run_cli_cleanup(directory / 'sync-pipe-17', args.probe.resolve(),
                                                   args.fixture.resolve(), launcher, 'sync-pipe', 17, args.timeout))
        report['status'] = 'pass' if all(row['status'] == 'pass' for row in report['cases']) else 'fail'
    finally:
        write_json(directory / 'report.json', report)
    print(report['status'], directory / 'report.json')
    return report['status'] != 'pass'



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    producer = sub.add_parser('build')
    for name in ('handoff', 'supplier', 'archive', 'output-dir'):
        producer.add_argument('--' + name, type=Path, required=True)
    consumer = sub.add_parser('run')
    consumer.add_argument('--producer', type=Path, required=True)
    consumer.add_argument('--loader', type=Path)
    consumer.add_argument('--loader-manifest', type=Path, help='Audited startup loader manifest for native Darwin')
    consumer.add_argument('--output-dir', type=Path, required=True)
    consumer.add_argument('--mode', choices=MODE_LIMITS, required=True)
    consumer.add_argument('--count', type=int, required=True, help='Measured cycles, or minimum OPEN seconds')
    consumer.add_argument('--phase-ms', type=int, default=10000)
    scope = consumer.add_mutually_exclusive_group()
    scope.add_argument('--short', action='store_true')
    scope.add_argument('--platform', action='store_true', help='Apply the per-native-target lifecycle or mixed minimum')
    scope.add_argument('--development-profile', choices=DEVELOPMENT_PROFILES, help='Require the exact CI cycle count')
    consumer.add_argument('--timeout', type=float, default=4800)
    consumer.add_argument('--interval', type=float, default=1.0)
    evaluator = sub.add_parser('verify-run')
    for command in (producer, consumer, evaluator):
        command.add_argument('--controlled-probe', action='store_true',
                             help='Use the selected SDK and its frozen dev.py workflow, never Local Full')
    evaluator.add_argument('--run', type=Path, required=True)
    evaluator.add_argument('--report', type=Path, required=True)
    expected = evaluator.add_mutually_exclusive_group()
    expected.add_argument('--allow-short', action='store_true')
    expected.add_argument('--development-profile', choices=DEVELOPMENT_PROFILES,
                          help='Require this development profile from the selected CI plan')
    evaluator.add_argument('--expect-source')
    evaluator.add_argument('--expect-handoff')
    evaluator.add_argument('--path-map', action='append', default=[])
    local = sub.add_parser('verify-local-full')
    local.add_argument('--run', type=Path, action='append', required=True)
    local.add_argument('--report', type=Path, required=True)
    local.add_argument('--expect-source', required=True)
    local.add_argument('--expect-handoff', required=True)
    local.add_argument('--path-map', action='append', default=[])
    cleanup = sub.add_parser('run-cleanup-boundaries')
    for name in ('handoff', 'supplier', 'controlled-build', 'cli', 'probe', 'fixture', 'output-dir'):
        cleanup.add_argument('--' + name, type=Path, required=True)
    cleanup.add_argument('--loader', type=Path)
    cleanup.add_argument('--timeout', type=float, default=45)
    args = parser.parse_args()
    return {'build': build, 'run': run_host, 'verify-run': verify_run,
            'verify-local-full': verify_local_full, 'run-cleanup-boundaries': run_cleanup_boundaries}[args.command](args)



if __name__ == '__main__':
    raise SystemExit(main())
