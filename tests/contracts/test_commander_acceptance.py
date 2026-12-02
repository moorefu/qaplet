# SPDX-License-Identifier: MIT
"""Verify Commander receipts against their retained captures."""
import errno
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import commander_acceptance as commander
from m3_native_matrix import Originals
import npm_inputs
from workflow_support import identity


class CommanderFileFieldsContract(unittest.TestCase):
    def test_windows_file_rejection_preserves_both_observed_path_spellings(self):
        captures = (
            (r'F:\qaplet-m3-build-work-20261201\out\local-useful-cli-bd96f970-46859268583'
             r'\win-x64\file-fields-raw\missing-file\product',
             r'F:\qaplet-m3-build-work-20261201\out\local-useful-cli-bd96f970-46859268583'
             r'\win-x64\file-fields-raw\missing-file\product\missing.txt', 'drive-absolute'),
            (r'C:\Temp\qaplet-commander-_nf7ija9',
             r'\Temp\qaplet-commander-_nf7ija9\missing.txt', 'drive-rooted'),
        )
        case = next(case for case in commander.file_field_cases() if case.name == 'missing-file')
        for cwd, path, spelling in captures:
            with self.subTest(spelling=spelling):
                command = dict(cwd=cwd, exit_code=0, supervisor_reason=None)
                fields = dict(errorClass='Error', name='Error', present=['code', 'errno', 'syscall', 'path'],
                              fields=dict(code='ENOENT', errno=-4058, syscall='open', path=path))
                with patch.object(commander.os, 'name', 'nt'):
                    observed = commander.evaluate_output(case, 'product', command, commander.FILE_ERRORS,
                                                         json.dumps(fields), '', None, True, True)
                self.assertTrue(all(observed['checks'].values()), observed)
                self.assertEqual(observed['error_fields'], fields)
                self.assertEqual(observed['path_spelling'], spelling)

    def test_windows_file_rejection_rejects_wrong_paths_and_fields(self):
        case = next(case for case in commander.file_field_cases() if case.name == 'missing-file')
        command = dict(cwd=r'F:\retained\product', exit_code=0, supervisor_reason=None)
        fields = dict(code='ENOENT', errno=-4058, syscall='open', path=r'F:\retained\product\missing.txt')
        mutations = (
            dict(path=r'D:\retained\product\missing.txt'),
            dict(path=r'F:\retained\oracle\missing.txt'),
            dict(path=r'\retained\oracle\missing.txt'),
            dict(path=r'F:\retained\product\other.txt'),
            dict(path=r'F:\retained\product\.\missing.txt'),
            dict(path='missing.txt'),
            dict(path=None),
            dict(code='ENOTDIR'),
            dict(errno=-4052),
            dict(errno=-4058.0),
            dict(syscall='stat'),
            dict(dest='unexpected.txt'),
        )
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                stdout = json.dumps(dict(errorClass='Error', name='Error', present=list(fields),
                                         fields=fields | mutation))
                with patch.object(commander.os, 'name', 'nt'):
                    observed = commander.evaluate_output(case, 'product', command, commander.FILE_ERRORS,
                                                         stdout, '', None, True, True)
                self.assertFalse(observed['checks']['stdout'], observed)

        fields['path'] = r'\retained\product\missing.txt'
        stdout = json.dumps(dict(errorClass='Error', name='Error', present=list(fields), fields=fields))
        with patch.object(commander.os, 'name', 'nt'):
            observed = commander.evaluate_output(case, 'oracle', command, commander.FILE_ERRORS,
                                                 stdout, '', None, True, True)
        self.assertFalse(observed['checks']['stdout'], observed)

    def test_file_rejection_rejects_duplicate_observation_keys(self):
        case = next(case for case in commander.file_field_cases() if case.name == 'missing-file')
        command = dict(cwd=r'F:\retained\product', exit_code=0, supervisor_reason=None)
        fields = dict(code='ENOENT', errno=-4058, syscall='open', path=r'F:\retained\product\missing.txt')
        original = json.dumps(dict(errorClass='Error', name='Error', present=list(fields), fields=fields))
        for stdout in (original.replace('"name":', '"name": "Other", "name":'),
                       original.replace('"code":', '"code": "EISDIR", "code":')):
            with patch.object(commander.os, 'name', 'nt'):
                observed = commander.evaluate_output(case, 'product', command, commander.FILE_ERRORS,
                                                     stdout, '', None, True, True)
            self.assertFalse(observed['checks']['stdout'], observed)

    def test_windows_file_rejection_retains_failed_completion_checks(self):
        case = next(case for case in commander.file_field_cases() if case.name == 'missing-file')
        fields = dict(code='ENOENT', errno=-4058, syscall='open', path=r'F:\retained\product\missing.txt')
        stdout = json.dumps(dict(errorClass='Error', name='Error', present=list(fields), fields=fields))
        for exit_code, reason, failed in ((1, None, 'exit_code'), (0, 'timeout', 'supervisor')):
            with self.subTest(failed=failed):
                command = dict(cwd=r'F:\retained\product', exit_code=exit_code, supervisor_reason=reason)
                with patch.object(commander.os, 'name', 'nt'):
                    observed = commander.evaluate_output(case, 'product', command, commander.FILE_ERRORS,
                                                         stdout, '', None, True, True)
                self.assertTrue(observed['checks']['stdout'], observed)
                self.assertFalse(observed['checks'][failed], observed)


