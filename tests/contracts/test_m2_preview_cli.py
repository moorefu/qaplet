# SPDX-License-Identifier: MIT
"""R1-03 keeps the accepted #23 oracle and verifies the Preview CLI delta."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import m2_native_matrix as matrix
import sdk
from core_gate import Evidence
from workflow_support import identity

OLD = b"qaplet 0.1.0 (Embed SDK ABI 1)\n"
PREVIEW = b"qaplet 0.1.0-alpha.1 (Embed SDK ABI 1)\n"
COMMIT = "ab" * 20


def digest(raw):
    return {"sha256": hashlib.sha256(raw).hexdigest(), "size_bytes": len(raw)}


class PreviewCLI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.evidence = Evidence({}, self.root)
        self.cli = self.root / "qaplet.com"
        self.cli.write_bytes(b"fixture")
        self.module = self.root / "sdk/modules/node-minimal.mjs"
        self.module.parent.mkdir(parents=True)
        self.module.write_bytes(b"// sealed fixture\n")
        self.member = dict(digest(self.module.read_bytes()), file="sdk/modules/node-minimal.mjs")
        self.producer = {"package": {"members": [self.member]}}
        self.execution = dict(scope="run", cli_artifact=identity(self.cli), commands=[], cases=[],
                              host=dict(os="Windows", cpu="x86_64", execution_arch="x86_64",
                                        execution_mode="native", page_size=4096, kernel="fixture"),
                              loader=dict(status="not_applicable", route="Windows PE CreateProcess"))
        self.add_case("version", OLD)
        self.add_case("help", b"original help\n")
        self.add_case("unchanged", b"historical\n")
        self.oracle = deepcopy(self.execution)
        self.output(PREVIEW)
        for name, argv, code, stdout, stderr in sdk.producer_cli_cases():
            if name == "help":
                self.assertEqual(digest(stdout.encode()), dict(size_bytes=467,
                    sha256="a2b93c9f58a0d36639eb2ef94cb37fa4c07a0d5730c438cf11a2269063575d37"))
                self.output(stdout.encode(), 1)
            elif name in ("node-file", "node-eval-refused", "node-mode-invalid"):
                self.add_case(name, stdout.encode(), argv, code, stderr.encode())

    def add_case(self, name, raw, argv=None, code=0, error=b""):
        work = self.root / name
        work.mkdir()
        (work / "stdin.bin").write_bytes(b"")
        (work / "stdout.log").write_bytes(raw)
        stderr = error + b"\n" if error else b""
        (work / "stderr.log").write_bytes(stderr)
        args = [value.replace("{modules}", str(self.module.parent)) for value in (argv or ["--" + name])]
        command = dict(argv=[str(self.cli), *args], cwd=str(work), timed_out=False, exit_code=code,
                       stdout_log=str(work / "stdout.log"), stderr_log=str(work / "stderr.log"),
                       started_at="2026-12-15T00:00:00Z", finished_at="2026-12-15T00:00:01Z", timeout_seconds=30)
        actual = dict(stdout=digest(raw), stderr=digest(stderr))
        self.execution["commands"].append(command)
        self.execution["cases"].append(dict(case_id="qaplet-cli." + name, required=True, status="pass",
                                            commands=[command], actual=actual, native_cleanup_complete=True,
                                            stdin=identity(work / "stdin.bin"),
                                            expected=dict(stdout=digest(raw), stderr=digest(error),
                                                          exit_code=code, stderr_contains=bool(error))))

    def output(self, raw, index=0):
        row = self.execution["cases"][index]
        Path(row["commands"][0]["stdout_log"]).write_bytes(raw)
        for key in ("expected", "actual"):
            row[key]["stdout"] = digest(raw)

    def validate(self, incoming):
        return matrix.validate_cli(incoming, self.oracle, self.evidence, preview_stdout=PREVIEW,
                                   producer=self.producer, loader_dir=self.root)

    def test_preview_native_record_requires_unambiguous_times_within_report(self):
        incoming = dict(started_at="2026-01-01T00:00:00Z", finished_at="2026-01-01T00:00:02Z")
        path = self.root / "result.json"

        def replay(start, finish, prefix=""):
            data = dict(started_unix=start, finished_unix=finish)
            path.write_text("{" + prefix + json.dumps(data)[1:], encoding="utf-8")
            return matrix.preview_native_record(incoming, dict(actual=data, native_record=identity(path)),
                                                Evidence({}, self.root))

        t = 1767225600
        self.assertEqual(replay(t, t + 2)["started_unix"], t)
        for start, finish in ((t - 1, t), (t, t + 3), (t + 1, t), (True, t), (t, str(t))):
            with self.subTest(start=start, finish=finish), self.assertRaisesRegex(ValueError, "outside report"):
                replay(start, finish)
        for key in ("started_unix", "finished_unix"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
                replay(t, t + 1, f'"{key}":0,')

    def test_preview_inventory_only_extends_cli(self):
        extra = ["qaplet-cli.node-file", "qaplet-cli.node-eval-refused", "qaplet-cli.node-mode-invalid"]
        historical = matrix.inventory()
        for slot in historical:
            cli = slot["mandatory"]["cli"]
            self.assertEqual(len(cli["case_ids"]), 72 if slot["os"] == "Windows" else 67)
            for key in ("case_ids", "required_case_ids"):
                # Keep every #23 and Node contract, plus the current runner's
                # mandatory controlled read and Windows retirement exercises.
                supplements = ["qaplet-cli.process-read-backpressure"]
                if slot["os"] == "Windows":
                    supplements.extend(["qaplet-cli.relay-retirement-released", "qaplet-cli.relay-retirement-held"])
                cli[key] = [*cli[key], *extra, *supplements]
        self.assertEqual(matrix.inventory(preview=True), historical)

    def test_arm64_64k_requires_selected_source_built_loader_and_mapped_original(self):
        loader = self.root / "ape-aarch64.elf"
        loader.write_bytes(b"selected source-built loader")
        original = "/native/loaders/" + loader.name
        self.evidence = Evidence({"path_mappings": [{"source": "/native/loaders", "root": str(self.root)}]}, self.root)
        self.execution["host"].update(os="Linux", cpu="aarch64", execution_arch="aarch64", page_size=65536)
        self.execution["loader"] = dict(identity(loader), os="Linux", arch="aarch64", path=original)
        for command in self.execution["commands"]:
            command["argv"].insert(0, original)
        entry = dict(self.execution["loader"], file=loader.name, source={"fixture": True})
        self.producer["portable_helpers"] = {"loader": identity(loader)}
        with patch("sdk_matrix.loader_bundle", return_value={"helpers": [entry]}):
            self.assertEqual(self.validate(self.execution), 6)
            self.assertIn((original, str(loader)), self.evidence.index)
            self.producer["portable_helpers"]["loader"] = identity(self.cli)
            with self.assertRaises(ValueError):
                self.validate(self.execution)
            self.producer["portable_helpers"]["loader"] = identity(loader)
            del entry["source"]
            with self.assertRaises(ValueError):
                self.validate(self.execution)

    def test_preview_requires_controlled_read_and_both_windows_retirement_outcomes(self):
        from sdk_cli import dual_channel_source
        host = self.root / "qaplet-cli-host.com"
        relay = self.root / "qaplet-cli-relay-retirement.com"
        host.write_bytes(b"fixture host")
        relay.write_bytes(b"fixture relay")
        artifacts = [dict(identity(path), audit={"status": "pass"}) for path in (host, relay)]
        receipt = self.root / "consumer.json"
        receipt.write_bytes(json.dumps(dict(artifacts=artifacts, producer_report=identity(self.cli))).encode())
        self.execution.update(artifacts=artifacts, consumer_report=identity(receipt), producer_report=identity(self.cli))
        binary = bytes(range(256)) * 512
        for controlled, name in ((False, "process-dual-channel"), (True, "process-read-backpressure")):
            source = dual_channel_source([str(host), "--m2-cli-emit"], controlled)
            self.add_case(name, binary + b"ENTRY\n", ["eval", "--source", source])
            row = self.execution["cases"][-1]
            Path(row["commands"][0]["stderr_log"]).write_bytes(binary)
            row["actual"]["stderr"] = row["expected"]["stderr"] = digest(binary)
            if not controlled:
                self.oracle["cases"].append(deepcopy(row))
        for released in (True, False):
            name = "relay-retirement-" + ("released" if released else "held")
            help_bytes = (self.root / "help/stdout.log").read_bytes()
            self.add_case(name, help_bytes, ["--help"], int(not released),
                          b"" if released else b"interrupt relay retained")
            row = self.execution["cases"][-1]
            row["commands"][0]["argv"][0] = str(relay)
            operations = ["relay-native-handle", "relay-return-held", "relay-native-bounded-wait"]
            if released:
                operations.extend(["relay-return-released", "relay-joined", "relay-native-handle-closed",
                                   "output-return-released"])
            observations = [dict(operation=op, value=10) for op in operations]
            trace = self.root / name / "relay-retirement.ndjson"
            trace.write_bytes(b"\n".join(json.dumps(record).encode() for record in observations))
            row.update(trace=identity(trace), observations=observations, controlled_system_fixture=True,
                       native_cleanup_complete=released, native_retention_verified=not released,
                       expected=dict(exit_code=int(not released), native_cleanup_complete=released))
        self.assertEqual(self.validate(self.execution), 10)
        for dest, src in ((-4, -3), (-3, -4)):
            swapped = deepcopy(self.execution)
            swapped["cases"][dest]["commands"][0]["argv"] = swapped["cases"][src]["commands"][0]["argv"]
            with self.assertRaises(ValueError):
                self.validate(swapped)
        for i in (-1, -2, -3):
            incomplete = deepcopy(self.execution)
            incomplete["cases"].pop(i)
            with self.assertRaises(ValueError):
                self.validate(incomplete)
        for index, field, value in ((-1, "native_cleanup_complete", True), (-2, "observations", []),
                                    (-3, "native_cleanup_complete", False)):
            changed = deepcopy(self.execution)
            changed["cases"][index][field] = value
            with self.assertRaises(ValueError):
                self.validate(changed)

    def test_preview_refuses_relocated_unchanged_commands_and_logs(self):
        for change in ("executable", "directory", "log"):
            with self.subTest(change=change):
                entered = deepcopy(self.execution)
                command = entered["cases"][2]["commands"][0]
                if change == "executable":
                    command["argv"][0] = str(self.root / "old" / "qaplet.com")
                elif change == "directory":
                    command["cwd"] = str(self.root / "old" / "unchanged")
                else:
                    output = self.root / "old.log"
                    output.write_bytes(Path(command["stdout_log"]).read_bytes())
                    command["stdout_log"] = str(output)
                with self.assertRaises(ValueError):
                    self.validate(entered)

    def test_windows_normal_inventory_respects_platform(self):
        for slot in matrix.inventory(preview=True):
            cases = slot["mandatory"]["normal"]["required_case_ids"]
            self.assertEqual("qaplet-host.m3-execfile-held" in cases, slot["os"] != "Windows")

    def test_preview_refuses_missing_node_inventory(self):
        for index in (3, 4, 5):
            current = deepcopy(self.execution)
            current["cases"].pop(index)
            current["commands"].pop(index)
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.validate(current)

    def test_preview_refuses_synchronized_loader_and_argv_substitution(self):
        for _, system, arch in matrix.TARGETS:
            with self.subTest(system=system, arch=arch):
                current = deepcopy(self.execution)
                current["host"].update(os=system, cpu=arch, execution_arch=arch)
                if system == "Windows":
                    self.assertEqual(self.validate(current), 6)
                    current["loader"]["route"] = "other"
                    with self.assertRaises(ValueError):
                        self.validate(current)
                    continue
                if system == "Darwin":
                    current["host"]["translation"] = {"sysctl.proc_translated": {"stdout": "0"},
                        "hw.optional.arm64": {"stdout": "1" if arch == "aarch64" else "0"}}
                name = f"ape-{arch}." + ("elf" if system == "Linux" else "macho")
                loader = self.root / name
                loader.write_bytes(name.encode())
                current["loader"] = dict(identity(loader), os=system, arch=arch)
                for command in current["commands"]:
                    command["argv"].insert(0, str(loader))
                # Only the published lock digest is synthetic. Exercise the real resolver and checks.
                with patch("sdk_matrix.loader_inputs", return_value={"bin/" + name: digest(name.encode())}):
                    self.assertEqual(self.validate(current), 6)
                    for key, value in (("os", "other"), ("arch", "other"), ("sha256_after", "0" * 64)):
                        changed = deepcopy(current)
                        changed["loader"][key] = value
                        with self.assertRaises(ValueError):
                            self.validate(changed)
                    if system == "Darwin":
                        translated = deepcopy(current)
                        translated["host"]["translation"]["sysctl.proc_translated"]["stdout"] = "1"
                        with self.assertRaises(ValueError):
                            self.validate(translated)
                    wrong = self.root / "other" / name
                    wrong.parent.mkdir(exist_ok=True)
                    wrong.write_bytes(loader.read_bytes())
                    current["loader"]["path"] = str(wrong)
                    for command in current["commands"]:
                        command["argv"][0] = str(wrong)
                    with self.assertRaises(ValueError):
                        self.validate(current)
                    wrong.write_bytes(b"substitute")
                    current["loader"].update(identity(wrong))
                    with self.assertRaises(ValueError):
                        self.validate(current)

    def test_old_and_preview_cannot_select_each_other(self):
        original = deepcopy(self.oracle)
        self.execution["preview"] = True
        with self.assertRaises(ValueError):
            matrix.validate_cli(self.execution, self.oracle, self.evidence)
        self.assertEqual(self.validate(self.execution), 6)
        self.assertEqual(self.oracle, original)
        self.execution["cases"] = self.execution["cases"][:3]
        self.execution["commands"] = self.execution["commands"][:3]
        self.output(b"original help\n", 1)
        with self.assertRaisesRegex(ValueError, "accepted contract oracle"):
            matrix.validate_cli(self.execution, self.oracle, self.evidence)
        self.output(OLD)
        self.assertEqual(matrix.validate_cli(self.execution, self.oracle, self.evidence), 3)
        with self.assertRaises(ValueError):
            self.validate(self.execution)

    def test_preview_rejects_altered_help_and_unchanged_contract(self):
        for index, raw in ((1, b"original help\n"), (2, b"changed\n")):
            saved = Path(self.execution["commands"][index]["stdout_log"]).read_bytes()
            self.output(raw, index)
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.validate(self.execution)
            self.output(saved, index)

    def test_delta_requires_real_inputs_outputs_exit_and_cleanup(self):
        for row in self.execution["cases"][1:]:
            if row["case_id"] == "qaplet-cli.unchanged":
                continue
            for change in ("argv", "stdin", "missing-stdin", "stdin-digest", "exit", "stdout", "stderr", "cleanup",
                           "cleanup-log", "timeout", "unlisted", "reused-log", "actual"):
                with self.subTest(case=row["case_id"], change=change), self.assertRaises(ValueError):
                    current = deepcopy(self.execution)
                    case = next(item for item in current["cases"] if item["case_id"] == row["case_id"])
                    command = case["commands"][0]
                    saved = None
                    if change == "argv":
                        command["argv"][-1] += "/"
                    elif change == "stdin-digest":
                        del case["stdin"]["sha256"]
                    elif change == "missing-stdin":
                        del case["stdin"]
                    elif change == "exit":
                        command["exit_code"] = case["expected"]["exit_code"] = 3
                    elif change == "cleanup":
                        case["native_cleanup_complete"] = False
                    elif change == "timeout":
                        command["timed_out"] = True
                    elif change == "unlisted":
                        current["commands"].remove(command)
                    elif change == "reused-log":
                        command["stderr_log"] = str(self.root / "version/stderr.log")
                    elif change == "actual":
                        case["actual"]["stdout"] = digest(b"forged")
                    else:
                        stream = "stderr" if change == "cleanup-log" else change
                        path = Path(case["stdin"]["path"] if stream == "stdin" else command[stream + "_log"])
                        saved = path.read_bytes()
                        path.write_bytes(saved + b"native cleanup incomplete" if change == "cleanup-log" else b"wrong")
                        if stream == "stdin":
                            case["stdin"] = identity(path)
                        else:
                            case["actual"][stream] = digest(path.read_bytes())
                    try:
                        self.validate(current)
                    finally:
                        if saved is not None:
                            path.write_bytes(saved)

    def test_node_module_original_and_retained_consumer_copy(self):
        self.module.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.validate(self.execution)
        self.module.write_bytes(b"// sealed fixture\n")
        saved = identity(self.module)
        external = self.root / "temporary"
        original = dict(saved, path=str(external / self.member["file"]))
        self.execution.update(scope="cli-consume", external_consumer=dict(directory=str(external),
            retained_inputs=[dict(package_member=self.member, original=original, retained=saved)]))
        with self.assertRaises(ValueError):
            self.validate(self.execution)
        for command in self.execution["commands"]:
            if command["argv"][-1].endswith("node-minimal.mjs"):
                command["argv"][-1] = str(external / "sdk/modules") + "/node-minimal.mjs"
        self.assertEqual(self.validate(self.execution), 6)
        self.module.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.validate(self.execution)

    def test_self_consistent_wrong_version_or_abi_and_tampered_original(self):
        for raw in (OLD, PREVIEW.replace(b"alpha.1", b"alpha.2"), PREVIEW.replace(b"ABI 1", b"ABI 2"),
                    PREVIEW.replace(b"\n", b"\r\n")):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                self.output(raw)
                self.validate(self.execution)
        self.output(PREVIEW)
        (self.root / "version/stdout.log").write_bytes(OLD)
        with self.assertRaises(ValueError):
            self.validate(self.execution)

    def test_version_command_and_all_other_expectations_stay_strict(self):
        for change in ("exit", "stderr", "contains", "actual", "timeout", "argv", "cleanup", "help",
                       "duplicate", "missing", "schema", "boolean-exit", "historical-cli"):
            with self.subTest(change=change), self.assertRaises(ValueError):
                current = deepcopy(self.execution)
                row, help_row = current["cases"][:2]
                command = row["commands"][0]
                if change == "exit":
                    row["expected"]["exit_code"] = command["exit_code"] = 1
                elif change == "stderr":
                    row["expected"]["stderr"] = digest(b"extra")
                elif change == "contains":
                    row["expected"]["stderr_contains"] = True
                elif change == "actual":
                    row["actual"]["stdout"] = digest(OLD)
                elif change == "timeout":
                    command["timed_out"] = True
                elif change == "argv":
                    command["argv"][-1] = "--help"
                elif change == "cleanup":
                    row["native_cleanup_complete"] = False
                elif change == "help":
                    help_row["expected"]["stdout"] = digest(PREVIEW)
                elif change == "duplicate":
                    current["cases"].append(row)
                elif change == "missing":
                    current["cases"].pop(0)
                elif change == "boolean-exit":
                    row["expected"]["exit_code"] = False
                elif change == "schema":
                    del row["expected"]
                else:
                    current["cli_artifact"]["sha256"] = digest(OLD)["sha256"]
                self.validate(current)

    def test_preview_rejects_changed_declaration_archive_before_extraction(self):
        if __package__:
            from . import runtime_preview_fixture as preview
        else:
            import runtime_preview_fixture as preview

        frozen = preview.HISTORICAL_ROOT
        (self.root / "inputs.zip").write_bytes((frozen / "inputs.zip").read_bytes())
        raw = (frozen / "declaration-inputs.zip").read_bytes()
        (self.root / "declaration-inputs.zip").write_bytes(raw + b"changed")
        checkout = self.root / "runtime-preview"
        with patch.object(preview, "HISTORICAL_ROOT", self.root):
            with self.assertRaisesRegex(ValueError, "historical declaration inputs mismatch"):
                preview.runtime_preview_tree(checkout)
        self.assertFalse(checkout.exists())

    def test_preview_joins_pinned_supply_build_and_physical_files(self):
        from types import SimpleNamespace

        if __package__:
            from . import runtime_preview_fixture as preview
        else:
            import runtime_preview_fixture as preview
        checkout = self.root / "runtime-preview"
        locked = preview.runtime_preview_tree(checkout)

        # Synthetic identities exercise the real receipt readers without claiming a native run.
        sdk_zip = self.root / "qaplet-sdk.zip"
        loader = self.root / "ape-aarch64.elf"
        sdk_zip.write_bytes(b"fixture SDK")
        loader.write_bytes(b"fixture loader")
        producer = dict(schema_version=1, report_kind="qaplet-sdk", scope="build", status="pass",
                        host={"os": "Linux"}, ci=None, controlled_probe=False, input_lock=locked.identity(),
                        sdk_recipe=dict(sha256="12" * 32, git_commit=COMMIT, working_tree_dirty=False),
                        build={"sha256": "34" * 32}, sdk={"abi_version": 1},
                        artifacts=[dict(identity(self.cli), name="qaplet")], package=identity(sdk_zip),
                        commands=[dict(exit_code=0, timed_out=False)])
        build = self.root / "build.json"
        build.write_text(json.dumps(producer), encoding="utf-8")
        args = SimpleNamespace(preview_source_commit=COMMIT, preview_supply_report=str(self.root / "alpha.json"))
        cli = digest(self.cli.read_bytes())
        supply = dict(scope="alpha-sdk-supply", source_commit=COMMIT, status="pass", supply_status="pass",
                      version="0.1.0-alpha.1", target_version="0.1.0-alpha.1", sdk_abi=1,
                      cli_version_contract=PREVIEW.decode(), input_lock=locked.identity(), producer_ci=None,
                      matrix_sha256=preview.MATRIX_SHA256,
                      preview_ready=False, release_ready=False, signed_attestation=False,
                      producer_depfiles="unproven", libc_source=locked.component("cosmocc")["libc_source"]["status"],
                      required_helper_inputs={"basis": "locked-recipe-depfiles"}, recipe_sha256="12" * 32,
                      build_sha256=identity(build)["sha256"], build_recipe_sha256="34" * 32,
                      evaluator=dict(path="release_alpha.py", sha256="78" * 32, size_bytes=123),
                      cli=cli, executables={"qaplet": cli}, sdk_archive=digest(sdk_zip.read_bytes()),
                      loader=digest(loader.read_bytes()))

        def verify(**changes):
            raw = json.dumps(dict(supply, **changes)).encode()
            Path(args.preview_supply_report).write_bytes(raw)
            args.preview_supply_sha256 = digest(raw)["sha256"]
            result = subprocess.run([sys.executable, "-B", preview.__file__, str(build), json.dumps(vars(args))],
                                    cwd=checkout, env=preview.preview_environment(),
                                    capture_output=True, timeout=30)
            if result.returncode == 2:
                raise ValueError(result.stderr.decode())
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout

        self.assertEqual(verify(), PREVIEW)
        for field, value in (("source_commit", "cd" * 20), ("sdk_abi", True), ("sdk_abi", 2),
                             ("matrix_sha256", "ab" * 32), ("cli_version_contract", OLD.decode()),
                             ("build_sha256", "ab" * 32), ("recipe_sha256", "ab" * 32),
                             ("build_recipe_sha256", "ab" * 32), ("sdk_archive", digest(b"old"))):
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify(**{field: value})
        self.cli.write_bytes(b"old CLI")
        with self.assertRaises(ValueError):
            verify()

    def test_preview_inventory_only_plans_the_current_cases(self):
        for operation, flag, code in (("inventory", [], 2), ("inventory", ["--preview-inventory"], 2),
                                      ("evaluate", ["--preview-inventory"], 1)):
            result = self.root / (operation + str(len(flag)) + ".json")
            proc = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/m2_native_matrix.py"),
                                   operation, *flag, "--report", str(result)], capture_output=True, timeout=30)
            self.assertEqual(proc.returncode, code, proc.stderr)
            report = json.loads(result.read_bytes())
            self.assertFalse(report["release_ready"])
            if operation == "inventory":
                self.assertEqual(report["status"], "blocked")
                self.assertEqual(report["coverage"], matrix.inventory(preview=bool(flag)))
            else:
                self.assertEqual(report["status"], "fail")
                self.assertIn("inventory", report["reason"])

    def test_evaluate_requires_independent_preview_pins_and_forbids_score_reuse(self):
        selection = self.root / "selection.json"
        for index, (options, reuse) in enumerate((
                (["--preview-source-commit", COMMIT], False),
                (["--preview-source-commit", COMMIT, "--preview-supply-report", str(self.root / "unused"),
                  "--preview-supply-sha256", "bc" * 32], True))):
            data = dict(schema_version=1, profile="m2-native-matrix")
            if reuse:
                data["accepted_ticket23"] = "historical"
            selection.write_text(json.dumps(data), encoding="utf-8")
            result = self.root / f"report-{index}.json"
            process = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/m2_native_matrix.py"),
                                      "evaluate", "--selection", str(selection), "--report", str(result), *options],
                                     capture_output=True, timeout=30)
            self.assertEqual(process.returncode, 1, process.stderr)
            report = json.loads(result.read_bytes())
            self.assertEqual(report["status"], "fail")
            self.assertIn("preview", report["reason"].lower())
            self.assertFalse(report["release_ready"])


if __name__ == "__main__":
    unittest.main()
