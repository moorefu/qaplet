# SPDX-License-Identifier: MIT
"""Public Oracle tooling contracts; controlled inputs never claim product support."""
import json
from contextlib import nullcontext
import os
import platform
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "scripts/node_oracle.py"
sys.path.insert(0, str(CLI.parent))

import node_oracle
from node_oracle import compare


class NodeOracleContracts(unittest.TestCase):
    def test_only_validated_downloads_become_visible_and_cached_bytes_are_rechecked(self):
        from hashlib import sha256
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "archive"
            expected = sha256(b"original").hexdigest()

            def fetch():
                with node_oracle.obtain("https://example.invalid/archive", path, True, 64) as candidate:
                    self.assertEqual(path.exists(), candidate == path)
                    node_oracle.checked(candidate, expected)

            def transfer(url, staged, limit, **options):
                staged.write_bytes(body)

            with patch("workflow_support.download_archive", side_effect=transfer) as calls:
                body = b"truncated"
                with self.assertRaisesRegex(ValueError, "digest mismatch"):
                    fetch()
                self.assertFalse(path.exists())
                body = b"original"
                fetch()
                fetch()
                path.write_bytes(b"modified")
                with self.assertRaisesRegex(ValueError, "digest mismatch"):
                    fetch()
                self.assertEqual(path.read_bytes(), b"modified")
                self.assertEqual(calls.call_count, 2)

    def companion_probe(self, root, inputs):
        (root / 'entry.cjs').write_bytes(b'original entry\r\n')
        (root / 'child.cjs').write_bytes(b'original companion\x00\xff\r\n')
        suite = root / 'suite.json'
        suite.write_text(json.dumps({'cases':[{'id':'companions','api':'runner input seam','option':'unchanged originals',
            'fixture':str(root / 'entry.cjs'),'inputs':inputs,'contract':{'exit_code':0,'stdout':'raw','stderr':'empty'}}]}),encoding='utf-8')
        report=root/'report.json'
        argv=[sys.executable,'-c',"from pathlib import Path;print(Path('child.cjs').read_bytes().hex())"]
        run=subprocess.run([sys.executable,str(CLI),'run','--suite',str(suite),'--cache',str(root/'cache'),
            '--target','linux-x64','--report',str(report),'--controlled-probe','--product-command',json.dumps(argv)],capture_output=True)
        return run,json.loads(report.read_text(encoding='utf-8'))

    def test_companions_are_original_bytes_with_independent_identities(self):
        with tempfile.TemporaryDirectory() as temp:
            run,data=self.companion_probe(Path(temp),['child.cjs'])
            product=data['cases'][0]['product']
            self.assertEqual(product['command']['exit_code'],0,data)
            self.assertEqual(Path(product['command']['stdout_log']).read_bytes().splitlines(),[b'6f726967696e616c20636f6d70616e696f6e00ff0d0a'])
            item=product['inputs']['child.cjs']
            self.assertEqual(item['source']['sha256'],item['before']['sha256'])
            self.assertEqual(item['before']['sha256'],item['after']['sha256'])
            self.assertEqual(data['status'],'not_run')

    def test_companions_reject_traversal_absolute_logs_duplicates_and_entry(self):
        for inputs in (['../child.cjs'],['/child.cjs'],['stdout.log'],['entry.cjs'],['child.cjs','child.cjs'],['x\\child.cjs'],[3]):
            with self.subTest(inputs=inputs),tempfile.TemporaryDirectory() as temp:
                run,data=self.companion_probe(Path(temp),inputs)
                self.assertNotEqual(run.returncode,0)
                self.assertEqual(data['status'],'failed')
                self.assertIn('Companion input',data['error'])

    def invoke_controlled(self, root, argv, timeout=30, extra=(), stdio='pipes'):
        fixture = root / "assert.mjs"
        fixture.write_text("if (6 * 7 !== 42) throw Error('arithmetic');\n", encoding="utf-8")
        suite = root / "suite.json"
        suite.write_text(json.dumps({"cases": [{"id": "assert", "api": "ESM", "option": "file-entry",
            "fixture": str(fixture), "stdio":stdio, "contract": {"exit_code": 0, "stdout": "raw", "stderr": "raw"}}]}), encoding="utf-8")
        report = root / "report.json"
        subprocess.run([sys.executable, str(CLI), "run", "--suite", str(suite),
            "--cache", str(root / "cache"), "--target", "linux-x64", "--report", str(report),
            "--controlled-probe", "--product-command", json.dumps(argv), "--timeout", str(timeout), *extra], capture_output=True)
        return json.loads(report.read_text(encoding="utf-8"))

    def test_acquisition_refuses_corrupt_original_without_replacing_it(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cache = root / "cache"
            cache.mkdir()
            archive = cache / "node-v24.21.0-linux-x64.tar.xz"
            archive.write_bytes(b"corrupt original")
            report = root / "receipt.json"
            run = subprocess.run([sys.executable, str(CLI), "acquire", "--target", "linux-x64",
                                  "--cache", str(cache), "--report", str(report)], capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            receipt = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(receipt["status"], "failed")
            self.assertIn("digest", receipt["error"])
            self.assertEqual(archive.read_bytes(), b"corrupt original")

    def test_hosted_acquisition_retains_actual_workflow_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cache = root / "cache"
            cache.mkdir()
            # A deliberately corrupt archive ends acquisition before any network request.
            (cache / "node-v24.21.0-linux-x64.tar.xz").write_bytes(b"corrupt original")
            expected = dict(run_id="101", run_attempt="2", workflow="M3 Acceptance",
                            commit="0123456789abcdef0123456789abcdef01234567",
                            runner_name="runner", runner_os="Linux", runner_arch="X64",
                            image_os="ubuntu24", image_version="1")
            environment = dict(os.environ, GITHUB_ACTIONS="true", GITHUB_RUN_ID=expected["run_id"],
                               GITHUB_RUN_ATTEMPT=expected["run_attempt"], GITHUB_WORKFLOW=expected["workflow"],
                               GITHUB_SHA=expected["commit"], RUNNER_NAME=expected["runner_name"],
                               RUNNER_OS=expected["runner_os"], RUNNER_ARCH=expected["runner_arch"],
                               ImageOS=expected["image_os"], ImageVersion=expected["image_version"])
            report = root / "receipt.json"
            run = subprocess.run([sys.executable, str(CLI), "acquire", "--target", "linux-x64",
                                  "--cache", str(cache), "--report", str(report)],
                                 env=environment, capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            receipt = json.loads(report.read_bytes())
            self.assertEqual(receipt["ci"], expected)
            self.assertEqual(receipt["status"], "failed")

    def test_missing_either_execution_never_reports_a_match(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fixture = root / "assert.mjs"
            fixture.write_text("if (6 * 7 !== 42) throw Error('arithmetic');\n", encoding="utf-8")
            suite = root / "suite.json"
            suite.write_text(json.dumps({"cases": [{"id": "assert", "api": "ESM",
                "option": "file-entry", "fixture": str(fixture),
                "contract": {"exit_code": 0, "stdout": "raw", "stderr": "raw"}}]}), encoding="utf-8")
            report = root / "report.json"
            run = subprocess.run([sys.executable, str(CLI), "run", "--suite", str(suite),
                "--cache", str(root / "cache"), "--target", "linux-x64", "--report", str(report)], capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            data = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(data["status"], "not_run")
            self.assertEqual(data["cases"][0]["status"], "not_run")
            self.assertEqual(data["cases"][0]["oracle"]["status"], "not_run")
            self.assertEqual(data["cases"][0]["product"]["status"], "not_run")

    def test_cross_host_replay_normalizes_only_the_captured_working_root(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            stderr = root / "stderr.log"
            stderr.touch()
            contract = {"contract": {"exit_code": 0, "stdout": "json", "stderr": "empty"},
                        "normalizations": [{"kind": "cwd-root", "field": "/file"}]}
            for first, second, separator in (("/capture/left", "/capture/right", "/"),
                                             ("D:\\capture\\left", "D:\\capture\\right", "\\")):
                observations = []
                for name, cwd in (("left", first), ("right", second)):
                    stdout = root / (name + ".log")
                    stdout.write_text(json.dumps({"file": cwd + separator + "nested.txt"}), encoding="utf-8")
                    observations.append({"command": {"cwd": cwd, "exit_code": 0, "stdout_log": str(stdout),
                                                     "stderr_log": str(stderr)}})
                with self.subTest(captured_cwd=first):
                    self.assertEqual(compare(contract, *observations), [])

    def test_filehandle_constructor_difference_keeps_originals_and_checks_both_outcomes(self):
        from node_oracle import comparison, identity

        suite = ROOT / "tests/fixtures/node-oracle/fs-stream-promise-hooks-suite.json"
        case = json.loads(suite.read_text(encoding="utf-8"))["cases"][0]
        fixture = identity(suite.with_name(case["fixture"]))
        outputs = (
            b'{"closed":true,"getterCalls":1,"asynchronousError":"guest Promise constructor","descriptorRetired":true}\n',
            b'{"closed":true,"getterCalls":0,"descriptorRetired":true}\n',
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            empty = root / "empty.log"
            empty.touch()

            def capture(side, data, **changes):
                filename = root / side / "result.json"
                filename.parent.mkdir(exist_ok=True)
                filename.write_bytes(data)
                return {"status": "executed", "fixture": fixture, "fixture_after": fixture,
                        "files": {"result.json": identity(filename)}, **changes,
                        "command": {"exit_code": 0, "timed_out": False, "supervisor_reason": None,
                                    "stdout_log": str(empty), "stderr_log": str(empty),
                                    **changes.get("command", {})}}

            left = capture("oracle", outputs[0])
            right = capture("product", outputs[1])
            actual = comparison(case, left, right, "linux-x64")
            self.assertEqual(actual["status"], "expected_difference")
            self.assertEqual(actual["differences"], ["file:result.json"])
            self.assertEqual(actual["expected_difference"], case["expected_difference"])
            self.assertIn("Both close the stream and retire the descriptor.", actual["known_difference"])
            self.assertEqual(comparison(case, left, right, "linux-arm64")["status"], "mismatch")
            historical = {key: value for key, value in case.items() if key != "expected_difference"}
            self.assertEqual(comparison(historical, left, right, "linux-x64")["status"], "mismatch")

            for mode, product in (
                ("both Node outcomes", capture("product", outputs[0])),
                ("former synchronous error", capture("product", b'{"closed":false,"getterCalls":1,"synchronousError":"guest Promise constructor","descriptorRetired":false}\n')),
                ("altered numerical type", capture("product", outputs[1].replace(b'"getterCalls":0', b'"getterCalls":false'))),
                ("descriptor retained", capture("product", outputs[1].replace(b'"descriptorRetired":true', b'"descriptorRetired":false'))),
                ("extra field", capture("product", outputs[1].replace(b'"getterCalls":0', b'"getterCalls":0,"ignored":0'))),
                ("failed invocation", capture("product", outputs[1], command={"exit_code": 1})),
                ("timed out", capture("product", outputs[1], command={"timed_out": True})),
                ("not executed", capture("product", outputs[1], status="not_run")),
                ("changed fixture", capture("product", outputs[1], fixture_after=identity(empty))),
                ("missing result", {**right, "files": {"result.json": {"exists": False}}}),
            ):
                with self.subTest(mode=mode):
                    self.assertEqual(comparison(case, left, product, "linux-x64")["status"], "mismatch")
            self.assertEqual(comparison(case, right, left, "linux-x64")["status"], "mismatch")
            unregistered = {**case, "expected_difference": {**case["expected_difference"], "capability": "29-unknown"}}
            with self.assertRaisesRegex(ValueError, "capability"):
                comparison(unregistered, left, right, "linux-x64")

    def test_console_slow_pipe_requires_exact_target_and_side_observations(self):
        suite = ROOT / "tests/fixtures/node-oracle/util-console-suite.json"
        case = next(case for case in json.loads(suite.read_text(encoding="utf-8"))["cases"]
                    if case["id"] == "31-console-pipe-pressure")
        payload = b"a" * 131072 + b"\n"
        windows_trace = b'["ready","return","callback"]\n'
        async_trace = b'["backpressure","return","drain","callback"]\n'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for scenario, target, oracle_out, oracle_err, product_out, product_err, exit_code, expected in (
                ("Windows", "win-x64", payload, windows_trace, payload, async_trace, 0, []),
                ("Linux", "linux-x64", payload, async_trace, payload, async_trace, 0, []),
                ("wrong host", "linux-x64", payload, windows_trace, payload, async_trace, 0,
                 ["oracle:stderr:console-pipe-trace"]),
                ("same order on Windows", "win-x64", payload, windows_trace, payload, windows_trace, 0,
                 ["product:stderr:console-pipe-trace"]),
                ("short matching stdout", "win-x64", payload[:-1], windows_trace, payload[:-1], async_trace, 0,
                 ["oracle:stdout:console-pipe-payload", "product:stdout:console-pipe-payload"]),
                ("same size different bytes", "win-x64", b"b" + payload[1:], windows_trace, payload, async_trace, 0,
                 ["oracle:stdout:console-pipe-payload", "stdout"]),
                ("trailing diagnostic", "win-x64", payload, windows_trace, payload, async_trace + b"error\n", 0,
                 ["product:stderr:console-pipe-trace"]),
                ("wrong callback order", "win-x64", payload, windows_trace, payload,
                 b'["backpressure","return","callback","drain"]\n', 0,
                 ["product:stderr:console-pipe-trace"]),
                ("nonzero product exit", "win-x64", payload, windows_trace, payload, async_trace, 1,
                 ["product:exit_code"]),
            ):
                with self.subTest(scenario=scenario):
                    sides = []
                    for side, out, err, status in (("oracle", oracle_out, oracle_err, 0),
                                                   ("product", product_out, product_err, exit_code)):
                        stdout, stderr = root / f"{side}.out", root / f"{side}.err"
                        stdout.write_bytes(out)
                        stderr.write_bytes(err)
                        sides.append({"command": {"exit_code": status, "stdout_log": str(stdout), "stderr_log": str(stderr)}})
                    self.assertEqual(compare(case, *sides, target=target), expected)

    def test_output_budget_failure_preserves_supervisor_reason(self):
        with tempfile.TemporaryDirectory() as temp:
            data = self.invoke_controlled(Path(temp), [sys.executable, "-c", "print('x' * 2000000)"],
                extra=["--max-output-bytes", "1024"])
            side = data["cases"][0]["product"]
            self.assertEqual(side["status"], "run_failed")
            self.assertEqual(side["command"]["supervisor_reason"], "output_limit")
            self.assertFalse(side["command"]["product_cleanup_claimed"])

    def test_natural_exit_reports_ordered_monotonic_leader_observations(self):
        with tempfile.TemporaryDirectory() as temp:
            data = self.invoke_controlled(Path(temp), [sys.executable, '-c', 'import time; time.sleep(.25)'],
                                          timeout=5, stdio='regular-files')
            command = data['cases'][0]['product']['command']
            observed = command['leader_observation']
            self.assertIsNone(command['supervisor_reason'])
            self.assertEqual(command['exit_code'], 0)
            self.assertGreaterEqual(observed['running_at_seconds'], 0)
            self.assertGreaterEqual(observed['exited_by_seconds'], observed['running_at_seconds'])

    def test_regular_capture_retains_only_budget_and_reports_overshoot(self):
        with tempfile.TemporaryDirectory() as temp:
            data = self.invoke_controlled(Path(temp), [sys.executable, '-c',
                "import os;os.write(1,b'x'*2000000);os.write(2,b'y'*2000000)"],
                stdio='regular-files', extra=['--max-output-bytes', '1024'])
            side = data['cases'][0]['product']; command = side['command']
            self.assertEqual(side['status'], 'run_failed')
            self.assertEqual(command['supervisor_reason'], 'output_limit')
            self.assertTrue(command['capture']['truncated'])
            self.assertGreater(command['capture']['observed_overshoot_bytes'], 0)
            self.assertLessEqual(sum(Path(command[s+'_log']).stat().st_size for s in ('stdout','stderr')), 1024)

    def test_inherited_writer_is_retired_before_logs_are_hashed(self):
        for stdio in ('pipes', 'regular-files'):
            with self.subTest(stdio=stdio), tempfile.TemporaryDirectory() as temp:
                child = "import time,os;time.sleep(.4);os.write(1,b'late-child-output')"
                argv = [sys.executable, '-c', 'import subprocess,sys;subprocess.Popen([sys.executable,"-c",'+repr(child)+'])']
                data = self.invoke_controlled(Path(temp), argv, timeout=.2, stdio=stdio)
                self.assertIn('product',data['cases'][0],data)
                command = data['cases'][0]['product']['command']
                self.assertEqual(data['cases'][0]['product']['status'],'run_failed',data)
                self.assertIn(command['supervisor_reason'],('retained_output_process','timeout'))
                before = [Path(command[s+'_log']).read_bytes() for s in ('stdout','stderr')]
                time.sleep(.5)
                self.assertEqual(before, [Path(command[s+'_log']).read_bytes() for s in ('stdout','stderr')])
                self.assertNotIn(b'late-child-output', before[0])

    @unittest.skipUnless(sys.platform.startswith("linux"), "controlled Linux /proc observation filesystem")
    def test_unknown_owned_group_completion_fails_without_cleanup_certainty(self):
        for fault in ('unavailable', 'inspection-refused'):
            for stdio in ('pipes', 'regular-files'):
                evidence = os.environ.get('QAPLET_NODE_ORACLE_EVIDENCE_ROOT')
                retained = Path(evidence) / ('observation-' + fault + '-' + stdio) if evidence else None
                if retained:
                    retained.mkdir(parents=True, exist_ok=False)
                context = nullcontext(str(retained)) if retained else tempfile.TemporaryDirectory()
                with self.subTest(fault=fault, stdio=stdio), context as temp:
                    root = Path(temp)
                    proc_root = root / 'controlled-proc'
                    proc_root.mkdir()
                    if fault == 'inspection-refused':
                        (proc_root / 'self').mkdir()
                        (proc_root / 'self/stat').write_text('controlled observation source', encoding='utf-8')
                        # A filesystem refusal at an actual stat read, not host /proc mutation.
                        (proc_root / '123').mkdir()
                        (proc_root / '123/stat').mkdir()
                    child = "import time,os;time.sleep(.4);os.write(1,b'late-child-output')"
                    argv = [sys.executable, '-c', 'import subprocess,sys;subprocess.Popen([sys.executable,"-c",'+repr(child)+'])']
                    data = self.invoke_controlled(root, argv, timeout=2, stdio=stdio,
                        extra=['--controlled-proc-root', str(proc_root), '--max-output-bytes', '1024'])
                    side = data['cases'][0]['product']; command = side['command']
                    self.assertEqual(side['status'], 'run_failed', data)
                    self.assertEqual(command['exit_code'], 0, data)
                    self.assertEqual(command['supervisor_reason'], 'descendant_observation_unavailable', data)
                    cleanup = command['supervisor_cleanup']
                    self.assertIsNone(cleanup['complete'])
                    self.assertIsNone(cleanup['retained_processes_before_cleanup'])
                    self.assertIsNone(cleanup['live_group_members_after'])
                    self.assertEqual(cleanup['scope'], 'owned POSIX process group')
                    self.assertFalse(cleanup['escaped_sessions_claimed'])
                    self.assertFalse(command['product_cleanup_claimed'])
                    before = [Path(command[s+'_log']).read_bytes() for s in ('stdout','stderr')]
                    self.assertLessEqual(sum(map(len,before)), 1024)
                    time.sleep(.5)
                    self.assertEqual(before, [Path(command[s+'_log']).read_bytes() for s in ('stdout','stderr')])
                    self.assertNotIn(b'late-child-output', before[0])

    @unittest.skipUnless(platform.system() in ("Linux", "Darwin"), "requires POSIX ps and process groups")
    def test_darwin_process_group_requires_a_timely_complete_sample(self):
        # Delay the first ps exit after it writes the real table. A timeout
        # with plausible output still cannot certify that the group retired.
        observer = """
from pathlib import Path
import subprocess, sys, time
first = Path(sys.argv[1])
if first.exists():
    time.sleep(.2)
subprocess.run(sys.argv[3:], check=True, start_new_session=True)
if first.exists():
    first.unlink()
    time.sleep(float(sys.argv[2]))
"""
        for delay, budget, reason in ((1.2, 10, None), (0, .1, "timeout"),
                                      (4, 10, "descendant_observation_unavailable")):
            with self.subTest(delay=delay), tempfile.TemporaryDirectory() as temp:
                work = Path(temp) / "work"
                work.mkdir()
                first = Path(temp) / "first"
                first.touch()
                ps = (sys.executable, "-c", observer, str(first), str(delay), *node_oracle.DARWIN_PS)
                with patch.object(node_oracle.platform, "system", return_value="Darwin"), \
                        patch.object(node_oracle, "DARWIN_PS", ps):
                    command = node_oracle.supervised([sys.executable, "-c", "pass"], work, budget,
                                                     dict(os.environ), 1024, "regular-files")
                cleanup = command["supervisor_cleanup"]
                before = cleanup["darwin_group"]["before"]
                self.assertGreater(before["logs"]["stdout"]["size_bytes"], 0)
                self.assertEqual(command["supervisor_reason"], reason, command)
                self.assertEqual(command["timed_out"], reason == "timeout")
                self.assertEqual(cleanup["live_group_members_after"], 0)
                if reason == "descendant_observation_unavailable":
                    self.assertIsNone(before["exit_code"])
                    self.assertIsNone(cleanup["complete"])
                else:
                    self.assertEqual(before["exit_code"], 0)
                    self.assertIs(cleanup["complete"], True)

    @unittest.skipUnless(platform.system() == "Darwin", "requires an actual Darwin process group")
    def test_darwin_process_group_retires_an_inherited_writer_and_retains_actual_samples(self):
        for stdio in ("pipes", "regular-files"):
            with self.subTest(stdio=stdio), tempfile.TemporaryDirectory() as temp:
                writer = "import time,os;time.sleep(3);os.write(1,b'late-child-output')"
                command = [sys.executable, "-c", "import subprocess,sys;"
                           f"subprocess.Popen([sys.executable,'-c',{writer!r}]);print('leader done')"]
                result = self.invoke_controlled(Path(temp), command, timeout=1, stdio=stdio)
                product = result["cases"][0]["product"]
                observed = product["command"]
                cleanup = observed["supervisor_cleanup"]
                self.assertEqual((product["status"], observed["supervisor_reason"]), ("run_failed", "timeout"), result)
                self.assertEqual((cleanup["complete"], cleanup["live_group_members_after"]), (True, 0), result)
                raw = cleanup["darwin_group"]
                self.assertGreater(cleanup["retained_processes_before_cleanup"], 0, result)
                self.assertNotEqual(Path(raw["before"]["logs"]["stdout"]["path"]).read_bytes(),
                                    Path(raw["after"]["logs"]["stdout"]["path"]).read_bytes())
                self.assertEqual(Path(observed["stdout_log"]).read_bytes(), b"leader done\n")

    def test_regular_capture_budget_does_not_change_fixture_file_semantics(self):
        with tempfile.TemporaryDirectory() as temp:
            data = self.invoke_controlled(Path(temp), [sys.executable,'-c',
                "from pathlib import Path;Path('effect.bin').write_bytes(b'x'*2000000);print('ok')"],
                stdio='regular-files',extra=['--max-output-bytes','1024'])
            command = data['cases'][0]['product']['command']
            self.assertIsNone(command['supervisor_reason'],data)
            self.assertEqual(command['exit_code'],0)
            self.assertEqual((Path(command['cwd'])/'effect.bin').stat().st_size,2000000)

    def test_writer_finishing_within_deadline_is_captured_before_success(self):
        for stdio in ('pipes','regular-files'):
            with self.subTest(stdio=stdio),tempfile.TemporaryDirectory() as temp:
                child="import time,os;time.sleep(.05);os.write(1,b'completed-child-output')"
                argv=[sys.executable,'-c','import subprocess,sys;subprocess.Popen([sys.executable,"-c",'+repr(child)+'])']
                data=self.invoke_controlled(Path(temp),argv,timeout=2,stdio=stdio)
                command=data['cases'][0]['product']['command']
                self.assertIsNone(command['supervisor_reason'],data)
                self.assertEqual(Path(command['stdout_log']).read_bytes(),b'completed-child-output')

    def test_regular_file_profile_is_explicit_and_captures_outside_fixture_cwd(self):
        with tempfile.TemporaryDirectory() as temp:
            data=self.invoke_controlled(Path(temp),[sys.executable,'-c',"import json;from pathlib import Path;print(json.dumps(sorted(p.name for p in Path('.').iterdir())))"],stdio='regular-files')
            side=data['cases'][0]['product'];command=side['command']
            self.assertEqual(command['exit_code'],0)
            self.assertEqual(command['stdio'],{'stdin':'empty regular file','stdout':'regular file','stderr':'regular file'})
            self.assertEqual(json.loads(Path(command['stdout_log']).read_text(encoding='utf-8')),['assert.mjs'])
            self.assertNotEqual(Path(command['stdout_log']).parent,Path(command['cwd']))
            self.assertEqual(data['status'],'not_run')

    def test_regular_file_output_and_timeout_limits_are_preserved(self):
        for argv,timeout,reason in (([sys.executable,'-c',"print('x'*2000000)"],30,'output_limit'),
                                    ([sys.executable,'-c','import time;time.sleep(5)'],.05,'timeout')):
            with self.subTest(reason=reason),tempfile.TemporaryDirectory() as temp:
                data=self.invoke_controlled(Path(temp),argv,timeout=timeout,stdio='regular-files',extra=['--max-output-bytes','1024'])
                side=data['cases'][0]['product']
                self.assertEqual(side['status'],'run_failed')
                self.assertEqual(side['command']['supervisor_reason'],reason)
                self.assertFalse(side['command']['product_cleanup_claimed'])

    def test_timeout_does_not_claim_product_cleanup(self):
        with tempfile.TemporaryDirectory() as temp:
            data = self.invoke_controlled(Path(temp), [sys.executable, "-c", "import time; time.sleep(5)"], timeout=.05)
            side = data["cases"][0]["product"]
            self.assertEqual(side["status"], "run_failed")
            self.assertEqual(side["command"]["supervisor_reason"], "timeout")
            self.assertFalse(side["command"]["product_cleanup_claimed"])

    def test_report_cannot_overwrite_pinned_inputs(self):
        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp)
            original = cache / "SHASUMS256.txt"
            original.write_bytes(b"retained original")
            run = subprocess.run([sys.executable, str(CLI), "acquire", "--target", "linux-x64",
                "--cache", str(cache), "--report", str(original)], capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual(original.read_bytes(), b"retained original")

    def test_failed_spawn_is_preserved_separately_from_missing_oracle(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = self.invoke_controlled(root, [str(root / "absent-executable"), "{fixture}"])
            self.assertEqual(data["cases"][0]["product"]["status"], "run_failed")
            self.assertEqual(data["cases"][0]["oracle"]["status"], "not_run")

    @unittest.skipUnless(os.environ.get("QAPLET_NODE_ORACLE_CACHE"), "explicit acquired Oracle cache required; no implicit fetch")
    def test_real_oracle_comparisons_reject_each_specific_difference(self):
        cache = Path(os.environ["QAPLET_NODE_ORACLE_CACHE"])
        target = "win-x64" if os.name == "nt" else "linux-x64"
        node = cache / "executables" / target / ("node.exe" if os.name == "nt" else "node")
        fixture = ROOT / "tests/fixtures/node-oracle/observations.mjs"
        for variant, expected in (("normal", "pass"), ("race", "pass"), ("result", "mismatch"),
                                  ("missing-error-field", "mismatch"), ("order", "mismatch"),
                                  ("range", "mismatch"), ("file", "mismatch")):
            evidence = os.environ.get("QAPLET_NODE_ORACLE_EVIDENCE_ROOT")
            directory = Path(evidence) / variant if evidence else None
            if directory:
                directory.mkdir(parents=True, exist_ok=False)
            context = nullcontext(str(directory)) if directory else tempfile.TemporaryDirectory()
            with self.subTest(variant=variant), context as temp:
                root = Path(temp)
                suite = root / "suite.json"
                suite.write_text(json.dumps({"cases": [{"id": "observations", "api": "runner boundary probe",
                    "option": variant, "fixture": str(fixture), "files": ["effect.bin"],
                    "contract": {"exit_code": 0, "stdout": "json", "stderr": "empty"},
                    "normalizations": [{"field": "/cwd", "kind": "cwd-root"}, {"field": "/pid", "kind": "pid"}],
                    "ranges": [{"field": "/elapsed", "min": 0, "max": 10}],
                    "allowed": [{"field": "/race", "values": ["left", "right"]}],
                    "event_orders": [{"field": "/events", "events": ["start", "independent", "finish"],
                                      "before": [["start", "finish"]]}]}]}), encoding="utf-8")
                report = root / "report.json"
                command = [str(node), "--require-module", "--no-addons", "--unhandled-rejections=throw", "{fixture}", variant]
                run = subprocess.run([sys.executable, str(CLI), "run", "--suite", str(suite), "--cache", str(cache),
                    "--target", target, "--report", str(report), "--controlled-probe", "--product-command", json.dumps(command)], capture_output=True)
                data = json.loads(report.read_text(encoding="utf-8"))
                self.assertEqual(data["status"], expected, data)
                self.assertEqual(run.returncode, 0 if expected == "pass" else 1)
                self.assertEqual(data["scope"], "controlled-runner-probe")
                self.assertEqual(data["cases"][0]["oracle"]["fixture"]["sha256"],
                                 data["cases"][0]["product"]["fixture"]["sha256"])

    @unittest.skipUnless(os.environ.get("QAPLET_NODE_ORACLE_CACHE") and shutil.which("gpg") and shutil.which("gpgv"),
                         "explicit original Oracle and GPG tools required")
    def test_valid_signature_from_untrusted_primary_is_rejected(self):
        original = Path(os.environ["QAPLET_NODE_ORACLE_CACHE"])
        evidence = os.environ.get("QAPLET_NODE_ORACLE_EVIDENCE_ROOT")
        retained = Path(evidence) / "foreign-signer" if evidence else None
        if retained:
            retained.mkdir(parents=True, exist_ok=False)
        context = nullcontext(str(retained)) if retained else tempfile.TemporaryDirectory()
        with context as temp:
            root = Path(temp)
            cache, home = root / "cache", root / "gnupg"
            cache.mkdir()
            home.mkdir(mode=0o700)
            for name in ("SHASUMS256.txt", "node-v24.21.0-linux-x64.tar.xz"):
                shutil.copyfile(original / name, cache / name)
            common = ["gpg", "--homedir", str(home), "--batch", "--pinentry-mode", "loopback", "--passphrase", ""]
            generated = subprocess.run([*common, "--quick-generate-key", "Controlled runner signer <oracle-probe@invalid.example>",
                                        "ed25519", "sign", "0"], capture_output=True)
            self.assertEqual(generated.returncode, 0, generated.stderr)
            signed = subprocess.run([*common, "--detach-sign", str(cache / "SHASUMS256.txt")], capture_output=True)
            subprocess.run(["gpgconf", "--homedir", str(home), "--kill", "gpg-agent"], capture_output=True)
            self.assertEqual(signed.returncode, 0, signed.stderr)
            report = root / "report.json"
            run = subprocess.run([sys.executable, str(CLI), "acquire", "--target", "linux-x64", "--cache", str(cache),
                "--keyring", str(home / "pubring.kbx"), "--report", str(report)], capture_output=True)
            data = json.loads(report.read_text(encoding="utf-8"))
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual(data["signature"]["command"]["exit_code"], 0, data)
            self.assertEqual(data["signature"]["verification"], "failed")


if __name__ == "__main__":
    unittest.main()
