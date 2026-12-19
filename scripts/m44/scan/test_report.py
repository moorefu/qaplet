# SPDX-License-Identifier: MIT
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from report import compare, exports_text, findings


def surface(names):
    value = {"cjs": {"names": names, "members": {}, "type": "object"}}
    return {"util": value, "node:util": value}


def project(trace):
    uses = [{"id": name, "mode": "cjs", "path": ["deprecate"], "line": 18}
            for name in ("node:util", "util", "util")]
    return {"results": {"candidate": {"passed": False}, "trace": {"stdout": trace}},
            "native": [], "graph": {"files": {"node_modules/debug/node.js": {"uses": uses}}}}


class Scanner(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def graph(self, source):
        (self.root / "package.json").write_text('{"dependencies": {}}')
        (self.root / "main.mjs").write_text(source)
        graph = Path(__file__).resolve().with_name("graph.mjs")
        raw = subprocess.check_output(["node", "--expose-internals", "--experimental-import-meta-resolve",
                                       graph], cwd=self.root, timeout=10)
        return json.loads(raw)

    def test_nested_alias_and_loader_reassignment(self):
        record = self.graph("""
function inner() { const Buffer = require('util'); }
Buffer.from('x');
""")["files"]["main.mjs"]
        self.assertFalse(any(u["id"] == "util" and u["path"] == ["from"] for u in record["uses"]))
        self.assertIn("ambiguous binding: Buffer", {u["expression"] for u in record["unknown"]})
        record = self.graph("require = customLoader; require('util');")["files"]["main.mjs"]
        self.assertEqual(record["imports"], [])
        self.assertIn("shadowed require", {u["expression"] for u in record["unknown"]})

    def test_file_wide_collisions_are_unknown(self):
        record = self.graph("""
fetch(url);
try {} catch (fetch) {}
function f(require, ...Buffer) { require('util').deprecate(); }
Buffer.from('x');
""")["files"]["main.mjs"]
        self.assertEqual(record["imports"], [])
        reasons = {item["expression"] for item in record["unknown"]}
        self.assertTrue({"shadowed require", "ambiguous binding: Buffer",
                         "ambiguous binding: fetch"} <= reasons)

    def test_computed_binding_shadows_outer_builtin(self):
        record = self.graph("""
const u = require('util');
function inner(key) {
  const {[key]: u} = require('path');
  u.deprecate();
}
""")["files"]["main.mjs"]
        self.assertNotIn(("util", ["deprecate"]), [(u["id"], u["path"]) for u in record["uses"]])
        self.assertTrue(any(u["line"] == 4 for u in record["unknown"]))

    def test_computed_destructuring(self):
        trial = project("")
        trial["graph"] = self.graph("""
const deprecate = chooseKey();
const {[deprecate]: dynamic, ['format']: literal} = require('util');
dynamic.call();
literal();
""")
        surfaces = {"node": surface({"deprecate": "function", "format": "function"}),
                    "candidate": surface({})}
        ranking = findings({"surfaces": surfaces, "projects": {"trial": trial}})
        self.assertEqual([r["api"] for r in ranking], ["node:util.format"])
        self.assertEqual([u["line"] for u in trial["unknown"]], [3])

    def test_throwing_diagnostics_do_not_abort_probe(self):
        (self.root / "load.cjs").write_text("module.exports = id => require(id);")
        (self.root / "descriptor.cjs").write_text("""
module.exports = new Proxy({}, {
  ownKeys() { throw {toString() { return 'descriptor failed'; }, get code() { throw 1; }}; }
});
""")
        (self.root / "load-error.cjs").write_text("""
throw {toString() { throw 1; }, code: 'LOAD_FAILED'};
""")
        script = Path(__file__).with_name("shape.mjs").read_text(encoding="utf-8")
        (self.root / "probe.mjs").write_text(
            "const ids = ['./descriptor.cjs', './load-error.cjs'];\n" + script, encoding="utf-8")
        rows = subprocess.check_output(["node", "probe.mjs"], cwd=self.root, timeout=10)
        broken, failed, tail = map(json.loads, rows.splitlines())
        self.assertEqual(broken["cjs"], {"inspection_error": "descriptor failed"})
        self.assertEqual(failed["cjs"]["code"], "LOAD_FAILED")
        self.assertTrue(failed["cjs"]["error"])
        self.assertEqual(tail["id"], "globalThis")

    def test_descriptor_failure_is_not_a_load_failure(self):
        (self.root / "load.cjs").write_text("module.exports = id => require(id);")
        (self.root / "broken.cjs").write_text("""
module.exports = new Proxy({x: 1}, {
  getOwnPropertyDescriptor() { throw new Error('descriptor failed'); }
});
""")
        script = Path(__file__).with_name("shape.mjs").read_text(encoding="utf-8")
        (self.root / "probe.mjs").write_text(
            "const ids = ['./broken.cjs', './missing.cjs'];\n" + script, encoding="utf-8")
        rows = subprocess.check_output(["node", "probe.mjs"], cwd=self.root, timeout=10)
        broken, missing, _ = map(json.loads, rows.splitlines())
        for mode in ("esm", "cjs"):
            with self.subTest(mode=mode):
                use = {"id": "util", "mode": mode, "path": [], "line": 18}
                surfaces = {"node": {"util": {mode: {"type": "object"}}}, "candidate": {"util": broken}}
                trial = project("at (node_modules/debug/node.js:18:5)")
                record = trial["graph"]["files"]["node_modules/debug/node.js"]
                record["uses"] = [use]
                record["imports"] = [dict(mode=mode, spec="util", builtin="node:util", line=18)]
                self.assertEqual(findings({"surfaces": surfaces, "projects": {"trial": trial}}), [])
                self.assertEqual(trial["unknown"][0]["status"], "unknown")
                self.assertEqual(trial["failed_import_leads"], [])
                self.assertEqual(trial["trace_leads"], [])
                self.assertIn("descriptor failed", exports_text(broken[mode]))
                self.assertIn("unknown", exports_text(broken[mode]))
                surfaces["candidate"]["util"] = missing
                self.assertEqual(compare(surfaces, use)["status"], "module-load-error")


class Findings(unittest.TestCase):
    def setUp(self):
        self.surfaces = {"node": surface({"deprecate": "function"}), "candidate": surface({})}

    def test_distinct_projects_and_trace(self):
        projects = {"first": project("at (D:\\tmp\\node_modules\\debug\\node.js:18:5)"),
                    "second": project("ERR_QAPLET_UNSUPPORTED")}
        ranking = findings({"surfaces": self.surfaces, "projects": projects})
        self.assertEqual(len(ranking), 1)
        self.assertEqual(ranking[0]["api"], "node:util.deprecate")
        self.assertEqual(ranking[0]["count"], 2)
        self.assertEqual(ranking[0]["severity"], "medium")
        self.assertEqual(ranking[0]["trace_projects"], ["first"])
        self.assertEqual(projects["second"]["trace_leads"], [])

    def test_unresolved_oracle_member_is_unknown(self):
        use = {"id": "util", "mode": "cjs", "path": ["example"]}
        self.assertEqual(compare(self.surfaces, use)["status"], "unknown")

    def test_shape_does_not_override_error(self):
        self.surfaces["candidate"] = self.surfaces["node"]
        trial = project("type error")
        self.assertEqual(findings({"surfaces": self.surfaces, "projects": {"trial": trial}}), [])
        self.assertFalse(trial["results"]["candidate"]["passed"])


if __name__ == "__main__":
    unittest.main()
