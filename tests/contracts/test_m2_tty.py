"""Public CLI contracts for the independently supplied M2 terminal probe."""
import json
import hashlib
import os
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "scripts/m2_tty.py"


class M2TTYContract(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32" and os.environ.get("QAPLET_TEST_M2_TTY_RESIZE_ORDER_PRODUCER"),
                         "Explicit Ubuntu controlled-order fixture required on Windows")
    def test_console_resize_uses_size_after_final_notification(self):
        # The confirmed backend seam uses real ConPTY APIs and a controlled
        # ordering build; its results never substitute for normal host evidence.
        sys.path.insert(0, str(ROOT / "scripts"))
        from m2_tty_terminal import conpty
        producer = Path(os.environ["QAPLET_TEST_M2_TTY_RESIZE_ORDER_PRODUCER"])
        artifact = Path(os.environ.get("QAPLET_TEST_M2_TTY_RESIZE_ORDER_ARTIFACT", str(producer.parent / "artifacts/m2-tty.com")))
        supplied = json.loads(producer.read_text(encoding="utf-8"))
        wanted = next(item for item in supplied["artifacts"] if item["name"] == "m2-tty")
        self.assertEqual(supplied["status"], "pass")
        self.assertEqual(hashlib.sha256(artifact.read_bytes()).hexdigest(), wanted["sha256"])
        self.assertEqual(artifact.stat().st_size, wanted["size_bytes"])
        with tempfile.TemporaryDirectory(prefix="qaplet-m2-tty-resize-order-") as temporary:
            work = Path(temporary)
            executable = work / "tty fixture.exe"
            shutil.copyfile(artifact, executable)
            results = work / "console-results.ndjson"
            command, _ = conpty([str(executable), "--console", "--result", str(results), "--gate", str(work)],
                                work, 15, resize_order_fixture=True)
            self.assertFalse(command["timed_out"], command)
            self.assertIsNone(command["error"], command)
            self.assertTrue(all(command["cleanup"].values()), command)
            rows = [json.loads(line) for line in results.read_text(encoding="utf-8").splitlines()]
            resize = next(row for row in rows if row["case_id"] == "tty.resize")
            self.assertEqual(resize["status"], "pass", resize)
            self.assertEqual((resize["actual"]["latest_cols"], resize["actual"]["latest_rows"]), (100, 33))
            self.assertEqual((resize["actual"]["queried_cols"], resize["actual"]["queried_rows"]), (100, 33))
            self.assertEqual((resize["actual"]["before_notification_cols"], resize["actual"]["before_notification_rows"]), (90, 31))
            self.assertTrue(resize["actual"]["query_after_final_notification"])
            self.assertEqual(command["exit_code"], 0, command)

    @unittest.skipUnless(os.environ.get("QAPLET_TEST_M2_TTY_PRODUCER"), "Explicit Ubuntu producer required")
    def test_illegal_terminal_input_is_observed_without_replacement_byte_claims(self):
        producer = Path(os.environ["QAPLET_TEST_M2_TTY_PRODUCER"])
        with tempfile.TemporaryDirectory(prefix="qaplet-m2-tty-invalid-") as temporary:
            options = ["--loader", os.environ["QAPLET_TEST_M2_TTY_LOADER"]] if os.environ.get("QAPLET_TEST_M2_TTY_LOADER") else []
            report_path = Path(temporary) / "run.json"
            result = subprocess.run([sys.executable, CLI, "run", "--build-report", producer,
                                     "--artifact", producer.parent / "artifacts/m2-tty.com", *options,
                                     "--report", report_path], capture_output=True, text=True, timeout=75)
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(result.returncode, 0, report["reason"])
            cases = {case["case_id"]: case for case in report["cases"]}
            self.assertTrue("text.invalid-input" in cases, "Missing real illegal-terminal-input observation")
            observed = cases["text.invalid-input"]["actual"]
            self.assertEqual(observed["input_hex"], "c0afeda08051")
            self.assertFalse(observed["replacement_as_byte_proof"])
            self.assertEqual(cases["stream.binary"]["actual"]["all_byte_values"], 256)

    @unittest.skipUnless(os.environ.get("QAPLET_TEST_M2_TTY_PRODUCER"), "Explicit Ubuntu producer required")
    def test_same_bytes_observe_terminal_leases_and_restore_every_path(self):
        producer = Path(os.environ["QAPLET_TEST_M2_TTY_PRODUCER"])
        with tempfile.TemporaryDirectory(prefix="qaplet-m2-tty-real-") as temporary:
            options = ["--loader", os.environ["QAPLET_TEST_M2_TTY_LOADER"]] if os.environ.get("QAPLET_TEST_M2_TTY_LOADER") else []
            report_path = Path(temporary) / "run.json"
            result = subprocess.run([sys.executable, CLI, "run", "--build-report", producer,
                                     "--artifact", producer.parent / "artifacts/m2-tty.com", *options,
                                     "--report", report_path], capture_output=True, text=True, timeout=75)
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(result.returncode, 0, report["reason"])
            cases = {case["case_id"]: case for case in report["cases"]}
            for path in ("normal", "error", "stop", "close"):
                self.assertTrue(cases["lease." + path]["actual"]["restored_all_fields"])
                self.assertTrue(cases["lease." + path]["actual"]["conflict_busy"])
                self.assertEqual(cases["lease." + path]["actual"]["before"], cases["lease." + path]["actual"]["restored"])
            self.assertTrue(cases["stdin.cleanup"]["actual"].get("fixture_root_supplied"), "Host run must supply its owned temporary-file directory")
            if report["host"]["os"] != "Windows":
                resized = cases["tty.resize"]["actual"]
                self.assertTrue(resized.get("query_before_child_exit"), "The controller must query a live controlling terminal")
                self.assertTrue(resized.get("private_terminal_closed"), "The resize terminal must have an independent lifetime")
                self.assertEqual(resized["notification"], "SIGWINCH-self-pipe")
                self.assertTrue(cases["tty.borrowed"]["actual"].get("borrowed_ready_on_cancel"), "Cancellation must also win when borrowed input is ready")
            self.assertTrue(cases["tty.cleanup"]["actual"]["all_owned_endpoints_closed"])
            self.assertFalse(report["product_support_verified"])


if __name__ == "__main__":
    unittest.main()
