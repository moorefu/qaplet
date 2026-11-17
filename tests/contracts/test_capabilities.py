"""Public capability source generation/check command rejects declaration drift."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class CapabilitySourceContract(unittest.TestCase):
    def test_current_source_checks_and_invalid_claims_fail(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            matrix = json.loads((ROOT / 'compat/matrix.json').read_text(encoding='utf-8'))
            files = ['scripts/capabilities.py', 'compat/matrix.json', 'compat/matrix.schema.json',
                     'toolchains/node-oracle.lock.json', 'third_party/quickjs/source.lock.json',
                     'src/capabilities_generated.h', 'src/version_generated.h', 'types/node-module.d.ts',
                     *(case['source'] for case in matrix['cases'])]
            for name in set(files):
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, target)

            def check(expected):
                result = subprocess.run([sys.executable, '-B', str(root / 'scripts/capabilities.py'), '--check'],
                                        capture_output=True, timeout=20)
                self.assertEqual(result.returncode == 0, expected, result.stderr.decode(errors='replace'))

            check(True)
            matrix['entries'][3]['callable'] = True
            (root / 'compat/matrix.json').write_text(json.dumps(matrix), encoding='utf-8')
            check(False)
            shutil.copyfile(ROOT / 'compat/matrix.json', root / 'compat/matrix.json')
            (root / 'types/node-module.d.ts').write_text('export function createRequire(): void;\n', encoding='utf-8')
            check(False)


if __name__ == '__main__':
    unittest.main()
