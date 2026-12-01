"""The native matrix verifies a sustained public root wait."""
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import m3_native_matrix


class RootWaitRoute(unittest.TestCase):
    def test_catalog_links_only_the_actual_wait_fixture(self):
        suite = "tests/fixtures/node-execution/oracle-root-wait-suite.json"
        case_id = "18-long-root-wait"
        catalog = m3_native_matrix.catalog()
        case = catalog["cases"][case_id]
        self.assertEqual(case["route"], {"suite": suite, "cases": [case_id]})
        self.assertEqual(case["source"], "tests/fixtures/node-execution/long-root-wait.mjs")
        self.assertEqual(set(case["applicable"]), set(m3_native_matrix.TARGETS))

    def test_evidence_requires_a_sustained_completed_wait(self):
        command = {
            "started_at": "2026-12-01T00:00:00+00:00",
            "finished_at": "2026-12-01T00:00:31.050000+00:00",
            "timeout_seconds": 60,
            "exit_code": 0,
            "leader_observation": {"running_at_seconds": 30.9, "exited_by_seconds": 31.05},
        }
        m3_native_matrix.verify_root_wait(command)
        m3_native_matrix.verify_root_wait({**command, "finished_at": "2026-12-01T00:01:00.500000+00:00"})
        for wrong in (
            {"finished_at": "2026-11-30T23:59:59+00:00"},
            {"finished_at": None},
            {"leader_observation": None},
            {"leader_observation": {"running_at_seconds": 30, "exited_by_seconds": 31.05}},
            {"leader_observation": {"running_at_seconds": 1, "exited_by_seconds": 31.05}},
            {"leader_observation": {"running_at_seconds": 31.5, "exited_by_seconds": 31.05}},
            {"leader_observation": {"running_at_seconds": 60.5, "exited_by_seconds": 61}},
            {"leader_observation": {"running_at_seconds": 31, "exited_by_seconds": float("inf")}},
            {"timeout_seconds": 30},
            {"timeout_seconds": True},
            {"timeout_seconds": float("inf")},
            {"exit_code": False},
            {"exit_code": 0.0},
        ):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                m3_native_matrix.verify_root_wait({**command, **wrong})
