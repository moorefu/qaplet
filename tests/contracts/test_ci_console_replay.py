# SPDX-License-Identifier: MIT
"""Replay Windows CLI originals without launching the product or a console."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import ci_targeted
import sdk_cli
from workflow_support import identity


class ConsoleReplay(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.output = Path(work.name).resolve()
        self.cli = self.output / "qaplet.com"
        self.cli.write_bytes(b"supplied CLI")
        fixture = self.output / "sdk/node-stdio/windows-cli.mjs"
        fixture.parent.mkdir(parents=True)
        fixture.write_bytes(b"fixture")
        self.records = {"cases": [], "commands": []}
        args = SimpleNamespace(timeout=30)
        with patch.object(sdk_cli, "os", SimpleNamespace(name="nt")), patch.object(sdk_cli, "execute", self.capture):
            sdk_cli.check_child_channels(args, self.records, self.output, [], self.cli, self.output / "qaplet-host.com")
            sdk_cli.check_windows_null_stdin(args, self.records, self.output, self.cli, self.output / "sdk/modules")

        for mode in ("control", "log", "wait", "menu", "destroy"):
            argv = [str(self.cli), "run", "--compat=node", str(fixture), "--", mode]
            child = dict(argv=argv, exit_code=0, timed_out=False)
            private = self.terminal("windows-console-" + mode, fixture)
            private["trace"] = dict(child, supervisor_killed=False, terminal_restored=True, borrower_usable=True)
            cwd = Path(private["cwd"])
            (cwd / "console.json").write_bytes(json.dumps(private["trace"]).encode())
            (cwd / "screen.bin").write_bytes(b"windows-cli-pass\nCLACK-BORROWER\n")

            conpty = self.terminal("windows-cli-" + mode, fixture)
            cwd = Path(conpty["cwd"])
            bridge = ci_targeted.matrix.ROOT / "scripts/m3_tty_console_bridge.py"
            gate = ["--input-gate"] if mode in ("menu", "destroy") else []
            state = dict(child, before_raw_after=[[503, 15, 15, 437, 1252], [504, 7, 7, 65001, 65001] if gate else None, [503, 15, 15, 437, 1252]])
            (cwd / "console-modes.json").write_bytes(json.dumps(state).encode())
            conpty["trace"] = dict(argv=[sys.executable, str(bridge.resolve()), *gate, *argv], cwd=str(cwd),
                                   exit_code=0, timed_out=False, timeout_seconds=18, error=None,
                                   cleanup=dict(process_reaped=True, pseudoconsole_closed=True,
                                                handles_closed=True, reader_finished=True), stdout_log=str(cwd / "conpty.stdout.log"),
                                   stderr_log=str(cwd / "conpty.stderr.log"))
            (cwd / "conpty.stdout.log").write_bytes(b"windows-cli-pass\ntty:borrower\n")
            (cwd / "conpty.stderr.log").write_bytes(b"")
        self.cases = {case["case_id"]: case for case in self.records["cases"]}

    def terminal(self, name, fixture):
        cwd = self.output / name
        cwd.mkdir()
        case = dict(case_id=name, required=True, status="pass", cwd=str(cwd),
                    artifact=identity(self.cli), fixtures=[identity(fixture)])
        self.records["cases"].append(case)
        return case

    @staticmethod
    def capture(args, report, directory, name, argv, code, expected, stderr=b"", **options):
        cwd = directory / name
        cwd.mkdir()
        command = dict(argv=list(map(str, argv)), cwd=str(cwd), exit_code=code, timed_out=False,
                       timeout_seconds=args.timeout)
        streams = {}
        for stream, data in (("stdout", expected), ("stderr", stderr)):
            path = cwd / (stream + ".log")
            path.write_bytes(data)
            command[stream + "_log"] = str(path)
            streams[stream] = sdk_cli.digest(data)
        native = dict(stdin="Windows NUL", access=options["null_stdin"]) if options.get("null_stdin") else {}
        report["commands"].append(command)
        report["cases"].append(dict(case_id="qaplet-cli." + name, commands=[command], required=True,
                                    status="pass", native=native, stdin=None, actual=streams,
                                    expected=dict(streams, exit_code=code, stderr_contains=False)))

    def replay(self):
        ci_targeted.check_console(self.records, self.output, self.cli)

    def test_complete_catalog_including_expected_nonzero_exit(self):
        self.replay()

    def test_executable_alone_is_not_the_invocation(self):
        for command in self.records["commands"]:
            with self.subTest(command=command["cwd"]), patch.dict(command, argv=[str(self.cli)]):
                with self.assertRaisesRegex(ValueError, "Wrong Windows CLI execution"):
                    self.replay()

    def test_self_declared_exit_and_nul_mode(self):
        case = self.cases["qaplet-cli.node-null-stdin-write-only"]
        with patch.dict(case["commands"][0], exit_code=0), patch.dict(case["expected"], exit_code=0):
            with self.assertRaisesRegex(ValueError, "Wrong Windows CLI execution"):
                self.replay()
        case["native"]["access"] = "rb"
        with self.assertRaisesRegex(ValueError, "NUL access"):
            self.replay()

    def test_timeout_and_another_cases_identical_log_are_rejected(self):
        command = self.cases["qaplet-cli.process-dual-channel"]["commands"][0]
        with patch.dict(command, timed_out=True):
            with self.assertRaisesRegex(ValueError, "Wrong Windows CLI execution"):
                self.replay()
        other = self.cases["qaplet-cli.process-read-backpressure"]["commands"][0]
        command["stdout_log"] = other["stdout_log"]
        with self.assertRaisesRegex(ValueError, "Wrong Windows CLI output"):
            self.replay()

    def test_replaced_logs_with_matching_receipt_digests(self):
        for name in ("process-read-backpressure", "node-null-stdin-write-only"):
            case = self.cases["qaplet-cli." + name]
            for stream in ("stdout", "stderr"):
                path = Path(case["commands"][0][stream + "_log"])
                original = path.read_bytes()
                replacement = b"replacement"
                path.write_bytes(replacement)
                forged = {stream: sdk_cli.digest(replacement)}
                with self.subTest(name=name, stream=stream), patch.dict(case["actual"], forged), \
                        patch.dict(case["expected"], forged):
                    with self.assertRaisesRegex(ValueError, "Wrong Windows CLI output"):
                        self.replay()
                path.write_bytes(original)

    def test_private_console_requires_child_invocation_and_natural_success(self):
        case = self.cases["windows-console-menu"]
        path = Path(case["cwd"]) / "console.json"
        for field, value in (("exit_code", 1), ("exit_code", False), ("timed_out", True),
                             ("argv", [str(self.cli)]), ("exit_code", None), ("timed_out", None)):
            with self.subTest(field=field, value=value), patch.dict(case["trace"], {field: value}):
                if value is None:
                    del case["trace"][field]
                path.write_bytes(json.dumps(case["trace"]).encode())
                with self.assertRaisesRegex(ValueError, "Failed private console"):
                    self.replay()

    def test_conpty_requires_actual_cleanup_and_mode_observations(self):
        case = self.cases["windows-cli-menu"]
        for cleanup in ({}, {"process_reaped": True}, dict(case["trace"]["cleanup"], handles_closed=1)):
            with patch.dict(case["trace"], cleanup=cleanup), self.assertRaisesRegex(ValueError, "Failed ConPTY"):
                self.replay()
        path = Path(case["cwd"]) / "console-modes.json"
        state = json.loads(path.read_bytes())
        for before in (None, []):
            state["before_raw_after"] = [before, None, before]
            path.write_bytes(json.dumps(state).encode())
            with self.assertRaisesRegex(ValueError, "Failed ConPTY"):
                self.replay()

    def test_conpty_checks_bridge_child_and_stderr(self):
        case = self.cases["windows-cli-destroy"]
        with patch.dict(case["trace"], argv=[str(self.cli)]):
            with self.assertRaisesRegex(ValueError, "Failed ConPTY"):
                self.replay()
        path = Path(case["cwd"]) / "console-modes.json"
        original = path.read_bytes()
        path.write_bytes(json.dumps(dict(json.loads(original), timed_out=True)).encode())
        with self.assertRaisesRegex(ValueError, "Failed ConPTY"):
            self.replay()
        path.write_bytes(original)
        Path(case["trace"]["stderr_log"]).write_bytes(b"driver error")
        with self.assertRaisesRegex(ValueError, "Failed ConPTY"):
            self.replay()


if __name__ == "__main__":
    unittest.main()
