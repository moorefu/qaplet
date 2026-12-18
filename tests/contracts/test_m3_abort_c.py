# SPDX-License-Identifier: MIT
"""Replay separate ordinary and engine Abort C evidence through the native matrix."""
from dataclasses import replace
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

import m3_abort_c
import m3_abort_engine_c
from m3_native_matrix import TARGETS, catalog, evaluate
from workflow_support import identity, write_json


BUDGET = "06-event-target-public-budget"
STOP = "06-stop-no-listeners"
TIMEOUT = "06-timeout-public-owner"
MEMORY = "06-real-engine-memory-first-cause"
RETENTION = "06-controlled-engine-retention"
MARKER = b"Node Abort public resources: per-object/shared limits, intrinsic errors, owner delivery and retired cleanup: pass\n"


class AbortCBuildContract(unittest.TestCase):
    def test_extra_unit_build_uses_the_declared_flags_and_link_order(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            sdk = root / 'sdk'
            archive = sdk / 'lib/libqaplet.a'
            archive.parent.mkdir(parents=True)
            archive.write_bytes(b'sealed library')
            spec = m3_abort_engine_c.SPEC
            host = m3_abort_engine_c.GC_HOST
            spec = replace(spec, hosts={host: spec.hosts[host]}, compile_defines={host: ('-DTEST_DEFINE',)})
            units = ('host-node-abort.c', 'host-node-abort-gc.c')
            for unit in units:
                (sdk / unit).write_bytes(b'public source')
            commands, links = [], []
            report = {'artifacts': []}
            args = SimpleNamespace(compile_timeout=30, helper_source_cache=root, controlled_probe=False)
            with (patch('m3_format_c.build_command', side_effect=lambda *call: commands.append(call[3])),
                  patch('m3_format_c.link_portable', side_effect=lambda *call, **kw: links.append(call[6])),
                  patch('m3_format_c.publish_ape'), patch('m3_format_c.audit'), patch('ape_helpers.source_cache')):
                m3_abort_c.compile_consumer(args, report, root, root, {}, sdk, root / 'work', root, spec=spec)
            objects = [root / 'work' / host / name for name in ('host.o', 'host-node-abort-gc.o')]
            self.assertEqual(commands, [
                [root / 'bin/cosmocc', '-Os', '-D_GNU_SOURCE', '-DTEST_DEFINE', '-I' + str(sdk / 'include'),
                 '-c', sdk / unit, '-o', obj]
                for unit, obj in zip(units, objects, strict=True)
            ])
            self.assertEqual(links, [[*objects, archive]])
            consumer, = report[spec.consumers]
            self.assertEqual(consumer['extra_sources'], [identity(sdk / units[1])])


class AbortCReplayContract(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        supply = self.root / "supply"
        build = supply / "abort-c/build.json"
        self.build = build
        self.host = build.parent / "artifacts/qaplet-node-abort.com"
        self.host.parent.mkdir(parents=True)
        self.host.write_bytes(b"audited host")
        write_json(build, {})
        supplier = supply / "producer.json"
        write_json(supplier, {"input_lock": InputLock().identity(),
                              "status": "pass", "sdk_recipe": {"git_commit": "source", "sha256": "recipe",
                   "files": [{**identity(ROOT / "compat/matrix.json"), "path": "compat/matrix.json"}]}})
        archive = supply / "sdk.zip"
        archive.touch()
        self.handoff = supply / "lineage.json"
        lineage = {"source": "source", "recipe": "recipe", "sdk": "sdk"}
        write_json(self.handoff, dict(lineage, schema="qaplet-m3-ci-supply.v1", status="pass",
                                     supplier=identity(supplier), archive=identity(archive),
                                     input_lock=identity(ROOT / "toolchains/qaplet.lock.json")))
        self.output = self.root / "native"
        self.lane = dict(lineage, schema="qaplet-m3-ci-lane.v1", scope="abort-c", target="win-x64",
                         formal_m3=False, build=identity(build), lineage=identity(self.handoff),
                         ci=None, evidence_directory=str(self.output), workspace=str(self.root),
                         commands=[], host_logs={}, cases={},
                         host=dict(os="Windows", cpu="x86_64", execution_arch="x86_64", execution_mode="native",
                                   kernel="10", page_size=4096),
                         loader={"status": "not_applicable", "route": "Windows PE CreateProcess"})
        self.artifacts = {"qaplet-node-abort": self.host}
        self.fixtures = {}
        self.add_case(BUDGET, "listener-budget.mjs", [])
        self.add_case(STOP, "stop-host.mjs", ["stop"])

    def add_case(self, name, fixture_name, mode, kind="ordinary", host=None):
        host = host or self.host
        key = f"sdk/node-abort/{fixture_name}"
        fixture = self.build.parent / "inputs" / key
        fixture.parent.mkdir(parents=True, exist_ok=True)
        fixture.write_bytes(f"sealed {fixture_name}".encode())
        self.fixtures[key] = fixture
        case_dir = self.output / "cases" / name
        case_dir.mkdir(parents=True)
        captures = {}
        for stream, filename, contents in (("stdin", "stdin.bin", b""), ("stdout", "stdout.log", MARKER),
                                           ("stderr", "stderr.log", b"")):
            capture = case_dir / filename
            capture.write_bytes(contents)
            captures[stream] = identity(capture)
        command = dict(argv=[str(host), str(fixture), *mode], cwd=str(case_dir),
                       stdio="actual regular files", timeout_seconds=30, exit_code=0, timed_out=False,
                       started_at="2026-01-01T00:00:00+00:00", finished_at="2026-01-01T00:00:01+00:00",
                       stdin=captures["stdin"], stdout_log=captures["stdout"]["path"],
                       stderr_log=captures["stderr"]["path"])
        self.lane["cases"][name] = dict(kind=kind, artifact=identity(host), fixture=identity(fixture),
                                        command=command, raw=captures)

    def select_engine_lane(self):
        self.build = self.handoff.parent / "abort-engine-c/build.json"
        self.host = self.build.parent / "artifacts/qaplet-node-abort.com"
        self.host.parent.mkdir(parents=True)
        self.host.write_bytes(b"audited standalone public Host")
        write_json(self.build, {})
        self.gc_host = self.host.with_name("qaplet-node-abort-gc.com")
        self.gc_host.write_bytes(b"audited wrapped GC Host")
        self.artifacts = {"qaplet-node-abort": self.host, "qaplet-node-abort-gc": self.gc_host}
        self.fixtures.clear()
        self.lane.update(scope="abort-engine-c", build=identity(self.build), cases={})

    def replay(self, verify=True):
        lane = self.output / "lane.json"
        selection = self.root / "selection.json"
        report = self.root / f"matrix-{len(list(self.root.glob('matrix-*.json')))}.json"
        write_json(lane, self.lane)
        write_json(selection, dict(schema="qaplet-m3-native-selection.v1", handoff=identity(self.handoff),
                                   native={"win-x64": {self.lane["scope"].replace("-", "_"): identity(lane)}}))
        options = SimpleNamespace(selection=selection, report=report, path_map=[], endurance_driver=None)
        build = ({"ci": None}, self.artifacts, self.fixtures)
        if verify:
            with patch("m3_" + self.lane["scope"].replace("-", "_") + ".verify_build", return_value=build):
                self.assertEqual(evaluate(options), 1)
        else:
            self.assertEqual(evaluate(options), 1)
        matrix = json.loads(report.read_bytes())
        self.assertEqual(matrix["status"], "incomplete")
        return next(row for row in matrix["native"] if row["target"] == "win-x64")

    def test_incomplete_build_is_visible_without_case_credit(self):
        row = self.replay(verify=False)
        self.assertIn("error", row["abort_c"])
        self.assertIn(BUDGET, row["cases"]["not_run"])

    def test_ordinary_evidence_does_not_fill_unobserved_cases(self):
        result = self.replay()["cases"]
        self.assertEqual(set(result["pass"]), {BUDGET, STOP})
        self.assertTrue({TIMEOUT, MEMORY, RETENTION} <= set(result["not_run"]))

    def test_success_suffix_does_not_hide_a_changed_capture(self):
        case = self.lane["cases"][STOP]
        capture = Path(case["raw"]["stdout"]["path"])
        capture.write_bytes(b"unexplained product output\n" + MARKER)
        case["raw"]["stdout"] = identity(capture)
        row = self.replay()
        self.assertEqual(row["cases"]["pass"], [BUDGET])
        self.assertIn("stdout", row["cases"]["nonpassing"][STOP]["reason"])

    def test_switching_stop_argument_to_failed_is_rejected(self):
        self.lane["cases"][STOP]["command"]["argv"][-1] = "failed"
        row = self.replay()
        self.assertEqual(row["cases"]["pass"], [BUDGET])
        self.assertIn("invocation", row["cases"]["nonpassing"][STOP]["reason"])

    def test_deliberate_memory_pressure_cannot_enter_the_ordinary_lane(self):
        self.lane["cases"][MEMORY] = self.lane["cases"].pop(STOP)
        row = self.replay()
        self.assertEqual(row["cases"]["pass"], [])
        self.assertIn(MEMORY, row["cases"]["not_run"])
        self.assertIn("Unknown ordinary", row["abort_c"]["error"])

    def test_actual_engine_memory_pressure_has_a_distinct_scope(self):
        self.select_engine_lane()
        self.add_case(MEMORY, "failed-host.mjs", ["failed"], "controlled-engine-memory")
        row = self.replay()
        self.assertEqual(row["cases"]["pass"], [MEMORY])
        self.assertEqual(row["abort_engine_c"]["controlled"][MEMORY]["kind"], "controlled-engine-memory")
        self.assertIn(RETENTION, row["cases"]["not_run"])
        self.lane["cases"][MEMORY]["kind"] = "ordinary"
        row = self.replay()
        self.assertIn("scope", row["cases"]["nonpassing"][MEMORY]["reason"])

    def test_gc_retention_requires_the_separately_wrapped_image(self):
        self.select_engine_lane()
        self.add_case(RETENTION, "retention-probe.mjs", ["retention"], "controlled-engine-gc", self.gc_host)
        row = self.replay()
        self.assertEqual(row["cases"]["pass"], [RETENTION])
        self.assertIn(MEMORY, row["cases"]["not_run"])
        self.assertEqual(row["abort_engine_c"]["controlled"][RETENTION]["kind"], "controlled-engine-gc")
        case = self.lane["cases"][RETENTION]
        case["artifact"] = identity(self.host)
        case["command"]["argv"][0] = str(self.host)
        row = self.replay()
        self.assertIn("Unexpected checkpoint original path", row["cases"]["nonpassing"][RETENTION]["reason"])

    def test_engine_contracts_have_explicit_native_applicability(self):
        cases = catalog()["cases"]
        for name, mode, kind in ((MEMORY, "failed", "controlled-engine-memory"),
                                  (RETENTION, "retention", "controlled-engine-gc")):
            with self.subTest(name=name):
                self.assertEqual(set(cases[name]["applicable"]), set(TARGETS))
                self.assertIsNone(cases[name]["route"])
                self.assertEqual(cases[name]["c_route"], {"lane": "abort_engine_c", "modes": [mode], "kind": kind})

    def test_workflow_builds_on_ubuntu_and_runs_every_native_target(self):
        jobs = json.loads((ROOT / ".github/workflows/m3-acceptance.yml").read_bytes())["jobs"]
        supplier = jobs["supply"]
        steps = supplier["steps"]
        for lane in ("abort-c", "abort-engine-c"):
            with self.subTest(lane=lane):
                build, = [step for step in steps if f" build-{lane} " in step.get("run", "")]
                self.assertEqual(supplier["runs-on"], "ubuntu-24.04")
                seal = next(step for step in steps if step.get("id") == "seal")
                upload = next(step for step in steps if step.get("id") == "upload-supply")
                self.assertLess(steps.index(seal), steps.index(build))
                self.assertLess(steps.index(build), steps.index(upload))
                self.assertEqual(build["if"], ("${{ !cancelled() && steps.seal.outcome == 'success' && (needs.m3-plan.outputs.m3_mode != 'targeted') }}" if lane == "abort-c" else
                                      "${{ !cancelled() && steps.seal.outcome == 'success' && (needs.m3-plan.outputs.m3_mode != 'targeted' || contains(needs.m3-plan.outputs.m3_groups, 'engine')) }}"))
                self.assertEqual(build["run"], f"python scripts/m3_ci.py build-{lane} "
                                 "--supply out/m3-ci/supply --commit ${{ github.sha }}")
                run, = [step for step in jobs["native"]["steps"] if f" --lane {lane} " in step.get("run", "")]
                self.assertEqual(run["if"], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
                self.assertEqual(run["run"], f"python scripts/m3_ci.py run --lane {lane} "
                                 "--supply out/m3-ci/supply --commit ${{ github.sha }} --target ${{ matrix.target }} "
                                 "--runner ${{ matrix.runner }} --output out/m3-ci/results/" + lane)


if __name__ == "__main__":
    unittest.main()
