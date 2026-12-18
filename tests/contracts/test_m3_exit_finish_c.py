# SPDX-License-Identifier: MIT
"""Native exit and finish C scoring contracts."""
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
from shutil import copytree
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import m3_exit_finish_c
import m3_files_c
from m3_exit_finish_c import CASES, FINISH, RESOURCES, contract_outcomes, exit_stdout
from m3_native_matrix import Originals, TARGETS, catalog, recorded_path
from m3_package_c import fixture_graph
from node_oracle import DARWIN_PS
from workflow_support import identity


SYNC_OUTPUT = (b'{"mode":"sync","engine_bytes_after_drive_minus_pre_exit":42,'
               b'"exit_hooks":1,"core_reason":0,"application_reason_before_close":5,'
               b'"application_exit_code":31,"root_before_terminal":0,"root_after_terminal":0,'
               b'"external_stop_joined":false,"actual_allocator_null":false,'
               b'"host_and_second_runtime_alive":true,"native_quiescent_after_actual_release":true}\n')


class LexicalAlias(type(ROOT)):
    # Model Windows path equality with two distinct objects on every test platform.
    def __eq__(self, other):
        return super().__eq__(other) is True or getattr(self, "alias_for", None) == other


class CaseOriginals(Originals):
    def __init__(self, expected, alternate, maps=()):
        super().__init__(maps)
        self.expected = expected
        self.alternate = alternate

    def path(self, original):
        if recorded_path(original) != recorded_path(self.expected):
            return super().path(original)
        alias = LexicalAlias(self.alternate)
        alias.alias_for = self.expected
        return alias


def recorded_case(root, lane, stdout, target="win-x64"):
    name = "exit-sync" if lane == m3_exit_finish_c else "directory-limits"
    here = root / "cases" / name
    here.mkdir(parents=True)
    if lane == m3_exit_finish_c:
        case = CASES[name]
        args = case.arguments((PureWindowsPath if target == "win-x64" else PurePosixPath)(here.as_posix()))
        loose = here / "fixture/entry.cjs"
        loose.parent.mkdir()
        loose.write_bytes(
            b"import('host:exit').then(({observe})=>{\n"
            b"process.on('beforeExit',()=>{throw Error('beforeExit during explicit termination')});"
            b"process.on('exit',code=>observe('exit',code));\nobserve('before');\n"
            b"try{process.exit(31)}catch{globalThis.kept=new Uint8Array(3*1024*1024);}"
            b"finally{globalThis.kept=new Uint8Array(3*1024*1024);}"
            b"globalThis.kept=new Uint8Array(3*1024*1024);\n});\n")
        graph = fixture_graph(here)
    else:
        case = None
        args = [name, "sealed fixture"]
        for subdir in ("items", "names"):
            (here / subdir).mkdir()
        for relative in ("items/a", "items/b", "names/abcd"):
            (here / relative).touch()
        loose = here / "names/abcd"
        graph = lane.capture_graph(here)
    capture = here.with_name(name + "-capture")
    capture.mkdir()
    stdin, out, err = (capture / part for part in ("stdin.bin", "stdout.log", "stderr.log"))
    stdin.touch()
    out.write_bytes(stdout)
    err.touch()
    command = {
        "argv": ["audited Host", *args], "cwd": here.as_posix() if target == "darwin-x64" else str(here),
        "pid": 101, "exit_code": 0,
        "timeout_seconds": 30, "max_output_bytes": 65536,
        "started_at": "2026-01-01T00:00:00Z", "finished_at": "2026-01-01T00:00:01Z",
        "stdin": identity(stdin), "stdout_log": str(out), "stderr_log": str(err),
        "logs": {"stdout": identity(out), "stderr": identity(err)},
        "stdio": {"stdin": "empty regular file", "stdout": "regular file", "stderr": "regular file"},
        "parent_fstat_regular": [True] * 3, "capture": {"truncated": False},
        "timed_out": False, "supervisor_reason": None,
        "supervisor_cleanup": {"scope": "owned non-breakaway Job", "complete": True,
                               "leader_pid": 101, "created_suspended": True, "assigned_before_resume": True,
                               "terminate_owned_job": True, "retained_processes_before_cleanup": 0,
                               "live_job_members_before_cleanup": [], "active_processes": 0},
    }
    row = {"artifact": {"path": "audited Host"}, "command": command, "graph": graph,
           "fixture": {"path": "sealed fixture"}}

    def replay(originals):
        args = (row, name) if case is None else (row, name, case)
        return lane.verify_case(originals, *args, recorded_path(root), [], target, set())

    return replay, command, here, loose


