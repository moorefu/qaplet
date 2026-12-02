# SPDX-License-Identifier: MIT
"""Run and replay the original #13 public CJS file mutation contract."""
from datetime import datetime
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import subprocess
from threading import Event, Thread
import time

from core_gate import interval
from foundation import now
from m3_checkpoint_c import (ROOT, checked_sdk, fingerprint, host_logs, record_path, require,
                             selected_file, verify_host, verify_receipt_lineage)
from m3_package_cli import preflight_capture
from m3_signals_cli import stage_oracle, verify_oracle
from node_buffer_acceptance import NODE_ENVIRONMENT_VARIABLES, node_environment
import node_oracle
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'package-cache-files'
CASE = '13-cache-files'
CASES = (CASE,)
SIDES = ('product', 'oracle')
ORIGINAL = 'scripts/node_package_cache_mutation.py'
FIXTURE = 'tests/fixtures/node-package/cache-files-driver.cjs'
CLI = 'sdk/artifacts/qaplet.com'
ENTRY = 'entry.cjs'
TIMEOUT = 30
LIMIT = 65536
STDIO = {'stdio': 'regular-files'}
INITIAL = {
    'package.json': b'{}',
    'node_modules/cached/package.json': b'{"exports":"./a.cjs"}',
    'node_modules/cached/a.cjs': b'module.exports={value:60};',
    'priority.js': b'module.exports={value:61,ordinal:globalThis.priorityRuns=(globalThis.priorityRuns||0)+1};',
}
CREATED = b'module.exports={value:62};'
PHASES = (
    ('ready', 'node_modules/cached/a.cjs', 'priority', 'done'),
    ('ready2', 'priority.js', None, 'done2'),
)


def checkout():
    env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
    commit = subprocess.check_output(['git', 'rev-parse', '--verify', 'HEAD'], cwd=ROOT, env=env, text=True).strip()
    dirty = subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'],
                                    cwd=ROOT, env=env, text=True)
    return {'commit': commit, 'working_tree_dirty': bool(dirty)}


def publish(path, data):
    with path.open('xb') as stream:
        stream.write(data)


def await_ready(path, stop):
    end = time.monotonic() + TIMEOUT
    while not stop.is_set() and time.monotonic() < end:
        try:
            if path.read_bytes() == b'ready':
                return
        except (FileNotFoundError, PermissionError):
            pass
        stop.wait(.005)
    raise ValueError('Child did not publish bootstrap marker: ' + path.name)


def capture_case(root, side, launcher, driver):
    cwd, history = root / side, root / (side + '-history')
    graph = {**INITIAL, ENTRY: driver}
    for base in (cwd, history / 'before'):
        for name, data in graph.items():
            path = base / name
            path.parent.mkdir(parents=True, exist_ok=True)
            publish(path, data)
    events = []
    errors = []
    stop = Event()

    def observe():
        try:
            for ready, removed, created, done in PHASES:
                await_ready(cwd / ready, stop)
                event = {'ready': ready, 'ready_at': now()}
                target = cwd / removed
                require(target.resolve(strict=True) == target and target.is_relative_to(cwd) and
                        target.read_bytes() == graph[removed], 'Unexpected owned removal target: ' + removed)
                target.unlink()
                require(not os.path.lexists(target), 'File still present after deletion: ' + removed)
                event.update(removed=removed, removed_at=now())
                if created:
                    publish(cwd / created, CREATED)
                    require((cwd / created).read_bytes() == CREATED, 'Created priority file changed')
                    event.update(created=created, created_at=now())
                event.update(done=done, publishing_at=now())
                # Record the completed mutations before allowing the child to continue.
                events.append(event)
                publish(cwd / done, b'done')
        except (OSError, ValueError) as error:
            errors.append(str(error))

    worker = Thread(target=observe)
    worker.start()
    try:
        cmd = node_oracle.supervised([*launcher, str(cwd / ENTRY)], cwd, TIMEOUT, node_environment(),
                                     LIMIT, STDIO['stdio'])
    finally:
        stop.set()
        worker.join()
    journal = history / 'mutations.json'
    publish(journal, (json.dumps(events, indent=2) + '\n').encode())
    return {'command': cmd, 'mutations': identity(journal), 'observer_errors': errors,
            'before': {name: identity(history / 'before' / name) for name in graph},
            'after': {name: identity(cwd / name) for name in final_graph(graph) if (cwd / name).is_file()}}


