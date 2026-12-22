# SPDX-License-Identifier: MIT
"""Guard the M3 workflow's same-run artifact exchange and execution boundaries."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_SUFFIX = '-${{ github.sha }}-${{ github.run_attempt }}'
NATIVE_ARTIFACT_SUFFIX = '-${{ matrix.target }}' + ARTIFACT_SUFFIX
sys.path.insert(0, str(ROOT / 'scripts'))

import m3_ci
import ci_network
from ci_tiers import ACTIVE_M3_TARGETS, ACTIVE_NATIVE, NATIVE
from m3_native_matrix import PROMISE_HOOKS, evaluate


class M3WorkflowContract(unittest.TestCase):
    def test_strict_replay_uses_the_execution_matrix_and_excludes_disabled_intel(self):
        import ci_m3_replay
        context = {"source_commit": "a" * 40, "attempt": "1"}
        plan = {"native_execution_matrix": {"include": [
            {"target": "linux-x64", "status": "selected", "required": True},
            {"target": "win-x64", "status": "selected", "required": True},
            {"target": "darwin-arm64", "status": "selected", "required": True},
            {"target": "linux-arm64", "status": "selected", "required": True},
        ]}}
        names = ci_m3_replay.required_names(context, "functional", plan)
        self.assertIn("m3-native-linux-x64-" + "a" * 40 + "-1", names)
        self.assertNotIn("m3-native-darwin-x64-" + "a" * 40 + "-1", names)

    def test_endurance_loader_label_follows_lock_and_probe_scope(self):
        import sdk_node_endurance as endurance
        loader = endurance.identity(Path(__file__))
        official = dict(loader, path='bin/ape-x86_64.elf')
        receipt = dict(loader=loader, host=dict(os='Linux', kernel='fixture', execution_mode='native',
                                               execution_arch='x86_64', page_size=4096))
        for state, probe, expected in [('selected_pending_validation', False, 'selected'),
                                       ('pinned', False, 'pinned'), ('pinned', True, 'selected')]:
            locked = SimpleNamespace(value={'lock_state': state}, component=lambda _: {'files': [official]})
            with self.subTest(state=state, probe=probe), patch.object(endurance, 'consume_identity', return_value=locked):
                _, label = endurance.loader_route(receipt, {}, Path, controlled_probe=probe)
                self.assertEqual(label, expected + ' official cosmocc loader')

    def test_windows_direct_pe_replay_rejects_probe_supplier_before_oracle(self):
        from build_ape import identity
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            supplier = root / 'sdk.json'
            supplier.write_text(json.dumps(dict(status='pass', controlled_probe=True, input_lock={})), encoding="utf-8")
            handoff = root / 'handoff.json'
            handoff.write_text(json.dumps(dict(status='pass', supplier=identity(supplier),
                                               archive=identity(Path(__file__)),
                                               input_lock=identity(ROOT / 'toolchains/qaplet.lock.json'))), encoding="utf-8")
            selection = root / 'selection.json'
            selection.write_text(json.dumps(dict(schema='qaplet-m3-native-selection.v1',
                                                 handoff=identity(handoff), native={'win-x64': {}})), encoding="utf-8")
            report = root / 'report.json'
            self.assertTrue(evaluate(SimpleNamespace(selection=selection, report=report,
                                                    path_map=[], endurance_driver=None)))
            self.assertIn('Controlled probe evidence', json.loads(report.read_bytes())['error'])


    def test_package_file_cache_runs_with_same_target_signed_node(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        native = jobs['native']['steps']
        run, = [step for step in native if '--lane package-cache-files ' in step.get('run', '')]
        oracle = next(step for step in native if step.get('id') == 'download-oracle')
        self.assertLess(native.index(oracle), native.index(run))
        self.assertNotIn('continue-on-error', run)
        self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' "
                                    "&& steps.download-oracle.outcome == 'success' }}")
        self.assertEqual(run['run'], 'python scripts/m3_ci.py run --lane package-cache-files '
                                    '--supply out/m3-ci/supply --commit ${{ github.sha }} --target ${{ matrix.target }} '
                                    '--runner ${{ matrix.runner }} --output out/m3-ci/results/package-cache-files '
                                    '--oracle-cache .cache/node-oracle/v24.21.0 '
                                    '--oracle-receipt out/m3-ci/oracle/acquisition.json')
        case = m3_ci.catalog()['cases']['13-cache-files']
        self.assertEqual(case['native_route'], {'lane': 'package_cache_files', 'targets': list(m3_ci.TARGETS)})

    def test_package_alias_and_permission_contract_has_the_same_signed_native_lane(self):
        case = m3_ci.catalog()['cases']['13-os-packages']
        self.assertIsNone(case['route'])
        self.assertEqual(case['native_route'], {'lane': 'package_cache_files', 'targets': list(m3_ci.TARGETS)})

    def test_tty_c_consumes_signed_oracle_and_audited_ubuntu_supply_on_all_native_targets(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply = jobs['supply']
        build, = [step for step in supply['steps'] if 'build-tty-c ' in step.get('run', '')]
        seal = next(step for step in supply['steps'] if step.get('id') == 'seal')
        upload = next(step for step in supply['steps'] if step.get('id') == 'upload-supply')
        self.assertEqual(supply['runs-on'], 'ubuntu-24.04')
        self.assertLess(supply['steps'].index(seal), supply['steps'].index(build))
        self.assertLess(supply['steps'].index(build), supply['steps'].index(upload))
        self.assertEqual(build['if'], self.build_condition(build))
        self.assertEqual(build['run'], 'python scripts/m3_ci.py build-tty-c --supply out/m3-ci/supply '
                                      '--commit ${{ github.sha }}')
        native = jobs['native']
        self.assertEqual({row['runner'] for row in native['strategy']['matrix']['include'] if row.get('required', True)},
                         {row['runner'] for row in ACTIVE_NATIVE})
        run, = [step for step in native['steps'] if '--lane tty-c ' in step.get('run', '')]
        oracle = next(step for step in native['steps'] if step.get('id') == 'download-oracle')
        self.assertLess(native['steps'].index(oracle), native['steps'].index(run))
        self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' "
                                    "&& steps.download-oracle.outcome == 'success' }}")
        self.assertEqual(run['run'], 'python scripts/m3_ci.py run --lane tty-c --supply out/m3-ci/supply '
                                    '--commit ${{ github.sha }} --target ${{ matrix.target }} '
                                    '--runner ${{ matrix.runner }} --output out/m3-ci/results/tty-c '
                                    '--oracle-cache .cache/node-oracle/v24.21.0 '
                                    '--oracle-receipt out/m3-ci/oracle/acquisition.json')
        self.assertNotIn('continue-on-error', run)
        for case_id in m3_ci.m3_tty.CASES:
            case = m3_ci.catalog()['cases'][case_id]
            self.assertEqual(case['applicable'], list(m3_ci.TARGETS))
            self.assertEqual(case['native_route'], {'lane': 'tty_c', 'targets': list(m3_ci.TARGETS)})

    def test_readline_terminal_runs_on_all_native_targets(self):
        native = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']['native']
        run, = [step for step in native['steps'] if '--lane readline-terminal ' in step.get('run', '')]
        oracle = next(step for step in native['steps'] if step.get('id') == 'download-oracle')
        self.assertLess(native['steps'].index(oracle), native['steps'].index(run))
        self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' "
                                    "&& steps.download-oracle.outcome == 'success' }}")
        self.assertIn('--target ${{ matrix.target }}', run['run'])
        self.assertNotIn('continue-on-error', run)

    def test_native_terminal_steps_leave_time_to_upload_raw_evidence(self):
        native = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']['native']
        self.assertEqual(native['timeout-minutes'], "${{ matrix.runner == 'macos-15-intel' && 90 || 70 }}")
        steps = native['steps']
        upload, = (step for step in steps
                   if step.get('with', {}).get('name') == 'm3-native' + NATIVE_ARTIFACT_SUFFIX)
        self.assertEqual(upload['if'], "${{ always() && matrix.target != 'darwin-x64' }}")
        self.assertIn('out/m3-ci/results/', upload['with']['path'].splitlines())
        for lane in ('tty-c', 'readline-terminal'):
            with self.subTest(lane=lane):
                run, = (step for step in steps if f'--lane {lane} ' in step.get('run', ''))
                self.assertLess(steps.index(run), steps.index(upload))
                budget = run.get('timeout-minutes')
                self.assertIs(type(budget), int)
                self.assertGreaterEqual(budget, 3)
                self.assertLessEqual(budget, 8)
                self.assertLess(budget, 70)
                self.assertNotIn('continue-on-error', run)

    def test_checkpoint_c_routes_one_ubuntu_build_to_all_five_native_targets(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply = jobs['supply']['steps']
        build, = [step for step in supply if step.get('run', '').startswith('python scripts/m3_ci.py build-checkpoint-c ')]
        seal = next(step for step in supply if step.get('id') == 'seal')
        upload = next(step for step in supply if step.get('id') == 'upload-supply')
        self.assertEqual(jobs['supply']['runs-on'], 'ubuntu-24.04')
        self.assertLess(supply.index(seal), supply.index(build))
        self.assertLess(supply.index(build), supply.index(upload))
        self.assertEqual(build['if'], self.build_condition(build))
        self.assertEqual(build['run'],
                         'python scripts/m3_ci.py build-checkpoint-c --supply out/m3-ci/supply --commit ${{ github.sha }}')
        native = jobs['native']['steps']
        run, = [step for step in native if '--lane checkpoint-c ' in step.get('run', '')]
        self.assertEqual(run['if'], '${{ !cancelled() && steps.download-supply.outcome == \'success\' }}')
        self.assertEqual(run['run'],
                         'python scripts/m3_ci.py run --lane checkpoint-c --supply out/m3-ci/supply --commit ${{ github.sha }} '
                         '--target ${{ matrix.target }} --runner ${{ matrix.runner }} --output out/m3-ci/results/checkpoint-c')

    def test_path_url_c_build_precedes_upload_and_all_native_targets_run_it(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        steps = jobs['supply']['steps']
        build, = [step for step in steps if step.get('run', '').startswith('python scripts/m3_ci.py build-path-url-c ')]
        self.assertEqual(jobs['supply']['runs-on'], 'ubuntu-24.04')
        self.assertLess(next(i for i, step in enumerate(steps) if step.get('id') == 'seal'), steps.index(build))
        self.assertLess(steps.index(build), next(i for i, step in enumerate(steps) if step.get('id') == 'upload-supply'))
        self.assertEqual(build['if'], self.build_condition(build))
        self.assertEqual(build['run'],
                         'python scripts/m3_ci.py build-path-url-c --supply out/m3-ci/supply --commit ${{ github.sha }}')
        native = jobs['native']
        targets = native['strategy']['matrix']['include']
        self.assertEqual({row['runner'] for row in targets if row.get('required', True)},
                         {row['runner'] for row in ACTIVE_NATIVE})
        run, = [step for step in native['steps'] if '--lane path-url-c ' in step.get('run', '')]
        self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertEqual(run['run'],
                         'python scripts/m3_ci.py run --lane path-url-c --supply out/m3-ci/supply --commit ${{ github.sha }} '
                         '--target ${{ matrix.target }} --runner ${{ matrix.runner }} --output out/m3-ci/results/path-url-c')

    def test_path_url_engine_c_uses_split_ubuntu_supply_and_archives_all_native_results(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply = jobs['supply']['steps']
        build, = [step for step in supply if 'build-path-url-engine-c ' in step.get('run', '')]
        seal = next(step for step in supply if step.get('id') == 'seal')
        upload = next(step for step in supply if step.get('id') == 'upload-supply')
        self.assertEqual(jobs['supply']['runs-on'], 'ubuntu-24.04')
        self.assertLess(supply.index(seal), supply.index(build))
        self.assertLess(supply.index(build), supply.index(upload))
        self.assertEqual(build['if'], self.build_condition(build))
        self.assertEqual(build['run'], 'python scripts/m3_ci.py build-path-url-engine-c '
                                       '--supply out/m3-ci/supply --commit ${{ github.sha }}')
        self.assertNotIn('continue-on-error', build)

        native = jobs['native']['steps']
        run, = [step for step in native if '--lane path-url-engine-c ' in step.get('run', '')]
        results, = (step for step in native
                    if step.get('with', {}).get('name') == 'm3-native' + NATIVE_ARTIFACT_SUFFIX)
        self.assertLess(native.index(run), native.index(results))
        self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertEqual(run['run'], 'python scripts/m3_ci.py run --lane path-url-engine-c '
                                     '--supply out/m3-ci/supply --commit ${{ github.sha }} '
                                     '--target ${{ matrix.target }} --runner ${{ matrix.runner }} '
                                     '--output out/m3-ci/results/path-url-engine-c')
        self.assertNotIn('continue-on-error', run)
        self.assertTrue(results['uses'].startswith('actions/upload-artifact@'))
        self.assertEqual(results['if'], "${{ always() && matrix.target != 'darwin-x64' }}")
        self.assertIn('out/m3-ci/results/', results['with']['path'].splitlines())
        self.assertIs(results['with']['include-hidden-files'], True)

        targets = {row['target'] for row in jobs['native']['strategy']['matrix']['include'] if row.get('required', True)}
        self.assertEqual(targets, set(ACTIVE_M3_TARGETS))
        cases = m3_ci.catalog()['cases']
        for case_id in ('08-c-precheck-heap', '08-c-heap', '08-c-gc'):
            with self.subTest(case=case_id):
                self.assertTrue(targets <= set(cases[case_id]['applicable']))
                self.assertEqual(cases[case_id]['c_route']['lane'], 'path_url_engine_c')

    def test_path_url_intrinsics_are_archived_as_a_product_only_native_lane(self):
        workflow = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())
        native = workflow['jobs']['native']['steps']
        run, = [step for step in native if '--lane path-url-intrinsics ' in step.get('run', '')]
        results, = (step for step in native
                    if step.get('with', {}).get('name') == 'm3-native' + NATIVE_ARTIFACT_SUFFIX)
        self.assertLess(native.index(run), native.index(results))
        self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertEqual(run['run'], 'python scripts/m3_ci.py run --lane path-url-intrinsics '
                                     '--supply out/m3-ci/supply --commit ${{ github.sha }} '
                                     '--target ${{ matrix.target }} --runner ${{ matrix.runner }} '
                                     '--output out/m3-ci/results/path-url-intrinsics')
        self.assertNotIn('continue-on-error', run)
        self.assertIn('out/m3-ci/results/', results['with']['path'].splitlines())

    def test_stream_c_routes_an_ubuntu_link_to_all_five_native_targets(self):
        for lane in ('stream-c', 'stream-budget-c'):
            with self.subTest(lane=lane):
                self.check_stream_c_route(lane)

    def check_stream_c_route(self, lane):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply = jobs['supply']
        self.assertEqual(supply['runs-on'], 'ubuntu-24.04')
        steps = supply['steps']
        build, = [step for step in steps if f'build-{lane} ' in step.get('run', '')]
        seal = next(step for step in steps if step.get('id') == 'seal')
        upload = next(step for step in steps if step.get('id') == 'upload-supply')
        self.assertLess(steps.index(seal), steps.index(build))
        self.assertLess(steps.index(build), steps.index(upload))
        self.assertEqual(build['if'], self.build_condition(build))
        self.assertEqual(build['run'], f'python scripts/m3_ci.py build-{lane} --supply out/m3-ci/supply '
                                      '--commit ${{ github.sha }}')
        native = jobs['native']
        self.assertEqual({row['runner'] for row in native['strategy']['matrix']['include'] if row.get('required', True)},
                         {row['runner'] for row in ACTIVE_NATIVE})
        run, = [step for step in native['steps'] if f'--lane {lane} ' in step.get('run', '')]
        self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertEqual(run['run'], f'python scripts/m3_ci.py run --lane {lane} --supply out/m3-ci/supply '
                                    '--commit ${{ github.sha }} --target ${{ matrix.target }} '
                                    '--runner ${{ matrix.runner }} --output out/m3-ci/results/' + lane)

    def test_public_c_lanes_are_supplied_and_run_on_all_native_targets(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply = jobs['supply']
        native = jobs['native']
        self.assertEqual(supply['runs-on'], 'ubuntu-24.04')
        self.assertEqual({row['runner'] for row in native['strategy']['matrix']['include'] if row.get('required', True)},
                         {row['runner'] for row in ACTIVE_NATIVE})
        steps = supply['steps']
        seal = next(i for i, step in enumerate(steps) if step.get('id') == 'seal')
        upload = next(i for i, step in enumerate(steps) if step.get('id') == 'upload-supply')
        for lane in ('sync-files-c', 'execution-c', 'builtin-capabilities', 'signals-c', 'relocated', 'stdio-c',
                     'event-listeners-c', 'event-warning-retirement', 'cjs-interop-c', 'cjs-controlled-c',
                     'exception-c', 'resource-termination-c', 'package-controlled-c'):
            with self.subTest(lane=lane):
                build, = [step for step in steps if f'build-{lane} ' in step.get('run', '')]
                self.assertLess(seal, steps.index(build))
                self.assertLess(steps.index(build), upload)
                self.assertEqual(build['if'], self.build_condition(build))
                self.assertEqual(build['run'],
                                 f'python scripts/m3_ci.py build-{lane} --supply out/m3-ci/supply '
                                 '--commit ${{ github.sha }}')
                run, = [step for step in native['steps'] if f'--lane {lane} ' in step.get('run', '')]
                self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
                self.assertEqual(run['run'],
                                 f'python scripts/m3_ci.py run --lane {lane} --supply out/m3-ci/supply '
                                 '--commit ${{ github.sha }} --target ${{ matrix.target }} --runner ${{ matrix.runner }} '
                                 f'--output out/m3-ci/results/{lane}')

    def test_system_signals_run_only_with_the_declared_native_backends_and_signed_oracle(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        run, = [step for step in jobs['native']['steps'] if '--lane signals-cli ' in step.get('run', '')]
        self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' "
                                    "&& steps.download-oracle.outcome == 'success' "
                                    "&& (matrix.target == 'linux-x64' || matrix.target == 'win-x64') }}")
        self.assertIn('--oracle-cache .cache/node-oracle/v24.21.0 --oracle-receipt out/m3-ci/oracle/acquisition.json',
                      run['run'])

    def test_child_sdk_c_uses_one_ubuntu_supply_on_applicable_native_routes(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply = jobs['supply']['steps']
        seal = next(i for i, step in enumerate(supply) if step.get('id') == 'seal')
        upload = next(i for i, step in enumerate(supply) if step.get('id') == 'upload-supply')
        build, = [step for step in supply if 'build-child-sdk-c ' in step.get('run', '')]
        self.assertEqual(jobs['supply']['runs-on'], 'ubuntu-24.04')
        self.assertLess(seal, supply.index(build))
        self.assertLess(supply.index(build), upload)
        self.assertEqual(build['if'], self.build_condition(build))
        run, = [step for step in jobs['native']['steps'] if '--lane child-sdk-c ' in step.get('run', '')]
        self.assertEqual(run['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
        self.assertEqual(run['run'], 'python scripts/m3_ci.py run --lane child-sdk-c --supply out/m3-ci/supply '
                                     '--commit ${{ github.sha }} --target ${{ matrix.target }} '
                                     '--runner ${{ matrix.runner }} --output out/m3-ci/results/child-sdk-c')

    def test_historical_c9_replays_direct_and_windows_console_cleanup(self):
        timestamp = '2026-01-01T00:00:00+00:00'
        dates = {'started_at': timestamp, 'finished_at': timestamp}
        lifecycle_counts = ('created', 'runtime_instances', 'closed', 'quiescent', 'destroyed')
        mixed_counts = ('work', 'events', 'timer', 'stdio', 'tty', 'child_reaped', 'child_eof', 'producer_joined')
        producer = {'sdk': {}, 'sdk_recipe': {}}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            loader = root / 'ape-x86_64.elf'
            artifact = root / 'cycles.com'
            for path in (loader, artifact):
                path.write_bytes(b'contract fixture')
            loader_id = dict(m3_ci.identity(loader), os='Linux', arch='x86_64')
            artifact_id = m3_ci.identity(artifact)
            producer_id = {'path': '/producer/sdk/build.json'}
            fixture = root / 'fixture.json'
            source = m3_ci.identity(ROOT / 'tests/native/sdk_m2_cycles.c')
            observer = m3_ci.identity(ROOT / 'tests/native/sdk_node_endurance.c')
            m3_ci.write_json(fixture, dict(producer, status='pass', report_kind='qaplet-m2-cycles', scope='build',
                artifacts=[dict(artifact_id, audit={'status': 'pass'})],
                external_directory='/external', native_toolchain={"tree": "/toolchain"},
                packing=[{"repacked_output": dict(artifact_id, path="/build/qaplet-m2-cycles.com"), "original_packer_output": artifact_id}],
                commands=[dict(cwd="/build", exit_code=0, timed_out=False, argv=[
                    "/toolchain/bin/cosmocc", "-Os", "-D_GNU_SOURCE", "-I/external/sdk/include", "-I/external/sdk",
                    "-ffile-prefix-map=/external=external", "-c", "/external/sdk/cycles.c", "-o", "/build/cycles.o"]),
                    dict(cwd="/build", exit_code=0, timed_out=False, argv=[
                        "/toolchain/bin/cosmocc", "-Os", "-Wl,-z,max-page-size=65536", "-Wl,-Map=%.map",
                        "/build/cycles.o", "/external/sdk/lib/libqaplet.a", "-lm", "-lpthread", "-o", "/build/qaplet-m2-cycles.com"])],
                compiler_inputs=[{'original': dict(source, path='/external/sdk/cycles.c'), 'retained': source},
                                 {'original': dict(observer, path='/external/sdk/sdk_node_endurance.c'), 'retained': observer}]))
            fixture_id = m3_ci.identity(fixture)
            linux = ((None, None), ('created', 99), ('runtime_instances', 99), ('closed', 99),
                     ('quiescent', 99), ('destroyed', 99), ('completed', 99),
                     ('native_cleanup_complete', False), ('failed', 1), ('fixture_protocol_version', 8),
                     ('missing_progress', 'all'), ('missing_progress', 'interior'), ('missing_progress', 'final'),
                     ('stdout', 'different direct stream'))
            windows = ((None, None), ('route', 'different supervisor'), ('argv', 'different artifact'),
                       ('native_argv', 'different artifact'), ('raw_native', 'different command'),
                       ('console_bytes', 'changed'), ('console_path', 'unbound'), ('native_stderr', 'failed'),
                       ('console_semantics', 'empty'), ('console_semantics', 'plain-text'),
                       ('console_semantics', 'wrong-title'), ('console_semantics', 'missing-cursor'),
                       ('mixed_outcomes', 'progress'), ('mixed_outcomes', 'final'), ('normal', 34.0), ('tty', 100.0),
                       ('stdout', 'different supervisor stream'), ('cleanup', 'pseudoconsole_closed'),
                       ('cleanup', 'process_reaped'), ('cleanup', 'reader_finished'), ('cleanup', 'missing'),
                       ('native_exit', 1), ('native_timeout', True), ('observer_identity_verified', False),
                       ('owner_thread_id', 87), ('observer_resolutions', 2), ('os_threads_before', 3),
                       ('quiescent_keepalive_tokens', 1), ('child_eof', 0), ('producer_joined', 0))
            scenarios = [('Linux', *mutation) for mutation in linux] + [('Windows', *mutation) for mutation in windows]
            for system, field, value in scenarios:
                with self.subTest(system=system, field=field, value=value):
                    output = root / (f'{system}-{field}-{value}')
                    native_loader = [str(loader)] if system == 'Linux' else []
                    host = {'os': system, 'execution_arch': 'x86_64'}
                    selected_loader = loader_id if native_loader else {'status': 'not_applicable', 'route': 'Windows PE CreateProcess'}
                    report = {'host': host, 'loader': selected_loader}
                    args = SimpleNamespace(runner='windows-2022' if system == 'Windows' else 'ubuntu-24.04')
                    tested_mode = 'mixed' if system == 'Windows' else 'lifecycle'

                    def retain_child(argv, _):
                        self.assertEqual(argv[argv.index('--expected-os') + 1], system)
                        mode = argv[argv.index('--mode') + 1]
                        count = int(argv[argv.index('--requested') + 1])
                        report_id = ('11111111-1111-4111-8111-111111111111' if mode == 'lifecycle'
                                     else '22222222-2222-4222-8222-222222222222')
                        raw = output / 'evidence' / report_id
                        work = raw / mode
                        work.mkdir(parents=True)
                        launch = [*native_loader, str(artifact), '--' + mode, str(count)]
                        if mode == 'mixed':
                            launch += [str(artifact), str(loader) if native_loader else '-', str(work / 'input.bin')]
                            (work / 'input.bin').write_bytes(b'I\0\xffN\n')
                        console = system == 'Windows' and mode == 'mixed'
                        label = 'console-supervisor' if console else mode
                        stdout, stderr = (raw / (label + suffix + '.log') for suffix in ('.stdout', '.stderr'))
                        command = dict(dates, argv=launch, cwd=str(work), exit_code=0, timed_out=False,
                                       timeout_seconds=300, stdout_log=str(stdout), stderr_log=str(stderr))
                        final = dict.fromkeys(lifecycle_counts, count)
                        final.update(type='final', mode=mode, requested=count, completed=count, failed=0,
                                     elapsed_ms=count + 1001, process_id=42, owner_thread_id=42, native_cleanup_complete=True,
                                     baseline_checks=count, helper_limit=4, os_resource_source='/proc',
                                     os_handles_before=3, os_handles_after=3, os_threads_before=1, os_threads_after=1,
                                     fixture_protocol_version=9, observer_identity_verified=True, observer_resolutions=0,
                                     baseline_keepalive_tokens=0, quiescent_helpers=0, quiescent_workers=0,
                                     quiescent_keepalive_tokens=0, normal=98, cancelled=1, errors=1)
                        final.update(dict.fromkeys(mixed_counts, count))
                        if system == 'Windows':
                            final.update(owner_thread_id=72, os_resource_source='GetProcessHandleCount+Toolhelp32Threads',
                                         observer_resolutions=1, warmup_instances=3, os_initial_handles=2, os_initial_threads=1)
                        if console:
                            final.update(normal=34, cancelled=33, errors=33)
                        ready = dict(final, type='ready', elapsed_ms=0, completed=0)
                        ready.update(dict.fromkeys(lifecycle_counts, 0))
                        samples = list(range(100, count + 1, 100))
                        if mode == 'lifecycle' or console:
                            samples.insert(0, 37)
                        rows = [ready]
                        if system == 'Windows':
                            ready.update(os_handles_before=2, warmup_instances=0)
                            rows.append(dict(ready, type='os-baseline', os_handles_before=3, warmup_instances=3))
                        for completed in samples:
                            progress = dict(final, type='progress', elapsed_ms=1000 + completed, completed=completed)
                            progress.update(dict.fromkeys(lifecycle_counts, completed))
                            if console and completed == 37:
                                progress.update(dict.fromkeys(mixed_counts, completed))
                                progress.update(normal=13, cancelled=12, errors=12)
                                if field == 'mixed_outcomes' and value == 'progress':
                                    progress.update(normal=12, cancelled=13)
                            if mode == 'lifecycle' and field == 'missing_progress':
                                if value == 'all' or (value == 'interior' and completed == 500):
                                    continue
                                if value == 'final' and completed == 1000:
                                    progress['type'] = 'measurement'
                            elif mode == tested_mode and field in progress and completed == 100:
                                progress[field] = value
                            rows.append(progress)
                        if console and field == 'mixed_outcomes' and value == 'final':
                            final.update(normal=33, cancelled=34)
                        data = b''.join(json.dumps(row).encode() + b'\n' for row in (*rows, final))
                        progress_path = work / 'cycles-progress.ndjson'
                        progress_path.write_bytes(data)
                        stdout.write_bytes(data if field != 'stdout' or mode != tested_mode else value.encode())
                        stderr.write_bytes(b'')
                        case = {'case_id': 'm2-' + mode, 'command': command, 'status': 'pass', 'required': True,
                                'artifact': artifact_id, 'progress': m3_ci.identity(progress_path),
                                'observations': final}
                        child = dict(dates, **producer, schema_version=1, report_kind='qaplet-m2-cycles',
                                     scope='run', status='pass', report_id=report_id, ci=None, controlled_probe=False,
                                     host=host, producer_report=producer_id, fixture_producer=fixture_id,
                                     loader=selected_loader, cases=[case], commands=[command])
                        if console:
                            argv_file, native_file = work / 'console-argv.json', work / 'console-command.json'
                            native_stdout, native_stderr = work / 'conpty.stdout.log', work / 'conpty.stderr.log'
                            vt_start = b'\x1b[2J\x1b[m\x1b[H\x1b]0;'
                            title = str(artifact).encode('utf-8')
                            cursor = b'\x1b[?25h'
                            framing = vt_start + title + b'\x07' + cursor
                            if field == 'console_semantics':
                                framing = {'empty': b'', 'plain-text': title,
                                           'wrong-title': vt_start + b'other.com\x07' + cursor,
                                           'missing-cursor': vt_start + title + b'\x07'}[value]
                            native_stdout.write_bytes(framing)
                            native_stderr.write_bytes(b'failed' if field == 'native_stderr' else b'')
                            input_file = work / 'input.bin'
                            native = dict(command, argv=list(launch), stdout_log=str(native_stdout), stderr_log=str(native_stderr),
                                          actions=[], resize_order_fixture=False, error=None,
                                          api='CreatePseudoConsole + CreateProcessW + ResizePseudoConsole (private fixture, no shell)',
                                          cleanup=dict.fromkeys(('process_reaped', 'pseudoconsole_closed', 'handles_closed',
                                                                 'reader_finished'), True))
                            command.update(timeout_seconds=315, argv=[sys.executable, str(ROOT / 'scripts/sdk_m2_cycles.py'),
                                           'console-child', '--argv-file', str(argv_file), '--work', str(work),
                                           '--native-report', str(native_file), '--timeout', '300'])
                            m3_ci.write_json(argv_file, [*launch[:-1], value] if field == 'argv' else launch)
                            if field == 'route':
                                command['argv'][1] = value
                            elif field == 'native_argv':
                                native['argv'][0] = value
                            elif field == 'cleanup':
                                if value == 'missing':
                                    native['cleanup'].pop('handles_closed')
                                else:
                                    native['cleanup'][value] = False
                            elif field in ('native_exit', 'native_timeout'):
                                native['exit_code' if field == 'native_exit' else 'timed_out'] = value
                            m3_ci.write_json(native_file, dict(native, error=value) if field == 'raw_native' else native)
                            child['native_command'] = native
                            child['console_originals'] = {path.name: m3_ci.identity(path) for path in
                                (argv_file, native_file, native_stdout, native_stderr, stdout, stderr, input_file)}
                            if field == 'console_bytes':
                                native_stdout.write_bytes(value.encode())
                            elif field == 'console_path':
                                child['console_originals'].pop(native_stdout.name)
                            if field is None:
                                # Exercise the standalone reader without the outer M3 command checks.
                                evidence = m3_ci.Evidence({}, root)
                                for missing in (native_stdout, stdout, argv_file):
                                    refs = dict(child['console_originals'])
                                    del refs[missing.name]
                                    with self.subTest(missing=missing.name), self.assertRaises(ValueError):
                                        m3_ci.validate_cycle(dict(child, console_originals=refs),
                                                             producer, evidence, mode, count)
                                # Standalone consumers may select a smaller timeout. Hosted M3 still pins 300.
                                short = dict(native, timeout_seconds=240)
                                m3_ci.write_json(native_file, short)
                                refs = {**child['console_originals'], native_file.name: m3_ci.identity(native_file)}
                                recorded = dict(command, argv=[*command['argv'][:-1], '240'], timeout_seconds=255)
                                standalone = dict(child, commands=[recorded], cases=[dict(case, command=recorded)],
                                                  native_command=short, console_originals=refs)
                                m3_ci.validate_cycle(standalone, producer, evidence, mode, count)
                                with self.assertRaises(ValueError):
                                    m3_ci.verify_cycle_console(standalone, recorded, raw, work, launch, data, evidence)
                                recorded['timeout_seconds'] = 315
                                with self.assertRaises(ValueError):
                                    m3_ci.validate_cycle(standalone, producer, evidence, mode, count)
                                m3_ci.write_json(native_file, native)
                                altered = dict(child['native_command'], argv=['other.com'])
                                with self.assertRaises(ValueError):
                                    m3_ci.validate_cycle(dict(child, native_command=altered),
                                                         producer, evidence, mode, count)
                        m3_ci.write_json(Path(argv[argv.index('--report') + 1]), child)
                        return 0

                    with patch.object(m3_ci, 'verify_cycle_supply',
                                      return_value=(producer_id, producer, fixture_id, artifact_id)), \
                            patch.object(m3_ci, 'invoke', side_effect=retain_child):
                        if field is None:
                            m3_ci.run_legacy_cycles(args, report, output, root, {'supplier': producer_id}, native_loader)
                            self.assertEqual(report['status'], 'pass')
                        else:
                            with self.assertRaisesRegex(ValueError, 'raw evidence failed'):
                                m3_ci.run_legacy_cycles(args, report, output, root, {'supplier': producer_id}, native_loader)
                            self.assertEqual(report['cycles'][tested_mode]['status'], 'fail')
                            if system == 'Linux':
                                reason = {'stdout': 'C9 authoritative progress', 'missing_progress': 'C9 progress milestones'}.get(
                                    field, 'C9 progress cleanup')
                                self.assertIn(reason, report['cycles'][tested_mode]['reason'])
                            elif field == 'console_semantics':
                                self.assertIn('selected APE terminal framing', report['cycles']['mixed']['reason'])
                            elif field in ('mixed_outcomes', 'normal'):
                                self.assertIn('mixed outcome counts differ', report['cycles']['mixed']['reason'])
                            elif field == 'tty':
                                self.assertIn('mixed physical resource barriers', report['cycles']['mixed']['reason'])
                        self.assertEqual(report['cycles']['lifecycle' if system == 'Windows' else 'mixed']['status'], 'pass')

    def test_historical_c9_refuses_native_darwin_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'out'
            result = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/m3_ci.py'), 'run',
                                     '--lane', 'm2-c9', '--supply', str(root / 'missing'), '--commit', 'a' * 40,
                                     '--target', 'darwin-x64', '--runner', 'macos-15-intel', '--output', str(output)],
                                    capture_output=True, check=False)
            self.assertEqual(result.returncode, 1)
            receipt = json.loads((output / 'lane.json').read_bytes())
            self.assertEqual(receipt['status'], 'fail')
            self.assertIn('native Linux x64, Linux ARM64 and Windows x64', receipt['reason'])
            self.assertIs(receipt['formal_m3'], False)

    def test_historical_c9_uses_the_same_ubuntu_supply_on_the_selected_native_targets(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply = jobs['supply']['steps']
        cycle, = [step for step in supply if step.get('run', '').startswith('python scripts/sdk_m2_cycles.py build ')]
        self.assertEqual(cycle['run'],
                         'python scripts/sdk_m2_cycles.py build --producer out/m3-ci/supply/sdk/build.json '
                         '--supplied out/m3-ci/supply/sdk/artifacts --output-dir out/m3-ci/supply/m2-cycles/artifacts '
                         '--report out/m3-ci/supply/m2-cycles/build.json')
        self.assertEqual(cycle['if'], "${{ !cancelled() && steps.seal.outcome == 'success' && "
                         "needs.m3-plan.outputs.m3_mode != 'targeted' }}")
        seal = next(step for step in supply if step.get('id') == 'seal')
        upload = next(step for step in supply if step.get('id') == 'upload-supply')
        self.assertLess(supply.index(seal), supply.index(cycle))
        self.assertLess(supply.index(cycle), supply.index(upload))
        self.assertTrue(upload['with']['include-hidden-files'])
        native = jobs['native']['steps']
        step, = [step for step in native if '--lane m2-c9 ' in step.get('run', '')]
        self.assertEqual(step['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' && "
                                    "(matrix.target == 'linux-x64' || matrix.target == 'linux-arm64' || matrix.target == 'win-x64') }}")
        self.assertEqual(step['run'],
                         'python scripts/m3_ci.py run --lane m2-c9 --supply out/m3-ci/supply --commit ${{ github.sha }} '
                         '--target ${{ matrix.target }} --runner ${{ matrix.runner }} --output out/m3-ci/results/m2-c9')
        self.assertFalse(any('sdk_m2_cycles.py' in step.get('run', '') for step in native))

    def build_condition(self, step):
        lane = step['run'].split()[2].removeprefix('build-')
        choices = ["needs.m3-plan.outputs.m3_mode != 'targeted'"]
        if lane == 'resource-termination-c':
            choices.append("needs.m3-plan.outputs.validation_profile == 'full'")
        choices.extend(f"contains(needs.m3-plan.outputs.m3_groups, '{group}')"
                       for group, lanes in m3_ci.m3_groups.LANES.items() if lane in lanes)
        return "${{ !cancelled() && steps.seal.outcome == 'success' && (" + " || ".join(choices) + ") }}"

    def test_targeted_builds_follow_the_real_lane_inventory(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply = jobs['supply']
        builds = [s for s in supply['steps'] if s.get('run', '').startswith('python scripts/m3_ci.py build-')]
        self.assertCountEqual([s['run'].split()[2][6:] for s in builds], m3_ci.PUBLIC_C)
        for step in builds:
            self.assertEqual(step['if'], self.build_condition(step))
        self.assertTrue({'checkpoint-c', 'abort-engine-c'} <= set(m3_ci.m3_groups.LANES['engine']))
        host, = (s for s in supply['steps'] if 'sdk_node_endurance.py build' in s.get('run', ''))
        self.assertEqual(host['if'], "${{ needs.m3-plan.outputs.m3_mode != 'targeted' || "
                         "contains(needs.m3-plan.outputs.m3_groups, 'endurance') }}")

    def test_preview_uses_one_ubuntu_build_and_both_x64_startup_consumers(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supplier = jobs['supply']
        step, = (s for s in supplier['steps'] if s.get('id') == 'crypto')
        self.assertEqual(step['if'], "${{ needs.m3-plan.outputs.run_crypto == 'true' }}")
        self.assertEqual(step['run'].splitlines(), [
            'set -eu',
            'python scripts/ci_preview.py --mode "${{ needs.m3-plan.outputs.m3_mode }}" --output out/m3-ci/preview',
            'python scripts/m3_ci.py package-crypto --preview out/m3-ci/preview --supply out/m3-ci/supply >> "$GITHUB_OUTPUT"',
        ])
        self.assertNotIn('continue-on-error', step)
        failure, = (s for s in supplier['steps'] if s.get('if') == '${{ failure() }}')
        self.assertEqual(failure['with']['path'].splitlines(), ['out/m3-ci/', '!out/m3-ci/preview/**/*.com',
                                                             '!out/m3-ci/supply/app-host.com',
                                                             '!out/m3-ci/supply/installer.com'])
        self.assertEqual(step['env']['QAPLET_INSTALLER_REQUIRED'], '${{ needs.m3-plan.outputs.run_installer }}')
        self.assertEqual(supplier['outputs']['installer-sha256'], '${{ steps.crypto.outputs.installer-sha256 }}')
        self.assertEqual(supplier['outputs']['crypto-sha256'], '${{ steps.crypto.outputs.sha256 }}')
        for name, command in (('native', ' --lane startup '), ('targeted', ' groups --groups ')):
            run, = (s for s in jobs[name]['steps'] if command in s.get('run', ''))
            self.assertEqual(run['env']['QAPLET_INSTALLER_REQUIRED'], '${{ needs.m3-plan.outputs.run_installer }}')
            self.assertEqual(run['env']['QAPLET_INSTALLER_SHA256'], '${{ needs.supply.outputs.installer-sha256 }}')
            self.assertEqual(run['env']['QAPLET_CRYPTO_REQUIRED'], '${{ needs.m3-plan.outputs.run_crypto }}')
            self.assertEqual(run['env']['QAPLET_CRYPTO_SHA256'], '${{ needs.supply.outputs.crypto-sha256 }}')

    @patch.dict(m3_ci.CRYPTO_APPS, clear=True)
    def test_unregistered_preview_cannot_produce_or_consume_a_host_only_supply(self):
        self.assertIs(m3_ci.CRYPTO_APPS, m3_ci.ci_preview.APPS)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, 'No M3 preview registered'):
                m3_ci.package_crypto(SimpleNamespace(preview=root, supply=root))
            with self.assertRaisesRegex(ValueError, 'No M3 preview registered'):
                m3_ci.crypto_preview(root, [], root, {})

    @patch.dict(m3_ci.CRYPTO_APPS, {'sample.mjs.com': 'ready'}, clear=True)
    @patch.object(m3_ci.ci_preview, 'DIRECTORY', 'fixtures')
    def test_preview_packages_and_checks_the_registered_app(self):
        def embed(host, package, app):
            app.write_bytes(host.read_bytes() + package.read_bytes())

        with (tempfile.TemporaryDirectory() as temp, patch.dict(os.environ),
              patch.object(m3_ci, 'ROOT', Path(temp)), patch('qjb_preview.compile_app', side_effect=embed),
              patch.object(m3_ci, 'command') as command):
            root = Path(temp)
            preview, supply, fixtures = root / 'preview', root / 'supply', root / 'fixtures'
            for directory in (preview, supply, fixtures):
                directory.mkdir()
            (fixtures / 'sample.mjs').write_bytes(b'console.log("ready");\n')
            (preview / 'app-host.com').write_bytes(b'host')
            with patch('builtins.print') as emit:
                m3_ci.package_crypto(SimpleNamespace(preview=preview, supply=supply))
            manifest = supply / 'crypto.sha256'
            digest = m3_ci.identity(manifest)['sha256']
            emit.assert_called_once_with('sha256=' + digest)
            os.environ['QAPLET_CRYPTO_SHA256'] = digest
            good = dict(exit_code=0, timed_out=False)
            command.return_value = (good, 'ready\n', '')
            report = {}
            m3_ci.crypto_preview(supply, [], root, report)
            self.assertEqual(set(report['crypto_preview']), {'app-host.com', 'sample.mjs.com'})
            command.assert_called_once()
            for result in ((dict(good, exit_code=1), 'ready', ''), (dict(good, timed_out=True), 'ready', ''),
                           (good, 'wrong', ''), (good, 'ready', 'unexpected')):
                command.return_value = result
                with self.assertRaisesRegex(ValueError, 'sample.mjs.com'):
                    m3_ci.crypto_preview(supply, [], root, report)

            command.reset_mock()
            host, app = manifest.read_bytes().splitlines(keepends=True)
            for rows in (host, host + app * 2):
                manifest.write_bytes(rows)
                os.environ['QAPLET_CRYPTO_SHA256'] = m3_ci.identity(manifest)['sha256']
                with self.assertRaisesRegex(ValueError, 'Missing, duplicate or changed'):
                    m3_ci.crypto_preview(supply, [], root, report)
            manifest.write_bytes(host + app)
            with self.assertRaisesRegex(ValueError, 'digest'):
                m3_ci.crypto_preview(supply, [], root, report)
            os.environ['QAPLET_CRYPTO_SHA256'] = digest
            (supply / 'sample.mjs.qjb').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Missing, duplicate or changed'):
                m3_ci.crypto_preview(supply, [], root, report)
            (supply / 'app-host.com').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Wrong preview Host'):
                m3_ci.crypto_preview(supply, [], root, report)
            command.assert_not_called()

    def test_consumers_require_three_disjoint_ubuntu_supply_artifacts(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        supply = jobs['supply']
        root = 'out/m3-ci/supply'
        c_directories = ('execution-c', 'exit-finish-c', 'process-diagnostics', 'util-console-c',
                         'checkpoint-c', 'abort-engine-c')
        main_paths = [root + '/', *(f'!{root}/{name}/**' for name in ('sdk', 'loader-bundle', *c_directories))]
        c_paths = [f'{root}/{name}/' for name in c_directories]
        uploads = (
            ('artifact-id', 'upload-supply', 'm3-ubuntu-supply', '\n'.join(main_paths)),
            ('loader-artifact-id', 'upload-loader-bundle', 'm3-loader-bundle', root + '/loader-bundle/'),
            ('sdk-artifact-id', 'upload-sdk', 'm3-ubuntu-sdk', root + '/sdk/'),
            ('c-artifact-id', 'upload-c-supply', 'm3-ubuntu-c-supply', '\n'.join(c_paths)),
        )
        for output, step_id, artifact, path in uploads:
            with self.subTest(artifact=artifact):
                self.assertEqual(supply['outputs'].get(output), '${{ steps.' + step_id + '.outputs.artifact-id }}')
                upload, = (step for step in supply['steps'] if step.get('id') == step_id)
                self.assertTrue(upload['uses'].startswith('actions/upload-artifact@'))
                self.assertEqual(upload['if'], "${{ always() && steps.seal.outcome == 'success' }}")
                expected = {
                    'name': artifact + '-${{ github.sha }}-${{ github.run_attempt }}',
                    'path': path,
                    'if-no-files-found': 'error',
                    'retention-days': 7,
                    'include-hidden-files': True,
                }
                if step_id == 'upload-loader-bundle':
                    expected['compression-level'] = 0
                self.assertEqual(upload['with'], expected)

        for name in ('native', 'extended-endurance', 'targeted'):
            with self.subTest(job=name):
                job = jobs[name]
                self.assertIn("needs.supply.outputs.artifact-id != '' && needs.supply.outputs.sdk-artifact-id != ''"
                              " && needs.supply.outputs.c-artifact-id != ''", job['if'])
                steps = job['steps']
                sdk, = (step for step in steps if step.get('id') == 'download-sdk')
                c_supply, = (step for step in steps if step.get('id') == 'download-c-supply')
                loader_bundle, = (step for step in steps if step.get('id') == 'download-loader-bundle')
                rest, = (step for step in steps if step.get('id') == 'download-supply')
                for prerequisite in (sdk, c_supply, loader_bundle):
                    self.assertLess(steps.index(prerequisite), steps.index(rest))
                self.assertNotIn('if', sdk)
                self.assertNotIn('if', c_supply)
                if name == 'native':
                    self.assertEqual(loader_bundle['if'], "${{ matrix.target != 'darwin-x64' }}")
                else:
                    self.assertNotIn('if', loader_bundle)
                self.assertEqual(rest['if'], "${{ success() && steps.download-sdk.outcome == 'success' "
                                             "&& steps.download-c-supply.outcome == 'success' "
                                             "&& steps.download-loader-bundle.outcome == 'success' }}")
                for step, output, path in ((sdk, 'sdk-artifact-id', root + '/sdk'),
                                           (c_supply, 'c-artifact-id', root),
                                           (loader_bundle, 'loader-artifact-id', root + '/loader-bundle'),
                                           (rest, 'artifact-id', root)):
                    self.assertTrue(step['uses'].startswith('actions/download-artifact@'))
                    self.assertEqual(step['with'], {
                        'artifact-ids': '${{ needs.supply.outputs.' + output + ' }}',
                        'path': path,
                    })
                for step in steps:
                    if ' --supply out/m3-ci/supply ' in step.get('run', ''):
                        self.assertLess(steps.index(rest), steps.index(step))
                        if name == 'targeted':
                            self.assertNotIn('if', step)
                            self.assertFalse(any(s.get('continue-on-error') for s in steps))
                        else:
                            self.assertIn("steps.download-supply.outcome == 'success'", step['if'])

    def test_network_readback_requires_both_hosts_and_same_attempt(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            kit = root / 'kit'
            results = root / 'receipts'
            ident = dict(run='local', attempt='1', commit='a' * 40)
            with patch.object(ci_network, 'KIT', kit), patch.object(ci_network, 'RESULTS', results), \
                    patch.object(ci_network, 'identity', return_value=ident), patch.dict(os.environ):
                manifest = kit / 'manifest.json'
                ci_network.write(manifest, dict(ident, files={}))
                digest = os.environ['NETWORK_SHA'] = ci_network.sha(manifest)
                with self.assertRaisesRegex(ValueError, 'Incomplete supply'):
                    ci_network.verify()
                with self.assertRaisesRegex(ValueError, 'Missing Windows trial'):
                    ci_network.check_windows(dict(ident, manifest=digest, trials={}), digest)
                with self.assertRaisesRegex(ValueError, 'Windows trial identity'):
                    ci_network.check_windows(dict(ident, manifest=digest, trials={}), 'b' * 64)
                with self.assertRaisesRegex(ValueError, 'Excessive probe output'):
                    ci_network.capture([sys.executable, '-c', 'print("x" * 524288)'])
                ws = ('ok ws://localhost:31415/ pass\nreject-proof ws://localhost:31416/ pass\n'
                      'reject-mask ws://localhost:31417/ pass\nok wss://localhost:31418/ pass')
                ci_network.check_record('network', 'm4_ws_test', {'exit': 0, 'output': ws})
                for key, output in (('m4_ws_test', 'not ' + ws), ('m4_ws_test', ws.splitlines()[0]),
                                    ('dns_lookup', 'M4 DNS local lookup: pass skipped')):
                    for record in ({'exit': 0}, {'exit': 0, 'output': output}):
                        with self.assertRaises(ValueError, msg=key):
                            ci_network.check_record('network', key, record)
                with self.assertRaisesRegex(ValueError, 'Missing profile'):
                    ci_network.check_receipt('linux-x64', digest, {'profiles': {}})
                with self.assertRaisesRegex(ValueError, 'Incomplete operation'):
                    ci_network.check_records(kit / 'combined', {})
                ident['attempt'] = '2'
                with self.assertRaisesRegex(ValueError, 'run mismatch'):
                    ci_network.verify()
                ident['attempt'] = '1'
                (kit / 'unexpected').touch()
                with self.assertRaisesRegex(ValueError, 'Supply bytes'):
                    ci_network.verify()

    def test_native_uploads_keep_lane_node_originals_in_a_disjoint_archive(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        steps = jobs['native']['steps']
        network, native, oracle = (step for step in steps
                          if step.get('uses', '').startswith('actions/upload-artifact@'))
        self.assertEqual(network['with']['path'], 'out/network-results/${{ matrix.target }}/')
        self.assertEqual(network['with']['name'], 'network-actual' + ARTIFACT_SUFFIX + '-${{ matrix.target }}')
        root = 'out/m3-ci/results'
        lanes = ('package-cache-files', 'module-format-os', 'cjs-root-metadata')
        oracle_roots = [f'{root}/{lane}/oracle/' for lane in lanes]
        owned_root = f'{root}/cjs-root-metadata/11-root-metadata'
        native_paths = [root + '/', '.cache/node-oracle/v24.21.0/executables/${{ matrix.target }}/',
                        *(f'!{path}**' for path in oracle_roots),
                        *(f'!{owned_root}/{side}/{suffix}' for side in ('product', 'oracle')
                          for suffix in ('System/Library/dyld/**', 'usr/lib/dyld'))]
        for upload, artifact, paths in (
            (oracle, 'm3-native-oracle', oracle_roots),
            (native, 'm3-native', native_paths),
        ):
            with self.subTest(artifact=artifact):
                self.assertEqual(upload['uses'], 'actions/upload-artifact@v7')
                self.assertEqual(upload['if'], "${{ always() && matrix.target != 'darwin-x64' }}")
                self.assertEqual(upload['with'], {
                    'name': artifact + NATIVE_ARTIFACT_SUFFIX,
                    'path': '\n'.join(paths),
                    'include-hidden-files': True,
                    'if-no-files-found': 'error',
                    'retention-days': 7,
                })
        for lane in lanes:
            route, = (step for step in steps if f' --lane {lane} ' in step.get('run', ''))
            self.assertLess(steps.index(route), steps.index(oracle))
            self.assertLess(steps.index(route), steps.index(native))
            self.assertEqual(route['if'],
                             "${{ !cancelled() && steps.download-supply.outcome == 'success' && "
                             "steps.download-oracle.outcome == 'success' }}")
            self.assertIn(f' --output {root}/{lane} ', route['run'])

    def check_m3_routing(self, workflow):
        self.assertEqual(set(workflow['on']), {'workflow_call', 'workflow_dispatch'})
        call = workflow['on']['workflow_call']
        self.assertNotIn('inputs', call)
        self.assertEqual(call['outputs']['plan_id']['value'], '${{ jobs.m3-gate.outputs.plan_id }}')
        workload = workflow['on']['workflow_dispatch']['inputs']['workload']
        self.assertEqual(workload['type'], 'choice')
        self.assertEqual(workload['default'], 'native')
        self.assertEqual(workload['options'], ['native', 'native-and-soak'])
        self.assertNotIn('concurrency', workflow)
        jobs = workflow['jobs']
        dependencies = ['m3-plan', 'supply', 'oracle-inputs']
        required = [*dependencies, 'native', 'native-deferred', 'extended-endurance', 'targeted', 'early-guest', 'pr-replay']
        self.assertEqual(set(jobs), {*required, 'm3-gate'})
        self.assertNotIn('if', jobs['m3-plan'])
        self.assertNotIn('needs', jobs['m3-plan'])
        self.assertCountEqual(jobs['m3-gate']['needs'], required)
        self.assertEqual(jobs['m3-gate']['if'], '${{ always() }}')
        self.assertEqual(jobs['m3-gate']['outputs'], {'plan_id': '${{ steps.gate.outputs.plan_id }}'})
        targeted, native, functional, extended = (f"needs.m3-plan.outputs.m3_mode == '{mode}'"
                                      for mode in ('targeted', 'native', 'functional', 'extended'))
        for name in ('supply', 'oracle-inputs'):
            self.assertEqual(jobs[name]['needs'], 'm3-plan')
            self.assertEqual(jobs[name]['if'], '${{ ' + f'{targeted} || {native} || {functional} || {extended}' + ' }}')
        self.assertCountEqual(jobs['native']['needs'], dependencies)
        self.assertCountEqual(jobs['targeted']['needs'], dependencies)
        self.assertCountEqual(jobs['extended-endurance']['needs'], ['m3-plan', 'supply'])
        early = jobs['early-guest']
        self.assertCountEqual(early['needs'], dependencies)
        self.assertEqual(early['runs-on'], 'ubuntu-22.04')
        development = f"({targeted} && needs.m3-plan.outputs.validation_profile == 'full')"
        legacy = (f"({native} && github.event_name == 'pull_request' && "
                  "contains(github.event.pull_request.labels.*.name, 'ci:full-replay'))")
        supply_ids = [f"needs.{provider}.outputs.{name} != ''"
                      for provider, outputs in (('supply', ('artifact-id', 'sdk-artifact-id', 'c-artifact-id',
                                                            'npm-artifact-id')),
                                                ('oracle-inputs', ('artifact-id', 'typescript-artifact-id')))
                      for name in outputs]
        self.assertEqual(early['if'], '${{ ' + f'({development} || {functional}) && ' +
                         ' && '.join(supply_ids) + ' }}')
        replay = jobs['pr-replay']
        self.assertEqual(replay['if'], "${{ always() && !cancelled() && needs.m3-plan.result == 'success' && "
                         "needs.extended-endurance.result == 'skipped' && ((needs.early-guest.result == 'success' && "
                         f"(({development} && needs.targeted.result == 'success') || "
                         f"({functional} && needs.native.result == 'success'))) || "
                         f"({legacy} && needs.native.result == 'success'))" + " }}")
        self.assertCountEqual(replay['needs'], ['m3-plan', 'native', 'targeted', 'early-guest', 'extended-endurance'])
        # Use the proven M0 image and package source for locked full-system QEMU.
        gaps = json.loads((ROOT / '.github/workflows/m0.yml').read_bytes())['jobs']['arm64-page-gaps']
        self.assertEqual(gaps['runs-on'], 'ubuntu-22.04')
        self.assertEqual(replay['runs-on'], '${{ ' + "needs.early-guest.result == 'success' && 'ubuntu-22.04' || 'ubuntu-24.04' }}")

        def qemu_install(job):
            commands = [step['run'] for step in job['steps'] if 'install qemu-system-arm' in step.get('run', '')]
            self.assertEqual(len(commands), 1)
            return commands[0]

        self.assertEqual(qemu_install(replay), qemu_install(gaps))
        self.assertEqual(replay['permissions'], {'contents': 'read', 'actions': 'read'})
        self.assertEqual(replay['outputs'], {'plan_id': '${{ steps.replay.outputs.plan_id }}',
                                             'mode': '${{ steps.replay.outputs.mode }}'})
        reader = next(step for step in replay['steps'] if step.get('id') == 'replay')
        checkouts = [step['with'] for step in replay['steps'][1:] if step.get('uses') == 'actions/checkout@v7']
        self.assertEqual([step['path'] for step in checkouts], ['.cache/guest-base', '.cache/guests'])
        self.assertTrue(all(step['persist-credentials'] is False for step in checkouts))
        self.assertRegex(checkouts[1]['ref'], '^[0-9a-f]{40}$')
        self.assertTrue(any('arm64_guest.py prepare' in step.get('run', '') for step in replay['steps']))
        self.assertNotIn('if', reader)
        self.assertEqual(reader['shell'], 'bash')
        self.assertEqual(early['outputs'], replay['outputs'])
        self.assertEqual(early['permissions'], replay['permissions'])
        self.assertTrue(all(step.get('if') == "${{ needs.early-guest.result == 'success' }}"
                            for step in replay['steps'][3:-2]))
        self.assertEqual(early['steps'][:-4], [{k: v for k, v in step.items() if k != 'if'}
                                               for step in replay['steps'][:-2]])
        guest, transfer, diagnostics, failed = early['steps'][-4:]
        self.assertNotIn('if', guest)
        self.assertEqual(guest['id'], 'replay')
        self.assertEqual(guest['shell'], 'bash')
        self.assertEqual(guest['env'], reader['env'])
        self.assertEqual(reader['env']['M3_MODE'], '${{ needs.m3-plan.outputs.m3_mode }}')
        self.assertEqual(reader['env']['VALIDATION_PROFILE'], '${{ needs.m3-plan.outputs.validation_profile }}')
        self.assertEqual(reader['env']['GITHUB_TOKEN'], '${{ github.token }}')
        command = ('python scripts/ci_m3_replay.py --mode "$M3_MODE" --phase {} --output-dir out/m3-{} '
                   '--validation-profile "$VALIDATION_PROFILE" --plan-id "$PLAN_ID"')
        output = "printf 'plan_id=%s\\nmode=%s\\n' \"$PLAN_ID\" \"$M3_MODE\" >> \"$GITHUB_OUTPUT\""
        self.assertEqual(guest['run'].splitlines(), [command.format('guest', 'guest'), output])
        self.assertEqual(transfer, {'uses': 'actions/upload-artifact@v7', 'with': {
            'name': 'm3-guest' + ARTIFACT_SUFFIX, 'path': 'out/m3-guest/transfer/',
            'include-hidden-files': True, 'if-no-files-found': 'error', 'retention-days': 7}})
        self.assertEqual(diagnostics['if'], '${{ always() }}')
        self.assertEqual(failed['if'], "${{ failure() && steps.replay.outcome == 'failure' }}")
        self.assertIn('out/m3-guest/transfer/guests/', failed['with']['path'].splitlines())
        self.assertEqual(reader['run'].splitlines(), [
            'if [[ "$M3_MODE" == native ]]; then',
            '  python scripts/ci_m3_replay.py --mode native --output-dir out/m3-replay',
            'else', '  ' + command.format('verify', 'replay'), 'fi', output])
        retained = replay['steps'][-1]['with']['path'].splitlines()
        self.assertIn('out/m3-replay/replay/*.json', retained)
        self.assertIn('out/m3-replay/reader.*.log', retained)
        self.assertIn('out/m3-replay/*.json', retained)
        self.assertIn('out/m3-replay/pull-request-previous-merge.commit', retained)
        self.assertEqual(reader['env']['PLAN_ID'], '${{ needs.m3-plan.outputs.plan_id }}')
        supply = " && ".join(f"needs.supply.outputs.{key} != ''"
                             for key in ('artifact-id', 'sdk-artifact-id', 'c-artifact-id'))
        inputs = "needs.oracle-inputs.outputs.artifact-id != ''"
        for kind, group in (('npm', 'applications'), ('typescript', 'sdk')):
            provider = 'supply' if kind == 'npm' else 'oracle-inputs'
            inputs += (f" && (!contains(needs.m3-plan.outputs.m3_groups, '{group}') || "
                       f"needs.{provider}.outputs.{kind}-artifact-id != '')")
        planned = "${{ always() && !cancelled() && needs.m3-plan.result == 'success' && "
        self.assertEqual(jobs['native']['if'], planned + f'({native} || {functional} || {extended}) && {supply}' + ' }}')
        self.assertEqual(jobs['extended-endurance']['if'], planned +
                         "github.event_name == 'workflow_dispatch' && github.event.inputs.workload == 'native-and-soak' && " +
                         f'{extended} && {supply}' + ' }}')
        self.assertEqual(jobs['targeted']['if'], '${{ ' + f"{targeted} && needs.m3-plan.outputs.m3_groups != '' "
                         f"&& {supply} && {inputs}" + ' }}')
        for name, job in jobs.items():
            self.assertNotIn('concurrency', job)
            self.assertNotIn('continue-on-error', job)
            checkout = {'persist-credentials': False}
            if name in ('m3-plan', 'm3-gate', 'pr-replay', 'early-guest'):
                checkout['fetch-depth'] = 0
            self.assertEqual(job['steps'][0], {'uses': 'actions/checkout@v7', 'with': checkout})
            self.assertEqual(job['steps'][1], {'uses': 'actions/setup-python@v7', 'with': {'python-version': '3.13'}})
            for step in job['steps']:
                self.assertNotIn('continue-on-error', step)
                if step.get('uses', '').startswith('actions/upload-artifact@'):
                    self.assertEqual(step['with']['if-no-files-found'], 'error')

    def test_only_the_shared_plan_selects_work_and_the_gate_reports_its_identity(self):
        workflow = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())
        self.check_m3_routing(workflow)
        jobs = workflow['jobs']
        self.assertEqual(jobs['m3-plan']['outputs'], {
            key: '${{ steps.plan.outputs.' + key + ' }}' for key in (
                'm3_mode', 'm3_groups', 'm3_matrix', 'plan_id', 'run_crypto', 'run_installer', 'validation_profile', 'scope', 'policy_version')
        })
        for step_id, command, env in (
            ('plan', 'plan --event-name "$CI_EVENT_NAME" --event-json "$GITHUB_EVENT_PATH" --ref "$CI_REF"',
             {'CI_EVENT_NAME': '${{ github.event_name }}', 'CI_REF': '${{ github.ref }}'}),
            ('gate', 'm3-gate', {'CI_JOB_RESULTS': '${{ toJSON(needs) }}', 'GITHUB_TOKEN': '${{ github.token }}'}),
        ):
            name = 'm3-' + step_id
            report = f'out/{name}/{step_id}.json'
            job = jobs[name]
            self.assertEqual(job['runs-on'], 'ubuntu-24.04')
            if step_id == 'plan':
                run, event, upload = job['steps'][2:]
                self.assertEqual(event['if'], "${{ github.event_name == 'push' && startsWith(github.ref, 'refs/tags/') }}")
                self.assertEqual(event['run'], 'cp "$GITHUB_EVENT_PATH" out/m3-plan/push-event.json')
            else:
                download, kit, linux, windows, network, run, upload = job['steps'][2:]
                for step in (kit, linux, windows, network):
                    self.assertEqual(step['if'], "${{ needs.m3-plan.outputs.validation_profile == 'qualification' }}")
                self.assertEqual(network['run'], 'python -B scripts/ci_network.py verify')
                self.assertEqual(kit['with']['name'], 'network-preview' + ARTIFACT_SUFFIX)
                for step, host in ((linux, 'linux-x64'), (windows, 'win-x64')):
                    self.assertEqual(step['with']['name'], 'network-actual' + ARTIFACT_SUFFIX + '-' + host)
                caller = json.loads((ROOT / '.github/workflows/m0.yml').read_bytes())
                self.assertEqual(caller['permissions']['actions'], 'read')
                self.assertEqual(job['permissions'], {'contents': 'read', 'actions': 'read'})
                self.assertEqual(download, {
                    'if': "${{ needs.m3-plan.outputs.m3_mode == 'targeted' }}",
                    'uses': 'actions/download-artifact@v8',
                    'with': {'pattern': 'm3-summary-*' + ARTIFACT_SUFFIX + '-*', 'path': 'out/m3-summaries',
                             'merge-multiple': False},
                })
            self.assertNotIn('if', run)
            self.assertEqual(run['id'], step_id)
            self.assertEqual(run['env'], env)
            self.assertEqual(run['shell'], 'bash')
            self.assertEqual(run['run'], f'python scripts/ci_tiers.py {command} --github-output "$GITHUB_OUTPUT" '
                             f'--report {report}')
            self.assertEqual(upload['uses'], 'actions/upload-artifact@v7')
            self.assertEqual(upload['if'], '${{ always() }}')
            self.assertEqual(upload['with']['name'], name + ARTIFACT_SUFFIX)
            self.assertEqual(upload['with']['path'], 'out/m3-plan/' if step_id == 'plan' else 'out/m3-gate/')

    def test_routing_rejects_unplanned_work_and_bypassed_gate_or_missing_receipts(self):
        workflow = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())
        jobs = workflow['jobs']
        gate = jobs['m3-gate']
        for label, node, change in (
            ('independent push', workflow['on'], {'push': {}}),
            ('cancel candidate', workflow, {'concurrency': {'cancel-in-progress': True}}),
            ('shallow plan', jobs['m3-plan']['steps'][0]['with'], {'fetch-depth': 1}),
            ('unconditional supply', jobs['supply'], {'if': '${{ always() }}'}),
            ('native instead of targeted', jobs['native'], {'if': jobs['targeted']['if']}),
            ('targeted without input IDs', jobs['targeted'], {'if': "${{ needs.m3-plan.outputs.m3_mode == 'targeted' }}"}),
            ('branch soak', jobs['extended-endurance'], {'if': "${{ github.event_name == 'push' }}"}),
            ('serialized guest', jobs['early-guest'], {'needs': ['m3-plan', 'native']}),
            ('guest without supply', jobs['early-guest'], {'if': '${{ always() }}'}),
            ('missing original', jobs['early-guest']['steps'][-3]['with'], {'include-hidden-files': False}),
            ('unverified guest', jobs['pr-replay']['steps'][-2], {'run': 'true'}),
            ('skipped guest ignored', jobs['pr-replay'], {'if': '${{ always() }}'}),
            ('missing guest result', gate, {'needs': [job for job in gate['needs'] if job != 'early-guest']}),
            ('wrong QEMU for Full', jobs['pr-replay'], {'runs-on': 'ubuntu-24.04'}),
            ('unnecessary native image change', jobs['pr-replay'], {'runs-on': 'ubuntu-22.04'}),
            ('different QEMU source', jobs['pr-replay']['steps'][3], {'run': 'sudo apt-get install qemu-system-arm'}),
            ('missing targeted result', gate, {'needs': [job for job in gate['needs'] if job != 'targeted']}),
            ('skip on failure', gate, {'if': '${{ success() }}'}),
            ('tolerated gate', gate['steps'][3], {'continue-on-error': True}),
            ('unchecked identity', gate['outputs'], {'plan_id': '${{ needs.m3-plan.outputs.plan_id }}'}),
            ('empty targeted upload', jobs['targeted']['steps'][-3]['with'], {'if-no-files-found': 'warn'}),
        ):
            with self.subTest(label=label), patch.dict(node, change), self.assertRaises(AssertionError):
                self.check_m3_routing(workflow)

    def test_targeted_matrix_uploads_results_and_the_actual_oracle_executables(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        job = jobs['targeted']
        self.assertEqual(job['runs-on'], '${{ matrix.runner }}')
        self.assertEqual(job['strategy'], {'fail-fast': False, 'matrix': '${{ fromJSON(needs.m3-plan.outputs.m3_matrix) }}'})
        steps = job['steps']
        run, upload, summary, compact = steps[-4:]
        self.assertNotIn('shell', run)
        group_argument = "${{ runner.os == 'Windows' && '$env:M3_GROUPS' || '$M3_GROUPS' }}"
        self.assertEqual(run['env']['M3_GROUPS'], '${{ needs.m3-plan.outputs.m3_groups }}')
        self.assertEqual(run['run'], 'python scripts/m3_ci.py groups --groups "' + group_argument + '" --supply out/m3-ci/supply '
                         '--commit ${{ github.sha }} --target ${{ matrix.target }} --runner ${{ matrix.runner }} '
                         '--output out/m3-ci/results --oracle-cache .cache/node-oracle/v24.21.0 '
                         '--oracle-receipt out/m3-ci/oracle/acquisition.json --npm-cache .cache/npm-m3-02 '
                         '--npm-receipt out/m3-ci/npm/acquisition.json '
                         '--typescript-archive .cache/typescript-m3/typescript-6.0.3.tgz '
                         '--typescript-receipt out/m3-ci/typescript/acquisition.json '
                         '--development-profile ${{ needs.m3-plan.outputs.validation_profile }} '
                         '--policy-version ${{ needs.m3-plan.outputs.policy_version }} '
                         '--plan-scope ${{ needs.m3-plan.outputs.scope }} --plan-id ${{ needs.m3-plan.outputs.plan_id }}')
        self.assertNotIn('if', run)  # No condition may silently bypass a planned integration matrix leg.
        for kind, output in (('oracle', 'artifact-id'), ('npm', 'npm-artifact-id'),
                             ('typescript', 'typescript-artifact-id')):
            provider = 'supply' if kind == 'npm' else 'oracle-inputs'
            self.assertEqual(jobs[provider]['outputs'][output], '${{ steps.upload-' + kind + '.outputs.artifact-id }}')
            download, = (step for step in steps if step.get('id') == 'download-' + kind)
            self.assertLess(steps.index(download), steps.index(run))
            if kind == 'oracle':
                self.assertNotIn('if', download)
            else:
                group = {'npm': 'applications', 'typescript': 'sdk'}[kind]
                selected = f"contains(needs.m3-plan.outputs.m3_groups, '{group}')"
                self.assertEqual(download['if'], '${{ ' + selected + ' }}')
                fetch, = (s for s in jobs[provider]['steps'] if s.get('id') == 'fetch-' + kind)
                preview = "needs.m3-plan.outputs.run_crypto == 'true' || " if kind == 'npm' else ''
                self.assertEqual(fetch['if'], "${{ !cancelled() && (" + preview +
                                 "needs.m3-plan.outputs.m3_mode != 'targeted' || " + selected + ") }}")
            self.assertEqual(download['uses'], 'actions/download-artifact@v8')
            self.assertEqual(download['with'], {'artifact-ids': '${{ needs.' + provider + '.outputs.' + output + ' }}',
                                                'path': '.'})
        self.assertEqual(jobs['supply']['outputs']['lineage-sha256'], '${{ steps.seal.outputs.lineage-sha256 }}')
        self.assertEqual(upload['id'], 'originals')
        self.assertEqual(summary, {'id': 'summary', 'run': 'python scripts/ci_targeted.py', 'env': {
            'CI_JOB_RESULTS': '${{ toJSON(needs) }}', 'M3_TARGET': '${{ matrix.target }}', 'M3_RUNNER': '${{ matrix.runner }}',
            'ARCHIVE_ID': '${{ steps.originals.outputs.artifact-id }}',
            'ARCHIVE_DIGEST': '${{ steps.originals.outputs.artifact-digest }}'}})
        self.assertEqual(compact, {'uses': 'actions/upload-artifact@v7', 'with': {
            'name': 'm3-summary' + NATIVE_ARTIFACT_SUFFIX + '-${{ steps.summary.outputs.sha256 }}',
            'path': 'out/m3-summary/summary.json', 'if-no-files-found': 'error', 'retention-days': 7}})
        self.assertEqual(upload['uses'], 'actions/upload-artifact@v7')
        self.assertEqual(upload['if'], '${{ always() }}')
        self.assertEqual(upload['with'], {'name': 'm3-targeted' + NATIVE_ARTIFACT_SUFFIX,
                                         'path': 'out/m3-ci/results/\n.cache/node-oracle/v24.21.0/executables/${{ matrix.target }}/',
                                         'include-hidden-files': True, 'if-no-files-found': 'error', 'retention-days': 7})

    def test_five_native_targets_consume_exact_ubuntu_supply(self):
        workflow = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())
        self.assertEqual(workflow['permissions'], {'contents': 'read'})
        self.assertEqual(workflow['env']['GIT_CONFIG_COUNT'], '1')
        self.assertEqual(workflow['env']['GIT_CONFIG_KEY_0'], 'core.autocrlf')
        self.assertEqual(workflow['env']['GIT_CONFIG_VALUE_0'], 'false')
        jobs = workflow['jobs']
        self.assertEqual(jobs['supply']['runs-on'], 'ubuntu-24.04')
        failure_upload, = [step for step in jobs['supply']['steps']
                            if step.get('with', {}).get('name', '').startswith('m3-ubuntu-failed-')]
        self.assertEqual(failure_upload['if'], '${{ failure() }}')
        native = jobs['native']
        inventory = m3_ci.catalog()
        self.assertIn(PROMISE_HOOKS, m3_ci.current_ci_suites('linux-x64', inventory))
        for target in ('win-x64', 'darwin-x64', 'darwin-arm64', 'linux-arm64'):
            self.assertNotIn(PROMISE_HOOKS, m3_ci.current_ci_suites(target, inventory))
        matrix = native['strategy']['matrix']['include']
        targets = {row['target']: row['runner'] for row in matrix}
        self.assertEqual(len(matrix), len(targets))
        disabled = next(row for row in matrix if row['target'] == 'darwin-x64')
        self.assertEqual(disabled, {
            'target': 'darwin-x64', 'runner': 'macos-15-intel', 'status': 'not_run',
            'required': False, 'reason': 'temporarily disabled',
            'restore_task': 'macos-intel-native-recovery'})
        self.assertEqual(native['strategy']['matrix']['exclude'], [{'target': 'darwin-x64'}])
        self.assertEqual({target for target in targets
                          if next(row for row in matrix if row['target'] == target).get('required', True)},
                         set(ACTIVE_M3_TARGETS))
        self.assertEqual({m3_ci.TARGETS[target]: runner for target, runner in targets.items() if next(row for row in matrix if row['target'] == target).get('required', True)},
                         {(row['os'], row['arch']): row['runner'] for row in ACTIVE_NATIVE})
        endurance = jobs['extended-endurance']
        self.assertEqual(endurance['timeout-minutes'], 145)
        self.assertCountEqual(endurance['strategy']['matrix']['include'],
                              [row for row in matrix if row['target'] in ('linux-x64', 'win-x64')])
        for name in ('native', 'extended-endurance'):
            self.assertIs(jobs[name]['strategy']['fail-fast'], False)
            self.assertEqual(jobs[name]['runs-on'], '${{ matrix.runner }}')
            steps = jobs[name]['steps']
            prefix = 'python scripts/m3_ci.py run --lane '
            lanes = [step['run'][len(prefix):].split()[0] for step in steps if step.get('run', '').startswith(prefix)]
            self.assertTrue(steps[-1]['uses'].startswith('actions/upload-artifact@'))
            self.assertEqual(steps[-1]['if'], "${{ always() && matrix.target != 'darwin-x64' }}" if name == 'native' else '${{ always() }}')
            self.assertTrue(all('continue-on-error' not in step for step in steps))
            other = [step for step in steps if 'run' in step
                     and not step['run'].startswith('python scripts/m3_ci.py run ')
                     and not step['run'].startswith('python scripts/loader_bundle.py verify ')]
            if name == 'native':
                self.assertCountEqual(lanes, [*m3_ci.NATIVE_PUBLIC_CASES, 'startup', 'legacy', 'lifecycle', 'mixed',
                                              'oracle', 'numeric-nan-profile', 'commander', 'clack', 'signals-cli',
                                              'm2-c9', 'm2-darwin-c9', 'typed-capabilities'])
                control, diagnostic, network = other
                self.assertEqual(network['run'], 'python -B scripts/ci_network.py test')
                self.assertEqual(network['if'], "${{ needs.m3-plan.outputs.validation_profile == 'qualification' "
                                 "&& (matrix.target == 'linux-x64' || matrix.target == 'win-x64') }}")
                self.assertEqual(network['env']['NETWORK_SHA'], "${{ needs.supply.outputs.network-sha256 }}")
                self.assertEqual(control['run'],
                                 'python -B -m unittest discover -s tests/contracts -p test_node_oracle.py -k darwin_process_group')
                self.assertEqual(control['if'], "${{ !cancelled() && matrix.target == 'darwin-arm64' }}")
                lane, = [step for step in steps if '--lane cjs-root-metadata ' in step.get('run', '')]
                primary, = [step for step in steps
                            if step.get('with', {}).get('name', '').startswith('m3-native-${{')]
                self.assertEqual(lane['id'], 'cjs-root-metadata')
                self.assertLess(steps.index(lane), steps.index(diagnostic))
                self.assertLess(steps.index(diagnostic), steps.index(primary))
                self.assertEqual(diagnostic['if'], "${{ !cancelled() && steps.cjs-root-metadata.outcome == 'failure' "
                                 "&& (matrix.runner == 'macos-15' || matrix.runner == 'macos-15-intel') }}")
                self.assertEqual(diagnostic['timeout-minutes'], 18)
                self.assertEqual(diagnostic['run'], 'python scripts/m3_darwin_cryptex_diagnostic.py '
                                 '--target ${{ matrix.target }} --runner ${{ matrix.runner }} '
                                 '--lane out/m3-ci/results/cjs-root-metadata '
                                 '--output out/m3-ci/results/darwin-cryptex-diagnostic --scratch "$RUNNER_TEMP"')
                self.assertIn('out/m3-ci/results/\n', primary['with']['path'])
            else:
                self.assertEqual(other, [])
                self.assertEqual(lanes, ['full-mixed', 'soak'])
                self.assertEqual(steps[-1]['with']['name'], 'm3-soak' + NATIVE_ARTIFACT_SUFFIX)
                self.assertEqual(steps[-1]['with']['path'], 'out/m3-ci/results/')
                for lane in lanes:
                    route, = (step for step in steps if step.get('run', '').startswith(prefix + lane + ' '))
                    self.assertEqual(route['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' }}")
                    self.assertEqual(route['run'], prefix + lane + ' --supply out/m3-ci/supply --commit ${{ github.sha }} '
                                     '--target ${{ matrix.target }} --runner ${{ matrix.runner }} '
                                     '--output out/m3-ci/results/' + lane)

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

    def test_signed_oracle_upload_preserves_the_original_checkout_lock(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        producer = jobs['oracle-inputs']
        upload, = (step for step in producer['steps'] if step.get('id') == 'upload-oracle')
        self.assertEqual(upload['with']['path'].splitlines(), [
            'out/m3-ci/oracle/',
            '.cache/node-oracle/v24.21.0/node-*.tar.xz',
            '.cache/node-oracle/v24.21.0/node-*.zip',
            '.cache/node-oracle/v24.21.0/SHASUMS256.txt',
            '.cache/node-oracle/v24.21.0/SHASUMS256.txt.sig',
            '.cache/node-oracle/v24.21.0/*.asc',
            'toolchains/node-oracle.lock.json',
        ])
        self.assertEqual(upload['with']['name'], 'm3-oracle-inputs-${{ github.sha }}-${{ github.run_attempt }}')
        self.assertIs(upload['with']['include-hidden-files'], True)
        self.assertEqual(producer['outputs']['artifact-id'], '${{ steps.upload-oracle.outputs.artifact-id }}')
        download, = (step for step in jobs['native']['steps'] if step.get('id') == 'download-oracle')
        self.assertEqual(download['with'], {
            'artifact-ids': '${{ needs.oracle-inputs.outputs.artifact-id }}',
            'path': '.',
        })

    def test_commander_uses_the_same_original_npm_transport_on_every_native_target(self):
        jobs = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())['jobs']
        producer = jobs['supply']
        self.assertEqual(sum('npm_inputs.py fetch' in step.get('run', '') for job in jobs.values()
                             for step in job['steps']), 1)
        self.assertEqual(producer['outputs']['npm-artifact-id'], '${{ steps.upload-npm.outputs.artifact-id }}')
        fetch, = (step for step in producer['steps'] if step.get('id') == 'fetch-npm')
        upload, = (step for step in producer['steps'] if step.get('id') == 'upload-npm')
        self.assertEqual(fetch['run'], 'python scripts/npm_inputs.py fetch --cache .cache/npm-m3-02 '
                         '--report out/m3-ci/npm/acquisition.json')
        self.assertEqual(upload['if'], "${{ !cancelled() && steps.fetch-npm.outcome == 'success' && "
                         "(needs.m3-plan.outputs.m3_mode != 'targeted' || contains(needs.m3-plan.outputs.m3_groups, 'applications')) }}")
        self.assertEqual(upload['with']['path'], 'out/m3-ci/npm/acquisition.json\n'
                         '.cache/npm-m3-02/*.tgz\n.cache/npm-m3-02/*.json')
        self.assertIs(upload['with']['include-hidden-files'], True)
        self.assertEqual(upload['with']['if-no-files-found'], 'error')
        steps = jobs['native']['steps']
        download, = (step for step in steps if step.get('id') == 'download-npm')
        self.assertEqual(download['with'], {'artifact-ids': '${{ needs.supply.outputs.npm-artifact-id }}',
                                            'path': '.'})
        self.assertIn("needs.supply.outputs.npm-artifact-id != ''", download['if'])
        route, = (step for step in steps if ' --lane commander ' in step.get('run', ''))
        self.assertEqual(route['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' && "
                         "steps.download-oracle.outcome == 'success' && steps.download-npm.outcome == 'success' }}")
        self.assertIn('--target ${{ matrix.target }}', route['run'])
        self.assertIn('--npm-cache .cache/npm-m3-02 --npm-receipt out/m3-ci/npm/acquisition.json', route['run'])
        self.assertIn('--output out/m3-ci/results/commander', route['run'])
        self.assertEqual(steps[-1]['if'], "${{ always() && matrix.target != 'darwin-x64' }}")
        self.assertIn('out/m3-ci/results/', steps[-1]['with']['path'])


    def test_clack_uses_the_original_packages_on_real_supported_terminal_targets(self):
        workflow = json.loads((ROOT / '.github/workflows/m3-acceptance.yml').read_bytes())
        steps = workflow['jobs']['native']['steps']
        routes = [step for step in steps if ' --lane clack ' in step.get('run', '')]
        self.assertEqual(len(routes), 1)
        route, = routes
        self.assertEqual(route['if'], "${{ !cancelled() && steps.download-supply.outcome == 'success' && "
                         "steps.download-oracle.outcome == 'success' && steps.download-npm.outcome == 'success' }}")
        self.assertIn('--target ${{ matrix.target }}', route['run'])
        self.assertIn('--npm-cache .cache/npm-m3-02 --npm-receipt out/m3-ci/npm/acquisition.json', route['run'])
        self.assertIn('--output out/m3-ci/results/clack', route['run'])
        self.assertEqual(steps[-1]['if'], "${{ always() && matrix.target != 'darwin-x64' }}")
        self.assertIn('out/m3-ci/results/', steps[-1]['with']['path'])

    def test_clack_rejects_a_missing_original_even_after_a_zero_child_exit(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            output = base / 'work'
            output.mkdir()
            arguments = SimpleNamespace(target='linux-x64', oracle_receipt=base / 'oracle.json',
                                        npm_cache=base / 'npm', oracle_cache=base / 'oracle')
            report = {'status': 'fail'}
            with patch.object(m3_ci, 'verify_application_inputs', return_value=(None, {}, {}, {}, {})), \
                    patch.object(m3_ci, 'invoke', return_value=0):
                with self.assertRaisesRegex(FileNotFoundError, 'clack.json'):
                    m3_ci.run_clack(arguments, report, output, base, [])
            self.assertEqual(report['status'], 'fail')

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

    def test_current_ci_selects_stream_on_all_native_targets(self):
        import m3_stream_oracle

        inventory = m3_ci.catalog()
        for target in m3_ci.TARGETS:
            with self.subTest(target=target):
                self.assertIn(m3_stream_oracle.SUITE, m3_ci.current_ci_suites(target, inventory))

    def test_current_ci_requires_sync_files_on_all_native_targets(self):
        from m3_sync_files import SUITE

        inventory = m3_ci.catalog()
        for target in m3_ci.TARGETS:
            with self.subTest(target=target):
                self.assertIn(SUITE, m3_ci.current_ci_suites(target, inventory))
                self.assertIn(target, inventory['cases']['26-numeric-flags']['applicable'])

    def test_incomplete_oracle_replay_must_cover_all_selected_cases(self):
        from m3_exit_finish import STRONG_SUITE, SUITE, UNSETTLED_CASE, UNSETTLED_DECLARATION

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'oracle'
            output.mkdir()
            for item in (root / 'acquisition.json', root / m3_ci.LINEAGE, root / 'index.json'):
                item.write_text('{}', encoding='utf-8')
            args = SimpleNamespace(target='linux-x64', oracle_receipt=root / 'acquisition.json')
            acquired = {'lock': {'path': '/producer/toolchains/node-oracle.lock.json'}}
            lineage = {'workspace': '/producer'}
            inventory = m3_ci.catalog()
            selected = set(m3_ci.current_ci_suites(args.target, inventory))
            required = sorted(case_id for case_id, case in inventory['cases'].items()
                              if args.target in case['applicable'] and case['route'] and case['route']['suite'] in selected
                              and not case.get('c_route') and not case.get('native_route'))
            self.assertNotIn('04-discovery', required)
            capability_suite = inventory['cases']['04-discovery']['route']['suite']
            row = {'target': args.target, 'oracle': {'scope': 'current-ci', 'errors': {}, 'replayed_suites': {}},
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

            with patch.object(m3_ci, 'invoke', side_effect=write_replay):
                with self.assertRaisesRegex(ValueError, 'all selected public contracts'):
                    m3_ci.verify_oracle_lane(args, output, root, lineage, acquired, root / 'index.json', {})
                self.assertIn(UNSETTLED_CASE, required)
                observed = {'status': 'expected_difference', 'comparison_status': 'expected_difference',
                            'comparison': 'mismatch', 'execution': 'fail', 'parity': False,
                            'differences': ['stderr'], 'signed_application_code': -1}
                log = m3_ci.identity(root / 'index.json')
                observed['raw'] = {role: {'exit_code': 255, 'trace': log, 'stdout': log, 'stderr': log}
                                   for role in ('oracle', 'product')}
                row['oracle']['unsettled_acceptance_policy'] = m3_ci.identity(Path(m3_ci.m3_exit_finish.__file__))
                row['cases']['pass'] = [case for case in required if case != UNSETTLED_CASE]
                row['cases']['accepted_differences'] = {
                    UNSETTLED_CASE: {'status': 'accepted_difference', 'declaration': UNSETTLED_DECLARATION},
                }
                row['oracle']['expected_differences'] = {UNSETTLED_CASE: observed}
                row['oracle']['replayed_suites'] = {name: {'raw': 'pass'} for name in selected}
                row['oracle']['replayed_suites'][SUITE][UNSETTLED_CASE] = 'expected_difference'
                builtin_raw = row['oracle']['replayed_suites'][capability_suite] = {
                    '04-builtin-common': 'pass', '04-builtin-missing-export': 'pass',
                }
                row['oracle'].pop('scope')
                for name, scope in (('old-scope', None), ('historical-scope', 'historical-current-ci')):
                    with self.subTest(scope=scope):
                        if scope:
                            row['oracle']['scope'] = scope
                        second = root / name
                        second.mkdir()
                        with self.assertRaisesRegex(ValueError, 'all selected public contracts'):
                            m3_ci.verify_oracle_lane(args, second, root, lineage, acquired, root / 'index.json', {})
                row['oracle']['scope'] = 'current-ci'
                complete = root / 'complete-oracle-only'
                complete.mkdir()
                m3_ci.verify_oracle_lane(args, complete, root, lineage, acquired, root / 'index.json', {})

                builtin_raw['04-builtin-common'] = 'invalid'
                bad_builtin = root / 'invalid-builtin-discovery'
                bad_builtin.mkdir()
                with self.assertRaisesRegex(ValueError, 'every suite case'):
                    m3_ci.verify_oracle_lane(args, bad_builtin, root, lineage, acquired, root / 'index.json', {})
                builtin_raw['04-builtin-common'] = 'pass'

                unexpected = root / 'mismatched-custom-diagnostic'
                unexpected.mkdir()
                for field, invalid in (('status', 'fail'), ('comparison', 'match'), ('execution', 'pass'),
                                       ('parity', True), ('differences', ['stderr', 'stdout']),
                                       ('signed_application_code', -1.0), ('raw', {})):
                    with self.subTest(field=field):
                        valid = observed[field]
                        observed[field] = invalid
                        with self.assertRaisesRegex(ValueError, 'all selected public contracts'):
                            m3_ci.verify_oracle_lane(args, unexpected, root, lineage, acquired, root / 'index.json', {})
                        observed[field] = valid
                        (unexpected / 'schema-check.json').unlink()
                        (unexpected / 'matrix.json').unlink()

                raw_product = observed['raw'].pop('product')
                with self.assertRaisesRegex(ValueError, 'all selected public contracts'):
                    m3_ci.verify_oracle_lane(args, unexpected, root, lineage, acquired, root / 'index.json', {})
                observed['raw']['product'] = raw_product

                row['oracle']['replayed_suites'][STRONG_SUITE]['19-strong-sync'] = 'invalid'
                third = root / 'invalid-unmapped-case'
                third.mkdir()
                with self.assertRaisesRegex(ValueError, 'every suite case'):
                    m3_ci.verify_oracle_lane(args, third, root, lineage, acquired, root / 'index.json', {})



if __name__ == '__main__':
    unittest.main()
