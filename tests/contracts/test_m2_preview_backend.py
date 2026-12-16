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
        common = dict(self.clock, schema_version=1, scope="build", status="pass", ci=None,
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
                runner = [identity(ROOT / "scripts" / item) for item in (main, *extra, "startup.py")]
                files = [identity(ROOT / "tests/native" / item) for item in ("m2_" + name + ".c", *native)]
                files.extend(identity(ROOT / "scripts" / item) for item in (
                    main, *scripts, "build_ape.py", "ape_helpers.py", "native_toolchain.py", "foundation.py",
                    "evidence.py", "nightly_toolchain.py", "workflow_support.py"))
                build = dict(self.build["build"], recipe_files=files)
                del build["sha256"]
                build["sha256"] = digest(build)
                artifact = dict(self.build["artifacts"][0], name=kind)
                data = dict(report_kind=kind, runner=runner, artifacts=[artifact], build=build,
                            source=dict(git_commit=self.commit, files=files, sha256=digest(files)))
                origin = dict(self.build, **data)
                host = dict(self.host, **data, host=dict(self.host["host"], os="Linux"),
                            producer_report=self.save("backend.json", origin))
                evidence = Evidence({}, self.root)
                self.assertEqual(matrix.preview_backend_producer(module, host, self.sdk, evidence, self.commit), origin)
                host["runner"] = []
                with self.assertRaises(ValueError):
                    matrix.preview_backend_producer(module, host, self.sdk, evidence, self.commit)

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
