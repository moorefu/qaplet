# SPDX-License-Identifier: MIT
"""Replay one native package-external Path/URL C lane from its originals."""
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


SNAPSHOT = (b"Path/URL snapshot: engine_current=100 engine_peak=300 native_current=200 "
            b"native_peak=400 heap_limit=67108864 native_limit=16777216\n")
RETIREMENT = b"Path/URL public ownership and quiescent retirement: pass\n"


class PathUrlCReplayContract(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        supply = self.root / "supply"
        build_dir = supply / "path-url-c"
        self.artifact = build_dir / "artifacts/qaplet-node-path-url.com"
        self.artifact.parent.mkdir(parents=True)
        self.artifact.write_bytes(b"audited portable host")
        build = build_dir / "build.json"
        write_json(build, {})
        producer = supply / "producer.json"
        write_json(producer, {"status": "pass", "sdk_recipe": {"git_commit": "source", "sha256": "recipe",
                   "files": [{**identity(ROOT / "compat/matrix.json"), "path": "compat/matrix.json"}]}})
        archive = supply / "sdk.zip"
        archive.touch()
        self.handoff = supply / "lineage.json"
        lineage = {"source": "source", "recipe": "recipe", "sdk": "sdk"}
        write_json(self.handoff, dict(lineage, schema="qaplet-m3-ci-supply.v1", status="pass",
                                     supplier=identity(producer), archive=identity(archive),
                                     input_lock=identity(ROOT / "toolchains/qaplet.lock.json")))
        self.output = self.root / "native"
        self.lane = dict(lineage, schema="qaplet-m3-ci-lane.v1", scope="path-url-c", target="win-x64",
                         formal_m3=False, build=identity(build), lineage=identity(self.handoff), ci=None,
                         evidence_directory=str(self.output), workspace=str(self.root), commands=[], host_logs={},
                         host=dict(os="Windows", cpu="x86_64", execution_arch="x86_64", execution_mode="native",
                                   kernel="10", page_size=4096),
                         loader={"status": "not_applicable", "route": "Windows PE CreateProcess"}, cases={})
        self.fixtures = {}
        for mode in ("limits", "stop"):
            member = f"sdk/node-path-url/host-{mode}.mjs"
            fixture = build_dir / "inputs" / member
            fixture.parent.mkdir(parents=True, exist_ok=True)
            fixture.write_bytes(f"sealed {mode} fixture".encode())
            self.fixtures[member] = fixture
            case_dir = self.output / "cases" / ("08-c-" + mode)
            case_dir.mkdir(parents=True)
            raw = {}
            for stream, name, content in (("stdin", "stdin.bin", b""), ("stderr", "stderr.log", b""),
                                          ("stdout", "stdout.log", SNAPSHOT + RETIREMENT)):
                capture = case_dir / name
                capture.write_bytes(content)
                raw[stream] = identity(capture)
            command = dict(argv=[str(self.artifact), "--" + mode, str(fixture)], cwd=str(case_dir),
                           stdio="actual regular files", timeout_seconds=30, exit_code=0, timed_out=False,
                           started_at="2026-01-01T00:00:00+00:00", finished_at="2026-01-01T00:00:01+00:00",
                           stdin=raw["stdin"], stdout_log=raw["stdout"]["path"], stderr_log=raw["stderr"]["path"])
            self.lane["cases"][case_dir.name] = dict(kind="ordinary", command=command, raw=raw,
                                                     artifact=identity(self.artifact), fixture=identity(fixture))

    def replay(self):
        lane = self.output / "lane.json"
        selection = self.root / "selection.json"
        write_json(lane, self.lane)
        write_json(selection, dict(schema="qaplet-m3-native-selection.v1", handoff=identity(self.handoff),
                                   native={"win-x64": {"path_url_c": identity(lane)}}))
        report = self.root / f"matrix-{len(list(self.root.glob('matrix-*.json')))}.json"
        build = ({"ci": None}, {"qaplet-node-path-url": self.artifact}, self.fixtures)
        options = SimpleNamespace(selection=selection, report=report, path_map=[], endurance_driver=None)
        with patch("m3_path_url_c.verify_build", return_value=build):
            self.assertEqual(evaluate(options), 1)
        matrix = json.loads(report.read_bytes())
        return next(row for row in matrix["native"] if row["target"] == "win-x64")

    def test_missing_raw_stream_never_credits_the_case(self):
        Path(self.lane["cases"]["08-c-stop"]["raw"]["stdout"]["path"]).unlink()
        row = self.replay()
        self.assertEqual(row["cases"]["pass"], ["08-c-limits"])
        self.assertEqual(row["cases"]["nonpassing"]["08-c-stop"]["status"], "fail")
        self.assertIn("08-c-native", row["cases"]["not_run"])
        self.assertIn("08-c-heap", row["cases"]["not_run"])


    def test_wrong_audited_image_bytes_fail_independently(self):
        self.artifact.write_bytes(b"substituted portable host")
        row = self.replay()
        self.assertEqual(row["cases"]["pass"], [])
        self.assertEqual(set(row["cases"]["nonpassing"]), {"08-c-limits", "08-c-stop"})

    def test_marker_alone_cannot_claim_public_ownership(self):
        case = self.lane["cases"]["08-c-stop"]
        capture = Path(case["raw"]["stdout"]["path"])
        capture.write_bytes(RETIREMENT)
        case["raw"]["stdout"] = identity(capture)
        row = self.replay()
        self.assertEqual(row["cases"]["pass"], ["08-c-limits"])
        self.assertIn("public snapshot", row["cases"]["nonpassing"]["08-c-stop"]["reason"])

    def test_command_and_case_scope_must_match_the_fixed_public_mode(self):
        case = self.lane["cases"]["08-c-stop"]
        case["command"]["argv"][1] = "--heap"
        row = self.replay()
        self.assertEqual(row["cases"]["pass"], ["08-c-limits"])
        self.assertIn("invocation", row["cases"]["nonpassing"]["08-c-stop"]["reason"])
        self.lane["cases"]["08-c-heap"] = self.lane["cases"].pop("08-c-stop")
        row = self.replay()
        self.assertEqual(row["cases"]["pass"], [])
        self.assertIn("Unknown ordinary", row["path_url_c"]["error"])
        self.assertIn("08-c-heap", row["cases"]["not_run"])
