"""Native CLI routes for process exit and natural finish."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "scripts/m3_native_matrix.py"
sys.path.insert(0, str(RUNNER.parent))

import m3_exit_finish
from m3_native_matrix import Originals
from workflow_support import identity


class ExitFinishCatalogContract(unittest.TestCase):
    def test_catalog_routes_custom_unsettled_on_declared_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "catalog.json"
            subprocess.run([sys.executable, str(RUNNER), "catalog", "--report", str(report)], check=True)
            inventory = json.loads(report.read_bytes())
        suite = "tests/fixtures/node-oracle/exit-finish-suite.json"
        cases = inventory["cases"]
        required = {"19-exit-code", "19-exit-listeners", "20-hooks", "20-unsettled-zero",
                    "20-unsettled-throw", "20-unsettled-tagged", "20-settled-tagged", "20-unsettled-custom"}
        self.assertEqual({case_id for case_id, item in cases.items()
                          if item["route"] and item["route"]["suite"] == suite}, required)
        for case_id in required - {"19-exit-listeners"}:
            self.assertEqual(cases[case_id]["route"]["cases"], [case_id])
        self.assertEqual(cases["19-exit-listeners"]["route"]["cases"],
                         ["19-exit-listeners", "19-listener-order", "19-listener-nested", "19-listener-code"])
        for case_id in required - {"20-unsettled-custom"}:
            self.assertEqual(cases[case_id]["applicable"], [row["target"] for row in inventory["native"]])
        strong = cases["19-strong-exit"]
        self.assertEqual(strong["route"]["suite"], m3_exit_finish.STRONG_SUITE)
        self.assertEqual(len(strong["route"]["cases"]), 16)
        self.assertEqual(strong["c_route"]["lane"], "exit_finish_c")
        self.assertIn("exit-sync", strong["c_route"]["modes"])
        self.assertEqual(cases["20-unsettled-custom"]["applicable"], ["linux-x64", "win-x64"])
        for case_id in ("19-exit-resources", "20-c-held"):
            self.assertIsNone(cases[case_id]["route"])
        difference = inventory["declarations"]["20-node-process-unsettled-custom-diagnostic"]["difference"]
        self.assertIn("Qaplet reports UNSETTLED_ENTRY on stderr while fixed Node leaves stderr empty", difference)


class ExitFinishRawContract(unittest.TestCase):
    def prepare(self, case_id, target, exit_code, trace, oracle_stderr=b"", product_stderr=b""):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        template = json.loads((ROOT / m3_exit_finish.SUITE).read_bytes())
        cases = m3_exit_finish.native_cases(template, target, include_unsettled=True)
        case = next(item for item in cases if item["id"] == case_id)
        sides = {}
        trace_name, = case["files"]
        for role, diagnostic in (("oracle", oracle_stderr), ("product", product_stderr)):
            directory = root / role
            directory.mkdir()
            stdout, stderr, output = (directory / name for name in ("stdout.log", "stderr.log", trace_name))
            stdout.touch()
            stderr.write_bytes(diagnostic)
            output.write_bytes(trace)
            sides[role] = {"command": {"exit_code": exit_code, "stdout_log": str(stdout), "stderr_log": str(stderr)},
                           "files": {trace_name: identity(output)}}

        def compare():
            return m3_exit_finish.comparison(case, sides["oracle"], sides["product"], target, Originals([]).file)

        return root, sides, compare

    def test_hooks_need_exact_independent_traces_and_platform_os_codes(self):
        trace = b"before:1:0\ntick\nmicrotask\nimmediate\nbefore:2:-1\nexit:-1:-1\n"
        for target, status in (("win-x64", 4294967295), ("linux-x64", 255), ("darwin-arm64", 255)):
            with self.subTest(target=target):
                root, sides, compare = self.prepare("20-hooks", target, status, trace)
                self.assertEqual(compare()["status"], "match")
                sides["product"]["command"]["exit_code"] = float(status)
                self.assertIn("product:exit_code", compare()["differences"])
                sides["product"]["command"]["exit_code"] = status
                for role in sides:
                    raw = root / role / "hooks.mjs.trace"
                    raw.write_bytes(trace.replace(b"tick", b"tuck"))
                    sides[role]["files"][raw.name] = identity(raw)
                self.assertEqual(compare()["differences"],
                                 ["oracle:trace:hooks.mjs.trace", "product:trace:hooks.mjs.trace"])

    def test_diagnostics_require_role_specific_headings_and_the_settled_warning_is_absent(self):
        node_warning = b"Warning: Detected unsettled top-level await at file:///fixture.mjs:12\n"
        qaplet_warning = b"qaplet: UNSETTLED_ENTRY\n"
        node_unsupported = b"Error [ERR_UNKNOWN_BUILTIN_MODULE]: No such built-in module\n"
        qaplet_unsupported = b"qaplet: code=6 UNSUPPORTED\n"
        root, _, compare = self.prepare("20-unsettled-throw", "win-x64", 0, b"13",
                                       node_warning + b"Error: final hook\n",
                                       qaplet_warning + b"qaplet: code=7 final hook\n")
        self.assertEqual(compare()["status"], "match")
        (root / "oracle/stderr.log").write_bytes(node_warning + b"  throw Error('final hook');\n")
        self.assertIn("oracle:stderr:exit-diagnostic", compare()["differences"])

        root, _, compare = self.prepare("20-settled-tagged", "win-x64", 0, b"0",
                                       node_unsupported, qaplet_unsupported)
        self.assertEqual(compare()["status"], "match")
        (root / "oracle/stderr.log").write_bytes(node_unsupported + node_warning)
        (root / "product/stderr.log").write_bytes(node_unsupported)
        self.assertEqual(compare()["differences"], ["oracle:stderr:exit-diagnostic", "product:stderr:exit-diagnostic"])

    def test_diagnostics_reject_surplus_and_contradictory_fields(self):
        warning = b"Warning: Detected unsettled top-level await at file:///fixture.mjs:12\n"
        unsettled = b"qaplet: UNSETTLED_ENTRY\n"
        tagged = b"qaplet: code=6 UNSUPPORTED\n"
        thrown = b"qaplet: code=7 final hook\n"
        root, _, compare = self.prepare("20-unsettled-zero", "linux-x64", 0, b"exit:13:13\n", warning, unsettled)
        self.assertEqual(compare()["status"], "match")
        product = root / "product/stderr.log"
        for extra in (tagged, thrown, unsettled, b"qaplet: code=9 unexpected\n"):
            with self.subTest(extra=extra):
                product.write_bytes(unsettled + extra)
                self.assertIn("product:stderr:exit-diagnostic", compare()["differences"])
        product.write_bytes(unsettled)
        oracle = root / "oracle/stderr.log"
        for extra in (warning, b"Error: final hook\n", b"TypeError: unexpected\n", unsettled):
            with self.subTest(extra=extra):
                oracle.write_bytes(warning + extra)
                self.assertIn("oracle:stderr:exit-diagnostic", compare()["differences"])

        header = b"Error [ERR_UNKNOWN_BUILTIN_MODULE]: No such built-in module\n"
        root, _, compare = self.prepare("20-settled-tagged", "win-x64", 0, b"0", header, tagged)
        (root / "product/stderr.log").write_bytes(tagged + thrown)
        (root / "oracle/stderr.log").write_bytes(header + header)
        self.assertEqual(compare()["differences"], ["oracle:stderr:exit-diagnostic", "product:stderr:exit-diagnostic"])

    def test_custom_nonzero_exit_requires_the_exact_declared_stderr_difference(self):
        trace = b"before:-1:-1\nexit:-1:-1\n"
        warning = b"qaplet: UNSETTLED_ENTRY\n"
        for target, status in (("linux-x64", 255), ("win-x64", 4294967295)):
            with self.subTest(target=target):
                root, _, compare = self.prepare("20-unsettled-custom", target, status, trace,
                                               product_stderr=warning)
                result = compare()
                self.assertEqual(result["status"], "expected_difference")
                self.assertEqual(result["differences"], ["stderr"])
                self.assertEqual(result["signed_application_code"], -1)
                stderr = root / "product/stderr.log"
                stderr.write_bytes(b"")
                self.assertEqual(compare()["status"], "mismatch")
                stderr.write_bytes(warning + b"extra\n")
                self.assertEqual(compare()["status"], "mismatch")
