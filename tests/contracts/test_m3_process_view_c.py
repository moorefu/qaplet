# SPDX-License-Identifier: MIT
"""Read process-view C results through the native matrix."""
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from input_lock import InputLock

import m3_process_view_c
from m3_native_matrix import Originals, catalog, evaluate, recorded_path
from node_oracle import DARWIN_PS
from workflow_support import identity, write_json


BUDGET = "07-default-budgets"
ISOLATION = "07-isolation"
STOP = "07-stop-coercion"
WARNING = "07-warning-copy-limit"
SNAPSHOT = "07-snapshot"
MARKER = b"process07 public budgets, owner/POD, first cause, safe diagnostics and quiescent destruction: pass\n"
WARNING_LINES = (b"MaxListenersExceededWarning: Possible EventEmitter memory leak detected\n"
                 b"Error: qaplet07 printer reuse\n")


class ProcessViewCReplayContract(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        supply = self.root / "supply"
        build = supply / "process-view-c/build.json"
        self.host = build.parent / "artifacts/qaplet-node-process.com"
        self.host.parent.mkdir(parents=True)
        self.host.write_bytes(b"synthetic audited C Host")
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
        self.lane = dict(lineage, schema="qaplet-m3-ci-lane.v1", scope="process-view-c", target="win-x64",
                         formal_m3=False, build=identity(build), lineage=identity(self.handoff), ci=None,
                         evidence_directory=str(self.output), workspace=str(self.root),
                         commands=[], host_logs={}, cases={},
                         host=dict(os="Windows", cpu="x86_64", execution_arch="x86_64", execution_mode="native",
                                   kernel="10", page_size=4096),
                         loader={"status": "not_applicable", "route": "Windows PE CreateProcess"})
        self.inputs = {}
        for mode in (*m3_process_view_c.CASES.values(), "isolation-child"):
            member = f"sdk/modules/node-process-{mode}.mjs"
            path = build.parent / "inputs" / member
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(f"synthetic sealed {mode} fixture".encode())
            self.inputs[member] = path
        for case_id in (BUDGET, ISOLATION):
            mode = case_id.removeprefix("07-")
            fixture = self.inputs[f"sdk/modules/node-process-{mode}.mjs"]
            companions = ({"sdk/modules/node-process-isolation-child.mjs":
                           identity(self.inputs["sdk/modules/node-process-isolation-child.mjs"])}
                          if case_id == ISOLATION else {})
            self.add_case(case_id, mode, fixture, companions)

    def add_case(self, case_id, mode, fixture, companions, stderr=b""):
        here = self.output / "cases" / case_id
        here.mkdir(parents=True)
        command = self.capture([str(self.host), "--" + mode, str(fixture)], here, stderr)
        self.lane["cases"][case_id] = {"artifact": identity(self.host), "fixture": identity(fixture),
                                       "companions": companions, "command": command}

    def capture(self, argv, here, stderr):
        capture = here.with_name(here.name + "-capture")
        capture.mkdir()
        raw = {}
        for stream, name, data in (("stdin", "stdin.bin", b""), ("stderr", "stderr.log", stderr),
                                   ("stdout", "stdout.log", MARKER)):
            path = capture / name
            path.write_bytes(data)
            raw[stream] = identity(path)
        return dict(argv=argv, cwd=str(here),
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

    def replay(self, path_map=()):
        lane = self.output / "lane.json"
        selection = self.root / "selection.json"
        target = self.lane["target"]
        write_json(lane, self.lane)
        write_json(selection, {"schema": "qaplet-m3-native-selection.v1", "handoff": identity(self.handoff),
                               "native": {target: {"process_view_c": identity(lane)}}})
        report = self.root / f"matrix-{len(list(self.root.glob('matrix-*.json')))}.json"
        args = SimpleNamespace(selection=selection, report=report, path_map=path_map, endurance_driver=None)
        build = ({"ci": None}, {"qaplet-node-process": self.host}, self.inputs)
        with patch("m3_checkpoint_c.verify_build", return_value=build):
            self.assertEqual(evaluate(args), 1)
        matrix = json.loads(report.read_bytes())
        self.assertEqual(matrix["status"], "incomplete")
        return next(row for row in matrix["native"] if row["target"] == target)

    def test_public_c_selection_scores_only_observed_cases(self):
        row = self.replay()
        self.assertEqual(set(row["cases"]["pass"]), {BUDGET, ISOLATION})
        self.assertTrue({STOP, WARNING, SNAPSHOT, "07-native-status", "07-cwd-unc", "07-warning-copy-retirement"}
                        <= set(row["cases"]["not_run"]))
        self.assertNotIn("error", row["process_view_c"])

    def test_recorded_cases_replay_from_file_only_zip(self):
        self.output = self.root / "recorded"
        handoff = json.loads(self.handoff.read_bytes())
        build = ({"ci": None}, {m3_process_view_c.HOST: self.host}, self.inputs)

        def run_host(argv, cwd, timeout, env, limit, *, stdio):
            stderr = WARNING_LINES if argv[1] == "--warning-copy-limit" else b""
            return self.capture(argv, cwd, stderr)

        with (patch("m3_checkpoint_c.verify_build", return_value=build),
              patch("m3_process_view_c.supervised", side_effect=run_host)):
            m3_process_view_c.run(self.output, self.handoff.parent, [], self.lane, handoff, Originals([]))

        self.assertEqual(self.lane["status"], "pass")
        write_json(self.output / "lane.json", self.lane)
        archive = self.root / "native.zip"
        extracted = self.root / "extracted"
        with ZipFile(archive, "w") as upload:
            for item in self.output.rglob("*"):
                if item.is_file():
                    upload.write(item, item.relative_to(self.output).as_posix())
        with ZipFile(archive) as upload:
            upload.extractall(extracted)
        self.assertEqual(set(self.replay([f"{self.output}={extracted}"])["cases"]["pass"]),
                         set(m3_process_view_c.CASES))

    def test_missing_case_working_directory_is_a_case_failure(self):
        here = self.output / "cases" / ISOLATION
        here.rmdir()
        result = self.replay()["cases"]
        self.assertEqual(result["pass"], [BUDGET])
        self.assertIn(ISOLATION, result["nonpassing"][ISOLATION]["reason"])
        self.assertFalse(here.exists())

    def test_missing_isolation_sibling_is_a_case_failure(self):
        self.lane["cases"][ISOLATION]["companions"] = {}
        result = self.replay()["cases"]
        self.assertEqual(result["pass"], [BUDGET])
        self.assertIn("companion inventory", result["nonpassing"][ISOLATION]["reason"])

    def test_changed_mode_cannot_score_the_original_case(self):
        self.lane["cases"][ISOLATION]["command"]["argv"][1] = "--default-budgets"
        result = self.replay()["cases"]
        self.assertEqual(result["pass"], [BUDGET])
        self.assertIn("invocation", result["nonpassing"][ISOLATION]["reason"])

    def test_unretired_native_child_cannot_score_a_completed_host(self):
        fixture = self.inputs["sdk/modules/node-process-snapshot.mjs"]
        self.add_case(SNAPSHOT, "snapshot", fixture, {})
        self.lane["cases"][SNAPSHOT]["command"]["supervisor_cleanup"]["retained_processes_before_cleanup"] = 1
        result = self.replay()["cases"]
        self.assertEqual(set(result["pass"]), {BUDGET, ISOLATION})
        self.assertIn("cleanup", result["nonpassing"][SNAPSHOT]["reason"])

    def test_process_view_requires_a_measured_positive_integer_pid(self):
        command = self.lane["cases"][ISOLATION]["command"]
        for pid in (None, True, 0, -1, 10.0):
            with self.subTest(pid=pid):
                command["pid"] = pid
                command["supervisor_cleanup"]["leader_pid"] = pid
                result = self.replay()["cases"]
                self.assertEqual(result["pass"], [BUDGET])
                self.assertIn("positive integer PID", result["nonpassing"][ISOLATION]["reason"])

    def test_non_darwin_cleanup_rejects_extraneous_samples_before_digesting(self):
        command = self.lane["cases"][ISOLATION]["command"]
        foreign = self.root / "foreign.log"
        foreign.write_bytes(b"not a Windows Job observation")
        command["supervisor_cleanup"]["darwin_group"] = {
            phase: {"logs": {"stdout": identity(foreign)}} for phase in ("before", "after")
        }
        with patch("m3_native_matrix.identity", wraps=identity) as digest:
            result = self.replay()["cases"]
        self.assertEqual(result["pass"], [BUDGET])
        hashed = {Path(call.args[0]) for call in digest.call_args_list}
        self.assertNotIn(foreign, hashed)
        self.assertNotIn(Path(command["stdout_log"]), hashed)

    def test_darwin_cleanup_does_not_read_samples_aliased_to_another_case(self):
        self.lane["target"] = "darwin-x64"
        captures = {}
        for name, row in self.lane["cases"].items():
            command = row["command"]
            capture = captures[name] = Path(command["stdout_log"]).parent
            group = {"runner_pid": 11}
            for phase in ("before", "after"):
                stdout = capture / f"group-{phase}.stdout.log"
                stderr = capture / f"group-{phase}.stderr.log"
                stdout.write_bytes(b"11 11 S\n10 10 Zs\n")
                stderr.touch()
                group[phase] = {"exit_code": 0, "argv": list(DARWIN_PS),
                                "logs": {"stdout": identity(stdout), "stderr": identity(stderr)}}
            command["supervisor_cleanup"] = {
                "scope": "owned POSIX process group", "complete": True,
                "retained_processes_before_cleanup": 0, "live_group_members_after": 0,
                "group_sigkill_sent": False, "group_signal_errno": None, "escaped_sessions_claimed": False,
                "descendants_reaped_by_runner": False, "darwin_group": group,
            }
        launcher = (recorded_path(self.output), recorded_path(self.host.parents[1]), [])
        with patch("m3_process_view_c.native_launcher", return_value=launcher):
            self.assertEqual(self.replay()["cases"]["pass"], [BUDGET, ISOLATION])
            earlier = captures[BUDGET] / "group-before.stderr.log"
            later = captures[ISOLATION] / "stderr.log"
            earlier.unlink()
            os.link(later, earlier)
            with patch("m3_native_matrix.identity", wraps=identity) as digest:
                result = self.replay()["cases"]
            self.assertEqual(result["pass"], [])
            self.assertIn("aliases another case", result["nonpassing"][BUDGET]["reason"])
            hashed = {Path(call.args[0]) for call in digest.call_args_list}
            self.assertTrue(hashed.isdisjoint({earlier, later}))

    def test_changed_capture_is_rejected_even_with_updated_digest(self):
        command = self.lane["cases"][ISOLATION]["command"]
        capture = Path(command["stdout_log"])
        capture.write_bytes(b"unexpected output\n" + MARKER)
        command["logs"]["stdout"] = identity(capture)
        result = self.replay()["cases"]
        self.assertEqual(result["pass"], [BUDGET])
        self.assertIn("raw stdin, stdout or stderr", result["nonpassing"][ISOLATION]["reason"])

    def test_warning_copy_requires_two_exact_ordered_writes(self):
        fixture = self.inputs["sdk/modules/node-process-warning-copy-limit.mjs"]
        self.add_case(WARNING, "warning-copy-limit", fixture, {}, WARNING_LINES)
        self.assertIn(WARNING, self.replay()["cases"]["pass"])
        command = self.lane["cases"][WARNING]["command"]
        capture = Path(command["stderr_log"])
        capture.write_bytes(b"".join(reversed(WARNING_LINES.splitlines(keepends=True))))
        command["logs"]["stderr"] = identity(capture)
        result = self.replay()["cases"]
        self.assertEqual(set(result["pass"]), {BUDGET, ISOLATION})
        self.assertIn("raw stdin, stdout or stderr", result["nonpassing"][WARNING]["reason"])

    def test_over_budget_captures_are_rejected_before_any_stream_digest(self):
        command = self.lane["cases"][ISOLATION]["command"]
        for stream in ("stdout", "stderr"):
            capture = Path(command[stream + "_log"])
            capture.write_bytes(b"X" * 32769)
            command["logs"][stream] = {**identity(capture), "size_bytes": 1}
        with patch("m3_native_matrix.identity", wraps=identity) as digest:
            result = self.replay()["cases"]
        self.assertEqual(result["pass"], [BUDGET])
        self.assertIn("capture budget", result["nonpassing"][ISOLATION]["reason"])
        hashed = {Path(call.args[0]) for call in digest.call_args_list}
        self.assertIn(Path(self.lane["cases"][BUDGET]["command"]["stdout_log"]), hashed)
        rejected_streams = {Path(command["stdin"]["path"]), Path(command["stdout_log"]), Path(command["stderr_log"])}
        self.assertTrue(hashed.isdisjoint(rejected_streams), hashed & rejected_streams)

    def test_all_public_c_cases_apply_to_the_five_native_targets(self):
        inventory = catalog()
        targets = {row["target"] for row in inventory["native"]}
        fixtures = {
            BUDGET: "default-budgets", ISOLATION: "isolation", "07-listener-one": "listener-one",
            "07-safe-diagnostics": "safe-error", STOP: "stop-coercion", "07-warning-ignore": "warning-ignore",
            WARNING: "warning-copy-limit", SNAPSHOT: "snapshot",
        }
        for case_id, mode in fixtures.items():
            with self.subTest(case_id=case_id):
                case = inventory["cases"][case_id]
                self.assertEqual(set(case["applicable"]), targets)
                self.assertEqual(case["source"], f"tests/fixtures/modules/node-process-{mode}.mjs")
                self.assertIsNone(case["route"])

    def test_workflow_builds_on_ubuntu_and_consumes_on_all_native_targets(self):
        jobs = json.loads((ROOT / ".github/workflows/m3-acceptance.yml").read_bytes())["jobs"]
        supply, native = jobs["supply"], jobs["native"]
        self.assertEqual(supply["runs-on"], "ubuntu-24.04")
        self.assertEqual({row["target"] for row in native["strategy"]["matrix"]["include"]},
                         {"linux-x64", "linux-arm64", "win-x64", "darwin-x64", "darwin-arm64"})
        seal = next(step for step in supply["steps"] if step.get("id") == "seal")
        upload = next(step for step in supply["steps"] if step.get("id") == "upload-supply")
        build, = [step for step in supply["steps"] if " build-process-view-c " in step.get("run", "")]
        self.assertLess(supply["steps"].index(seal), supply["steps"].index(build))
        self.assertLess(supply["steps"].index(build), supply["steps"].index(upload))
        self.assertEqual(build["if"], "${{ !cancelled() && steps.seal.outcome == 'success' && (needs.m3-plan.outputs.m3_mode != 'targeted' || contains(needs.m3-plan.outputs.m3_groups, 'process')) }}")
        self.assertEqual(build["run"], "python scripts/m3_ci.py build-process-view-c "
                         "--supply out/m3-ci/supply --commit ${{ github.sha }}")
        run, = [step for step in native["steps"] if " --lane process-view-c " in step.get("run", "")]
        self.assertEqual(run["if"], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertEqual(run["run"], "python scripts/m3_ci.py run --lane process-view-c "
                         "--supply out/m3-ci/supply --commit ${{ github.sha }} --target ${{ matrix.target }} "
                         "--runner ${{ matrix.runner }} --output out/m3-ci/results/process-view-c")
