# SPDX-License-Identifier: MIT
"""Contracts for native Stream Oracle routing."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from m3_native_matrix import TARGETS, catalog


class StreamOracleCatalogTests(unittest.TestCase):
    def test_stream_routes_cover_declared_formats_and_readable_observations(self):
        cases = catalog()["cases"]
        identity = cases["22-stream-identity"]["route"]
        self.assertEqual(identity["cases"], ["22-stream-identity"])
        writable = cases["22-writable-oracle"]["route"]
        groups = {
            "defaults", "sync-hwm", "async-drain", "object-mode", "construct",
            "writev", "encoding", "invalid-encoding", "end-callbacks", "destroy-late",
            "write-error", "final-error", "destroy-error", "close-options", "abort",
            "invalid-and-after",
        }
        self.assertEqual(set(writable["cases"]), {
            f"22-writable-{group}-{module_format}" for group in groups for module_format in ("cjs", "mjs")
        })
        for case_id in ("23-readable-oracle", "23-readable-lifecycle"):
            self.assertEqual(cases[case_id]["route"]["cases"], [case_id])
        for case_id in ("22-stream-identity", "22-writable-oracle", "23-readable-oracle",
                        "23-readable-lifecycle"):
            self.assertEqual(set(cases[case_id]["applicable"]), set(TARGETS))
        for case_id in ("22-writable-budget", "23-readable-budget", "23-readable-default-limits"):
            self.assertIsNone(cases[case_id]["route"])

    def test_identity_requires_both_successes_and_the_exact_receiver_policies(self):
        from m3_stream_oracle import comparison, IDENTITY
        from workflow_support import identity

        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            log = directory / "log"
            log.write_bytes(b"")

            def receipt(name, body):
                path = directory / name
                path.write_bytes(body)
                return {"command": {"exit_code": 0, "stdout_log": str(log), "stderr_log": str(log)},
                        "files": {"result.txt": identity(path)}}

            node = receipt("node", b"22-stream-identity:reinitialized\n")
            product = receipt("product", b"22-stream-identity\n")

            def status():
                return comparison({"id": IDENTITY}, node, product, "linux-x64",
                                  lambda item: Path(item["path"]))["status"]

            self.assertEqual(status(), "expected_difference")
            for side in (node, product):
                side["command"]["exit_code"] = 1
                self.assertEqual(status(), "mismatch")
                side["command"]["exit_code"] = 0
                original = side["files"]["result.txt"]
                side["files"]["result.txt"] = {"exists": False}
                self.assertEqual(status(), "mismatch")
                side["files"]["result.txt"] = original
            log.write_bytes(b"diagnostic")
            self.assertEqual(status(), "mismatch")
            log.write_bytes(b"")
            product["files"] = node["files"]
            self.assertEqual(status(), "mismatch")
