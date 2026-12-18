# SPDX-License-Identifier: MIT
"""Check the same-supply native routes for relocation and public C entry."""
from hashlib import sha256
import json
import os
import platform
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import m3_relocated
from m3_checkpoint_c import record_path
from m3_native_matrix import Originals, TARGETS, catalog, replay_relocation_cases
from node_oracle import supervised
from sdk_node_example import ENTRY, HOST, MATRIX, run_cases, runtime_environment, selected_inputs
from workflow_support import identity


class RelocationWorkflow(unittest.TestCase):
    def test_each_native_job_replays_one_ubuntu_built_package_example(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply, native = jobs['supply'], jobs['native']
        build, = [step for step in supply['steps'] if ' build-relocated ' in step.get('run', '')]
        seal, = [step for step in supply['steps'] if step.get('id') == 'seal']
        upload, = [step for step in supply['steps'] if step.get('id') == 'upload-supply']
        self.assertEqual(supply['runs-on'], 'ubuntu-24.04')
        self.assertLess(supply['steps'].index(seal), supply['steps'].index(build))
        self.assertLess(supply['steps'].index(build), supply['steps'].index(upload))
        self.assertEqual(build['if'], "${{ !cancelled() && steps.seal.outcome == 'success' && (needs.m3-plan.outputs.m3_mode != 'targeted' || contains(needs.m3-plan.outputs.m3_groups, 'sdk')) }}")
        self.assertEqual({row['target'] for row in native['strategy']['matrix']['include']}, set(TARGETS))
        run, = [step for step in native['steps'] if ' --lane relocated ' in step.get('run', '')]
        self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")

    def test_entry_and_relocation_have_separate_native_results(self):
        cases = catalog()['cases']
        entry = cases['03-sdk-entry-boundary']
        relocated = cases['43-same-supply-relocated']
        self.assertEqual(entry['c_route'], {'lane': 'relocated', 'modes': ['entry-boundary']})
        self.assertEqual(relocated['c_route']['lane'], 'relocated')
        self.assertNotIn('entry-boundary', relocated['c_route']['modes'])
        for case in (entry, relocated):
            self.assertEqual(set(case['applicable']), set(TARGETS))
            self.assertIsNone(case['route'])


class RelocationCaptureContract(unittest.TestCase):
    def test_extracted_cli_runs_only_after_runtime_preparation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            archive = root / 'qaplet-sdk.zip'
            work = root / 'real parent' / 'qaplet SDK relocated'
            logs = root / 'logs'
            logs.mkdir()
            posix = os.name == 'posix'
            expected = json.dumps({'matrix_sha256': sha256(b'{}').hexdigest()})
            script = (f'#!{sys.executable}\n'
                      'import sys\n'
                      'if sys.argv[1:] == ["capabilities", "--json"]:\n'
                      f'    print({expected!r})\n'
                      'elif sys.argv[1] == "run":\n'
                      '    sys.stderr.write("qaplet: code=14 fixture error\\n")\n'
                      '    sys.exit(1)\n').encode()
            entry = ZipInfo('qaplet.com')
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            host = work / HOST
            matrix = work / MATRIX
            with ZipFile(archive, 'w') as package:
                package.writestr(entry, script)
                for name, data in ((ENTRY, b'fixture'), (MATRIX, b'{}'), (HOST, script)):
                    package.writestr(name, data)
                package.extractall(work)
            cli = work / entry.filename
            members = [{**identity(work / name), 'file': name} for name in (entry.filename, ENTRY, MATRIX)]
            before_archive = identity(archive)
            before_mode = stat.S_IMODE(cli.stat().st_mode)
            if posix:
                self.assertEqual(before_mode & 0o111, 0)
                with self.assertRaises(PermissionError):
                    subprocess.run([cli, 'capabilities', '--json'], check=True, capture_output=True)
                host.chmod(0o755)
                alias = root / 'package parent alias'
                alias.symlink_to(work.parent, target_is_directory=True)
                work = alias / work.name
                host = work / HOST
                cli = work / entry.filename
            package = {'members': members}
            # Python is an executable transport for the script fixture on Windows.
            # The Windows product route itself supplies an empty launcher prefix.
            report = {'host': {'os': platform.system()}, 'commands': [], 'cases': []}
            inputs = selected_inputs(package, identity(host), None)

            def run_fixture(argv, *args, **kwargs):
                if not posix:
                    argv = [sys.executable, *argv]
                return supervised(argv, *args, **kwargs)

            cli.write_bytes(b'replaced CLI')
            with self.assertRaisesRegex(ValueError, 'Supplied bytes differ'):
                run_cases(report, logs, work, host, [], 30, inputs)
            self.assertEqual(stat.S_IMODE(cli.stat().st_mode), before_mode)
            cli.write_bytes(script)

            with (patch('sdk_node_example.host_observation'),
                  patch('sdk_node_example.supervised', side_effect=run_fixture)):
                run_cases(report, logs, work, host, [], 30, inputs)
            self.assertEqual([(case['case_id'], case['status']) for case in report['cases'][-3:]],
                             [('cli-capabilities', 'pass'), ('cli-missing-entry', 'pass'), ('cli-missing-import', 'pass')])
            self.assertEqual(cli.read_bytes(), script)
            self.assertEqual(stat.S_IMODE(cli.stat().st_mode), before_mode | (0o111 if posix else 0))
            self.assertEqual(identity(archive), before_archive)
            with ZipFile(archive) as package:
                self.assertEqual(package.getinfo(entry.filename).external_attr >> 16, 0o100644)


    def test_replay_binds_same_basename_sdk_member_and_selected_loader_independently(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            archive = root / 'qaplet-sdk.zip'
            member_name = 'ape-aarch64.elf'
            with ZipFile(archive, 'w') as package:
                for name in ('qaplet.com', ENTRY, MATRIX, member_name):
                    package.writestr(name, b'sealed SDK helper' if name == member_name else b'{}')
                package.extractall(root / 'package')
            selected = root / member_name
            selected.write_bytes(b'official runtime helper')
            loader = {**identity(selected), 'path': '/supply/official-arm64/' + member_name}
            host = identity(root / 'package/qaplet.com')
            members = {name: {**identity(root / 'package' / name), 'file': name}
                       for name in ('qaplet.com', ENTRY, MATRIX, member_name)}
            package_ref = identity(archive)
            supplier = {'package': {**package_ref, 'members': list(members.values())}}
            missing = root / 'missing import.mjs'
            missing.write_bytes(b"import './absent dependency.mjs';\n")
            execution = '/tmp/qaplet SDK relocated fixture'
            launcher = execution + '/native-launcher/' + member_name
            relocated = {
                name: {**ref, 'path': execution + '/' + path}
                for name, ref, path in (
                    ('host', host, HOST), ('cli', members['qaplet.com'], 'qaplet.com'),
                    ('fixture', members[ENTRY], ENTRY), ('matrix', members[MATRIX], MATRIX),
                    ('loader', loader, 'native-launcher/' + member_name),
                )
            }
            report = {'execution_directory': execution, 'relocated': relocated, 'relocated_after': relocated,
                      'missing_import_fixture': identity(missing), 'cases': [], 'commands': []}
            report_file = root / 'observations.json'
            report_file.touch()

            def reject(observation, reason):
                with self.assertRaisesRegex(ValueError, reason):
                    replay_relocation_cases(Originals([]), identity(report_file),
                                            observation, 'linux-arm64', {'archive': package_ref}, supplier,
                                            host, loader, (), current=True)

            # The fixture ends at the omitted commands, after all selected inputs were validated.
            reject(report, 'requires each original host and CLI case')
            for alternate in ({**members[member_name], 'path': launcher},
                              {**loader, 'path': execution + '/' + member_name}):
                with self.subTest(alternate=alternate):
                    reject({**report, 'relocated_after': {**relocated, 'loader': alternate}},
                           'Relocated path or bytes differ')
            members[member_name].update(sha256=loader['sha256'], size_bytes=loader['size_bytes'])
            reject(report, 'sealed archive member')

    def test_running_leader_cannot_exceed_the_watchdog(self):
        system = platform.system()
        target = "win-x64" if system == "Windows" else "linux-x64"
        if system == "Darwin":
            target = "darwin-arm64" if platform.machine() == "arm64" else "darwin-x64"
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve()
            argv = [sys.executable, "-c", "print('relocated')"]
            environment = runtime_environment(cwd)
            command = supervised(argv, cwd / "cli-file", 30, environment, m3_relocated.OUTPUT_LIMIT,
                                 stdio="regular-files", cwd=cwd)
            command["runtime_environment"] = environment
            command["leader_observation"] = {"running_at_seconds": 29.5, "exited_by_seconds": 32}
            args = (record_path(str(cwd)), "cli-file", str(cwd), target, argv, 0, b"")
            stdout, stderr = m3_relocated.verify_capture(Originals([]), command, *args)
            self.assertEqual(stdout.splitlines(), [b"relocated"])
            self.assertEqual(stderr, b"")

            command["leader_observation"] = {"running_at_seconds": 31, "exited_by_seconds": 32}
            with self.assertRaisesRegex(ValueError, "exceeded its watchdog bounds"):
                m3_relocated.verify_capture(Originals([]), command, *args)
