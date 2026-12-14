# SPDX-License-Identifier: MIT
"""Guard native CommonJS root metadata coverage."""
from contextlib import contextmanager, nullcontext
import json
import os
import platform
from pathlib import Path, PurePosixPath
import plistlib
import stat
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import m3_cjs_root_metadata as root_metadata
import m3_darwin_cryptex_diagnostic as cryptex
from m3_cjs_root_metadata import capture, replay_control, verify_darwin_runtime
from m3_native_matrix import Originals, TARGETS, catalog, recorded_path
from workflow_support import identity


class RootReplayFixture:
    def __init__(self, local, target):
        self.local = local
        self.target = target
        self.root = PurePosixPath('C:/runner/cjs-root' if target == 'win-x64' else '/runner/cjs-root')
        self.directory = self.root / root_metadata.CASE
        self.product = self.write(self.directory / 'product/qaplet.com', b'product')
        node = 'node.exe' if target == 'win-x64' else 'node'
        self.oracle = self.write(self.directory / 'oracle' / node, b'node')
        rows = {}
        for side, name, executable in (('product', 'qaplet.com', self.product), ('oracle', node, self.oracle)):
            rows[side] = {'before': {name: executable}, 'after': {name: executable}}
        self.record = {'status': 'not_run', 'details': {'failure': 'fixture failed'}, 'commands': {}, 'sides': rows}

    def write(self, path, data):
        file = self.local / path.relative_to(self.root)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        return {**identity(file), 'path': str(path)}

    def capture(self, name, argv, second, *, code=0, stdout=b'', stderr=b'', reason=None, control=True,
                timeout=root_metadata.TIMEOUT):
        cwd = self.directory / name
        native_cwd = root_metadata.native_name(cwd, self.target)
        raw = self.directory / (name + '-capture')
        logs = {stream: self.write(raw / (stream + '.log'), value)
                for stream, value in (('stdout', stdout), ('stderr', stderr))}
        command = {'argv': argv, 'cwd': native_cwd, 'pid': 300, 'exit_code': code,
                   'supervisor_reason': reason, 'timed_out': reason == 'timeout',
                   'started_at': f'2026-12-02T07:11:{second:02}+00:00',
                   'finished_at': f'2026-12-02T07:11:{second + 1:02}+00:00',
                   'timeout_seconds': timeout, 'max_output_bytes': root_metadata.LIMIT,
                   'logs': logs, 'stdout_log': logs['stdout']['path'], 'stderr_log': logs['stderr']['path'],
                   'stdin': self.write(raw / 'stdin.bin', b''), 'product_cleanup_claimed': False,
                   'leader_observation': {'running_at_seconds': 0.1, 'exited_by_seconds': 0.2},
                   'stdio': {'stdin': 'empty regular file', 'stdout': 'regular file', 'stderr': 'regular file'},
                   'parent_fstat_regular': [True, True, True],
                   'capture': {'retained_budget_bytes': root_metadata.LIMIT,
                               'observed_temporary_bytes': {'stdout': len(stdout), 'stderr': len(stderr)},
                               'observed_overshoot_bytes': 0, 'truncated': False}}
        if control:
            command['control_cwd'] = self.write(cwd / root_metadata.CONTROL_MARKER, native_cwd.encode())
        if reason is None:
            cleanup = {'complete': True, 'retained_processes_before_cleanup': 0}
            if self.target == 'win-x64':
                cleanup.update(scope='owned non-breakaway Job', leader_pid=300, created_suspended=True,
                               assigned_before_resume=True, terminate_owned_job=True,
                               live_job_members_before_cleanup=[], active_processes=0)
            else:
                group = {'runner_pid': 200}
                for phase in ('before', 'after'):
                    group[phase] = {'exit_code': 0, 'argv': list(root_metadata.node_oracle.DARWIN_PS), 'logs': {
                        stream: self.write(raw / f'group-{phase}.{stream}.log', data)
                        for stream, data in (('stdout', b'200 200 S\n300 300 Z\n'), ('stderr', b''))
                    }}
                cleanup.update(scope='owned POSIX process group', group_sigkill_sent=False, group_signal_errno=None,
                               escaped_sessions_claimed=False, descendants_reaped_by_runner=False,
                               live_group_members_after=0, darwin_group=group)
            command['supervisor_cleanup'] = cleanup
        return command

    def darwin_cache(self):
        arch = 'x86_64h' if self.target == 'darwin-x64' else 'arm64e'
        return '/System/Library/dyld/dyld_shared_cache_' + arch

    def darwin_setup(self, *, hash_code=0, hash_reason=None, owner_code=0):
        dyld = root_metadata.DYLD
        system = root_metadata.CACHE_DIRECTORY
        cache = self.darwin_cache()
        runtime, retained = {}, {}
        for name in (dyld, cache):
            ref = self.write(self.directory / root_metadata.DARWIN_INPUTS / name.lstrip('/'), name.encode())
            retained[name] = ref
            runtime[name] = {'source': {**ref, 'path': name}, 'source_ownership': {'uid': 0, 'flags': 0},
                             'before': {side: {**ref, 'path': str(self.directory / side / name.lstrip('/'))}
                                        for side in root_metadata.SIDES}}
        owner = {'uid': 501, 'flags': 0, 'device': 1, 'inode': 2}
        members = {cache: {'before': owner}}
        if owner_code == 0:
            members[cache]['after'] = {**owner, 'uid': 0}
        privilege = {'mode': 'sudo-drop', 'uid': 501, 'gid': 20}
        self.record['details'].update(privilege=privilege, runtime=runtime, cache_source_directory=system,
                                      retained_runtime=retained, cache_ownership=members)
        output = ''.join(f"{retained[name]['sha256']}  {name}\n" for name in (dyld, cache)).encode()
        self.record['commands'].update({
            root_metadata.DARWIN_HASH: self.capture(root_metadata.DARWIN_HASH,
                [root_metadata.SHASUM, '-a', '256', dyld, cache], 1, code=hash_code, reason=hash_reason,
                stdout=output if hash_code == 0 else b'', stderr=b'shasum failed' if hash_code else b''),
            root_metadata.DARWIN_OWNER: self.capture(root_metadata.DARWIN_OWNER,
                root_metadata.darwin_owner_argv(self.directory / 'product', [cache]), 3, code=owner_code,
                stderr=b'chown failed' if owner_code else b''),
        })
        return privilege

    def replay(self):
        ref = self.write(self.directory / 'root-observations.json', json.dumps(self.record).encode())
        lane = {'root_observations': ref, 'oracle': {'executable': self.oracle, 'probe': {
            'started_at': '2026-12-02T07:11:00+00:00', 'finished_at': '2026-12-02T07:11:00+00:00'}}}
        originals = Originals([f'{self.root}={self.local}'])
        return root_metadata.replay_case(originals, lane, self.root, self.target, [], self.product, None)

    def darwin_warm_setup(self, *, signature_code=0, retry_stdout=None):
        privilege = self.darwin_setup()
        detail = self.record['details']
        owned = self.directory / 'oracle'
        argv = root_metadata.root_probe_argv(owned, self.target, privilege, [])
        node = {**self.oracle, 'device': 1, 'inode': 3, 'mtime_ns': 12, 'ctime_ns': 21}
        detail['warm_node'] = {'before': dict(node)}
        observations = [
            ('root-probe', argv, 7, -9, b''),
            ('root-node-signature', ['/usr/bin/codesign', '--verify', '--strict', str(owned / 'node')], 9,
             signature_code, b''),
        ]
        if signature_code == 0:
            if retry_stdout is None:
                retry_stdout = b'{"cwd":"/","uid":501,"paths":["/entry.cjs","/cjs-root-child.cjs"]}'
            observations.extend([
                ('root-node-host-warmup', [str(owned / 'node'), '--version'], 11, 0, b'v24.21.0\n'),
                ('root-probe-retry', argv, 13, 0, retry_stdout),
            ])
            self.darwin_assertions(privilege)
        for name, args, second, code, stdout in observations:
            self.record['commands'][name] = self.capture(name, args, second, code=code, stdout=stdout)
            detail['warm_node'][name] = dict(node)

    def darwin_assertions(self, privilege):
        self.record['status'] = 'pass'
        del self.record['details']['failure']
        for member in self.record['details']['runtime'].values():
            member['after'] = member['before']
        for side, second in (('product', 15), ('oracle', 17)):
            args = root_metadata.root_command(side, self.target, self.directory / side, [], privilege=privilege)
            self.record['sides'][side]['command'] = self.capture(side, args, second, control=False)

    def darwin_cold_setup(self, stdout=b'{"cwd":"/","uid":501,"paths":["/entry.cjs","/cjs-root-child.cjs"]}'):
        privilege = self.darwin_setup()
        argv = root_metadata.root_probe_argv(self.directory / 'oracle', self.target, privilege, [])
        self.record['commands']['root-probe'] = self.capture('root-probe', argv, 7, stdout=stdout)
        self.darwin_assertions(privilege)

    def darwin_large_runtime(self):
        detail, controls = self.record['details'], self.record['commands']
        dyld = '/usr/lib/dyld'
        cache = self.darwin_cache()
        ref = detail['retained_runtime'].pop(cache)
        raw = self.local / PurePosixPath(ref['path']).relative_to(self.root)
        raw.unlink()
        for parent in raw.parents:
            if parent.name == 'system-runtime':
                break
            parent.rmdir()
        row = detail['runtime'][cache]
        identities = [row['source'], *row['before'].values()]
        for item in identities:
            item.update(size_bytes=2713174016, sha256='b' * 64)
        small = detail['runtime'][dyld]['source']
        controls['system-runtime-source-hashes'] = self.capture(
            'system-runtime-source-hashes', ['/usr/bin/shasum', '-a', '256', dyld], 1,
            stdout=f"{small['sha256']}  {dyld}\n".encode())
        return cache, row, detail['cache_ownership'][cache]['after']

    def darwin_native_hashes(self, cache, row, inode):
        detail, controls = self.record['details'], self.record['commands']
        detail['native_runtime_copies'] = {}
        for phase, second, paths in (
                ('before', 5, [cache, row['before']['product']['path']]),
                ('after', 19, [row['after']['product']['path']])):
            name = 'system-runtime-native-' + phase
            detail['native_runtime_copies'][phase] = {
                cache: {'product': dict(inode), 'oracle': dict(inode)}}
            controls[name] = self.capture(name, ['/usr/bin/shasum', '-a', '256', *paths], second,
                                          stdout=''.join(f"{'b' * 64}  {path}\n" for path in paths).encode(),
                                          timeout=240 if self.target == 'darwin-x64' and phase == 'before' else 120)


