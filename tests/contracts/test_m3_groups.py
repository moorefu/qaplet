from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import ci_targeted
import m3_ci
import m3_groups
import m3_native_matrix as matrix
from workflow_support import identity, read_json, write_json


class GroupContracts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.output = self.root / 'results'
        self.supply = self.root / 'supply'
        self.common = ['--supply', str(self.supply), '--commit', 'a' * 40, '--runner', 'windows-2022']
        self.oracle = ['--oracle-cache', str(self.root / 'cache'), '--oracle-receipt', str(self.root / 'acquisition.json')]

    def plan_args(self, profile):
        return ['--development-profile', profile, '--policy-version', '3',
                '--plan-scope', 'development', '--plan-id', 'f' * 64]

    def cli(self, *args, profile='integration', target='win-x64', output=None):
        from ci_tiers import M3_TARGETS, NATIVE
        runner = NATIVE[M3_TARGETS.index(target)]['runner']
        if args[0] == 'groups':
            args = (*args, *self.plan_args(profile))
        argv = ['m3_ci.py', *args, *self.common[:-1], runner, '--target', target, '--output', str(output or self.output)]
        with patch.object(sys, 'argv', argv), \
                redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            return m3_ci.main()

    def summary(self):
        return read_json(self.output / 'groups.json')

    def test_groups_explicit_bounded_and_separate_from_run(self):
        for args in ([], ['--groups', ''], ['--groups', 'files,'], ['--groups', 'files,files'],
                     ['--groups', 'engine,unknown'], ['--groups', 'soak'], ['--groups', 'full-mixed'],
                     ['--groups', 'engine', '--lane', 'startup']):
            with self.subTest(args=args), self.assertRaises(SystemExit) as failure:
                self.cli('groups', *args)
            self.assertEqual(failure.exception.code, 2)
        with self.assertRaises(SystemExit):
            self.cli('groups', '--groups', 'files', target='linux-arm64')
        with self.assertRaises(SystemExit):
            self.cli('run', '--lane', 'startup', '--groups', 'engine')
        self.assertFalse(self.output.exists())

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

    def test_all_groups_select_existing_native_routes_on_both_targets(self):
        expected = {'engine', 'modules', 'files', 'buffer-stream', 'process', 'terminal', 'sdk',
                    'applications', 'endurance'}
        self.assertEqual(set(m3_groups.LANES), expected)
        self.assertEqual({g for g, lanes in m3_groups.LANES.items() if 'oracle' in lanes}, m3_groups.SUITES.keys())
        self.assertTrue({'files-c', 'sync-files-c', 'async-files-c', 'path-url-c', 'oracle'}
                        <= set(m3_groups.LANES['files']))
        self.assertEqual(m3_groups.LANES['endurance'], ('lifecycle', 'mixed'))
        inputs = [*self.oracle, '--npm-cache', 'npm', '--npm-receipt', 'npm.json',
                  '--typescript-archive', 'compiler.tgz', '--typescript-receipt', 'typescript.json']
        for target in ('linux-x64', 'win-x64'):
            applicable = set(matrix.current_ci_suites(target, matrix.catalog()))
            for group, lanes in m3_groups.LANES.items():
                with self.subTest(group=group, target=target), patch.object(m3_ci, 'run', return_value=0):
                    self.assertTrue(lanes)
                    self.assertFalse({'full-mixed', 'soak'} & set(lanes))
                    for lane in lanes:
                        self.assertEqual(self.cli('run', '--lane', lane, *inputs, target=target), 0)
                    if 'oracle' in lanes:
                        self.assertLess(set(m3_groups.oracle_suites(group, target)), applicable)

    def test_targeted_public_replay_requires_the_original_command_and_stdout(self):
        reader = m3_ci.m3_buffer_c
        build = self.supply / reader.SCOPE
        binary = build / 'artifacts' / (reader.HOST + '.com')
        binary.parent.mkdir(parents=True)
        binary.write_bytes(b'host')
        fixtures = {f'{reader.FIXTURES}/{name}': build / 'inputs' / reader.FIXTURES / name
                    for name in reader.REVIEWED_FIXTURES}
        entry = fixtures[reader.ENTRY]
        entry.parent.mkdir(parents=True)
        entry.write_bytes(b'fixture')
        sealed = dict(source='source', recipe='recipe', sdk='sdk', supplier={'path': '/ubuntu/supply/sdk/build.json'})
        write_json(self.supply / 'lineage.json', sealed)
        write_json(build / 'build.json', {})
        lane = dict(sealed, schema='qaplet-m3-ci-lane.v1', target='win-x64', scope=reader.SCOPE, formal_m3=False,
                    ci=None, commands=[], host=dict(os='Windows', cpu='x86_64', execution_arch='x86_64',
                    execution_mode='native', kernel='10', page_size=4096), workspace=str(ROOT),
                    loader={'status': 'not_applicable', 'route': 'Windows PE CreateProcess'},
                    lineage=identity(self.supply / 'lineage.json'))

        def capture(directory, name, kind, artifact, fixture, argv, expected):
            cwd = directory / name
            cwd.mkdir()
            raw = {}
            for key, filename in reader.STREAMS.items():
                path = cwd / filename
                path.write_bytes(expected.encode() if key == 'stdout' else b'')
                raw[key] = identity(path)
            command = dict(argv=list(map(str, argv)), cwd=str(cwd), exit_code=0, timed_out=False, timeout_seconds=30,
                           stdio='actual regular files', started_at='2026-01-01T00:00:00Z', finished_at='2026-01-01T00:00:01Z',
                           stdin=raw['stdin'], stdout_log=raw['stdout']['path'], stderr_log=raw['stderr']['path'])
            return dict(kind=kind, artifact=identity(artifact), fixture=identity(fixture), command=command, raw=raw)

        self.output.mkdir()
        with patch.object(reader, 'verify_build', return_value=({'ci': None}, {reader.HOST: binary}, fixtures)), \
                patch.object(reader.public_c, 'capture_case', side_effect=capture):
            reader.run(self.output, self.supply, [], lane, sealed, matrix.Originals([]))
            self.assertEqual(lane['status'], 'pass')

            def check():
                ci_targeted.LaneReplay(self.supply, sealed, {}).check(lane, self.output)

            check()
            row = lane['cases'][reader.EXECUTION]
            for change in (dict(argv=[]), dict(timed_out=True), dict(exit_code=1)):
                with patch.dict(row['command'], change), self.assertRaises(ValueError):
                    check()
            with patch.dict(lane, cases={}), self.assertRaises(ValueError):
                check()
            stdout = Path(row['command']['stdout_log'])
            stdout.write_bytes(b'x' * len(reader.SUCCESS))
            row['raw']['stdout'] = identity(stdout)
            with self.assertRaises(ValueError):
                check()

    def signed_acquisition(self, target):
        logs = {name: {'path': f'/ubuntu/oracle/acquisition-raw/signature.{name}.log'}
                for name in ('stdout', 'stderr')}
        signature = dict(verification='verified', original={'path': '/ubuntu/cache/SHASUMS256.txt.sig'},
                         keyring={'path': '/ubuntu/oracle/release-key.gpg'}, command={'logs': logs})
        acquisition = dict(status='pass', signature=signature, checksums={'path': '/ubuntu/cache/SHASUMS256.txt'},
                           lock={'path': '/ubuntu/toolchains/node-oracle.lock.json'},
                           targets={target: {'status': 'verified'}})
        write_json(self.root / 'acquisition.json', acquisition)

    def test_targeted_oracle_rechecks_selected_suites_and_case_observations(self):
        target = 'win-x64'
        suites = m3_groups.oracle_suites('engine', target)
        cases = {suite: {} for suite in suites}
        passed = []
        for name, contract in matrix.catalog()['cases'].items():
            route = contract['route']
            if target in contract['applicable'] and route and route['suite'] in suites:
                cases[route['suite']].update(dict.fromkeys(route['cases'], 'pass'))
                if not contract.get('c_route') and not contract.get('native_route'):
                    passed.append(name)
        cli = self.supply / m3_ci.CLI
        cli.parent.mkdir(parents=True)
        cli.write_bytes(b'cli')
        sealed = dict(schema=matrix.CI_SUPPLY, primary_artifacts=[identity(cli)], status='pass',
                      workspace='/ubuntu', supplier={'path': '/ubuntu/out/m3-ci/supply/sdk/build.json'})
        write_json(self.supply / 'lineage.json', sealed)
        handoff = identity(self.supply / 'lineage.json')
        self.signed_acquisition(target)
        source, cache = self.root / 'acquisition.json', self.root / 'cache'
        acquired = identity(source)
        replay = ci_targeted.LaneReplay(self.supply, sealed, dict(oracle_receipt=source, oracle_cache=cache))
        index = self.output / 'oracle/index.json'
        selection, result = self.output / 'selection.json', self.output / 'matrix.json'
        statuses = dict.fromkeys(suites, 'pass')
        host = dict(os='Windows', cpu='x86_64', execution_arch='x86_64', execution_mode='native', kernel='10', page_size=4096)
        write_json(index, dict(target=target, host=host, cli=identity(cli), loader=None, acquisition=acquired,
                               handoff=handoff, suites=dict.fromkeys(suites), suite_statuses=statuses))
        write_json(selection, dict(schema='qaplet-m3-native-selection.v1', handoff=handoff,
                                   oracle_acquisition=acquired, native={target: {'oracle': identity(index)}}))
        driver = [sys.executable, str(ROOT / 'scripts/m3_native_matrix.py')]
        collect = [*driver, 'oracle', '--target', target, '--handoff', handoff['path'], '--cli', str(cli),
                   '--cache', str(cache), '--acquisition', str(source), '--output-dir', str(index.parent)]
        for suite in suites:
            collect.extend(('--suite', suite))
        evaluate = list(map(str, m3_ci.oracle_evaluation(self.output, self.supply, sealed, read_json(source),
                                                        source, cache, targeted=True)))
        lane = dict(target=target, feedback_group='engine', result=identity(index), lineage=handoff, exit_code=0,
                    scope='oracle', host=host, loader=dict(status='not_applicable', route='Windows PE CreateProcess'),
                    invocations=[dict(argv=collect, exit_code=0), dict(argv=evaluate, exit_code=1)],
                    oracle_suites=statuses, verified_cases=passed)
        row = dict(target=target, oracle=dict(errors={}, replayed_suites=cases), cases={'pass': passed, 'nonpassing': {}})

        def check():
            write_json(result, dict(scope='ci-partial', status='incomplete', native=[row], selection=identity(selection)))
            lane['raw_replay'] = identity(result)
            replay.check(lane, self.output)

        def observations(originals, reference, suite, *args, **kwargs):
            return {name: dict(status=status) for name, status in cases[suite].items()}

        with patch.object(matrix, 'oracle_suite', side_effect=observations):
            check()
            relative = collect.copy()
            relative[relative.index('--cache') + 1] = cache.name
            relative[relative.index('--acquisition') + 1] = source.name
            with patch.object(matrix, 'ROOT', self.root), patch.dict(lane['invocations'][0], argv=relative):
                ci_targeted.check_invocations(lane, [(collect, 0), (evaluate, 1)])
            for flag in ('--cli', '--cache', '--acquisition', '--handoff'):
                i = collect.index(flag)
                with patch.dict(lane['invocations'][0], argv=collect[:i + 1] + ['other'] + collect[i + 2:]), \
                        self.assertRaisesRegex(ValueError, 'targeted command'):
                    check()
            for argv in (evaluate[:-2], evaluate + evaluate[-2:], evaluate[:-4] + evaluate[-2:] + evaluate[-4:-2]):
                with patch.dict(lane['invocations'][1], argv=argv), self.assertRaisesRegex(ValueError, 'targeted command'):
                    check()
            with patch.dict(lane, verified_cases=passed[:-1]), self.assertRaises(ValueError):
                check()
            with patch.dict(lane['invocations'][1], exit_code=0), self.assertRaises(ValueError):
                check()
            with patch.dict(lane, oracle_suites={}), self.assertRaises(ValueError):
                check()
            observed = cases[suites[0]]
            with patch.dict(observed, {next(iter(observed)): 'not_run'}), self.assertRaises(ValueError):
                check()
            observed.pop(next(iter(observed)))
            with self.assertRaises((KeyError, ValueError)):
                check()

    def test_missing_supply_and_missing_inputs_fail_and_keep_all_results(self):
        command = [sys.executable, '-B', str(ROOT / 'scripts/m3_ci.py'), 'groups', '--groups', 'files,applications',
                   *self.plan_args('integration'), *self.common, '--target', 'win-x64', '--output', str(self.output)]
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)
        result = self.summary()
        self.assertEqual(result['status'], 'fail')
        self.assertIn('files/sync-files-c', result['failed_lanes'])
        self.assertIn('files/sync-files-c', result['missing_lanes'])
        self.assertEqual(Path(result['lanes']['files/sync-files-c']['missing_file']), self.supply / 'sdk/build.json')
        self.assertIn('files/oracle', result['missing_lanes'])
        self.assertIn('applications/commander-host', result['missing_lanes'])
        self.assertIn('npm', result['lanes']['applications/commander-host']['reason'])
        self.assertEqual(result['lanes']['files/oracle']['status'], 'not_run')
        self.assertEqual(self.cli('groups', '--groups', 'sdk', *self.oracle, output=self.root / 'sdk'), 1)
        row = read_json(self.root / 'sdk/groups.json')['lanes']['sdk/typed-capabilities']
        self.assertIn('TypeScript', row['reason'])
        with self.assertRaises(SystemExit):
            self.cli('groups', '--groups', 'engine')
        self.assertEqual(self.summary(), result)

    def native_supply(self, args, report, output):
        lineage = dict(workspace='/ubuntu', supplier={'path': '/ubuntu/out/m3-ci/supply/sdk/build.json'})
        write_json(self.supply / 'lineage.json', lineage)
        report.update(source=args.commit, recipe='b' * 64, sdk='c' * 64, lineage=identity(self.supply / 'lineage.json'))
        return self.supply, lineage, []

    def test_nonpassing_receipt_exit_timeout_missing_or_wrong_source_never_pass(self):
        def run(args, *, group):
            if args.lane == 'clack':
                raise subprocess.TimeoutExpired('clack', 1)
            if args.lane == 'commander-host':
                return 0
            receipt = dict(**m3_groups.plan_fields(args), schema='qaplet-m3-ci-lane.v1', scope=args.lane, feedback_group=group,
                           formal_m3=False, target=args.target, source=args.commit, status='pass',
                           recipe='recipe', sdk='sdk', lineage={'sha256': 'b' * 64})
            if args.lane == 'commander':
                receipt['status'] = 'cancelled'
            if args.lane == 'builtin-capabilities':
                receipt['source'] = 'd' * 40
            if args.lane == 'relocated':
                receipt['status'] = 'skipped'
            write_json(args.output / 'lane.json', receipt)
            return int(args.lane == 'typed-capabilities')

        with patch.object(m3_ci, 'run', side_effect=run):
            self.assertEqual(self.cli('groups', '--groups', 'applications,sdk'), 1)
        summary = self.summary()
        self.assertEqual(summary['status'], 'fail')
        self.assertEqual(len(summary['failed_lanes']), 6)
        self.assertIn('applications/commander-host', summary['missing_lanes'])
        self.assertEqual(summary['group_statuses'], {'applications': 'fail', 'sdk': 'fail'})

    def test_full_native_differences_require_startup_abi_and_real_platform_probes(self):
        groups = list(m3_groups.LANES)
        self.assertEqual(m3_groups.DEVELOPMENT['fast'], ('linux-x64',))
        self.assertEqual(m3_groups.DEVELOPMENT['integration'], ('linux-x64', 'win-x64'))
        self.assertCountEqual(m3_groups.DEVELOPMENT['full'], matrix.TARGETS)
        for target in matrix.TARGETS:
            routes = m3_groups.target_lanes('full', target, groups)
            lanes = {lane for group in routes.values() for lane in group}
            self.assertTrue({'startup', 'relocated', 'checkpoint-c', 'lifecycle', 'mixed'} <= lanes)
            self.assertFalse({'full-mixed', 'soak'} & lanes)
            if target in ('linux-x64', 'win-x64'):
                self.assertEqual(routes, m3_groups.LANES)
            else:
                self.assertNotIn('signals-cli', lanes)
                self.assertNotIn('applications', routes)
                self.assertLess(len(lanes), sum(map(len, m3_groups.LANES.values())))
                if target.startswith('darwin-'):
                    self.assertTrue({'child-sdk-c', 'stdio-c', 'signals-c', 'tty-c', 'readline-terminal',
                                     'sync-files-c', 'async-files-c', 'files-c', 'path-url-c'} <= lanes)
                    self.assertIn('oracle', routes['process'])
                    self.assertIn('oracle', routes['files'])
                else:
                    self.assertTrue({'buffer-c', 'numeric-nan-profile'} <= lanes)
        for profile, target in (('fast', 'win-x64'), ('integration', 'darwin-x64'),
                                ('qualification', 'linux-x64'), ('other', 'linux-x64')):
            with self.assertRaises(SystemExit):
                self.cli('groups', '--groups', 'engine', profile=profile, target=target)
        with self.assertRaises(ValueError):
            m3_groups.target_lanes('full', 'darwin-arm64', ['applications'])

    def test_targeted_workload_checks_both_drivers_before_replay(self):
        loader = self.supply / 'loaders/ape-aarch64.macho'
        loader.parent.mkdir(parents=True)
        loader.write_bytes(b'loader')
        manifest = self.supply / m3_ci.LOADER_MANIFEST
        write_json(manifest, dict(helpers=[dict(identity(loader), file=loader.name, os='Darwin', arch='aarch64')]))
        sealed = dict(supplier={'path': '/ubuntu/supply/sdk/build.json'}, loaders=identity(manifest))
        lineage = self.supply / m3_ci.LINEAGE
        write_json(lineage, sealed)
        producer = self.supply / 'endurance/report.json'
        write_json(producer, {})
        run, verified = self.output / 'run/report.json', self.output / 'verified.json'
        write_json(run, dict(producer=identity(producer), loader=identity(loader), loader_manifest=identity(manifest)))
        workload = dict(mode='mixed', count=12, warmup_count=3, scope='development', validation_profile='full',
                        measured_workloads=dict(load=4, cancel=4, error=4))
        host = dict(os='Darwin', execution_arch='aarch64', page_size=16384)
        common = dict(source='a' * 40, sdk='b' * 64, recipe='c' * 64, host=host)
        actual = dict(**common, **workload, status='pass', producer=identity(producer), run=identity(run))
        write_json(verified, actual)
        driver = [sys.executable, str(ROOT / 'scripts/sdk_node_endurance.py')]
        execute = [*driver, 'run', '--producer', str(producer), '--loader', str(loader),
                   '--loader-manifest', str(manifest), '--output-dir', str(run.parent), '--mode', 'mixed',
                   '--count', '12', '--timeout', '1200', '--development-profile', 'full']
        verify = [*driver, 'verify-run', '--run', str(run), '--report', str(verified), '--expect-source',
                  common['source'], '--expect-handoff', identity(lineage)['sha256'], '--path-map',
                  '/ubuntu/supply=' + self.supply.as_posix(), '--development-profile', 'full']
        commands = [dict(argv=argv, exit_code=0) for argv in (execute, verify)]
        lane = dict(**common, scope='mixed', validation_profile='full', workload=workload, target='darwin-arm64',
                    loader=identity(loader), lineage=identity(lineage), result=identity(verified),
                    exit_code=0, invocations=commands)
        replay = ci_targeted.LaneReplay(self.supply, sealed, {})
        with patch('sdk_node_endurance.inspect_run', return_value=actual) as inspect:
            replay.check(lane, self.output)
            for command, flag in ((commands[0], '--producer'), (commands[0], '--loader'),
                                  (commands[0], '--loader-manifest'), (commands[0], '--timeout'),
                                  (commands[1], '--path-map'), (commands[1], '--expect-handoff')):
                argv = command['argv']
                i = argv.index(flag)
                for wrong in (argv[:i] + argv[i + 2:], argv[:i + 1] + ['wrong'] + argv[i + 2:], argv + ['--short']):
                    with patch.dict(command, argv=wrong), self.assertRaisesRegex(ValueError, 'targeted command'):
                        replay.check(lane, self.output)
            inspect.assert_called_once()

    def test_profile_replay_requires_exact_warmup_counts_paths_and_plan(self):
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
                if fault == 'plan':
                    report['plan_id'] = '0' * 64
                write_json(argv[argv.index('--report') + 1], receipt)
            return 0

        with patch.object(m3_ci, 'native_supply', self.native_supply):
            for profile, lifecycle, mixed in [('fast', 3, 3), ('integration', 5, 6), ('full', 10, 12)]:
                counts = dict(lifecycle=lifecycle, mixed=mixed)
                for target in m3_groups.DEVELOPMENT[profile]:
                    for fault in ('none', 'count', 'scope', 'outcomes', 'profile', 'warmup', 'plan', 'command',
                                  'version', 'run'):
                        self.output = self.root / f'{profile}-{target}-{fault}'
                        with self.subTest(profile=profile, target=target, fault=fault), \
                                patch.object(m3_ci, 'invoke', side_effect=invoke):
                            code = self.cli('groups', '--groups', 'endurance', target=target, profile=profile)
                            self.assertEqual(code, int(fault != 'none'))
                            summary = self.summary()
                            self.assertEqual(summary['status'], 'pass' if not code else 'fail')
                            self.assertEqual(summary['validation_profile'], profile)
                            self.assertEqual(summary['plan_id'], 'f' * 64)
                            self.assertEqual(summary['plan_scope'], 'development')
                            self.assertEqual(summary['policy_version'], 3)
                            self.assertFalse(summary['formal_m3'] or summary['release_ready'])
                            if not code:
                                for mode, count in counts.items():
                                    actual = summary['lanes']['endurance/' + mode]['workload']
                                    self.assertEqual(actual['count'], count)
                                    self.assertEqual(actual['warmup_count'], 3)
                                    self.assertEqual(actual['measured_workloads']['cancel'], mixed // 3 if mode == 'mixed' else 0)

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

        def public(output, supply, loader, report, lineage, originals):
            report.update(status='pass', cases={'fixture': {}}, replay={'ordinary': {'fixture': {'status': 'pass'}}})

        public_cases = {lane: SimpleNamespace(run=public) for lane in m3_groups.LANES['files'] if lane != 'oracle'}
        with patch.object(m3_ci, 'native_supply', self.native_supply), patch.dict(m3_ci.NATIVE_PUBLIC_CASES, public_cases), \
                patch.object(m3_ci, 'invoke', side_effect=invoke):
            for fault in ('none', 'index', 'case', 'skipped', 'supplement'):
                self.output = self.root / fault
                with self.subTest(fault=fault):
                    self.assertEqual(self.cli('groups', '--groups', 'files', *self.oracle), int(fault != 'none'))
                    result = self.summary()
                    self.assertEqual(result['status'], 'pass' if fault == 'none' else 'fail')
                    self.assertEqual(result['selected_groups'], ['files'])
                    self.assertEqual(set(result['not_selected_groups']), m3_groups.LANES.keys() - {'files'})
                    self.assertEqual(result['qualification'], 'not_run')
                    self.assertFalse(result['formal_m3'] or result['release_ready'])
                    self.assertEqual(result['source'], 'a' * 40)
                    self.assertEqual(result['lineage'], identity(self.supply / 'lineage.json'))
                    self.assertGreaterEqual(result['elapsed_seconds'], sum(r['elapsed_seconds'] for r in result['lanes'].values()))
                    self.assertEqual(result['failed_lanes'], [] if fault == 'none' else ['files/oracle'])
                    if fault == 'supplement':
                        self.assertEqual(result['lanes']['files/oracle']['missing_cases'], ['26-windows-filemap'])
                    if fault == 'index':
                        self.assertEqual(result['lanes']['files/oracle']['missing_suites'], [matrix.PATH_URL])
            with patch.object(m3_ci, 'invoke', return_value=1) as child:
                self.assertEqual(self.cli('run', '--lane', 'oracle', *self.oracle, output=self.root / 'formal'), 1)
                self.assertIn('--current-ci', child.call_args.args[0])
                self.assertNotIn('--suite', child.call_args.args[0])
