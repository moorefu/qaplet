# SPDX-License-Identifier: MIT
"""Preview #24 backend joins. Exercise the actual stdio collector and matrix branch."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import input_lock
import m2_native_matrix as matrix
import m2_stdio
import sdk
from build_ape import BuildError, identity


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class PreviewBackend(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.clock = dict(started_at="2026-12-12T00:00:00Z", finished_at="2026-12-12T00:00:01Z")
        lock = input_lock.InputLock()
        self.commit = "0123456789" * 4
        locked = lock.component("cosmocc")
        toolchain = {key: locked[key] for key in ("archive", "source", "tools", "libc_source", "source_head")}
        ci = dict(run_id="123", run_attempt="1", workflow="preview", commit=self.commit,
                  runner_name="builder", runner_os="Linux", runner_arch="X64",
                  image_os="ubuntu24", image_version="20261212.1")
        common = dict(self.clock, schema_version=1, scope="build", status="pass", ci=ci,
                      input_lock=lock.identity(), toolchain=toolchain,
                      toolchain_lock=identity(ROOT / "toolchains/cosmocc.lock.json"))
        self.sdk = dict(common, report_id="sdk", report_kind="qaplet-sdk", sdk={},
                        native_toolchain={"helper_set_sha256": digest("native")}, sdk_recipe={"git_commit": self.commit})
        runner = [identity(ROOT / "scripts" / name) for name in
                  ("m2_stdio.py", "native_io_terminal.py", "startup.py")]
        files = [identity(ROOT / "tests/native/m2_stdio.c"), *runner,
                 *(identity(ROOT / "scripts" / name) for name in
                   ("build_ape.py", "ape_helpers.py", "native_toolchain.py", "foundation.py",
                    "evidence.py", "nightly_toolchain.py", "input_lock.py"))]
        source = dict(git_commit=self.commit, files=files, sha256=digest(files))
        build = dict(recipe_files=files, source_date_epoch=0, flags=["-Os", "-D_GNU_SOURCE", "-ffile-prefix-map=/tmp/work=build"],
                     portable_helpers_sha256=digest("portable"), native_helpers_sha256=digest("native"),
                     toolchain_lock_sha256=common["toolchain_lock"]["sha256"])
        build["sha256"] = digest(build)
        original = self.root / "m2-stdio.com"
        original.write_bytes(b"supplied probe")
        artifact = dict(identity(original), name="m2-stdio", audit={"status": "pass"},
                        headers={"slices": [{"machine": 62}, {"machine": 183}]})
        self.build = dict(common, report_kind="m2-stdio", report_id="build", host={"os": "Linux", "distribution": {"ID": "ubuntu"}},
                          artifacts=[artifact], runner=runner, source=source, build=build,
                          portable_helpers={"sha256": digest("portable")},
                          native_toolchain={"helper_set_sha256": digest("native")})
        host = dict(os="Windows", cpu="x86_64", execution_arch="x86_64", execution_mode="native",
                    kernel="10", page_size=4096)
        self.run_dir = self.root / "evidence" / "host"
        self.run_dir.mkdir(parents=True)
        self.exe = self.run_dir / "m2-stdio.exe"
        self.exe.write_bytes(original.read_bytes())
        self.host = dict(self.build, host=host, scope="host", report_id="host", execution=host,
                         ci=dict(ci, runner_name="consumer", runner_os="Windows", image_os="win25"),
                         loader={"status": "not_applicable", "route": "Windows PE CreateProcess"},
                         evidence_directory=str(self.run_dir), required_cases=sorted(m2_stdio.COMMON | m2_stdio.TTY),
                         commands=[], cases=[], producer_report=self.save("backend.json", self.build))
        values = dict(m2_stdio.EXPECTED, facts=dict(probe="m2-stdio", os="Windows", arch="x86_64", page_size=4096))
        values["pipe.bytes"] = dict(values["pipe.bytes"], revents=0x300)
        values["pipe.backpressure"] = dict(values["pipe.backpressure"], partial_write=True, write=1, requested=2)
        values["pipe.cancel-wait"] = dict(values["pipe.cancel-wait"], pending_observed=1, os_error=995, syscall_result=-1)
        for label, group in (("suite", m2_stdio.COMMON), ("conpty", m2_stdio.TTY)):
            out = self.run_dir / (label + ".stdout.log")
            err = self.run_dir / (label + ".stderr.log")
            out.write_bytes(b"")
            err.write_bytes(b"")
            event = dict(self.clock, argv=[str(self.exe), "--suite"], cwd=str(ROOT), timeout_seconds=20,
                         exit_code=0, timed_out=False, stdout_log=str(out), stderr_log=str(err))
            if label == "conpty":
                out = self.run_dir / "terminal.ndjson"
                event.update(argv=[str(self.exe), "--tty", "--result", str(out)], cwd=str(self.run_dir), error=None,
                             cleanup=dict(process_reaped=True, pseudoconsole_closed=True, handles_closed=True, reader_finished=True))
            records = [dict(case_id=name, status="pass", actual=values[name]) for name in sorted(group)]
            out.write_bytes(b"".join(json.dumps(row).encode() + b"\n" for row in records))
            self.host["commands"].append(event)
            m2_stdio.collect(self.host, records, event, group, host)

    def save(self, name, value):
        path = self.root / name
        path.write_text(json.dumps(value), encoding="utf-8")
        return identity(path)

    def evaluate(self, preview=True):
        os_name = self.host["host"]["os"]
        target = ("windows-" if os_name == "Windows" else "macos-") + self.host["host"]["cpu"]
        selection = dict(schema_version=1, loader_dir=str(self.root), profile="m2-native-matrix", distribution_root=str(self.root / "dist"),
                         producer_report=self.save("sdk.json", self.sdk),
                         native=[dict(target=target, reports={"backend-stdio": {
                             "report": self.save("host.json", self.host)}})])
        args = SimpleNamespace(selection=Path(self.save("selection.json", selection)["path"]),
                               report=self.root / "matrix.json", preview_source_commit=self.commit if preview else None)
        report = {"report_id": str(uuid.uuid4())}
        with patch.object(matrix, "preview_contract", return_value=b"version"), patch.object(sdk, "check_package"):
            matrix.evaluate(args, report)
        return next(slot for slot in report["coverage"] if slot["target"] == target)["mandatory"]["backend-stdio"]["status"]

    def test_darwin_host_probes(self):
        common = (self.run_dir / "suite.stdout.log").read_bytes()
        for arch in ("x86_64", "aarch64"):
            with self.subTest(arch=arch):
                self.host["commands"] = []
                self.host["cases"] = []
                host = self.host["host"]
                host.update(os="Darwin", cpu=arch, execution_arch=arch, translation={})
                self.host["ci"].update(runner_os="macOS", image_os="macos15",
                                       runner_arch="ARM64" if arch == "aarch64" else "X64")
                loader = self.root / ("ape-" + arch + ".macho")
                loader.write_bytes(b"test loader")
                self.host["loader"] = identity(loader)
                exe = self.run_dir / "m2-stdio.com"
                exe.write_bytes(self.exe.read_bytes())
                for i, key in enumerate(("sysctl.proc_translated", "hw.optional.arm64")):
                    facts = (dict(exit_code=1, stdout="", stderr=f"sysctl: unknown oid '{key}'\n")
                             if arch == "x86_64" else dict(exit_code=0, stdout=f"{i}\n", stderr=""))
                    host["translation"][key] = facts
                    command = dict(self.clock, argv=["/usr/sbin/sysctl", "-n", key], cwd=str(ROOT),
                                   timeout_seconds=20, timed_out=False, exit_code=facts["exit_code"])
                    for stream in ("stdout", "stderr"):
                        path = self.run_dir / f"{key}.{stream}.log"
                        path.write_bytes(facts[stream].encode())
                        command[stream + "_log"] = str(path)
                    self.host["commands"].append(command)
                raw = common + (self.run_dir / "terminal.ndjson").read_bytes()
                rows = [json.loads(line) for line in raw.splitlines()]
                values = {row["case_id"]: row["actual"] for row in rows}
                values["facts"].update(os="Darwin", arch=arch)
                values["pipe.bytes"]["revents"] = 1
                suite = dict(command, argv=[str(loader), str(exe), "--suite"], exit_code=0,
                             stdout_log=str(self.run_dir / "suite.stdout.log"), stderr_log=str(self.run_dir / "suite.stderr.log"))
                self.host["commands"].append(suite)
                Path(suite["stdout_log"]).write_bytes(b"".join(json.dumps(row).encode() + b"\n" for row in rows))
                m2_stdio.collect(self.host, rows, suite, m2_stdio.COMMON | m2_stdio.TTY, host)
                with patch("sdk_matrix.validate_loader"):
                    self.assertEqual(self.evaluate(), "pass")
                    for probe in self.host["commands"][:2]:
                        with patch.dict(probe, started_at="2026-12-11T23:59:59Z"), self.assertRaises(ValueError):
                            self.evaluate()
                    Path(command["stderr_log"]).write_bytes(b"wrong oid\n")
                    with self.assertRaises(ValueError):
                        self.evaluate()

    def test_other_probe_producers(self):
        from core_gate import Evidence
        for name, native, scripts, extra in (
            ("waker", [], [], []),
            ("process", ["m2_process_winchild.c"], ["m2_process_pe.py"], []),
            ("tty", ["m2_tty_resize_order.h"], ["m2_tty_terminal.py", "native_io_terminal.py"], ["m2_tty_terminal.py"]),
        ):
            with self.subTest(name=name):
                kind = "m2-" + name
                module = __import__("m2_" + name)
                main = "m2_" + name + ".py"
                runner = [identity(ROOT / "scripts" / item) for item in (main, *extra, "probe_cli.py", "startup.py")]
                files = [identity(ROOT / "tests/native" / item) for item in ("m2_" + name + ".c", *native)]
                files.extend(identity(ROOT / "scripts" / item) for item in (
                    main, *scripts, "probe_cli.py", "build_ape.py", "ape_helpers.py", "native_toolchain.py", "foundation.py",
                    "evidence.py", "nightly_toolchain.py", "workflow_support.py"))
                build = dict(self.build["build"], recipe_files=files)
                del build["sha256"]
                build["sha256"] = digest(build)
                artifact = dict(self.build["artifacts"][0], name=kind)
                data = dict(report_kind=kind, runner=runner, artifacts=[artifact], build=build,
                            source=dict(git_commit=self.commit, files=files, sha256=digest(files)))
                origin = dict(self.build, **data)
                host = dict(self.host, **data, host=dict(self.host["host"], os="Linux"),
                            ci=dict(self.host["ci"], runner_os="Linux", image_os="ubuntu24"),
                            producer_report=self.save("backend.json", origin))
                evidence = Evidence({}, self.root)
                self.assertEqual(matrix.preview_backend_producer(module, host, self.sdk, evidence, self.commit), origin)
                host["runner"] = []
                with self.assertRaises(ValueError):
                    matrix.preview_backend_producer(module, host, self.sdk, evidence, self.commit)

    def replay_fixture(self, module):
        from core_gate import Evidence
        # Isolate fixture replay from the separate full inventory and producer contracts.
        with patch.object(matrix, "preview_backend_producer", return_value=self.build), \
                patch.object(module, "collect_observations", side_effect=StopIteration):
            matrix.validate_preview_backend(module, self.host, self.sdk, Evidence({}, self.root),
                                            self.commit, None, {})

    def test_process_fixture_parent(self):
        import m2_process
        child = self.root / "m2-process-winchild.exe"
        child.write_bytes(b"native child")
        self.host["windows_child"] = self.build["windows_child"] = identity(child)
        root = r"C:\Temp\qaplet-m2-process-123"
        self.host.update(report_kind="m2-process", commands=self.host["commands"][:1],
                         temporary_fixture=dict(root=root, created_before_execution=True, removed_after_execution=True))
        suite, = self.host["commands"]
        suite["argv"] = [self.host["artifacts"][0]["path"], "--suite", "--native-child", str(child),
                         "--fixture-root", root]
        for parent, error in (("/C/Temp/qaplet-m2-process-123", StopIteration),
                              ("/C/Temp/qaplet-m2-process-1234", ValueError),
                              ("/C/Temp/qaplet-m2-process-123/sub", ValueError)):
            actual = dict(same_bytes=True, unicode_space_executable=True, unicode_space_cwd=True,
                          temporary_directory_hex=(parent + "/test \u4e2d").encode().hex())
            row = dict(case_id="process.path", actual=actual, status="pass")
            Path(suite["stdout_log"]).write_text(json.dumps(row) + "\n", encoding="utf-8")
            with self.subTest(parent=parent), self.assertRaises(error):
                self.replay_fixture(m2_process)

    def test_tty_fixture_actions(self):
        import m2_tty
        suite, terminal = self.host["commands"]
        directory = str(self.run_dir)
        self.host["report_kind"] = "m2-tty"
        suite["argv"] = [self.host["artifacts"][0]["path"], "--suite", "--fixture-root", directory]
        copy = self.run_dir / "tty fixture.exe"
        copy.write_bytes(self.exe.read_bytes())
        result = self.run_dir / "console-results.ndjson"
        result.write_bytes(b'{"case_id":"text.chunks","status":"pass","actual":{"output_exact":true}}\n')
        output = Path(terminal["stdout_log"])
        output.write_bytes(bytes.fromhex("41e4b8adf09f99825a"))
        self.host["terminal_fixture"] = dict(executable=identity(copy), results_log=identity(result),
                                             raw_output=identity(output), cleanup=terminal["cleanup"], actions_verified=True)
        terminal["argv"] = [str(copy), "--console", "--result", str(result), "--gate", directory]
        actions = [dict(operation="ResizePseudoConsole", cols=cols, rows=rows, hresult=0)
                   for cols, rows in ((90, 31), (100, 33))]
        for phase, data in ((None, "41e4b8ad5a"), ("invalid", "c0afeda08051"), ("supplementary", "f09f998251")):
            actions.extend(dict(operation="WriteFile", byte=b, written=1, **({"phase": phase} if phase else {}))
                           for b in bytes.fromhex(data))
        terminal["actions"] = actions
        with self.assertRaises(StopIteration):
            self.replay_fixture(m2_tty)
        for index, change in ((0, {"hresult": 1}), (1, {"rows": 31}), (2, {"written": 0}),
                              (7, {"phase": "supplementary"}), (-1, {"byte": 0})):
            with self.subTest(index=index), patch.dict(actions[index], change), self.assertRaises(ValueError):
                self.replay_fixture(m2_tty)

    def test_missing_or_conflicting_execution_is_rejected(self):
        measured = self.host["host"]
        for key, value in (("os", "Linux"), ("execution_arch", "aarch64"), ("kernel", "other"),
                           ("page_size", 65536), ("execution_mode", "emulated-system")):
            for change in ({key: value}, {}):
                execution = dict(measured)
                del execution[key]
                execution.update(change)
                with self.subTest(key=key, change=change), patch.dict(self.host, execution=execution):
                    with self.assertRaisesRegex(ValueError, "execution contradicts"):
                        self.evaluate()
        del self.host["execution"]
        with self.assertRaisesRegex(ValueError, "execution contradicts"):
            self.evaluate()

    def test_platform_contradictions_are_rejected(self):
        for report, os_name in ((self.host, "Linux"), (self.sdk, "Windows"), (self.build, "macOS")):
            for key, value in (("runner_os", os_name), ("runner_arch", "ARM64")):
                with self.subTest(scope=report["report_id"], key=key), patch.dict(report, ci=dict(report["ci"], **{key: value})):
                    self.host["producer_report"] = self.save("backend.json", self.build)
                    with self.assertRaisesRegex(ValueError, "runner contradicts|Linux x64 builder"):
                        self.evaluate()

    def test_execution_requires_the_selected_supply_run_and_attempt(self):
        for key, value in (("run_id", "124"), ("run_attempt", "2"), ("commit", "a" * 40)):
            with self.subTest(key=key), patch.dict(self.host, ci=dict(self.host["ci"], **{key: value})):
                with self.assertRaises(ValueError):
                    self.evaluate()
        with patch.dict(self.host, ci=None), self.assertRaises(ValueError):
            self.evaluate()

    def test_posix_backslash_is_a_name_character(self):
        check = matrix.validate_process_directory
        check("/tmp/root", b"/tmp/root/child".hex(), False)
        check("/tmp/root", br"/tmp/root/a\b".hex(), False)
        with self.assertRaises(ValueError):
            check("/tmp/root", br"/tmp/root\child".hex(), False)
        check(r"C:\Temp\root", br"C:\Temp\root\child".hex(), True)

    def test_supply_identity(self):
        for key, value in (("run_id", "124"), ("run_attempt", "2"), ("commit", "a" * 40)):
            with self.subTest(key=key), patch.dict(self.sdk, ci=dict(self.sdk["ci"], **{key: value})):
                with self.assertRaises(ValueError):
                    self.evaluate()
        with patch.dict(self.sdk, ci=None), self.assertRaises(ValueError):
            self.evaluate()
        self.build["ci"] = self.host["ci"] = None
        self.host["producer_report"] = self.save("backend.json", self.build)
        with self.assertRaises(ValueError):
            self.evaluate()
        self.sdk["ci"] = None
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_stdio_ubuntu(self):
        for dist in ({}, {"ID": "debian"}):
            with self.subTest(dist=dist), patch.dict(self.build["host"], distribution=dist):
                self.host["producer_report"] = self.save("backend.json", self.build)
                with self.assertRaises(ValueError):
                    self.evaluate()

    def test_stdio_build_records_distribution(self):
        report = {"host": {"os": "Linux"}}
        release = dict(ID="ubuntu", VERSION_ID="24.04", PRETTY_NAME="Ubuntu 24.04")
        with patch("platform.freedesktop_os_release", return_value=release), \
                patch.object(m2_stdio, "verify_inputs", side_effect=StopIteration), self.assertRaises(StopIteration):
            m2_stdio.build(None, report, None)
        self.assertEqual(report["host"]["distribution"], release)

    def test_backend_intervals(self):
        for command in self.host["commands"]:
            with self.subTest(argv=command["argv"]), patch.dict(command, finished_at="2026-12-12T00:00:02Z"):
                # Keep case timestamps and bound command copies consistent with the changed event.
                for case in self.host["cases"]:
                    if case["commands"][0] is command:
                        case["finished_at"] = command["finished_at"]
                with self.assertRaisesRegex(ValueError, "outside execution interval"):
                    self.evaluate()

    def test_changed_input_lock(self):
        self.host["input_lock"] = dict(self.host["input_lock"], input_id=digest("other"))
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_toolchain_fields_required(self):
        del self.sdk["toolchain"]["tools"]
        self.host["producer_report"] = self.save("backend.json", self.build)
        with self.assertRaises((ValueError, KeyError)):
            self.evaluate()

    def test_detached_case(self):
        self.host["cases"][0]["commands"] = [self.host["commands"][1]]
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_duplicate_raw_key(self):
        out = self.run_dir / "suite.stdout.log"
        out.write_bytes(out.read_bytes().replace(b'{', b'{"status":"fail",', 1))
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_real_stdio_split(self):
        self.assertEqual(self.evaluate(), "pass")

    def test_missing_producer_preview_only(self):
        del self.host["producer_report"]
        self.assertEqual(self.evaluate(False), "pass")
        with self.assertRaises((ValueError, KeyError)):
            self.evaluate()

    def test_changed_command(self):
        self.host["commands"][0]["argv"][0] = "other.exe"
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_changed_probe_copy(self):
        self.exe.write_bytes(b"other")
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_changed_terminal_records(self):
        (self.run_dir / "terminal.ndjson").write_bytes(b"")
        with self.assertRaises((BuildError, ValueError)):
            self.evaluate()

    def test_stale_commit(self):
        self.host["source"]["git_commit"] = "abcdef1234" * 4
        self.host["producer_report"] = self.save("backend.json", self.build)
        with self.assertRaises(ValueError):
            self.evaluate()


if __name__ == "__main__":
    unittest.main()