def final_graph(initial):
    return {**{name: data for name, data in initial.items() if name not in {phase[1] for phase in PHASES}},
            'priority': CREATED, **{phase[0]: b'ready' for phase in PHASES},
            **{phase[3]: b'done' for phase in PHASES}}


def run(args, output, supply, loader, report, lineage, originals):
    product = output / 'qaplet.com'
    shutil.copyfile(supply / CLI, product)
    if loader:
        product.chmod(product.stat().st_mode | 0o111)
    collector = output / Path(__file__).name
    shutil.copyfile(__file__, collector)
    report.update(evidence_directory=str(output), host_logs=host_logs(report['commands']),
                  consumer=checkout(), collector=identity(collector), product=identity(product),
                  oracle=stage_oracle(args, output / 'oracle', report['target'], report['host']),
                  environment={'profile': 'node-sanitized', 'cleared': list(NODE_ENVIRONMENT_VARIABLES)},
                  cases={})
    lock = node_oracle.load(node_oracle.LOCK)
    launch = {'product': [*loader, str(product), 'run', '--compat=node'],
              'oracle': [report['oracle']['executable']['path'], *lock['flags']]}
    driver = (ROOT / FIXTURE).read_bytes()
    for side in SIDES:
        report['cases'][side] = capture_case(output / CASE, side, launch[side], driver)
    results = replay(originals, report, report['lineage'], lineage, report['target'])
    report.update(status=results['ordinary'][CASE]['status'], replay=results)


def strict_json(data):
    def distinct(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'Duplicate package file evidence member: ' + key)
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=distinct)


def read_lane(originals, reference):
    return strict_json(originals.file(reference).read_bytes())


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS, same_actual_leaf, validate_loader, verify_suite_capture_uniqueness

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False, 'Select the original native package cache file lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane['lineage']), originals.file(handoff_ref)),
            'Package cache lane refers to a different supply')
    producer, _ = checked_sdk(originals, handoff)
    check_ci_commit(producer, lane)
    consumer = lane['consumer']
    require(re.fullmatch('[0-9a-f]{40}', consumer['commit']) and consumer['working_tree_dirty'] is False,
            'Package cache lane requires an identified clean consumer checkout')
    if lane['ci'] is not None:
        require(consumer['commit'] == lane['ci']['commit'] == handoff['source']
                and lane['ci']['run_id'] == producer['ci']['run_id'], 'Package cache lane CI identity differs')
    root = record_path(lane['evidence_directory'])
    verify_host(originals, lane, root, record_path(lane['workspace']), target)
    collector = lane['collector']
    selected_file(originals, collector, root / Path(__file__).name)
    require(fingerprint(collector) == fingerprint(identity(__file__)), 'Package cache collector differs')
    audited, = [row for row in producer['artifacts'] if row['name'] == 'qaplet']
    member, = [row for row in producer['package']['members'] if row['file'] == 'qaplet.com']
    image, = handoff['primary_artifacts']
    selected_file(originals, image, record_path(handoff['supplier']['path']).parent.parent / CLI)
    product = lane['product']
    selected_file(originals, product, root / 'qaplet.com')
    require(audited['audit']['status'] == 'pass' and
            fingerprint(product) == fingerprint(image) == fingerprint(audited) == fingerprint(member),
            'Executed product differs from the audited package CLI')
    loader = lane['loader']
    if target == 'win-x64':
        require(loader == {'status': 'not_applicable', 'route': 'Windows PE CreateProcess'}
                and 'loader_manifest' not in lane, 'Package cache files require native Windows PE')
        launch = []
    else:
        validate_loader(originals, target, lane['host'], handoff, loader, lane.get('loader_manifest'))
        launch = [loader['path']]
    recipe = {row['path']: fingerprint(row) for row in producer['sdk_recipe']['files']}
    for name in (ORIGINAL, FIXTURE):
        require(recipe[name] == fingerprint(identity(ROOT / name)), 'Original package cache input changed: ' + name)
    oracle = verify_oracle(originals, lane['oracle'], root / 'oracle', target)
    launchers = {'product': [*launch, product['path'], 'run', '--compat=node'], 'oracle': oracle}
    require(lane['environment'] == {'profile': 'node-sanitized', 'cleared': list(NODE_ENVIRONMENT_VARIABLES)},
            'Package cache Node environment profile differs')
    require(lane['cases'].keys() == set(SIDES), 'Package cache requires separate product and Oracle executions')
    verify_suite_capture_uniqueness(originals, [lane['cases'][side]['command'] for side in SIDES])
    modes = {}
    files = set()
    for side in SIDES:
        try:
            replay_case(originals, lane['cases'][side], root, side, target, launchers[side], files)
            modes[side] = {'status': 'pass'}
        except CASE_REPLAY_ERRORS as error:
            modes[side] = {'status': 'fail', 'reason': str(error)}
    status = 'pass' if all(mode['status'] == 'pass' for mode in modes.values()) else 'fail'
    return {'ordinary': {CASE: {'status': status, 'modes': modes}}}


