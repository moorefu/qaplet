# SPDX-License-Identifier: MIT
"""Guard native CommonJS root metadata coverage."""
import json
import platform
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

from m3_cjs_root_metadata import capture, replay_control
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