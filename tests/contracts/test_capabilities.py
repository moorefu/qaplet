"""Public capability source generation/check command rejects declaration drift."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class CapabilitySourceContract(unittest.TestCase):
    def test_installer_preview_capabilities_match_factories_and_embedded_matrix(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        self.addCleanup(sys.path.pop, 0)
        import capabilities
        import qjb_preview

        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            qjb_preview.crypto_headers(work)
            crypto = json.loads((work / 'matrix.json').read_bytes())
            header = (work / 'capabilities_generated.h').read_text(encoding='ascii')
            qjb_preview.crypto_headers(work, installer=True)
            raw = (work / 'matrix.json').read_bytes()
            matrix = json.loads(raw)
            installed = (work / 'capabilities_generated.h').read_text(encoding='ascii')

        # Host ESM modules have their own registration path outside node:module.
        prefix, table = installed.split('typedef struct', 1)
        source = json.loads((ROOT / 'compat/matrix.json').read_bytes())
        self.assertEqual(crypto['identity']['version'], source['identity']['version'])
        self.assertEqual(matrix['identity']['version'], source['identity']['version'])
        self.assertEqual(table, header.split('typedef struct', 1)[1])
        embedded = json.loads(''.join(json.loads(line.strip().rstrip(';'))
                                      for line in prefix.splitlines() if line.startswith('  "')))
        self.assertEqual(embedded, dict(matrix, matrix_sha256=hashlib.sha256(raw).hexdigest()))
        factories = json.loads((ROOT / 'src/builtins.json').read_bytes())['installer']
        modules = {spec['id'] for spec in factories}
        self.assertEqual(modules, {'qaplet:fs', 'qaplet:compression', 'qaplet:archive'})
        for key, field in [('builtins', 'id'), ('entries', 'module')]:
            self.assertEqual([row for row in matrix[key] if row[field] not in modules], crypto[key])
        for spec in factories:
            module = spec['id']
            self.assertIn(dict(id=module, bare=False, registered=True, provider='installer'), matrix['builtins'])
            rows = [e for e in matrix['entries'] if e['module'] == module]
            self.assertTrue(any(e['dimension'] == 'module' for e in rows))
            self.assertTrue(all(e['modes'] == ['node'] and e['execution'] == 'not_run'
                                and not e['evidence'] for e in rows))
            exports = {e['path']: e['shape'] for e in rows if e['dimension'] == 'export'}
            self.assertEqual(exports, dict.fromkeys(spec['namedExports'], 'function') | {'default': 'object'})
        inspect = next(e['declaration'] for e in matrix['entries']
                       if e['module'] == 'qaplet:archive' and e['path'] == 'inspectSync')
        self.assertIn('{ policy: "target"; destination: string; sha256: string }', inspect)
        self.assertIn('{ policy?: "portable"; destination?: string; sha256?: string }', inspect)
        self.check_archive_types({e['path']: e['declaration'] for e in matrix['entries']
                                  if e['module'] == 'qaplet:archive' and e['dimension'] == 'export'},
                                 capabilities._RESOURCE_READER)
        windows = {(e['module'], e['path']): e for e in matrix['entries']
                   if e['dimension'] == 'platform' and e['platforms'] == ['win-x64']}
        sync = windows['qaplet:fs', 'syncDirectorySync']
        self.assertEqual(sync['status'], 'unsupported')
        self.assertIn('ENOTSUP', sync['difference'])
        self.assertIn('EPERM', windows['qaplet:fs', 'symlinkSync']['difference'])
        self.assertEqual(windows['qaplet:archive', 'extractSync.allowSymlinks']['status'], 'unsupported')
        with self.assertRaises(ValueError):
            capabilities.validate(matrix, node_crypto=True)
        matrix['builtins'][-1]['bare'] = True
        with self.assertRaises(ValueError):
            capabilities.validate(matrix, node_crypto=True, installer=True)

    def check_archive_types(self, declarations, reader):
        # Compare both projections against the same public signatures, including
        # callback shapes and conditional digest/destination requirements.
        source = (ROOT / 'types/installer/qaplet-archive.d.ts').read_text(encoding='utf-8')
        compact = lambda s: re.sub(r'\s+', '', re.sub(r'/\*\*.*?\*/', '', s, flags=re.S))
        types = compact(source)
        self.assertIn('importtype{Resource}from"qaplet:fs";', types)
        self.assertIn('declaremodule"qaplet:archive"{', types)
        limits, result = re.findall(r'exportinterfaceArchive(?:Limits|Report)\{([^}]*)\}', types)
        options = types.split('exportinterfaceArchiveOptionsextendsArchiveLimits{')[1].split('}exportinterface')[0]
        self.assertTrue(options.startswith('sha256?:string;policy?:"portable"|"target";destination?:string;'))
        common = options.split('destination?:string;', 1)[1]
        self.assertIn('maxNodes?:number;', common)
        self.assertNotIn('maxNodes', limits)
        self.assertIn('exporttypeArchiveInspectOptions=ArchiveOptions&({policy?:"portable"}|'
                      '{policy:"target";destination:string;sha256:string});', types)
        self.assertEqual(re.findall(r'exportfunction([^;]+);', types), [
            'configureLimits(options:ArchiveLimits):Readonly<Required<ArchiveLimits>>',
            'inspectSync(input:string|Resource,options?:ArchiveInspectOptions):ArchiveReport',
            'extractSync(input:string|Resource,directory:string,options:ArchiveOptions&{sha256:string}):ArchiveReport',
        ])
        self.assertIn('constarchive:{configureLimits:typeofconfigureLimits;inspectSync:typeofinspectSync;'
                      'extractSync:typeofextractSync;};exportdefaultarchive;', types)
        limits = '{' + limits.rstrip(';') + '}'
        args = 'archive:string|Resource,'
        opts = limits + '&{' + common.rstrip(';') + '}&'
        report = '=>{' + result.rstrip(';') + '}'
        self.assertEqual({name: compact(value.replace(reader, 'Resource')) for name, value in declarations.items()}, {
            'configureLimits': f'(limits:{limits})=>Readonly<Required<{limits}>>',
            'inspectSync': '(' + args + 'options?:' + opts + '({policy?:"portable";destination?:string;sha256?:string}|'
                           '{policy:"target";destination:string;sha256:string}))' + report,
            'extractSync': '(' + args + 'directory:string,options:' + opts +
                           '{policy?:"portable"|"target";destination?:string;sha256:string})' + report,
            'default': '{inspectSync:typeofinspectSync;extractSync:typeofextractSync;configureLimits:typeofconfigureLimits}',
        })

    def test_create_require_types_keep_commonjs_globals_in_the_commonjs_entry(self):
        types = ROOT / 'types'

        def declarations(entry):
            text = (types / entry).read_text(encoding='utf-8')
            references = re.findall(r'^/// <reference path="([^"]+)" />', text, re.MULTILINE)
            return text + '\n' + '\n'.join(declarations(path) for path in references)

        names = {'require', 'module', 'exports', '__filename', '__dirname'}
        esm, cjs = declarations('node-module.d.ts'), declarations('cjs.d.ts')
        for entry in (esm, cjs):
            self.assertIn('interface QapletCommonJSRequire {', entry)
        def declared(text):
            return set(re.findall(r'\bdeclare var (\w+):', text))

        self.assertTrue(names.isdisjoint(declared(esm)))
        self.assertTrue(names.issubset(declared(cjs)))

    def copied_source(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        matrix = json.loads((ROOT / 'compat/matrix.json').read_text(encoding='utf-8'))
        files = ['VERSION', 'scripts/version.py', 'scripts/capabilities.py', 'scripts/node_abort_types.py', 'compat/matrix.json', 'compat/matrix.schema.json',
                 'toolchains/node-oracle.lock.json', 'third_party/quickjs/source.lock.json',
                 'scripts/node_buffer_types.py', 'scripts/node_buffer_source.py', 'scripts/node_path_url_types.py', 'scripts/node_files_types.py',
                 'scripts/node_timers_types.py', 'scripts/node_stream_types.py', 'scripts/node_readline_types.py', 'scripts/node_util_types.py',
                 'src/node_buffer.js', 'src/node_buffer_js.h',
                 *(case['source'] for case in matrix['cases'])]
        for name in set(files):
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        return root, matrix

    def generate_with_evidence(self, root, matrix, proof):
        (root / 'compat/matrix.json').write_text(json.dumps(matrix), encoding='utf-8')
        (root / 'proof.json').write_text(json.dumps(proof), encoding='utf-8')
        return subprocess.run([sys.executable, '-B', str(root / 'scripts/capabilities.py')],
                              capture_output=True, text=True, timeout=20)

    def test_controlled_helper_exit_cannot_verify_ordinary_capability(self):
        root, matrix = self.copied_source()
        entry = matrix['entries'][1]
        entry.update(status='verified', execution='pass', platforms=['linux-x64'], evidence=['proof.json'])
        for marker in ('controlled_helper_exit_fixture', 'controlled_system_boundary'):
            with self.subTest(marker=marker):
                proof = {'status': 'pass', 'scope': 'run', 'target': 'linux-x64',
                         'cases': [{'case_id': '04-discovery', 'status': 'pass', marker: True}]}
                result = self.generate_with_evidence(root, matrix, proof)
                self.assertNotEqual(result.returncode, 0, 'Controlled case admitted as verified support: ' + marker)
                self.assertIn('does not cover its platform/cases', result.stderr)

    def test_report_and_case_probe_scopes_cannot_verify_support(self):
        root, matrix = self.copied_source()
        matrix['entries'][1].update(status='verified', execution='pass', platforms=['linux-x64'], evidence=['proof.json'])
        # These labels occur in the Oracle runner, OS probes and CLI fault reports.
        for scope in ('controlled-runner-probe', 'Controlled product-source CLI/OS pthread retirement fault',
                      'independent OS/libc probes'):
            for level in ('report', 'case'):
                with self.subTest(scope=scope, level=level):
                    case = {'case_id': '04-discovery', 'status': 'match'}
                    proof = {'status': 'pass', 'scope': 'public-cli-differential',
                             'target': 'linux-x64', 'cases': [case]}
                    (proof if level == 'report' else case)['scope'] = scope
                    result = self.generate_with_evidence(root, matrix, proof)
                    self.assertNotEqual(result.returncode, 0, 'Probe scope admitted as verified support')
                    self.assertIn('non-probe' if level == 'report' else 'does not cover', result.stderr)

    def test_all_emitted_controlled_markers_apply_at_report_and_case_scope(self):
        root, matrix = self.copied_source()
        matrix['entries'][1].update(status='verified', execution='pass', platforms=['linux-x64'], evidence=['proof.json'])
        # Boolean, text and recipe-object markers emitted by current producers.
        markers = {
            'controlled_allocator_fixture': True, 'controlled_helper_exit_fixture': True,
            'controlled_system_boundary': True, 'controlled_system_fixture': True,
            'controlled_probe': True, 'controlled_native_observer': True,
            'controlled_application_refusal': 'Each read adapter refuses once before delegation',
            'controlled_child_stdio': 'Child closes its pinned-libc startup trace OS duplicate',
            'controlled_cli_output': {'wrapped_symbols': ['write']},
            'controlled_cli_relay': {'wrapped_symbols': ['pthread_create']},
            'work_controlled_system_fixture': {'wrapped_symbols': ['pthread_create']},
            'js_process_controlled_system_fixture': {'wrapped_symbols': ['pthread_create']},
            'io_controlled_system_fixture': {'wrapped_symbols': ['write']},
            'process_controlled_system_fixture': {'wrapped_symbols': ['waitid']},
            'stdio_controlled_system_fixture': {'wrapped_symbols': ['read']},
            'aggregate_controlled_system_fixture': {'wrapped_symbols': ['malloc']},
            'probe': 'm2-waker',
        }
        for marker, value in markers.items():
            for level in ('report', 'case'):
                with self.subTest(marker=marker, level=level):
                    case = {'id': '04-discovery', 'status': 'pass'}
                    proof = {'status': 'pass', 'scope': 'run', 'target': 'linux-x64', 'cases': [case]}
                    (proof if level == 'report' else case)[marker] = value
                    result = self.generate_with_evidence(root, matrix, proof)
                    self.assertNotEqual(result.returncode, 0, 'Controlled marker admitted as verified support')
                    self.assertIn('non-probe' if level == 'report' else 'does not cover', result.stderr)

    def test_ordinary_mixed_report_evidence_remains_usable_without_promoting_rejection(self):
        root, matrix = self.copied_source()
        matrix['entries'][1].update(status='verified', execution='pass', platforms=['linux-x64'], evidence=['proof.json'])
        rejected = matrix['entries'][3]
        rejected.update(execution='pass', platforms=['linux-x64'], evidence=['proof.json'])
        proof = {'status': 'pass', 'scope': 'public-cli-differential', 'target': 'linux-x64',
                 'controlled_probe': False,
                 'capability_consumers': [{'controlled_helper_exit_fixture': True}],
                 'cases': [
                     {'case_id': '04-discovery', 'status': 'pass', 'controlled_helper_exit_fixture': True},
                     {'case_id': '04-discovery', 'status': 'match', 'controlled_allocator_fixture': False,
                      'controlled_helper_exit_fixture': False, 'controlled_system_boundary': False,
                      'controlled_system_fixture': False},
                     {'case_id': '04-missing', 'status': 'pass'},
                 ]}
        result = self.generate_with_evidence(root, matrix, proof)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = subprocess.run([sys.executable, '-B', str(root / 'scripts/capabilities.py'), '--check'],
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        # Admission never upgrades an explicitly unsupported, absent export.
        declaration = (root / 'types/node-module.d.ts').read_text(encoding='utf-8')
        self.assertNotIn('default', declaration.split('declare module', 1)[1])

    def test_absent_export_rejection_cannot_be_relabelled_verified_support(self):
        root, matrix = self.copied_source()
        entry = matrix['entries'][3]
        entry.update(status='verified', execution='pass', platforms=['linux-x64'], evidence=['proof.json'])
        proof = {'status': 'pass', 'scope': 'public-cli-differential', 'target': 'linux-x64',
                 'cases': [{'case_id': '04-missing', 'status': 'pass'}]}
        result = self.generate_with_evidence(root, matrix, proof)
        self.assertNotEqual(result.returncode, 0, 'Missing export rejection admitted as verified support')
        self.assertIn('Absent capability cannot be verified support', result.stderr)

    def test_codec_method_option_and_label_contract_cannot_drift(self):
        for selector in ('TextEncoder.prototype.encode', 'TextEncoder.prototype.encodeInto',
                         'TextDecoder.prototype.decode', 'TextDecoder.constructor.fatal',
                         'TextDecoder.constructor.ignoreBOM', 'TextDecoder.prototype.decode.stream',
                         'TextDecoder.labels.utf-8', 'TextDecoder.labels.utf-16le',
                         'TextEncoder.prototype.encoding', 'TextDecoder.prototype.encoding',
                         'TextDecoder.prototype.fatal', 'TextDecoder.prototype.ignoreBOM'):
            with self.subTest(selector=selector):
                root,matrix=self.copied_source()
                matrix['entries']=[e for e in matrix['entries'] if e['path']!=selector]
                (root/'compat/matrix.json').write_text(json.dumps(matrix),encoding='utf-8')
                result=subprocess.run([sys.executable,'-B',str(root/'scripts/capabilities.py')],capture_output=True,text=True,timeout=20)
                self.assertNotEqual(result.returncode,0)
                self.assertIn('codec method/option/label',result.stderr)
        root,matrix=self.copied_source()
        source=root/'src/node_buffer.js'
        source.write_text(source.read_text(encoding='utf-8').replace("'unicode20utf8',",''),encoding='utf-8')
        result=subprocess.run([sys.executable,'-B',str(root/'scripts/capabilities.py')],capture_output=True,text=True,timeout=20)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('runtime label/profile mismatch',result.stderr)

    def test_timer_handle_and_option_declarations_cannot_drift(self):
        for selector, edit in (
            ('Timeout.prototype.refresh', {'declaration': '() => void'}),
            ('Immediate.prototype.hasRef', {'declaration': '() => this'}),
            ('TimerOptions.signal', {'declaration': 'EventTarget'}),
            ('TimerOptions.ref', None),
        ):
            with self.subTest(selector=selector):
                root, matrix = self.copied_source()
                entry = next((e for e in matrix['entries'] if e['path'] == selector), None)
                self.assertIsNotNone(entry)
                if edit is None:
                    matrix['entries'].remove(entry)
                else:
                    entry.update(edit)
                result = self.generate_with_evidence(root, matrix, {})
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertRegex(result.stderr, 'Declaration has no actual implemented export|Provider/declaration export mismatch')

    def test_exit_code_accessor_declarations_follow_matrix(self):
        root, matrix = self.copied_source()
        entry = next(e for e in matrix['entries'] if e['id'] == 'node-process-exitCode')
        read_type = 'number | undefined'
        write_type = 'number | string | undefined | null'
        self.assertEqual(entry['declaration'], read_type)
        self.assertEqual(entry.get('setter_declaration'), write_type)
        result = self.generate_with_evidence(root, matrix, {})
        self.assertEqual(result.returncode, 0, result.stderr)
        declarations = (root / 'types/node-process.d.ts').read_text(encoding='utf-8')
        self.assertEqual(declarations.count(f'get exitCode(): {read_type};'), 2)
        self.assertEqual(declarations.count(f'set exitCode(code: {write_type});'), 2)
        self.assertEqual(declarations.count(f'export const exitCode: {read_type};'), 2)
        result = subprocess.run([sys.executable, '-B', str(root / 'scripts/capabilities.py'), '--check'],
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)

        for field, wrong in (('setter_declaration', None), ('setter_declaration', 'number'),
                             ('declaration', 'number')):
            with self.subTest(field=field, wrong=wrong):
                good = entry.pop(field)
                if wrong is not None:
                    entry[field] = wrong
                result = self.generate_with_evidence(root, matrix, {})
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertRegex(result.stderr, 'Exit code setter declaration drift|Declaration has no actual implemented export')
                entry[field] = good

    def test_performance_declarations_cannot_drift_from_matrix(self):
        root, matrix = self.copied_source()
        generator = root / 'scripts/capabilities.py'
        # An independently authored signature previously survived regeneration
        # and the public check when it disagreed with the matrix.
        generator.write_text(generator.read_text(encoding='utf-8').replace(
            'now(): number;', 'now(): string;'), encoding='utf-8')
        for args in ((), ('--check',)):
            result = subprocess.run([sys.executable, '-B', str(generator), *args],
                                    capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
        expected = next(e['declaration'] for e in matrix['entries']
                        if e['id'] == '18-node-perf_hooks-performance.now')
        declaration = (root / 'types/node-performance.d.ts').read_text(encoding='utf-8')
        parameters, returns = expected.split(' => ', 1)
        self.assertIn(f'now{parameters}: {returns};', declaration)

    def test_perf_hooks_bare_declaration_follows_builtin_identity(self):
        root, matrix = self.copied_source()
        builtin = next(item for item in matrix['builtins'] if item['id'] == 'node:perf_hooks')
        for bare in (True, False):
            with self.subTest(bare=bare):
                builtin['bare'] = bare
                (root / 'compat/matrix.json').write_text(json.dumps(matrix), encoding='utf-8')
                result = subprocess.run([sys.executable, '-B', str(root / 'scripts/capabilities.py')],
                                        capture_output=True, text=True, timeout=20)
                self.assertEqual(result.returncode, 0, result.stderr)
                declaration = (root / 'types/node-performance.d.ts').read_text(encoding='utf-8')
                self.assertIn('declare module "node:perf_hooks"', declaration)
                self.assertEqual('declare module "perf_hooks"' in declaration, bare)
                generated = (root / 'src/capabilities_generated.h').read_text(encoding='utf-8')
                self.assertIn(f'{{"node:perf_hooks",{int(bare)},1}}', generated)

    def test_current_source_checks_and_invalid_claims_fail(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            matrix = json.loads((ROOT / 'compat/matrix.json').read_text(encoding='utf-8'))
            files = ['VERSION', 'scripts/version.py', 'scripts/capabilities.py', 'scripts/node_abort_types.py', 'compat/matrix.json', 'compat/matrix.schema.json',
                     'toolchains/node-oracle.lock.json', 'third_party/quickjs/source.lock.json',
                 'scripts/node_buffer_types.py', 'scripts/node_buffer_source.py', 'scripts/node_path_url_types.py', 'scripts/node_files_types.py',
                 'scripts/node_timers_types.py', 'scripts/node_stream_types.py', 'scripts/node_readline_types.py', 'scripts/node_util_types.py',
                 'src/node_buffer.js', 'src/node_buffer_js.h',
                     'src/capabilities_generated.h', 'src/version_generated.h', 'types/cjs.d.ts', 'types/cjs-types.d.ts',
                     *(p.relative_to(ROOT).as_posix() for p in (ROOT / 'types').glob('node-*.d.ts')),
                     *(case['source'] for case in matrix['cases'])]
            for name in set(files):
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, target)

            def check(expected):
                result = subprocess.run([sys.executable, '-B', str(root / 'scripts/capabilities.py'), '--check'],
                                        capture_output=True, timeout=20)
                self.assertEqual(result.returncode == 0, expected, result.stderr.decode(errors='replace'))

            check(True)
            matrix['entries'][3]['callable'] = True
            (root / 'compat/matrix.json').write_text(json.dumps(matrix), encoding='utf-8')
            check(False)
            shutil.copyfile(ROOT / 'compat/matrix.json', root / 'compat/matrix.json')
            (root / 'types/node-module.d.ts').write_text('export function createRequire(): void;\n', encoding='utf-8')
            check(False)


if __name__ == '__main__':
    unittest.main()