class CommanderReplayContract(unittest.TestCase):
    def test_rejects_tampered_retained_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory).resolve()
            target = 'win-x64' if os.name == 'nt' else 'linux-x64'
            lock = {'packages': {}, 'profile': 'replay-control'}
            manifest = npm_inputs.materialized_manifest(lock, identity(commander.NPM_LOCK)['sha256'])
            node, product = ['node', '--fixed-profile'], ['qaplet', 'run', '--compat=node']
            cases = commander.selected_cases(target)
            rows = []
            for case in cases:
                row = dict(case_id=case.case_id, variant=case.name, status='match', outputs_match=True)
                rows.append(row)
                for side, launcher in (('oracle', node), ('product', product)):
                    fixture = commander.IMPORTS if case.name == 'original-imports' else commander.APP
                    cwd = raw / case.name / side
                    capture = cwd.with_name(side + '-capture')
                    cwd.mkdir(parents=True)
                    capture.mkdir()
                    (cwd / fixture.name).write_bytes(fixture.read_bytes())
                    (cwd / commander.SOURCE).write_bytes(commander.SOURCE_BYTES)
                    (cwd / 'npm-inputs.json').write_bytes(json.dumps(manifest).encode())
                    destination = None
                    if case.destination is not None:
                        output = cwd / commander.DESTINATION
                        output.write_bytes(case.destination)
                        destination = identity(output)
                    stdout, stderr = ' '.join(case.stdout), ' '.join(case.stderr)
                    imports = fields = None
                    if case.file_error:
                        code, path = case.file_error
                        stderr = f'qaplet-transform: {code} (open) {json.dumps(path)}\n'
                        fields = [code, 'open', path]
                    if case.name == 'original-imports':
                        imports = dict(commandIsEmitter=True, childSpawn='function', childClass='function',
                                       fs='function', path='function', util='active')
                        if side == 'oracle':
                            imports.update(release='node', runtimeVersion='v24.21.0', node='24.21.0')
                        else:
                            matrix = json.loads((ROOT / 'compat/matrix.json').read_bytes())['identity']
                            imports.update(release='qaplet', runtimeVersion='v' + matrix['version'],
                                           qaplet=matrix['version'], quickjs=matrix['engine_commit'])
                        stdout = json.dumps(imports)
                    stdin = capture / 'stdin.bin'
                    stdin.touch()
                    logs = {}
                    for name, text in (('stdout', stdout), ('stderr', stderr)):
                        path = capture / (name + '.log')
                        path.write_bytes(text.encode())
                        logs[name] = identity(path)
                    cleanup = dict(complete=True, retained_processes_before_cleanup=0)
                    if target == 'win-x64':
                        cleanup.update(scope='owned non-breakaway Job', leader_pid=42, created_suspended=True,
                                       assigned_before_resume=True, terminate_owned_job=True,
                                       live_job_members_before_cleanup=[], active_processes=0)
                    else:
                        cleanup.update(scope='owned POSIX process group', group_sigkill_sent=True,
                                       escaped_sessions_claimed=False, descendants_reaped_by_runner=False,
                                       live_group_members_after=0)
                    mode = 'regular file' if case.stdio == 'regular-files' else 'pipe'
                    suffix = ['--'] if side == 'product' else []
                    command = dict(argv=[*launcher, str(cwd / fixture.name), *suffix, *case.arguments],
                                   cwd=str(cwd), pid=42, exit_code=case.exit_code, timed_out=False,
                                   capture={'truncated': False}, supervisor_reason=None, supervisor_cleanup=cleanup,
                                   stdin=identity(stdin), logs=logs, stdout_log=logs['stdout']['path'],
                                   stderr_log=logs['stderr']['path'], parent_fstat_regular=[True, True, True],
                                   stdio=dict(stdin='empty regular file', stdout=mode, stderr=mode))
                    row[side] = dict(command=command, fixture=identity(fixture), destination=destination,
                                     permission_rejected_by_host=errno.EACCES if case.denied else None,
                                     stdout=stdout, stderr=stderr, imports=imports, error_fields=fields,
                                     expected_file_fields=None, path_spelling=None, checks=dict.fromkeys(
                                         ('exit_code', 'supervisor', 'fixture_and_input_preserved',
                                          'expected_directory_contents', 'destination', 'stdout', 'stderr'), True))

            profile_stderr = raw / 'oracle-profile-capture' / 'stderr.log'
            profile_stderr.parent.mkdir()
            profile_stderr.touch()
            probe = dict(stderr_log=str(profile_stderr), logs={'stderr': identity(profile_stderr)})
            receipt = dict(schema='qaplet.commander-acceptance.v1', scope='public-cli-differential',
                           retained_case_workspaces=True, target=target, product_path='empty', cases=rows,
                           oracle={'probe': probe})
            replay = commander.replay_cases
            self.assertEqual(replay(Originals([]), receipt, raw, target, node, product, lock),
                             [case.name for case in cases])
            changes = [('help', 'stdout', 'changed\n'), ('unknown', 'stderr', ''),
                       ('missing-file', 'error_fields', {'code': 'ENOENT', 'syscall': 'open', 'path': 'missing.txt'}),
                       ('missing-file', 'expected_file_fields', {}), ('missing-file', 'path_spelling', 'drive-absolute'),
                       ('original-imports', 'imports', None), ('help', 'imports', ...)]
            for variant, field, tampered in changes:
                with self.subTest(variant=variant, field=field):
                    changed = json.loads(json.dumps(receipt))
                    observed = next(row['product'] for row in changed['cases'] if row['variant'] == variant)
                    if tampered is ...:
                        del observed[field]
                    else:
                        observed[field] = tampered
                    with self.assertRaisesRegex(ValueError, f'{variant}/product.*saved observations'):
                        replay(Originals([]), changed, raw, target, node, product, lock)

            for exit_code in (False, 0.0):
                with self.subTest(exit_code=exit_code):
                    changed = json.loads(json.dumps(receipt))
                    help_row = next(row['product'] for row in changed['cases'] if row['variant'] == 'help')
                    help_row['command']['exit_code'] = exit_code
                    with self.assertRaisesRegex(ValueError, 'help/product.*saved observations'):
                        replay(Originals([]), changed, raw, target, node, product, lock)

            for command_is_emitter in (1, 1.0):
                with self.subTest(command_is_emitter=command_is_emitter):
                    changed = json.loads(json.dumps(receipt))
                    observed = next(row['product'] for row in changed['cases']
                                    if row['variant'] == 'original-imports')
                    stdout_log = Path(observed['command']['logs']['stdout']['path'])
                    original_stdout = stdout_log.read_bytes()
                    observed['imports']['commandIsEmitter'] = command_is_emitter
                    observed['stdout'] = json.dumps(observed['imports'])
                    try:
                        stdout_log.write_bytes(observed['stdout'].encode())
                        observed['command']['logs']['stdout'] = identity(stdout_log)
                        with self.assertRaisesRegex(ValueError, 'original-imports/product.*saved observations'):
                            replay(Originals([]), changed, raw, target, node, product, lock)
                    finally:
                        stdout_log.write_bytes(original_stdout)

            with self.subTest(capture='Oracle profile aliases Commander stderr'):
                profile_stderr.unlink()
                try:
                    os.link(raw / 'help' / 'product-capture' / 'stderr.log', profile_stderr)
                except OSError as error:
                    self.skipTest(f'Temporary volume does not support hardlinks: {error}')
                self.assertEqual(identity(profile_stderr), probe['logs']['stderr'])
                with self.assertRaisesRegex(ValueError, 'same physical case file'):
                    replay(Originals([]), receipt, raw, target, node, product, lock)
