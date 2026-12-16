# SPDX-License-Identifier: MIT
"""The preview extends C9 coverage without changing the three historical targets."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


class DarwinPreview(unittest.TestCase):
    @unittest.skipIf(sys.platform == "win32", "requires POSIX execute bits")
    def test_transport_permissions_are_restored_only_for_the_darwin_owner(self):
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            from sdk_m2_cycles import prepare_cycle_artifact
        with tempfile.TemporaryDirectory() as d:
            ape = Path(d) / "cycles.com"
            ape.write_bytes(b"supplied artifact")
            ape.chmod(0o640)
            prepare_cycle_artifact(ape, "Linux")
            self.assertEqual(ape.stat().st_mode & 0o777, 0o640)
            prepare_cycle_artifact(ape, "Darwin")
            self.assertEqual(ape.stat().st_mode & 0o777, 0o740)
            self.assertEqual(ape.read_bytes(), b"supplied artifact")
            with patch("os.access", return_value=False), self.assertRaisesRegex(ValueError, "not executable"):
                prepare_cycle_artifact(ape, "Darwin")

    @staticmethod
    def fixture(checkout):
        from sdk_m2_cycles import cycle_sources
        artifact = dict(size_bytes=1, sha256="a" * 64, audit={"status": "pass"}, path="/build/qaplet-m2-cycles.com")
        return dict(external_directory="/work", artifacts=[artifact], native_toolchain={"tree": "/compiler"},
                    packing=[{"repacked_output": dict(artifact, path="/build/qaplet-m2-cycles.com"), "original_packer_output": artifact}],
                    commands=[dict(cwd="/build", exit_code=0, timed_out=False, argv=[
                        "/compiler/bin/cosmocc", "-Os", "-D_GNU_SOURCE", "-I/work/sdk/include", "-I/work/sdk",
                        "-ffile-prefix-map=/work=external", "-c", "/work/sdk/cycles.c", "-o", "/build/cycles.o"]),
                        dict(cwd="/build", exit_code=0, timed_out=False, argv=[
                            "/compiler/bin/cosmocc", "-Os", "-Wl,-z,max-page-size=65536", "-Wl,-Map=%.map",
                            "/build/cycles.o", "/work/sdk/lib/libqaplet.a", "-lm", "-lpthread", "-o", "/build/qaplet-m2-cycles.com"])],
                    compiler_inputs=[dict(original=dict(src, path="/work/" + key), retained=src)
                                     for key, src in cycle_sources(checkout).items()])

    def test_old_and_new_cycles_are_bound_to_their_product_and_external_directory(self):
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]), tempfile.TemporaryDirectory() as d:
            from sdk_m2_cycles import verify_cycle_sources
            old = Path(d)
            (old / "tests/native").mkdir(parents=True)
            (old / "tests/native/sdk_m2_cycles.c").write_bytes(b"historical source")
            for checkout, other in ((old, ROOT), (ROOT, old)):
                supplied = self.fixture(checkout)
                verify_cycle_sources(supplied, checkout)
                with self.assertRaises(ValueError):
                    verify_cycle_sources(supplied, other)
            for row in supplied["compiler_inputs"]:
                with patch.dict(row["original"], path="/other/sdk/" + Path(row["original"]["path"]).name), self.assertRaises(ValueError):
                    verify_cycle_sources(supplied, ROOT)
            for cmd in supplied["commands"]:
                for change in (dict(exit_code=1), dict(timed_out=True), dict(argv=cmd["argv"] + ["-O3"])):
                    with patch.dict(cmd, change), self.assertRaises(ValueError):
                        verify_cycle_sources(supplied, ROOT)
            supplied["commands"][0]["argv"][-3] = "/other/sdk/cycles.c"
            with self.assertRaises(ValueError):
                verify_cycle_sources(supplied, ROOT)

    def test_darwin_observer_is_required_and_bound_to_the_frozen_baseline(self):
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            from m2_native_matrix import validate_cycle
            from types import SimpleNamespace
            fixture = self.fixture(ROOT)
            from sdk_node_endurance import DARWIN_RESOURCE_SOURCE
        ready = dict(type="ready", process_id=3, owner_thread_id=2**33 + 43, mode="lifecycle",
                     requested=100, completed=0, elapsed_ms=0, helper_limit=4, failed=0, created=0,
                     runtime_instances=0, closed=0, quiescent=0, destroyed=0,
                     fixture_protocol_version=9, observer_identity_verified=True, observer_resolutions=0,
                     baseline_keepalive_tokens=0, quiescent_helpers=0, quiescent_workers=0,
                     quiescent_keepalive_tokens=0, os_resource_source=DARWIN_RESOURCE_SOURCE,
                     os_handles_before=5, os_threads_before=1)
        frozen = dict(ready, type="os-baseline", os_handles_before=6, os_threads_before=2,
                      os_initial_handles=5, os_initial_threads=1, warmup_instances=3)
        last = dict(frozen, type="progress", completed=100, runtime_instances=100, failed=0,
                    native_cleanup_complete=True, baseline_checks=100, created=100, closed=100,
                    quiescent=100, destroyed=100)
        final = dict(last, type="final", os_handles_after=5, os_threads_after=1)

        def replay(mistake=None):
            import hashlib
            data = b"".join(json.dumps(row).encode() + b"\n" for row in (ready, frozen, last, final))
            fixture.update(status="pass", report_kind="qaplet-m2-cycles", scope="build", sdk={}, sdk_recipe={})
            directory = "/run/evidence/11111111-1111-4111-8111-111111111111"
            command = dict(cwd=directory + "/lifecycle", stdout_log=directory + "/lifecycle.stdout.log",
                           stderr_log=directory + "/lifecycle.stderr.log", exit_code=0, timed_out=False)
            loader = dict(path="/loaders/ape-aarch64.macho", os="Darwin", arch="aarch64",
                          sha256=hashlib.sha256(b"").hexdigest(), size_bytes=0)
            command["argv"] = [loader["path"], fixture["artifacts"][0]["path"], "--lifecycle", "100"]
            if mistake in ("loader", "ape", "mode", "count"):
                command["argv"][("loader", "ape", "mode", "count").index(mistake)] = "/other"
            if mistake == "missing-argv":
                del command["argv"]
            case = dict(case_id="m2-lifecycle", artifact=fixture["artifacts"][0], command=command, observations=final,
                        status="pass", required=True)
            if mistake in ("fail", "skip", "not_run", "timeout", "cancelled"):
                case["status"] = mistake
            if mistake in ("optional", "non-boolean"):
                case["required"] = False if mistake == "optional" else 1
            if mistake in ("status", "required"):
                del case[mistake]
            if mistake == "second-command":
                case["commands"] = [dict(command, exit_code=1)]
            if mistake != "missing":
                case["progress"] = dict(path=command["cwd"] + "/cycles-progress.ndjson", size_bytes=len(data),
                                        sha256=hashlib.sha256(data).hexdigest())
            if mistake == "alias":
                command["stdout_log"] = case["progress"]["path"]
            probes, translation, logs = [], {}, {}
            for key, output in (("sysctl.proc_translated", "0\n"), ("hw.optional.arm64", "1\n")):
                translation[key] = dict(stdout=output, stderr="", exit_code=0)
                stdout, stderr = [directory + "/" + key + "." + channel + ".log" for channel in ("stdout", "stderr")]
                probes.append(dict(argv=["/usr/sbin/sysctl", "-n", key], cwd="/run", exit_code=0,
                                   timed_out=False, stdout_log=stdout, stderr_log=stderr))
                logs[stdout] = output.encode()
                logs[stderr] = b""
            if mistake == "probe":
                probes[0]["argv"][-1] = "hw.optional.arm64"
            if mistake == "probe-log":
                logs[stdout] = b"0\n"
            commands = probes if mistake == "unrecorded" else [*probes, command]
            if mistake == "conflict":
                commands.append(dict(command, exit_code=1, timed_out=True))
            host = dict(os="Darwin", execution_arch="aarch64", translation=translation)
            incoming = dict(status="fail" if mistake == "failed-run" else "pass", scope="run",
                            report_kind="qaplet-m2-cycles", cases=[case], host=host, loader=loader, commands=commands,
                            fixture_producer="fixture", report_id=Path(directory).name)

            def read(p):
                if p == directory + "/lifecycle.stdout.log":
                    if mistake == "missing-stdout":
                        raise FileNotFoundError(p)
                    return b"conflict" if mistake == "stdout" else data
                return data if p == case.get("progress") else logs.get(str(p), b"")

            evidence = SimpleNamespace(json=lambda _: fixture, read=read,
                                       resolve=lambda p: Path(directory if mistake == "same-file" else p))
            with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
                validate_cycle(incoming, fixture, evidence, "lifecycle", 100)

        replay()
        with self.assertRaises(FileNotFoundError):
            replay("missing-stdout")
        for mistake in ("missing", "stdout", "alias", "same-file", "missing-argv", "unrecorded",
                        "loader", "ape", "mode", "count", "conflict", "probe", "probe-log", "fail", "skip",
                        "not_run", "timeout", "cancelled", "optional", "non-boolean", "status", "required",
                        "second-command", "failed-run"):
            with self.subTest(mistake=mistake), self.assertRaises(ValueError):
                replay(mistake)
        for row, key, value in ((ready, "os_resource_source", "not_measured"),
                                (frozen, "os_initial_handles", 99), (last, "os_initial_threads", 4),
                                (frozen, "completed", 1), (frozen, "failed", 1), (ready, "failed", 1),
                                (frozen, "os_resource_source", "/proc/self/fd+/proc/self/task"),
                                (last, "owner_thread_id", 43), (last, "os_threads_before", 3),
                                (last, "observer_identity_verified", False), (last, "observer_resolutions", 1),
                                (final, "os_handles_after", 7), (final, "os_threads_after", 3),
                                (final, "os_handles_after", 0), (final, "os_initial_handles", 4),
                                (frozen, "type", "progress"), (ready, "os_threads_before", 0)):
            with self.subTest(key=key), patch.dict(row, {key: value}), self.assertRaises(ValueError):
                replay()

    def test_darwin_supplement_uses_the_same_native_job_and_supply(self):
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            import m3_ci
        jobs = json.loads((ROOT / ".github/workflows/m3-acceptance.yml").read_bytes())["jobs"]
        native = jobs["native"]
        steps = native["steps"]
        supplement, = [s for s in steps if "--lane m2-darwin-c9 " in s.get("run", "")]
        original, = [s for s in steps if "--lane m2-c9 " in s.get("run", "")]
        self.assertEqual(supplement["run"], original["run"].replace("m2-c9", "m2-darwin-c9"))
        self.assertEqual(supplement["if"], "${{ !cancelled() && steps.download-supply.outcome == 'success' && "
                         "(matrix.target == 'darwin-x64' || matrix.target == 'darwin-arm64') }}")
        self.assertNotIn("continue-on-error", supplement)
        self.assertEqual(m3_ci.CYCLE_TARGETS, ("linux-x64", "linux-arm64", "win-x64"))
        self.assertEqual(m3_ci.DARWIN_CYCLE_TARGETS, ("darwin-x64", "darwin-arm64"))
        self.assertEqual(set(m3_ci.CYCLE_TARGETS + m3_ci.DARWIN_CYCLE_TARGETS),
                         {row["target"] for row in native["strategy"]["matrix"]["include"]})

    def test_darwin_requires_both_original_host_probes_and_current_supply(self):
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]), tempfile.TemporaryDirectory() as temp:
            import evidence_m3_legacy_continuity as continuity
            checkout = Path(temp)
            (checkout / "compat").mkdir()
            for version in ("0.1.0", "0.1.0-alpha.1"):
                (checkout / "compat/matrix.json").write_text(json.dumps({"identity": {"version": version}}), encoding="utf-8")
                self.assertEqual(continuity.cycle_scope("linux-x64", checkout), "m2-c9")
                for target in ("darwin-x64", "darwin-arm64"):
                    self.assertEqual(continuity.cycle_scope(target, checkout),
                                     "m2-darwin-c9" if version.endswith("alpha.1") else None)
            lane = {"host": {"translation": {}}, "commands": []}
            child = {"commands": []}
            with self.assertRaisesRegex(ValueError, "Darwin native architecture"):
                continuity.verify_darwin_host(None, lane, child, "/repo", "/result", "darwin-arm64", raw="/raw")

    def test_darwin_requires_ordered_raw_probes_in_parent_and_child(self):
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            from evidence_m3_legacy_continuity import verify_darwin_host
        from types import SimpleNamespace
        from copy import deepcopy
        keys = ("sysctl.proc_translated", "hw.optional.arm64")
        for target in ("darwin-x64", "darwin-arm64"):
            data = {}
            translation = {}
            outer, inner = [], []
            for i, key in enumerate(keys):
                if target == "darwin-arm64":
                    result = dict(exit_code=0, stdout=f"{i}\n", stderr="")
                else:
                    result = dict(exit_code=1, stdout="", stderr=f"sysctl: unknown oid '{key}'\n")
                translation[key] = result
                for commands, root in ((outer, "/outer"), (inner, "/inner")):
                    record = dict(argv=["/usr/sbin/sysctl", "-n", key], cwd="/repo", timed_out=False,
                                  exit_code=result["exit_code"])
                    for stream in ("stdout", "stderr"):
                        path = f"{root}/{key}.{stream}.log"
                        record[stream + "_log"] = path
                        data[path] = result[stream].encode()
                    commands.append(record)
            lane = {"host": {"translation": translation}, "commands": outer}
            child = {"commands": [*inner, {"argv": ["cycles"]}]}

            def verify(parent, incoming):
                return verify_darwin_host(SimpleNamespace(read=data.__getitem__), parent, incoming,
                                          "/repo", "/outer", target, raw="/inner")

            self.assertEqual(verify(lane, child), inner)
            for role in ("lane", "child"):
                for mistake in ("missing", "reordered", "log"):
                    with self.subTest(target=target, role=role, mistake=mistake):
                        parent, incoming = deepcopy(lane), deepcopy(child)
                        commands = (parent if role == "lane" else incoming)["commands"]
                        original = data.copy()
                        if mistake == "missing":
                            del commands[0]
                        elif mistake == "reordered":
                            commands[0], commands[1] = commands[1], commands[0]
                        else:
                            data[commands[1]["stdout_log"]] += b"extra"
                        with self.assertRaises(ValueError):
                            verify(parent, incoming)
                        data = original
