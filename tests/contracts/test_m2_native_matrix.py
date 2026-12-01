"""Explicit missing native slots must survive matrix aggregation."""
import importlib.util
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class NativeM2MatrixContract(unittest.TestCase):
    def test_empty_selection_retains_five_mandatory_native_targets(self):
        spec = importlib.util.spec_from_file_location("matrix", ROOT / "scripts/m2_native_matrix.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        rows = module.inventory()
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(row["status"] == "not_run" and row["mandatory"] for row in rows))
        self.assertTrue(all({"normal", "backend-waker", "fault", "tty", "mixed", "m2-lifecycle", "m2-mixed-cycles"}
                            <= set(row["mandatory"]) for row in rows))
        for row in rows:
            signals = [scope for name, scope in row["mandatory"].items() if name.startswith("signal-")]
            self.assertEqual(sum(len(scope["required_case_ids"]) for scope in signals),
                             9 if row["os"] == "Windows" else 16)


    def test_only_native_intel_host_probes_may_report_unknown_oids(self):
        script_dir = str(ROOT / "scripts")
        sys.path.insert(0, script_dir)
        try:
            from core_gate import Evidence
            from m2_native_matrix import verify_backend_commands
            from workflow_support import identity
        finally:
            sys.path.remove(script_dir)

        with tempfile.TemporaryDirectory(prefix="qaplet-m2-intel-probe-") as directory:
            root = Path(directory)
            empty = root / "empty.log"
            empty.write_bytes(b"")
            altered = root / "altered.log"
            altered.write_bytes(b"unexpected sysctl output\n")
            key = "sysctl.proc_translated"
            error = f"sysctl: unknown oid '{key}'\n"
            diagnostic = root / "sysctl.stderr.log"
            diagnostic.write_bytes(error.encode("utf-8"))
            probe = {"argv": ["/usr/sbin/sysctl", "-n", key], "exit_code": 1, "timed_out": False,
                     "started_at": "2026-01-01T12:00:00Z", "finished_at": "2026-01-01T12:00:01Z",
                     "timeout_seconds": 30, "stdout_log": str(empty), "stderr_log": str(diagnostic)}
            suite_error = root / "suite.stderr.log"
            suite_error.write_bytes(b"")
            # Use recorded Darwin paths even when replay runs on another host.
            producer = root / "build.json"
            artifact = {**identity(altered), "name": "m2-waker", "path": "/darwin/m2-waker.com"}
            loader = {**identity(empty), "path": "/darwin/ape-x86_64.macho"}
            producer.write_text(json.dumps({"schema_version": 1, "report_kind": "m2-waker", "scope": "build", "report_id": "waker-build",
                                            "status": "pass", "started_at": probe["started_at"],
                                            "finished_at": probe["finished_at"],
                                            "artifacts": [artifact]}), encoding="utf-8")
            raw = {"case_id": "facts", "status": "pass", "actual": {}}
            output = root / "suite.stdout.log"
            output.write_text(json.dumps(raw), encoding="utf-8")
            suite = dict(probe, argv=[loader["path"], "m2-waker.com", "--suite"], cwd="/darwin", exit_code=0,
                         stdout_log=output.as_posix(), stderr_log=suite_error.as_posix())
            original = {"commands": [probe, suite], "cases": [{**raw, "commands": [copy.deepcopy(suite)]}],
                        "report_kind": "m2-waker", "artifacts": [artifact], "loader": loader,
                        "producer_report": identity(producer), "evidence_directory": root.as_posix(),
                        "host": {"os": "Darwin", "cpu": "x86_64", "execution_arch": "x86_64",
                                 "execution_mode": "native",
                                 "translation": {key: {"exit_code": 1, "stdout": "", "stderr": error}}}}
            paths = {"path_mappings": [{"source": artifact["path"], "root": str(altered)},
                                       {"source": loader["path"], "root": str(empty)}]}
            verify_backend_commands(original, Evidence(paths, root))

            for name, change in (
                    ("wrong OID", lambda row: row["commands"][0]["argv"].__setitem__(2, "hw.machine")),
                    ("wrong architecture", lambda row: row["host"].update(cpu="aarch64", execution_arch="aarch64")),
                    ("wrong raw diagnostic", lambda row: row["commands"][0].update(stderr_log=str(altered))),
                    ("unexpected stdout", lambda row: row["commands"][0].update(stdout_log=str(altered))),
                    ("null translation", lambda row: row["host"].update(translation=None)),
                    ("array translation", lambda row: row["host"].update(translation=[])),
                    ("null OID summary", lambda row: row["host"]["translation"].__setitem__(key, None)),
                    ("array OID summary", lambda row: row["host"]["translation"].__setitem__(key, [])),
                    ("wrong recorded summary", lambda row: row["host"]["translation"][key].update(exit_code=True)),
                    ("nonzero suite", lambda row: row["commands"][1].update(exit_code=1)),
                    ("probe substituted for suite", lambda row: row["cases"][0].update(commands=[row["commands"][0]])),
                    ("missing successful command", lambda row: row["commands"].pop()),
                    ("different successful command", lambda row: row["cases"][0].update(
                        commands=[dict(row["commands"][1], argv=["other.com"])])),
                    ("null case commands", lambda row: row["cases"][0].update(commands=None)),
                    ("empty case commands", lambda row: row["cases"][0].update(commands=[])),
                    ("nonobject case command", lambda row: row["cases"][0].update(commands=[["invalid"]])),
                    ("nonobject direct case command", lambda row: row["cases"][0].update(command=["invalid"])),
                    ("noninteger exit", lambda row: row["commands"][0].update(exit_code=1.0)),
                    ("timeout", lambda row: row["commands"][0].update(timed_out=True)),
                    ("bad deadline", lambda row: row["commands"][0].update(timeout_seconds=False)),
                    ("reversed timestamps", lambda row: row["commands"][0].update(finished_at="2026-01-01T11:59:59Z"))):
                with self.subTest(name=name):
                    incoming = copy.deepcopy(original)
                    change(incoming)
                    with self.assertRaises(ValueError):
                        verify_backend_commands(incoming, Evidence(paths, root))

    @unittest.skipUnless(os.environ.get("QAPLET_M2_DARWIN_BACKEND_SELECTION"), "Actual Intel Darwin backend evidence required")
    def test_intel_darwin_backend_replays_with_unavailable_host_probe_oids(self):
        with tempfile.TemporaryDirectory(prefix="qaplet-m2-intel-backend-") as directory:
            output = Path(directory) / "matrix.json"
            subprocess.run([sys.executable, str(ROOT / "scripts/m2_native_matrix.py"), "evaluate",
                            "--selection", os.environ["QAPLET_M2_DARWIN_BACKEND_SELECTION"], "--report", str(output)],
                           capture_output=True)
            report = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "blocked", report["reason"])
        intel = next(row for row in report["coverage"] if row["target"] == "macos-x86_64")
        observed = {name: (scope["status"], scope["cases"])
                    for name, scope in intel["mandatory"].items() if name.startswith("backend-")}
        self.assertEqual(observed, {"backend-waker": ("pass", 19), "backend-stdio": ("pass", 19),
                                    "backend-process": ("pass", 13), "backend-tty": ("pass", 19)})
        self.assertEqual(intel["mandatory"]["normal"]["status"], "not_run")
        self.assertEqual(intel["status"], "blocked")


    @unittest.skipUnless(os.environ.get("QAPLET_M2_DARWIN_BACKEND_SELECTION"), "Actual Intel Darwin backend evidence required")
    def test_intel_darwin_cases_require_the_retained_native_suite(self):
        source = Path(os.environ["QAPLET_M2_DARWIN_BACKEND_SELECTION"])
        selection = json.loads(source.read_bytes())
        intel = next(row for row in selection["native"] if row["target"] == "macos-x86_64")
        reference = intel["reports"]["backend-stdio"]["report"]
        original = json.loads(Path(reference["path"] if isinstance(reference, dict) else reference).read_bytes())

        for defect in ("missing commands", "probe substituted", "probe relabeled", "unrelated command"):
            with self.subTest(defect=defect), tempfile.TemporaryDirectory(prefix="qaplet-m2-intel-suite-") as directory:
                root = Path(directory)
                incoming = copy.deepcopy(original)
                probe, _, suite = incoming["commands"]
                if defect == "missing commands":
                    incoming["commands"] = []
                else:
                    replacement = dict(probe, exit_code=0)
                    if defect == "probe relabeled":
                        replacement["argv"] = suite["argv"]
                    elif defect == "unrelated command":
                        replacement = dict(suite, argv=["/usr/bin/true"])
                    incoming["commands"] = [replacement]
                    for case in incoming["cases"]:
                        case["commands"] = [replacement]
                path = root / "stdio.json"
                path.write_text(json.dumps(incoming), encoding="utf-8")
                intel["reports"]["backend-stdio"]["report"] = str(path)
                chosen = root / "selection.json"
                chosen.write_text(json.dumps(selection), encoding="utf-8")
                output = root / "matrix.json"
                result = subprocess.run([sys.executable, str(ROOT / "scripts/m2_native_matrix.py"), "evaluate",
                                         "--selection", str(chosen), "--report", str(output)], capture_output=True)
                replay = json.loads(output.read_bytes())
                self.assertEqual(result.returncode, 1, replay["reason"])
                self.assertEqual(replay["status"], "fail")
                self.assertIn("Intel Darwin backend suite", replay["reason"])


    @unittest.skipUnless(os.environ.get("QAPLET_M2_MATRIX_SELECTION"), "Actual explicit native selection required")
    def test_required_skip_in_actual_special_catalog_cannot_be_hidden_by_passing_report(self):
        selected = json.loads(Path(os.environ["QAPLET_M2_MATRIX_SELECTION"]).read_text(encoding="utf-8"))
        target = next(row for row in selected["native"] if row["target"] == "linux-x86_64")
        original = target["reports"]["fault"]["report"]
        original = original["path"] if isinstance(original, dict) else original
        report = json.loads(Path(original).read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory(prefix="qaplet-native-matrix-test-") as temporary:
            root = Path(temporary)
            broken = copy.deepcopy(report)
            broken["cases"][0]["status"] = "skip"
            source = root / "actual-special-with-required-skip.json"
            source.write_text(json.dumps(broken), encoding="utf-8")
            target["reports"]["fault"] = {"report": str(source)}
            selection = root / "selection.json"
            selection.write_text(json.dumps(selected), encoding="utf-8")
            output = root / "matrix.json"
            command = subprocess.run([sys.executable, str(ROOT / "scripts/m2_native_matrix.py"), "evaluate",
                                      "--selection", str(selection), "--report", str(output)], capture_output=True)
            self.assertNotEqual(command.returncode, 0)
            observed = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(observed["status"], "fail")
            self.assertIn("Required special case did not pass", observed["reason"])

    @unittest.skipUnless(os.environ.get("QAPLET_M2_MATRIX_SELECTION"), "Actual explicit native selection required")
    def test_actual_native_boundaries_fail_closed(self):
        selected = json.loads(Path(os.environ["QAPLET_M2_MATRIX_SELECTION"]).read_text(encoding="utf-8"))
        for mutation, scope, expected in (
                ("guest", "normal", "Actual native host differs"),
                ("wrong-sdk", "normal", "Selected SDK/recipe differs"),
                ("missing-case", "fault", "Complete mandatory special catalog"),
                ("duplicate-case", "fault", "Duplicate case_id"),
                ("m1-substitution", "m2-lifecycle", "cannot substitute another execution scope"),
                ("insufficient-cycles", "m2-lifecycle", "cycle"),
                ("false-cleanup", "signal-budget", "retained-negative"),
                ("null-cleanup", "signal-strong", "whole-SDK scope"),
                ("reset-budget", "signal-budget", "Cumulative SDK+relay"),
                ("raw-output", "fault", "Special raw public output differs")):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory(prefix="qaplet-native-boundary-") as temporary:
                root = Path(temporary);current = copy.deepcopy(selected)
                target = next(row for row in current["native"] if row["target"] == "linux-x86_64")
                reference = target["reports"][scope]["report"]
                path = Path(reference["path"] if isinstance(reference, dict) else reference)
                incoming = json.loads(path.read_text(encoding="utf-8"))
                if mutation == "guest":incoming["host"]["execution_mode"] = "qemu-user"
                elif mutation == "wrong-sdk":incoming["sdk"]["sha256"] = "0" * 64
                elif mutation == "missing-case":incoming["cases"].pop()
                elif mutation == "duplicate-case":incoming["cases"].append(copy.deepcopy(incoming["cases"][0]))
                elif mutation == "m1-substitution":incoming.update(report_kind="qaplet-sdk", scope="run")
                elif mutation == "insufficient-cycles":incoming["cases"][0]["observations"]["completed"] = 999
                elif mutation == "false-cleanup":incoming["native_cleanup_complete"] = True
                elif mutation == "null-cleanup":incoming["cases"][0]["native_cleanup_complete"] = True
                elif mutation == "reset-budget":incoming["cumulative_observed_active_wait_seconds"] = 10
                else:
                    raw = root / "altered-stdout.log";raw.write_bytes(b"unaccepted invented public output\n")
                    incoming["cases"][0]["command"]["stdout_log"] = str(raw)
                source = root / "actual-mutated.json";source.write_text(json.dumps(incoming), encoding="utf-8")
                if scope == "signal-budget":
                    raw = root / "actual-mutated-raw";raw.mkdir()
                    (raw / "signal-fault.ndjson").write_bytes((path.parent / (path.stem + "-raw") / "signal-fault.ndjson").read_bytes())
                target["reports"][scope] = {"report": str(source)}
                selection = root / "selection.json";selection.write_text(json.dumps(current), encoding="utf-8")
                output = root / "matrix.json"
                result = subprocess.run([sys.executable, str(ROOT / "scripts/m2_native_matrix.py"), "evaluate",
                                         "--selection", str(selection), "--report", str(output)], capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                observed = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual(observed["status"], "fail")
                self.assertIn(expected.lower(), observed["reason"].lower())
                print(json.dumps({"mutation": mutation, "status": observed["status"], "reason": observed["reason"]}))

        # A rejected output collision must leave the actual selected original intact.
        reference = selected["native"][0]["reports"]["normal"]["report"]
        path = Path(reference["path"] if isinstance(reference, dict) else reference)
        before = path.read_bytes()
        result = subprocess.run([sys.executable, str(ROOT / "scripts/m2_native_matrix.py"), "evaluate",
                                 "--selection", os.environ["QAPLET_M2_MATRIX_SELECTION"], "--report", str(path)], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
