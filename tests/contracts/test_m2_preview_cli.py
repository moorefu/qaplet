# SPDX-License-Identifier: MIT
"""R1-03 changes only the version stdout of the accepted #23 CLI oracle."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import m2_native_matrix as matrix
from core_gate import Evidence
from input_lock import InputLock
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
        self.execution = dict(host={"os": "Windows"}, cli_artifact=identity(self.cli), commands=[], cases=[])
        self.add_case("version", OLD)
        self.add_case("help", b"original help\n")
        self.oracle = deepcopy(self.execution)
        self.output(PREVIEW)

    def add_case(self, name, raw):
        work = self.root / name
        work.mkdir()
        (work / "stdout.log").write_bytes(raw)
        (work / "stderr.log").write_bytes(b"")
        command = dict(argv=[str(self.cli), "--" + name], cwd=str(work), timed_out=False, exit_code=0,
                       stdout_log=str(work / "stdout.log"), stderr_log=str(work / "stderr.log"),
                       started_at="2026-12-15T00:00:00Z", finished_at="2026-12-15T00:00:01Z", timeout_seconds=30)
        actual = dict(stdout=digest(raw), stderr=digest(b""))
        self.execution["commands"].append(command)
        self.execution["cases"].append(dict(case_id="qaplet-cli." + name, required=True, status="pass",
                                            commands=[command], actual=actual, native_cleanup_complete=True,
                                            expected=dict(actual, exit_code=0, stderr_contains=False)))

    def output(self, raw):
        (self.root / "version/stdout.log").write_bytes(raw)
        for key in ("expected", "actual"):
            self.execution["cases"][0][key]["stdout"] = digest(raw)

    def validate(self, incoming):
        return matrix.validate_cli(incoming, self.oracle, self.evidence, preview_stdout=PREVIEW)

    def test_old_and_preview_cannot_select_each_other(self):
        original = deepcopy(self.oracle)
        self.execution["preview"] = True
        with self.assertRaisesRegex(ValueError, "accepted contract oracle"):
            matrix.validate_cli(self.execution, self.oracle, self.evidence)
        self.assertEqual(self.validate(self.execution), 2)
        self.assertEqual(self.oracle, original)
        self.output(OLD)
        self.assertEqual(matrix.validate_cli(self.execution, self.oracle, self.evidence), 2)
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
                row, help_row = current["cases"]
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
                    current["cases"].pop()
                elif change == "boolean-exit":
                    row["expected"]["exit_code"] = False
                elif change == "schema":
                    del row["expected"]
                else:
                    current["cli_artifact"]["sha256"] = digest(OLD)["sha256"]
                self.validate(current)

    def test_preview_joins_pinned_supply_build_and_physical_files(self):
        from types import SimpleNamespace

        # Synthetic identities exercise the real receipt readers without claiming a native run.
        locked = InputLock()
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
                      matrix_sha256=digest((ROOT / "compat/matrix.json").read_bytes())["sha256"],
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
            return matrix.preview_contract(args, producer, build, self.root, {})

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
