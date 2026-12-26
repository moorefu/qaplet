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
        seen = [dict(path="/" + name, method="POST" if name == "post" else "GET",
                     tls=name == "https", body="hello" if name == "post" else "",
                     header="sent" if name == "headers" else None) for name in CASES[1:-1]]
        rows = {name: dict(test=name, passed=True) for name in CASES}

        def trial():
            stdout = "\n".join(json.dumps(row) for row in rows.values())
            return CompletedProcess([], 0, stdout.encode())

        self.assertFalse(assess(trial(), seen)["passed"])
        rows["load"]["version"] = "1.13.2"
        for name in ("get", "headers", "post", "https"):
            rows[name].update(status=200, body="hello" if name == "post" else "ok")
        rows["headers"]["header"] = "sent"
        for name, code in [("status", "ERR_BAD_REQUEST"), ("timeout", "ETIMEDOUT"),
                           ("abort", "ERR_CANCELED"), ("disconnect", "ERR_NETWORK"),
                           ("reject", "ERR_NETWORK")]:
            rows[name].update(isAxiosError=True, code=code)
        rows["status"].update(status=418, body="teapot")
        rows["disconnect"].update(causeCode="ERR_HTTP_INVALID_RESPONSE", cause="Error: Premature end of HTTP response")
        rows["reject"].update(causeCode="ERR_SOCKET", cause="Error: TLS handshake or certificate verification failed")
        rows["reject"]["verifiedCause"] = "untrusted"
        rows["get"]["verifiedCause"] = "untrusted"
        proc = trial()
        positive = assess(proc, seen)
        self.assertTrue(positive["passed"])
        self.assertNotIn("verifiedCause", positive["records"][CASES.index("get")])
        rejection = positive["records"][-1]
        self.assertEqual(rejection["verifiedCause"], "tls-rejection")
        for key in ("cause", "causeCode"):
            self.assertEqual(rejection[key], rows["reject"][key])
        for name, events in [("post", [item for item in seen if item["path"] != "/post"]),
                             ("post", seen + [seen[1]]),
                             ("get", [dict(seen[0], body="extra"), *seen[1:]]),
                             ("disconnect", [item for item in seen if item["path"] != "/disconnect"]),
                             ("reject", seen + [dict(path="/reject")])]:
            with self.subTest(name=name):
                result = assess(proc, events)
                self.assertFalse(result["passed"])
                failed = next(r for r in result["records"] if r["test"] == name)
                self.assertFalse(failed["passed"])
                self.assertNotIn("verifiedCause", failed)
        self.assertFalse(assess(proc, seen[::-1])["passed"])
        self.assertFalse(assess(proc, seen, runtime="node")["passed"])
        for name, field, bad in [("get", "body", "wrong"), ("abort", "code", "ERR_NETWORK"),
                                 ("reject", "cause", "Fake certificate verification failed"),
                                 ("reject", "causeCode", "ERR_TLS_CERT_ALTNAME_INVALID")]:
            value = rows[name][field]
            rows[name][field] = bad
            self.assertFalse(assess(trial(), seen)["passed"])
            rows[name][field] = value
        self.assertFalse(assess(proc, seen[:-1])["passed"])
        proc.returncode = "timeout"
        self.assertFalse(assess(proc, seen)["passed"])


if __name__ == "__main__":
    unittest.main()
