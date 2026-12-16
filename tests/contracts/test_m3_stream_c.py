# SPDX-License-Identifier: MIT
"""Replay the package-external stream examples through the native case catalog."""
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from input_lock import InputLock

from m3_native_matrix import evaluate
from workflow_support import identity, write_json


CASES = {
    "22-writable-budget": ("writable", b"Writable direct close with held writes: pass\nWritable budget and retirement: pass\n"),
    "23-readable-budget": ("readable", b"Readable queue budgets and Context retirement: pass\n"),
}


class StreamCFixture:
    case_specs = CASES
    scope = 'stream-c'

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        supply = self.root / "supply"
        build = supply / self.scope / "build.json"
        write_json(build, {})
        producer = supply / "sdk/build.json"
        write_json(producer, {"input_lock": InputLock().identity(),
                              "status": "pass", "sdk_recipe": {"git_commit": "source", "sha256": "recipe",
                   "files": [{**identity(ROOT / "compat/matrix.json"), "path": "compat/matrix.json"}]}})
        archive = supply / "sdk/artifacts/qaplet-sdk.zip"
        archive.parent.mkdir()
        archive.touch()
        self.handoff = supply / "lineage.json"
        lineage = {"source": "source", "recipe": "recipe", "sdk": "sdk"}
        write_json(self.handoff, dict(lineage, schema="qaplet-m3-ci-supply.v1", status="pass",
                                     supplier=identity(producer), archive=identity(archive),
                                     input_lock=identity(ROOT / "toolchains/qaplet.lock.json")))
        self.output = self.root / "native"
        self.lane = dict(lineage, schema="qaplet-m3-ci-lane.v1", scope=self.scope, target="win-x64",
                         formal_m3=False, build=identity(build), lineage=identity(self.handoff), ci=None,
                         evidence_directory=str(self.output), workspace=str(self.root),
                         commands=[], host_logs={}, cases={},
                         host=dict(os="Windows", cpu="x86_64", execution_arch="x86_64", execution_mode="native",
                                   kernel="10", page_size=4096),
                         loader={"status": "not_applicable", "route": "Windows PE CreateProcess"})
        self.artifacts, self.fixtures = {}, {}
        for case_id, (kind, marker) in self.case_specs.items():
            host = f"qaplet-node-{kind}"
            artifact = build.parent / "artifacts" / (host + ".com")
            artifact.parent.mkdir(exist_ok=True)
            artifact.write_bytes(kind.encode())
            self.artifacts[host] = artifact
            fixtures = []
            for member in self.members(kind):
                fixture = build.parent / "inputs" / member
                fixture.parent.mkdir(parents=True, exist_ok=True)
                fixture.write_bytes(member.encode())
                self.fixtures[member] = fixture
                fixtures.append(identity(fixture))
            here = self.output / "cases" / case_id
            here.mkdir(parents=True)
            capture = here.with_name(here.name + "-capture")
            capture.mkdir()
            raw = {}
            for key, filename, data in (("stdin", "stdin.bin", b""), ("stdout", "stdout.log", marker),
                                        ("stderr", "stderr.log", b"")):
                path = capture / filename
                path.write_bytes(data)
                raw[key] = identity(path)
            command = dict(argv=[str(artifact), *(fixture["path"] for fixture in fixtures)], cwd=str(here),
                           stdio={"stdin": "empty regular file", "stdout": "regular file", "stderr": "regular file"},
                           parent_fstat_regular=[True, True, True], timeout_seconds=30, max_output_bytes=65536,
                           exit_code=0, timed_out=False, supervisor_reason=None, capture={"truncated": False},
                           started_at="2026-01-01T00:00:00+00:00", finished_at="2026-01-01T00:00:01+00:00",
                           stdin=raw["stdin"], logs={key: raw[key] for key in ("stdout", "stderr")},
                           stdout_log=raw["stdout"]["path"], stderr_log=raw["stderr"]["path"], pid=10,
                           supervisor_cleanup=dict(scope="owned non-breakaway Job", leader_pid=10, complete=True,
                                                   retained_processes_before_cleanup=0, terminate_owned_job=True,
                                                   created_suspended=True, assigned_before_resume=True,
                                                   live_job_members_before_cleanup=[], active_processes=0))
            self.lane["cases"][case_id] = dict(artifact=identity(artifact), fixtures=fixtures, command=command)

    def members(self, kind):
        return [f"sdk/node-{kind}/{name}" for name in ("budget.mjs", "stop.mjs")]

    def replay(self):
        lane = self.output / "lane.json"
        selection = self.root / "selection.json"
        write_json(lane, self.lane)
        write_json(selection, {"schema": "qaplet-m3-native-selection.v1", "handoff": identity(self.handoff),
                               "native": {"win-x64": {self.scope.replace("-", "_"): identity(lane)}}})
        report = self.root / "matrix.json"
        args = SimpleNamespace(selection=selection, report=report, path_map=[], endurance_driver=None)
        with patch(f"m3_{self.scope.replace('-', '_')}.verify_build", return_value=({"ci": None}, self.artifacts, self.fixtures)):
            self.assertEqual(evaluate(args), 1)
        matrix = json.loads(report.read_bytes())
        self.assertEqual(matrix["status"], "incomplete")
        return next(row for row in matrix["native"] if row["target"] == "win-x64")["cases"]