class NativeCjsRootMetadata(unittest.TestCase):

    def test_darwin_warm_retry_still_requires_both_owned_root_assertions(self):
        with tempfile.TemporaryDirectory() as temporary:
            case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
            case.darwin_warm_setup()
            self.assertEqual(case.replay()['status'], 'pass')
            product = case.record['sides']['product']['command']
            product['exit_code'] = 1
            case.record['status'] = 'fail'
            case.record['details']['failure'] = 'product assertion failed'
            self.assertEqual(case.replay()['status'], 'fail')

    def test_darwin_warm_retry_rejects_version_only_and_tampered_captures(self):
        for mutation, error in (
                ('version-only', 'require a successful Darwin warm retry'),
                ('cold-exit', 'clean cold SIGKILL'),
                ('cold-stderr', 'clean cold SIGKILL'),
                ('signature-argv', 'command or working directory differs'),
                ('reordered', 'control order differs'),
                ('replaced-node', 'Node identity differs'),
                ('missing-retry', 'Unrecorded owned-root capture'),
                ('changed-output', 'Original digest or length changed'),
                ('open-stdin', 'raw stream byte length differs'),
                ('incomplete-retirement', 'Complete supervisor cleanup')):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
                case.darwin_warm_setup(retry_stdout=b'v24.21.0\n' if mutation == 'version-only' else None)
                controls = case.record['commands']
                warmup, retry = (controls[name] for name in ('root-node-host-warmup', 'root-probe-retry'))
                cold = controls['root-probe']
                if mutation == 'cold-exit':
                    cold['exit_code'] = -15
                if mutation == 'cold-stderr':
                    controls['root-probe'] = case.capture('root-probe', cold['argv'], 7, code=-9, stderr=b'error')
                if mutation == 'signature-argv':
                    controls['root-node-signature']['argv'].remove('--strict')
                if mutation == 'reordered':
                    retry['started_at'] = warmup['started_at']
                if mutation == 'replaced-node':
                    case.record['details']['warm_node']['root-probe-retry']['inode'] += 1
                if mutation == 'missing-retry':
                    del controls['root-probe-retry']
                if mutation == 'changed-output':
                    case.write(PurePosixPath(warmup['stdout_log']), b'v24.21.1\n')
                if mutation == 'open-stdin':
                    retry['stdin'] = case.write(PurePosixPath(retry['stdin']['path']), b'input')
                if mutation == 'incomplete-retirement':
                    retry['supervisor_cleanup']['complete'] = False
                with self.assertRaisesRegex(ValueError, error):
                    case.replay()

    def test_darwin_signature_failure_retains_a_nonpassing_replayable_prefix(self):
        with tempfile.TemporaryDirectory() as temporary:
            case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
            case.darwin_warm_setup(signature_code=1)
            self.assertEqual(case.replay()['status'], 'not_run')
            signature = case.record['commands']['root-node-signature']
            signature['argv'][-1] = '/outside/node'
            with self.assertRaisesRegex(ValueError, 'command or working directory differs'):
                case.replay()

    def test_darwin_failed_warm_retry_replays_later_diagnostics_in_order(self):
        with tempfile.TemporaryDirectory() as temporary:
            case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
            case.darwin_warm_setup(signature_code=1)
            controls, detail = case.record['commands'], case.record['details']
            root = case.directory / 'oracle'
            probe = controls['root-probe']
            for name, argv, second, code, stdout in (
                    (root_metadata.DARWIN_SIGNATURE, controls[root_metadata.DARWIN_SIGNATURE]['argv'], 9, 0, b''),
                    (root_metadata.DARWIN_WARMUP, [str(root / 'node'), '--version'], 11, 0, b'v24.21.0\n'),
                    (root_metadata.DARWIN_RETRY, probe['argv'], 13, -9, b'')):
                controls[name] = case.capture(name, argv, second, code=code, stdout=stdout)
                detail['warm_node'][name] = dict(detail['warm_node']['before'])
            retry = controls[root_metadata.DARWIN_RETRY]
            retry['pid'] = 301
            group = retry['supervisor_cleanup']['darwin_group']
            for phase in ('before', 'after'):
                logs = group[phase]['logs']
                logs['stdout'] = case.write(PurePosixPath(logs['stdout']['path']), b'200 200 S\n301 301 Z\n')
            argv = dict(root_metadata.darwin_diagnostic_argv(probe, root, case.target, detail['privilege'], retry))
            controls['root-node-version'] = case.capture('root-node-version', argv['root-node-version'], 15, code=-9)
            controls['host-node-version'] = case.capture('host-node-version', argv['host-node-version'], 17,
                                                         stdout=b'v24.21.0\n')
            query = argv['root-probe-system-log']
            self.assertEqual(query[query.index('--end') + 1], '2026-12-02 07:11:16+0000')
            self.assertIn('[300(node)]', query[-1])
            self.assertIn('[301(node)]', query[-1])
            controls['root-probe-system-log'] = case.capture('root-probe-system-log', query, 19)
            result = case.replay()
            self.assertEqual(result['status'], 'not_run')
            self.assertEqual(result['diagnostics']['root-node-version']['exit_code'], -9)

            controls['root-node-version']['started_at'] = controls[root_metadata.DARWIN_RETRY]['started_at']
            with self.assertRaisesRegex(ValueError, 'Darwin root diagnostics execution order differs'):
                case.replay()

    def test_darwin_unretired_command_replays_raw_observation_and_blocks_later_commands(self):
        for name in ('root-probe', root_metadata.DARWIN_SIGNATURE, root_metadata.DARWIN_OWNER):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
                if name == root_metadata.DARWIN_SIGNATURE:
                    case.darwin_warm_setup(signature_code=1)
                else:
                    privilege = case.darwin_setup()
                    if name == 'root-probe':
                        args = root_metadata.root_probe_argv(case.directory / 'oracle', case.target, privilege, [])
                        case.record['commands'][name] = case.capture(name, args, 7)
                controls, detail = case.record['commands'], case.record['details']
                detail['unretired_root_command'] = str(case.directory / name)
                capture = controls[name]
                capture['exit_code'] = 0
                capture['supervisor_reason'] = 'descendant_observation_unavailable'
                cleanup = capture['supervisor_cleanup']
                cleanup['darwin_group']['after']['exit_code'] = None
                cleanup.update(complete=None, live_group_members_after=None)
                if name == root_metadata.DARWIN_SIGNATURE:
                    del detail['warm_node'][name]
                if name == root_metadata.DARWIN_OWNER:
                    for member in detail['cache_ownership'].values():
                        del member['after']
                self.assertEqual(case.replay()['status'], 'not_run')

                marker = detail.pop('unretired_root_command')
                with self.assertRaisesRegex(ValueError, 'requires its owned-root marker'):
                    case.replay()
                detail['unretired_root_command'] = marker
                cleanup.update(complete=True, live_group_members_after=0)
                with self.assertRaisesRegex(ValueError, 'claims completed retirement'):
                    case.replay()
                cleanup.update(complete=None, live_group_members_after=None)
                if name == 'root-probe':
                    args = dict(root_metadata.darwin_diagnostic_argv(
                        capture, case.directory / 'oracle', case.target, detail['privilege']))
                    controls['root-node-version'] = case.capture('root-node-version', args['root-node-version'], 11)
                    with self.assertRaisesRegex(ValueError, 'after an unretired process'):
                        case.replay()

    def test_darwin_interrupted_diagnostic_rejects_oversized_combined_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
            privilege = case.darwin_setup()
            controls = case.record['commands']
            root = case.directory / 'oracle'
            argv = root_metadata.root_probe_argv(root, case.target, privilege, [])
            probe = controls['root-probe'] = case.capture('root-probe', argv, 7, code=-15)
            argv = dict(root_metadata.darwin_diagnostic_argv(probe, root, case.target, privilege))['root-node-version']
            data = b'x' * (root_metadata.LIMIT // 2 + 1)
            controls['root-node-version'] = case.capture('root-node-version', argv, 9, code=-9, reason='timeout',
                                                         stdout=data, stderr=data)
            with self.assertRaisesRegex(ValueError, 'combined output budget'):
                case.replay()

    def test_linux_unretired_ldd_does_not_stage_runtime_dependencies(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary).resolve()
            root = directory / 'oracle'
            root.mkdir()
            details = {}
            result = {'exit_code': 0, 'supervisor_cleanup': {'complete': None, 'live_group_members_after': None}}
            with patch.object(root_metadata, 'capture', return_value=result):
                with self.assertRaisesRegex(ValueError, 'retirement could not be verified: dependencies'):
                    root_metadata.provision_linux(directory, root, root / 'node', details)
            self.assertEqual(details['unretired_root_command'], str(directory / 'dependencies'))
            self.assertNotIn('runtime', details)
            self.assertEqual(list(root.iterdir()), [])

    def test_linux_retirement_can_be_verified_after_an_unavailable_earlier_observation(self):
        result = {'exit_code': 0, 'supervisor_reason': 'descendant_observation_unavailable',
                  'supervisor_cleanup': {'complete': True, 'live_group_members_after': 0}}
        self.assertEqual(root_metadata.unretired_captures({'dependencies': result}, darwin=False), {})
        self.assertEqual(root_metadata.unretired_captures({'root-probe': result}, darwin=True), {'root-probe': result})
        result['supervisor_reason'] = 'incomplete_supervisor_cleanup'
        for darwin in (False, True):
            self.assertEqual(root_metadata.unretired_captures({'root-probe': result}, darwin=darwin), {'root-probe': result})

    def test_darwin_warm_node_samples_require_exact_integer_identity(self):
        for name, key, cast in (
                ('before', 'size_bytes', float), ('root-probe', 'device', bool),
                ('root-node-signature', 'inode', float), ('root-node-host-warmup', 'size_bytes', float),
                ('root-probe-retry', 'inode', float)):
            with self.subTest(name=name, key=key), tempfile.TemporaryDirectory() as temporary:
                case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
                case.darwin_warm_setup()
                sample = case.record['details']['warm_node'][name]
                sample[key] = cast(sample[key])
                with self.assertRaisesRegex(ValueError, 'Node identity differs'):
                    case.replay()

    def test_darwin_probe_requires_integer_uid_on_cold_and_warm_success(self):
        output = b'{"cwd":"/","uid":501.0,"paths":["/entry.cjs","/cjs-root-child.cjs"]}'
        for warm in (False, True):
            with self.subTest(warm=warm), tempfile.TemporaryDirectory() as temporary:
                case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
                if warm:
                    case.darwin_warm_setup(retry_stdout=output)
                else:
                    case.darwin_cold_setup(output)
                with self.assertRaisesRegex(ValueError, 'probe differs|successful Darwin warm retry'):
                    case.replay()

    def test_darwin_cold_success_rejects_declared_diagnostic_without_originals(self):
        with tempfile.TemporaryDirectory() as temporary:
            case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
            case.darwin_cold_setup()
            self.assertEqual(case.replay()['status'], 'pass')
            controls = case.record['commands']
            controls['host-node-version'] = controls['root-probe']
            with self.assertRaisesRegex(ValueError, 'Unexpected Darwin controls'):
                case.replay()

    def test_darwin_large_runtime_requires_native_source_and_staged_hashes(self):
        with tempfile.TemporaryDirectory() as temporary:
            case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
            case.darwin_cold_setup()
            cache, row, inode = case.darwin_large_runtime()
            old = case.replay()
            self.assertEqual(old['status'], 'fail')
            self.assertEqual(old['provisioning']['missing'], [cache])

            case.darwin_native_hashes(cache, row, inode)
            replayed = case.replay()
            self.assertEqual(replayed['status'], 'pass')
            self.assertEqual(replayed['provisioning']['missing'], [])
            self.assertEqual(set(replayed['provisioning']['native_hashes']), {'before', 'after'})

    def test_intel_native_hash_budget_only_doubles_for_source_plus_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            case = RootReplayFixture(Path(temporary).resolve(), 'darwin-x64')
            case.darwin_cold_setup()
            case.darwin_native_hashes(*case.darwin_large_runtime())
            self.assertEqual(case.replay()['status'], 'pass')
            controls = case.record['commands']
            for phase, wrong in (('before', 120), ('before', 241), ('after', 240)):
                with self.subTest(phase=phase, timeout=wrong):
                    with patch.dict(controls['system-runtime-native-' + phase], timeout_seconds=wrong):
                        with self.assertRaisesRegex(ValueError, 'supervision bounds differ'):
                            case.replay()
            before = 'system-runtime-native-before'
            argv = controls[before]['argv']
            controls[before] = case.capture(before, argv, 5, timeout=240,
                                            stdout=f"{'b' * 64}  {argv[-2]}\n".encode())
            with self.assertRaisesRegex(ValueError, 'bootstrap hashes differ: before'):
                case.replay()

    def test_historical_intel_collector_keeps_its_original_hash_budget(self):
        prior = '63f9ce194a55a6c5ff0a9fc0661364b63f07058d2410f11adae9733aa95e3c90'
        self.assertEqual(root_metadata.darwin_native_timeout('darwin-x64', 'before', collector_sha256=prior), 120)
        self.assertEqual(root_metadata.darwin_native_timeout('darwin-arm64', 'before'), 120)
        self.assertEqual(root_metadata.darwin_native_timeout('darwin-x64', 'after'), 120)

    def test_darwin_native_hashes_bind_both_phases_to_the_same_staged_file(self):
        for mutation, error in (
                ('source omitted', 'bootstrap hashes differ: before'),
                ('different stage', 'command or supervision bounds differ'),
                ('after reordered', 'after hashes require both owned-root assertions'),
                ('aliased inode type', 'copy identity differs'),
                ('removed after', 'require both Darwin native bootstrap hash phases')):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
                case.darwin_cold_setup()
                cache, row, inode = case.darwin_large_runtime()
                case.darwin_native_hashes(cache, row, inode)
                controls = case.record['commands']
                before, after = (controls['system-runtime-native-' + phase] for phase in ('before', 'after'))
                if mutation == 'source omitted':
                    controls['system-runtime-native-before'] = case.capture(
                        'system-runtime-native-before', before['argv'], 5, timeout=120,
                        stdout=f"{'b' * 64}  {before['argv'][-1]}\n".encode())
                if mutation == 'different stage':
                    before['argv'][-1] = row['before']['oracle']['path']
                if mutation == 'after reordered':
                    after['started_at'] = '2026-12-02T07:11:16+00:00'
                if mutation == 'aliased inode type':
                    copies = case.record['details']['native_runtime_copies']
                    copies['after'][cache]['oracle']['inode'] = float(inode['inode'])
                if mutation == 'removed after':
                    del controls['system-runtime-native-after']
                    del case.record['details']['native_runtime_copies']['after']
                    local = case.local / root_metadata.CASE
                    (local / 'system-runtime-native-after' / root_metadata.CONTROL_MARKER).unlink()
                    raw = local / 'system-runtime-native-after-capture'
                    for path in raw.iterdir():
                        path.unlink()
                    raw.rmdir()
                with self.assertRaisesRegex(ValueError, error):
                    case.replay()

    def test_darwin_native_hash_failure_replays_as_nonpassing(self):
        with tempfile.TemporaryDirectory() as temporary:
            case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
            case.darwin_cold_setup()
            cache, row, inode = case.darwin_large_runtime()
            case.darwin_native_hashes(cache, row, inode)
            name = 'system-runtime-native-after'
            controls = case.record['commands']
            controls[name] = case.capture(name, controls[name]['argv'], 19, timeout=120, code=1, stderr=b'file read failed')
            case.record.update(status='fail')
            case.record['details']['failure'] = 'native bootstrap after hash failed'
            replayed = case.replay()
            self.assertEqual(replayed['status'], 'fail')
            self.assertEqual(set(replayed['native_hashes']), {'before'})

    def test_darwin_warm_control_timeout_cannot_authorize_assertions(self):
        with tempfile.TemporaryDirectory() as temporary:
            case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
            case.darwin_warm_setup(signature_code=1)
            controls = case.record['commands']
            signature = controls['root-node-signature']
            signature.update(exit_code=-9, timed_out=True, supervisor_reason='timeout')
            cleanup = signature['supervisor_cleanup']
            cleanup.update(group_sigkill_sent=True, retained_processes_before_cleanup=1)
            logs = cleanup['darwin_group']['before']['logs']
            logs['stdout'] = case.write(PurePosixPath(logs['stdout']['path']), b'200 200 S\n300 300 S\n')
            self.assertEqual(case.replay()['status'], 'not_run')

            retired = cleanup['darwin_group']['after']['logs']
            retired_path = PurePosixPath(retired['stdout']['path'])
            retired['stdout'] = case.write(retired_path, b'200 200 S\n300 300 Z\n301 300 S\n')
            with self.assertRaisesRegex(ValueError, 'raw observation differs'):
                case.replay()
            retired['stdout'] = case.write(retired_path, b'200 200 S\n300 300 Z\n')

            case.record['status'] = 'fail'
            argv = root_metadata.root_command('product', case.target, case.directory / 'product', [],
                                              privilege=case.record['details']['privilege'])
            case.record['sides']['product']['command'] = case.capture('product', argv, 11, control=False)
            with self.assertRaisesRegex(ValueError, 'assertions require a successful Darwin warm retry'):
                case.replay()

    def test_darwin_collector_retries_exact_identity_probe_after_clean_cold_sigkill(self):
        self.check_darwin_collector_warm_retry(None)

    def test_darwin_failed_warm_retry_still_records_inside_and_outside_version(self):
        self.check_darwin_collector_warm_retry('root-probe-retry')

    def test_darwin_unknown_retirement_blocks_new_commands(self):
        for command in ('root-probe', 'product'):
            with self.subTest(command=command):
                self.check_darwin_collector_warm_retry(command)

    def check_darwin_collector_warm_retry(self, failed):
        with tempfile.TemporaryDirectory() as temporary:
            owned = Path(temporary).resolve()
            product, loader, node = (owned / name for name in ('qaplet.com', 'ape', 'node'))
            for path in (product, loader, node):
                path.write_bytes(path.name.encode('ascii'))
            directory = owned / '11-root-metadata'
            target = 'darwin-arm64'
            privilege = {'mode': 'sudo-drop', 'uid': 501, 'gid': 20}
            flags = ['--require-module', '--no-addons', '--unhandled-rejections=throw']
            prefix = ['/usr/bin/sudo', '-n', '--', '/usr/sbin/chroot', '-u', '501', '-g', '20', '-G', '20']
            rooted_node = [*prefix, str(directory / 'oracle'), '/node']
            argv_probe = [*rooted_node, *flags, '-p', root_metadata.PROBE]
            copied = str(directory / 'oracle' / 'node')
            calls = []

            def capture_native(work, argv, *, cwd=None, timeout=root_metadata.TIMEOUT):
                calls.append(argv)
                raw = work.with_name(work.name + '-capture')
                raw.mkdir()
                output = {'root-node-host-warmup': b'v24.21.0\n', 'root-probe-retry':
                          b'{"cwd":"/","uid":501,"paths":["/entry.cjs","/cjs-root-child.cjs"]}',
                          'host-node-version': b'v24.21.0\n'}
                if failed == 'root-probe':
                    output['root-probe'] = output['root-probe-retry']
                elif failed == 'root-probe-retry':
                    output.pop('root-probe-retry')
                stdout, stderr = raw / 'stdout.log', raw / 'stderr.log'
                stdout.write_bytes(output.get(work.name, b''))
                stderr.write_bytes(b'')
                signaled = work.name in ('root-probe', 'root-node-version', failed) and failed != 'root-probe'
                retired = work.name != failed or failed == 'root-probe-retry'
                return {'argv': argv, 'exit_code': -9 if signaled else 0,
                        'stderr_log': str(stderr), 'stdout_log': str(stdout), 'timed_out': False,
                        'supervisor_reason': None if retired else 'descendant_observation_unavailable',
                        'capture': {'truncated': False},
                        'supervisor_cleanup': {'complete': True if retired else None, 'group_sigkill_sent': False,
                                               'live_group_members_after': 0 if retired else None,
                                               'retained_processes_before_cleanup': 0}}

            with (patch.object(root_metadata, 'darwin_runtime', return_value=nullcontext()),
                  patch.object(root_metadata, 'select_privilege', return_value=privilege),
                  patch.object(root_metadata, 'capture', side_effect=capture_native)):
                result = root_metadata.collect(directory, target, product, [str(loader)], node, flags)

            original = json.loads(Path(result['path']).read_bytes())
            warm = [argv_probe, ['/usr/bin/codesign', '--verify', '--strict', copied], [copied, '--version'], argv_probe]
            product_command = [*prefix, str(directory / 'product'), '/ape', '/qaplet.com', 'run',
                               '--compat=node', '/entry.cjs']
            if failed == 'root-probe':
                self.assertEqual(original['status'], 'not_run')
                self.assertEqual(original['details']['unretired_root_command'], str(directory / failed))
                self.assertEqual(calls, [argv_probe])
                return
            self.assertEqual(original['commands']['root-probe']['exit_code'], -9)
            if failed == 'root-probe-retry':
                self.assertEqual(original['status'], 'not_run')
                self.assertEqual(original['commands']['root-node-version']['exit_code'], -9)
                self.assertEqual(calls, [*warm, [*rooted_node, '--version'], [copied, '--version']])
            elif failed == 'product':
                self.assertEqual(original['status'], 'fail')
                self.assertEqual(original['details']['unretired_root_command'], str(directory / failed))
                self.assertEqual(calls, [*warm, product_command])
            else:
                self.assertEqual(original['status'], 'pass')
                self.assertEqual(calls, [*warm, product_command, [*rooted_node, *flags, '/entry.cjs']])
            staged_node = Path(copied).stat()
            for sample in original['details']['warm_node'].values():
                self.assertEqual((sample['device'], sample['inode']), (staged_node.st_dev, staged_node.st_ino))
                self.assertEqual(sample['sha256'], identity(node)['sha256'])

    def test_darwin_nonpassing_source_hash_requires_authentic_retained_bytes(self):
        for code, reason, probe in ((1, None, False), (-9, 'timeout', False), (1, None, True), (0, None, False)):
            with self.subTest(code=code, reason=reason, probe=probe), tempfile.TemporaryDirectory() as temporary:
                case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
                privilege = case.darwin_setup(hash_code=code, hash_reason=reason, owner_code=0 if probe else 1)
                if probe:
                    argv = root_metadata.root_probe_argv(case.directory / 'oracle', case.target, privilege, [])
                    case.record['commands']['root-probe'] = case.capture('root-probe', argv, 5, code=-9)
                self.assertEqual(case.replay()['status'], 'not_run')
                hashes = case.record['commands'][root_metadata.DARWIN_HASH]
                if code == 0:
                    case.record['commands'][root_metadata.DARWIN_HASH] = case.capture(
                        root_metadata.DARWIN_HASH, hashes['argv'], 1, stdout=b'wrong source hashes')
                    with self.assertRaisesRegex(ValueError, 'Darwin system source hash observation differs'):
                        case.replay()
                else:
                    hashes['argv'] = [*hashes['argv'], '/unexpected']
                    with self.assertRaisesRegex(ValueError, 'Owned-root command or supervision bounds differ'):
                        case.replay()
                    hashes['argv'].pop()
                    retained = next(iter(case.record['details']['retained_runtime'].values()))
                    path = PurePosixPath(retained['path'])
                    original = case.local / path.relative_to(case.root)
                    data = original.read_bytes()
                    case.write(path, bytes(len(data)))
                    with self.assertRaisesRegex(ValueError, 'Original digest or length changed'):
                        case.replay()
                    case.write(path, data)
                    ref = hashes['logs']['stderr']
                    case.write(PurePosixPath(ref['path']), bytes(ref['size_bytes']))
                    with self.assertRaisesRegex(ValueError, 'Original digest or length changed'):
                        case.replay()

    def test_passing_darwin_source_hashes_precede_cache_ownership(self):
        with tempfile.TemporaryDirectory() as temporary:
            case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
            privilege = case.darwin_setup()
            case.record['status'] = 'pass'
            del case.record['details']['failure']
            for member in case.record['details']['runtime'].values():
                member['after'] = member['before']
            argv = root_metadata.root_probe_argv(case.directory / 'oracle', case.target, privilege, [])
            case.record['commands']['root-probe'] = case.capture(
                'root-probe', argv, 7, stdout=json.dumps(root_metadata.probe_result(privilege)).encode())
            for side, second in (('product', 9), ('oracle', 11)):
                argv = root_metadata.root_command(side, case.target, case.directory / side, [], privilege=privilege)
                case.record['sides'][side]['command'] = case.capture(side, argv, second, control=False)
            self.assertEqual(case.replay()['status'], 'pass')

            hashes = case.record['commands'][root_metadata.DARWIN_HASH]
            for second in (3, 5):
                with self.subTest(hash_started=second):
                    hashes['started_at'] = f'2026-12-02T07:11:{second:02}+00:00'
                    hashes['finished_at'] = f'2026-12-02T07:11:{second + 1:02}+00:00'
                    with self.assertRaisesRegex(ValueError, 'Darwin source hashes must precede cache ownership'):
                        case.replay()

    def test_collector_classifies_observed_failures_after_both_assertions(self):
        privilege = {'mode': 'sudo-drop', 'uid': 501, 'gid': 20}
        hash_name = root_metadata.DARWIN_HASH
        probe = "import os; os.write(1, " + repr(json.dumps(root_metadata.probe_result(privilege)).encode()) + ")"
        cases = (
            (hash_name, "import os, sys; os.write(2, b'hash error'); sys.exit(4)", 4, b'', b'hash error'),
            (hash_name, 'import time; time.sleep(15)', None, b'', b''),
            ('product', 'raise SystemExit(3)', 3, b'', b''),
            ('oracle', "import os; os.write(1, b'unexpected')", 0, b'unexpected', b''),
            ('oracle', "import os; os.write(2, b'unexpected')", 0, b'', b'unexpected'),
            ('root-probe', 'raise SystemExit(5)', 5, b'', b''),
            (None, None, 0, b'', b''),
        )
        supervise = root_metadata.node_oracle.supervised
        for failed, program, code, stdout, stderr in cases:
            with self.subTest(command=failed, program=program), tempfile.TemporaryDirectory() as temporary:
                directory = Path(temporary).resolve()
                payload = directory / 'payload'
                payload.write_bytes(b'controlled test payload')
                source = identity(payload)
                digest_line = f"{source['sha256']}  {source['path']}\n".encode()
                programs = {hash_name: 'import os; os.write(1, ' + repr(digest_line) + ')', 'root-probe': probe}
                if failed:
                    programs[failed] = program

                @contextmanager
                def setup_runtime(work, roots, target, detail, controls):
                    runtime = {root_metadata.DYLD: {'source': source}}
                    root_metadata.retain_darwin_inputs(work, runtime, detail, controls)
                    yield

                def run_fixture(argv, work, timeout, env, limit, stdio, *, cwd=None):
                    selected = programs.get(work.name, 'pass')
                    if work.name == failed and code is None:
                        timeout = 0.5
                    captured = supervise([sys.executable, '-c', selected], work, timeout, env, limit, stdio, cwd=cwd)
                    if os.name == 'nt' and captured['supervisor_cleanup']['complete']:
                        captured['supervisor_cleanup']['live_group_members_after'] = 0
                    return captured

                with (patch.object(root_metadata, 'select_privilege', return_value=privilege),
                      patch.object(root_metadata, 'darwin_runtime', side_effect=setup_runtime),
                      patch.object(root_metadata.node_oracle, 'supervised', side_effect=run_fixture)):
                    reference = root_metadata.collect(directory / root_metadata.CASE, 'darwin-arm64',
                                                      payload, [], payload, [])
                record = json.loads(Path(reference['path']).read_bytes())
                commands = record['commands']
                assertions = {side: row['command'] for side, row in record['sides'].items() if 'command' in row}
                if failed == 'root-probe':
                    self.assertEqual(record['status'], 'not_run')
                    self.assertEqual(assertions, {})
                else:
                    self.assertEqual(record['status'], 'fail' if failed else 'pass')
                    self.assertEqual(set(assertions), {'product', 'oracle'})
                    self.assertLessEqual(assertions['product']['finished_at'], assertions['oracle']['started_at'])
                if failed:
                    self.assertTrue(record['details']['failure'])
                    command = (commands | assertions)[failed]
                    self.assertIs(command['timed_out'], code is None)
                    if code is not None:
                        self.assertEqual(command['exit_code'], code)
                    self.assertEqual(Path(command['stdout_log']).read_bytes(), stdout)
                    self.assertEqual(Path(command['stderr_log']).read_bytes(), stderr)
                else:
                    self.assertNotIn('failure', record['details'])

    def test_posix_assertion_intervals_follow_product_then_oracle(self):
        with tempfile.TemporaryDirectory() as temporary:
            case = RootReplayFixture(Path(temporary).resolve(), 'darwin-arm64')
            privilege = case.darwin_setup()
            argv = root_metadata.root_probe_argv(case.directory / 'oracle', case.target, privilege, [])
            case.record['commands']['root-probe'] = case.capture(
                'root-probe', argv, 5, stdout=json.dumps(root_metadata.probe_result(privilege)).encode())
            for side, second in (('product', 7), ('oracle', 9)):
                argv = root_metadata.root_command(side, case.target, case.directory / side, [], privilege=privilege)
                case.record['sides'][side]['command'] = case.capture(side, argv, second, control=False)
            case.record['status'] = 'fail'
            self.assertEqual(case.replay()['status'], 'fail')
            case.record['sides']['product']['command']['finished_at'] = '2026-12-02T07:11:10+00:00'
            with self.assertRaisesRegex(ValueError, 'Oracle assertions must follow product assertions'):
                case.replay()

    def test_windows_assertion_and_drive_intervals_follow_the_owned_root_lifecycle(self):
        with tempfile.TemporaryDirectory() as temporary:
            case = RootReplayFixture(Path(temporary).resolve(), 'win-x64')
            product, oracle = (case.record['sides'][side] for side in root_metadata.SIDES)
            tool = r'C:\Windows\System32\subst.exe'
            cwd = case.directory / 'product'
            argv = root_metadata.root_command('product', case.target, cwd, [], drive='Z:')
            product.update(drive='Z:', absent_before=True, absent_after=True,
                           command=case.capture('product', argv, 5, control=False))
            identities = {'.': [1, 20], 'qaplet.com': [1, 21]}
            product['mapped_before'] = product['mapped_after'] = {'alias': identities, 'owned': identities}
            product['map'] = case.capture('product-map', [tool, 'Z:', root_metadata.native_name(cwd, case.target)], 3)
            revoke_argv = [tool, 'Z:', '/D']
            product['revoke'] = case.capture('product-revoke', revoke_argv, 7)
            cwd = case.directory / 'oracle'
            oracle.update(drive='Y:', absent_before=True, absent_after=True, map=case.capture(
                'oracle-map', [tool, 'Y:', root_metadata.native_name(cwd, case.target)], 9, code=1))
            case.record['status'] = 'fail'
            self.assertEqual(case.replay()['status'], 'fail')

            for second, message in (
                (4, 'Windows drive alias execution order differs'),
                (9, 'Windows Oracle setup must follow product drive cleanup'),
            ):
                with self.subTest(revoke_starts=second):
                    product['revoke'] = case.capture('product-revoke', revoke_argv, second)
                    with self.assertRaisesRegex(ValueError, message):
                        case.replay()

    def test_failed_root_probe_requires_both_published_payloads_and_linux_runtime(self):
        root = PurePosixPath('/runner/cjs-root-metadata')
        directory = root / root_metadata.CASE
        work = directory / 'root-probe'
        captures = directory / 'root-probe-capture'
        when = '2026-12-02T07:11:20+00:00'
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary).resolve()

            def original(path, data):
                file = base / path.relative_to(root)
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(data)
                return {**identity(file), 'path': str(path)}

            marker = original(work / root_metadata.CONTROL_MARKER, str(work).encode())
            stdin = original(captures / 'stdin.bin', b'')
            logs = {name: original(captures / (name + '.log'), data)
                    for name, data in (('stdout', b''), ('stderr', b'probe diagnostic'))}
            privilege = {'mode': 'user-namespace', 'uid': 0}
            command = {'argv': [*root_metadata.USER_NAMESPACE, root_metadata.CHROOT, str(directory / 'oracle'),
                                '/node', '-p', root_metadata.PROBE],
                       'cwd': str(work), 'control_cwd': marker, 'logs': logs, 'stdin': stdin,
                       'stdout_log': logs['stdout']['path'], 'stderr_log': logs['stderr']['path'],
                       'started_at': when, 'finished_at': when,
                       'exit_code': None, 'supervisor_reason': 'spawn_or_supervisor_failure', 'timed_out': False,
                       'timeout_seconds': root_metadata.TIMEOUT, 'max_output_bytes': root_metadata.LIMIT,
                       'product_cleanup_claimed': False}
            receipt = str(directory / 'root-observations.json')
            supplied = original(root / 'supply/qaplet.com', b'product')
            staged = original(directory / 'product/qaplet.com', b'product')
            product = {'qaplet.com': staged}
            record = {'status': 'not_run', 'details': {'privilege': privilege, 'failure': 'root probe failed'},
                      'commands': {'root-probe': command}, 'sides': {'product': {'before': product, 'after': product}}}

            def replay(current):
                ref = original(PurePosixPath(receipt), json.dumps(current).encode())
                originals = Originals([f'{root}={base}'])
                return root_metadata.replay_case(originals, {'root_observations': ref}, root, 'linux-x64',
                                                 [], supplied, None)

            with self.assertRaisesRegex(ValueError, 'Both owned-root payloads must precede setup'):
                replay(record)
            node = original(directory / 'oracle/node', b'node')
            record['sides']['oracle'] = {'before': {'node': node}, 'after': {'node': node}}

            ref = original(PurePosixPath(receipt), json.dumps(record).encode())
            originals = Originals([f'{root}={base}'])
            with self.assertRaisesRegex(ValueError, 'Linux root probe requires a complete runtime'):
                root_metadata.replay_case(originals, {'root_observations': ref, 'oracle': {'executable': node}},
                                          root, 'linux-x64', [], supplied, None)

            (base / directory.relative_to(root) / 'oracle/node').unlink()
            del record['sides']['oracle']
            record['commands'] = {}
            record['details'] = {'failure': 'could not provision the owned root'}
            with self.assertRaisesRegex(ValueError, 'Unrecorded owned-root capture'):
                replay(record)
            for path in (base / captures.relative_to(root)).iterdir():
                path.unlink()
            (base / captures.relative_to(root)).rmdir()
            (base / work.relative_to(root) / root_metadata.CONTROL_MARKER).unlink()
            self.assertEqual(replay(record), {'status': 'not_run', 'reason': 'could not provision the owned root'})
            executable = base / directory.relative_to(root) / 'product/qaplet.com'
            executable.write_bytes(b'forgery')
            with self.assertRaisesRegex(ValueError, 'Original digest or length changed'):
                replay(record)
            executable.unlink()
            with self.assertRaises(FileNotFoundError):
                replay(record)
            executable.write_bytes(b'product')
            (executable.parent / 'extra').touch()
            with self.assertRaisesRegex(ValueError, 'Unexpected retained owned root member'):
                replay(record)

    def test_darwin_partial_retention_is_scoped_before_its_source_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            directory = root / root_metadata.CASE
            copied = directory / root_metadata.DARWIN_INPUTS
            retained = {}
            payloads = {}
            for side, name in (('product', 'qaplet.com'), ('oracle', 'node')):
                path = directory / side / name
                path.parent.mkdir(parents=True)
                path.write_bytes(name.encode())
                payloads[side] = {name: identity(path)}
            dyld = root_metadata.DYLD
            system = root_metadata.CACHE_DIRECTORY
            cache = system + '/dyld_shared_cache_arm64e'
            runtime = {}
            for name in (dyld, cache):
                path = copied / name.lstrip('/')
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(name.encode())
                ref = identity(path)
                retained[name] = ref
                runtime[name] = {'source': {**ref, 'path': name}, 'before': {
                    side: {**ref, 'path': str(directory / side / name.lstrip('/'))}
                    for side in payloads
                }}
            record = {'status': 'not_run', 'commands': {}, 'sides': {
                side: {'before': files, 'after': files} for side, files in payloads.items()
            }, 'details': {
                'failure': 'could not finish copying cache input', 'runtime': runtime,
                'privilege': {'mode': 'sudo-drop', 'uid': 501, 'gid': 20},
                'cache_source_directory': system, 'retained_runtime': {dyld: retained[dyld]}
            }}
            file = directory / 'root-observations.json'

            def replay():
                file.write_text(json.dumps(record), encoding='utf-8')
                lane = {'root_observations': identity(file),
                        'oracle': {'executable': payloads['oracle']['node'], 'probe': {}}}
                return root_metadata.replay_case(Originals([]), lane, recorded_path(root), 'darwin-arm64',
                                                 [], payloads['product']['qaplet.com'], None)

            Path(retained[cache]['path']).write_bytes(b'partially copied')
            self.assertEqual(replay(), {'status': 'not_run', 'reason': 'could not finish copying cache input'})
            extra = copied / 'unselected'
            extra.touch()
            with self.assertRaisesRegex(ValueError, 'Unexpected retained Darwin runtime member'):
                replay()
            extra.unlink()
            record['commands'][root_metadata.DARWIN_HASH] = {}
            with self.assertRaisesRegex(ValueError, 'Darwin retained runtime source inventory differs'):
                replay()

    def test_darwin_failed_root_probe_retains_both_copied_node_launches(self):
        with tempfile.TemporaryDirectory() as temporary:
            parent = Path(temporary).resolve()
            directory = parent / '11-root-metadata'
            product, loader, node = (parent / name for name in ('qaplet.com', 'ape', 'node'))
            for path in (product, loader, node):
                path.write_bytes(path.name.encode('ascii'))
            prefix = ['/usr/bin/sudo', '-n', '--', '/usr/sbin/chroot', '-u', '501', '-g', '20', '-G', '20']
            rooted_node = [*prefix, str(directory / 'oracle'), '/node']
            calls = []

            def capture_native(work, argv, *, cwd=None, timeout=root_metadata.TIMEOUT):
                calls.append(argv)
                work.mkdir(exist_ok=True)
                stderr = work / 'stderr.log'
                stdout = work / 'stdout.log'
                stderr.write_bytes(b'')
                stdout.write_bytes(b'v24.21.0\n' if work.name == 'host-node-version' else b'')
                return {'argv': argv, 'exit_code': -9 if argv[:1] == prefix[:1] else 0,
                        'stderr_log': str(stderr), 'stdout_log': str(stdout), 'timed_out': False,
                        'supervisor_reason': None, 'capture': {'truncated': False},
                        'supervisor_cleanup': {'complete': True, 'group_sigkill_sent': True, 'live_group_members_after': 0},
                        'pid': 41043, 'started_at': '2026-12-02T07:11:20.745056+00:00',
                        'finished_at': '2026-12-02T07:11:21.291251+00:00'}

            with (patch.object(root_metadata, 'darwin_runtime', return_value=nullcontext()),
                  patch.object(root_metadata, 'select_privilege',
                               return_value={'mode': 'sudo-drop', 'uid': 501, 'gid': 20}),
                  patch.object(root_metadata, 'capture', side_effect=capture_native)):
                result = root_metadata.collect(directory, 'darwin-arm64', product, [str(loader)], node, [])

            original = json.loads(Path(result['path']).read_bytes())
            self.assertEqual(original['status'], 'not_run')
            self.assertEqual(original['commands']['root-probe']['exit_code'], -9)
            copied_node = str(directory / 'oracle' / 'node')
            self.assertEqual(calls[:3], [[*rooted_node, '-p', root_metadata.PROBE],
                                         [*rooted_node, '--version'], [copied_node, '--version']])
            self.assertEqual(len(calls), 4)
            self.assertEqual(calls[3][:-1], [
                '/usr/bin/log', 'show', '--no-pager', '--style', 'ndjson', '--info', '--debug',
                '--start', '2026-12-02 07:11:19+0000', '--end', '2026-12-02 07:11:23+0000', '--predicate',
            ])
            self.assertIn(json.dumps(copied_node), calls[3][-1])
            self.assertIn('[41043(node)]', calls[3][-1])
            self.assertEqual(original['commands']['root-probe-system-log']['argv'], calls[3])
            self.assertEqual(original['commands']['root-node-version']['exit_code'], -9)
            self.assertEqual(original['commands']['host-node-version']['exit_code'], 0)
            self.assertEqual(Path(original['commands']['host-node-version']['stdout_log']).read_bytes(), b'v24.21.0\n')
            self.assertTrue(all('command' not in row for row in original['sides'].values()))

    def test_real_root_case_is_required_on_each_native_runner(self):
        case = catalog()['cases']['11-root-metadata']
        self.assertIsNone(case['route'])
        self.assertEqual(case['native_route'], {'lane': 'cjs_root_metadata', 'targets': list(TARGETS)})
        workflow = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())
        steps = workflow['jobs']['native']['steps']
        step, = [step for step in steps if '--lane cjs-root-metadata ' in step.get('run', '')]
        self.assertEqual(step['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' "
                                     "&& steps.download-oracle.outcome == 'success' }}")
        self.assertIn('--target ${{ matrix.target }}', step['run'])
        self.assertIn('--oracle-receipt out/m3-ci/oracle/acquisition.json', step['run'])
        self.assertNotIn('continue-on-error', step)

    def test_cryptex_diagnostic_rejects_a_mismatched_runner_before_reading_or_staging_inputs(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            output = base / 'diagnostic'
            diagnostic = ROOT / 'scripts/m3_darwin_cryptex_diagnostic.py'
            result = subprocess.run([sys.executable, str(diagnostic), '--target', 'darwin-arm64',
                                     '--runner', 'macos-15-intel', '--lane', str(base / 'absent-lane'),
                                     '--output', str(output), '--scratch', str(base / 'absent-scratch')],
                                    capture_output=True, timeout=10, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            evidence = json.loads((output / 'observations.json').read_bytes())
            self.assertEqual(evidence['status'], 'not_run')
            self.assertEqual(evidence['reason']['code'], 'unsupported_runner')
            self.assertFalse(evidence['acceptance_evidence'])
            self.assertEqual(evidence['commands'], {})
            self.assertEqual(sorted(p.name for p in base.iterdir()), ['diagnostic'])

    @contextmanager
    def cryptex_image_fixture(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            preboot = base / 'Preboot'
            group = '9F2FF5E7-4B69-475B-B295-183ED7AF3A36'
            cryptex_dir = preboot / group / 'cryptex1'
            current = cryptex_dir / 'installed'
            current.mkdir(parents=True)
            for directory in (preboot, preboot / group, cryptex_dir, current):
                directory.chmod(0o755)
            (cryptex_dir / 'current').symlink_to(current.name, target_is_directory=True)
            source = current / 'installed.dmg'
            source.write_bytes(b'full installed image')
            source.chmod(0o644)
            alias = current / 'os.dmg'
            alias.symlink_to(source.name)
            work = base / 'work'
            work.mkdir(mode=0o700)
            plist = base / 'boot-volume-group.plist'
            plist.write_bytes(plistlib.dumps({'APFSVolumeGroupID': group}))
            receipt = {'timed_out': False, 'supervisor_reason': None, 'supervisor_cleanup': {'complete': True},
                       'exit_code': 0, 'stdout_log': str(plist)}
            report = {}

            def select():
                with patch.object(cryptex, 'PREBOOT', preboot):
                    return cryptex.installed_image(lambda _name, _argv: receipt, work, report, time.monotonic() + 10)

            yield SimpleNamespace(preboot=preboot, cryptex_dir=cryptex_dir, source=source, alias=alias,
                                  select=select, work=work, report=report)

    @unittest.skipUnless(hasattr(os, 'geteuid') and os.geteuid() == 0, 'requires a POSIX root fixture')
    def test_cryptex_image_copies_an_installer_owned_leaf_alias_inside_the_boot_group(self):
        with self.cryptex_image_fixture() as fixture:
            image = fixture.select()
            self.assertEqual(image, fixture.work / 'os.dmg')
            self.assertEqual(image.read_bytes(), b'full installed image')
            observed = fixture.report['image']
            self.assertEqual(observed['selected'], str(fixture.cryptex_dir / 'current/os.dmg'))
            self.assertEqual(observed['canonical'], str(fixture.source))
            self.assertEqual((observed['selected_stat']['kind'], observed['selected_stat']['uid']), ('symlink', 0))
            self.assertEqual((observed['source_stat']['kind'], observed['source_stat']['mode']), ('regular', 0o644))
            self.assertTrue(observed['guards']['before_copy'])
            self.assertTrue(observed['guards']['after_copy'])

    @unittest.skipUnless(hasattr(os, 'geteuid') and os.geteuid() == 0, 'requires a POSIX root fixture')
    def test_cryptex_image_accepts_current_through_a_protected_directory_and_parent(self):
        with self.cryptex_image_fixture() as fixture:
            current = fixture.cryptex_dir / 'current'
            (fixture.source.parent / 'subdir').mkdir(mode=0o755)
            current.unlink()
            current.symlink_to('installed/subdir/..', target_is_directory=True)

            self.assertEqual(fixture.select().read_bytes(), b'full installed image')
            self.assertEqual(fixture.report['image']['canonical'], str(fixture.source))

    @unittest.skipUnless(hasattr(os, 'geteuid') and os.geteuid() == 0, 'requires a POSIX root fixture')
    def test_cryptex_image_refuses_an_exact_alias_whose_followed_stat_differs(self):
        with self.cryptex_image_fixture() as fixture:
            replacement = fixture.source.with_name('replacement.dmg')
            replacement.write_bytes(b'other image')
            selected = fixture.cryptex_dir / 'current/os.dmg'
            actual_stat = Path.stat

            def stat_with_installer_change(path, *, follow_symlinks=True):
                observed = replacement if path == selected and follow_symlinks else path
                return actual_stat(observed, follow_symlinks=follow_symlinks)

            with patch.object(Path, 'stat', stat_with_installer_change):
                with self.assertRaisesRegex(ValueError, 'protected physical regular file'):
                    fixture.select()
            self.assertFalse((fixture.work / 'os.dmg').exists())
            self.assertIs(fixture.report['image']['guards']['selected_resolves_to_source'], False)

    @unittest.skipUnless(hasattr(os, 'geteuid') and os.geteuid() == 0, 'requires a POSIX root fixture')
    def test_cryptex_image_refuses_an_unproven_leaf_before_copy(self):
        for kind, failed_guard in (('outside', 'source_path_proven'), ('writable', 'source_protected_mode'),
                                   ('symlink_chain', 'source_regular'), ('non_root_alias', 'selected_root_owned'),
                                   ('non_root_source', 'source_root_owned'), ('directory_suffix', 'source_path_proven'),
                                   ('workspace', 'private_workspace')):
            with self.subTest(kind=kind), self.cryptex_image_fixture() as fixture:
                if kind == 'outside':
                    outside = fixture.preboot / 'outside.dmg'
                    outside.write_bytes(b'another image on the same Preboot filesystem')
                    outside.chmod(0o644)
                    fixture.alias.unlink()
                    fixture.alias.symlink_to(outside)
                elif kind == 'writable':
                    fixture.source.chmod(0o664)
                elif kind == 'symlink_chain':
                    target = fixture.source.with_name('target.dmg')
                    fixture.source.rename(target)
                    fixture.source.symlink_to(target.name)
                elif kind == 'non_root_alias':
                    os.chown(fixture.alias, 1, 0, follow_symlinks=False)
                elif kind == 'non_root_source':
                    os.chown(fixture.source, 1, 0)
                elif kind == 'directory_suffix':
                    fixture.alias.unlink()
                    fixture.alias.symlink_to(fixture.source.name + '/')
                else:
                    fixture.work.chmod(0o775)

                with self.assertRaisesRegex(ValueError, 'protected physical regular file|physical private workspace'):
                    fixture.select()
                self.assertFalse((fixture.work / 'os.dmg').exists())
                self.assertIs(fixture.report['image']['guards'][failed_guard], False)
                if kind in ('outside', 'directory_suffix'):
                    link = fixture.report['image']['selected_link']
                    self.assertEqual(link, {'rejected_path_class': 'outside_cryptex' if kind == 'outside'
                                            else 'regular_target_directory_suffix'})

    @unittest.skipUnless(hasattr(os, 'geteuid') and os.geteuid() == 0, 'requires a POSIX root fixture')
    def test_cryptex_image_refuses_an_installed_identity_changed_during_copy(self):
        for kind in ('alias', 'source'):
            with self.subTest(kind=kind), self.cryptex_image_fixture() as fixture:
                replacement = fixture.source.with_name('replacement.dmg')
                replacement.write_bytes(b'another protected image')
                replacement.chmod(0o644)
                original = cryptex.bounded_identity

                def copy_with_installer_change(path, deadline, **options):
                    identity = original(path, deadline, **options)
                    if options.get('copy_to') is not None:
                        if kind == 'alias':
                            fixture.alias.unlink()
                            fixture.alias.symlink_to(replacement.name)
                        else:
                            replacement.replace(fixture.source)
                    return identity

                with patch.object(cryptex, 'bounded_identity', side_effect=copy_with_installer_change):
                    with self.assertRaisesRegex(ValueError, 'changed around the private copy'):
                        fixture.select()
                observed = fixture.report['image']
                self.assertIs(observed['guards']['before_copy'], True)
                self.assertIs(observed['guards']['after_copy'], False)

    def test_cryptex_diagnostic_only_tries_live_apfs_for_the_initial_boot_group_guard(self):
        for owner, mode, kind, device, failed_guard, expected in (
            (0, 0o777, 'directory', 8, 'physical_boot_group', True),
            (501, 0o755, 'directory', 8, 'physical_boot_group', True),
            (0, 0o755, 'directory', 8, 'physical_boot_group', False),
            (0, 0o777, 'symlink', 8, 'physical_boot_group', False),
            (0, 0o777, 'directory', 9, 'physical_boot_group', False),
            (0, 0o777, 'directory', 8, 'source_protected_mode', False),
            (0, 0o777, 'directory', 8, 'physical_preboot', False),
        ):
            with self.subTest(owner=owner, mode=oct(mode), kind=kind, device=device, failed_guard=failed_guard):
                with tempfile.TemporaryDirectory() as temp:
                    base = Path(temp).resolve()
                    scratch = base / 'scratch'
                    scratch.mkdir()
                    output = base / 'results' / 'diagnostic'
                    output.mkdir(parents=True)
                    args = SimpleNamespace(target='darwin-arm64', runner='macos-15', scratch=scratch, lane=base / 'lane')
                    report = {'status': 'not_run', 'reason': None, 'acceptance_evidence': False, 'commands': {}}

                    def rejected_image(_run, _work, observations, _deadline):
                        observations['image'] = {
                            'guards': {'physical_preboot': True, failed_guard: False},
                            'preboot_stat': {'uid': 0, 'mode': 0o755, 'kind': 'directory', 'device': 8},
                            'boot_group_stat': {'uid': owner, 'mode': mode, 'kind': kind, 'device': device},
                        }
                        raise ValueError('The current boot group OS image is not a protected physical regular file')

                    host_os = SimpleNamespace(environ={'RUNNER_TEMP': str(scratch)})
                    with (patch.object(cryptex, 'os', host_os),
                          patch.object(cryptex.node_oracle, 'measured_host', return_value={}),
                          patch.object(cryptex.node_oracle, 'require_native_host'),
                          patch.object(cryptex, 'prior_failure', return_value=({}, {}, {})),
                          patch.object(cryptex, 'capture', return_value={
                              'exit_code': 0, 'supervisor_cleanup': {'complete': True}}),
                          patch.object(cryptex, 'succeeded', return_value=True),
                          patch.object(cryptex, 'stdout', return_value=b'ProductVersion: 15.8.2\n'),
                          patch.object(cryptex, 'version_observed', return_value=True),
                          patch.object(cryptex, 'installed_image', side_effect=rejected_image),
                          patch.object(cryptex, 'diagnose_live_apfs') as live):
                        cryptex.collect(args, output, report)
                    self.assertEqual(live.called, expected)

    def test_cryptex_live_os_alias_only_accepts_an_exact_known_physical_target(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            alias = base / 'Preboot' / 'Cryptexes' / 'OS'
            known = base / 'Cryptexes' / 'OS'
            rejected = base / 'other' / 'OS'
            allowed = {alias, known, *alias.parents, *known.parents}
            for link, chained, accepted in (
                (str(known), False, True),
                (os.path.relpath(known, alias.parent), False, True),
                (str(rejected), False, False),
                (str(known.parent / '..' / known.parent.name / known.name), False, False),
                (str(known), True, False),
            ):
                with self.subTest(link=link, chained=chained):
                    def native_stat(path):
                        self.assertIn(path, allowed)
                        mode = stat.S_IFLNK if path == alias or (chained and path == known) else stat.S_IFDIR
                        return SimpleNamespace(st_mode=mode | 0o755, st_uid=0, st_dev=1)

                    with (patch.object(cryptex, 'CRYPTEX', alias),
                          patch.object(root_metadata, 'CRYPTEX_PREFIXES', (str(alias), str(known))),
                          patch.object(Path, 'lstat', native_stat),
                          patch.object(os, 'readlink', return_value=link)):
                        if accepted:
                            self.assertEqual(cryptex.live_cryptex_path(), known)
                        else:
                            with self.assertRaisesRegex(ValueError, 'exact system path|chained live OS Cryptex alias'):
                                cryptex.live_cryptex_path()

    def test_cryptex_live_apfs_preserves_native_result_and_requires_exact_cleanup(self):
        for outcome in ('mounted', 'already-mounted', 'wrong-source', 'snapshot', 'non-block', 'writable-stat',
                        'ambiguous', 'unreaped', 'incomplete-group', 'deadline', 'preexisting-nested',
                        'ambiguous-native-mount-row', 'original-disappeared', 'original-lost-before-unmount',
                        'nonempty-destination', 'busy-live-changed', 'busy-live-moved', 'busy-private-changed',
                        'busy-unpinned-live-changed', 'control-incomplete'):
            with self.subTest(outcome=outcome), tempfile.TemporaryDirectory() as temp:
                base = Path(temp).resolve()
                scratch = base / 'scratch'
                output = base / 'results' / 'diagnostic'
                live = base / 'native' / 'OS'
                scratch.mkdir()
                output.mkdir(parents=True)
                live.mkdir(parents=True)
                owner = scratch.stat().st_uid
                args = SimpleNamespace(target='darwin-arm64', runner='macos-15', scratch=scratch, lane=base / 'lane')
                privilege = {'uid': owner}
                lock = {'version': 'v24.21.0', 'flags': []}
                report = {'status': 'not_run', 'reason': None, 'acceptance_evidence': False, 'commands': {}}
                device = '/dev/disk9s1'
                mount = None
                attached = False
                original_present = True
                private_changed = False
                preexisting = None
                elapsed = 0

                def blocked_image(_run, work, observations, _deadline):
                    nonlocal preexisting
                    if outcome in ('preexisting-nested', 'ambiguous-native-mount-row'):
                        preexisting = work / 'root' / 'System'
                        preexisting.mkdir()
                        (preexisting / 'sentinel').touch()
                    observations['image'] = {
                        'guards': {'physical_preboot': True, 'physical_boot_group': False},
                        'preboot_stat': {'uid': 0, 'mode': 0o755, 'kind': 'directory', 'device': 8},
                        'boot_group_stat': {'uid': 0, 'mode': 0o777, 'kind': 'directory', 'device': 8},
                    }
                    raise ValueError('The current boot group OS image is not a protected physical regular file')

                original_lstat, original_resolve = Path.lstat, Path.resolve
                live_info = original_lstat(live)
                fields = ('st_ino', 'st_mode', 'st_uid', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
                volume = dict(zip(fields, (84, stat.S_IFDIR | 0o755, 0, 128, 34567, 45678), strict=True))
                volume['st_dev'] = live_info.st_dev + 1

                def native_stat(path):
                    if path == Path(device):
                        kind = stat.S_IFREG if outcome == 'non-block' else stat.S_IFBLK
                        return SimpleNamespace(**(volume | {'st_mode': kind | 0o640, 'st_rdev': 9324}))
                    if path == live:
                        return SimpleNamespace(**volume)
                    if path == mount and attached:
                        return SimpleNamespace(**(volume | {'st_ctime_ns': volume['st_ctime_ns'] + private_changed}))
                    info = original_lstat(path)
                    # Windows does not expose the fixture's POSIX directory permissions.
                    if os.name == 'nt' and path.is_relative_to(scratch) and stat.S_ISDIR(info.st_mode):
                        return SimpleNamespace(**({field: getattr(info, field) for field in fields}
                                                 | {'st_dev': info.st_dev, 'st_mode': stat.S_IFDIR | 0o700}))
                    return info

                def native_resolve(path, *, strict=False):
                    return path if path == Path(device) else original_resolve(path, strict=strict)

                def supervise(argv, directory, timeout, *_stdio, **_kwargs):
                    nonlocal attached, mount, elapsed, original_present, private_changed
                    name = directory.name
                    exit_code = 0
                    error = b''
                    data = b''
                    if name == 'os-build':
                        data = b'ProductVersion: 15.8.2\n'
                    elif name in ('host-node-version', 'root-node-version'):
                        data = b'v24.21.0\n'
                    elif name == 'mount-live-apfs':
                        mount = Path(argv[-1])
                        self.assertEqual(argv, ['/usr/bin/sudo', '-n', '--', '/sbin/mount_apfs', '-o',
                                                'rdonly,nobrowse,nofollow', '/dev/disk9s1', str(mount)])
                        self.assertTrue(mount.is_relative_to(scratch))
                        self.assertFalse(any(mount.iterdir()))
                        attached = outcome != 'already-mounted'
                        if outcome == 'already-mounted':
                            exit_code, error = 1, b'mount_apfs: Resource busy\n'
                        elif outcome == 'busy-unpinned-live-changed':
                            exit_code = 1
                        elif outcome == 'unreaped':
                            exit_code = None
                        elif outcome == 'deadline':
                            elapsed = cryptex.WORK_SECONDS
                    elif name == 'unmount-live-apfs':
                        self.assertEqual(argv, ['/usr/bin/sudo', '-n', '--', '/sbin/umount', str(mount)])
                        self.assertTrue(attached)
                        if outcome in ('busy-live-changed', 'busy-live-moved', 'busy-private-changed',
                                       'busy-unpinned-live-changed'):
                            exit_code, error = 1, b'umount: Resource busy\n'
                            original_present = outcome == 'busy-private-changed'
                            private_changed = outcome == 'busy-private-changed'
                        else:
                            attached = False
                            if outcome == 'original-disappeared':
                                original_present = False
                            elif outcome == 'nonempty-destination':
                                (mount / 'unexpected').touch()
                    elif name == 'unmount-live-apfs-retry':
                        self.assertIn(outcome, ('busy-live-changed', 'busy-live-moved'))
                        self.assertEqual(argv, ['/usr/bin/sudo', '-n', '--', '/sbin/umount', str(mount)])
                        self.assertTrue(attached)
                        attached = False
                    elif name.startswith('live-apfs-'):
                        self.assertEqual(argv, ['/sbin/mount'])
                        options = 'apfs, local, read-only, nobrowse'
                        if outcome == 'snapshot':
                            options += ', snapshot'
                        mounts = [f'/dev/disk1 on {base} (apfs, local)']
                        if original_present:
                            mounts.append(f'{device} on {live} ({options})')
                        elif outcome == 'busy-live-moved':
                            mounts.append(f'{device} on {live.with_name("moved")} ({options})')
                        if preexisting is not None:
                            source = '/dev/disk4s1'
                            if outcome == 'ambiguous-native-mount-row':
                                source = f'{base / "source"} on {base / "suffix"}'
                            mounts.append(f'{source} on {preexisting} ({options})')
                        if attached:
                            source = '/dev/disk8s1' if outcome == 'wrong-source' else device
                            mounts.append(f'{source} on {mount} ({options})')
                            if outcome == 'ambiguous':
                                mounts.append(f'{device} on {mount} ({options})')
                        data = ('\n'.join(mounts) + '\n').encode()
                    out, err = directory.with_suffix('.stdout'), directory.with_suffix('.stderr')
                    out.write_bytes(data)
                    err.write_bytes(error)
                    retired = exit_code is not None and (name, outcome) not in (
                        ('mount-live-apfs', 'incomplete-group'), ('root-probe', 'control-incomplete'))
                    return {'argv': argv, 'timed_out': False, 'supervisor_reason': None,
                            'supervisor_cleanup': {'complete': retired}, 'exit_code': exit_code,
                            'stdout_log': str(out), 'stderr_log': str(err), 'timeout': timeout,
                            'logs': {'stderr': {'size_bytes': len(error)}}}

                real_controls = cryptex.controls

                def finish_controls(*control_args):
                    nonlocal original_present
                    if outcome == 'original-lost-before-unmount':
                        original_present = False
                    if outcome == 'control-incomplete':
                        real_controls(*control_args)

                host_os = SimpleNamespace(environ={'RUNNER_TEMP': str(scratch)}, fsdecode=os.fsdecode,
                                          ST_RDONLY=1, statvfs=lambda _: SimpleNamespace(
                                              f_flag=int(outcome != 'writable-stat')))
                with (patch.object(cryptex, 'os', host_os),
                      patch.object(cryptex, 'live_cryptex_path', return_value=live),
                      patch.object(cryptex, 'prior_failure', return_value=({}, privilege, lock)),
                      patch.object(cryptex, 'installed_image', side_effect=blocked_image),
                      patch.object(cryptex, 'verify_runtime') as runtime,
                      patch.object(cryptex, 'controls', side_effect=finish_controls) as controls,
                      patch.object(root_metadata, 'chroot_prefix', return_value=['/usr/bin/sudo', 'chroot']),
                      patch.object(cryptex.time, 'monotonic', side_effect=lambda: elapsed),
                      patch.object(cryptex.time, 'sleep'),
                      patch.object(cryptex.node_oracle, 'measured_host', return_value={}),
                      patch.object(cryptex.node_oracle, 'require_native_host'),
                      patch.object(cryptex.node_oracle, 'supervised', side_effect=supervise),
                      patch.object(Path, 'lstat', native_stat),
                      patch.object(Path, 'resolve', native_resolve)):
                    cryptex.collect(args, output, report)
                self.assertFalse(report['acceptance_evidence'])
                commands = report['commands']
                if outcome in ('snapshot', 'non-block', 'writable-stat'):
                    self.assertEqual(report['reason']['code'], 'live_apfs_source_unproven')
                    self.assertNotIn('mount-live-apfs', commands)
                    self.assertEqual(list(scratch.iterdir()), [])
                    continue
                if outcome in ('preexisting-nested', 'ambiguous-native-mount-row'):
                    self.assertEqual(report['reason']['code'], 'cleanup_unconfirmed')
                    self.assertIn('live-apfs-before-destination', commands)
                    self.assertNotIn('live-apfs-before', commands)
                    self.assertFalse(any(command['argv'][0] == '/usr/bin/sudo' for command in commands.values()))
                    self.assertEqual([path.name for path in preexisting.iterdir()], ['sentinel'])
                    if outcome == 'ambiguous-native-mount-row':
                        self.assertEqual(report['reason']['prior']['detail'], 'Unrecognized native mount table entry')
                    continue
                self.assertIn('mount-live-apfs', commands, report['reason'])
                if outcome == 'control-incomplete':
                    self.assertTrue(commands['mount-live-apfs']['supervisor_cleanup']['complete'])
                    self.assertFalse(commands['root-probe']['supervisor_cleanup']['complete'])
                    self.assertNotIn('unmount-live-apfs', commands)
                    self.assertTrue(attached)
                    self.assertEqual(report['status'], 'not_run')
                    self.assertEqual(report['reason']['code'], 'cleanup_unconfirmed')
                    self.assertIn('root-probe', report['reason']['detail'])
                    self.assertTrue(Path(report['retained_scratch']).is_dir())
                    continue
                played_controls = outcome in ('mounted', 'original-disappeared', 'original-lost-before-unmount',
                                              'nonempty-destination', 'busy-live-changed', 'busy-live-moved',
                                              'busy-private-changed')
                self.assertEqual(runtime.called, played_controls)
                self.assertEqual(controls.called, played_controls)
                self.assertEqual(report['status'], 'observed' if outcome == 'mounted' else 'not_run')
                clean = outcome in ('mounted', 'already-mounted', 'deadline')
                self.assertEqual(report['cleanup']['complete'], clean)
                self.assertEqual('unmount-live-apfs' in commands,
                                 played_controls or outcome in ('deadline', 'busy-unpinned-live-changed'))
                self.assertEqual(attached, outcome in ('ambiguous', 'wrong-source', 'unreaped', 'incomplete-group',
                                                       'busy-private-changed', 'busy-unpinned-live-changed'))
                if clean:
                    self.assertEqual(list(scratch.iterdir()), [])
                    self.assertTrue(report['cleanup']['attachment_absent'])
                    self.assertIsNone(report['live_apfs']['after-cleanup']['private'])
                    self.assertEqual(report['live_apfs']['before']['live'], report['live_apfs']['after-cleanup']['live'])
                else:
                    self.assertEqual(report['reason']['code'], 'cleanup_unconfirmed')
                    self.assertEqual(Path(report['retained_scratch']).parent, scratch)
                if outcome == 'already-mounted':
                    receipt = commands['mount-live-apfs']
                    self.assertEqual(report['reason']['code'], 'live_apfs_mount_unproven')
                    self.assertEqual(receipt['exit_code'], 1)
                    self.assertEqual(Path(receipt['stderr_log']).read_bytes(), b'mount_apfs: Resource busy\n')
                elif outcome in ('original-disappeared', 'original-lost-before-unmount'):
                    self.assertTrue(report['cleanup']['attachment_absent'])
                    self.assertFalse(report['cleanup']['original_live_unchanged'])
                elif outcome in ('busy-live-changed', 'busy-live-moved'):
                    self.assertIn('live-apfs-before-cleanup-retry', commands)
                    self.assertIn('unmount-live-apfs-retry', commands)
                    self.assertTrue(report['cleanup']['attachment_absent'])
                    self.assertFalse(report['cleanup']['original_live_unchanged'])
                elif outcome in ('busy-private-changed', 'busy-unpinned-live-changed'):
                    self.assertIn('live-apfs-before-cleanup-retry', commands)
                    self.assertNotIn('unmount-live-apfs-retry', commands)
                    if outcome == 'busy-unpinned-live-changed':
                        self.assertNotIn('mount', report)
                        self.assertFalse(report['cleanup']['original_live_unchanged'])
                elif outcome == 'deadline':
                    self.assertNotIn('live-apfs-after', commands)
                    self.assertEqual(commands['unmount-live-apfs']['timeout'], 30)

    def test_cryptex_diagnostic_preserves_scratch_without_proven_attach_supervisor_cleanup(self):
        for outcome in ('owned', 'absent', 'ambiguous', 'incomplete', 'unreaped'):
            with self.subTest(outcome=outcome):
                self.check_cryptex_attachment_cleanup(outcome)

    def test_cryptex_diagnostic_reserves_cleanup_when_work_exhausts_its_deadline(self):
        self.check_cryptex_attachment_cleanup('deadline')

    def test_cryptex_diagnostic_preserves_scratch_without_proven_control_cleanup(self):
        for outcome in ('host-node-incomplete', 'control-capture-failed'):
            with self.subTest(outcome=outcome):
                self.check_cryptex_attachment_cleanup(outcome)

    def test_cryptex_diagnostic_removes_scratch_after_retired_host_control_failure(self):
        self.check_cryptex_attachment_cleanup('host-node-retired-failure')

    def test_cryptex_diagnostic_runs_with_the_runner_sip_setting(self):
        for observed in (
            b'System Integrity Protection status: enabled.\n',
            b'System Integrity Protection status: disabled.\n',
            b'System Integrity Protection status: unknown (Custom Configuration).\n'
            b'Configuration:\n\tFilesystem Protections: enabled\n',
        ):
            with self.subTest(observed=observed):
                self.check_cryptex_attachment_cleanup('deadline', sip_stdout=observed)

    def check_cryptex_attachment_cleanup(
            self, outcome, *, sip_stdout=b'System Integrity Protection status: enabled.\n'):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            scratch = base / 'scratch'
            output = base / 'results' / 'diagnostic'
            scratch.mkdir()
            output.mkdir(parents=True)
            args = SimpleNamespace(target='darwin-arm64', runner='macos-15', scratch=scratch, lane=base / 'lane')
            privilege = {'uid': scratch.stat().st_uid}
            lock = {'version': 'v24.21.0', 'flags': []}
            report = {'status': 'not_run', 'reason': None, 'commands': {}}
            attached = False
            calls = []
            mount = None
            image = None
            elapsed = 0
            timeouts = {}

            def installed(_run, work, _report, *_deadline):
                nonlocal elapsed, image
                if outcome == 'deadline':
                    elapsed = 450
                image = work / 'os.dmg'
                image.write_bytes(b'image')
                return image

            def device_names():
                return {'/dev/disk1', '/dev/disk9'} if attached else {'/dev/disk1'}

            original_stat = root_metadata.stat_identity

            def mount_stat(path):
                current = original_stat(path)
                return [current[0] + 1, current[1]] if path == mount and attached and outcome != 'ambiguous' else current

            def supervise(argv, directory, timeout, *_stdio, **_kwargs):
                nonlocal attached, elapsed, mount
                name = directory.name
                calls.append(name)
                timeouts[name] = timeout
                if name == 'attach':
                    mount = Path(argv[argv.index('-mountpoint') + 1])
                    attached = outcome != 'absent'
                    if outcome == 'deadline':
                        elapsed = 600
                    elif outcome not in ('incomplete', 'unreaped', 'control-capture-failed'):
                        raise OSError('failed to hash the attach stdout log')
                if name == 'root-probe' and outcome == 'control-capture-failed':
                    raise OSError('failed to hash the root probe stdout log')
                if name == 'detach':
                    self.assertEqual(argv, [cryptex.HDIUTIL, 'detach', '/dev/disk9'])
                    attached = False
                if name == 'attach' or name.startswith('attachment-'):
                    entries = [{'dev-entry': '/dev/disk9',
                                'mount-point': str(mount if outcome != 'ambiguous' else base / 'other')}]
                    data = plistlib.dumps({'system-entities': entries} if name == 'attach' else {
                        'images': [{'image-path': str(image), 'system-entities': entries}] if attached else []})
                else:
                    data = {'os-build': b'ProductName:\t\tmacOS\nProductVersion:\t\t15.8.2\n'
                                        b'BuildVersion:\t\t24H232\n',
                            'sip-status': sip_stdout,
                            'host-node-version': b'v24.21.0\n',
                            'root-node-version': b'v24.21.0\n',
                            'mounted-filesystems': f'/dev/disk9 on {mount} (apfs, read-only)\n'.encode(),
                            'mounted-filesystems-before-detach':
                                f'/dev/disk9 on {mount} (apfs, read-only)\n'.encode()}.get(name, b'')
                log = directory.with_suffix('.log')
                log.write_bytes(data)
                exit_code = 0
                if name == 'attach' and outcome == 'unreaped':
                    exit_code = None
                if name == 'host-node-version' and outcome == 'host-node-retired-failure':
                    exit_code = -9
                return {'argv': argv, 'timed_out': False, 'supervisor_reason': None,
                        'supervisor_cleanup': {'complete': (name, outcome) not in (
                            ('attach', 'incomplete'), ('host-node-version', 'host-node-incomplete'))},
                        'exit_code': exit_code,
                        'stdout_log': str(log), 'logs': {'stderr': {'size_bytes': 0}}}

            host_os = SimpleNamespace(environ={'RUNNER_TEMP': str(scratch)})
            with (patch.object(cryptex, 'os', host_os),
                  patch.object(cryptex.time, 'monotonic', side_effect=lambda: elapsed),
                  patch.object(cryptex.node_oracle, 'measured_host', return_value={}),
                  patch.object(cryptex.node_oracle, 'require_native_host'),
                  patch.object(cryptex, 'prior_failure', return_value=({}, privilege, lock)),
                  patch.object(cryptex, 'installed_image', side_effect=installed),
                  patch.object(cryptex, 'devices', side_effect=device_names),
                  patch.object(cryptex, 'verify_runtime'),
                  patch.object(root_metadata, 'chroot_prefix', return_value=['/usr/bin/sudo', 'chroot']),
                  patch.object(root_metadata, 'stat_identity', side_effect=mount_stat),
                  patch.object(cryptex.node_oracle, 'supervised', side_effect=supervise)):
                cryptex.collect(args, output, report)

            sip = report['commands']['sip-status']
            self.assertEqual(sip['argv'], ['/usr/bin/csrutil', 'status'])
            self.assertEqual(Path(sip['stdout_log']).read_bytes(), sip_stdout)
            if outcome == 'host-node-retired-failure':
                self.assertNotIn('attach', calls)
                self.assertEqual(report['reason']['code'], 'host_node_control_failed')
                self.assertEqual(list(scratch.iterdir()), [])
                return
            if outcome in ('host-node-incomplete', 'control-capture-failed'):
                name = 'host-node-version' if outcome == 'host-node-incomplete' else 'root-probe'
                self.assertIn(name, calls)
                self.assertNotIn('detach', calls)
                self.assertEqual(report['status'], 'not_run')
                self.assertEqual(report['reason']['code'], 'cleanup_unconfirmed')
                self.assertIn(name, report['reason']['detail'])
                self.assertTrue(Path(report['retained_scratch']).is_dir())
                if outcome == 'host-node-incomplete':
                    self.assertNotIn('attach', calls)
                else:
                    self.assertTrue(report['commands']['attach']['supervisor_cleanup']['complete'])
                    self.assertNotIn(name, report['commands'])
                    self.assertTrue(attached)
                return
            self.assertIn('attachment-before-cleanup', calls, report['reason'])
            self.assertEqual(report['status'], 'not_run')
            self.assertEqual(attached, outcome == 'ambiguous')
            self.assertEqual('detach' in calls, outcome in ('owned', 'incomplete', 'unreaped', 'deadline'))
            self.assertEqual(report['cleanup']['complete'], outcome == 'deadline')
            self.assertEqual(report['cleanup'].get('attachment_absent'), None if outcome == 'ambiguous' else True)
            if outcome == 'deadline':
                self.assertEqual(report['reason']['code'], 'attachment_unproven')
                self.assertFalse(image.exists())
                self.assertLess(timeouts['attach'], 150)
                self.assertNotIn('attachment-after', calls)
                self.assertEqual(timeouts['detach'], 30)
                self.assertIn('attachment-after-cleanup', calls)
            else:
                self.assertEqual(report['reason']['code'], 'cleanup_unconfirmed')
                self.assertEqual(Path(report['retained_scratch']), image.parent)
                self.assertTrue(image.exists())

    def test_darwin_system_paths_are_exact_and_receipt_only_cache_does_not_prove_custody(self):
        directory = PurePosixPath('/runner/11-root-metadata')
        system = '/private/preboot/Cryptexes/OS/System/Library/dyld'
        dyld = '/usr/lib/dyld'
        cache = '/System/Library/dyld/dyld_shared_cache_arm64e'
        runtime = {}
        for dest, src in ((dyld, dyld), (cache, system + '/dyld_shared_cache_arm64e')):
            identity = {'size_bytes': 1024, 'sha256': 'a' * 64}
            copies = {side: {**identity, 'path': str(directory / side / dest.lstrip('/'))}
                      for side in ('product', 'oracle')}
            runtime[dest] = {'source': {**identity, 'path': src}, 'before': copies, 'after': copies}
        detail = {'runtime': runtime, 'cache_source_directory': system}
        originals = Originals([])
        observed, command = verify_darwin_runtime(originals, directory.parent, directory, 'darwin-arm64',
                                                  detail, {}, set())
        self.assertEqual(observed['retained'], {})
        self.assertEqual(set(observed['missing']), {dyld, cache})
        self.assertIsNone(command)
        detail['privilege'] = {'mode': 'sudo-drop', 'uid': 501, 'gid': 20}
        with self.assertRaisesRegex(ValueError, 'Missing Darwin cache ownership observations'):
            root_metadata.replay_posix(originals, directory.parent, directory, 'darwin-arm64',
                                            detail, {}, {}, [], {}, set())
        runtime[dyld]['source']['path'] = '/tmp/dyld'
        with self.assertRaisesRegex(ValueError, 'Darwin dyld source differs'):
            verify_darwin_runtime(originals, directory.parent, directory, 'darwin-arm64', detail, {}, set())
        detail['cache_source_directory'] = '/System/user-chosen/dyld'
        with self.assertRaisesRegex(ValueError, 'outside the system runtime directories'):
            verify_darwin_runtime(originals, directory.parent, directory, 'darwin-arm64', detail, {}, set())

    def test_file_only_transport_preserves_bounded_control_capture(self):
        system = platform.system()
        name = platform.machine().lower()
        arch = 'aarch64' if name in ('aarch64', 'arm64') else 'x86_64'
        target = next((key for key, host in TARGETS.items() if host == (system, arch)), None)
        if target is None:
            self.skipTest('Requires a native matrix target')
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary).resolve()
            root = base / 'original'
            root.mkdir()
            cwd = root / 'control'
            argv = [sys.executable, '-c', 'pass']
            command = capture(cwd, argv)
            archive = base / 'files.zip'
            with zipfile.ZipFile(archive, 'x') as z:
                for path in root.rglob('*'):
                    if path.is_file():
                        z.write(path, path.relative_to(root).as_posix())
            restored = base / 'restored'
            with zipfile.ZipFile(archive) as z:
                z.extractall(restored)
            mapped = Originals([f'{root}={restored}'])
            self.assertEqual(replay_control(mapped, command, recorded_path(root), recorded_path(cwd),
                                            target, argv, set()), (b'', b''))


if __name__ == '__main__':
    unittest.main()
