# SPDX-License-Identifier: MIT
"""The native catalog routes the original synchronous filesystem contracts."""
import json
import shutil
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from input_fixtures import oracle_supplier_fixture

from m3_native_matrix import (Originals, TARGETS, catalog, collect_oracle, recorded_path,
                              replay_target_oracle)
import m3_sync_files
import sdk
from m3_sync_files import preflight_capture
from workflow_support import identity, write_json


class SyncFileCatalog(unittest.TestCase):
    def test_fixed_oracle_routes_use_original_fixtures(self):
        cases = catalog()['cases']
        for case_id, stem in {'26-sync-files': 'basic', '26-options': 'options',
                              '26-spans': 'spans', '26-numeric-flags': 'numeric-flags'}.items():
            with self.subTest(case_id=case_id):
                case = cases[case_id]
                self.assertEqual(case['source'], f'tests/fixtures/node-fs/{stem}.mjs')
                self.assertEqual(case['route']['cases'], [case_id])
                self.assertEqual(set(case['applicable']), set(TARGETS))

    def test_fsync_requires_real_oracle_side_effects_on_every_native_target(self):
        case = catalog()['cases']['fsync']
        self.assertEqual(set(case['applicable']), set(TARGETS))
        self.assertEqual(case['source'], 'tests/fixtures/node-fsync/main.mjs')
        self.assertEqual(case['route'], {'suite': m3_sync_files.SUITE, 'cases': ['fsync']})

        suite = ROOT / m3_sync_files.SUITE
        fixtures = json.loads(suite.read_bytes())['cases']
        self.assertEqual(next(c for c in fixtures if c['id'] == 'fsync')['files'], ['qaplet-fsync.tmp'])
        for spec in fixtures:
            source = (suite.parent / spec['fixture']).resolve().relative_to(ROOT).as_posix()
            self.assertEqual(sdk.RECIPE.count(source), 1, source)

    def test_windows_flags_are_native_and_unsupported_extensions_are_product_only(self):
        inventory = catalog()['cases']
        expectations = {
            '26-windows-public-flags': ('windows-public-flags', True),
            '26-numeric-extensions-negative': ('product-numeric-extensions', False),
            '26-windows-filemap': ('windows-filemap', True),
        }
        for name, (source, parity) in expectations.items():
            with self.subTest(name=name):
                case = inventory[name]
                self.assertEqual(case['applicable'], ['win-x64'])
                self.assertEqual(case['source'], f'tests/fixtures/node-fs/{source}.mjs')
                self.assertEqual(case['route'], {'suite': m3_sync_files.SUITE, 'cases': [name]})
                self.assertEqual(case['parity'], parity)
        self.assertEqual(inventory['26-windows-filemap']['native_route']['lane'], 'sync_files_c')

    def test_windows_filemap_credit_requires_both_public_seams(self):
        case = m3_sync_files.WINDOWS_FILEMAP
        for oracle, native, expected in (
                ('pass', 'pass', 'pass'), ('pass', 'not_run', 'not_run'),
                ('not_run', 'pass', 'not_run'), ('pass', 'invalid', 'nonpassing'),
                ('invalid', 'pass', 'nonpassing')):
            with self.subTest(oracle=oracle, native=native):
                row = {'cases': {'not_run': [case], 'pass': [], 'nonpassing': {}},
                       'oracle': {'windows_filemap': {'status': oracle}},
                       'sync_files_c': {'ordinary': {case: {'status': native}}}}
                m3_sync_files.score_windows_filemap(row)
                self.assertEqual([kind for kind, results in row['cases'].items() if case in results],
                                 [expected])

    def test_explicit_darwin_suite_collects_and_replays_only_fixed_derivations(self):
        source = ROOT / 'tests/fixtures/node-fs/numeric-flags.mjs'
        original = source.read_bytes()
        options = ROOT / 'tests/fixtures/node-fs/options.mjs'
        original_options = options.read_bytes()
        append_check = b"eq(fs.readFileSync(p).at(-1),120);"
        positioned_check = b"eq(fs.readFileSync(p).toString('hex'),'784234d806df42002100');"
        template = json.loads((ROOT / m3_sync_files.SUITE).read_bytes())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            handoff, cli = root / 'handoff.json', root / 'qaplet.com'
            cli.touch()
            supplier = oracle_supplier_fixture(cli)
            write_json(handoff, {'status': 'pass', 'primary_artifacts': [identity(cli)], "source": "a" * 40, "recipe": "b" * 64,
                                "supplier": identity(supplier)})
            for target in ('darwin-x64', 'darwin-arm64'):
                with self.subTest(target=target):
                    output = root / target
                    report = output / 'node-oracle-fs-sync-suite.json'
                    generated = report.with_name(report.stem + '-fixtures')
                    expected = generated / source.name
                    architecture = TARGETS[target][1]
                    host = {'os': 'Darwin', 'cpu': architecture, 'execution_arch': architecture,
                            'execution_mode': 'native', 'kernel': 'test', 'page_size': 4096}
                    args = SimpleNamespace(target=target, handoff=handoff, cli=cli, loader=None, loader_manifest=None,
                                           output_dir=output, suite=[m3_sync_files.SUITE], acquisition=None,
                                           cache=None, timeout=1, max_output_bytes=1024)

                    def differential(command, result):
                        self.assertEqual(command.suite, generated / 'suite.json')
                        cases = json.loads(command.suite.read_bytes())['cases']
                        self.assertEqual([case['id'] for case in cases], [case['id'] for case in template['cases']])
                        for case, frozen in zip(cases, template['cases'], strict=True):
                            self.assertEqual({key: value for key, value in case.items() if key != 'fixture'},
                                             {key: value for key, value in frozen.items() if key != 'fixture'})
                            path = Path(case['fixture'])
                            if case['id'] == '26-numeric-flags':
                                self.assertEqual(path, expected)
                                xnu = b'create:512,exclusive:2048,truncate:1024,append:8'
                                linux = b'create:64,exclusive:128,truncate:512,append:1024'
                                self.assertEqual(path.read_bytes().count(xnu), 1)
                                self.assertEqual(path.read_bytes().replace(xnu, linux, 1), original)
                            elif case['id'] == '26-options':
                                self.assertEqual(path, generated / options.name)
                                body = path.read_bytes()
                                self.assertEqual(body.count(positioned_check), 1)
                                self.assertEqual(body.replace(positioned_check, append_check, 1), original_options)
                            else:
                                self.assertEqual(path, (ROOT / m3_sync_files.SUITE).parent.joinpath(
                                    frozen['fixture']).resolve())
                        result.update(status='pass', suite=identity(command.suite), cases=[
                            {'id': case['id'], 'fixture': identity(Path(case['fixture']))} for case in cases
                        ])

                    with patch('m3_native_matrix.node_oracle.measured_host', return_value=host), \
                            patch('m3_native_matrix.native_host'), patch('m3_native_matrix.validate_loader'), \
                            patch('m3_native_matrix.node_oracle.differential', side_effect=differential):
                        self.assertEqual(collect_oracle(args), 0)
                    receipt = json.loads(report.read_bytes())
                    recorded = recorded_path(report)

                    def replay(originals):
                        return m3_sync_files.replay_darwin_suite(
                            originals, receipt, ROOT, recorded_path(ROOT), recorded, template)

                    refs = {'26-numeric-flags': identity(expected),
                            '26-options': identity(generated / options.name)}
                    self.assertEqual(replay(Originals([])), refs)
                    moved = root / (target + '-archive')
                    shutil.copytree(output, moved)
                    self.assertEqual(replay(Originals([f'{output}={moved}'])), refs)

                    manifest = generated / 'suite.json'
                    proper = manifest.read_bytes()
                    manifest.write_bytes(proper.replace(b'26-numeric-flags', b'26-numeric-false', 1))
                    receipt['suite'] = identity(manifest)
                    with self.assertRaisesRegex(ValueError, 'differs from its fixed derivation: suite.json'):
                        replay(Originals([]))
                    manifest.write_bytes(proper)
                    receipt['suite'] = identity(manifest)

                    derived_options = generated / options.name
                    proper = derived_options.read_bytes()
                    derived_options.write_bytes(proper.replace(b'7842', b'7042', 1))
                    option_row = next(row for row in receipt['cases'] if row['id'] == '26-options')
                    option_row['fixture'] = identity(derived_options)
                    with self.assertRaisesRegex(ValueError, 'differs from its fixed derivation: options.mjs'):
                        replay(Originals([]))
                    derived_options.write_bytes(proper)
                    option_row['fixture'] = identity(derived_options)

                    numeric = next(row for row in receipt['cases'] if row['id'] == '26-numeric-flags')
                    outside = root / (target + '.mjs')
                    outside.write_bytes(expected.read_bytes())
                    with self.assertRaisesRegex(ValueError, 'redirected'):
                        replay(Originals([f'{expected}={outside}']))
                    expected.write_bytes(expected.read_bytes().replace(b'append:8}', b'append:9}', 1))
                    numeric['fixture'] = identity(expected)
                    with self.assertRaisesRegex(ValueError, 'differs from its fixed derivation'):
                        replay(Originals([]))
                    expected.write_bytes(outside.read_bytes() + b' ')
                    numeric['fixture'] = identity(expected)
                    with self.assertRaisesRegex(ValueError, 'byte length'):
                        replay(Originals([]))
        self.assertEqual(source.read_bytes(), original)
        self.assertEqual(options.read_bytes(), original_options)

    def test_archived_and_current_ci_accept_their_exact_filesystem_suite_inventories(self):
        from m3_builtin_capabilities import SUITE as builtin_suite
        from m3_native_matrix import CI_SUPPLY, CURRENT_CI_SUITES, PRE_STREAM_CI_SUITES, PRE_SYNC_FILES_CI_SUITES

        r24_recipe = '978d5646ab3d01e3e4780c1eafce4c22fda78bd590598a5b84054a9fe7694060'
        recipe = 'e40f141ce1cc69ca5d20632ec79761fe59c5a6650573da58e16de9561a2f4758'
        archived = '19052016d172e49313a62851719e93387181d129'
        snapshots = (
            ('3b80bd409dec5ed9e975b61bf38a52da229d0dda', r24_recipe, PRE_STREAM_CI_SUITES, PRE_STREAM_CI_SUITES),
            ('2ee7df9e880c25b17b5f377b9d8352e33b713c17', recipe, PRE_STREAM_CI_SUITES, PRE_STREAM_CI_SUITES),
            ('9127de467c2474fd472ef6fba95d60894b256a79', recipe, PRE_SYNC_FILES_CI_SUITES, PRE_SYNC_FILES_CI_SUITES),
            (archived, recipe, PRE_SYNC_FILES_CI_SUITES, CURRENT_CI_SUITES),
            (archived, 'b' * 64, CURRENT_CI_SUITES, CURRENT_CI_SUITES),
            ('a' * 40, recipe, CURRENT_CI_SUITES, CURRENT_CI_SUITES),
        )
        inventory = catalog()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            handoff_path, index_path, cli = (root / name for name in ('lineage.json', 'index.json', 'qaplet.com'))
            cli.touch()
            empty_receipt = root / 'node-oracle-fs-sync-suite.json'
            empty_receipt.touch()
            builtin_receipt = root / 'node-oracle-capabilities-suite.json'
            builtin_receipt.touch()
            acquisition = {'sha256': 'acquisition', 'size_bytes': 1}
            for source, sha, darwin_suites, other_suites in snapshots:
                for target in TARGETS:
                    with self.subTest(source=source, target=target, recipe=sha):
                        system = TARGETS[target][0]
                        expected = set(darwin_suites if system == 'Darwin' else other_suites)
                        if target != 'linux-x64':
                            expected.discard('tests/fixtures/node-oracle/fs-stream-promise-hooks-suite.json')
                        handoff = {'schema': CI_SUPPLY, 'source': source, 'recipe': sha,
                                   'status': 'pass', 'primary_artifacts': [identity(cli)]}
                        write_json(handoff_path, handoff)
                        supply = identity(handoff_path)

                        def replay(suites):
                            write_json(index_path, {'target': target, 'scope': 'current-ci', 'host': {},
                                                    'handoff': supply, 'cli': identity(cli), 'loader': None,
                                                    'acquisition': acquisition, 'suites': {
                                                        name: identity(builtin_receipt if name == builtin_suite
                                                                       else empty_receipt)
                                                        for name in suites}})
                            row = {'cases': {'pass': [], 'nonpassing': {}, 'not_run': []}}
                            replay_target_oracle(Originals([]), identity(index_path), target, supply,
                                                 handoff, inventory, row, acquisition)
                            return row['oracle']

                        with patch('m3_native_matrix.native_host'), patch('m3_native_matrix.validate_loader'), \
                                patch('m3_native_matrix.verify_archived_ci_supplier') as verify_supplier, \
                                patch('m3_native_matrix.oracle_suite', return_value={}):
                            self.assertEqual(set(replay(expected)['replayed_suites']), expected)
                            if source == 'a' * 40 or sha == 'b' * 64:
                                verify_supplier.assert_not_called()
                            else:
                                self.assertEqual(verify_supplier.call_args.args[1:], (handoff, sha))
                            with self.assertRaisesRegex(ValueError, 'current CI Oracle suites'):
                                replay(expected ^ {m3_sync_files.SUITE})

    def test_retained_capture_must_fit_the_combined_command_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory).resolve() / 'oracle'
            raw = cwd.with_name('oracle-capture')
            raw.mkdir()
            for name, data in {'stdin.bin': b'', 'stdout.log': b'o', 'stderr.log': b'e'}.items():
                (raw / name).write_bytes(data)
            streams = {name: identity(raw / (name + '.log')) for name in ('stdout', 'stderr')}
            command = {
                'cwd': str(cwd), 'pid': 1, 'exit_code': 0,
                'started_at': '2026-01-01T00:00:00+00:00', 'finished_at': '2026-01-01T00:00:01+00:00',
                'timed_out': False, 'supervisor_reason': None, 'max_output_bytes': 1,
                'capture': {'retained_budget_bytes': 1, 'truncated': False,
                            'observed_temporary_bytes': {'stdout': 1, 'stderr': 1},
                            'observed_overshoot_bytes': 0},
                'stdin': identity(raw / 'stdin.bin'), 'logs': streams, 'supervisor_cleanup': {},
                **{name + '_log': ref['path'] for name, ref in streams.items()},
            }

            def preflight(target='linux-x64'):
                preflight_capture(Originals([]), command, target, recorded_path(cwd), cwd, 10)

            with self.assertRaisesRegex(ValueError, 'combined'):
                preflight()
            command['max_output_bytes'] = 2
            with self.assertRaisesRegex(ValueError, 'budget'):
                preflight()
            command['capture']['retained_budget_bytes'] = True
            command['max_output_bytes'] = 1
            with self.assertRaisesRegex(ValueError, 'budget'):
                preflight()
            command['max_output_bytes'] = command['capture']['retained_budget_bytes'] = 2
            preflight()
            preflight('win-x64')

            capture = command['capture']
            capture['observed_temporary_bytes']['stdout'] = 12345
            with self.assertRaisesRegex(ValueError, 'Completed capture counters'):
                preflight()
            capture['observed_temporary_bytes']['stdout'] = 1
            capture['observed_overshoot_bytes'] = 67890
            with self.assertRaisesRegex(ValueError, 'Completed capture counters'):
                preflight('win-x64')
            capture['truncated'] = True
            preflight()
            capture['truncated'] = False
            command['exit_code'] = 1
            preflight()

            command['exit_code'] = 0
            capture['observed_overshoot_bytes'] = 0
            group = {}
            for phase in ('before', 'after'):
                logs = {}
                for stream in ('stdout', 'stderr'):
                    leaf = raw / f'group-{phase}.{stream}.log'
                    leaf.write_bytes(b'process group observation')
                    logs[stream] = identity(leaf)
                group[phase] = {'logs': logs}
            command['supervisor_cleanup']['darwin_group'] = group
            preflight('darwin-arm64')


if __name__ == '__main__':
    unittest.main()