def replay_case(originals, row, root, side, target, launcher, files):
    from m3_native_matrix import (case_file, check_command, check_invocation, mutation_tree_entries, owned_directory,
                                  verify_differential_execution)

    here = root / CASE
    local_root = originals.path(str(root))
    local = owned_directory(originals, root, local_root, here / side)
    capture = here / (side + '-capture')
    local_capture = owned_directory(originals, root, local_root, capture)
    history = here / (side + '-history')
    local_history = owned_directory(originals, root, local_root, history)

    def leaf(ref, expected, location, limit=LIMIT):
        path = case_file(originals, ref, expected, location, limit=limit, single_link=True)
        info = path.stat()
        physical = info.st_dev, info.st_ino
        require(physical not in files, 'Package cache originals share the same physical file: ' + str(expected))
        files.add(physical)
        return originals.file(ref).read_bytes()

    def graph(which, location, recorded, expected):
        loose = mutation_tree_entries(location)
        directories = {parent.as_posix() + '/' for name in expected for parent in Path(name).parents if parent.parts}
        require(set(loose) == expected.keys() | directories and row[which].keys() == expected.keys(),
                'Package cache file inventory changed: ' + which)
        for name, data in expected.items():
            require(leaf(row[which][name], recorded / name, location / name, limit=len(data)) == data,
                    'Package cache file bytes differ: ' + name)

    before = {**INITIAL, ENTRY: (ROOT / FIXTURE).read_bytes()}
    local_before = owned_directory(originals, root, local_root, history / 'before')
    graph('before', local_before, history / 'before', before)
    graph('after', local, here / side, final_graph(before))
    require(row['observer_errors'] == [], 'Package cache external observer reported a failure')
    command = row['command']
    preflight_capture(originals, command, here, local.parent, side, target)
    entry = (here / side / ENTRY).as_posix()
    cwd = (here / side).as_posix()
    if target == 'win-x64':
        entry, cwd = str(PureWindowsPath(entry)), str(PureWindowsPath(cwd))
    require(command['argv'] == [*launcher, entry] and command['cwd'] == cwd,
            'Package cache public file command or working directory differs')
    require(command['timeout_seconds'] == TIMEOUT and command['max_output_bytes'] == LIMIT and
            type(command['pid']) is int and command['pid'] > 0 and
            command['product_cleanup_claimed'] is False and
            type(command['exit_code']) is int and command['exit_code'] == 0,
            'Package cache assertion driver did not exit successfully')
    check_invocation(originals, command, STDIO, target, here / side)
    check_command(originals, command, passed=True)
    verify_differential_execution(command)
    for stream, ref in [('stdin', command['stdin']), *command['logs'].items()]:
        filename = 'stdin.bin' if stream == 'stdin' else stream + '.log'
        require(leaf(ref, capture / filename, local_capture / filename, limit=0) == b'',
                'Package cache assertion driver and stdin must be silent')
    events = strict_json(leaf(row['mutations'], history / 'mutations.json', local_history / 'mutations.json', 4096))
    verify_mutations(events, command)


def verify_mutations(events, command):
    start, end = interval(command)
    require(isinstance(events, list) and len(events) == len(PHASES), 'Missing two external file mutation phases')
    for event, (ready, removed, created, done) in zip(events, PHASES, strict=True):
        names = {'ready': ready, 'removed': removed, 'done': done}
        times = ['ready_at', 'removed_at']
        if created:
            names['created'] = created
            times.append('created_at')
        times.append('publishing_at')
        require(event.keys() == names.keys() | set(times) and all(event[key] == value for key, value in names.items()),
                'External package cache mutation order or file name differs')
        for time_key in times:
            observed = datetime.fromisoformat(event[time_key])
            require(start <= observed <= end, 'External mutation occurred outside the expected child phase')
            start = observed
