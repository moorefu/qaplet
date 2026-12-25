# SPDX-License-Identifier: MIT
"""Run and replay the original CJS resource and staged interop quota consumers."""
from functools import partial
import re

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, blob, fingerprint,
                             host_logs, native_launcher, record_path, require, selected_file,
                             verify_interval, verify_receipt_lineage)
from module_format import STREAMS, compile_consumer
from node_buffer_acceptance import node_environment
from node_oracle import supervised
from sdk import explicit_native_timeout
from startup import check_ci_commit
from workflow_support import identity


SCOPE = 'cjs-interop-c'
CJS = '11-resources'
STAGED = '14-staged-quota'
CASES = {CJS: 'qaplet-cjs-host', STAGED: 'qaplet-node-interop-quota'}
FIXTURE = 'sdk/modules/cjs-entry.cjs'
CWD_ANCHOR = 'cwd.anchor'
FIXTURE_TMPDIR = '.'
OUTPUT_LIMIT = 4096
CJS_OUTPUT = b'M3 CJS: wrapper, real repair/retry, cache ownership, finite limits, stop/deadline and close: pass\n'
TRIAL = re.compile(rb'trial=([0-3]) code=0 checks=2 source before=([1-9][0-9]{0,5}) '
                   rb'rejected=([1-9][0-9]{0,5}) modules before=([1-9][0-9]{0,5}) rejected=([1-9][0-9]{0,5})')
TRIALS = ('single-source', 'source-cache', 'module-count', 'link-failure')
STAGED_FILES = {
    'entry.mjs': {'size_bytes': 584, 'sha256': 'ed243db5796237d9b362b3f3eaf8660cf7c0b79d33eb8ea67d8995ba635f1b56'},
    'accepted.cjs': {'size_bytes': 62, 'sha256': '26c1526b474a1199ff94b4258acbe6619bb19ac85d7cb9bbd8dcc5935357e711'},
    'rejected.cjs': {'size_bytes': 182, 'sha256': '34a8ddb05963e461ac8b10b0d0a8cd01f064de1a4ee72438e876b599ce093334'},
    'missing.mjs': {'size_bytes': 74, 'sha256': '41165dbc2333f6650001de3a6f0345d9c31806ac3643bfdc4f7cdacddea6a068'},
    'large.cjs': blob(b' ' * 128),
    'temporary.cjs': blob(b'exports.value = 9;\n'),
    'preserved.cjs': blob(b'exports.value = 8;\n'),
}
WORK_FILES = {
    CJS: {CWD_ANCHOR: blob(b'')},
    STAGED: {CWD_ANCHOR: blob(b''), **STAGED_FILES},
}
PACKAGED_PINS = {
    'sdk/host-m3-cjs.c': ('tests/native/sdk_m3_cjs.c',
                          '0eca65ff88e9c12a1a0b9a0e593c3691454477987bb99cc61a12169a3115829c'),
    'sdk/sdk_temp.h': ('tests/native/sdk_temp.h',
                       '54ee41c9108365eccc62614d7985b4df425f0a930df982a2146feb10b77e0cf9'),
    FIXTURE: ('tests/fixtures/modules/cjs-entry.cjs',
              '26a971c62c1a97b88fea0a244ba3ed955fb47b33d1af42008d3fdcd0a07b3da1'),
}
SPEC = public_c.PackageBuild(
    SCOPE, 'sdk/modules', ('cjs-entry.cjs',),
    {CASES[CJS]: ('host-m3-cjs.c', 'sdk_m3_cjs.c', ()),
     CASES[STAGED]: ('host-node-interop-quota.c', 'sdk_node_interop_quota.c', ())},
    'cjs_interop_consumers', {CASES[CJS]: ('-DSDK_STANDALONE',)},
    reviewed_inputs={'sdk/host-node-interop-quota.c': 'a913262d1d1e6d8b2fb503edd1e9859fbf45f732fa00e8bdc11f87bba683fe0a'},
    sealed_files=('sdk/sdk_temp.h',),
)


def check_packaged_inputs(producer):
    members = {item['file']: item['sha256'] for item in producer['package']['members']}
    recipe = {item['path']: item['sha256'] for item in producer['sdk_recipe']['files']}
    for member, (source, expected) in PACKAGED_PINS.items():
        require(members.get(member) == recipe.get(source) == expected,
                'Packaged CJS fixture or input differs from the reviewed recipe: ' + source)


