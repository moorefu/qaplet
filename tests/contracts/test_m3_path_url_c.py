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

from input_lock import InputLock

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
        write_json(producer, {"input_lock": InputLock().identity(),
                              "status": "pass", "sdk_recipe": {"git_commit": "source", "sha256": "recipe",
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
            self.add_case(mode, self.artifact, "ordinary", b"67108864")

    def add_case(self, mode, artifact, kind, heap_limit):
        member = f"sdk/node-path-url/host-{mode}.mjs"
        fixture = self.artifact.parent.parent / "inputs" / member
        fixture.parent.mkdir(parents=True, exist_ok=True)
        fixture.write_bytes(f"sealed {mode} fixture".encode())
        self.fixtures[member] = fixture
        directory = self.output / "cases" / f"08-c-{mode}"
        directory.mkdir(parents=True)
        raw = {}
        stdout = SNAPSHOT.replace(b"67108864", heap_limit) + RETIREMENT
        for stream, name, content in (("stdin", "stdin.bin", b""), ("stdout", "stdout.log", stdout),
                                      ("stderr", "stderr.log", b"")):
            capture = directory / name
            capture.write_bytes(content)
            raw[stream] = identity(capture)
        command = dict(argv=[str(artifact), "--" + mode, str(fixture)], cwd=str(directory),
                       stdio="actual regular files", timeout_seconds=30, exit_code=0, timed_out=False,
                       started_at="2026-01-01T00:00:00+00:00", finished_at="2026-01-01T00:00:01+00:00",
                       stdin=raw["stdin"], stdout_log=raw["stdout"]["path"], stderr_log=raw["stderr"]["path"])
        self.lane["cases"][directory.name] = dict(kind=kind, command=command, raw=raw,
                                                  artifact=identity(artifact), fixture=identity(fixture))

    def replay(self, *, key="path_url_c", verifier="m3_path_url_c.verify_build", gc_artifact=None):
        lane = self.output / "lane.json"
        selection = self.root / "selection.json"
        write_json(lane, self.lane)
        write_json(selection, dict(schema="qaplet-m3-native-selection.v1", handoff=identity(self.handoff),
                                   native={"win-x64": {key: identity(lane)}}))
        report = self.root / f"matrix-{len(list(self.root.glob('matrix-*.json')))}.json"
        artifacts = {"qaplet-node-path-url": self.artifact}
        if gc_artifact is not None:
            artifacts["qaplet-node-path-url-gc"] = gc_artifact
        build = ({"ci": None}, artifacts, self.fixtures)
        options = SimpleNamespace(selection=selection, report=report, path_map=[], endurance_driver=None)
        with patch(verifier, return_value=build):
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


    def test_heap_and_gc_require_exact_distinct_engine_routes(self):
        gc_artifact = self.artifact.with_name("qaplet-node-path-url-gc.com")
        gc_artifact.write_bytes(b"audited wrapped host")
        self.lane["scope"] = "path-url-engine-c"
        self.lane["cases"] = {}
        for mode, artifact, kind, heap_limit in (
            ("precheck-heap", self.artifact, "controlled-engine-pressure", b"12582912"),
            ("heap", self.artifact, "controlled-engine-pressure", b"12582912"),
            ("gc", gc_artifact, "controlled-engine-gc", b"67108864"),
        ):
            self.add_case(mode, artifact, kind, heap_limit)

        def replay_engine():
            return self.replay(key="path_url_engine_c", verifier="m3_checkpoint_c.verify_build",
                               gc_artifact=gc_artifact)["cases"]

        self.assertCountEqual(replay_engine()["pass"], ["08-c-precheck-heap", "08-c-heap", "08-c-gc"])
        precheck = self.lane["cases"]["08-c-precheck-heap"]
        precheck["kind"] = "ordinary"
        heap = self.lane["cases"]["08-c-heap"]
        stdout = Path(heap["raw"]["stdout"]["path"])
        stdout.write_bytes(SNAPSHOT + RETIREMENT)
        heap["raw"]["stdout"] = identity(stdout)
        gc = self.lane["cases"]["08-c-gc"]
        gc["artifact"] = identity(self.artifact)
        gc["command"]["argv"][0] = str(self.artifact)
        cases = replay_engine()
        self.assertEqual(cases["pass"], [])
        for case_id, reason in (("08-c-precheck-heap", "scope"), ("08-c-heap", "heap budget"),
                                ("08-c-gc", "original path")):
            self.assertIn(reason, cases["nonpassing"][case_id]["reason"])
