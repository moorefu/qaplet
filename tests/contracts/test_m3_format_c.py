# SPDX-License-Identifier: MIT
"""The public format Host consumes one sealed Ubuntu build on each native target."""
from contextlib import contextmanager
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


class NativeFormatCWorkflow(unittest.TestCase):
    def test_runs_external_public_host_on_every_native_supply_consumer(self):
        jobs = json.loads((ROOT / ".github/workflows/m3-acceptance.yml").read_bytes())["jobs"]
        supplier = jobs["supply"]
        self.assertEqual(supplier["runs-on"], "ubuntu-24.04")
        supply_steps = supplier["steps"]
        build = next((step for step in supply_steps if " build-format-c " in step.get("run", "")), None)
        self.assertIsNotNone(build, "the sealed Ubuntu supply must contain the public format Host")
        self.assertLess(supply_steps.index(next(step for step in supply_steps if step.get("id") == "seal")),
                        supply_steps.index(build))
        self.assertLess(supply_steps.index(build),
                        supply_steps.index(next(step for step in supply_steps if step.get("id") == "upload-supply")))
        native_steps = jobs["native"]["steps"]
        run = next((step for step in native_steps if "--lane format-c " in step.get("run", "")), None)
        self.assertIsNotNone(run)
        self.assertEqual(run["if"], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertIn("--target ${{ matrix.target }} --runner ${{ matrix.runner }}", run["run"])

class NativeFormatCReplay(unittest.TestCase):
    @contextmanager
    def case_replay(self, name, fixture_bytes, stderr=b""):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            build_dir = root / "supply/format-c"
            image = build_dir / "artifacts/qaplet-node-format-host.com"
            image.parent.mkdir(parents=True)
            image.write_bytes(b"sealed format Host")
            build = build_dir / "build.json"
            write_json(build, {})
            producer, archive = root / "supply/producer.json", root / "supply/sdk.zip"
            write_json(producer, {"status": "pass", "sdk_recipe": {"git_commit": "source", "sha256": "recipe",
                       "files": [{**identity(ROOT / "compat/matrix.json"), "path": "compat/matrix.json"}]}})
            archive.touch()
            lineage = {"source": "source", "recipe": "recipe", "sdk": "sdk"}
            handoff = root / "supply/lineage.json"
            write_json(handoff, dict(lineage, schema="qaplet-m3-ci-supply.v1", status="pass",
                                     supplier=identity(producer), archive=identity(archive),
                                     input_lock=identity(ROOT / "toolchains/qaplet.lock.json")))
            output = root / "native"
            here = output / "cases" / name
            capture = here.with_name(name + "-capture")
            capture.mkdir(parents=True)
            fixtures = {}
            for relative, data in fixture_bytes.items():
                path = here / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                fixtures[relative] = identity(path)
            logs = {}
            for stream, filename, data in (("stdin", "stdin.bin", b""), ("stderr", "stderr.log", stderr),
                                           ("stdout", "stdout.log", b"format public C: pass\n")):
                path = capture / filename
                path.write_bytes(data)
                logs[stream] = identity(path)
            command = dict(argv=[str(image), name.removeprefix("12-c-"), str(here)], cwd=str(here), exit_code=0,
                           timed_out=False, timeout_seconds=30, max_output_bytes=65536,
                           started_at="2026-01-01T00:00:00+00:00", finished_at="2026-01-01T00:00:01+00:00",
                           supervisor_reason=None, capture={"truncated": False}, pid=42,
                           stdin=logs["stdin"], stdout_log=logs["stdout"]["path"], stderr_log=logs["stderr"]["path"],
                           logs={key: logs[key] for key in ("stdout", "stderr")},
                           stdio={"stdin": "empty regular file", "stdout": "regular file", "stderr": "regular file"},
                           parent_fstat_regular=[True, True, True],
                           supervisor_cleanup=dict(complete=True, scope="owned non-breakaway Job", leader_pid=42,
                                                   retained_processes_before_cleanup=0, created_suspended=True,
                                                   assigned_before_resume=True, terminate_owned_job=True,
                                                   live_job_members_before_cleanup=[], active_processes=0))
            lane = dict(lineage, schema="qaplet-m3-ci-lane.v1", scope="format-c", target="win-x64",
                        formal_m3=False, build=identity(build), lineage=identity(handoff), ci=None,
                        evidence_directory=str(output), workspace=str(root), commands=[], host_logs={},
                        host=dict(os="Windows", cpu="x86_64", execution_arch="x86_64", execution_mode="native",
                                  kernel="10", page_size=4096),
                        loader={"status": "not_applicable", "route": "Windows PE CreateProcess"},
                        environment_removed=["QAPLET_FORMAT_HOST", "QAPLET_FORMAT_ORACLE"],
                        cases={name: dict(artifact=identity(image), command=command, fixtures=fixtures)})

            def replay(label):
                lane_path = output / "lane.json"
                selection = root / "selection.json"
                report = root / (label + ".json")
                write_json(lane_path, lane)
                write_json(selection, dict(schema="qaplet-m3-native-selection.v1", handoff=identity(handoff),
                                           native={"win-x64": {"format_c": identity(lane_path)}}))
                args = SimpleNamespace(selection=selection, report=report, path_map=[], endurance_driver=None)
                with patch("m3_format_c.verify_build", return_value=({"ci": None}, image)):
                    self.assertEqual(evaluate(args), 1)
                results = json.loads(report.read_bytes())
                return next(row["cases"] for row in results["native"] if row["target"] == "win-x64")

            yield replay, here, capture, fixtures, logs

    def test_rehashed_native_budget_fixture_cannot_use_the_original_success_marker(self):
        name = "12-c-native-byte"
        fixture_bytes = {
            "entry.mjs": (
                b"import{act}from'host:format';let e;try{await import('./one/a.js')}catch(x){e=x}"
                b"if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw Error('native metadata parent quota');"
                b"if((await import('./small.mjs')).value!==42)throw Error('native precheck recovery');act('observe');"
            ),
            "one/package.json": b'{"type":"module"}'.ljust(200000, b" "),
            "two/package.json": b'{"type":"module"}\n',
            "one/a.js": b"export const value=42;\n",
            "two/b.js": b"export const value=43;\n",
            "small.mjs": b"export const value=42;\n",
            "large.mjs": b"export const value=42".ljust(2048, b" "),
        }
        with self.case_replay(name, fixture_bytes) as (replay, here, _, fixtures, _):
            self.assertEqual(replay("canonical")["pass"], [name])
            path = here / "one/package.json"
            path.write_bytes(b"{}\n")
            fixtures["one/package.json"] = identity(path)
            substituted = replay("substituted")
            self.assertEqual(substituted["pass"], [])
            self.assertIn("reviewed sealed C source", substituted["nonpassing"][name]["reason"])

    def test_warning_drain_requires_one_typed_warning_and_the_reviewed_fixture(self):
        name = "12-c-warning-drain"
        fixture_bytes = {
            "entry.mjs": (
                b"import{act}from'host:format';import process from'node:process';"
                b"process.on('warning',()=>{Promise.resolve().then(()=>act('unsafe'));"
                b"throw Error('warning listener failure')});await import('./body.js');act('unsafe');\n"
            ),
            "body.js": b"export const value=42;\n",
            "package.json": b"{}\n",
        }
        warning = b"[MODULE_TYPELESS_PACKAGE_JSON] Warning: Reparsing ES module\n"
        with self.case_replay(name, fixture_bytes, warning) as (replay, here, capture, fixtures, logs):
            self.assertEqual(replay("typed-warning")["pass"], [name])
            path = capture / "stderr.log"
            for label, replacement in {
                "silent": b"",
                "wrong-code": warning.replace(b"MODULE_TYPELESS_PACKAGE_JSON", b"OTHER_CODE"),
                "extra-output": warning + b"unexpected diagnostic\n",
            }.items():
                with self.subTest(label=label):
                    path.write_bytes(replacement)
                    logs["stderr"].update(identity(path))
                    rejected = replay(label)
                    self.assertEqual(rejected["pass"], [])
                    self.assertIn("raw streams differ", rejected["nonpassing"][name]["reason"])

            path.write_bytes(warning)
            logs["stderr"].update(identity(path))
            body = here / "body.js"
            body.write_bytes(b"export const value=43;\n")
            fixtures["body.js"] = identity(body)
            rejected = replay("substituted-warning-body")
            self.assertEqual(rejected["pass"], [])
            self.assertIn("reviewed sealed C source", rejected["nonpassing"][name]["reason"])
