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

from input_lock import InputLock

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
    def case_replay(self, name, fixture_bytes, stderr=b"", target="win-x64"):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            build_dir = root / "supply/format-c"
            image = build_dir / "artifacts/qaplet-node-format-host.com"
            image.parent.mkdir(parents=True)
            image.write_bytes(b"sealed format Host")
            build = build_dir / "build.json"
            write_json(build, {})
            producer, archive = root / "supply/producer.json", root / "supply/sdk.zip"
            write_json(producer, {"input_lock": InputLock().identity(),
                                  "status": "pass", "sdk_recipe": {"git_commit": "source", "sha256": "recipe",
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
                           supervisor_reason=None, pid=42,
                           stdin=logs["stdin"], stdout_log=logs["stdout"]["path"], stderr_log=logs["stderr"]["path"],
                           logs={key: logs[key] for key in ("stdout", "stderr")},
                           stdio={"stdin": "empty regular file", "stdout": "regular file", "stderr": "regular file"},
                           parent_fstat_regular=[True, True, True],
                           supervisor_cleanup=dict(complete=True, scope="owned non-breakaway Job", leader_pid=42,
                                                   retained_processes_before_cleanup=0, created_suspended=True,
                                                   assigned_before_resume=True, terminate_owned_job=True,
                                                   live_job_members_before_cleanup=[], active_processes=0))
            system = "Windows" if target == "win-x64" else "Linux"
            loader = {"status": "not_applicable", "route": "Windows PE CreateProcess"}
            if system == "Linux":
                loader_file = root / "supply/loaders/ape-x86_64.elf"
                loader_file.parent.mkdir()
                loader_file.write_bytes(b"loader identity checked in the native runner")
                loader = dict(identity(loader_file), os=system, arch="x86_64")
                command["argv"].insert(0, str(loader_file))
                command["supervisor_cleanup"] = dict(
                    complete=True, retained_processes_before_cleanup=0, scope="owned POSIX process group",
                    group_sigkill_sent=True, escaped_sessions_claimed=False, descendants_reaped_by_runner=False,
                    live_group_members_after=0,
                )
            lane = dict(lineage, schema="qaplet-m3-ci-lane.v1", scope="format-c", target=target,
                        formal_m3=False, build=identity(build), lineage=identity(handoff), ci=None,
                        evidence_directory=str(output), workspace=str(root), commands=[], host_logs={},
                        host=dict(os=system, cpu="x86_64", execution_arch="x86_64", execution_mode="native",
                                  kernel="10", page_size=4096),
                        loader=loader,
                        environment_removed=["QAPLET_FORMAT_HOST", "QAPLET_FORMAT_ORACLE"],
                        cases={name: dict(artifact=identity(image), command=command, fixtures=fixtures)})

            def replay(label, *, lane_outcomes=False, **command_fields):
                lane_path = output / "lane.json"
                selection = root / "selection.json"
                report = root / (label + ".json")
                budget = command["max_output_bytes"]
                observed = {stream: ref["size_bytes"] for stream, ref in command["logs"].items()}
                overshoot = max(0, sum(observed.values()) - budget)
                capture_report = dict(retained_budget_bytes=budget, observed_temporary_bytes=observed,
                                      observed_overshoot_bytes=overshoot, truncated=overshoot > 0)
                selected_command = {**command, "capture": capture_report, **command_fields}
                selected_case = dict(lane["cases"][name], command=selected_command)
                write_json(lane_path, dict(lane, cases={name: selected_case}))
                write_json(selection, dict(schema="qaplet-m3-native-selection.v1", handoff=identity(handoff),
                                           native={target: {"format_c": identity(lane_path)}}))
                args = SimpleNamespace(selection=selection, report=report, path_map=[], endurance_driver=None)
                with (patch("module_format.verify_build", return_value=({"ci": None}, image)),
                      patch("m3_native_matrix.validate_loader")):
                    self.assertEqual(evaluate(args), 1)
                results = json.loads(report.read_bytes())
                row = next(row for row in results["native"] if row["target"] == target)
                return row["format_c"]["cases"] if lane_outcomes else row["cases"]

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
            self.assertEqual(replay("held-warning", lane_outcomes=True)[name]["kind"], "controlled-held-executor")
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

    def test_held_native_quota_requires_the_selected_rejection_path(self):
        name = "12-c-native-held"
        pressure = (
            b"import{mark}from'host:held-native';globalThis.heldNative=[];let full=false;"
            b"try{for(;;)heldNative.push(Buffer.alloc(1))}catch(e){if(!(e instanceof RangeError)||"
            b"e.code!=='ERR_QAPLET_LIMIT')throw e;full=true;}if(!full)throw Error('held native fixture');mark();"
        )
        fixture_bytes = {
            "entry.mjs": pressure + (
                b"let error;try{await import('./small.mjs')}catch(e){error=e}if(!(error instanceof RangeError)||"
                b"error.code!=='ERR_QAPLET_LIMIT')throw Error('recoverable import with held native');"
            ),
            "small.mjs": b"export const value=42;\n",
        }
        with self.case_replay(name, fixture_bytes) as (replay, here, _, fixtures, _):
            self.assertEqual(replay("caught")["pass"], [name])
            entry = here / "entry.mjs"
            entry.write_bytes(pressure + b"import('./small.mjs');")
            fixtures["entry.mjs"] = identity(entry)
            rejected = replay("unhandled-fixture")
            self.assertEqual(rejected["pass"], [])
            self.assertIn("reviewed sealed C source", rejected["nonpassing"][name]["reason"])

        name = "12-c-native-held-unhandled"
        fixture_bytes["entry.mjs"] = pressure + b"import('./small.mjs');"
        with self.case_replay(name, fixture_bytes) as (replay, *_):
            self.assertEqual(replay("unhandled")["pass"], [name])

    def test_controlled_warning_drains_require_posix_and_confirmed_process_retirement(self):
        fixture_bytes = {
            "entry.mjs": (
                b"import{act}from'host:format';import process from'node:process';"
                b"process.on('warning',()=>{Promise.resolve().then(()=>act('unsafe'));"
                b"throw Error('warning listener failure')});await import('./body.js');act('unsafe');\n"
            ),
            "body.js": b"export const value=42;\n",
            "package.json": b"{}\n",
        }
        for tail in ("deadline", "error", "stop"):
            name = "12-c-warning-drain-" + tail
            with self.subTest(case=name):
                with self.case_replay(name, fixture_bytes, target="linux-x64") as (replay, _, _, _, logs):
                    self.assertEqual(replay("actual-pipe")["pass"], [name])
                    rejected = replay("retained-process", supervisor_cleanup={
                        "complete": True, "retained_processes_before_cleanup": 1,
                    })
                    self.assertEqual(rejected["pass"], [])
                    self.assertIn("retained processes", rejected["nonpassing"][name]["reason"])
                    extra_stream = replay("extra-stream", logs=logs)
                    self.assertEqual(extra_stream["pass"], [])
                    self.assertIn("raw stream inventory", extra_stream["nonpassing"][name]["reason"])

                with self.case_replay(name, fixture_bytes) as (replay, *_):
                    windows = replay("unsupported-windows-pipe")
                    self.assertNotIn(name, windows["not_run"])
                    self.assertEqual(windows["pass"], [])
                    raw = replay("windows-lane-scope", lane_outcomes=True)[name]
                    self.assertEqual(raw["status"], "not_run")
                    self.assertEqual(raw["kind"], "controlled-posix-pipe")