class ExitFinishCContract(unittest.TestCase):
    def test_cleanup_preflight_rejects_unbound_captures_before_digesting(self):
        proofs = ((m3_exit_finish_c, SYNC_OUTPUT),
                  (m3_files_c, b"file public C directory-limits: pass\n"))
        for lane, stdout in proofs:
            with self.subTest(lane=lane.SCOPE), TemporaryDirectory() as temporary:
                root = Path(temporary).resolve()
                replay, command, here, _ = recorded_case(root, lane, stdout, "darwin-x64")
                capture = here.with_name(here.name + "-capture")
                table = b"11 10 S\n101 101 Zs\n" + b"".join(
                    f"{pid} 22 S\n".encode("ascii") for pid in range(1000, 10000))
                group = {"runner_pid": 11}
                for phase in ("before", "after"):
                    sample = capture / f"group-{phase}.stdout.log"
                    stderr = capture / f"group-{phase}.stderr.log"
                    sample.write_bytes(table)
                    stderr.touch()
                    group[phase] = {"exit_code": 0, "argv": list(DARWIN_PS),
                                    "logs": {"stdout": identity(sample), "stderr": identity(stderr)}}
                command["supervisor_cleanup"] = {
                    "scope": "owned POSIX process group", "complete": True,
                    "retained_processes_before_cleanup": 0, "live_group_members_after": 0,
                    "group_sigkill_sent": False, "group_signal_errno": None, "escaped_sessions_claimed": False,
                    "descendants_reaped_by_runner": False, "darwin_group": group,
                }
                replay(Originals([]))
                logs = group["before"]["logs"]
                saved = logs.copy()
                foreign = root / "different-process-table.log"
                foreign.write_bytes(table)
                for name, candidate in (
                    ("inventory", {**saved, "extra": identity(foreign)}),
                    ("path", {**saved, "stdout": identity(foreign)}),
                    ("length", {**saved, "stdout": {**saved["stdout"], "size_bytes": 1}}),
                ):
                    with self.subTest(damage=name), patch("m3_native_matrix.identity", wraps=identity) as hashed:
                        group["before"]["logs"] = candidate
                        with self.assertRaises(ValueError):
                            replay(Originals([]))
                        hashed.assert_not_called()
                group["before"]["logs"] = saved
                stderr = Path(saved["stderr"]["path"])
                stderr.unlink()
                os.link(capture / "stderr.log", stderr)
                with patch("m3_native_matrix.identity", wraps=identity) as hashed:
                    with self.assertRaisesRegex(ValueError, "same physical case file"):
                        replay(Originals([]))
                    hashed.assert_not_called()

    def test_finish_cases_are_independent_and_resources_need_all_probes(self):
        inventory = catalog()["cases"]
        self.assertEqual(set(FINISH), {"20-c-held", "20-c-unsettled-throw"})
        self.assertEqual(inventory["20-c-held"]["c_route"], {"lane": "exit_finish_c", "modes": ["finish-held"]})
        facts = {"finish-held": {"status": "pass"}}
        result = contract_outcomes(facts)
        self.assertEqual(result["20-c-held"]["status"], "pass")
        self.assertEqual(result["20-c-unsettled-throw"]["status"], "not_run")
        self.assertEqual(result["19-exit-resources"]["status"], "not_run")
        self.assertNotIn("19-strong-exit", result)

        facts.update({name: {"status": "pass"} for name in RESOURCES if name != "exit-allocation"})
        self.assertEqual(contract_outcomes(facts)["19-exit-resources"]["status"], "not_run")
        facts["exit-allocation"] = {"status": "fail"}
        self.assertEqual(contract_outcomes(facts)["19-exit-resources"]["status"], "fail")
        facts["exit-allocation"] = {"status": "pass"}
        self.assertEqual(contract_outcomes(facts)["19-exit-resources"]["status"], "pass")
        self.assertNotEqual(CASES["exit-heap"].kind, CASES["exit-sync"].kind)
        self.assertNotEqual(CASES["finish-held"].kind, CASES["finish-unsettled-throw"].kind)

    def test_exit_stdout_rejects_wrong_types_modes_and_retained_storage(self):
        raw = SYNC_OUTPUT
        self.assertEqual(exit_stdout("sync", raw)["application_exit_code"], 31)
        for forged in (raw.replace(b'"exit_hooks":1', b'"exit_hooks":true'),
                       raw.replace(b'"core_reason":0', b'"core_reason":0.0'),
                       raw.replace(b'"mode":"sync"', b'"mode":"close"'),
                       raw.replace(b'":42', b'":1048576'),
                       raw.replace(b'":42', b'":-9223372036854775809'),
                       raw.replace(b'"exit_hooks":1', b'"exit_hooks":0,"exit_hooks":1')):
            with self.subTest(raw=forged):
                with self.assertRaises(ValueError):
                    exit_stdout("sync", forged)


    def test_strong_exit_needs_both_the_full_fixed_oracle_and_c_observations(self):
        from m3_exit_finish_c import STRONG, score_strong_exit

        contract = catalog()["cases"]["19-strong-exit"]
        route = contract["route"]
        row = {"cases": {"pass": [], "nonpassing": {}, "not_run": ["19-strong-exit"]}}
        row["oracle"] = {"replayed_suites": {route["suite"]: {name: "pass" for name in route["cases"]}}}
        score_strong_exit(row, contract)
        self.assertEqual(row["cases"]["not_run"], ["19-strong-exit"])

        probes = {mode: {"status": "pass"} for mode in STRONG}
        probes["exit-sync"] = {"status": "not_run"}
        row["exit_finish_c"] = {"ordinary": probes}
        score_strong_exit(row, contract)
        self.assertEqual(row["cases"]["not_run"], ["19-strong-exit"])

        probes["exit-sync"]["status"] = "pass"
        row["oracle"]["replayed_suites"][route["suite"]][route["cases"][0]] = "fail"
        score_strong_exit(row, contract)
        self.assertIn("19-strong-exit", row["cases"]["nonpassing"])
        self.assertFalse(row["cases"]["pass"])

        row["cases"]["not_run"].append("19-strong-exit")
        row["cases"]["nonpassing"].clear()
        row["oracle"]["replayed_suites"][route["suite"]][route["cases"][0]] = "pass"
        score_strong_exit(row, contract)
        self.assertEqual(row["cases"]["pass"], ["19-strong-exit"])


    def test_strong_exit_keeps_a_failure_when_the_other_route_is_absent(self):
        from m3_exit_finish_c import score_strong_exit

        case = "19-strong-exit"
        contract = catalog()["cases"][case]
        route = contract["route"]
        oracle_case = route["cases"][0]
        for observed, route_key, failed_mode, absent_key, status in (
            ({"oracle": {"replayed_suites": {route["suite"]: {oracle_case: "fail"}}}},
             "fixed_node", oracle_case, "public_c", "fail"),
            ({"oracle": {"replayed_suites": {route["suite"]: {oracle_case: "run_failed"}}}},
             "fixed_node", oracle_case, "public_c", "run_failed"),
            ({"exit_finish_c": {"ordinary": {"exit-sync": {"status": "fail"}}}},
             "public_c", "exit-sync", "fixed_node", "fail"),
        ):
            with self.subTest(route=route_key, status=status):
                row = {**observed, "cases": {"pass": [], "nonpassing": {}, "not_run": [case]}}
                score_strong_exit(row, contract)
                self.assertEqual(row["cases"]["not_run"], [])
                self.assertEqual(row["cases"]["pass"], [])
                failure = row["cases"]["nonpassing"][case]
                self.assertEqual(failure[route_key][failed_mode], status)
                self.assertEqual(set(failure[absent_key].values()), {"not_run"})

    def test_exit_capture_checks_actual_combined_budget_before_reading(self):
        with TemporaryDirectory() as temp:
            output = b' ' * (65536 - len(SYNC_OUTPUT)) + SYNC_OUTPUT
            replay, command, _, _ = recorded_case(Path(temp).resolve(), m3_exit_finish_c, output)
            self.assertEqual(replay(Originals([]))["raw"]["stdout"], command["logs"]["stdout"])

            stdout, stderr = (Path(command[name + "_log"]) for name in ("stdout", "stderr"))
            for excess_stdout, excess_stderr in ((b" ", b""), (b"", b" ")):
                with self.subTest(stdout_bytes=len(output) + len(excess_stdout)):
                    stdout.write_bytes(excess_stdout + output)
                    command["logs"]["stdout"] = identity(stdout)
                    # Keep the original stderr digest to require rejection before hashing.
                    stderr.write_bytes(excess_stderr)
                    with self.assertRaisesRegex(ValueError, "capture exceeds"):
                        replay(Originals([]))

    def test_native_capture_sizes_are_checked_before_any_digest_read(self):
        class UnreadOriginals(Originals):
            def file(self, record):
                self_test.fail(f"Attempted to digest {record['path']} before checking capture sizes")

        self_test = self
        for lane, stdout, fields, reason in (
            (m3_files_c, b'file public C directory-limits: pass\n', ('stdin', 'stdout', 'stderr'), 'raw streams'),
            (m3_exit_finish_c, SYNC_OUTPUT, ('stdin', 'stderr'), 'stdin or stderr'),
        ):
            for stream in fields:
                with self.subTest(lane=lane.SCOPE, stream=stream), TemporaryDirectory() as temp:
                    replay, command, _, _ = recorded_case(Path(temp).resolve(), lane, stdout)
                    record = command['stdin'] if stream == 'stdin' else command['logs'][stream]
                    Path(record['path']).write_bytes(b' ' * 4096)
                    with self.assertRaisesRegex(ValueError, reason):
                        replay(UnreadOriginals([]))

    def test_native_replay_binds_case_roots_and_loose_files_by_identity(self):
        for lane, stdout, loose_error in (
            (m3_files_c, b'file public C directory-limits: pass\n', 'filesystem fixture graph'),
            (m3_exit_finish_c, SYNC_OUTPUT, 'fixture was redirected'),
        ):
            with self.subTest(lane=lane.SCOPE), TemporaryDirectory() as temp:
                root = Path(temp).resolve() / "lane"
                replay, _, here, loose = recorded_case(root, lane, stdout)
                replay(Originals([]))

                diverted = copytree(here, root / "detached-case")
                capture = here.with_name(here.name + "-capture")
                diverted_capture = copytree(capture, diverted.with_name(diverted.name + "-capture"))
                originals = CaseOriginals(here, diverted, [f"{capture}={diverted_capture}"])
                with self.subTest(redirected="case root"):
                    with self.assertRaisesRegex(ValueError, "directory was redirected"):
                        replay(originals)

                alternate = diverted / loose.relative_to(here)
                originals = CaseOriginals(loose, alternate, [f"{loose.parent}={alternate.parent}"])
                with self.subTest(redirected="loose file"):
                    with self.assertRaisesRegex(ValueError, loose_error):
                        replay(originals)

    def test_ubuntu_build_supplies_all_native_targets(self):
        jobs = json.loads((ROOT / ".github/workflows/m3-acceptance.yml").read_bytes())["jobs"]
        supply = jobs["supply"]
        steps = supply["steps"]
        build, = (step for step in steps if " build-exit-finish-c " in step.get("run", ""))
        seal, = (step for step in steps if step.get("id") == "seal")
        upload, = (step for step in steps if step.get("id") == "upload-supply")
        self.assertEqual(supply["runs-on"], "ubuntu-24.04")
        self.assertLess(steps.index(seal), steps.index(build))
        self.assertLess(steps.index(build), steps.index(upload))
        self.assertEqual(build["if"], "${{ !cancelled() && steps.seal.outcome == 'success' && (needs.m3-plan.outputs.m3_mode != 'targeted') }}")
        native = jobs["native"]
        run, = (step for step in native["steps"] if " --lane exit-finish-c " in step.get("run", ""))
        self.assertEqual({row["target"] for row in native["strategy"]["matrix"]["include"]}, set(TARGETS))
        self.assertEqual(run["if"], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertEqual(run["run"], "python scripts/m3_ci.py run --lane exit-finish-c "
                         "--supply out/m3-ci/supply --commit ${{ github.sha }} --target ${{ matrix.target }} "
                         "--runner ${{ matrix.runner }} --output out/m3-ci/results/exit-finish-c")