def build(args, producer, handoff_ref, handoff):
    check_packaged_inputs(producer)
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    supply = record_path(handoff['supplier']['path']).parent.parent
    selected_file(originals, handoff['supplier'], supply / 'sdk/build.json')
    selected_file(originals, handoff['archive'], supply / 'sdk/artifacts/qaplet-sdk.zip')
    producer, artifacts, fixtures = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)
    check_packaged_inputs(producer)
    require(not artifacts[CASES[CJS]].samefile(artifacts[CASES[STAGED]])
            and identity(artifacts[CASES[CJS]])['sha256'] != identity(artifacts[CASES[STAGED]])['sha256'],
            'CJS and staged interop require separately linked public consumers')
    return producer, artifacts, fixtures[FIXTURE]


def case_timeout(name, host):
    return explicit_native_timeout('qaplet-host.m3-cjs', host) if name == CJS else TIMEOUT


def case_argv(launcher, artifact, fixture):
    return [*launcher, artifact['path'], *([fixture['path']] if fixture else [])]


def run(output, supply, loader, report, handoff, originals):
    report['host']['measurement'] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report['commands']),
                  fixture_tmpdir=FIXTURE_TMPDIR)
    _, artifacts, fixture = verify_build(originals, build_ref, report['lineage'], handoff)
    environment = dict(node_environment(), TMPDIR=FIXTURE_TMPDIR)
    for name, binary in CASES.items():
        image = artifacts[binary]
        if loader:
            image.chmod(image.stat().st_mode | 0o111)
        artifact = identity(image)
        entry = identity(fixture) if name == CJS else None
        here = output / 'cases' / name
        here.mkdir(parents=True)
        (here / CWD_ANCHOR).touch(exist_ok=False)
        command = supervised(case_argv(loader, artifact, entry), here, case_timeout(name, report['host']),
                             environment, OUTPUT_LIMIT, stdio='regular-files')
        files = {filename: identity(here / filename) for filename in WORK_FILES[name] if (here / filename).is_file()}
        report['cases'][name] = dict(artifact=artifact, fixture=entry, command=command, files=files)
    outcomes = replay(originals, report, report['lineage'], handoff, report['target'])
    report.update(status='pass' if all(row['status'] == 'pass' for row in outcomes['ordinary'].values()) else 'fail',
                  replay=outcomes)


def staged_trials(stdout):
    lines = stdout.split(b'\n')
    require(len(lines) == len(TRIALS) + 1 and lines[-1] == b'', 'Incomplete staged interop trial capture')
    trials = []
    for index, (name, line) in enumerate(zip(TRIALS, lines[:-1], strict=True)):
        match = TRIAL.fullmatch(line)
        require(match and int(match[1]) == index, 'Staged interop trial order or public checkpoint result differs')
        before, rejected, modules, rejected_modules = map(int, match.groups()[1:])
        # The three refusals retain 674 source bytes. The link failure retains 93 new bytes.
        expected = (584, 677, 3) if name == 'link-failure' else (674, 674, 1)
        require((before, rejected, rejected_modules - modules) == expected,
                'Staged interop source or module ownership differs: ' + name)
        trials.append(dict(trial=name, source_before=before, source_rejected=rejected,
                           module_count_before=modules, module_count_rejected=rejected_modules))
    return trials


