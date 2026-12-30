# SPDX-License-Identifier: MIT
import json
import tempfile
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from m45.samples.check import project_slug, verify_packaged_artifacts


class PackagedIdentity(unittest.TestCase):
    def test_network_preview_version_and_offline_trial_agree(self):
        import ci_network
        import qjb_preview
        from version import product_version

        matrix = json.loads((ROOT / "compat/matrix.json").read_bytes())
        qjb_preview.add_network_capabilities(matrix)
        version = product_version()
        self.assertEqual(matrix["identity"]["version"], version)
        self.assertEqual(ci_network.VERSION, f"qaplet {version} (Embed SDK ABI 1)")
        with patch.dict("os.environ", QAPLET_TRIAL_VERSION="stale"), \
                patch.object(ci_network, "capture", return_value=dict(exit=0, output="")) as probe:
            ci_network.windows_trial("result.json")
        self.assertEqual(probe.call_args_list[0].kwargs["env"]["QAPLET_TRIAL_VERSION"], ci_network.VERSION)
        windows = (ROOT / ci_network.WINDOWS_TRIAL).read_text(encoding="utf-8")
        self.assertIn("$trial.version -cne $env:QAPLET_TRIAL_VERSION", windows)
        with self.assertRaisesRegex(ValueError, "Unexpected version"):
            ci_network.check_record("combined", "version", dict(exit=0, output="qaplet stale (Embed SDK ABI 1)"))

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
  [['/a:b?q=1'], {protocol: null, host: null, pathname: '/a:b', query: 'q=1', path: '/a:b?q=1'}],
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
const large = 'a'.repeat(limit);
for (const input of ['x?' + large, 'x#' + large, 'https://' + large + '@host/']) {
  caught = undefined;
  try { url.parse(input); } catch (error) { caught = error; }
  if (!caught || caught.code !== 'ERR_QAPLET_LIMIT') throw new Error('missing component budget rejection');
}
'''
        result = subprocess.run(['node', '-e', script], cwd=ROOT, text=True,
                                capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_fixed_samples_reject_missing_or_duplicate_identity(self):
        from m45.samples.check import read_samples
        original = (ROOT / 'scripts/m45/samples/matrix.json').read_bytes()
        self.assertEqual(sum(map(len, read_samples(original).values())), 28)
        missing = json.loads(original)
        del missing['express']['etag']
        duplicate = original.replace(b'"etag":', b'"etag": [], "etag":')
        for raw in (json.dumps(missing).encode(), duplicate, original.replace(b'"etag":', b'"new":')):
            with self.assertRaises(ValueError):
                read_samples(raw)

    def test_network_crypto_declarations_cover_bounded_extensions_only_in_network(self):
        from qjb_preview import crypto_headers
        for network in (True, False):
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder)
                crypto_headers(path, m4=network)
                matrix = json.loads((path / 'matrix.json').read_bytes())
                names = {e['path']: e for e in matrix['entries']
                         if e['module'] == 'node:crypto' and e['dimension'] == 'export'}
                types = (path / 'node-crypto.d.ts').read_text(encoding='utf-8')
                self.assertEqual('randomFillSync' in names, network)
                self.assertEqual('randomFillSync' in types, network)
                self.assertEqual('SHA-1' in names['createHash']['difference'], network)
                self.assertEqual('base64' in types, network)
                if network:
                    self.assertIn('legacy-hash-limits', names['randomFillSync']['cases'])
                    self.assertIn('8192', names['randomFillSync']['difference'])
                    self.assertIn('1|256|384|512', names['createHash']['declaration'])

    def test_url_semantics_uses_node_and_rejects_unrelated_warnings(self):
        from unittest.mock import patch
        import node_path_url_acceptance as runner
        semantics = 'm45-proxy-from-env-url-parse.mjs'
        budget = 'm45-url-parse-budget.mjs'
        success = dict(exit_code=0, timed_out=False, stdout=dict(size_bytes=0), stderr=dict(size_bytes=0))
        for product_only, warning in [(False, False), (False, True), (True, False)]:
            with self.subTest(product_only=product_only, warning=warning), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "report"
                argv = ["test", "--artifact", __file__, "--oracle", __file__, "--output-dir", str(out),
                        "--case", semantics, "--case", budget]
                if product_only:
                    argv.append("--product-only")
                oracle = dict(success, stderr=dict(size_bytes=int(warning)))
                responses = [success, success] if product_only else [success, oracle, success]
                with (patch.object(sys, "argv", argv), patch.dict("os.environ"),
                      patch.object(runner, "run", side_effect=responses) as run, patch("builtins.print")):
                    self.assertEqual(runner.main(), int(warning))
                self.assertEqual(run.call_count, len(responses))
                cases = json.loads((out / "report.json").read_bytes())["cases"]
                self.assertEqual(cases[1]["oracle"]["status"], "not_run")
                if product_only:
                    self.assertEqual(cases[0]["oracle"]["status"], "not_run")
                else:
                    self.assertEqual(run.call_args_list[1].args[0],
                                     [Path(__file__), *runner.FLAGS, "--disable-warning=DEP0169",
                                      ROOT / "tests/fixtures/node-path-url" / semantics])

    def test_budget_fixture_is_matrix_registered(self):
        matrix = (ROOT / 'compat' / 'matrix.json').read_text(encoding='utf-8')
        fixture = (ROOT / 'tests' / 'fixtures' / 'node-path-url' / 'm45-url-parse-budget.mjs').read_text(encoding='utf-8')
        cases = {case['id']: case['source'] for case in json.loads(matrix)['cases']}
        for name in ('m45-url-parse-budget', 'm45-proxy-from-env-url-parse'):
            self.assertEqual(cases[name], f'tests/fixtures/node-path-url/{name}.mjs')
            self.assertTrue((ROOT / cases[name]).is_file())
        self.assertIn("'ERR_QAPLET_LIMIT'", fixture)


if __name__ == "__main__":
    unittest.main()
