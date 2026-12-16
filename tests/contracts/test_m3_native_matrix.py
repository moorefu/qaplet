"""The native matrix preserves every mandatory target and its open routes."""
from copy import deepcopy
import json
import os
from pathlib import Path, PurePosixPath
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "scripts/m3_native_matrix.py"
sys.path.insert(0, str(RUNNER.parent))

from input_fixtures import oracle_supplier_fixture
from input_lock import InputLock

from m3_native_matrix import (Originals, TARGETS, TIMERS, check_invocation, collect_oracle, evaluate, replay_current_process_suite,
                              replay_oracle_case, replay_relocated, retain_mutation_trees,
                              verify_case_files, verify_package_tree,
                              native_host, verify_case_fixture, verify_child, verify_distinct_case_files, verify_profile_probe,
                              verify_retained_trees, verify_suite_capture_uniqueness)
import m3_package_cli
import sdk_node_example
from node_oracle import DARWIN_PS
from workflow_support import identity, write_json


class PackageResolutionRouteContract(unittest.TestCase):
    def test_invalid_or_incomplete_supplement_keeps_the_original_package_rows(self):
        from m3_native_matrix import MATRIX, PACKAGE_RESOLUTION, oracle_suite
        import node_oracle

        target = "linux-x64"
        host = {"os": "Linux", "cpu": "x86_64", "execution_arch": "x86_64", "execution_mode": "native",
                "kernel": "test", "page_size": 4096}
        suite = ROOT / PACKAGE_RESOLUTION
        cases = json.loads(suite.read_bytes())["cases"]
        ordinary = {row["id"] for row in cases}
        sources = {suite, MATRIX, ROOT / "scripts/node_oracle.py", *(ROOT / name for name in (
            m3_package_cli.LEGACY_RUNNER, m3_package_cli.REVIEW_RUNNER,
            *(case.source for case in m3_package_cli.CASES.values()),
            *(f"{m3_package_cli.FIXTURES}/{name}" for case in m3_package_cli.CASES.values()
              for name in case.companions),
        ))}
        for case in cases:
            fixture = suite.parent / case["fixture"]
            sources.add(fixture)
            sources.update(fixture.parent / name for name in case.get("inputs", []))
        files = [{**identity(source), "path": source.relative_to(ROOT).as_posix()} for source in sources]
        lock = node_oracle.load(node_oracle.LOCK)
        driver = identity(ROOT / "scripts/m3_package_cli.py")
        archive = {"sha256": "oracle", "size_bytes": 1}
        acquisition = {"sha256": "acquisition", "size_bytes": 1}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            report, producer, supply, cli = (root / name for name in ("run.json", "build.json", "supply.json", "qaplet.com"))
            cli.touch()
            write_json(producer, {"sdk_recipe": {"files": files}})
            write_json(supply, {"supply": "test"})
            handoff_ref = identity(supply)
            handoff = {"supplier": identity(producer), "source": "test"}
            index = {"host": host, "cli": identity(cli), "loader": None}
            receipt = {"schema": "qaplet.node-oracle.v1", "action": "run", "scope": "public-cli-differential",
                       "target": target, "host": host, "product_inputs": handoff_ref, "lock": identity(node_oracle.LOCK),
                       "flags": lock["flags"], "profile": lock["profile"], "acquisition": {"report": acquisition},
                       "supervisor_inputs": [identity(ROOT / "scripts/node_oracle.py")], "suite": identity(suite),
                       "cases": [{"id": row["id"], "oracle": {}, "product": {}} for row in cases],
                       "oracle": {"archive": archive, "executable": {"path": "node"}, "probe": {}},
                       "product_launcher": index["cli"], "product_command": [str(cli), "run", "--compat=node", "{fixture}"]}
            for supplemental in ({"driver": driver, "cases": []}, {"driver": driver, "cases": [None]}, None):
                with (
                    self.subTest(supplemental=supplemental),
                    patch("m3_native_matrix.verify_signed_acquisition", return_value=archive),
                    patch.object(Originals, "oracle_executable"),
                    patch("m3_native_matrix.verify_profile_probe"),
                    patch("m3_native_matrix.replay_oracle_case", return_value={"status": "pass"}),
                ):
                    receipt["package_cli"] = supplemental
                    write_json(report, receipt)
                    results = oracle_suite(Originals([]), identity(report), PACKAGE_RESOLUTION, target,
                                           handoff_ref, handoff, index, acquisition)
                    self.assertEqual({name for name, row in results.items() if row["status"] == "pass"}, ordinary)
                    if supplemental and supplemental["cases"] == []:
                        self.assertEqual(results.keys(), ordinary)
                    else:
                        self.assertEqual({name for name, row in results.items() if row["status"] == "invalid"},
                                         m3_package_cli.CASES.keys())

    def test_legacy_warning_requires_qaplets_generic_detail(self):
        case = m3_package_cli.CASES["13-legacy.cjs"]
        self.assertTrue(m3_package_cli.matches_warning(case, "product",
                        b"[DEP0128] DeprecationWarning: Legacy package main resolution is deprecated\r\n", 12))
        self.assertFalse(m3_package_cli.matches_warning(case, "product",
                         b"[DEP0128] DeprecationWarning: Legacy package main in /tmp/pkg/package.json\n", 12))

    def test_retained_tree_preflights_both_roles_before_opening_originals(self):
        for corruption in ("archive-path", "archive-length", "loose-length", "alias"):
            with self.subTest(corruption=corruption), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                rows = {}
                for role in ("oracle", "product"):
                    cwd = root / role
                    cwd.mkdir()
                    (cwd / "empty").mkdir()
                    (cwd / "entry.mjs").write_bytes(b"export {};\n")
                    rows[role] = {"status": "executed", "command": {"cwd": str(cwd)}}
                retain_mutation_trees({"cases": [rows]})
                trees = rows["mutation_trees"]
                archive = root / "product-tree.zip"
                loose = root / "product/entry.mjs"
                maps = []
                if corruption == "archive-path":
                    redirected = root / "redirected.zip"
                    redirected.write_bytes(archive.read_bytes())
                    maps.append(f"{archive}={redirected}")
                elif corruption == "archive-length":
                    archive.write_bytes(b"oversized" * 1024)
                elif corruption == "loose-length":
                    loose.write_bytes(b"oversized" * 1024)
                else:
                    loose.unlink()
                    os.link(root / "oracle/entry.mjs", loose)
                with patch.object(Path, "open", side_effect=AssertionError("must preflight before reading")), \
                        self.assertRaises(ValueError):
                    verify_retained_trees(Originals(maps), trees, root, {"entry.mjs": b"export {};\n"},
                                          {"empty/"}, subject="Package CLI")

    def test_package_cli_replays_darwin_samples_and_preflights_raw_captures(self):
        outcomes = {
            "darwin-valid": None,
            "stream-redirected": "Unexpected checkpoint original path",
            "stream-budget": "raw output exceeds",
            "darwin-invalid": "raw observation did not establish retirement",
            "darwin-size": "raw capture byte length differs",
            "darwin-redirected": "Unexpected checkpoint original path",
            "darwin-alias": "same physical case file",
        }
        for corruption, reason in outcomes.items():
            with self.subTest(corruption=corruption), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                case_id = "13-colon-imports"
                case = m3_package_cli.CASES[case_id]
                row = {"id": case_id, "status": "match"}
                darwin = corruption.startswith("darwin")
                budget = 8 if darwin else 64
                for pid, role in enumerate(("oracle", "product"), start=101):
                    cwd = root / case_id / role
                    cwd.mkdir(parents=True)
                    for name, content in case.tree().items():
                        path = cwd / name
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(content)
                    capture = cwd.with_name(role + "-capture")
                    capture.mkdir()
                    stdin, stdout, stderr = (capture / name for name in ("stdin.bin", "stdout.log", "stderr.log"))
                    for path in (stdin, stdout, stderr):
                        path.touch()
                    if darwin:
                        group = {"runner_pid": 100}
                        for phase in ("before", "after"):
                            group[phase] = {"exit_code": 0, "argv": list(DARWIN_PS), "logs": {}}
                            for stream, data in (("stdout", f"100 100 S\n{pid} {pid} Zs\n".encode()),
                                                 ("stderr", b"")):
                                path = capture / f"group-{phase}.{stream}.log"
                                path.write_bytes(data)
                                group[phase]["logs"][stream] = identity(path)
                        cleanup = {"scope": "owned POSIX process group", "group_sigkill_sent": False,
                                   "group_signal_errno": None, "escaped_sessions_claimed": False,
                                   "descendants_reaped_by_runner": False, "live_group_members_after": 0,
                                   "darwin_group": group}
                    else:
                        cleanup = {"scope": "owned non-breakaway Job", "leader_pid": pid,
                                   "created_suspended": True, "assigned_before_resume": True,
                                   "terminate_owned_job": True, "live_job_members_before_cleanup": [],
                                   "active_processes": 0}
                    cleanup.update(complete=True, retained_processes_before_cleanup=0)
                    command = {"cwd": str(cwd), "argv": [role, str(cwd / case.entry)], "pid": pid, "exit_code": 0,
                               "stdin": identity(stdin), "stdout_log": str(stdout), "stderr_log": str(stderr),
                               "logs": {"stdout": identity(stdout), "stderr": identity(stderr)},
                               "stdio": {"stdin": "empty regular file", "stdout": "regular file",
                                         "stderr": "regular file"}, "parent_fstat_regular": [True] * 3,
                               "max_output_bytes": budget,
                               "capture": {"retained_budget_bytes": budget, "truncated": False},
                               "timed_out": False, "supervisor_reason": None, "supervisor_cleanup": cleanup,
                               "started_at": "2026-01-01T00:00:00+00:00", "finished_at": "2026-01-01T00:00:01+00:00"}
                    row[role] = {"command": command, "status": "executed"}
                retain_mutation_trees({"cases": [row]})
                maps = []
                if corruption == "stream-redirected":
                    foreign = root / "redirected.stdout.log"
                    foreign.touch()
                    maps.append(f"{stdout}={foreign}")
                elif corruption == "stream-budget":
                    for stream, path in (("stdout", stdout), ("stderr", stderr)):
                        path.write_bytes(b"x" * 33)
                        command["logs"][stream] = identity(path)
                elif corruption in ("darwin-invalid", "darwin-size"):
                    path = capture / "group-after.stdout.log"
                    path.write_bytes(b"102 102 Zs\n")
                    if corruption == "darwin-invalid":
                        group["after"]["logs"]["stdout"] = identity(path)
                elif corruption == "darwin-redirected":
                    path = capture / "group-after.stdout.log"
                    foreign = root / "redirected.ps.log"
                    foreign.write_bytes(path.read_bytes())
                    maps.append(f"{path}={foreign}")
                elif corruption == "darwin-alias":
                    path = capture / "group-after.stderr.log"
                    path.unlink()
                    os.link(root / case_id / "oracle-capture" / path.name, path)
                    group["after"]["logs"]["stderr"] = identity(path)
                driver = ROOT / "scripts/m3_package_cli.py"
                receipt = {"supervisor_inputs": [{"path": str(driver)}],
                           "package_cli": {"driver": identity(driver), "cases": [row]}}
                sources = [case.source, m3_package_cli.LEGACY_RUNNER, m3_package_cli.REVIEW_RUNNER]
                frozen = {name: identity(ROOT / name) for name in sources}
                real_open = Path.open

                def guard_open(path, *args, **kwargs):
                    if corruption not in ("darwin-valid", "darwin-invalid"):
                        self.assertFalse(path.is_relative_to(root), f"Read unverified original {path}")
                    return real_open(path, *args, **kwargs)

                with patch.object(Path, "open", guard_open), patch.dict(m3_package_cli.CASES, {case_id: case}, clear=True):
                    try:
                        results = m3_package_cli.replay(Originals(maps), receipt, frozen, root,
                                                       "darwin-x64" if darwin else "win-x64",
                                                       ["oracle"], ["product"], [])
                    except ValueError as error:
                        self.assertEqual(corruption, "darwin-alias")
                        self.assertIn(reason, str(error))
                    else:
                        if reason is None:
                            self.assertEqual(results[case_id], {"status": "pass"})
                        else:
                            self.assertEqual(results[case_id]["status"], "invalid")
                            self.assertIn(reason, results[case_id]["reason"])

    def test_fixed_package_tree_requires_exact_companion_spelling(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "entry.cjs").touch()
            wrong_spelling = "node_modules/sample/Package.json"
            package = root / wrong_spelling
            package.parent.mkdir(parents=True)
            package.write_bytes(b"{}")
            verify_package_tree(Originals([]), str(root), "entry.cjs", [wrong_spelling])
            with self.assertRaisesRegex(ValueError, "case tree differs from the fixed graph"):
                verify_package_tree(Originals([]), str(root), "entry.cjs", ["node_modules/sample/package.json"])

    def test_catalog_routes_only_source_asserted_package_contracts(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "catalog.json"
            subprocess.run([sys.executable, str(RUNNER), "catalog", "--report", str(report)], check=True)
            catalog = json.loads(report.read_bytes())
        suite = "tests/fixtures/node-package/oracle-suite.json"
        cases = catalog["cases"]
        formal = {"13-conditions.cjs", "13-conditions.mjs", "13-targets.cjs", "13-targets.mjs",
                  "13-create-require.mjs", "13-search.cjs", "13-search.mjs"}
        entries = {entry["id"]: entry for entry in json.loads((ROOT / suite).read_bytes())["cases"]}
        for case_id in formal:
            with self.subTest(case_id=case_id):
                run_id = case_id.replace(".", "-")
                self.assertEqual(cases[case_id]["route"], {"suite": suite, "cases": [run_id]})
                self.assertEqual((ROOT / cases[case_id]["source"]), (ROOT / suite).parent / entries[run_id]["fixture"])
                self.assertEqual(set(cases[case_id]["applicable"]), {row["target"] for row in catalog["native"]})
        self.assertEqual(set(entries) - {case_id.replace(".", "-") for case_id in formal},
                         {"13-entry-cjs"})
        additional = {"13-bare-fallback", "13-colon-imports", "13-encoded-subpath", "13-legacy.cjs", "13-legacy.mjs"}
        self.assertEqual({case_id for case_id, case in cases.items()
                          if case["route"] and case["route"]["suite"] == suite}, formal | additional)
        for case_id in additional:
            with self.subTest(case_id=case_id):
                self.assertEqual(cases[case_id]["route"], {"suite": suite, "cases": [case_id]})
                self.assertEqual(set(cases[case_id]["applicable"]), {row["target"] for row in catalog["native"]})
        self.assertIsNone(cases["13-os-packages"]["route"])
        for entry in entries.values():
            self.assertEqual(entry["stdio"], "regular-files")
            self.assertEqual(entry["contract"], {"exit_code": 0, "stdout": "empty", "stderr": "empty"})
            self.assertEqual(len(entry["inputs"]), len(set(entry["inputs"])))
            self.assertIn("package.json", entry["inputs"])
            self.assertTrue(all(((ROOT / suite).parent / name).is_file() for name in entry["inputs"]))


class CheckpointReplayContract(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.build = self.root / "supply/checkpoint-c"
        self.artifact = self.build / "artifacts/qaplet-node-checkpoints.com"
        self.fixture = self.build / "inputs/sdk/node-checkpoints/quota-mixed.mjs"
        for path in (self.artifact, self.fixture):
            path.parent.mkdir(parents=True)
            path.write_bytes(b"case input")
        build = self.build / "build.json"
        write_json(build, {})
        producer = self.root / "producer.json"
        write_json(producer, {"input_lock": InputLock().identity(),
                              "status": "pass", "sdk_recipe": {"git_commit": "source", "sha256": "recipe",
                   "files": [{**identity(ROOT / "compat/matrix.json"), "path": "compat/matrix.json"}]}})
        archive = self.root / "sdk.zip"
        archive.touch()
        self.handoff = self.root / "lineage.json"
        lineage = {"source": "source", "recipe": "recipe", "sdk": "sdk"}
        write_json(self.handoff, dict(lineage, schema="qaplet-m3-ci-supply.v1", status="pass",
                   supplier=identity(producer), archive=identity(archive),
                   input_lock=identity(ROOT / "toolchains/qaplet.lock.json")))
        self.lane = dict(lineage, schema="qaplet-m3-ci-lane.v1", scope="checkpoint-c", target="win-x64",
                         formal_m3=False, build=identity(build), lineage=identity(self.handoff), ci=None,
                         evidence_directory=str(self.root), workspace=str(self.root), commands=[], host_logs={},
                         host=dict(os="Windows", cpu="x86_64", execution_arch="x86_64", execution_mode="native",
                                   kernel="10", page_size=4096),
                         loader={"status": "not_applicable", "route": "Windows PE CreateProcess"}, cases={})
        for mode in ("quota-small", "quota-roomy"):
            case_dir = self.root / "cases" / ("16-c-" + mode)
            case_dir.mkdir(parents=True)
            raw = {}
            for stream, name, content in (("stdin", "stdin.bin", b""), ("stderr", "stderr.log", b""),
                                          ("stdout", "stdout.log", b"checkpoint public C: pass\n")):
                capture = case_dir / name
                capture.write_bytes(content)
                raw[stream] = identity(capture)
            command = dict(argv=[str(self.artifact), mode, str(self.fixture)], cwd=str(case_dir),
                           stdio="actual regular files", timeout_seconds=30, exit_code=0, timed_out=False,
                           started_at="2026-01-01T00:00:00+00:00", finished_at="2026-01-01T00:00:01+00:00",
                           stdin=raw["stdin"], stdout_log=raw["stdout"]["path"], stderr_log=raw["stderr"]["path"])
            self.lane["cases"][case_dir.name] = dict(kind="ordinary", command=command, raw=raw,
                                                     artifact=identity(self.artifact), fixture=identity(self.fixture))

    def assert_rejected_case(self, reason):
        lane = self.root / "lane.json"
        selection = self.root / "selection.json"
        write_json(lane, self.lane)
        write_json(selection, dict(schema="qaplet-m3-native-selection.v1", handoff=identity(self.handoff),
                                   native={"win-x64": {"checkpoint_c": identity(lane)}}))
        counts = sum(1 for _ in self.root.glob("matrix-*.json"))
        report = self.root / f"matrix-{counts}.json"
        build = ({"ci": None}, {"qaplet-node-checkpoints": self.artifact},
                 {"sdk/node-checkpoints/quota-mixed.mjs": self.fixture})
        with patch("m3_checkpoint_c.verify_build", return_value=build):
            self.assertEqual(evaluate(SimpleNamespace(selection=selection, report=report, path_map=[],
                                                      endurance_driver=None)), 1)
        matrix = json.loads(report.read_bytes())
        row = next(row for row in matrix["native"] if row["target"] == "win-x64")
        self.assertEqual(row["cases"]["pass"], ["16-c-quota-roomy"])
        self.assertIn(reason, row["cases"]["nonpassing"]["16-c-quota-small"]["reason"])

    def test_controlled_checkpoint_outcomes_reach_the_matrix_with_their_scope(self):
        lane = self.root / "lane.json"
        selection = self.root / "selection.json"
        report = self.root / "matrix.json"
        write_json(lane, self.lane)
        write_json(selection, dict(schema="qaplet-m3-native-selection.v1", handoff=identity(self.handoff),
                                   native={"win-x64": {"checkpoint_c": identity(lane)}}))
        ordinary = {"16-c-quota-roomy": {"kind": "ordinary", "status": "pass"}}
        controlled = {
            "16-c-held-stop": {"kind": "controlled-held-executor", "status": "pass"},
            "16-c-held-exception": {"kind": "controlled-held-executor", "status": "fail", "reason": "held worker missing"},
            "16-c-allocation-native": {"kind": "controlled-allocation", "status": "not_run"},
        }
        with patch("m3_checkpoint_c.replay", return_value={"ordinary": ordinary, "controlled": controlled}):
            self.assertEqual(evaluate(SimpleNamespace(selection=selection, report=report, path_map=[],
                                                      endurance_driver=None)), 1)
        matrix = json.loads(report.read_bytes())
        row = next(row for row in matrix["native"] if row["target"] == "win-x64")
        self.assertEqual(set(row["cases"]["pass"]), {"16-c-quota-roomy", "16-c-held-stop"})
        self.assertEqual(row["cases"]["nonpassing"]["16-c-held-exception"], controlled["16-c-held-exception"])
        self.assertIn("16-c-allocation-native", row["cases"]["not_run"])
        self.assertIn("16-c-allocation-engine", row["cases"]["not_run"])
        self.assertEqual(row["checkpoint_c"]["ordinary"], ordinary)
        self.assertEqual(row["checkpoint_c"]["controlled"], controlled)

    def test_malformed_command_timestamp_is_a_case_failure(self):
        command = self.lane["cases"]["16-c-quota-small"]["command"]
        for field, value in (("started_at", None), ("finished_at", 7)):
            with self.subTest(field=field):
                original = command[field]
                command[field] = value
                self.assert_rejected_case("timestamp")
                command[field] = original

    def test_present_non_object_case_is_a_failure(self):
        for value in (None, "invalid", [], 7):
            with self.subTest(value=value):
                self.lane["cases"]["16-c-quota-small"] = value
                self.assert_rejected_case("must be an object")

    @unittest.skipUnless(os.name == "posix", "POSIX symlink control")
    def test_same_bytes_through_a_symlink_outside_the_case_are_rejected(self):
        capture = Path(self.lane["cases"]["16-c-quota-small"]["raw"]["stdout"]["path"])
        outside = self.root / "outside.log"
        outside.write_bytes(capture.read_bytes())
        capture.unlink()
        capture.symlink_to(outside)
        self.assert_rejected_case("original path")


class RelocationReplayContract(unittest.TestCase):
    def test_rejects_unbound_relocation_before_reading_originals(self):
        linux_receipt = {"path": "absent-linux.json", "sha256": "1" * 64, "size_bytes": 41}
        windows_receipt = {"path": "absent-windows.json", "sha256": "2" * 64, "size_bytes": 42}
        handoff = {"replay": {"linux-x64": {"status": "local_complete", "receipt": linux_receipt}}}
        for target, receipt in (("linux-x64", windows_receipt), ("win-x64", linux_receipt),
                                ("darwin-arm64", linux_receipt)):
            with self.subTest(target=target, receipt=receipt["path"]), self.assertRaisesRegex(ValueError, "bound"):
                replay_relocated(Originals([]), receipt, target, handoff, {})

    def test_rejects_substitute_fixture_or_changed_command_at_the_reader(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            report_file = root / "report.json"
            execution = root / "removed execution"
            host_file = root / "host.com"
            host_file.touch()
            host = {**identity(host_file), "name": "qaplet-node-example", "audit": {"status": "pass"}}
            package_file = root / "sdk.zip"
            members = []
            with ZipFile(package_file, "w") as archive:
                for name in ("qaplet.com", sdk_node_example.ENTRY, sdk_node_example.MATRIX):
                    payload = root / Path(name).name
                    payload.write_bytes(b"{}")
                    archive.write(payload, name)
                    members.append({**identity(payload), "file": name})
            package = {**identity(package_file), "members": members}
            producer = root / "producer.json"
            write_json(producer, {"package": package})
            compiled = root / "compiled.json"
            write_json(compiled, {"artifacts": [host], "package": package, "host": {"os": "Linux"},
                                  "producer_report": identity(producer), "status": "pass", "scope": "node-example-consume"})
            observer = identity(sdk_node_example.__file__)
            package_reader = identity(ROOT / "scripts/sdk.py")
            supplier = {"package": package, "sdk_recipe": {"files": [{**package_reader, "path": "scripts/sdk.py"}]}}
            selected = sdk_node_example.selected_inputs(package, host, None)
            names = dict(host=sdk_node_example.HOST, cli="qaplet.com", fixture=sdk_node_example.ENTRY,
                         matrix=sdk_node_example.MATRIX)
            relocated = {name: {**selected[name], "path": str(execution / relative)} for name, relative in names.items()}
            fixture, substitute = root / "missing import.mjs", root / "absent entry.mjs"
            fixture.write_bytes(b"import './absent dependency.mjs';\n")
            substitute.write_bytes(fixture.read_bytes())
            other = root / "other" / fixture.name
            other.parent.mkdir()
            other.write_bytes(fixture.read_bytes())
            cases = ["host-stdout", "host-stderr", "host-stop", "host-abi", "host-unset", "host-unsafe",
                     "cli-capabilities", "cli-missing-entry", "cli-missing-import"]
            cwd = str(execution / "application data" / cases[0])
            command = {"argv": [str(execution / names["host"]), str(execution / names["fixture"]), "stdout"],
                       "cwd": cwd, "exit_code": 0, "product_cleanup_claimed": False,
                       "runtime_environment": {"PATH": "", "LANG": "C.UTF-8", "TZ": "UTC",
                                               "TMPDIR": cwd, "TEMP": cwd, "TMP": cwd, "SYSTEMROOT": r"C:\Windows"}}
            native = {"os": "Windows", "execution_arch": "x86_64", "cpu": "x86_64",
                      "kernel": "10", "page_size": 4096, "execution_mode": "native"}
            loader = {"status": "not_applicable", "route": "Windows PE CreateProcess"}
            report = dict(source="source", recipe="recipe", sdk="sdk", supplier=identity(producer), archive=package,
                          scope="relocated-node-sdk", status="pass", execution_directory_removed=True, host=native,
                          execution_directory=str(execution), relocated_after=relocated, loader=loader,
                          relocated={**relocated, "cwd_distinct_from_artifact_and_source": True},
                          original_host=host, host_supplier=identity(compiled), consumer_source=observer,
                          package_reader_source=package_reader, missing_import_fixture=identity(fixture))
            mapped_fixture = {**identity(fixture), "path": "archived-location/missing import.mjs"}
            variants = [(identity(substitute), {}, "missing import fixture"),
                        (identity(other), {}, "missing import fixture"),
                        (mapped_fixture, {"argv": [1]}, "argument vector")]
            for environment in (None, {**command["runtime_environment"], "LANG": "C"},
                                {**command["runtime_environment"], "TMP": str(root)},
                                {**command["runtime_environment"], "NODE_OPTIONS": "--require=extra.cjs"},
                                {**command["runtime_environment"], "SYSTEMROOT": 1}):
                variants.append((identity(fixture), {"runtime_environment": environment}, "host-only environment"))
            def reject(target, report, first, reason):
                write_json(report_file, {**report, "commands": [first, *({} for _ in cases[1:])],
                                         "cases": [{"case_id": cases[0], "status": "pass", "required": True,
                                                    "platform_scope": report["host"]["os"], "commands": [first]},
                                                   *({"case_id": name} for name in cases[1:])]})
                record = identity(report_file)
                handoff = {**report, "host_compile_receipt": identity(compiled), "host_artifact": host,
                           "relocated_consumer_source": {"entrypoint": observer}, "replay": {
                               target: {"status": "local_complete", "receipt": record, "host": report["host"],
                                        "loader": report["loader"], "cases": cases}}}
                with self.assertRaisesRegex(ValueError, reason):
                    replay_relocated(Originals([f"archived-location={root}", f"/recorded originals={root}"]),
                                     record, target, handoff, supplier)

            for original, change, reason in variants:
                with self.subTest(original=original["path"], change=change):
                    reject("win-x64", {**report, "missing_import_fixture": original}, {**command, **change}, reason)

            loader_file = root / "ape-x86_64.elf"
            loader_file.touch()
            linux_loader = {**identity(loader_file), "path": f"/recorded originals/{loader_file.name}"}
            linux_execution = PurePosixPath("/tmp/removed execution")
            linux_names = {**names, "loader": loader_file.name}
            linux_selected = {**selected, "loader": linux_loader}
            linux_relocated = {name: {**linux_selected[name], "path": str(linux_execution / relative)}
                               for name, relative in linux_names.items()}
            linux_report = {**report, "host": {**native, "os": "Linux", "kernel": "6.8"},
                            "execution_directory": str(linux_execution), "loader": linux_loader,
                            "relocated": {**report["relocated"], **linux_relocated}, "relocated_after": linux_relocated}
            linux_cwd = str(linux_execution / "application data" / cases[0])
            linux_environment = dict(PATH="", LANG="C.UTF-8", TZ="UTC", TMPDIR=linux_cwd, TEMP=linux_cwd, TMP=linux_cwd)
            linux_command = {**command, "cwd": linux_cwd, "runtime_environment": linux_environment,
                             "argv": [str(linux_execution / linux_names[name]) for name in ("loader", "host", "fixture")]
                                     + ["stdout"]}

            with patch("m3_native_matrix.InputLock") as input_lock:
                input_lock.return_value.component.return_value = {
                    "files": [{**linux_loader, "path": "bin/ape-x86_64.elf"}]}
                argv = linux_command["argv"].copy()
                bad_fixture = str(linux_execution / r"sdk/modules\application-node.mjs")
                argv[2] = bad_fixture
                with self.subTest(linux="literal backslash in argv"):
                    reject("linux-x64", linux_report, {**linux_command, "argv": argv}, "Unexpected relocated command")
                with self.subTest(linux="literal backslash in cwd"):
                    bad_cwd = str(linux_execution / r"application data\host-stdout")
                    environment = {**linux_environment, "TMPDIR": bad_cwd, "TEMP": bad_cwd, "TMP": bad_cwd}
                    reject("linux-x64", linux_report, {**linux_command, "cwd": bad_cwd, "runtime_environment": environment},
                           "Unexpected relocated command")
                with self.subTest(linux="literal backslash in relocated path"):
                    changed = {**linux_relocated, "fixture": {**linux_relocated["fixture"], "path": bad_fixture}}
                    reject("linux-x64", {**linux_report, "relocated_after": changed}, linux_command, "Relocated path")


class OracleInvocationContract(unittest.TestCase):
    def test_console_pipe_replay_checks_exit_captures_and_exact_windows_order(self):
        suite = ROOT / "tests/fixtures/node-oracle/util-console-suite.json"
        case = next(case for case in json.loads(suite.read_text(encoding="utf-8"))["cases"]
                    if case["id"] == "31-console-pipe-pressure")
        fixture = suite.parent / case["fixture"]
        original = identity(fixture)
        frozen = {fixture.relative_to(ROOT).as_posix(): original}
        orders = {"oracle": ["ready", "return", "callback"],
                  "product": ["backpressure", "return", "drain", "callback"]}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            row = {"fixture": original, "platform": "win-x64", "status": "match", "differences": [],
                   "known_difference": None, "console_pipe_orders": orders}
            for pid, role in enumerate(orders, start=101):
                cwd = root / role
                capture = root / (role + "-capture")
                cwd.mkdir()
                capture.mkdir()
                local = cwd / fixture.name
                local.write_bytes(fixture.read_bytes())
                stdout, stderr, stdin = (capture / name for name in ("stdout.log", "stderr.log", "stdin.bin"))
                stdout.write_bytes(b"a" * 131072 + b"\n")
                stderr.write_bytes((json.dumps(orders[role], separators=(",", ":")) + "\n").encode("ascii"))
                stdin.touch()
                cleanup = {"scope": "owned non-breakaway Job", "complete": True, "leader_pid": pid,
                           "created_suspended": True, "assigned_before_resume": True, "terminate_owned_job": True,
                           "retained_processes_before_cleanup": 0, "live_job_members_before_cleanup": [],
                           "active_processes": 0}
                command = {"cwd": str(cwd), "pid": pid, "exit_code": 0, "argv": [role, str(local)],
                           "stdin": identity(stdin), "stdout_log": str(stdout), "stderr_log": str(stderr),
                           "logs": {"stdout": identity(stdout), "stderr": identity(stderr)},
                           "stdio": {"stdin": "empty regular file", "stdout": "slow pipe", "stderr": "pipe"},
                           "capture": {"truncated": False}, "timed_out": False, "supervisor_reason": None,
                           "supervisor_cleanup": cleanup}
                row[role] = {"command": command, "pid": pid, "status": "executed", "fixture": identity(local),
                             "fixture_after": identity(local), "inputs": {}, "files": {}}

            def replay(candidate, inputs=frozen):
                return replay_oracle_case(Originals([]), candidate, case, suite,
                                          ["oracle"], ["product"], [], "win-x64", root, inputs)

            self.assertEqual(replay(row)["console_pipe_orders"], orders)
            self.assertEqual(replay(row)["status"], "pass")
            self.assertIn("absent from the SDK recipe", replay(row, {})["reason"])
            self.assertIn("orders differ", replay({**row, "console_pipe_orders": {}})["reason"])
            product = row["product"]["command"]
            product["exit_code"] = 1
            self.assertIn("Raw differential result changed", replay(row)["reason"])
            product["exit_code"] = 0
            product["supervisor_cleanup"]["active_processes"] = 1
            self.assertIn("Windows Job cleanup", replay(row)["reason"])
            product["supervisor_cleanup"]["active_processes"] = 0
            original_stdout = Path(product["stdout_log"])
            original_stdout.write_bytes(b"b" + original_stdout.read_bytes()[1:])
            self.assertEqual(replay(row)["status"], "invalid")
            product["logs"]["stdout"] = identity(original_stdout)
            self.assertIn("Raw differential result changed", replay(row)["reason"])

    def test_replay_uses_the_selected_sdks_frozen_entry_fixture(self):
        suite = ROOT / "tests/fixtures/node-oracle/process-suite.json"
        relative = "tests/fixtures/modules/node-process-cwd-os-limit.mjs"
        case = {"fixture": "../modules/node-process-cwd-os-limit.mjs"}
        with tempfile.TemporaryDirectory() as temporary:
            raw = Path(temporary) / "node-process-cwd-os-limit.mjs"
            raw.write_bytes(b"// Original fixture bytes from the selected SDK\n")
            frozen = identity(raw)
            row = {"fixture": frozen, "platform": "linux-x64", "status": "not_run", "oracle": {}, "product": {}}
            args = (Originals([]), row, case, suite, [], [], [], "linux-x64", raw.parent)
            result = replay_oracle_case(*args, {relative: {**frozen, "path": relative}})
            self.assertEqual(result["status"], "not_run")
            self.assertEqual(replay_oracle_case(*args, {})["reason"], "Wrong original fixture")

    def test_darwin_replay_derives_retirement_from_two_raw_process_tables(self):
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory) / "oracle"
            capture = cwd.with_name("oracle-capture")
            cwd.mkdir()
            capture.mkdir()
            for name in ("stdin.bin", "stdout.log", "stderr.log"):
                (capture / name).touch()
            argv = ["/bin/ps", "-Aww", "-o", "pid=", "-o", "pgid=", "-o", "state="]
            group = {"runner_pid": 11}
            for phase in ("before", "after"):
                stdout = capture / f"group-{phase}.stdout.log"
                stdout.write_bytes(b" 11 10 S\n 22 22 Zs\n")
                stderr = capture / f"group-{phase}.stderr.log"
                stderr.touch()
                group[phase] = {"exit_code": 0, "argv": argv, "logs": {"stdout": identity(stdout),
                                                                     "stderr": identity(stderr)}}
            cleanup = {"scope": "owned POSIX process group", "complete": True,
                       "retained_processes_before_cleanup": 0, "live_group_members_after": 0,
                       "group_sigkill_sent": False, "group_signal_errno": None,
                       "escaped_sessions_claimed": False, "descendants_reaped_by_runner": False,
                       "darwin_group": group}
            command = {"cwd": str(cwd), "stdin": identity(capture / "stdin.bin"), "pid": 22,
                       "supervisor_cleanup": cleanup, "stdout_log": str(capture / "stdout.log"),
                       "stderr_log": str(capture / "stderr.log"),
                       "stdio": dict(stdin="empty regular file", stdout="pipe", stderr="pipe")}
            check_invocation(Originals([]), command, {}, "darwin-x64", cwd)
            stdout.write_bytes(b" 11 10 S\n 22 22 Zs\n 389 22 R\n")
            group["after"]["logs"]["stdout"] = identity(stdout)
            with self.assertRaisesRegex(ValueError, "raw observation did not establish retirement"):
                check_invocation(Originals([]), command, {}, "darwin-x64", cwd)

    def test_replay_binds_stdin_bytes_stdio_cwd_and_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cwd = root / "oracle"
            capture = root / "oracle-capture"
            cwd.mkdir()
            capture.mkdir()
            for name in ("stdout.log", "stderr.log"):
                (capture / name).touch()
            stdin = capture / "stdin.bin"
            stdin.write_bytes(b"\x00\xff")
            cleanup = {"scope": "owned POSIX process group", "complete": True,
                       "retained_processes_before_cleanup": 0, "live_group_members_after": 0,
                       "group_sigkill_sent": True, "escaped_sessions_claimed": False,
                       "descendants_reaped_by_runner": False}
            command = {"cwd": str(cwd), "stdin": identity(stdin), "supervisor_cleanup": cleanup,
                       "stdout_log": str(capture / "stdout.log"), "stderr_log": str(capture / "stderr.log")}
            commands = {
                "fed-pipe": ("prefilled pipe", "pipe", "pipe"),
                "slow-pipes": ("regular file", "slow pipe", "pipe"),
                "broken-output-pipe": ("regular file", "pipe with reader closed before start", "regular file"),
            }
            for profile, stdio in commands.items():
                with self.subTest(profile=profile):
                    case = {"stdin_bytes": [0, 255], "stdio": profile}
                    command["stdio"] = dict(zip(("stdin", "stdout", "stderr"), stdio))
                    check_invocation(Originals([]), command, case, "linux-x64", cwd)
                    with self.assertRaisesRegex(ValueError, "Darwin process-group"):
                        check_invocation(Originals([]), command, case, "darwin-arm64", cwd)
                    elsewhere = root / "stdout.log"
                    elsewhere.touch()
                    with self.assertRaisesRegex(ValueError, "stdout capture identity"):
                        check_invocation(Originals([f"{capture / 'stdout.log'}={elsewhere}"]),
                                         command, case, "linux-x64", cwd)
                    reused = root / "stdin.bin"
                    reused.write_bytes(stdin.read_bytes())
                    for changes, reason in [
                        ({"stdin": identity(reused)}, "stdin capture identity"),
                        ({"cwd": str(root)}, "working directory"),
                        ({"stdio": {**command["stdio"], "stdout": "tty"}}, "stdio profile"),
                        ({"supervisor_cleanup": {**cleanup, "complete": False}}, "cleanup"),
                    ]:
                        with self.assertRaisesRegex(ValueError, reason):
                            check_invocation(Originals([]), {**command, **changes}, case, "linux-x64", cwd)
                    with self.assertRaisesRegex(ValueError, "stdin bytes"):
                        check_invocation(Originals([]), command, {**case, "stdin_bytes": [0, 254]}, "linux-x64", cwd)

    def test_capture_and_fixture_files_do_not_share_physical_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def side(area, name):
                cwd = area / name
                cwd.mkdir()
                for member in ('stdin.bin', 'stdout.log', 'stderr.log', 'fixture.mjs', 'post-link.cjs'):
                    (cwd / member).write_bytes(b'same bytes')
                sidecar = identity(cwd / 'post-link.cjs')
                return {'command': {'cwd': str(cwd), 'stdin': identity(cwd / 'stdin.bin'),
                                    'logs': {stream: identity(cwd / (stream + '.log')) for stream in ('stdout', 'stderr')}},
                        'fixture': identity(cwd / 'fixture.mjs'), 'files': {'post-link.cjs': sidecar},
                        'inputs': {'post-link.cjs': {'after': sidecar}}}

            for label, owner, alias in (('streams', 'oracle/stdout.log', 'oracle/stderr.log'),
                                        ('fixtures', 'oracle/fixture.mjs', 'product/fixture.mjs')):
                with self.subTest(label=label):
                    area = root / label
                    area.mkdir()
                    oracle, product = side(area, 'oracle'), side(area, 'product')
                    verify_distinct_case_files(Originals([]), oracle, product)
                    (area / alias).unlink()
                    try:
                        os.link(area / owner, area / alias)
                    except OSError as error:
                        self.skipTest(f'Temporary volume does not support hardlinks: {error}')
                    with self.assertRaisesRegex(ValueError, 'same physical case file'):
                        verify_distinct_case_files(Originals([]), oracle, product)

    def test_each_case_requires_its_own_capture_even_if_a_later_capture_failed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first, second = root / 'pass-capture', root / 'fail-capture'
            for path in (first, second):
                path.mkdir()
                (path / 'stderr.log').touch()
            commands = [{'stderr_log': str(first / 'stderr.log')},
                        {'logs': {'stderr': identity(second / 'stderr.log')}}]
            verify_suite_capture_uniqueness(Originals([]), commands)
            (second / 'stderr.log').unlink()
            try:
                os.link(first / 'stderr.log', second / 'stderr.log')
            except OSError as error:
                self.skipTest(f'Temporary volume does not support hardlinks: {error}')
            with self.assertRaisesRegex(ValueError, 'same physical case file'):
                verify_suite_capture_uniqueness(Originals([]), commands)

    def test_case_folded_path_equality_does_not_bind_a_different_leaf(self):
        class WindowsStylePath(type(Path())):
            def __eq__(self, other):
                return str(self).casefold() == str(other).casefold()

        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory)
            expected = cwd / 'fixture.mjs'
            sibling = cwd / 'FIXTURE.mjs'
            expected.write_bytes(b'fixture')
            sibling.write_bytes(b'fixture')
            if expected.samefile(sibling):
                self.skipTest('Temporary volume folds case in file names')
            original = identity(expected)
            originals = Originals([f'{expected}={sibling}'])
            with patch.object(originals, 'file', return_value=WindowsStylePath(sibling)):
                with self.assertRaisesRegex(ValueError, 'actual case directory'):
                    verify_case_fixture(originals, original, cwd, expected.name)

    def test_case_files_must_belong_to_the_actual_side_and_declared_name(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            product, oracle = root / "product", root / "oracle"
            for side in (product, oracle):
                side.mkdir()
                (side / "observation.json").write_bytes(b"same output")
            local = identity(product / "observation.json")
            replay = {"inputs": {}, "files": {"observation.json": local}}
            verify_case_files(Originals([]), replay, root, product)
            replay["files"]["observation.json"] = identity(oracle / "observation.json")
            with self.assertRaisesRegex(ValueError, "declared path"):
                verify_case_files(Originals([]), replay, root, product)
            replay["files"]["observation.json"] = {"exists": False}
            with self.assertRaisesRegex(ValueError, "declared absent"):
                verify_case_files(Originals([]), replay, root, product)

    def test_oracle_probe_rejects_a_substitute_expression_or_empty_inventory(self):
        lock = {"flags": ["--fixed-profile"]}
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory)
            oracle = {"executable": {"path": "node"}, "profile_inputs": [],
                      "probe": {"argv": ["node", "--fixed-profile", "-p", "a substitute"]}}
            with self.assertRaisesRegex(ValueError, "profile argv"):
                verify_profile_probe(Originals([]), oracle, lock, "linux-x64", cwd)
            oracle["probe"]["argv"][-1] = (
                "JSON.stringify({version:process.version,moduleSync:process.features.require_module,"
                "condition:require('qaplet-oracle-profile').default,platform:process.platform,arch:process.arch})")
            with self.assertRaisesRegex(ValueError, "profile input inventory"):
                verify_profile_probe(Originals([]), oracle, lock, "linux-x64", cwd)

    def test_oracle_probe_rejects_rewritten_runtime_evidence(self):
        lock = json.loads((ROOT / "toolchains/node-oracle.lock.json").read_bytes())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cwd, capture = root / "oracle-profile", root / "oracle-profile-capture"
            package = cwd / "node_modules/qaplet-oracle-profile"
            package.mkdir(parents=True)
            capture.mkdir()
            files = {"addons.cjs": "module.exports = 'node-addons';\n",
                     "fallback.cjs": "module.exports = 'fallback';\n",
                     "sync.mjs": "export default 'module-sync';\n",
                     "package.json": json.dumps({"name": "qaplet-oracle-profile", "exports": {
                         "node-addons": "./addons.cjs", "module-sync": "./sync.mjs", "default": "./fallback.cjs"}})}
            for name, text in files.items():
                (package / name).write_bytes(text.encode())
            stdin, stdout, stderr = (capture / name for name in ("stdin.bin", "stdout.log", "stderr.log"))
            stdin.touch()
            expression = ("JSON.stringify({version:process.version,moduleSync:process.features.require_module,"
                          "condition:require('qaplet-oracle-profile').default,platform:process.platform,arch:process.arch})")
            command = {"argv": ["node", *lock["flags"], "-p", expression], "cwd": str(cwd),
                       "stdin": identity(stdin), "stdout_log": str(stdout), "stderr_log": str(stderr),
                       "timed_out": False, "supervisor_reason": None, "capture": {"truncated": False},
                       "parent_fstat_regular": [True, True, True],
                       "stdio": {"stdin": "empty regular file", "stdout": "regular file", "stderr": "regular file"},
                       "supervisor_cleanup": {"scope": "owned POSIX process group", "complete": True,
                                              "retained_processes_before_cleanup": 0, "live_group_members_after": 0,
                                              "group_sigkill_sent": True, "escaped_sessions_claimed": False,
                                              "descendants_reaped_by_runner": False}}
            expected = {"version": "v24.21.0", "moduleSync": True, "condition": "module-sync",
                        "platform": "linux", "arch": "x64"}
            inputs = [identity(package / name) for name in files]
            controls = [
                ("valid", 0, b"", expected, expected),
                ("nonzero", 1, b"", expected, expected),
                ("boolean exit", False, b"", expected, expected),
                ("float exit", 0.0, b"", expected, expected),
                ("stderr", 0, b"warning", expected, expected),
                ("receipt differs", 0, b"", expected, dict(expected, condition="fallback")),
                ("stdout differs", 0, b"", dict(expected, arch="arm64"), expected),
                ("matching wrong version", 0, b"", dict(expected, version="v0.0.0"), dict(expected, version="v0.0.0")),
                ("matching wrong type", 0, b"", dict(expected, moduleSync=1), dict(expected, moduleSync=1)),
            ]
            for name, exit_code, stderr_bytes, raw, recorded in controls:
                with self.subTest(name=name):
                    stdout.write_bytes(json.dumps(raw).encode())
                    stderr.write_bytes(stderr_bytes)
                    probe = dict(command, exit_code=exit_code, logs={"stdout": identity(stdout), "stderr": identity(stderr)})
                    oracle = {"executable": {"path": "node"}, "profile_inputs": inputs, "runtime": recorded, "probe": probe}
                    if name == "valid":
                        verify_profile_probe(Originals([]), oracle, lock, "linux-x64", cwd)
                    else:
                        with self.assertRaisesRegex(ValueError, "runtime profile replay failed"):
                            verify_profile_probe(Originals([]), oracle, lock, "linux-x64", cwd)

            stdout.write_bytes(b'{"version":"v0.0.0",' + json.dumps(expected).encode()[1:])
            stderr.write_bytes(b"")
            probe = dict(command, exit_code=0, logs={"stdout": identity(stdout), "stderr": identity(stderr)})
            oracle = {"executable": {"path": "node"}, "profile_inputs": inputs, "runtime": expected, "probe": probe}
            with self.assertRaisesRegex(ValueError, "Duplicate JSON key: version"):
                verify_profile_probe(Originals([]), oracle, lock, "linux-x64", cwd)

    def test_case_fixture_must_resolve_to_its_own_side_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cwd = root / "product"
            cwd.mkdir()
            expected = cwd / "fixture.mjs"
            expected.write_bytes(b"tracked fixture")
            outside = root / "fixture.mjs"
            outside.write_bytes(expected.read_bytes())
            original = identity(expected)
            verify_case_fixture(Originals([]), original, cwd, expected.name)
            with self.assertRaisesRegex(ValueError, "actual case directory"):
                verify_case_fixture(Originals([f"{expected}={outside}"]), original, cwd, expected.name)

    def test_probe_rejects_a_leaf_mapped_away_from_the_actual_package(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cwd = root / "oracle-profile"
            package = cwd / "node_modules/qaplet-oracle-profile"
            package.mkdir(parents=True)
            files = {"addons.cjs": b"tampered", "fallback.cjs": b"module.exports = 'fallback';\n",
                     "sync.mjs": b"export default 'module-sync';\n", "package.json": json.dumps({
                         "name": "qaplet-oracle-profile", "exports": {"node-addons": "./addons.cjs",
                                                                      "module-sync": "./sync.mjs", "default": "./fallback.cjs"}}).encode()}
            for name, payload in files.items():
                (package / name).write_bytes(payload)
            pristine = root / "addons.cjs"
            pristine.write_bytes(b"module.exports = 'node-addons';\n")
            inputs = [identity(path) for path in sorted(package.iterdir())]
            inputs[0] = {**identity(pristine), "path": str(package / "addons.cjs")}
            expression = ("JSON.stringify({version:process.version,moduleSync:process.features.require_module,"
                          "condition:require('qaplet-oracle-profile').default,platform:process.platform,arch:process.arch})")
            oracle = {"executable": {"path": "node"}, "profile_inputs": inputs,
                      "probe": {"argv": ["node", "-p", expression]}}
            originals = Originals([f"{package / 'addons.cjs'}={pristine}"])
            with self.assertRaisesRegex(ValueError, "actual probe directory"):
                verify_profile_probe(originals, oracle, {"flags": []}, "linux-x64", cwd)

    def test_linux_arm64_collection_rejects_an_unbound_loader(self):
        from types import SimpleNamespace
        from input_lock import InputLock

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            handoff, cli, loader = root / "handoff.json", root / "qaplet.com", root / "ape-aarch64.elf"
            cli.write_bytes(b"selected CLI")
            loader.write_bytes(b"unbound loader")
            supplier = oracle_supplier_fixture(cli)
            handoff.write_text(json.dumps({"status": "pass", "primary_artifacts": [identity(cli)], "source": "a" * 40, "recipe": "b" * 64,
                                "supplier": identity(supplier), "replay": {}}),
                               encoding="utf-8")
            host = {"os": "Linux", "cpu": "aarch64", "execution_arch": "aarch64", "execution_mode": "native",
                    "kernel": "6.8", "page_size": 4096}
            args = SimpleNamespace(target="linux-arm64", handoff=handoff, cli=cli, loader=loader,
                                   loader_manifest=None, output_dir=root / "out", suite=["bootstrap-suite.json"],
                                   acquisition=None, cache=None, timeout=1, max_output_bytes=1)
            # Exercise the loader comparison even on an unpromoted development lock.
            with patch("m3_native_matrix.node_oracle.measured_host", return_value=host), \
                    patch("m3_native_matrix.InputLock", return_value=InputLock(purpose="probe")):
                with self.assertRaisesRegex(ValueError, "loader differs"):
                    collect_oracle(args)
            self.assertFalse(args.output_dir.exists())

    def test_current_ci_rejects_a_custom_invocation_budget(self):
        for timeout, output_limit in ((3600, 1024 * 1024), (30, 16 * 1024)):
            with self.subTest(timeout=timeout, output_limit=output_limit):
                args = SimpleNamespace(target="linux-x64", current_ci=True, suite=None,
                                       timeout=timeout, max_output_bytes=output_limit)
                with (patch("m3_native_matrix.catalog", side_effect=AssertionError("Unexpected collection")),
                      self.assertRaisesRegex(ValueError, "Current CI uses the fixed Oracle invocation budgets")):
                    collect_oracle(args)

    def test_controlled_oracle_rejects_ci_selection_custom_budgets_and_formal_replay(self):
        from m3_native_matrix import replay_target_oracle

        args = SimpleNamespace(current_ci=True, controlled_probe=True, suite=None, timeout=31,
                               max_output_bytes=1024 * 1024)
        with self.assertRaisesRegex(ValueError, "cannot select formal CI"):
            collect_oracle(args)
        args.current_ci = False
        with self.assertRaisesRegex(ValueError, "fixed Oracle invocation budgets"):
            collect_oracle(args)
        for index in ({"controlled_probe": True}, {"scope": "controlled-runner-probe"}):
            with patch("m3_native_matrix.Originals.read", return_value=index), \
                    self.assertRaisesRegex(ValueError, "cannot enter formal replay"):
                replay_target_oracle(Originals([]), {}, "linux-x64", {}, {}, {}, {}, {})

    def test_controlled_oracle_binds_the_workflow_to_the_local_producer(self):
        from m3_native_matrix import controlled_oracle_supply

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            args = SimpleNamespace(handoff=root / "workflow.json", path_map=[])
            (root / "sdk-build.json").touch()
            other = root / "other.json"
            other.touch()
            write_json(args.handoff, {"commands": [{"argv": ["--report", str(other)]}]})
            with self.assertRaisesRegex(ValueError, "another SDK producer"):
                controlled_oracle_supply(args, {}, {})

    def test_probe_refuses_duplicate_suites_and_labels_setup_failures(self):
        from m3_native_matrix import PROCESS
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cli, workflow = root / "qaplet.com", root / "workflow.json"
            cli.touch()
            workflow.touch()
            args = SimpleNamespace(current_ci=False, controlled_probe=True, timeout=30, max_output_bytes=1024**2,
                                   target="win-x64", suite=[PROCESS, PROCESS], output_dir=root / "out",
                                   cli=cli, handoff=workflow, acquisition=None, loader=None, loader_manifest=None)
            with patch("m3_native_matrix.catalog", return_value={}), \
                    patch("m3_native_matrix.current_ci_suites", return_value=[PROCESS]):
                with self.assertRaisesRegex(ValueError, "Repeated Oracle suite"):
                    collect_oracle(args)
                self.assertFalse(args.output_dir.exists())
                args.suite = [PROCESS]
                with patch("m3_native_matrix.native_host"), \
                        patch("m3_native_matrix.controlled_oracle_supply", return_value={}), \
                        patch("m3_native_matrix.current_process_cases", side_effect=ValueError("setup failed")):
                    self.assertEqual(collect_oracle(args), 1)
                index = json.loads((args.output_dir / "index.json").read_bytes())
                result = json.loads(Path(index["suites"][PROCESS]["path"]).read_bytes())
                self.assertEqual((result["status"], result["scope"], result["error"]),
                                 ("run_failed", "controlled-runner-probe", "setup failed"))

    def test_current_ci_runs_the_current_process_cases_and_applicable_promise_hook(self):
        from m3_native_matrix import ROOT_WAIT

        fixtures = ROOT / "tests/fixtures/node-oracle"
        legacy_suite = fixtures / "process-suite.json"
        legacy_bytes = legacy_suite.read_bytes()
        active_process_ids = [case["id"] for case in json.loads(legacy_bytes)["cases"]
                              if case["id"] != "07-identity"]
        self.assertEqual(len(active_process_ids), 21)
        hook = "29-guest-promise-constructor-and-file-close"
        exit_finish = "node-oracle-exit-finish-suite-resolved"
        strong_exit = "node-oracle-strong-exit-suite-resolved"
        checkpoints = ROOT / "tests/fixtures/node-checkpoints/oracle-suite.json"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            handoff, cli = root / "handoff.json", root / "qaplet.com"
            cli.write_bytes(b"selected CLI")
            supplier = oracle_supplier_fixture(cli)
            write_json(handoff, {"status": "pass", "primary_artifacts": [identity(cli)], "source": "a" * 40, "recipe": "b" * 64,
                                "supplier": identity(supplier)})
            windows_child = root / "sdk/process-child.exe"
            windows_child.parent.mkdir()
            windows_child.touch()
            linux_loader = root / "ape-x86_64.elf"
            linux_loader.touch()
            for target, system, loader in (("win-x64", "Windows", None),
                                            ("linux-x64", "Linux", linux_loader)):
                seen = {}
                def observe(args, report):
                    case_ids = [case["id"] for case in json.loads(args.suite.read_bytes())["cases"]]
                    seen[args.suite.stem] = (case_ids, args.product_command[-1], args.timeout)
                    if args.suite == ROOT / TIMERS:
                        self.assertEqual(args.timeout, 10)
                    if args.suite == ROOT / ROOT_WAIT:
                        self.assertEqual(args.timeout, 60)
                    report.update(cases=[], oracle={"executable": {"path": "test-node"}}, flags=[])
                    if args.suite == checkpoints:
                        self.assertEqual(os.environ["QAPLET_CHECKPOINT_FORBIDDEN"], "checkpoint-forbidden")
                        self.assertEqual(os.environ["NODE_OPTIONS"], "qaplet-checkpoint-sentinel-NODE_OPTIONS")
                        self.assertIn("16-validation-mjs", case_ids)
                    if args.suite.stem in (exit_finish, strong_exit) or args.suite == checkpoints:
                        report["cases"] = [{"id": case_id, "status": "match", "oracle": {}, "product": {}}
                                           for case_id in case_ids]
                    report["status"] = "mismatch" if ("07-identity" in case_ids or
                                                      (target == "win-x64" and hook in case_ids)) else "pass"

                host = {"os": system, "cpu": "x86_64", "execution_arch": "x86_64", "execution_mode": "native",
                        "kernel": "test", "page_size": 4096}
                args = SimpleNamespace(target=target, handoff=handoff, cli=cli, loader=loader, loader_manifest=None,
                                       output_dir=root / target, suite=None, current_ci=True,
                                       acquisition=None, cache=None, timeout=30, max_output_bytes=1024 * 1024)
                with self.subTest(target=target), \
                        patch("m3_native_matrix.node_oracle.measured_host", return_value=host), \
                        patch("m3_native_matrix.validate_loader"), \
                        patch("m3_native_matrix.verify_child", return_value=windows_child), \
                        patch("m3_native_matrix.m3_checkpoint_cli.comparison", return_value={"status": "match"}), \
                        patch("m3_native_matrix.m3_directory_os.collect") as collect_directory_os, \
                        patch("m3_native_matrix.m3_path_url_cli.collect_windows") as collect_windows_path_url, \
                        patch("m3_native_matrix.m3_sync_files.collect_windows") as collect_windows_files, \
                        patch("m3_native_matrix.m3_module_format_cli.collect") as collect_formats, \
                        patch("m3_native_matrix.m3_package_cli.collect") as collect_packages, \
                        patch("m3_native_matrix.m3_inherit_pipe.collect",
                              return_value={"command": {"exit_code": 0, "supervisor_reason": None}}) as collect_pipe, \
                        patch("m3_native_matrix.m3_exit_finish.comparison", return_value={"status": "match"}):
                    with patch("m3_native_matrix.node_oracle.differential", side_effect=observe), \
                            patch("m3_native_matrix.child_path", return_value=windows_child):
                        self.assertEqual(collect_oracle(args), 0)
                self.assertEqual(collect_windows_path_url.call_count, int(target == "win-x64"))
                self.assertEqual(collect_windows_files.call_count, int(target == "win-x64"))
                collect_formats.assert_called_once()
                self.assertEqual(collect_formats.call_args.args[4:], (target, 30, 1024 * 1024))
                collect_packages.assert_called_once()
                self.assertEqual(collect_pipe.call_count, int(target == "linux-x64"))
                collect_directory_os.assert_called_once()
                self.assertEqual(collect_directory_os.call_args.args[4], target)

                recorded_process, = (value for value in seen.values() if "07-argv" in value[0])
                self.assertEqual(recorded_process, (active_process_ids, "--", 30))
                self.assertEqual(seen["current-process-suite"][0], ["07-identity-current"])
                self.assertIn("20-hooks", seen[exit_finish][0])
                self.assertIn("20-unsettled-custom", seen[exit_finish][0])
                self.assertIn("19-strong-sync", seen[strong_exit][0])
                hooks = [value for value in seen.values() if hook in value[0]]
                self.assertEqual(len(hooks), int(target == "linux-x64"))
                index = json.loads((args.output_dir / "index.json").read_bytes())
                self.assertEqual(index["scope"], "current-ci")

        self.assertEqual(legacy_suite.read_bytes(), legacy_bytes)

    def test_current_ci_replays_only_a_known_frozen_historical_inventory(self):
        from m3_native_matrix import ROUND_20_CI_SOURCE

        for source, has_exit_finish in (("ecadcc72496c5a5aacc1b0b60ff8d82c0bf2c616", False),
                                        (ROUND_20_CI_SOURCE, True)):
            with self.subTest(source=source):
                self.check_frozen_historical_inventory(source, has_exit_finish)

    def check_frozen_historical_inventory(self, source, has_exit_finish):
        from m3_native_matrix import (CI_SUPPLY, DIRECTORY_METADATA, DIRECTORY_MUTATIONS, catalog,
                                      current_ci_suites, replay_target_oracle)
        from m3_exit_finish import STRONG_SUITE, SUITE
        from m3_stream_oracle import SUITE as STREAM_SUITE
        from m3_sync_files import SUITE as SYNC_FILES_SUITE
        from sdk import digest

        target = "linux-x64"
        inventory = catalog()
        selected = set(current_ci_suites(target, inventory))
        historic = selected - {STREAM_SUITE, STRONG_SUITE, SYNC_FILES_SUITE}
        if not has_exit_finish:
            historic.remove(SUITE)
        pending = "19-strong-exit" if has_exit_finish else "20-hooks"
        recipe_content = {"version": 1, "files": []}
        recipe_hash = digest(recipe_content)
        archive = {"sha256": "archive", "size_bytes": 10}
        host = {"os": "Linux", "cpu": "x86_64", "execution_arch": "x86_64", "execution_mode": "native",
                "kernel": "test", "page_size": 4096}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            supplier_path, handoff_path, index_path, cli = (root / name for name in
                                                             ("build.json", "lineage.json", "index.json", "qaplet.com"))
            cli.write_bytes(b"supplied CLI")
            supplier = {"status": "pass", "scope": "build", "report_kind": "qaplet-sdk", "host": host,
                        "sdk_recipe": {**recipe_content, "git_commit": source, "sha256": recipe_hash,
                                       "working_tree_dirty": False},
                        "sdk": {"sha256": "sdk", "recipe_id": recipe_hash}, "package": archive}
            write_json(supplier_path, supplier)
            handoff = {"schema": CI_SUPPLY, "status": "pass", "source": source, "recipe": recipe_hash,
                       "sdk": "sdk", "archive": archive, "supplier": identity(supplier_path),
                       "primary_artifacts": [identity(cli)]}
            write_json(handoff_path, handoff)
            acquisition = {"sha256": "acquisition", "size_bytes": 1}

            def replay(suites, include_new_case=True):
                supply_ref = identity(handoff_path)
                write_json(index_path, {"target": target, "scope": "current-ci", "host": host,
                                        "handoff": supply_ref, "cli": identity(cli), "loader": None,
                                        "acquisition": acquisition, "suites": dict.fromkeys(suites, {})})
                row = {"cases": {"pass": [], "nonpassing": {}, "not_run": [pending] if include_new_case else []}}
                replay_target_oracle(Originals([]), identity(index_path), target, supply_ref,
                                     handoff, inventory, row, acquisition)
                return row

            with (
                patch("m3_native_matrix.validate_loader"),
                patch("m3_native_matrix.oracle_suite", side_effect=lambda *args, **kwargs: {}) as verify_suite,
                patch("m3_native_matrix.HISTORICAL_CURRENT_CI_RECIPES", {source: recipe_hash}, create=True),
            ):
                result = replay(historic)
                self.assertEqual(result["oracle"]["scope"], "historical-current-ci")
                self.assertEqual(set(result["oracle"]["replayed_suites"]), historic)
                self.assertEqual(result["cases"]["not_run"], [pending])
                self.assertEqual(verify_suite.call_count, len(historic))
                for changed in (historic - {DIRECTORY_MUTATIONS}, selected):
                    with self.assertRaisesRegex(ValueError, "current CI Oracle suites"):
                        replay(changed)

                supplier["sdk_recipe"]["files"] = [{"path": "changed"}]
                write_json(supplier_path, supplier)
                handoff["supplier"] = identity(supplier_path)
                with self.assertRaisesRegex(ValueError, "historical current CI Oracle supplier"):
                    replay(historic)

                handoff["source"] = "a" * 40
                with self.assertRaisesRegex(ValueError, "current CI Oracle suites"):
                    replay(historic)
                with self.assertRaisesRegex(ValueError, "current CI Oracle suites"):
                    replay(selected - {STREAM_SUITE}, include_new_case=False)
                current = replay(selected, include_new_case=False)["oracle"]
                self.assertEqual(current["scope"], "current-ci")
                self.assertEqual(current["replayed_suites"][DIRECTORY_METADATA]["28-link-metadata-sync"], "not_run")

    def test_original_checkpoint_suite_requires_a_validated_historical_inventory(self):
        from m3_native_matrix import (CI_SUPPLY, CHECKPOINTS_ORACLE, PRE_STRONG_EXIT_CI_SUITES, ROUND_20_CI_SOURCE,
                                      catalog, current_ci_suites, replay_target_oracle)
        import node_oracle
        from sdk import digest

        target = "win-x64"
        host = {"os": "Windows", "cpu": "x86_64", "execution_arch": "x86_64", "execution_mode": "native",
                "kernel": "test", "page_size": 4096}
        inventory = catalog()
        archive = {"sha256": "archive", "size_bytes": 10}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original_suite, supplier, handoff_path, index, report, cli = (
                root / name for name in ("original-suite.json", "build.json", "lineage.json", "index.json",
                                          "checkpoint-receipt.json", "qaplet.com"))
            write_json(original_suite, {"cases": []})
            cli.write_bytes(b"supplied CLI")
            original = identity(original_suite)
            supervisor = identity(ROOT / "scripts/node_oracle.py")
            recipe = {"version": 1, "files": [{**original, "path": CHECKPOINTS_ORACLE},
                                               {**supervisor, "path": "scripts/node_oracle.py"}]}
            recipe_id = digest(recipe)
            lock = node_oracle.load(node_oracle.LOCK)
            acquisition = {"sha256": "acquisition", "size_bytes": 1}

            def replay(source, scope, suites):
                write_json(supplier, {"status": "pass", "scope": "build", "report_kind": "qaplet-sdk",
                                      "host": {"os": "Linux"}, "package": archive,
                                      "sdk_recipe": {**recipe, "git_commit": source, "sha256": recipe_id,
                                                     "working_tree_dirty": False},
                                      "sdk": {"sha256": "sdk", "recipe_id": recipe_id}})
                handoff = {"schema": CI_SUPPLY, "status": "pass", "source": source, "recipe": recipe_id,
                           "sdk": "sdk", "archive": archive, "supplier": identity(supplier),
                           "primary_artifacts": [identity(cli)]}
                write_json(handoff_path, handoff)
                handoff_ref = identity(handoff_path)
                write_json(report, {"schema": "qaplet.node-oracle.v1", "action": "run",
                                    "scope": "public-cli-differential", "target": target, "host": host,
                                    "product_inputs": handoff_ref, "lock": identity(node_oracle.LOCK),
                                    "flags": lock["flags"], "profile": lock["profile"],
                                    "acquisition": {"report": acquisition}, "suite": original,
                                    "supervisor_inputs": [supervisor, identity(ROOT / "scripts/oracle_windows_process.py"),
                                                          identity(ROOT / "scripts/svc_job_windows.py")]})
                write_json(index, {"target": target, "scope": scope, "host": host, "handoff": handoff_ref,
                                   "cli": identity(cli), "loader": None, "acquisition": acquisition,
                                   "suites": {**dict.fromkeys(suites, {}), CHECKPOINTS_ORACLE: identity(report)}})
                row = {"cases": {"pass": [], "nonpassing": {}, "not_run": []}}
                replay_target_oracle(Originals([]), identity(index), target, handoff_ref,
                                     handoff, inventory, row, acquisition)
                return row["oracle"]["errors"][CHECKPOINTS_ORACLE]

            reached = "Historical checkpoint suite reached signed acquisition"
            with (
                patch("m3_native_matrix.m3_checkpoint_cli.ORIGINAL_SUITE", original),
                patch("m3_native_matrix.HISTORICAL_CURRENT_CI_RECIPES", {ROUND_20_CI_SOURCE: recipe_id}),
                patch("m3_native_matrix.verify_signed_acquisition", side_effect=ValueError(reached)),
            ):
                historic = current_ci_suites(target, inventory, PRE_STRONG_EXIT_CI_SUITES)
                self.assertEqual(replay(ROUND_20_CI_SOURCE, "current-ci", historic), reached)
                current = current_ci_suites(target, inventory)
                rejected = "Checkpoint suite differs from the supplied SDK recipe"
                self.assertEqual(replay("f" * 40, "current-ci", current), rejected)
                self.assertEqual(replay(ROUND_20_CI_SOURCE, None, [CHECKPOINTS_ORACLE]), rejected)

    def test_format_fault_applicability_follows_the_required_native_backend(self):
        from m3_native_matrix import TARGETS, catalog

        cases = catalog()["cases"]
        self.assertEqual(set(cases["12-c-close-canonical"]["applicable"]), {"win-x64"})
        self.assertEqual(set(cases["12-c-close-source"]["applicable"]), set(TARGETS))
        self.assertEqual(set(cases["12-c-warning-drain"]["applicable"]), set(TARGETS))
        for mode in ("deadline", "error", "stop"):
            self.assertEqual(set(cases[f"12-c-warning-drain-{mode}"]["applicable"]), set(TARGETS) - {"win-x64"})

    def test_current_ci_process_replay_rejects_changed_selected_cases(self):
        legacy = json.loads((ROOT / "tests/fixtures/node-oracle/process-suite.json").read_bytes())["cases"]
        checkout = PurePosixPath("/producer/qaplet")
        fixtures = checkout / "tests/fixtures/node-oracle"
        current = [{**case, "fixture": str(fixtures / case["fixture"])} for case in legacy if case["id"] != "07-identity"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = root / "node-oracle-process-suite.json"
            report.touch()
            suite = root / "node-oracle-process-suite-current-ci.json"
            recorded_dir = checkout / "out"
            report_ref = {**identity(report), "path": str(recorded_dir / report.name)}
            receipt = {"supervisor_inputs": [{"path": str(checkout / "scripts/node_oracle.py")}]}
            for name, cases, pass_expected in (
                ("original", current, True), ("missing", current[1:], False), ("empty", [], False),
                ("wrong-fixture", [{**current[0], "fixture": "/changed"}] + current[1:], False),
                ("historical", [{**legacy[0], "fixture": str(fixtures / legacy[0]["fixture"])}] + current, False),
            ):
                write_json(suite, {"cases": cases})
                receipt["suite"] = {**identity(suite), "path": str(recorded_dir / suite.name)}
                originals = Originals([f"{recorded_dir}={root}"])
                with self.subTest(name=name):
                    if pass_expected:
                        actual = replay_current_process_suite(originals, report_ref, receipt, "linux-x64")
                        self.assertEqual(len(actual), 21)
                    else:
                        with self.assertRaisesRegex(ValueError, "differs from the checked-in cases"):
                            replay_current_process_suite(originals, report_ref, receipt, "linux-x64")

    def test_collection_returns_failure_for_a_nonpassing_selected_suite(self):
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            handoff, cli = root / "handoff.json", root / "qaplet.com"
            cli.write_bytes(b"selected CLI")
            supplier = oracle_supplier_fixture(cli)
            handoff.write_text(json.dumps({"status": "pass", "primary_artifacts": [identity(cli)], "source": "a" * 40, "recipe": "b" * 64,
                                "supplier": identity(supplier), "replay": {}}),
                               encoding="utf-8")
            host = {"os": "Windows", "cpu": "x86_64", "execution_arch": "x86_64", "execution_mode": "native",
                    "kernel": "10", "page_size": 4096}
            def observe(args, report):
                report["status"] = args.suite.stem.removesuffix("-suite")

            for status in ("run_failed", "mismatch", "not_run", "pass"):
                args = SimpleNamespace(target="win-x64", handoff=handoff, cli=cli, loader=None,
                                       loader_manifest=None,
                                       output_dir=root / status, suite=[status + "-suite.json"],
                                       acquisition=None, cache=None, timeout=1, max_output_bytes=1)
                with patch("m3_native_matrix.node_oracle.measured_host", return_value=host), \
                        patch("m3_native_matrix.node_oracle.differential", side_effect=observe):
                    self.assertEqual(collect_oracle(args), int(status != "pass"))
                self.assertTrue((args.output_dir / "index.json").is_file())

            cli.write_bytes(b"changed after supplier audit")
            write_json(handoff, {"status": "pass", "source": "a" * 40, "recipe": "b" * 64,
                                "supplier": identity(supplier), "primary_artifacts": [identity(cli)]})
            args.output_dir = root / "wrong-cli"
            with patch("m3_native_matrix.node_oracle.measured_host", return_value=host), \
                    patch("m3_native_matrix.node_oracle.differential") as execute, \
                    self.assertRaisesRegex(ValueError, "audited SDK executable"):
                collect_oracle(args)
            execute.assert_not_called()
            self.assertFalse(args.output_dir.exists())
            supplier.write_text(json.dumps({"input_lock": {}, "controlled_probe": True}), encoding="utf-8")
            write_json(handoff, {"status": "pass", "source": "a" * 40, "recipe": "b" * 64,
                                "supplier": identity(supplier), "primary_artifacts": [identity(cli)]})
            args.output_dir = root / "wrong-scope"
            with patch("m3_native_matrix.node_oracle.measured_host", return_value=host), \
                    patch("m3_native_matrix.node_oracle.differential") as execute, \
                    self.assertRaisesRegex(ValueError, "Controlled probe evidence"):
                collect_oracle(args)
            execute.assert_not_called()
            self.assertFalse(args.output_dir.exists())


class ModuleFormatRouteContract(unittest.TestCase):
    @unittest.skipUnless(sys.platform in ("linux", "win32"), "requires Linux or Windows regular-file supervision")
    def test_module_format_replay_requires_independent_frozen_sources(self):
        import m3_module_format_cli as module_format
        import node_oracle

        target = "win-x64" if sys.platform == "win32" else "linux-x64"
        driver = "scripts/m3_module_format_cli.py"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            checkout, frozen_checkout, raw = (root / name for name in ("checkout", "frozen", "raw"))
            raw.mkdir()
            frozen = {}

            def freeze(relative):
                original = ROOT / relative
                destination = checkout / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(original.read_bytes())
                frozen[relative] = identity(original)
                return destination

            receipt = {"supervisor_inputs": [{"path": str(checkout / "scripts/node_oracle.py")}]}
            extra = receipt["module_format_cli"] = {"driver": identity(freeze(driver)), "cases": []}
            freeze(module_format.ORIGINAL_RUNNER)
            launcher = [sys.executable, "-c", "pass"]

            def observe(fixture, case, directory):
                directory.mkdir()
                return {role: node_oracle.observe([*launcher, "{fixture}"], fixture, {**case, **module_format.STDIO},
                                                  directory / role, 10, module_format.node_environment(),
                                                  module_format.LIMIT)
                        for role in ("oracle", "product")}

            for name in module_format.applicable(target):
                case = module_format.CASES[name]
                relative = PurePosixPath(module_format.FIXTURES) / case["fixture"]
                fixture = freeze(relative.as_posix())
                for companion in case.get("inputs", []):
                    freeze((relative.parent / companion).as_posix())
                row = {"id": name, "fixture": identity(fixture), "oracle": {"command": {}}, "product": {"command": {}}}
                extra["cases"].append(row)
                if name == module_format.OBSERVER:
                    observer = row
                    row.update(observe(fixture, case, raw / name), comparison={"status": "match"})
                    ordinary = observe(fixture, case, root / "ordinary")
                    receipt["cases"] = [ordinary]
            checkout.rename(frozen_checkout)

            def replay(*maps):
                commands = [side["command"] for side in ordinary.values()]
                originals = Originals([f"{checkout}={frozen_checkout}", *maps])
                outcomes = module_format.replay(originals, receipt, frozen, raw, target, launcher, launcher, commands)
                return outcomes[module_format.OBSERVER]

            self.assertEqual(replay()["status"], "pass")
            entry = Path(observer["fixture"]["path"])
            companion = ordinary["product"]["inputs"]["body-boundary.cjs"]
            for original, copy in (
                (entry, Path(observer["oracle"]["fixture"]["path"])),
                (Path(companion["source"]["path"]), Path(companion["after"]["path"])),
            ):
                local = frozen_checkout / original.relative_to(checkout)
                content = local.read_bytes()
                local.unlink()
                try:
                    with self.subTest(source=original.name, variant="missing"):
                        with self.assertRaises(OSError):
                            replay()
                    with self.subTest(source=original.name, variant="exact map to execution copy"):
                        with self.assertRaises((OSError, ValueError)):
                            replay(f"{original}={copy}")
                    local.hardlink_to(copy)
                    with self.subTest(source=original.name, variant="hardlink to execution copy"):
                        with self.assertRaisesRegex(ValueError, "aliases a retained execution copy"):
                            replay()
                finally:
                    local.unlink(missing_ok=True)
                    local.write_bytes(content)
            self.assertEqual(replay()["status"], "pass")

    def test_current_ci_rejects_a_coordinated_rehashed_module_format_schedule(self):
        from m3_native_matrix import MODULE_FORMAT, oracle_suite
        from m3_module_format_cli import BODY, LIMIT
        import node_oracle

        target = "linux-x64"
        host = {"os": "Linux", "cpu": "x86_64", "execution_arch": "x86_64", "execution_mode": "native",
                "kernel": "test", "page_size": 4096}
        suite = ROOT / MODULE_FORMAT
        cases = json.loads(suite.read_bytes())["cases"]
        supervisor = ROOT / "scripts/node_oracle.py"
        sources = {suite, supervisor}
        for case in cases:
            fixture = suite.parent / case["fixture"]
            sources.add(fixture)
            sources.update(fixture.parent / name for name in case.get("inputs", []))
        recipe = [{**identity(path), "path": path.relative_to(ROOT).as_posix()} for path in sources]
        lock = node_oracle.load(node_oracle.LOCK)
        acquisition = {"sha256": "acquisition", "size_bytes": 1}
        archive = {"sha256": "archive", "size_bytes": 1}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            report, producer, supply, cli = (root / name for name in ("run.json", "build.json", "supply.json", "qaplet.com"))
            cli.touch()
            write_json(producer, {"sdk_recipe": {"files": recipe}})
            write_json(supply, {})
            handoff_ref = identity(supply)
            handoff = {"supplier": identity(producer), "source": "test"}
            index = {"host": host, "cli": identity(cli), "loader": None, "scope": "current-ci"}
            receipt = {"schema": "qaplet.node-oracle.v1", "action": "run", "scope": "public-cli-differential",
                       "target": target, "host": host, "product_inputs": handoff_ref, "lock": identity(node_oracle.LOCK),
                       "flags": lock["flags"], "profile": lock["profile"], "acquisition": {"report": acquisition},
                       "supervisor_inputs": [identity(supervisor)], "suite": identity(suite),
                       "oracle": {"archive": archive, "executable": {"path": "node"}, "probe": {}},
                       "product_launcher": index["cli"], "product_command": [str(cli), "run", "--compat=node", "{fixture}"]}

            def side(timeout, budget, running=0, exited=1):
                return {"command": {"timeout_seconds": timeout, "max_output_bytes": budget,
                                    "leader_observation": {"running_at_seconds": running, "exited_by_seconds": exited}}}

            def replay(timeout, running, exited):
                receipt["cases"] = [{"id": row["id"], "oracle": side(timeout, 1024 * 1024),
                                     "product": side(timeout, 1024 * 1024)} for row in cases]
                receipt["module_format_cli"] = {"cases": [{"id": BODY, "oracle": side(timeout, LIMIT),
                                                           "product": side(timeout, LIMIT, running, exited)}]}
                write_json(report, receipt)
                return oracle_suite(Originals([]), identity(report), MODULE_FORMAT, target,
                                    handoff_ref, handoff, index, acquisition)

            with (
                patch("m3_native_matrix.verify_signed_acquisition", return_value=archive),
                patch.object(Originals, "oracle_executable"),
                patch("m3_native_matrix.verify_suite_capture_uniqueness"),
                patch("m3_native_matrix.verify_profile_probe"),
                patch("m3_native_matrix.replay_oracle_case", return_value={"status": "pass"}),
                patch("m3_native_matrix.m3_module_format_cli.replay", return_value={BODY: {"status": "pass"}}) as supplement,
            ):
                self.assertEqual(replay(30, 0, 1)[BODY]["status"], "pass")
                supplement.reset_mock()
                with self.assertRaisesRegex(ValueError, "Current CI Oracle command budgets differ from the scheduled invocation"):
                    replay(3600, 35, 36)
                supplement.assert_not_called()
                index.pop("scope")
                self.assertEqual(replay(3600, 35, 36)[BODY]["status"], "pass")

    def test_default_warnings_score_structure_and_exit_with_alternate_product_text(self):
        from m3_module_format_cli import COMMONJS_WARNING, TYPELESS_WARNING, comparison
        import node_oracle

        root = PurePosixPath('/recorded/module-format')
        cases = {
            TYPELESS_WARNING: (
                b'[MODULE_TYPELESS_PACKAGE_JSON] Warning: ES module syntax found in a typeless package\n',
                b'[WRONG_CODE] Warning: ES module syntax found\n',
                b'[MODULE_TYPELESS_PACKAGE_JSON] Warning: second warning\n',
            ),
            COMMONJS_WARNING: (
                b'Warning: Module syntax is unavailable in CommonJS\nqaplet: code=7 unexpected export\n',
                b'qaplet: code=7 unexpected export\nWarning: Module syntax is unavailable in CommonJS\n',
                b'Warning: Second diagnostic\n',
            ),
        }
        for case, (product, bad_structure, duplicate) in cases.items():
            typeless = case == TYPELESS_WARNING
            path = root / ('a.js' if typeless else 'bad.cjs')
            location = str(path).encode()
            if typeless:
                oracle = (b'(node:41) [MODULE_TYPELESS_PACKAGE_JSON] Warning: Module type of '
                          + path.as_uri().encode() + b' is not specified.\n'
                          b'Reparsing as ES module because module syntax was detected.\n'
                          b'To eliminate this warning, add "type": "module" to '
                          + str(path.with_name('package.json')).encode() + b'.\n'
                          b'(Use `node --trace-warnings ...` to show the warning)\n')
            else:
                oracle = (b'(node:41) Warning: Failed to load the ES module: ' + location + b'. Use .mjs.\n'
                          b'(Use `node --trace-warnings ...` to show the warning)\n' + location + b':1\n'
                          b'export const value=1;\n^^^^^^\n\nSyntaxError: Unexpected token \'export\'\n'
                          b'    at sample (node:internal/modules/cjs/loader:1:1)\n\nNode.js '
                          + node_oracle.load(node_oracle.LOCK)['version'].encode() + b'\n')
            exit_code = 0 if typeless else 1
            for name, product_raw, oracle_raw, status, expected in (
                ('alternate product prose', product, oracle, exit_code, {'status': 'match'}),
                ('missing or reordered warning', bad_structure, oracle, exit_code,
                 {'status': 'mismatch', 'differences': ['product:stderr']}),
                ('duplicate warning', duplicate + product, oracle, exit_code,
                 {'status': 'mismatch', 'differences': ['product:stderr']}),
                ('wrong exit', product, oracle, 1 - exit_code,
                 {'status': 'mismatch', 'differences': ['product:exit_code']}),
                ('wrong Oracle location', product,
                 oracle.replace(path.as_uri().encode(), b'file:///wrong.js') if typeless
                 else oracle.replace(location + b':1\n', location + b':2\n'), exit_code,
                 {'status': 'mismatch', 'differences': ['oracle:stderr']}),
            ):
                with self.subTest(case=case, name=name):
                    row = {'oracle': {'status': 'executed', 'fixture': {'path': str(path)},
                                      'command': {'pid': 41, 'exit_code': exit_code,
                                                  'logs': {'stdout': b'', 'stderr': oracle_raw}}},
                           'product': {'status': 'executed', 'command': {'exit_code': status,
                                                                        'logs': {'stdout': b'', 'stderr': product_raw}}}}
                    outcome = comparison(case, 'linux-x64', row, lambda raw: raw)
                    self.assertEqual({key: outcome[key] for key in expected}, expected)
                    if expected['status'] == 'match':
                        self.assertEqual(outcome['warning']['count'], 1)
                        self.assertEqual(outcome['warning']['code'], 'MODULE_TYPELESS_PACKAGE_JSON' if typeless else None)

    def test_native_module_format_replay_requires_provider_signing_files(self):
        import m3_module_format_os as module_format
        from m3_native_matrix import CI_SUPPLY, replay_public_cases
        from node_oracle import LOCK

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            provider, oracle = root / "provider", root / "oracle"
            provider.mkdir()
            oracle.mkdir()

            def signing_original(name, data):
                source = provider / name
                source.write_bytes(data)
                (oracle / name).write_bytes(data)
                return identity(source)

            lock = signing_original(LOCK.name, LOCK.read_bytes())
            acquisition = {
                "ci": None, "lock": lock, "checksums": signing_original("SHASUMS256.txt", b"checksums"),
                "signature": {
                    "original": signing_original("SHASUMS256.txt.sig", b"signature"),
                    "keyring": signing_original("release-key.gpg", b"keyring"),
                    "command": {"logs": {stream: signing_original(f"signature.{stream}.log", stream.encode())
                                         for stream in ("stdout", "stderr")}},
                },
            }
            selected, staged = provider / "acquisition.json", oracle / "acquisition.json"
            write_json(selected, acquisition)
            staged.write_bytes(selected.read_bytes())
            cli = root / module_format.CLI
            cli.parent.mkdir(parents=True)
            cli.write_bytes(b"product")
            product = root / "qaplet.com"
            product.write_bytes(cli.read_bytes())
            collector = root / Path(module_format.__file__).name
            collector.write_bytes(Path(module_format.__file__).read_bytes())
            handoff = {"schema": CI_SUPPLY, "source": "a" * 40, "recipe": "recipe", "sdk": "sdk",
                       "supplier": {"path": str(root / "sdk/build.json")}, "primary_artifacts": [identity(cli)]}
            supply_file = root / "lineage.json"
            write_json(supply_file, handoff)
            supply = identity(supply_file)
            lane_file = root / "lane.json"
            write_json(lane_file, {**handoff, "schema": "qaplet-m3-ci-lane.v1", "scope": module_format.SCOPE,
                                  "target": "win-x64", "formal_m3": False, "lineage": supply, "ci": None,
                                  "consumer": {"commit": handoff["source"], "working_tree_dirty": False},
                                  "collector": identity(collector), "product": identity(product),
                                  "host": {"os": "Windows", "cpu": "x86_64", "execution_arch": "x86_64",
                                           "execution_mode": "native", "kernel": "test", "page_size": 4096},
                                  "commands": [], "host_logs": {},
                                  "oracle": {"acquisition": identity(staged), "probe": {}},
                                  "loader": {"status": "not_applicable", "route": "Windows PE CreateProcess"},
                                  "evidence_directory": str(root), "workspace": str(root)})
            producer = {
                "ci": None, "sdk_recipe": {"files": [{**identity(ROOT / module_format.ORIGINAL),
                                                      "path": module_format.ORIGINAL}]},
                "artifacts": [{**identity(cli), "name": "qaplet", "audit": {"status": "pass"}}],
                "package": {"members": [{**identity(cli), "file": "qaplet.com"}]},
            }

            def rejection():
                row = {"cases": {"pass": [], "not_run": list(module_format.CASES), "nonpassing": {}}}
                replay_public_cases(Originals([]), {"module_format_os": identity(lane_file)}, "win-x64",
                                    supply, handoff, row, oracle_acquisition=identity(selected))
                self.assertEqual(row["cases"]["not_run"], list(module_format.CASES))
                return row["module_format_os"]["error"]

            with (patch.object(module_format, "checked_sdk", return_value=(producer, None)),
                  patch.object(module_format, "preflight_oracle_profile"),
                  patch("m3_native_matrix.verify_signed_acquisition",
                        side_effect=ValueError("reached signature verification"))):
                self.assertEqual(rejection(), "reached signature verification")
                original = provider / LOCK.name
                original.unlink()
                self.assertIn(LOCK.name, rejection())
                original.hardlink_to(oracle / LOCK.name)
                self.assertIn("same physical case file", rejection())


    def test_catalog_routes_only_source_asserted_module_format_contracts(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "catalog.json"
            subprocess.run([sys.executable, str(RUNNER), "catalog", "--report", str(report)], check=True)
            catalog = json.loads(report.read_bytes())
        suite = "tests/fixtures/node-format/oracle-suite.json"
        cases = catalog["cases"]
        expected = {"12-plain", "12-lexical", "12-runtime-once", "12-type-module", "12-type-commonjs",
                    "12-identity", "12-dynamic", "12-resolution-errors", "12-handled-evaluation",
                    "12-source-utf8", "12-bom-shebang", "12-body-boundary-observer", "12-long-query",
                    "12-metadata-own-fields", "12-source-nul-esm", "12-source-nul-cjs",
                    "12-format-warnings", "12-format-warning-order"}
        defaults = {case_id for case_id, case in cases.items()
                    if case["route"] and case["route"]["suite"] == suite}
        supplemental = {
            "12-body-boundary": ["12-body-boundary", "12-body-boundary-observed"],
            "12-unhandled-evaluation": ["12-unhandled-evaluation"],
            "12-default-format-warnings": ["12-default-format-typeless", "12-default-format-commonjs"],
            "12-captured-url-service": ["12-captured-url-service"],
        }
        self.assertEqual(defaults, expected | supplemental.keys())
        for name, observations in supplemental.items():
            self.assertEqual(cases[name]["route"]["cases"], observations)
        self.assertEqual(set(cases["12-captured-url-service"]["applicable"]), {"linux-x64", "win-x64"})
        inventory = {entry["id"]: entry for entry in json.loads((ROOT / suite).read_bytes())["cases"]}
        for case_id in expected:
            case = cases[case_id]
            self.assertEqual(case["route"]["cases"], [case_id])
            self.assertEqual(case["source"], "tests/fixtures/node-format/" + inventory[case_id]["fixture"])
            self.assertEqual(set(case["applicable"]), {row["target"] for row in catalog["native"]})
        self.assertIsNone(cases["12-c-stop"]["route"])
        for case_id in ("12-os-alias", "12-os-permission"):
            case = cases[case_id]
            self.assertIsNone(case["route"])
            self.assertEqual(case["source"], "scripts/node_format_os_acceptance.py")
            self.assertEqual(case["native_route"], {
                "lane": "module_format_os", "targets": [row["target"] for row in catalog["native"]],
            })


class PathURLRouteContract(unittest.TestCase):
    def test_windows_backend_prerequisites_preserve_the_standalone_differential(self):
        from pathlib import PureWindowsPath
        from m3_native_matrix import PATH_URL
        from m3_path_url_cli import unc_path

        target = 'win-x64'
        host = dict(os='Windows', cpu='x86_64', execution_arch='x86_64', execution_mode='native',
                    kernel='test', page_size=4096)
        case_ids = {case['id'] for case in json.loads((ROOT / PATH_URL).read_bytes())['cases']}

        def differential(args, result):
            self.assertEqual(args.suite, ROOT / PATH_URL)
            result.update(status='pass', host=host, oracle={'executable': {'path': 'node.exe'}}, flags=[],
                          cases=[{'id': case, 'status': 'match'} for case in sorted(case_ids)])

        def on_system_drive(cwd, system):
            return unc_path(PureWindowsPath('C:/src/out'), PureWindowsPath('C:/Windows'))

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            handoff, cli = root / 'handoff.json', root / 'qaplet.com'
            cli.touch()
            supplier = oracle_supplier_fixture(cli)
            write_json(handoff, {'status': 'pass', 'primary_artifacts': [identity(cli)], "source": "a" * 40, "recipe": "b" * 64,
                                "supplier": identity(supplier)})
            for current_ci in (False, True):
                for label, unavailable, reason in (
                    ('system-drive', on_system_drive, 'distinct from the system drive'),
                    ('missing-share', lambda cwd, system: str(root / 'missing-share'), 'no matching localhost UNC share'),
                ):
                    with (
                        self.subTest(current_ci=current_ci, reason=reason),
                        patch('m3_native_matrix.node_oracle.measured_host', return_value=host),
                        patch('m3_native_matrix.validate_loader'),
                        patch('m3_native_matrix.current_ci_suites', return_value=[PATH_URL]),
                        patch('m3_native_matrix.node_oracle.differential', side_effect=differential),
                        patch('m3_path_url_cli.os', SimpleNamespace(name='nt')),
                        patch('m3_path_url_cli.node_environment', return_value={'SystemRoot': str(root)}),
                        patch('m3_path_url_cli.unc_path', side_effect=unavailable),
                    ):
                        output = root / f'{current_ci}-{label}'
                        args = SimpleNamespace(target=target, handoff=handoff, cli=cli, loader=None,
                                               loader_manifest=None, output_dir=output, current_ci=current_ci,
                                               suite=None if current_ci else [PATH_URL], acquisition=None, cache=None,
                                               timeout=30, max_output_bytes=1024 * 1024)
                        exit_code = collect_oracle(args)
                    index = json.loads((output / 'index.json').read_bytes())
                    report = json.loads(Path(index['suites'][PATH_URL]['path']).read_bytes())
                    self.assertEqual(exit_code, int(current_ci), report.get('error'))
                    self.assertEqual(report['status'], 'mismatch' if current_ci else 'pass')
                    self.assertEqual({case['id'] for case in report['cases'] if case['status'] == 'match'},
                                     case_ids)
                    self.assertEqual(report['path_url_windows']['status'], 'not_run')
                    self.assertIn(reason, report['path_url_windows']['reason'])
                    self.assertEqual(report['windows_unc_cases'], {
                        'status': 'not_run', 'reason': report['path_url_windows']['reason'],
                    })

    def test_unavailable_or_invalid_windows_supplements_preserve_ordinary_results(self):
        from m3_native_matrix import MATRIX, PATH_URL, oracle_suite
        from m3_path_url_cli import UNC_CASES, WINDOWS
        import node_oracle

        target = 'win-x64'
        host = dict(os='Windows', cpu='x86_64', execution_arch='x86_64', execution_mode='native',
                    kernel='test', page_size=4096)
        suite = ROOT / PATH_URL
        cases = json.loads(suite.read_bytes())['cases']
        supervisor = ROOT / 'scripts/node_oracle.py'
        supervisors = [supervisor, ROOT / 'scripts/oracle_windows_process.py', ROOT / 'scripts/svc_job_windows.py']
        sources = {suite, MATRIX, supervisor}
        for row in cases:
            fixture = suite.parent / row['fixture']
            sources.add(fixture)
            sources.update(fixture.parent / name for name in row.get('inputs', []))
        files = [{**identity(item), 'path': item.relative_to(ROOT).as_posix()} for item in sources]
        lock = node_oracle.load(node_oracle.LOCK)
        archive = {'sha256': 'archive', 'size_bytes': 1}
        commit = 'a' * 40
        ci = dict(commit=commit, workflow='M3', run_id='1', run_attempt='1', runner_name='runner',
                  runner_os='Linux', runner_arch='X64', image_os='ubuntu24', image_version='1')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            report, acquisition, supply = (root / name for name in ('report.json', 'acquisition.json', 'lineage.json'))
            producer = root / 'sdk/build.json'
            cli = root / 'sdk/artifacts/qaplet.com'
            cli.parent.mkdir(parents=True)
            cli.touch()
            write_json(producer, {'sdk_recipe': {'files': files}, 'ci': ci})
            write_json(acquisition, {'ci': ci})
            handoff = {'supplier': identity(producer), 'source': commit, 'primary_artifacts': [identity(cli)]}
            write_json(supply, handoff)
            handoff_ref = identity(supply)
            selected_acquisition = identity(acquisition)
            index = {'host': host, 'cli': identity(cli), 'loader': None, 'handoff': handoff_ref}
            receipt = dict(schema='qaplet.node-oracle.v1', action='run', scope='public-cli-differential',
                           target=target, host=host, product_inputs=handoff_ref, lock=identity(node_oracle.LOCK),
                           flags=lock['flags'], profile=lock['profile'], acquisition={'report': selected_acquisition},
                           supervisor_inputs=[identity(item) for item in supervisors], suite=identity(suite),
                           cases=[{'id': row['id'], 'oracle': {}, 'product': {}} for row in cases],
                           oracle={'archive': archive, 'executable': {'path': 'node'}, 'probe': {}},
                           product_launcher=index['cli'], product_command=[str(cli), 'run', '--compat=node', '{fixture}'])
            for evidence, expected_status, message in (
                ({'ci': {}}, 'invalid', 'requires complete'),
                ({'ci': {**ci, 'commit': 'b' * 40}}, 'invalid', 'CI consumer commit differs'),
                ({'status': 'not_run', 'reason': 'Drive cwd has no matching UNC share'}, 'not_run', 'UNC share'),
            ):
                with (
                    self.subTest(evidence=evidence),
                    patch('m3_native_matrix.verify_signed_acquisition', return_value=archive),
                    patch.object(Originals, 'oracle_executable'),
                    patch('m3_native_matrix.verify_profile_probe'),
                    patch('m3_native_matrix.replay_oracle_case', return_value={'status': 'pass'}),
                ):
                    receipt['path_url_windows'] = evidence
                    receipt['windows_unc_cases'] = evidence if expected_status == 'not_run' else {}
                    write_json(report, receipt)
                    outcomes = oracle_suite(Originals([]), identity(report), PATH_URL, target, handoff_ref,
                                            handoff, index, selected_acquisition)
                    self.assertEqual({key for key, value in outcomes.items() if value['status'] == 'pass'},
                                     {row['id'] for row in cases})
                    for case_id in (WINDOWS, *UNC_CASES):
                        self.assertEqual(outcomes[case_id]['status'], expected_status)
                        self.assertIn(message, outcomes[case_id]['reason'])

    def test_catalog_routes_the_ordinary_path_url_assertions(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "catalog.json"
            subprocess.run([sys.executable, str(RUNNER), "catalog", "--report", str(report)], check=True)
            catalog = json.loads(report.read_bytes())
        suite = "tests/fixtures/node-path-url/oracle-suite.json"
        cases = catalog["cases"]
        expected = {"08-file-conversion", "08-file-errors", "08-file-getters", "08-identity-cjs",
                    "08-identity", "08-params", "08-path-budgets", "08-path-errors", "08-path-lexical",
                    "08-path-normalize", "08-path-resolution", "08-url-construction", "08-url-errors",
                    "08-url-mutators", "08-url-representative"}
        unc = {"07-cwd-unc": "tests/fixtures/modules/node-process-cwd-unc.mjs",
               "28-unc-metadata-sync": "tests/fixtures/node-fs/unc-metadata-sync.mjs"}
        self.assertEqual({case_id for case_id, case in cases.items()
                          if case["route"] and case["route"]["suite"] == suite},
                         expected | {"08-windows-current"} | unc.keys())
        for case_id, fixture in unc.items():
            self.assertEqual(cases[case_id]["source"], fixture)
            self.assertEqual(cases[case_id]["applicable"], ["win-x64"])
            self.assertEqual(cases[case_id]["route"], {"suite": suite, "cases": [case_id]})
        entries = {entry["id"]: entry for entry in json.loads((ROOT / suite).read_bytes())["cases"]}
        self.assertEqual(set(entries), expected)
        for case_id in expected:
            with self.subTest(case_id=case_id):
                case, entry = cases[case_id], entries[case_id]
                self.assertEqual(case["route"]["cases"], [case_id])
                self.assertEqual(case["source"], "tests/fixtures/node-path-url/" + entry["fixture"])
                self.assertEqual(set(case["applicable"]), {row["target"] for row in catalog["native"]})
                self.assertEqual(entry["stdio"], "regular-files")
                self.assertEqual(entry["contract"], {"exit_code": 0, "stdout": "empty", "stderr": "empty"})
        windows = cases["08-windows-current"]
        self.assertEqual(windows["applicable"], ["win-x64"])
        self.assertEqual(windows["route"], {"suite": suite, "cases": ["08-windows-current"]})
        intrinsics = cases["08-controlled-intrinsics"]
        self.assertEqual(intrinsics["applicable"], [row["target"] for row in catalog["native"]])
        self.assertEqual(intrinsics["native_route"], {"lane": "path_url_intrinsics", "targets": intrinsics["applicable"],
                                                      "kind": "controlled-public-intrinsic-hardening"})
        for case_id in cases.keys() - expected - {"08-windows-current"}:
            if case_id.startswith("08-"):
                self.assertIsNone(cases[case_id]["route"], case_id)


class NativeDifferentialRouteContract(unittest.TestCase):
    def test_catalog_routes_directory_and_metadata_assertions_to_their_public_fixtures(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "catalog.json"
            subprocess.run([sys.executable, str(RUNNER), "catalog", "--report", str(report)], check=True)
            catalog = json.loads(report.read_bytes())
        suite = "tests/fixtures/node-fs/oracle-suite.json"
        cases = catalog["cases"]
        expected = {"28-readdir-tree", "28-metadata-async", "28-metadata-sync",
                    "28-directory-async", "28-directory-sync", "28-realpath-sync"}
        os_cases = {"28-link-metadata-sync", "28-readdir-linked-tree", "28-remove-linked-tree",
                    "28-metadata-permissions", "28-remove-abort"}
        all_targets = {row["target"] for row in catalog["native"]}
        self.assertEqual({case_id for case_id, case in cases.items()
                          if case["route"] and case["route"]["suite"] == suite}, expected | os_cases)
        entries = {entry["id"]: entry for entry in json.loads((ROOT / suite).read_bytes())["cases"]}
        self.assertEqual(set(entries), expected)
        for case_id in expected:
            with self.subTest(case_id=case_id):
                case, entry = cases[case_id], entries[case_id]
                self.assertEqual(case["route"]["cases"], [case_id])
                self.assertEqual(case["source"], "tests/fixtures/node-fs/" + entry["fixture"])
                self.assertEqual(set(case["applicable"]), all_targets)
                self.assertEqual(entry["stdio"], "regular-files")
                self.assertEqual(entry["contract"], {"exit_code": 0, "stdout": "empty", "stderr": "empty"})
        for case_id in os_cases:
            with self.subTest(case_id=case_id):
                case = cases[case_id]
                targets = {"linux-x64", "linux-arm64"} if case_id == "28-metadata-permissions" else all_targets
                self.assertEqual(set(case["applicable"]), targets)
                self.assertEqual(case["route"]["cases"], [case_id])
                self.assertEqual(case["source"], f"tests/fixtures/node-fs/{case_id.removeprefix('28-')}.mjs")


    def test_catalog_routes_ordinary_filesystem_mutations_on_all_targets(self):
        suite = "tests/fixtures/node-fs/oracle-mutation-suite.json"
        expected = {"28-mutation-sync", "28-mutation-async", "28-recursive-mutation-sync",
                    "28-remove-async", "28-rm-tree-sync"}
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "catalog.json"
            subprocess.run([sys.executable, str(RUNNER), "catalog", "--report", str(report)], check=True)
            inventory = json.loads(report.read_bytes())
        actual = {case_id: case for case_id, case in inventory["cases"].items()
                  if case["route"] and case["route"]["suite"] == suite}
        self.assertEqual(set(actual), expected)
        for case_id, row in actual.items():
            self.assertEqual(row["route"]["cases"], [case_id])
            self.assertEqual(set(row["applicable"]), {native["target"] for native in inventory["native"]})
        metadata_suite = "tests/fixtures/node-fs/oracle-suite.json"
        for case_id, row in inventory["cases"].items():
            if case_id.startswith("28-") and case_id not in expected and row["route"]:
                suite_name = "tests/fixtures/node-path-url/oracle-suite.json" if case_id == "28-unc-metadata-sync" else metadata_suite
                self.assertEqual(row["route"]["suite"], suite_name)


    def prepare_raw_replay(self, suite, case_id, outputs=None, product_suffix=(), *, cases=None, fixture_root=None):
        if cases is None:
            cases = json.loads(suite.read_bytes())["cases"]
        case = next(entry for entry in cases if entry["id"] == case_id)
        fixture = (fixture_root or suite.parent) / case["fixture"]
        original = identity(fixture)
        frozen = {fixture.relative_to(ROOT).as_posix(): original}
        row = {"platform": "win-x64", "fixture": original, "status": "match", "differences": [],
               "known_difference": None}
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name).resolve()
        for pid, role in enumerate(("oracle", "product"), start=101):
            cwd = root / role
            capture = root / (role + "-capture")
            cwd.mkdir()
            capture.mkdir()
            local = cwd / fixture.name
            local.write_bytes(fixture.read_bytes())
            files = {}
            for name in case.get("files", []):
                content = b"hello" if outputs is None else outputs.get(name)
                path = cwd / name
                if content is not None:
                    path.write_bytes(content)
                files[name] = identity(path) if content is not None else {"exists": False}
            stdin, stdout, stderr = (capture / name for name in ("stdin.bin", "stdout.log", "stderr.log"))
            for path in (stdin, stdout, stderr):
                path.touch()
            cleanup = {"scope": "owned non-breakaway Job", "complete": True, "leader_pid": pid,
                       "created_suspended": True, "assigned_before_resume": True, "terminate_owned_job": True,
                       "retained_processes_before_cleanup": 0, "live_job_members_before_cleanup": [],
                       "active_processes": 0}
            suffix = product_suffix if role == "product" else ()
            command = {"cwd": str(cwd), "pid": pid, "exit_code": 0,
                       "argv": [role, str(local), *suffix, *case.get("arguments", [])],
                       "stdin": identity(stdin), "stdout_log": str(stdout), "stderr_log": str(stderr),
                       "logs": {"stdout": identity(stdout), "stderr": identity(stderr)},
                       "stdio": {"stdin": "empty regular file", "stdout": "regular file", "stderr": "regular file"},
                       "parent_fstat_regular": [True] * 3, "capture": {"truncated": False},
                       "timed_out": False, "supervisor_reason": None, "supervisor_cleanup": cleanup,
                       "started_at": "2026-01-01T00:00:00+00:00", "finished_at": "2026-01-01T00:00:01+00:00",
                       "timeout_seconds": 10}
            if suite == ROOT / TIMERS:
                command["leader_observation"] = {"running_at_seconds": 0.75, "exited_by_seconds": 0.8}
            row[role] = {"command": command, "pid": pid, "status": "executed", "fixture": identity(local),
                         "fixture_after": identity(local), "inputs": {}, "files": files}

        def replay():
            return replay_oracle_case(Originals([]), row, case, suite, ["oracle"], ["product"], product_suffix,
                                      "win-x64", root, frozen)

        return root, row, replay

    def prepare_unsettled_replay(self):
        from m3_exit_finish import SUITE, UNSETTLED_CASE, native_cases

        suite = ROOT / SUITE
        cases = native_cases(json.loads(suite.read_bytes()), "win-x64", include_unsettled=True)
        case = next(item for item in cases if item["id"] == UNSETTLED_CASE)
        outputs = {case["files"][0]: b"before:-1:-1\nexit:-1:-1\n"}
        _, row, replay = self.prepare_raw_replay(suite, UNSETTLED_CASE, outputs, cases=cases,
                                                  fixture_root=ROOT / "tests/fixtures")
        row.update({key: case[key] for key in ("api", "option", "contract", "known_difference")})
        row.update(id=UNSETTLED_CASE, profile={"module-sync": True, "node-addons": False,
                                               "unhandled-rejections": "throw"},
                   status="expected_difference", differences=["stderr"], signed_application_code=-1, parity=False)
        row.update(dict.fromkeys(("normalizations", "ranges", "allowed", "event_orders", "stream_orders", "stream_json"),
                                 []))
        for role in ("oracle", "product"):
            command = row[role]["command"]
            command["exit_code"] = 4294967295
            command["product_cleanup_claimed"] = False
            command["leader_observation"] = {"running_at_seconds": 0.1, "exited_by_seconds": 0.2}
            command["supervisor_cleanup"]["job_process_ids_before_cleanup"] = []
            if role == "product":
                stderr = Path(command["stderr_log"])
                stderr.write_bytes(b"qaplet: UNSETTLED_ENTRY\n")
                command["logs"]["stderr"] = identity(stderr)
        return row, replay

    def test_custom_unsettled_replay_preserves_the_exact_nonpassing_difference(self):
        row, replay = self.prepare_unsettled_replay()
        result = replay()
        self.assertEqual(result["status"], "expected_difference", result)
        self.assertEqual((result["comparison"], result["execution"], result["parity"]), ("mismatch", "fail", False))
        for role in ("oracle", "product"):
            raw = result["raw"][role]
            self.assertEqual(raw["exit_code"], 4294967295)
            self.assertEqual(raw["stdout"], row[role]["command"]["logs"]["stdout"])
            self.assertEqual(raw["stderr"], row[role]["command"]["logs"]["stderr"])

        for record, field, bad in (
            (row["profile"], "node-addons", True),
            (row["profile"], "node-addons", 0),
            (row, "id", "20-unsettled-zero"),
            (row, "platform", "darwin-x64"),
            (row, "normalizations", ["stderr"]),
            (row, "signed_application_code", -1.0),
            (row, "parity", True),
            (row["oracle"], "status", "not_run"),
            (row["oracle"]["command"], "exit_code", 0),
            (row["product"]["command"], "timed_out", True),
            (row["product"]["command"], "product_cleanup_claimed", True),
            (row["product"]["command"]["supervisor_cleanup"], "retained_processes_before_cleanup", 1),
            (row["product"]["command"]["supervisor_cleanup"], "job_process_ids_before_cleanup", [103]),
            (row["product"]["command"]["supervisor_cleanup"], "job_process_ids_before_cleanup", [102.0]),
            (row["product"]["command"]["supervisor_cleanup"], "job_process_ids_before_cleanup", [102, 103]),
        ):
            with self.subTest(field=field):
                original = record[field]
                record[field] = bad
                self.assertEqual(replay()["status"], "invalid")
                record[field] = original

        for role, stream, raw in (("product", "stderr", b"qaplet: UNSETTLED_ENTRY\nextra\n"),
                                  ("oracle", "stderr", b"unexpected\n"),
                                  ("product", "stdout", b"unexpected\n")):
            with self.subTest(role=role, stream=stream):
                command = row[role]["command"]
                log = Path(command[stream + "_log"])
                original = log.read_bytes()
                log.write_bytes(raw)
                command["logs"][stream] = identity(log)
                self.assertEqual(replay()["status"], "invalid")
                log.write_bytes(original)
                command["logs"][stream] = identity(log)
        trace_record, = row["product"]["files"].values()
        trace = Path(trace_record["path"])
        trace.write_bytes(b"before:-1:-1\nexit:0:0\n")
        row["product"]["files"][trace.name] = identity(trace)
        self.assertEqual(replay()["status"], "invalid")

    def test_custom_unsettled_replay_allows_the_signalled_leader_in_the_job_snapshot(self):
        row, replay = self.prepare_unsettled_replay()
        for role in ("oracle", "product"):
            command = row[role]["command"]
            command["supervisor_cleanup"]["job_process_ids_before_cleanup"] = [command["pid"]]
        self.assertEqual(replay()["status"], "expected_difference")

    def test_matrix_scores_the_registered_difference_only_for_the_collecting_policy(self):
        from m3_exit_finish import SUITE, UNSETTLED_CASE, UNSETTLED_DECLARATION, UNSETTLED_POLICY
        from m3_native_matrix import CI_SUPPLY, MATRIX, WORKLOADS, catalog

        row, replay = self.prepare_unsettled_replay()
        proof = replay()
        target = "win-x64"
        root = Path(row["oracle"]["command"]["cwd"]).parent
        source = "8b3c9960042c836d5b134b546e3bf9236546c74b"
        supply, supplier, cli, acquisition, index, selection = (root / name for name in
            ("handoff.json", "producer.json", "qaplet.com", "acquisition.json", "index.json", "selection.json"))
        cli.touch()
        archive = root / "archive.zip"
        archive.touch()
        write_json(acquisition, {})
        write_json(supplier, {"input_lock": InputLock().identity(),
                              "status": "pass", "sdk_recipe": {
            "git_commit": source, "sha256": "test-recipe", "files": [{**identity(MATRIX), "path": "compat/matrix.json"}],
        }})
        handoff = {"schema": CI_SUPPLY, "source": source, "status": "pass", "recipe": "test-recipe",
                   "input_lock": identity(ROOT / "toolchains/qaplet.lock.json"), "archive": identity(archive),
                   "supplier": identity(supplier), "primary_artifacts": [identity(cli)]}
        write_json(supply, handoff)
        index_doc = {"input_lock": InputLock().identity(), "target": target, "host": {"os": "Windows", "cpu": "x86_64", "execution_arch": "x86_64",
                     "execution_mode": "native", "kernel": "test", "page_size": 4096},
                     "handoff": identity(supply), "cli": identity(cli), "loader": None,
                     "acquisition": identity(acquisition), "suites": {SUITE: {}}}
        inventory = catalog()
        native = next(slot for slot in inventory["native"] if slot["target"] == target)
        native["case_ids"] = [UNSETTLED_CASE, "20-hooks"]

        def evaluate_sample(name, outcomes, target_status, accepted):
            write_json(index, index_doc)
            write_json(selection, {"schema": "qaplet-m3-native-selection.v1", "handoff": identity(supply),
                                   "oracle_acquisition": identity(acquisition), "endurance_producer": identity(supplier),
                                   "native": {target: {"oracle": identity(index), "workloads": dict.fromkeys(WORKLOADS)}}})
            report = root / (name + ".json")
            with (
                patch("m3_native_matrix.catalog", return_value=deepcopy(inventory)),
                patch("m3_native_matrix.oracle_suite", return_value=outcomes),
                patch("m3_native_matrix.replay_workload", return_value={"status": "pass"}),
            ):
                evaluate(SimpleNamespace(selection=selection, report=report, path_map=[], endurance_driver=None))
            result = next(item for item in json.loads(report.read_bytes())["native"] if item["target"] == target)
            self.assertEqual(result["status"], target_status, result)
            self.assertEqual(result["cases"].get("accepted_differences", {}), accepted)
            self.assertNotIn(UNSETTLED_CASE, result["cases"]["pass"])
            return result

        ordinary = {"20-hooks": {"status": "pass"}}
        paired = {**ordinary, UNSETTLED_CASE: proof}
        historical = evaluate_sample("historical", paired, "incomplete", {})
        self.assertEqual(historical["cases"]["nonpassing"][UNSETTLED_CASE], {UNSETTLED_CASE: proof})
        index_doc["unsettled_acceptance_policy"] = identity(ROOT / UNSETTLED_POLICY)
        accepted = {UNSETTLED_CASE: {"status": "accepted_difference", "declaration": UNSETTLED_DECLARATION}}
        current = evaluate_sample("current", paired, "pass", accepted)
        self.assertEqual(current["oracle"]["expected_differences"][UNSETTLED_CASE], proof)
        self.assertEqual(current["cases"]["nonpassing"], {})
        evaluate_sample("missing", ordinary, "incomplete", {})
        evaluate_sample("misreported-match", {**ordinary, UNSETTLED_CASE: {"status": "pass"}}, "incomplete", {})
        evaluate_sample("unexpected-neighbor", {**paired, "20-hooks": {"status": "fail"}}, "incomplete", accepted)

    def test_checkpoint_replay_requires_real_first_error_and_absent_owned_file(self):
        suite = ROOT / "tests/fixtures/node-checkpoints/oracle-suite.json"
        data = {
            "oracle": b"file:///fixture/uncaught-tick.mjs:3\n"
                      b"process.nextTick(() => { throw new TypeError('uncaught checkpoint callback'); });\n"
                      b"                         ^\n\nTypeError: uncaught checkpoint callback\n"
                      b"    at file:///fixture/uncaught-tick.mjs:3:117\n\nNode.js v24.21.0\n",
            "product": b"qaplet: code=7 uncaught checkpoint callback\n",
        }
        root, row, replay = self.prepare_raw_replay(suite, "16-uncaught-tick-mjs", {})
        row.update(api="process.nextTick, queueMicrotask, Promise",
                   option="Uncaught nextTick stops later jobs and ticks before a file write",
                   contract={"exit_code": 1, "stdout": "empty", "stderr": "present"})
        for role in data:
            row[role]["command"]["exit_code"] = 1

        def stderr(role, content):
            log = root / (role + "-capture") / "stderr.log"
            log.write_bytes(content)
            row[role]["command"]["logs"]["stderr"] = identity(log)

        for role, content in data.items():
            stderr(role, content)
        self.assertEqual(replay()["status"], "pass")

        diagnostics = {
            "oracle": [data["oracle"].replace(b"\nTypeError: uncaught checkpoint callback\n",
                                             b"\nError: unrelated first cause\n"),
                       b"TypeError: uncaught checkpoint callback\n",
                       b"RangeError: earlier error\n" + data["oracle"],
                       data["oracle"].replace(b"Node.js v24.21.0", b"Node.js v24.21.1")],
            "product": [b"qaplet: code=6 uncaught checkpoint callback\n",
                        b"qaplet: code=7 uncaught checkpoint callback\nqaplet: later error\n"],
        }
        for role, messages in diagnostics.items():
            for wrong in messages:
                with self.subTest(role=role, wrong=wrong):
                    stderr(role, wrong)
                    self.assertEqual(replay()["status"], "invalid")
            stderr(role, data[role])

        cmd = row["product"]["command"]
        for name, wrong in (("exit_code", True), ("exit_code", 2), ("timed_out", True),
                            ("timeout_seconds", 31)):
            with self.subTest(field=name, wrong=wrong):
                original = cmd[name]
                cmd[name] = wrong
                self.assertEqual(replay()["status"], "invalid")
                cmd[name] = original

        contract = row.pop("contract")
        self.assertEqual(replay()["status"], "invalid")
        row["contract"] = contract
        forbidden, = row["product"]["files"]
        effect = root / "product" / forbidden
        effect.mkdir()
        self.assertEqual(replay()["status"], "invalid")
        effect.rmdir()
        effect.write_bytes(b"ran")
        self.assertEqual(replay()["status"], "invalid")
        row["product"]["files"][forbidden] = identity(effect)
        self.assertEqual(replay()["status"], "invalid")
        row["product"]["files"].clear()
        self.assertEqual(replay()["status"], "invalid")

    def retain_mutation_tree(self, root, row, role):
        (root / (role + "-tree.zip")).unlink(missing_ok=True)
        retained = dict.fromkeys(("oracle", "product"), {"status": "not_run"})
        retained[role] = row[role]
        retain_mutation_trees({"cases": [retained]})
        row.setdefault("mutation_trees", {})[role] = retained["mutation_trees"][role]

    def test_mutation_replay_rejects_the_same_changed_contents_on_both_sides(self):
        suite = ROOT / "tests/fixtures/node-fs/oracle-mutation-suite.json"
        root, row, replay = self.prepare_raw_replay(suite, "28-rm-tree-sync", {"outside": b"preserved"})
        for role in ("oracle", "product"):
            self.retain_mutation_tree(root, row, role)
        self.assertEqual(replay()["status"], "pass")
        for role in ("oracle", "product"):
            path = root / role / "outside"
            path.write_bytes(b"corrupted")
            row[role]["files"]["outside"] = identity(path)
            self.retain_mutation_tree(root, row, role)
        self.assertEqual(replay()["status"], "invalid")

    def test_mutation_replay_keeps_empty_directory_originals_and_rejects_extra_entries(self):
        suite = ROOT / "tests/fixtures/node-fs/oracle-mutation-suite.json"
        root, row, replay = self.prepare_raw_replay(suite, "28-mutation-sync", {})
        for role in ("oracle", "product"):
            expected = root / role / "qaplet-mutation"
            expected.mkdir()
            self.retain_mutation_tree(root, row, role)
            # Regular-file artifact transfer can elide empty directories.
            expected.rmdir()
        self.assertEqual(replay()["status"], "pass")
        for role in ("oracle", "product"):
            self.retain_mutation_tree(root, row, role)
        self.assertEqual(replay()["status"], "invalid")
        for role in ("oracle", "product"):
            expected = root / role / "qaplet-mutation"
            expected.mkdir()
            self.retain_mutation_tree(root, row, role)
            (expected / "old.txt").mkdir()
        self.assertEqual(replay()["status"], "invalid")

    def test_mutation_replay_rejects_malformed_archive_members(self):
        suite = ROOT / "tests/fixtures/node-fs/oracle-mutation-suite.json"
        root, row, replay = self.prepare_raw_replay(suite, "28-mutation-sync", {})
        for role in ("oracle", "product"):
            (root / role / "qaplet-mutation").mkdir()
            self.retain_mutation_tree(root, row, role)
        self.assertEqual(replay()["status"], "pass")

        archive = root / "product-tree.zip"
        original = archive.read_bytes()
        with ZipFile(archive) as tree:
            directory = tree.getinfo("qaplet-mutation/")
        central = original.index(b"PK\x01\x02")
        for defect, offset, value in (
                ("unsupported compression", central + 10, struct.pack("<H", 99)),
                ("encryption", central + 8, struct.pack("<H", 1)),
                ("truncated central member comment", original.rindex(b"PK\x01\x02") + 32,
                 struct.pack("<H", 1)),
                ("directory local signature", directory.header_offset, b"BAD!"),
                ("directory local encryption", directory.header_offset + 6, struct.pack("<H", 1)),
                ("directory local compression", directory.header_offset + 8, struct.pack("<H", 8)),
                ("directory local size", directory.header_offset + 22, struct.pack("<I", 1))):
            with self.subTest(defect=defect):
                archive.write_bytes(original[:offset] + value + original[offset + len(value):])
                row["mutation_trees"]["product"] = identity(archive)
                result = replay()
                self.assertEqual(result["status"], "invalid", result)
                self.assertIn("mutation archive", result["reason"])

    def test_mutation_replay_rejects_zip64_offsets_and_truncated_member_names(self):
        suite = ROOT / "tests/fixtures/node-fs/oracle-mutation-suite.json"
        root, row, replay = self.prepare_raw_replay(suite, "28-mutation-sync", {})
        for role in ("oracle", "product"):
            (root / role / "qaplet-mutation").mkdir()
            self.retain_mutation_tree(root, row, role)
        self.assertEqual(replay()["status"], "pass")

        archive = root / "product-tree.zip"
        original = archive.read_bytes()
        with ZipFile(archive) as tree:
            directory = tree.getinfo("qaplet-mutation/")
            name = directory.filename.encode()
            local = directory.header_offset
            directory_offset = tree.start_dir
        central = original.index(name, directory_offset) - 46
        end = original.rindex(b"PK\x05\x06")

        huge_offset = bytearray(original)
        zip64 = struct.pack("<HHQ", 1, 8, (1 << 64) - 1)
        extra_length = struct.unpack_from("<H", original, central + 30)[0]
        central_size = struct.unpack_from("<I", original, end + 12)[0]
        struct.pack_into("<I", huge_offset, central + 42, 0xffffffff)
        struct.pack_into("<H", huge_offset, central + 30, extra_length + len(zip64))
        struct.pack_into("<I", huge_offset, end + 12, central_size + len(zip64))
        extra_end = central + 46 + len(name) + extra_length
        huge_offset[extra_end:extra_end] = zip64

        nul_name = bytearray(original)
        struct.pack_into("<H", nul_name, local + 26, len(name) + 1)
        struct.pack_into("<H", nul_name, central + 28, len(name) + 1)
        struct.pack_into("<II", nul_name, end + 12, central_size + 1, directory_offset + 1)
        nul_name.insert(central + 46 + len(name), 0)
        nul_name.insert(local + 30 + len(name), 0)

        for defect, data in (("ZIP64 local offset", huge_offset), ("NUL-terminated raw name", nul_name)):
            with self.subTest(defect=defect):
                archive.write_bytes(data)
                row["mutation_trees"]["product"] = identity(archive)
                result = replay()
                self.assertEqual(result["status"], "invalid", result)
                self.assertIn("mutation archive", result["reason"])

    def test_mutation_replay_rejects_unindexed_archive_bytes(self):
        suite = ROOT / "tests/fixtures/node-fs/oracle-mutation-suite.json"
        root, row, replay = self.prepare_raw_replay(suite, "28-mutation-sync", {})
        for role in ("oracle", "product"):
            expected = root / role / "qaplet-mutation"
            expected.mkdir()
            self.retain_mutation_tree(root, row, role)
            expected.rmdir()
        self.assertEqual(replay()["status"], "pass")

        archive = root / "product-tree.zip"
        original = archive.read_bytes()
        omitted = root / "omitted"
        omitted.mkdir()
        with ZipFile(root / "omitted.zip", "w") as tree:
            tree.write(omitted, omitted.name)
        prefix = (root / "omitted.zip").read_bytes()

        with ZipFile(archive) as tree:
            central = tree.start_dir
        gap = bytearray(original)
        # Shift the central directory offset along with the inserted bytes.
        struct.pack_into("<I", gap, len(gap) - 6, central + 3)
        gap[central:central] = b"gap"
        for defect, data in (("omitted empty directory", prefix + original),
                             ("bytes after the archive", original + b"trailing data"),
                             ("gap before the central directory", gap)):
            with self.subTest(defect=defect):
                archive.write_bytes(data)
                row["mutation_trees"]["product"] = identity(archive)
                result = replay()
                self.assertEqual(result["status"], "invalid", result)
                self.assertIn("mutation archive", result["reason"])

    def test_mutation_replay_rejects_an_unreadable_nested_directory(self):
        suite = ROOT / "tests/fixtures/node-fs/oracle-mutation-suite.json"
        root, row, replay = self.prepare_raw_replay(suite, "28-mutation-async", {})
        for role in ("oracle", "product"):
            (root / role / "mutations/a").mkdir(parents=True)
            self.retain_mutation_tree(root, row, role)
        self.assertEqual(replay()["status"], "pass")
        unreadable = root / "product/mutations/a"
        (unreadable / "unverified").touch()
        scandir = os.scandir

        def deny_scan(path):
            if Path(path) == unreadable:
                raise PermissionError("Cannot scan retained mutation directory")
            return scandir(path)

        with patch("os.scandir", side_effect=deny_scan):
            self.assertEqual(replay(), {"status": "invalid", "reason": "Cannot scan retained mutation directory"})

    def test_mutation_replay_rejects_nonobject_archive_identity(self):
        suite = ROOT / "tests/fixtures/node-fs/oracle-mutation-suite.json"
        root, row, replay = self.prepare_raw_replay(suite, "28-remove-async", {})
        for role in ("oracle", "product"):
            self.retain_mutation_tree(root, row, role)
        self.assertEqual(replay()["status"], "pass")
        for identity_record in (None, []):
            with self.subTest(identity_record=identity_record):
                row["mutation_trees"]["product"] = identity_record
                self.assertEqual(replay(), {"status": "invalid", "reason": "Invalid filesystem mutation tree identity"})


    def test_mutation_replay_rejects_a_dangling_link_in_the_raw_tree(self):
        if os.name == "nt":
            self.skipTest("Requires creation of a portable dangling symlink")
        suite = ROOT / "tests/fixtures/node-fs/oracle-mutation-suite.json"
        root, row, replay = self.prepare_raw_replay(suite, "28-remove-async", {})
        for role in ("oracle", "product"):
            self.retain_mutation_tree(root, row, role)
        self.assertEqual(replay()["status"], "pass")
        (root / "product/remove").symlink_to(root / "nonexistent", target_is_directory=True)
        self.assertEqual(replay()["status"], "invalid")


    def test_replay_requires_raw_created_file_on_each_side(self):
        suite = ROOT / "tests/fixtures/node-fs/oracle-suite.json"
        root, row, replay = self.prepare_raw_replay(suite, "28-metadata-sync")
        self.assertEqual(replay()["status"], "pass")
        for role in ("oracle", "product"):
            (root / role / "metadata.txt").unlink()
            row[role]["files"]["metadata.txt"] = {"exists": False}
        self.assertEqual(replay(), {"status": "invalid",
                                    "reason": "Missing required directory/metadata side effect"})

    def test_new_differential_cases_reject_malformed_command_metadata_on_either_side(self):
        cases = {
            "tests/fixtures/node-fs/oracle-suite.json": "28-metadata-sync",
            "tests/fixtures/node-execution/oracle-performance-suite.json": "18-performance-cjs",
            "tests/fixtures/node-timers/oracle-suite.json": "17-timer-unref-exit",
        }
        missing = object()
        invalid_fields = (
            ("started_at", missing),
            ("finished_at", missing),
            ("started_at", None),
            ("finished_at", "invalid"),
            ("finished_at", "2026-01-01T00:00:01"),
            ("finished_at", "2025-12-31T23:59:59+00:00"),
            ("exit_code", missing),
            ("exit_code", False),
            ("exit_code", 0.0),
        )
        for suite, case in cases.items():
            _, row, replay = self.prepare_raw_replay(ROOT / suite, case)
            self.assertEqual(replay()["status"], "pass", case)

            for role in ("oracle", "product"):
                command = row[role]["command"]
                for key, value in invalid_fields:
                    with self.subTest(case=case, role=role, field=key, value=value):
                        original = command[key]
                        if value is missing:
                            del command[key]
                        else:
                            command[key] = value
                        try:
                            self.assertEqual(replay()["status"], "invalid")
                        finally:
                            command[key] = original
            self.assertEqual(replay()["status"], "pass", case)

    def test_timer_replay_requires_bounded_supervision_on_both_sides(self):
        suite = ROOT / "tests/fixtures/node-timers/oracle-suite.json"
        _, row, replay = self.prepare_raw_replay(suite, "17-timer-unref-exit")
        self.assertEqual(replay()["status"], "pass")
        for role in ("oracle", "product"):
            command = row[role]["command"]
            for timeout in (None, float("inf"), False, 0, 0.5, 11):
                with self.subTest(role=role, timeout=timeout):
                    command["timeout_seconds"] = timeout
                    self.assertEqual(replay()["status"], "invalid")
            command["timeout_seconds"] = 10
        self.assertEqual(replay()["status"], "pass")


    def test_exception_replay_requires_exact_raw_trace_from_each_process(self):
        suite = ROOT / "tests/fixtures/node-exceptions/oracle-suite.json"
        wanted = b'[["unhandled","first"],["caught","listener threw","uncaughtException"]]'
        root, row, replay = self.prepare_raw_replay(suite, "21-listener-throw-batch",
                                                   {"trace.json": wanted}, ("--",))
        self.assertEqual(replay()["status"], "pass")
        for changed in (b'[["caught","listener threw","uncaughtException"],["unhandled","first"]]', None):
            for role in ("oracle", "product"):
                path = root / role / "trace.json"
                if changed is None:
                    path.unlink()
                    row[role]["files"]["trace.json"] = {"exists": False}
                else:
                    path.write_bytes(changed)
                    row[role]["files"]["trace.json"] = identity(path)
            self.assertEqual(replay()["status"], "invalid")

    def test_exception_replay_checks_intentional_missing_file(self):
        suite = ROOT / "tests/fixtures/node-exceptions/oracle-suite.json"
        wanted = (b'["sync","Error","ENOENT",true,"open","missing-ticket-21-entry.data",false]\n'
                  b'["returned-promise",true]\n'
                  b'["rejection","AbortError","ABORT_ERR",true,true,false,false,false]\n'
                  b'["callback","uncaughtException","Error","ENOENT",true,"open","missing-ticket-21-entry.data",false]\n')
        root, row, replay = self.prepare_raw_replay(suite, "21-exception-error-channels",
                                                   {"events.log": wanted}, ("--",))
        self.assertEqual(replay()["status"], "pass")
        missing = "missing-ticket-21-entry.data"
        rejected = {"status": "invalid", "reason": "Expected absent exception input: " + missing}
        for role in ("oracle", "product"):
            with self.subTest(role=role):
                created = root / role / missing
                created.mkdir()
                self.assertEqual(replay(), rejected)
                created.rmdir()

                target = root / role / "missing-target"
                if os.name == "nt":
                    target.mkdir()
                    subprocess.run(["cmd", "/d", "/c", "mklink", "/J", str(created), str(target)],
                                   capture_output=True, check=True, timeout=10)
                    target.rmdir()
                else:
                    created.symlink_to(target)
                try:
                    self.assertFalse(created.exists())
                    self.assertEqual(replay(), rejected)
                finally:
                    if os.name == "nt":
                        created.rmdir()
                    else:
                        created.unlink()
        self.assertEqual(replay()["status"], "pass")
        for role in ("oracle", "product"):
            created = root / role / missing
            created.touch()
            row[role]["files"][missing] = identity(created)
        self.assertEqual(replay()["status"], "invalid")

    def test_exception_oracle_catalog_counts_six_independent_ordinary_cases(self):
        suite = "tests/fixtures/node-exceptions/oracle-suite.json"
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "catalog.json"
            subprocess.run([sys.executable, str(RUNNER), "catalog", "--report", str(report)], check=True)
            inventory = json.loads(report.read_bytes())
        expected = {"21-root-handled", "21-exception-error-channels", "21-initial-rejection-batch",
                    "21-listener-throw-batch", "21-deleted-error-stack", "21-late-warning-cutoff"}
        cases = inventory["cases"]
        self.assertEqual({case_id for case_id, row in cases.items()
                          if row["route"] and row["route"]["suite"] == suite}, expected)
        for case_id in expected:
            self.assertEqual(cases[case_id]["route"]["cases"], [case_id])
            self.assertEqual(set(cases[case_id]["applicable"]), {row["target"] for row in inventory["native"]})
        self.assertIsNone(cases["21-exception-public-c"]["route"])
        public = cases["21-exception-public-c"]
        self.assertEqual(public["c_route"], {
            "lane": "exception_c",
            "modes": ["diagnostic", "getter", "proxy", "rejection-shape", "late",
                      "budget", "allocation", "stop", "close", "held-close"],
        })
        self.assertEqual(set(public["applicable"]), {row["target"] for row in inventory["native"]})
        self.assertIsNone(cases["21-unsupported-exception-modes"]["route"])


class NativeM3MatrixContract(unittest.TestCase):
    def test_archived_discovery_keeps_its_score_only_without_a_rejected_supplement(self):
        import m3_builtin_capabilities as capabilities
        from m3_native_matrix import CI_SUPPLY, MATRIX, ROUND_38_CI_SOURCE
        from sdk import digest

        target = "win-x64"
        source = ROUND_38_CI_SOURCE
        differential = {"status": "pass", "differences": [], "known_difference": None}
        host = {"os": "Windows", "cpu": "x86_64", "execution_arch": "x86_64", "execution_mode": "native",
                "kernel": "test", "page_size": 4096}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            cli, archive, supplier, handoff, index = (root / name for name in
                                                       ("qaplet.com", "sdk.zip", "build.json", "supply.json", "index.json"))
            cli.touch()
            archive.touch()
            recipe = {"version": 1, "files": [{**identity(MATRIX), "path": "compat/matrix.json"}]}
            recipe_sha = digest(recipe)
            write_json(supplier, {"input_lock": InputLock().identity(),
                                  "report_kind": "qaplet-sdk", "scope": "build", "status": "pass",
                                  "host": {"os": "Linux"}, "package": identity(archive),
                                  "sdk_recipe": {**recipe, "sha256": recipe_sha,
                                                 "git_commit": source, "working_tree_dirty": False},
                                  "sdk": {"sha256": "sdk", "recipe_id": recipe_sha}})
            write_json(handoff, {"schema": CI_SUPPLY, "status": "pass", "source": source, "recipe": recipe_sha,
                                 "input_lock": identity(ROOT / "toolchains/qaplet.lock.json"), "sdk": "sdk",
                                 "supplier": identity(supplier), "archive": identity(archive),
                                 "primary_artifacts": [identity(cli)]})
            acquisition = identity(archive)
            oracle = root / "node-oracle-capabilities-suite.json"
            write_json(oracle, {})
            write_json(index, {"input_lock": InputLock().identity(), "target": target, "scope": "current-ci", "host": host, "loader": None,
                               "handoff": identity(handoff), "cli": identity(cli),
                               "acquisition": acquisition, "suites": {capabilities.SUITE: identity(oracle)}})
            malformed = root / "rejected.json"
            malformed.touch()
            lane = root / "lane.json"
            write_json(lane, {"evidence_directory": str(root)})

            for selection, outcome in ((None, None), (malformed, "invalid"), (lane, "not_run")):
                with (
                    self.subTest(selection=selection),
                    patch("m3_native_matrix.ROUND_28_CI_RECIPE", recipe_sha),
                    patch("m3_native_matrix.current_ci_suites", return_value=(capabilities.SUITE,)),
                    patch("m3_native_matrix.oracle_suite", return_value={"04-builtin-common": differential}),
                    patch.object(capabilities, "replay", return_value={
                        "contracts": {capabilities.DISCOVERY: {"status": "not_run"}},
                    }),
                ):
                    provided = {"oracle": identity(index)}
                    if selection is not None:
                        provided["builtin_capabilities"] = identity(selection)
                    config = root / "selection.json"
                    report = root / ("archived.json" if outcome is None else f"{outcome}.json")
                    write_json(config, {"schema": "qaplet-m3-native-selection.v1", "handoff": identity(handoff),
                                        "oracle_acquisition": acquisition, "native": {target: provided}})
                    evaluate(SimpleNamespace(selection=config, report=report, path_map=[], endurance_driver=None))
                    row = next(item for item in json.loads(report.read_bytes())["native"] if item["target"] == target)
                    self.assertEqual(row["oracle"]["replayed_suites"][capabilities.SUITE], {"04-builtin-common": "pass"})
                    if outcome is None:
                        self.assertIn(capabilities.DISCOVERY, row["cases"]["pass"])
                    else:
                        self.assertNotIn(capabilities.DISCOVERY, row["cases"]["pass"])
                        result = row["cases"]["nonpassing"][capabilities.DISCOVERY]
                        self.assertEqual(result["fixed_node_differential"], {**differential, "historical_builtin": True})
                        self.assertEqual(result["sealed_cli"]["status"], outcome)

    def test_posix_child_must_match_the_exact_sdk_zip_member(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            cli, child, archive = (root / name for name in ("qaplet.com", "qaplet-host.com", "qaplet-sdk.zip"))
            cli.touch()
            child.write_bytes(b"Recorded child bytes")
            original = "/supplied/sdk/artifacts"
            cli_ref = {**identity(cli), "path": f"{original}/{cli.name}"}
            child_ref = {**identity(child), "path": f"{original}/{child.name}"}
            supplier = {"report_kind": "qaplet-sdk", "scope": "build", "status": "pass", "host": {"os": "Linux"},
                        "sdk_recipe": {"working_tree_dirty": False, "git_commit": "source", "sha256": "recipe"},
                        "artifacts": [{**child_ref, "name": "qaplet-host"}]}
            handoff = {"source": "source", "recipe": "recipe"}
            for payload in (child.read_bytes(), b"Different ZIP member"):
                originals = Originals([f"{original}={root}"])
                with ZipFile(archive, "w") as package:
                    package.writestr(child.name, payload)
                handoff["archive"] = identity(archive)
                supplier["package"] = {**handoff["archive"], "members": [{**child_ref, "file": child.name}]}
                if payload == child.read_bytes():
                    self.assertEqual(verify_child(originals, child_ref, cli_ref, "linux-x64", handoff, supplier), child)
                else:
                    with self.assertRaisesRegex(ValueError, "differs from the SDK ZIP member"):
                        verify_child(originals, child_ref, cli_ref, "linux-x64", handoff, supplier)

    def test_catalog_maps_child_process_differentials_on_applicable_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "catalog.json"
            subprocess.run([sys.executable, str(RUNNER), "catalog", "--report", str(report)], check=True)
            catalog = json.loads(report.read_bytes())
        cases = catalog["cases"]
        child_suite = "tests/fixtures/node-oracle/child-process-suite.json"
        for target in ("linux-x64", "win-x64", "darwin-x64", "darwin-arm64", "linux-arm64"):
            mapped = {case_id for case_id, case in cases.items()
                      if target in case["applicable"] and case["route"] and case["route"]["suite"] == child_suite}
            ordinary = 27 if target.startswith("linux-") else 25
            self.assertEqual(len(mapped), ordinary + (target != "win-x64"), target)
            self.assertTrue({"36-spawn-context", "36-spawn-inherit", "36-spawn-signal",
                             "37-execfile-throwing-callback", "37-execfile-stderr"} <= mapped)
            self.assertEqual("37-execfile-timeout-abort" in mapped, target.startswith("linux-"))
            self.assertEqual("37-execfile-overflow-abort" in mapped, target.startswith("linux-"))
        pipe = cases["36-spawn-inherit-pipe-lease"]
        self.assertEqual(set(pipe["applicable"]), {"linux-x64", "linux-arm64", "darwin-x64", "darwin-arm64"})
        self.assertEqual(pipe["route"], {"suite": child_suite, "cases": ["36-spawn-inherit-pipe-lease"]})
        for case_id in ("37-execfile-sdk-limits", "37-execfile-sdk-held",
                        "37-execfile-sdk-retirement"):
            self.assertIsNone(cases[case_id]["route"])

    def test_execfile_held_catalog_distinguishes_posix_and_windows_observations(self):
        from m3_native_matrix import catalog

        case = catalog()["cases"]["37-execfile-sdk-held"]
        route = case["native_route"]
        self.assertEqual(route["lane"], "child_sdk_c")
        self.assertEqual(set(route["targets"]), set(case["applicable"]))
        self.assertEqual(route["targets"]["win-x64"], {
            "mode": "m3-execfile-held-win32", "source": "tests/native/sdk_execfile_held_win32.c",
            "kind": "controlled-held-executor",
        })
        for target in set(case["applicable"]) - {"win-x64"}:
            self.assertEqual(route["targets"][target], {
                "mode": "m3-execfile-held", "source": "tests/native/sdk_process.c", "kind": "ordinary",
            })

    def test_darwin_replay_requires_observed_native_translation_and_hardware(self):
        for target, arch, hardware in (("darwin-x64", "x86_64", None), ("darwin-arm64", "aarch64", 1)):
            translation = {"sysctl.proc_translated": {"errno": 0, "size_bytes": 4, "value": 0},
                           "hw.optional.arm64": {"errno": 2 if hardware is None else 0,
                                                 "size_bytes": None if hardware is None else 4, "value": hardware}}
            host = {"os": "Darwin", "cpu": arch, "execution_arch": arch, "execution_mode": "native",
                    "kernel": "25.1.0", "page_size": 4096 if hardware is None else 16384,
                    "translation": translation}
            with self.subTest(target=target):
                native_host(host, target)
                for unusable in ({"errno": 0, "size_bytes": 4, "value": 1},
                                 {"errno": 13, "size_bytes": None, "value": None}):
                    with self.assertRaisesRegex(ValueError, "translation"):
                        native_host(dict(host, translation={**translation, "sysctl.proc_translated": unusable}), target)

    def test_catalog_keeps_five_mandatory_native_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "catalog.json"
            result = subprocess.run([sys.executable, str(RUNNER), "catalog", "--report", str(report)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            catalog = json.loads(report.read_bytes())
        self.assertEqual([row["target"] for row in catalog["native"]],
                         ["linux-x64", "win-x64", "darwin-x64", "darwin-arm64", "linux-arm64"])
        self.assertTrue(all(row["status"] == "not_run" for row in catalog["native"]))
        self.assertEqual(catalog["workloads"], {"lifecycle": 1000, "mixed": 100})
        self.assertTrue(all("35-explicit-sdk-signals" in row["case_ids"] for row in catalog["native"]))
        self.assertTrue(all("35-console-sigint" not in row["case_ids"]
                            for row in catalog["native"] if row["target"] != "win-x64"))
        self.assertEqual(catalog["cases"]["14-interop-manifest"]["route"]["suite"],
                         "tests/fixtures/node-oracle/interop-suite.json")
        self.assertGreater(len(catalog["cases"]["14-interop-manifest"]["route"]["cases"]), 1)
        self.assertEqual(catalog["cases"]["04-discovery"]["route"], {
            "suite": "tests/fixtures/node-oracle/capabilities-suite.json", "cases": ["04-builtin-common"],
        })
        self.assertEqual(catalog["cases"]["04-discovery"]["native_route"], {
            "lane": "builtin_capabilities",
            "modes": ["04-cli-static", "04-cli-relocated", "04-cli-node-builtin-discovery.mjs"],
        })
        self.assertEqual(catalog["cases"]["04-missing"]["route"], {
            "suite": "tests/fixtures/node-oracle/capabilities-suite.json", "cases": ["04-builtin-missing-export"],
        })
        self.assertEqual(catalog["cases"]["04-missing"]["native_route"], {
            "lane": "builtin_capabilities", "modes": ["04-missing-observer"],
        })
        for case, modes in (("04-budget", ["04-package-c"]),
                            ("04-sdk-copy", ["04-package-c", "04-real-file-attachment"])):
            self.assertIsNone(catalog["cases"][case]["route"])
            self.assertEqual(catalog["cases"][case]["c_route"], {
                "lane": "builtin_capabilities", "modes": modes,
            })
        self.assertIsNone(catalog["cases"]["04-rejection"]["route"])
        self.assertIn("43-same-supply-relocated", catalog["cases"])
        combined = catalog["cases"]["38-resource-termination"]
        self.assertEqual(combined["acceptance"], "AC-M3-08")
        self.assertEqual(combined["applicable"], list(TARGETS))
        self.assertIsNone(combined["route"])
        self.assertEqual(combined["c_route"], {
            "lane": "resource_termination_c",
            "modes": ["saturation", "stop-before-claim", "stop-after-claim", "strong-exit", "core-failure",
                      "pending-close", "shared-operation-limit", "shared-data-limit"],
        })
        self.assertIn("41-clack-app", catalog["cases"])

    def test_evaluate_rejects_an_unreviewed_endurance_driver(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            driver = root / "sdk_node_endurance.py"
            driver.write_text("raise RuntimeError('must never execute')\n", encoding="utf-8")
            result = subprocess.run([sys.executable, str(RUNNER), "evaluate", "--selection",
                                     str(root / "absent.json"), "--report", str(root / "evaluation.json"),
                                     "--endurance-driver", str(driver)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Unreviewed endurance driver", result.stderr)

    def test_incomplete_selection_does_not_issue_formal_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            selection, report = root / "selection.json", root / "report.json"
            selection.write_text('{"schema":"qaplet-m3-native-selection.v1","native":{}}',
                                 encoding="utf-8")
            result = subprocess.run([sys.executable, str(RUNNER), "evaluate", "--selection",
                                     str(selection), "--report", str(report)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            evidence = json.loads(report.read_bytes())
        self.assertEqual(evidence["status"], "incomplete")
        self.assertEqual(len(evidence["native"]), 5)
        self.assertTrue(all(row["status"] == "not_run" for row in evidence["native"]))


if __name__ == "__main__":
    unittest.main()