def verify_case(originals, row, name, directory, target, host, launcher):
    from m3_native_matrix import (case_capture_paths, case_file, check_command,
                                  check_invocation, observed_leader_running_time, owned_directory,
                                  preflight_case_cleanup, preflight_complete_capture)

    local = originals.path(str(directory))
    here = directory / 'cases' / name
    capture = here.with_name(name + '-capture')
    local_work = owned_directory(originals, directory, local, here)
    local_capture = owned_directory(originals, directory, local, capture)
    require(set(WORK_FILES[name]) == row['files'].keys() == {child.name for child in local_work.iterdir()},
            'Unexpected CJS/interop working files or remaining temporary sources')
    require({child.name for child in local_capture.iterdir()} == {leaf.name for leaf in case_capture_paths(here, target)},
            'Unexpected CJS/interop raw capture files')
    command = row['command']
    timeout = case_timeout(name, host)
    require(command['argv'] == case_argv(launcher, row['artifact'], row['fixture'])
            and record_path(command['cwd']) == here and type(command['timeout_seconds']) is int
            and command['timeout_seconds'] == timeout and type(command['max_output_bytes']) is int
            and command['max_output_bytes'] == OUTPUT_LIMIT and type(command['pid']) is int and command['pid'] > 0
            and type(command['exit_code']) is int and command['exit_code'] == 0
            and command['product_cleanup_claimed'] is False, 'CJS/interop command invocation, bounds or exit differs')
    verify_interval(command)
    require(observed_leader_running_time(command) <= timeout and command['leader_observation']['exited_by_seconds'] > 0,
            'CJS/interop consumer ran outside the watchdog bound')
    require(command['logs'].keys() == {'stdout', 'stderr'}, 'Unexpected CJS/interop stream inventory')
    preflight_complete_capture(command)
    streams = {'stdin': command['stdin'], **command['logs']}
    for stream, filename in STREAMS.items():
        case_file(originals, streams[stream], capture / filename, local_capture / filename,
                  limit=OUTPUT_LIMIT if stream == 'stdout' else 0, single_link=True)
    preflight_case_cleanup(originals, command, target, capture, local_capture, single_link=True)
    for filename, expected in WORK_FILES[name].items():
        ref = row['files'][filename]
        case_file(originals, ref, here / filename, local_work / filename, limit=expected['size_bytes'], single_link=True)
        require(fingerprint(ref) == expected, 'Staged interop working file differs from the reviewed bytes: ' + filename)
        originals.file(ref)
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {'stdio': 'regular-files'}, target, str(here))
    stdout = originals.file(streams['stdout']).read_bytes()
    if name == CJS:
        require(stdout == CJS_OUTPUT, 'Original CJS consumer success marker differs')
        return dict(raw=streams, files=row['files'])
    return dict(raw=streams, files=row['files'], trials=staged_trials(stdout))


def replay(originals, lane, handoff_ref, handoff, target):
    from m3_native_matrix import CASE_REPLAY_ERRORS, same_actual_leaf

    require((lane['schema'], lane['scope'], lane['target']) == ('qaplet-m3-ci-lane.v1', SCOPE, target)
            and lane['formal_m3'] is False and lane['fixture_tmpdir'] == FIXTURE_TMPDIR,
            'Select the native CJS and staged interop resource lane')
    verify_receipt_lineage(lane, handoff_ref, handoff)
    require(same_actual_leaf(originals.file(lane['lineage']), originals.file(handoff_ref)),
            'CJS/interop lane refers to a different supply receipt')
    producer, artifacts, fixture = verify_build(originals, lane['build'], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    require((lane['ci'] is None) == (producer['ci'] is None), 'CJS/interop lane CI provenance differs')
    if lane['ci'] is not None:
        require(lane['ci']['commit'] == handoff['source'] and lane['ci']['run_id'] == producer['ci']['run_id'],
                'CJS/interop lane used a different workflow supply')
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    rows = lane['cases']
    require(isinstance(rows, dict) and rows.keys() <= CASES.keys(), 'Unexpected CJS/interop case inventory')
    outcomes = {}
    for name, host in CASES.items():
        outcome = outcomes[name] = dict(kind=ORDINARY, status='not_run')
        if name not in rows:
            continue
        try:
            row = rows[name]
            require(selected_file(originals, row['artifact'], native_build / ARTIFACTS / (host + '.com')) == artifacts[host],
                    'CJS/interop case did not use its case-specific audited Host')
            entry = row['fixture']
            if name == CJS:
                require(selected_file(originals, entry, native_build / 'inputs' / FIXTURE) == fixture,
                        'CJS case did not use its sealed entry')
            else:
                require(entry is None, 'Staged interop Host creates its own original fixtures')
            outcome.update(status='pass', **verify_case(originals, row, name, directory, target, lane['host'], launcher))
        except CASE_REPLAY_ERRORS as error:
            outcome.update(status='fail', reason=str(error))
    return {'ordinary': outcomes}
