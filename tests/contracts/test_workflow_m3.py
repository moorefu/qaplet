# SPDX-License-Identifier: MIT
"""Guard the M3 workflow's same-run artifact exchange and execution boundaries."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import m3_ci
from ci_tiers import NATIVE
from m3_native_matrix import evaluate


class M3WorkflowContract(unittest.TestCase):
    def test_historical_c9_checks_cleanup_in_matching_retained_progress_and_stdout(self):
        timestamp = '2026-01-01T00:00:00+00:00'
        dates = {'started_at': timestamp, 'finished_at': timestamp}
        lifecycle_counts = ('created', 'runtime_instances', 'closed', 'quiescent', 'destroyed')
        host = {'os': 'Linux', 'execution_arch': 'x86_64'}
        producer = {'sdk': {}, 'sdk_recipe': {}}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            loader = root / 'ape.elf'
            artifact = root / 'cycles.com'
            for path in (loader, artifact):
                path.write_bytes(b'contract fixture')
            loader_id = dict(m3_ci.identity(loader), os='Linux', arch='x86_64')
            artifact_id = m3_ci.identity(artifact)
            producer_id = {'path': '/producer/sdk/build.json'}
            fixture = root / 'fixture.json'
            source = m3_ci.identity(ROOT / 'tests/native/sdk_m2_cycles.c')
            m3_ci.write_json(fixture, dict(producer, status='pass', report_kind='qaplet-m2-cycles', scope='build',
                artifacts=[dict(artifact_id, audit={'status': 'pass'})], packing=[],
                compiler_inputs=[{'original': dict(source, path='/external/sdk/cycles.c'), 'retained': source}]))
            fixture_id = m3_ci.identity(fixture)
            args = SimpleNamespace(runner='ubuntu-24.04')

            for field, value in ((None, None), ('created', 99), ('runtime_instances', 99), ('closed', 99),
                                 ('quiescent', 99), ('destroyed', 99), ('completed', 99),
                                 ('native_cleanup_complete', False), ('failed', 1), ('fixture_protocol_version', 8),
                                 ('missing_progress', 'all'), ('missing_progress', 'interior'),
                                 ('missing_progress', 'final')):
                with self.subTest(field=field, value=value):
                    output = root / (f'{field}-{value}' if field else 'valid')
                    report = {'host': host, 'loader': loader_id}

                    def retain_child(argv, _):
                        mode = argv[argv.index('--mode') + 1]
                        count = int(argv[argv.index('--requested') + 1])
                        report_id = ('1' if mode == 'lifecycle' else '2') * 36
                        raw = output / 'evidence' / report_id
                        work = raw / mode
                        work.mkdir(parents=True)
                        launch = [str(loader), str(artifact), '--' + mode, str(count)]
                        if mode == 'mixed':
                            launch += [str(artifact), str(loader), str(work / 'input.bin')]
                        stdout, stderr = (raw / (mode + suffix + '.log') for suffix in ('.stdout', '.stderr'))
                        command = dict(dates, argv=launch, cwd=str(work), exit_code=0, timed_out=False,
                                       stdout_log=str(stdout), stderr_log=str(stderr))
                        final = dict.fromkeys(lifecycle_counts, count)
                        final.update(type='final', mode=mode, requested=count, completed=count, failed=0,
                                     elapsed_ms=count + 1001, process_id=42, owner_thread_id=42, native_cleanup_complete=True,
                                     baseline_checks=count, helper_limit=4, os_resource_source='/proc',
                                     os_handles_before=3, os_handles_after=3, os_threads_before=1, os_threads_after=1,
                                     fixture_protocol_version=9, observer_identity_verified=True, observer_resolutions=0,
                                     baseline_keepalive_tokens=0, quiescent_helpers=0, quiescent_workers=0,
                                     quiescent_keepalive_tokens=0, normal=98, cancelled=1, errors=1)
                        final.update(dict.fromkeys(('work', 'events', 'timer', 'stdio', 'tty', 'child_reaped',
                                                    'child_eof', 'producer_joined'), count))
                        ready = dict(final, type='ready', elapsed_ms=0, completed=0)
                        ready.update(dict.fromkeys(lifecycle_counts, 0))
                        samples = [37, 100, 200, 300, 400, 500, 600, 700, 800, 900, 1000] if mode == 'lifecycle' else [100]
                        rows = [ready]
                        for completed in samples:
                            progress = dict(final, type='progress', elapsed_ms=1000 + completed, completed=completed)
                            progress.update(dict.fromkeys(lifecycle_counts, completed))
                            if mode == 'lifecycle' and field == 'missing_progress':
                                if value == 'all' or (value == 'interior' and completed == 500):
                                    continue
                                if value == 'final' and completed == 1000:
                                    progress['type'] = 'measurement'
                            elif mode == 'lifecycle' and field and completed == 100:
                                progress[field] = value
                            rows.append(progress)
                        data = b''.join(json.dumps(row).encode() + b'\n' for row in (*rows, final))
                        progress_path = work / 'cycles-progress.ndjson'
                        progress_path.write_bytes(data)
                        stdout.write_bytes(data)
                        stderr.write_bytes(b'')
                        case = {'case_id': 'm2-' + mode, 'command': command, 'status': 'pass', 'required': True,
                                'artifact': artifact_id, 'progress': m3_ci.identity(progress_path),
                                'observations': final}
                        child = dict(dates, **producer, schema_version=1, report_kind='qaplet-m2-cycles',
                                     scope='run', status='pass', report_id=report_id, ci=None, controlled_probe=False,
                                     host=host, producer_report=producer_id, fixture_producer=fixture_id,
                                     loader=loader_id, cases=[case], commands=[command])
                        m3_ci.write_json(Path(argv[argv.index('--report') + 1]), child)
                        return 0

                    with patch.object(m3_ci, 'verify_cycle_supply',
                                      return_value=(producer_id, producer, fixture_id, artifact_id)), \
                            patch.object(m3_ci, 'invoke', side_effect=retain_child):
                        if field is None:
                            m3_ci.run_legacy_cycles(args, report, output, root, {'supplier': producer_id}, [str(loader)])
                            self.assertEqual(report['status'], 'pass')
                        else:
                            with self.assertRaisesRegex(ValueError, 'raw evidence failed'):
                                m3_ci.run_legacy_cycles(args, report, output, root, {'supplier': producer_id}, [str(loader)])
                            reason = 'C9 progress milestones' if field == 'missing_progress' else 'C9 progress cleanup'
                            self.assertIn(reason, report['cycles']['lifecycle']['reason'])
                        self.assertEqual(report['cycles']['mixed']['status'], 'pass')

    def test_historical_c9_refuses_targets_outside_the_native_linux_pair(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'out'
            result = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/m3_ci.py'), 'run',
                                     '--lane', 'm2-c9', '--supply', str(root / 'missing'), '--commit', 'a' * 40,
                                     '--target', 'win-x64', '--runner', 'windows-2022', '--output', str(output)],
                                    capture_output=True, check=False)
            self.assertEqual(result.returncode, 1)
            receipt = json.loads((output / 'lane.json').read_bytes())
            self.assertEqual(receipt['status'], 'fail')
            self.assertIn('native Linux x64 and ARM64', receipt['reason'])
            self.assertIs(receipt['formal_m3'], False)

    def test_historical_c9_uses_the_same_ubuntu_supply_on_the_native_linux_pair(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply = jobs['supply']['steps']
        cycle, = [step for step in supply if step.get('run', '').startswith('python scripts/sdk_m2_cycles.py build ')]
        self.assertEqual(cycle['run'],
                         'python scripts/sdk_m2_cycles.py build --producer out/m3-ci/supply/sdk/build.json '
                         '--supplied out/m3-ci/supply/sdk/artifacts --output-dir out/m3-ci/supply/m2-cycles/artifacts '
                         '--report out/m3-ci/supply/m2-cycles/build.json')
        self.assertIn("steps.seal.outcome == 'success'", cycle['if'])
        seal = next(step for step in supply if step.get('id') == 'seal')
        upload = next(step for step in supply if step.get('id') == 'upload-supply')
        self.assertLess(supply.index(seal), supply.index(cycle))
        self.assertLess(supply.index(cycle), supply.index(upload))
        self.assertTrue(upload['with']['include-hidden-files'])
        native = jobs['native']['steps']
        step, = [step for step in native if '--lane m2-c9 ' in step.get('run', '')]
        self.assertEqual(step['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' && "
                                    "(matrix.target == 'linux-x64' || matrix.target == 'linux-arm64') }}")
        self.assertEqual(step['run'],
                         'python scripts/m3_ci.py run --lane m2-c9 --supply out/m3-ci/supply --commit ${{ github.sha }} '
                         '--target ${{ matrix.target }} --runner ${{ matrix.runner }} --output out/m3-ci/results/m2-c9')
        self.assertFalse(any('sdk_m2_cycles.py' in step.get('run', '') for step in native))

    def test_five_native_targets_consume_an_exact_ubuntu_artifact(self):
        workflow = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())
        self.assertEqual(workflow['on']['push']['branches'], ['codex/m3-acceptance'])
        self.assertEqual(workflow['permissions'], {'contents': 'read'})
        self.assertEqual(workflow['env']['GIT_CONFIG_VALUE_0'], 'false')
        jobs = workflow['jobs']
        self.assertEqual(jobs['supply']['runs-on'], 'ubuntu-24.04')
        self.assertEqual(jobs['supply']['outputs']['artifact-id'], '${{ steps.upload-supply.outputs.artifact-id }}')
        supply_upload = next(step for step in jobs['supply']['steps'] if step.get('id') == 'upload-supply')
        self.assertIs(supply_upload['with']['include-hidden-files'], True)
        failure_upload, = [step for step in jobs['supply']['steps']
                            if step.get('with', {}).get('name', '').startswith('m3-ubuntu-failed-')]
        self.assertEqual(failure_upload['if'], '${{ failure() }}')
        native = jobs['native']
        self.assertIn('/executables/${{ matrix.target }}/', native['steps'][-1]['with']['path'])
        self.assertIs(native['steps'][-1]['with']['include-hidden-files'], True)
        self.assertEqual(m3_ci.ORACLE_SUITES, tuple(m3_ci.SUITES))
        matrix = native['strategy']['matrix']['include']
        targets = {row['target']: row['runner'] for row in matrix}
        self.assertEqual(len(matrix), len(targets))
        self.assertEqual(set(targets), set(m3_ci.TARGETS))
        self.assertEqual({m3_ci.TARGETS[target]: runner for target, runner in targets.items()},
                         {(row['os'], row['arch']): row['runner'] for row in NATIVE})
        for name in ('native', 'extended-endurance'):
            steps = jobs[name]['steps']
            transport = next(step for step in steps if step.get('id') == 'download-supply')
            self.assertEqual(transport['with']['artifact-ids'], '${{ needs.supply.outputs.artifact-id }}')
            self.assertNotIn('name', transport['with'])
            self.assertTrue(steps[-1]['uses'].startswith('actions/upload-artifact@'))
            self.assertEqual(steps[-1]['if'], '${{ always() }}')
            self.assertTrue(all('continue-on-error' not in step for step in steps))
            other = [step for step in steps if 'run' in step and not step['run'].startswith('python scripts/m3_ci.py run ')]
            if name == 'native':
                control, = other
                self.assertEqual(control['run'],
                                 'python -B -m unittest discover -s tests/contracts -p test_node_oracle.py -k darwin_process_group')
                self.assertIn("matrix.target == 'darwin-x64' || matrix.target == 'darwin-arm64'", control['if'])
            else:
                self.assertEqual(other, [])
        self.assertEqual(workflow['on']['workflow_dispatch']['inputs']['workload']['default'], 'native')
        self.assertIn("inputs.workload == 'native-and-soak'", jobs['extended-endurance']['if'])

    def test_zero_child_exit_without_raw_receipt_cannot_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            area = Path(directory)
            args = SimpleNamespace(output=area / 'result', lane='startup', target='linux-x64', runner='ubuntu-24.04',
                                   oracle_cache=None, oracle_receipt=None)
            with patch.object(m3_ci, 'native_supply', return_value=(area, {}, [])), \
                    patch.object(m3_ci, 'invoke', return_value=0):
                self.assertEqual(m3_ci.run(args), 1)
            report = json.loads((args.output / 'lane.json').read_bytes())
            self.assertEqual(report['status'], 'fail')
            self.assertIs(report['formal_m3'], False)
            self.assertIn('startup.json', report['reason'])

    def test_commander_uses_the_same_original_npm_transport_on_every_native_target(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        producer = jobs['oracle-inputs']
        self.assertEqual(producer['outputs']['npm-artifact-id'], '${{ steps.upload-npm.outputs.artifact-id }}')
        fetch, = (step for step in producer['steps'] if step.get('id') == 'fetch-npm')
        upload, = (step for step in producer['steps'] if step.get('id') == 'upload-npm')
        self.assertEqual(fetch['run'], 'python scripts/npm_inputs.py fetch --cache .cache/npm-m3-02 '
                         '--report out/m3-ci/npm/acquisition.json')
        self.assertEqual(upload['if'], "${{ !cancelled() && steps.fetch-npm.outcome == 'success' }}")
        self.assertEqual(upload['with']['path'], 'out/m3-ci/npm/acquisition.json\n'
                         '.cache/npm-m3-02/*.tgz\n.cache/npm-m3-02/*.json')
        self.assertIs(upload['with']['include-hidden-files'], True)
        self.assertEqual(upload['with']['if-no-files-found'], 'error')
        steps = jobs['native']['steps']
        download, = (step for step in steps if step.get('id') == 'download-npm')
        self.assertEqual(download['with'], {'artifact-ids': '${{ needs.oracle-inputs.outputs.npm-artifact-id }}',
                                            'path': '.'})
        self.assertIn("needs.oracle-inputs.outputs.npm-artifact-id != ''", download['if'])
        route, = (step for step in steps if ' --lane commander ' in step.get('run', ''))
        self.assertEqual(route['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' && "
                         "steps.download-oracle.outcome == 'success' && steps.download-npm.outcome == 'success' }}")
        self.assertIn('--target ${{ matrix.target }}', route['run'])
        self.assertIn('--npm-cache .cache/npm-m3-02 --npm-receipt out/m3-ci/npm/acquisition.json', route['run'])
        self.assertIn('--output out/m3-ci/results/commander', route['run'])
        self.assertEqual(steps[-1]['if'], '${{ always() }}')
        self.assertIn('out/m3-ci/results/', steps[-1]['with']['path'])

    def test_linux_64k_endurance_uses_explicit_loader_without_darwin_bundle_flag(self):
        with tempfile.TemporaryDirectory() as directory:
            area = Path(directory)
            args = SimpleNamespace(output=area / 'result', lane='lifecycle', target='linux-arm64',
                                   runner='ubuntu-24.04-arm', commit='a' * 40, oracle_cache=None, oracle_receipt=None)

            def seal_native(_, report, __):
                report['host'].update(os='Linux', execution_arch='aarch64', page_size=65536)
                report['lineage'] = {'sha256': 'b' * 64}
                return area, {'supplier': {'path': '/producer/sdk/build.json'}}, ['/supplied/ape-aarch64.elf']

            with patch.object(m3_ci, 'native_supply', side_effect=seal_native), \
                    patch.object(m3_ci, 'invoke', return_value=1) as invoke:
                self.assertEqual(m3_ci.run(args), 1)
            argv = invoke.call_args.args[0]
            self.assertEqual(argv[argv.index('--loader') + 1], '/supplied/ape-aarch64.elf')
            self.assertNotIn('--loader-manifest', argv)

    def test_incomplete_oracle_replay_must_cover_all_selected_cases(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'oracle'
            output.mkdir()
            for item in (root / 'acquisition.json', root / m3_ci.LINEAGE, root / 'index.json'):
                item.write_text('{}', encoding='utf-8')
            args = SimpleNamespace(target='linux-x64', oracle_receipt=root / 'acquisition.json')
            acquired = {'lock': {'path': '/producer/toolchains/node-oracle.lock.json'}}
            lineage = {'workspace': '/producer'}
            suite = m3_ci.ORACLE_SUITES[0]
            catalog = {'cases': {'required': {'applicable': ['linux-x64'], 'route': {'suite': suite}}}}
            row = {'target': args.target, 'oracle': {'errors': {}, 'replayed_suites': {}},
                   'cases': {'pass': [], 'nonpassing': {}}}
            replay = {'status': 'incomplete', 'scope': 'ci-partial', 'native': [row]}

            def write_replay(argv, _):
                selection = Path(argv[argv.index('--selection') + 1])
                schema_check = Path(argv[argv.index('--report') + 1]).with_name('schema-check.json')
                self.assertEqual(evaluate(SimpleNamespace(selection=selection, report=schema_check, path_map=[],
                                                          endurance_driver=None)), 1)
                self.assertEqual(json.loads(schema_check.read_bytes())['status'], 'incomplete')
                Path(argv[argv.index('--report') + 1]).write_text(json.dumps(replay), encoding='utf-8')
                return 1

            with patch.object(m3_ci, 'invoke', side_effect=write_replay), patch.object(m3_ci, 'catalog', return_value=catalog):
                with self.assertRaisesRegex(ValueError, 'all selected public contracts'):
                    m3_ci.verify_oracle_lane(args, output, root, lineage, acquired, root / 'index.json', {})
                row['cases']['pass'] = ['required']
                row['oracle']['replayed_suites'] = {name: {'raw': 'pass'} for name in m3_ci.ORACLE_SUITES}
                row['oracle']['replayed_suites'][suite]['unmapped-raw-case'] = 'invalid'
                second = root / 'invalid-unmapped-case'
                second.mkdir()
                with self.assertRaisesRegex(ValueError, 'every suite case'):
                    m3_ci.verify_oracle_lane(args, second, root, lineage, acquired, root / 'index.json', {})


if __name__ == '__main__':
    unittest.main()
