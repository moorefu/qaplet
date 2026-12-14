"""Native evidence for the five ordinary public timer comparisons."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from input_lock import InputLock
from m3_native_matrix import collect_oracle, identity

SUITE = "tests/fixtures/node-timers/oracle-suite.json"
CASES = {
    "17-promise-contract": "promises.mjs",
    "17-timer-clear-families": "clear-families.mjs",
    "17-timer-conversion": "conversion.cjs",
    "17-timer-identity": "identity.cjs",
    "17-timer-unref-exit": "unref-exit.cjs",
}


class NativeTimerRoute(unittest.TestCase):
    def test_catalog_selects_only_the_five_ordinary_public_timer_contracts(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "catalog.json"
            subprocess.run([sys.executable, str(ROOT / "scripts/m3_native_matrix.py"),
                            "catalog", "--report", str(output)], cwd=ROOT, check=True, capture_output=True)
            catalog = json.loads(output.read_bytes())
        routed = {case_id for case_id, row in catalog["cases"].items()
                  if row["route"] and row["route"]["suite"] == SUITE}
        self.assertEqual(routed, set(CASES))
        suite = json.loads((ROOT / SUITE).read_bytes())
        self.assertEqual({item["id"]: item["fixture"] for item in suite["cases"]}, CASES)
        for case in suite["cases"]:
            row = catalog["cases"][case["id"]]
            self.assertEqual(row["route"]["cases"], [case["id"]])
            self.assertEqual(row["source"], "tests/fixtures/node-timers/" + case["fixture"])
            self.assertEqual(set(row["applicable"]), {target["target"] for target in catalog["native"]})
            self.assertEqual(case["stdio"], "regular-files")
            self.assertEqual(case["contract"], {"exit_code": 0, "stdout": "empty", "stderr": "empty"})
        self.assertIsNone(catalog["cases"]["17-timer-shape"]["route"])

    def test_timer_watchdog_depends_on_observed_liveness(self):
        from m3_native_matrix import verify_timer_wait

        command = {
            "started_at": "2026-12-01T00:00:00+00:00",
            "finished_at": "2026-12-01T00:00:15+00:00",
            "timeout_seconds": 10,
            "exit_code": 0,
            "leader_observation": {"running_at_seconds": 9.9, "exited_by_seconds": 10.02},
        }
        verify_timer_wait(command)
        for bounds in (
            None, {},
            {"running_at_seconds": 10.01, "exited_by_seconds": 10.02},
            {"running_at_seconds": 0, "exited_by_seconds": float("inf")},
            {"running_at_seconds": -0.01, "exited_by_seconds": 1},
            {"running_at_seconds": False, "exited_by_seconds": 1},
            {"running_at_seconds": 0, "exited_by_seconds": True},
        ):
            with self.subTest(bounds=bounds), self.assertRaises(ValueError):
                verified = {**command, "finished_at": "2026-12-01T00:00:09+00:00", "leader_observation": bounds}
                verify_timer_wait(verified)
        for wrong in ({"timeout_seconds": 11}, {"timeout_seconds": True}, {"exit_code": 0.0}):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                verify_timer_wait({**command, **wrong})

    def test_collection_bounds_the_timer_supervisor_without_raising_a_stricter_timeout(self):
        host = {"os": "Windows", "cpu": "x86_64", "execution_arch": "x86_64", "execution_mode": "native",
                "kernel": "10", "page_size": 4096}
        other = "tests/fixtures/node-oracle/bootstrap-suite.json"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            handoff, cli = root / "handoff.json", root / "qaplet.com"
            cli.write_bytes(b"selected CLI")
            supplier = root / "supplier.json"
            supplier.write_text(json.dumps({"input_lock": InputLock().identity()}), encoding="utf-8")
            handoff.write_text(json.dumps({"status": "pass", "primary_artifacts": [identity(cli)], "supplier": identity(supplier)}),
                               encoding="utf-8")
            observed = []

            def observe(args, report):
                observed.append((args.suite.relative_to(ROOT).as_posix(), args.timeout))
                report["status"] = "pass"

            with patch("m3_native_matrix.node_oracle.measured_host", return_value=host), \
                    patch("m3_native_matrix.node_oracle.differential", side_effect=observe):
                for timeout in (30, 5):
                    args = SimpleNamespace(target="win-x64", handoff=handoff, cli=cli, loader=None,
                                           loader_manifest=None, output_dir=root / str(timeout), suite=[SUITE, other],
                                           acquisition=None, cache=None, timeout=timeout, max_output_bytes=1)
                    self.assertEqual(collect_oracle(args), 0)
            self.assertEqual(observed, [(SUITE, 10), (other, 30), (SUITE, 5), (other, 5)])
