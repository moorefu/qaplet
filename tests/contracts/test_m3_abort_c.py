# SPDX-License-Identifier: MIT
"""Replay ordinary Abort/EventTarget C evidence through the native matrix."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from m3_native_matrix import evaluate
from workflow_support import identity, write_json


BUDGET = "06-event-target-public-budget"
STOP = "06-stop-no-listeners"
TIMEOUT = "06-timeout-public-owner"
MEMORY = "06-real-engine-memory-first-cause"
RETENTION = "06-controlled-engine-retention"
MARKER = b"Node Abort public resources: per-object/shared limits, intrinsic errors, owner delivery and retired cleanup: pass\n"


class AbortCReplayContract(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        supply = self.root / "supply"
        build = supply / "abort-c/build.json"
        self.host = build.parent / "artifacts/qaplet-node-abort.com"
        self.host.parent.mkdir(parents=True)
        self.host.write_bytes(b"audited host")
        write_json(build, {})
        supplier = supply / "producer.json"
        write_json(supplier, {"status": "pass", "sdk_recipe": {"git_commit": "source", "sha256": "recipe",
                   "files": [{**identity(ROOT / "compat/matrix.json"), "path": "compat/matrix.json"}]}})
        archive = supply / "sdk.zip"
        archive.touch()
        self.handoff = supply / "lineage.json"
        lineage = {"source": "source", "recipe": "recipe", "sdk": "sdk"}
        write_json(self.handoff, dict(lineage, schema="qaplet-m3-ci-supply.v1", status="pass",
                                     supplier=identity(supplier), archive=identity(archive),
                                     input_lock=identity(ROOT / "toolchains/qaplet.lock.json")))
        self.output = self.root / "native"
        self.lane = dict(lineage, schema="qaplet-m3-ci-lane.v1", scope="abort-c", target="win-x64",
                         formal_m3=False, build=identity(build), lineage=identity(self.handoff),
                         ci=None, evidence_directory=str(self.output), workspace=str(self.root),
                         commands=[], host_logs={}, cases={},
                         host=dict(os="Windows", cpu="x86_64", execution_arch="x86_64", execution_mode="native",
                                   kernel="10", page_size=4096),
                         loader={"status": "not_applicable", "route": "Windows PE CreateProcess"})
        self.fixtures = {}
        for name, fixture_name, mode in ((BUDGET, "listener-budget.mjs", []), (STOP, "stop-host.mjs", ["stop"])):
            key = f"sdk/node-abort/{fixture_name}"
            fixture = build.parent / "inputs" / key
            fixture.parent.mkdir(parents=True, exist_ok=True)
            fixture.write_bytes(f"sealed {fixture_name}".encode())
            self.fixtures[key] = fixture
            case_dir = self.output / "cases" / name
            case_dir.mkdir(parents=True)
            captures = {}
            for stream, filename, contents in (("stdin", "stdin.bin", b""), ("stdout", "stdout.log", MARKER),
                                               ("stderr", "stderr.log", b"")):
                capture = case_dir / filename
                capture.write_bytes(contents)
                captures[stream] = identity(capture)
            command = dict(argv=[str(self.host), str(fixture), *mode], cwd=str(case_dir),
                           stdio="actual regular files", timeout_seconds=30, exit_code=0, timed_out=False,
                           started_at="2026-01-01T00:00:00+00:00", finished_at="2026-01-01T00:00:01+00:00",
                           stdin=captures["stdin"], stdout_log=captures["stdout"]["path"],
                           stderr_log=captures["stderr"]["path"])
            self.lane["cases"][name] = dict(kind="ordinary", artifact=identity(self.host), fixture=identity(fixture),
                                            command=command, raw=captures)

    def replay(self, verify=True):
        lane = self.output / "lane.json"
        selection = self.root / "selection.json"
        report = self.root / f"matrix-{len(list(self.root.glob('matrix-*.json')))}.json"
        write_json(lane, self.lane)
        write_json(selection, dict(schema="qaplet-m3-native-selection.v1", handoff=identity(self.handoff),
                                   native={"win-x64": {"abort_c": identity(lane)}}))
        options = SimpleNamespace(selection=selection, report=report, path_map=[], endurance_driver=None)
        build = ({"ci": None}, {"qaplet-node-abort": self.host}, self.fixtures)
        if verify:
            with patch("m3_abort_c.verify_build", return_value=build):
                self.assertEqual(evaluate(options), 1)
        else:
            self.assertEqual(evaluate(options), 1)
        matrix = json.loads(report.read_bytes())
        self.assertEqual(matrix["status"], "incomplete")
        return next(row for row in matrix["native"] if row["target"] == "win-x64")

    def test_incomplete_build_is_visible_without_case_credit(self):
        row = self.replay(verify=False)
        self.assertIn("error", row["abort_c"])
        self.assertIn(BUDGET, row["cases"]["not_run"])

    def test_ordinary_evidence_does_not_fill_unobserved_cases(self):
        result = self.replay()["cases"]
        self.assertEqual(set(result["pass"]), {BUDGET, STOP})
        self.assertTrue({TIMEOUT, MEMORY, RETENTION} <= set(result["not_run"]))

    def test_success_suffix_does_not_hide_a_changed_capture(self):
        case = self.lane["cases"][STOP]
        capture = Path(case["raw"]["stdout"]["path"])
        capture.write_bytes(b"unexplained product output\n" + MARKER)
        case["raw"]["stdout"] = identity(capture)
        row = self.replay()
        self.assertEqual(row["cases"]["pass"], [BUDGET])
        self.assertIn("stdout", row["cases"]["nonpassing"][STOP]["reason"])

    def test_switching_stop_argument_to_failed_is_rejected(self):
        self.lane["cases"][STOP]["command"]["argv"][-1] = "failed"
        row = self.replay()
        self.assertEqual(row["cases"]["pass"], [BUDGET])
        self.assertIn("invocation", row["cases"]["nonpassing"][STOP]["reason"])

    def test_deliberate_memory_pressure_cannot_enter_the_ordinary_lane(self):
        self.lane["cases"][MEMORY] = self.lane["cases"].pop(STOP)
        row = self.replay()
        self.assertEqual(row["cases"]["pass"], [])
        self.assertIn(MEMORY, row["cases"]["not_run"])
        self.assertIn("Unknown ordinary", row["abort_c"]["error"])

    def test_workflow_builds_on_ubuntu_and_runs_every_native_target(self):
        jobs = json.loads((ROOT / ".github/workflows/m3-acceptance.yml").read_bytes())["jobs"]
        supplier = jobs["supply"]
        steps = supplier["steps"]
        build, = [step for step in steps if " build-abort-c " in step.get("run", "")]
        self.assertEqual(supplier["runs-on"], "ubuntu-24.04")
        seal = next(step for step in steps if step.get("id") == "seal")
        upload = next(step for step in steps if step.get("id") == "upload-supply")
        self.assertLess(steps.index(seal), steps.index(build))
        self.assertLess(steps.index(build), steps.index(upload))
        self.assertEqual(build["if"], "${{ !cancelled() && steps.seal.outcome == 'success' }}")
        self.assertEqual(build["run"], "python scripts/m3_ci.py build-abort-c "
                         "--supply out/m3-ci/supply --commit ${{ github.sha }}")
        run, = [step for step in jobs["native"]["steps"] if " --lane abort-c " in step.get("run", "")]
        self.assertEqual(run["if"], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertEqual(run["run"], "python scripts/m3_ci.py run --lane abort-c "
                         "--supply out/m3-ci/supply --commit ${{ github.sha }} --target ${{ matrix.target }} "
                         "--runner ${{ matrix.runner }} --output out/m3-ci/results/abort-c")


if __name__ == "__main__":
    unittest.main()
