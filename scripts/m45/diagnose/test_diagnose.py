# SPDX-License-Identifier: MIT
import json
from pathlib import Path
from subprocess import CompletedProcess
import tempfile
import unittest

from diagnose import assess, CASES
from routes import locate, paths, provenance


class Diagnostics(unittest.TestCase):
    def test_shortest_literal_route_preserves_sites_and_handles_cycles(self):
        files = {
            "main.mjs": {"imports": [{"file": "a"}, {"file": "c", "line": 4, "mode": "esm"}]},
            "a": {"imports": [{"file": "b"}]},
            "b": {"imports": [{"file": "c"}, {"file": "main.mjs"}]},
            "c": {"imports": [{"dynamic": True, "expression": "id"}]},
            "other": {},
        }
        routes = paths(files)
        self.assertEqual(routes["c"], [dict(file="c", importer="main.mjs", line=4, mode="esm")])
        self.assertEqual(locate(routes, "main.mjs:2")["shortest_static_path"], [])
        self.assertIsNone(locate(routes, "other:8")["shortest_static_path"])

    def test_only_matching_package_frames_are_confirmed(self):
        project = {"packages": {"node_modules/pkg": {"version": "1"}}}
        with tempfile.TemporaryDirectory(prefix="probe space ") as tmp:
            source = Path(tmp).resolve()
            file = source / "node_modules/pkg/a.js"
            file.parent.mkdir(parents=True)
            file.write_text("first\nsecond\n", encoding="utf-8")
            for path in (file.as_uri(), str(file)):
                stack = f"    at fn ({path}:2:5)"
                result = provenance(stack, project, source)
                self.assertEqual(result["status"], "confirmed")
                self.assertEqual(result["package_frames"][0]["text"], "second")
            for stack in ("", "ERR_QAPLET_UNSUPPORTED", f"error {file}:2:5",
                          "at /other/node_modules/pkg/a.js:2:5", f"at {file}:5:2"):
                self.assertEqual(provenance(stack, project, source)["status"], "unknown")

    def test_load_failure_does_not_credit_fetch(self):
        proc = CompletedProcess([], 0, b'{"test":"load","passed":false}')
        result = assess(proc, [])
        self.assertFalse(result["passed"])
        self.assertEqual(result["unrun"], CASES[1:])

    def test_requires_peer_receipts_and_clean_exit(self):
        stdout = "\n".join(json.dumps(dict(test=name, passed=True)) for name in CASES)
        proc = CompletedProcess([], 0, stdout.encode())
        seen = [dict(path="/" + name, method="POST" if name == "post" else "GET",
                     tls=name == "https", body="hello", header="sent") for name in CASES[1:-1]]
        self.assertTrue(assess(proc, seen)["passed"])
        self.assertFalse(assess(proc, seen[:-1])["passed"])
        self.assertFalse(assess(proc, seen + [dict(path="/reject")])["passed"])
        proc.returncode = "timeout"
        self.assertFalse(assess(proc, seen)["passed"])


if __name__ == "__main__":
    unittest.main()
