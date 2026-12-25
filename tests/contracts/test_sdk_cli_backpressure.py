"""Supplied CLI subprocess and reporting contracts."""
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import m2_cli_relay
import m2_tty_terminal
import sdk
import sdk_cli


class WindowsCLIReportContract(unittest.TestCase):
    def test_cli_build_rejects_wrong_attempt_missing_duplicate_and_forged_fixtures(self):
        from build_ape import BuildError
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            ci = dict(commit="a" * 40, run_id="12", run_attempt="1", workflow="Qualification", runner_name="test",
                      runner_os="Linux", runner_arch="X64", image_os="ubuntu", image_version="1")
            producer = dict(sdk={}, sdk_recipe=dict(git_commit=ci["commit"]), input_lock={}, package={},
                            controlled_probe=False, ci=ci)
            reference = dict(sha256="b" * 64, size_bytes=123)
            report = dict(ci=ci, producer_report=reference)
            rows = []
            for suffix in ("host", "output-observer", "relay-retirement", "posix-relay"):
                name = "qaplet-cli-" + suffix
                file = root / (name + ".com")
                file.write_bytes(name.encode())
                rows.append(dict(sdk_cli.identity(file), name=name, audit=dict(status="pass")))
            build = dict(producer, status="pass", report_kind="qaplet-sdk", scope="cli-build", cases=[],
                         producer_report=reference, host=dict(os="Linux"), artifacts=rows)
            self.assertEqual(sdk_cli.checked_build(producer, build, report, root), rows)
            for change in [dict(ci=dict(ci, run_attempt="2")), dict(scope="cli-consume"), dict(cases=[{}]),
                           dict(artifacts=rows[1:]), dict(artifacts=[*rows[1:], rows[1]]), dict(input_lock={"x": 0}),
                           dict(producer_report=dict(reference, size_bytes=124)),
                           dict(artifacts=[*rows[1:], dict(rows[0], audit=dict(status="fail"))])]:
                with self.subTest(change=change), self.assertRaises(BuildError):
                    sdk_cli.checked_build(producer, dict(build, **change), report, root)
            file.write_bytes(b"changed")
            with self.assertRaises(BuildError):
                sdk_cli.checked_build(producer, build, report, root)

    def test_cli_readback_requires_each_scope_and_its_exact_commands(self):
        from verification_qualification import windows_cli_inventory
        from m2_native_matrix import preview_additions
        cli = json.loads((ROOT / "scripts/m2_native_catalog.json").read_bytes())["platforms"]["Windows"]["cli"]
        diagnostics = ("node-null-stdin-write-only", "node-null-stdin-readable", "node-null-stdin-eof",
                       "relay-egress-ready-held-distinct", "relay-egress-ready-held-aliased",
                       "relay-egress-relay-released-after-cutoff", "relay-egress-multichunk-deadline",
                       "relay-egress-writer-return-held", "node-implicit-drive")
        for scope, names in (("run", [*cli, *preview_additions(True)]),
                             ("windows-cli-diagnostics", ["qaplet-cli." + name for name in diagnostics])):
            rows = [dict(case_id=name, commands=[dict(cwd=name)]) for name in names]
            commands = [r["commands"][0] for r in rows]
            report = dict(scope=scope, cases=rows, commands=commands)
            self.assertEqual(set(windows_cli_inventory(report)), set(names))
            for change in (dict(cases=rows[:-1], commands=commands[:-1]), dict(cases=rows + rows[:1]),
                           dict(scope="m3-windows-diagnostics"), dict(commands=commands + commands[:1]),
                           dict(commands=commands[1:]), dict(commands=[*commands[1:], commands[0]])):
                with self.subTest(scope=scope, change=change.keys()), self.assertRaises(ValueError):
                    windows_cli_inventory(dict(report, **change))

    def test_windows_wait_wrap_tracks_the_frozen_process_fixture_in_both_readers(self):
        from m2_native_matrix import auxiliary_units
        from sdk_m2_guest import special_build_units
        original = dict(file="sdk/process-faults.c", size_bytes=25614,
                        sha256="a6af4f81941674cabe5170a652136acb624d15ed1739fc8d5702db875de70c78")
        for row in (original, dict(original, sha256="a" * 64), dict(original, size_bytes=25615)):
            producer = dict(sdk=dict(components=[row]))
            expected = list(sdk.process_fault_wraps(producer["sdk"]))
            self.assertEqual("WaitForSingleObject" in expected, row != original)
            for select in (auxiliary_units, special_build_units):
                self.assertEqual(select("fault", producer)["qaplet-process-faults"]["wrapped_symbols"], expected)

    def test_windows_diagnostics_have_a_separate_inventory_and_fail_with_their_cases(self):
        legacy = [
            'sdk-results', *(row[0] for row in sdk.CLI_CASES), 'file-entry-copy', 'file-binary-background',
            'synchronous-pipes-unsupported', 'large-result-restored', 'final-output-broken', 'final-output-invalid',
            'process-dual-channel', 'process-read-backpressure', 'ordinary-process-error', 'background-allocation',
            'terminal-normal', 'terminal-error', 'terminal-budget', 'terminal-unicode', 'overlapped-normal-value',
            'overlapped-normal-diagnostic', 'overlapped-observer-value', 'overlapped-observer-diagnostic',
            'overlapped-unknown-completion', 'relay-retirement-released', 'relay-retirement-held',
        ]
        egress = [
            'relay-egress-ready-held-distinct', 'relay-egress-ready-held-aliased',
            'relay-egress-relay-released-after-cutoff', 'relay-egress-multichunk-deadline', 'relay-egress-writer-return-held',
        ]
        diagnostics = ['node-null-stdin-write-only', 'node-null-stdin-readable', 'node-null-stdin-eof',
                       *egress, 'node-implicit-drive']
        host = {'os': 'Windows', 'cpu': 'x86_64', 'execution_arch': 'x86_64', 'execution_mode': 'native',
                'kernel': 'fixture', 'page_size': 4096}
        execute = sdk_cli.execute

        def record(report, names):
            report['cases'].extend({'case_id': 'qaplet-cli.' + name, 'status': 'fail' if name == failure else 'pass'}
                                   for name in names)

        def record_process(args, report, directory, name, *argv, **options):
            if name in diagnostics[:3]:
                refused = name == 'node-null-stdin-write-only'
                self.assertEqual(options['null_stdin'], 'wb' if refused else 'rb')
                with patch.object(sdk_cli.subprocess, 'Popen') as popen, \
                        patch.object(sdk_cli.subprocess, 'CREATE_NO_WINDOW', 0x08000000, create=True):
                    popen.return_value.returncode = 1 if refused else 0
                    stdout = b'windows-cli-pass\n' if name == 'node-null-stdin-eof' else b''
                    popen.return_value.communicate.return_value = (stdout, b'qaplet: code=6 UNSUPPORTED\n' if refused else b'')
                    execute(args, report, directory, name, *argv, **options)
                    self.assertEqual(popen.call_args.kwargs['stdin'].mode, options['null_stdin'])
                return
            record(report, [name])

        def record_output(_args, report, _directory, _cli, _observer):
            record(report, ['overlapped-normal-value', 'overlapped-normal-diagnostic', 'overlapped-observer-value',
                            'overlapped-observer-diagnostic', 'overlapped-unknown-completion'])

        def record_relay(_args, report, _directory, _relay, _help):
            record(report, ['relay-retirement-released', 'relay-retirement-held'])

        def record_egress(_args, report, _directory, _relay, _help):
            record(report, egress)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            package, controlled = root / 'package', root / 'controlled'
            package.mkdir()
            controlled.mkdir()
            for path in (package / 'qaplet.com', package / 'qaplet-host.com', controlled / 'qaplet-cli-host.com',
                         controlled / 'qaplet-cli-relay-retirement.com'):
                path.write_bytes(b'distributed fixture')
            producer, consumer = root / 'producer.json', root / 'consumer.json'
            producer.write_text(json.dumps({'status': 'pass', 'sdk': {}, 'sdk_recipe': {}}), encoding='utf-8')
            artifact = sdk_cli.identity(controlled / 'qaplet-cli-relay-retirement.com')
            consumer.write_text(json.dumps({'status': 'pass', 'scope': 'cli-consume', 'artifacts': [dict(artifact, audit={'status': 'pass'})]}),
                                encoding='utf-8')
            inputs = ['--producer', str(producer), '--consumer', str(consumer), '--artifact-dir', str(controlled),
                      '--supplied-host', str(package / 'qaplet-host.com'), '--expected-os', 'Windows']
            output_driver = SimpleNamespace(append_cases=record_output)
            conpty = ({'exit_code': 0, 'timed_out': False, 'error': None, 'cleanup': {}}, b'')
            with patch.object(sdk_cli, 'os', SimpleNamespace(name='nt', devnull=os.devnull)), patch.object(sdk_cli, 'host_facts', return_value=host), \
                    patch.object(sdk, 'check_package'), patch.object(sdk_cli, 'execute', side_effect=record_process), \
                    patch.object(m2_tty_terminal, 'conpty', return_value=conpty), \
                    patch.dict(sys.modules, {'m2_cli_output': output_driver}), \
                    patch.object(m2_cli_relay, 'append_cases', side_effect=record_relay), \
                    patch.object(m2_cli_relay, 'append_egress_cases', side_effect=record_egress):
                for scope, options, cases, failure in (
                        ('run', [], legacy, None),
                        ('windows-cli-diagnostics', ['run', '--windows-cli-diagnostics'], diagnostics, None),
                        ('windows-cli-diagnostics', ['run', '--windows-cli-diagnostics'], diagnostics, egress[0]),
                        ('windows-cli-diagnostics', ['run', '--windows-cli-diagnostics'], diagnostics, 'node-implicit-drive')):
                    with self.subTest(scope=scope, failure=failure):
                        output = root / (failure or scope) / 'run.json'
                        with patch.object(sys, 'argv', ['sdk_cli.py', *options, *inputs, '--report', str(output)]):
                            status = sdk_cli.main()
                        report = json.loads(output.read_bytes())
                        self.assertEqual(report['scope'], scope)
                        self.assertEqual([row['case_id'] for row in report['cases']], ['qaplet-cli.' + name for name in cases])
                        if options:
                            for case in report['cases'][:3]:
                                self.assertEqual(case['status'], 'pass')
                                self.assertIsNone(case['native_cleanup_complete'])
                            self.assertEqual(status, bool(failure))
                            self.assertEqual(report['status'], 'fail' if failure else 'pass')


