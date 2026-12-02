# SPDX-License-Identifier: MIT
"""Guard native CommonJS root metadata coverage."""
from contextlib import nullcontext
import json
import platform
from pathlib import Path, PurePosixPath
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import m3_cjs_root_metadata as root_metadata
from m3_cjs_root_metadata import capture, replay_control, verify_darwin_runtime
from m3_native_matrix import Originals, TARGETS, catalog, recorded_path
from workflow_support import identity


class NativeCjsRootMetadata(unittest.TestCase):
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

            def capture_native(work, argv, *, cwd=None):
                calls.append(argv)
                work.mkdir(exist_ok=True)
                stderr = work / 'stderr.log'
                stdout = work / 'stdout.log'
                stderr.write_bytes(b'')
                stdout.write_bytes(b'v24.21.0\n' if work.name == 'host-node-version' else b'')
                return {'argv': argv, 'exit_code': -9 if argv[:1] == prefix[:1] else 0,
                        'stderr_log': str(stderr), 'stdout_log': str(stdout), 'timed_out': False,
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
                                       detail, {}, {}, [], set())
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
