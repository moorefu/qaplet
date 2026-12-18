# SPDX-License-Identifier: MIT
"""Exercise the independent harness boundary without executing a product."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import quality_harness as harness


class Harness(unittest.TestCase):
    def test_explicit_manual_choices(self):
        self.assertEqual(harness.profiles("standard"), ("standard-lifecycle", "standard-mixed"))
        self.assertEqual(harness.profiles("extended"), ("mixed-10000",))
        self.assertEqual(harness.profiles("soak"), ("soak-1h",))
        self.assertEqual(harness.profiles("benchmark"), ("startup",))
        for mode, count in (("lifecycle", 1000), ("mixed", 100)):
            receipt = dict(mode=mode, requested=count, phase_ms=0, scope="platform")
            harness.check_workload(receipt, "standard-" + mode)
            with self.assertRaises(ValueError):
                harness.check_workload(dict(receipt, requested=count - 1), "standard-" + mode)

    def test_long_profiles_have_fixed_limits_and_distinct_scope(self):
        for name, mode, count, phase in (("mixed-10000", "mixed", 10000, 0),
                                          ("soak-1h", "soak", 3600, 10000),
                                          ("soak-24h", "soak", 86400, 10000)):
            record = dict(mode=mode, requested=count, phase_ms=phase, scope="local")
            harness.check_workload(record, name)
            for change in (dict(scope="platform"), dict(scope="sensitivity"), dict(mode="lifecycle"),
                           dict(phase_ms=1), dict(requested=count - 1), dict(requested=float(count))):
                with self.subTest(profile=name, change=change), self.assertRaises(ValueError):
                    harness.check_workload({**record, **change}, name)
        short = dict(mode="mixed", requested=6, phase_ms=0, scope="sensitivity")
        harness.check_workload(short, "smoke")
        for name in ("mixed-10000", "soak-1h", "soak-24h"):
            with self.assertRaises(ValueError):
                harness.check_workload(short, name)

    def test_shortcuts_do_not_select_a_candidate(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "endurance").mkdir()
            (root / "endurance/report.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "producer digest"):
                harness.candidate(root, "ab"*20, "ab"*32)

    def test_ci_reader_is_observation_only_and_preserves_originals(self):
        import json
        import subprocess
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bundle = root / "measurement"
            bundle.mkdir()
            (bundle / "receipt.json").write_bytes(b"{}")
            report = root / "result.json"
            argv = [sys.executable, "-B", str(harness.SCRIPTS / "ci_evidence.py"), "verify-harness",
                    "--supply", str(root / "supply"), "--source-commit", "ab"*20,
                    "--producer-sha256", "bc"*32, "--receipt-sha256", "cd"*32,
                    "--directory", str(bundle), "--profile", "smoke", "--report"]
            checked = subprocess.run([*argv, str(report)], capture_output=True, timeout=30)
            self.assertEqual(checked.returncode, 1, checked.stderr)
            result = json.loads(report.read_bytes())
            self.assertEqual(result["status"], "fail")
            self.assertFalse(result["admission"])
            self.assertFalse(result["release_ready"])
            self.assertIn("digest", result["reason"])
            for destination in (report, bundle / "extra.json", bundle / "receipt.json"):
                previous = destination.read_bytes() if destination.exists() else None
                with self.subTest(destination=destination):
                    refused = subprocess.run([*argv, str(destination)], capture_output=True, timeout=30)
                    self.assertEqual(refused.returncode, 1)
                    self.assertEqual(previous, destination.read_bytes() if destination.exists() else None)

    def test_receipt_is_independently_pinned(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "receipt.json"
            path.write_bytes(b'{"x": 1}')
            digest = harness.identity(path)["sha256"]
            self.assertEqual(harness.pinned_json(path, digest), {"x": 1})
            path.write_bytes(b'{"x": 2}')
            with self.assertRaisesRegex(ValueError, "digest"):
                harness.pinned_json(path, digest)
            path.write_bytes(b'{"x": 1, "x": 2}')
            with self.assertRaises(ValueError):
                harness.pinned_json(path, harness.identity(path)["sha256"])

    def test_startup_preserves_first_measurement(self):
        from unittest.mock import patch
        import benchmark_startup as bench
        import subprocess
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            cli = root / "cli"
            cli.write_bytes(b"test")
            with patch.object(bench, "verify", return_value={"subsequent_median_ns": 99}), \
                    patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, b"ok", b"")), \
                    self.assertRaisesRegex(ValueError, "measurement"):
                bench.measure(root / "output", cli, None, b"ok", 3)

    def test_nested_start_record_cannot_disappear_or_change(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "started.json"
            run = dict(status="observed", source="a", command={}, raw={})
            with self.assertRaises(OSError):
                harness.check_run_start(root, run)
            harness.write_json(path, dict(status="running", source="b"))
            run["started_capture"] = harness.identity(path)
            with self.assertRaises(ValueError):
                harness.check_run_start(root, run)
            harness.write_json(path, dict(status="running", source="a"))
            run["started_capture"] = harness.identity(path)
            harness.check_run_start(root, run)
            with path.open("ab") as stream:
                stream.write(b" ")
            with self.assertRaises(ValueError):
                harness.check_run_start(root, run)

    def test_read_only_runner_never_adds_permissions(self):
        from unittest.mock import patch
        with patch("os.access", return_value=False), patch.object(Path, "chmod") as chmod:
            with self.assertRaisesRegex(ValueError, "execute"):
                harness.endurance.prepare_executable(Path("host"), immutable_supply=True)
            chmod.assert_not_called()

    def test_environment_rejects_impossible_observations(self):
        import benchmark_startup
        host = harness.endurance.measured_host()
        env = benchmark_startup.environment()
        def check(value):
            harness.check_context(dict(started_at="2026-01-01T00:00:00+00:00", selection=dict(host=host),
                                       environment=value),
                                  dict(finished_at="2026-01-01T00:01:00+00:00", environment=value))
        check(env)
        for change in (dict(memory_bytes=-1), dict(memory_bytes=True), dict(logical_cpus=False),
                       dict(cpu_model=9), dict(storage=dict(scope="cwd", total_bytes=-3, medium="unverified")),
                       dict(timer={**env["timer"], "resolution_seconds": -1})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check({**env, **change})

    def test_measurement_is_bound_before_replay(self):
        from unittest.mock import patch
        with patch.object(harness, "benchmark_args", return_value=()), \
                patch("benchmark_startup.measure", return_value={"first_ns": 42}):
            actual = harness.execute(Path("unused"), dict(profile="startup"))
            self.assertEqual(actual, {"first_ns": 42})

    def test_replay_binds_start_bytes_and_location(self):
        import shutil
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            a = root / "a"
            b = root / "b"
            start = {"directory": str(a)}
            harness.write_json(a / "started.json", start)
            original = harness.identity(a / "started.json")
            harness.check_start(a, start, original)
            shutil.copytree(a, b)
            with self.assertRaises(ValueError):
                harness.check_start(b, start, original)
            with (a / "started.json").open("ab") as output:
                output.write(b" ")
            with self.assertRaises(ValueError):
                harness.check_start(a, start, original)

    def test_endurance_does_not_repair_host_permissions(self):
        from unittest.mock import patch
        selection = dict(profile="smoke", host=dict(os="Linux"), loader={"path": "loader"},
                         candidate={"host_artifact": {"path": "host"}, "producer": {"path": "producer"}})
        with patch("os.access", return_value=False), patch.object(harness.endurance, "run_host") as launch:
            with self.assertRaisesRegex(ValueError, "execute"):
                harness.execute(Path("unused"), selection)
            launch.assert_not_called()

    def test_raw_catalog_binds_content_and_membership(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "result"
            path.write_bytes(b"first")
            rows = harness.catalog(root)
            path.write_bytes(b"other")
            self.assertNotEqual(rows, harness.catalog(root))
            path.write_bytes(b"first")
            self.assertEqual(rows, harness.catalog(root))
            (root / "extra").touch()
            self.assertNotEqual(rows, harness.catalog(root))
            path.unlink()
            self.assertNotEqual(rows, harness.catalog(root))


if __name__ == "__main__":
    unittest.main()