class StreamCReplayContract(StreamCFixture, unittest.TestCase):
    def test_only_exact_stream_budget_cases_score(self):
        result = self.replay()
        self.assertEqual(set(result["pass"]), CASES.keys())
        self.assertTrue({"22-writable-oracle", "22-stream-identity", "23-readable-oracle",
                         "23-readable-lifecycle", "23-readable-default-limits"} <= set(result["not_run"]))

    def test_swapped_stop_fixture_is_refused(self):
        bad = self.lane["cases"]["23-readable-budget"]
        bad["fixtures"][1] = self.lane["cases"]["22-writable-budget"]["fixtures"][1]
        bad["command"]["argv"][2] = bad["fixtures"][1]["path"]
        result = self.replay()
        self.assertEqual(result["pass"], ["22-writable-budget"])
        self.assertIn("23-readable-budget", result["nonpassing"])

    def test_partial_writable_retirement_output_is_refused_before_reads(self):
        command = self.lane["cases"]["22-writable-budget"]["command"]
        stdout = Path(command["stdout_log"])
        stdout.write_bytes(CASES["22-writable-budget"][1].splitlines(keepends=True)[0])
        command["logs"]["stdout"] = identity(stdout)
        with patch("m3_native_matrix.identity", wraps=identity) as digest:
            result = self.replay()
        self.assertEqual(result["pass"], ["23-readable-budget"])
        self.assertIn("22-writable-budget", result["nonpassing"])
        self.assertTrue({Path(command["stdin"]["path"]), stdout, Path(command["stderr_log"])}
                        .isdisjoint(Path(call.args[0]) for call in digest.call_args_list))

    def test_job_cleanup_is_required_after_complete_stream_markers(self):
        bad = self.lane["cases"]["23-readable-budget"]["command"]
        bad["supervisor_cleanup"]["active_processes"] = 1
        result = self.replay()
        self.assertEqual(result["pass"], ["22-writable-budget"])
        self.assertIn("cleanup", result["nonpassing"]["23-readable-budget"]["reason"])

    def test_aliased_regular_captures_fail_before_reads(self):
        command = self.lane["cases"]["23-readable-budget"]["command"]
        stdin, stderr = Path(command["stdin"]["path"]), Path(command["stderr_log"])
        stderr.unlink()
        os.link(stdin, stderr)
        command["logs"]["stderr"] = identity(stderr)
        with patch("m3_native_matrix.identity", wraps=identity) as digest:
            result = self.replay()
        self.assertEqual(result["pass"], ["22-writable-budget"])
        self.assertIn("same physical case file", result["nonpassing"]["23-readable-budget"]["reason"])
        self.assertTrue({stdin, stderr}.isdisjoint(Path(call.args[0]) for call in digest.call_args_list))


    def test_captures_aliased_between_cases_are_refused_before_reads(self):
        writable = self.lane["cases"]["22-writable-budget"]["command"]
        readable = self.lane["cases"]["23-readable-budget"]["command"]
        first, second = (Path(command["stderr_log"]) for command in (writable, readable))
        second.unlink()
        os.link(first, second)
        readable["logs"]["stderr"] = identity(second)
        with patch("m3_native_matrix.identity", wraps=identity) as digest:
            result = self.replay()
        self.assertEqual(result["pass"], [])
        self.assertEqual(set(result["nonpassing"]), CASES.keys())
        self.assertTrue({first, second}.isdisjoint(Path(call.args[0]) for call in digest.call_args_list))

    def test_duplicated_log_path_field_is_checked_before_reads(self):
        command = self.lane["cases"]["23-readable-budget"]["command"]
        original = Path(command["stdout_log"])
        command["stderr_log"] = command["stdout_log"]
        with patch("m3_native_matrix.identity", wraps=identity) as digest:
            result = self.replay()
        self.assertIn("23-readable-budget", result["nonpassing"])
        self.assertNotIn(original, {Path(call.args[0]) for call in digest.call_args_list})


