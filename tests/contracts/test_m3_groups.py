from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import m3_ci
import m3_groups
import m3_native_matrix as matrix
from workflow_support import identity, write_json


class GroupContracts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.output = self.root / 'results'
        self.supply = self.root / 'supply'
        self.common = ['--supply', str(self.supply), '--commit', 'a' * 40, '--runner', 'windows-2022']

    def cli(self, *args, output):
        argv = ['m3_ci.py', *args, *self.common, '--target', 'win-x64', '--output', str(output)]
        with patch.object(sys, 'argv', argv), redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            return m3_ci.main()

    def replay(self, lane, group, target, profile=None):
        args = SimpleNamespace(lane=lane, target=target, commit='a' * 40, runner='windows-2022',
                               oracle_cache=self.root / 'cache', oracle_receipt=self.root / 'acquisition.json',
                               development_profile=profile, policy_version=3)
        report = dict(scope=lane, target=target, host={'os': 'Windows', 'execution_arch': 'x86_64'}, invocations=[])
        supply, lineage, loader = self.native_supply(args, report, self.output)
        m3_ci.run_supplied(args, report, self.output, supply, lineage, loader, group=group)
        return report

    def test_console_requires_every_case_once(self):
        names = [prefix + mode for prefix in ('windows-console-', 'windows-cli-')
                 for mode in ('control', 'log', 'wait', 'menu', 'destroy')]
        names.extend('qaplet-cli.node-null-stdin-' + mode for mode in ('write-only', 'readable', 'eof'))
        names.extend(['qaplet-cli.process-read-backpressure', 'qaplet-cli.process-dual-channel'])
        cases = [dict(case_id=name, status='pass', required=True) for name in names]
        m3_groups.check_console(dict(cases=cases))
        for bad in (cases[:-1], cases[:-1] + cases[:1], cases + cases[:1],
                    cases[:-1] + [dict(cases[-1], status='not_run')], [dict(cases[0], required=False)] + cases[1:]):
            with self.assertRaises(ValueError):
                m3_groups.check_console(dict(cases=bad))

    def signed_acquisition(self, target):
        logs = {name: {'path': f'/ubuntu/oracle/acquisition-raw/signature.{name}.log'}
                for name in ('stdout', 'stderr')}
        signature = dict(verification='verified', original={'path': '/ubuntu/cache/SHASUMS256.txt.sig'},
                         keyring={'path': '/ubuntu/oracle/release-key.gpg'}, command={'logs': logs})
        acquisition = dict(status='pass', signature=signature, checksums={'path': '/ubuntu/cache/SHASUMS256.txt'},
                           lock={'path': '/ubuntu/toolchains/node-oracle.lock.json'},
                           targets={target: {'status': 'verified'}})
        write_json(self.root / 'acquisition.json', acquisition)

    def native_supply(self, args, report, output):
        lineage = dict(workspace='/ubuntu', supplier={'path': '/ubuntu/out/m3-ci/supply/sdk/build.json'})
        write_json(self.supply / 'lineage.json', lineage)
        report.update(source=args.commit, recipe='b' * 64, sdk='c' * 64, lineage=identity(self.supply / 'lineage.json'))
        return self.supply, lineage, []

    def test_profile_replay_requires_exact_warmup_counts_and_paths(self):
        def invoke(argv, report):
            mode = report['scope']
            self.assertNotIn('--short', argv)
            self.assertNotIn('--allow-short', argv)
            self.assertNotIn('--platform', argv)
            self.assertEqual(argv[argv.index('--development-profile') + 1], profile)
            if argv[2] == 'run':
                self.assertEqual(int(argv[argv.index('--count') + 1]), counts[mode])
                self.assertEqual(argv[argv.index('--mode') + 1], mode)
                if fault == 'command':
                    return 1
                write_json(argv[argv.index('--output-dir') + 1] / 'report.json', dict(mode=mode, status='observed'))
            else:
                self.assertEqual(argv[2], 'verify-run')
                self.assertEqual(argv[argv.index('--expect-source') + 1], 'a' * 40)
                measured = dict.fromkeys(('load', 'cancel', 'error'), counts['mixed'] // 3 if mode == 'mixed' else 0)
                receipt = dict(status='pass', mode=mode, scope='development', validation_profile=profile,
                               policy_version=3, release_ready=False, run=identity(argv[argv.index('--run') + 1]),
                               source=report['source'], recipe=report['recipe'], sdk=report['sdk'],
                               warmup_count=3, count=counts[mode], measured_workloads=measured)
                if fault == 'outcomes' and mode == 'mixed':
                    measured.update(cancel=0, load=2 * measured['load'])
                if fault == 'version':
                    receipt['policy_version'] = 2
                if fault == 'run':
                    receipt['run']['sha256'] = '0' * 64
                if fault == 'warmup':
                    receipt['warmup_count'] = 2
                if fault == 'count':
                    receipt['count'] -= 1
                if fault == 'scope':
                    receipt['scope'] = 'sensitivity'
                if fault == 'profile':
                    receipt['validation_profile'] = 'qualification'
                write_json(argv[argv.index('--report') + 1], receipt)
            return 0

        for profile, lifecycle, mixed in [('fast', 3, 3), ('integration', 5, 6)]:
            counts = dict(lifecycle=lifecycle, mixed=mixed)
            for mode in counts:
                for fault in ('none', 'count', 'scope', 'outcomes', 'profile', 'warmup', 'command', 'version', 'run'):
                    if fault == 'outcomes' and mode != 'mixed':
                        continue
                    self.output = self.root / f'{profile}-{mode}-{fault}'
                    with self.subTest(profile=profile, lane=mode, fault=fault), patch.object(m3_ci, 'invoke', side_effect=invoke):
                        if fault == 'command':
                            self.assertEqual(self.replay(mode, 'endurance', 'win-x64', profile)['exit_code'], 1)
                        elif fault != 'none':
                            with self.assertRaises(ValueError):
                                self.replay(mode, 'endurance', 'win-x64', profile)
                        else:
                            report = self.replay(mode, 'endurance', 'win-x64', profile)
                            self.assertEqual(report['status'], 'pass')
                            self.assertEqual(report['workload']['count'], counts[mode])

    def test_qualification_keeps_original_counts_and_platform_roles(self):
        with patch.object(m3_ci, 'native_supply', self.native_supply):
            for lane, count in [('lifecycle', 1000), ('mixed', 100), ('full-mixed', 10000), ('soak', 3600)]:
                with patch.object(m3_ci, 'invoke', return_value=1) as child:
                    self.assertEqual(self.cli('run', '--lane', lane, output=self.root / lane), 1)
                    command = child.call_args.args[0]
                    self.assertNotIn('--short', command)
                    self.assertNotIn('--development-profile', command)
                    self.assertEqual('--platform' in command, lane in ('lifecycle', 'mixed'))
                    self.assertEqual(command[command.index('--count') + 1], str(count))

    def test_files_differential_uses_exact_applicable_suites_and_replays_originals(self):
        target = 'win-x64'
        self.signed_acquisition(target)
        suites = set(m3_groups.oracle_suites('files', target))
        self.assertTrue({matrix.m3_sync_files.SUITE, 'tests/fixtures/node-oracle/fs-async-suite.json',
                         matrix.DIRECTORY_METADATA, matrix.DIRECTORY_MUTATIONS, matrix.PATH_URL} <= suites)
        self.assertNotIn(matrix.PROMISE_HOOKS, suites)
        self.assertIn(matrix.PROMISE_HOOKS, m3_groups.oracle_suites('files', 'linux-x64'))
        expected = {name: case['route'] for name, case in matrix.catalog()['cases'].items()
                    if target in case['applicable'] and case['route'] and case['route']['suite'] in suites}

        def invoke(argv, report):
            if argv[2] == 'oracle':
                self.assertNotIn('--current-ci', argv)
                self.assertNotIn('--controlled-probe', argv)
                self.assertCountEqual([argv[i + 1] for i, arg in enumerate(argv) if arg == '--suite'], suites)
                selected = suites - {matrix.PATH_URL} if fault == 'index' else suites
                write_json(argv[argv.index('--output-dir') + 1] / 'index.json',
                           dict(suites=dict.fromkeys(selected), suite_statuses=dict.fromkeys(selected, 'pass')))
                return 0
            self.assertEqual(argv[2], 'evaluate')
            self.assertIn('/ubuntu/out/m3-ci/supply=' + self.supply.as_posix(), argv)
            self.assertIn('/ubuntu/cache=' + (self.root / 'cache').as_posix(), argv)
            self.assertIn('/ubuntu/oracle=' + self.root.as_posix(), argv)
            cases = {name: {} for name in suites}
            for route in expected.values():
                cases[route['suite']].update(dict.fromkeys(route['cases'], 'pass'))
            passed = sorted(expected.keys() - {matrix.m3_sync_files.WINDOWS_FILEMAP})
            if fault == 'case':
                passed.pop()
            if fault == 'supplement':
                del cases[matrix.m3_sync_files.SUITE][matrix.m3_sync_files.WINDOWS_FILEMAP]
            if fault == 'skipped':
                cases[matrix.PATH_URL]['08-path-resolution'] = 'not_run'
            row = dict(target=target, oracle=dict(errors={}, replayed_suites=cases),
                       cases={'pass': passed, 'nonpassing': {}})
            write_json(argv[argv.index('--report') + 1], dict(scope='ci-partial', status='incomplete', native=[row]))
            return 1

        with patch.object(m3_ci, 'invoke', side_effect=invoke):
            for fault in ('none', 'index', 'case', 'skipped', 'supplement'):
                self.output = self.root / fault
                with self.subTest(fault=fault):
                    if fault == 'none':
                        self.assertEqual(self.replay('oracle', ['files'], target)['status'], 'pass')
                    else:
                        with self.assertRaises(ValueError):
                            self.replay('oracle', ['files'], target)
        with patch.object(m3_ci, 'invoke', return_value=1) as child:
            self.output = self.root / 'formal'
            with self.assertRaises(FileNotFoundError):
                self.replay('oracle', None, target)
            self.assertIn('--current-ci', child.call_args.args[0])
            self.assertNotIn('--suite', child.call_args.args[0])
