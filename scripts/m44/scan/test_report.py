# SPDX-License-Identifier: MIT
import unittest

from report import compare, findings


def surface(names):
    value = {"cjs": {"names": names, "members": {}, "type": "object"}}
    return {"util": value, "node:util": value}


def project(trace):
    uses = [{"id": name, "mode": "cjs", "path": ["deprecate"], "line": 18}
            for name in ("node:util", "util", "util")]
    return {"results": {"candidate": {"passed": False}, "trace": {"stdout": trace}},
            "native": [], "graph": {"files": {"node_modules/debug/node.js": {"uses": uses}}}}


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