class StreamBudgetReplayContract(StreamCFixture, unittest.TestCase):
    scope = "stream-budget-c"
    case_specs = {
        "24-duplex-budget": ("duplex", b"Duplex side budgets and Context retirement: pass\n"),
        "25-stream-composition-budget": ("composition", b"Stream composition admission and retirement: pass\n"),
    }

    def members(self, kind):
        if kind == "composition":
            return [f"sdk/node-oracle/stream-composition-{name}.mjs" for name in ("budget", "held")]
        return super().members(kind)

    def setUp(self):
        super().setUp()
        for case_id, row in self.lane["cases"].items():
            command = row["command"]
            anchor = Path(command["cwd"]) / "case-cwd.txt"
            anchor.touch()
            row["cwd_anchor"] = identity(anchor)
            command["capture"].update(retained_budget_bytes=65536, observed_overshoot_bytes=0,
                                      observed_temporary_bytes={
                                          name: ref["size_bytes"] for name, ref in command["logs"].items()
                                      })

    def test_only_duplex_and_composition_budget_slots_score(self):
        result = self.replay()
        self.assertEqual(set(result["pass"]), self.case_specs.keys())
        self.assertIn("27-mixed-logical-fd", result["not_run"])
        self.assertIn("25-stream-composition-success", result["not_run"])

    def test_omitted_peer_cannot_hide_hardlinks(self):
        first, second = self.case_specs
        left, right = (Path(self.lane["cases"][case]["command"]["stderr_log"]) for case in (first, second))
        right.unlink()
        os.link(left, right)
        del self.lane["cases"][second]
        with patch("m3_native_matrix.identity", wraps=identity) as digest:
            result = self.replay()
        self.assertEqual(result["pass"], [])
        self.assertIn(first, result["nonpassing"])
        self.assertIn(second, result["not_run"])
        self.assertTrue({left, right}.isdisjoint(Path(call.args[0]) for call in digest.call_args_list))

    def test_typed_capture_counter_is_checked(self):
        name = "25-stream-composition-budget"
        self.lane["cases"][name]["command"]["capture"]["observed_overshoot_bytes"] = False
        result = self.replay()
        self.assertEqual(result["pass"], ["24-duplex-budget"])
        self.assertIn(name, result["nonpassing"])


if __name__ == "__main__":
    unittest.main()
