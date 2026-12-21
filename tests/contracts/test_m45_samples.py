# SPDX-License-Identifier: MIT
import tempfile
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from m45.samples.check import project_slug, verify_packaged_artifacts


class PackagedIdentity(unittest.TestCase):
    def test_project_slug_preserves_scoped_package_identity(self):
        self.assertEqual(project_slug("@clack/prompts"), "_at_clack__prompts")
        self.assertEqual(project_slug("axios"), "axios")

    def test_rejects_artifact_changed_between_cases(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = {key: root / key for key in ("cli", "qjb", "ape")}
            for path in files.values():
                path.write_bytes(b"original-" + path.name.encode())
            identity = {key: __import__("hashlib").sha256(path.read_bytes()).hexdigest()
                        for key, path in files.items()}
            verify_packaged_artifacts(files["cli"], files["qjb"], files["ape"], identity)
            files["qjb"].write_bytes(b"replacement")
            with self.assertRaisesRegex(ValueError, "qjb"):
                verify_packaged_artifacts(files["cli"], files["qjb"], files["ape"], identity)

    def test_generated_url_bundle_legacy_parse_contract(self):
        script = r'''
const fs = require('fs'), path = require('path');
const factory = eval('(' + fs.readFileSync('src/node_url_bundle.js', 'utf8') + ')');
const url = factory(path, () => {}, false, () => {}, () => false);
const cases = [
  [['http://x?'], {search: '?', query: '', pathname: '/', path: '/?'}],
  [['http://x#'], {hash: '#', pathname: '/', path: '/'}],
  [['//host/path', false, true], {protocol: null, slashes: true, host: 'host', pathname: '/path', href: '//host/path'}],
  [['mailto:user@example.com'], {protocol: 'mailto:', auth: 'user', host: 'example.com', hostname: 'example.com', pathname: null}],
  [['http://:pass@x/a'], {auth: ':pass', host: 'x', pathname: '/a'}],
  [['foo:bar'], {protocol: 'foo:', host: 'bar', hostname: 'bar', pathname: null}],
];
for (const [args, expected] of cases) {
  const actual = url.parse(...args);
  for (const [key, value] of Object.entries(expected))
    if (actual[key] !== value) throw new Error(key + ': ' + JSON.stringify(actual));
}
'''
        result = subprocess.run(['node', '-e', script], cwd=ROOT, text=True,
                                capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_generated_url_bundle_total_input_budget(self):
        script = r'''
const fs = require('fs'), path = require('path');
const factory = eval('(' + fs.readFileSync('src/node_url_bundle.js', 'utf8') + ')');
const limit = 32 * 1024;
const bounded = value => {
  if (Buffer.byteLength(value, 'utf8') > limit) {
    const error = new TypeError('URL input exceeds limit');
    error.code = 'ERR_QAPLET_LIMIT';
    throw error;
  }
};
const url = factory(path, bounded, false, () => {}, () => false);
for (const size of [0, 1, limit - 1, limit]) url.parse('x'.repeat(size));
let caught;
try { url.parse('x'.repeat(limit + 1)); } catch (error) { caught = error; }
if (!caught || caught.code !== 'ERR_QAPLET_LIMIT') throw new Error('missing URL budget rejection');
for (const part of ['?', '#', '@']) {
  caught = undefined;
  try { url.parse('x' + part + 'a'.repeat(limit)); } catch (error) { caught = error; }
  if (!caught || caught.code !== 'ERR_QAPLET_LIMIT') throw new Error('missing component budget rejection');
}
'''
        result = subprocess.run(['node', '-e', script], cwd=ROOT, text=True,
                                capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_budget_fixture_is_matrix_registered(self):
        matrix = (ROOT / 'compat' / 'matrix.json').read_text(encoding='utf-8')
        fixture = (ROOT / 'tests' / 'fixtures' / 'network' / 'm45-url-parse-budget.mjs').read_text(encoding='utf-8')
        self.assertIn('m45-url-parse-budget', matrix)
        self.assertIn("'ERR_QAPLET_LIMIT'", fixture)


if __name__ == "__main__":
    unittest.main()
