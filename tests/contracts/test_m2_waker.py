"""M2 native backend probe CLI contracts at the agreed producer/consumer seam."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "scripts/m2_waker.py"


class M2WakerContract(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("QAPLET_TEST_M2_WAKER_PRODUCER"), "Explicit Ubuntu probe producer required")
    def test_already_completed_failed_connect_still_observes_wait_and_error(self):
        producer = Path(os.environ["QAPLET_TEST_M2_WAKER_PRODUCER"])
        options = ["--loader", os.environ["QAPLET_TEST_M2_WAKER_LOADER"]] if os.environ.get("QAPLET_TEST_M2_WAKER_LOADER") else []
        with tempfile.TemporaryDirectory(prefix="qaplet-m2-waker-completed-") as temporary:
            work = Path(temporary)
            result = subprocess.run([sys.executable, CLI, "run", "--build-report", producer,
                                     "--artifact", producer.parent / "artifacts/m2-waker.com", *options,
                                     "--probe-mode", "connect-error-ready", "--report", work / "report.json"],
                                    capture_output=True, text=True, timeout=60)
            report = json.loads((work / "report.json").read_text(encoding="utf-8"))
            cases = {case["case_id"]: case for case in report["cases"]}
            refusal = cases.get("socket.connect-error", {}).get("actual")
            self.assertEqual(result.returncode, 0, {"reason": report["reason"], "actual": refusal})
            self.assertTrue(refusal["completion_gate"], refusal)
            self.assertGreater(refusal["gate_select"], 0, refusal)
            self.assertTrue(refusal["connection_failed"], refusal)
            self.assertNotEqual(refusal["socket_error"], 0, refusal)
            self.assertEqual(refusal["socket_error_result"], 0, refusal)
            self.assertEqual(refusal["socket_error_domain"], "getsockopt-raw", refusal)
            self.assertEqual(refusal["select_api"], "cosmopolitan-select", refusal)
            self.assertTrue(refusal["poll"] == 1 or refusal["select"] > 0, refusal)
            self.assertEqual(cases["socket.connect-error"]["execution_kind"], "controlled-system-order")
            self.assertTrue(cases["socket.cleanup"]["actual"]["all_descriptors_closed"])

    @unittest.skipUnless(os.environ.get("QAPLET_TEST_M2_WAKER_PRODUCER"), "Explicit Ubuntu probe producer required")
    def test_same_bytes_prove_blocking_wake_socket_states_and_cleanup(self):
        producer = Path(os.environ["QAPLET_TEST_M2_WAKER_PRODUCER"])
        with tempfile.TemporaryDirectory(prefix="qaplet-m2-waker-real-") as temporary:
            work = Path(temporary)
            options = ["--loader", os.environ["QAPLET_TEST_M2_WAKER_LOADER"]] if os.environ.get("QAPLET_TEST_M2_WAKER_LOADER") else []
            result = subprocess.run([sys.executable, CLI, "run", "--build-report", producer,
                                     "--artifact", producer.parent / "artifacts/m2-waker.com", *options,
                                     "--report", work / "report.json"], capture_output=True, text=True, timeout=60)
            report = json.loads((work / "report.json").read_text(encoding="utf-8"))
            failures = [{"case_id": case["case_id"], "actual": case["actual"]}
                        for case in report["cases"] if case["status"] != "pass"]
            self.assertEqual(result.returncode, 0, {"reason": report["reason"], "failed_cases": failures})
            cases = {case["case_id"]: case for case in report["cases"]}
            self.assertTrue(all(case["status"] == "pass" for case in cases.values()))
            self.assertEqual(cases["waker.blocked"]["actual"]["timeout_ms"], -1)
            self.assertEqual(cases["waker.blocked"]["actual"]["poll_calls"], 1)
            coalesced = cases["waker.coalesced"]["actual"]
            self.assertEqual([coalesced[key] for key in ("accepted", "observed", "poll", "poll_calls",
                                                        "signal_bytes", "drained_bytes", "extra_poll")],
                             [1000, 1000, 1, 1, 1, 1, 0])
            self.assertTrue(coalesced["closed"] and coalesced["joined"])
            self.assertEqual(cases["waker.control-failure"]["actual"]["accepted"], 1)
            self.assertEqual(cases["waker.redundant"]["actual"]["observed"], 0)
            self.assertEqual(cases["waker.redundant"]["actual"]["poll"], 1)
            self.assertEqual(cases["socket.reuse"]["actual"]["same_descriptor"], True)
            refusal = cases["socket.connect-error"]["actual"]
            self.assertTrue(refusal.get("reserve_closed_before_connect"), refusal)
            self.assertGreater(refusal.get("target_port", 0), 0, refusal)
            self.assertTrue(refusal["connection_failed"], refusal)
            self.assertEqual(refusal["connect"], -1)
            self.assertNotEqual(refusal["socket_error"], 0)
            self.assertTrue(refusal["poll"] == 1 or refusal["select"] > 0, refusal)
            self.assertFalse(report["product_support_verified"])


if __name__ == "__main__":
    unittest.main()