@unittest.skipUnless(os.environ.get('QAPLET_CLI_COPY_PRODUCT') and os.environ.get('QAPLET_CLI_COPY_HOST'),
                     'Explicit Ubuntu-built CLI and external public CLI host required')
class SuppliedCLICopy(unittest.TestCase):
    def test_atomic_read_refusal_retries_then_preserves_both_exact_channels(self):
        cli = Path(os.environ['QAPLET_CLI_COPY_PRODUCT']).resolve()
        host = Path(os.environ['QAPLET_CLI_COPY_HOST']).resolve()
        loader = [os.environ['QAPLET_CLI_COPY_LOADER']] if os.environ.get('QAPLET_CLI_COPY_LOADER') else []
        source = sdk_cli.dual_channel_source([*loader, str(host), '--m2-cli-emit'], controlled_read=True)
        with tempfile.TemporaryDirectory(prefix='qaplet-cli-read-refusal-') as temporary:
            report = {'cases': [], 'commands': []}
            emit = bytes(range(256)) * 512
            sdk_cli.execute(SimpleNamespace(timeout=30), report, Path(temporary), 'copy',
                            [*loader, cli, 'eval', '--source', source], 0, emit + b'ENTRY\n', emit)
            self.assertEqual(report['cases'][0]['status'], 'pass', report['cases'][0])


if __name__ == '__main__':
    unittest.main()
