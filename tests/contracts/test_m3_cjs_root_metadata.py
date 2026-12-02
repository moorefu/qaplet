# SPDX-License-Identifier: MIT
"""Guard native CommonJS root metadata coverage."""
import json
import platform
from pathlib import Path, PurePosixPath
import sys
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from m3_cjs_root_metadata import capture, replay_control, verify_darwin_runtime
from m3_native_matrix import Originals, TARGETS, catalog, recorded_path


class NativeCjsRootMetadata(unittest.TestCase):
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