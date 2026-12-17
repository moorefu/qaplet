# SPDX-License-Identifier: MIT
"""Host QJB contracts. Use an independent ZIP consumer to check the writer."""
import binascii
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from functools import partial
from ci_tiers import required_suite

load_tests = partial(required_suite, module=__name__)
FIXTURE = ROOT / 'tests/contracts/fixtures/qjb'
CLI = ROOT / 'scripts/qjb.py'
APP = '.qaplet/app.json'
BUILD = '.qaplet/build-info.json'
RESOURCES = '.qaplet/resources.json'

import qjb
import qjb_zip


class QjbContract(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.source = self.root / 'source'
        self.output = self.root / 'sample.qjb'
        shutil.copytree(FIXTURE, self.source)

    def cli(self, *args, success=True):
        run = subprocess.run([sys.executable, '-B', CLI, *args], capture_output=True, timeout=15)
        self.assertEqual(run.returncode, 0 if success else 1, run.stderr)
        if not success:
            self.assertIn(b'ERR_QJB_', run.stderr)
            self.assertNotIn(b'Traceback', run.stderr)
            self.assertEqual(run.stdout, b'')
            return run.stderr
        return run.stdout

    def test_locked_directory_matches_prepared_tree(self):
        import npm_inputs

        cache = self.root / 'originals'
        cache.mkdir()
        package = {'LICENSE': b'MIT', 'index.js': b'export const sentinel = 1;'}
        with patch.object(npm_inputs, 'verify_package', return_value=(package, {})):
            qjb.pack_entry(self.source, self.output, ['commander'], cache, relative='greet.mjs')
        result = qjb.verify(self.output)
        self.assertEqual(result['manifest']['entry'], 'app/greet.mjs')
        self.assertFalse((self.source / 'node_modules').exists())
        dep = self.source / 'node_modules/commander'
        dep.mkdir(parents=True)
        for name, data in package.items():
            (dep / name).write_bytes(data)
        expected = self.root / 'manual.qjb'
        qjb.pack(self.source, expected, 'greet.mjs')
        self.assertEqual(expected.read_bytes(), self.output.read_bytes())

    def test_locked_directory_rejects_overlap_shadowing_and_combined_budget(self):
        import npm_inputs

        cache = self.root / 'originals'
        cache.mkdir()
        self.output.write_bytes(b'previous')
        args = (self.source, self.output, ['commander'])
        package = {'index.js': b'export default 1;'}
        with patch.object(npm_inputs, 'verify_package', return_value=(package, {})):
            for bad in (self.source, self.source / 'assets', self.root):
                with self.assertRaisesRegex(qjb.QjbError, 'ERR_QJB_PATH'):
                    qjb.pack_entry(*args, bad)
            with self.assertRaisesRegex(qjb.QjbError, 'ERR_QJB_MANIFEST'):
                qjb.pack_entry(*args, cache, relative='node_modules/commander/index.js')
            with patch.object(qjb, 'MAX_MEMBERS', 7), self.assertRaisesRegex(qjb.QjbError, 'ERR_QJB_LIMIT'):
                qjb.pack_entry(*args, cache)
            for folder in ('node_modules', 'assets/Node_Modules'):
                shadow = self.source / folder
                shadow.mkdir()
                with self.assertRaisesRegex(qjb.QjbError, 'ERR_QJB_PATH'):
                    qjb.pack_entry(*args, cache)
                shadow.rmdir()
        self.assertEqual(self.output.read_bytes(), b'previous')
        self.assertFalse(list(self.root.glob('.qjb-*')))

    def test_locked_directory_cache_alias_and_combined_limits(self):
        import npm_inputs

        cache = self.root / 'originals'
        audit = cache / 'audit' / 'nested'
        audit.mkdir(parents=True)
        self.output.write_bytes(b'previous')
        package = {'LICENSE': b'MIT'}
        original = Path.stat
        with patch.object(npm_inputs, 'verify_package', return_value=(package, {})):
            cached = audit / 'record'
            cached.write_bytes(b'cached data')
            for alias, owner in ((self.source, audit), (self.source / 'assets', audit),
                                 (self.source / 'main.mjs', cached), (self.output, cached)):
                def mounted(path, *args, **kwargs):
                    return original(owner if path == alias else path, *args, **kwargs)

                # Python 3.14 lstat uses os.lstat directly, earlier versions call Path.stat.
                with patch.object(Path, 'stat', mounted), patch.object(Path, 'lstat', mounted), \
                        self.assertRaisesRegex(qjb.QjbError, 'ERR_QJB_PATH'):
                    qjb.pack_entry(self.source, self.output, ['commander'], cache)
            with self.assertRaisesRegex(qjb.QjbError, 'ERR_QJB_PATH'):
                qjb.pack_entry(audit, self.output, ['commander'], cache)
            clean = self.root / 'clean'
            clean.mkdir()
            with patch.object(qjb, 'MAX_SOURCE_DIRECTORIES', 2), self.assertRaisesRegex(qjb.QjbError, 'too many source'):
                qjb.pack_entry(self.source, self.output, ['commander'], clean)
            prepared = self.root / 'manual'
            shutil.copytree(self.source, prepared)
            dep = prepared / 'node_modules/commander'
            dep.mkdir(parents=True)
            (dep / 'LICENSE').write_bytes(package['LICENSE'])
            expected = self.root / 'manual.qjb'
            qjb.pack(prepared, expected)
            with zipfile.ZipFile(expected) as archive:
                size = sum(m.file_size for m in archive.infolist())
            exact = self.root / 'exact.qjb'
            with patch.object(qjb_zip, 'MAX_TOTAL', size):
                qjb.pack_entry(self.source, exact, ['commander'], cache)
            self.assertEqual(exact.read_bytes(), expected.read_bytes())
            with patch.object(qjb_zip, 'MAX_TOTAL', size - 1), self.assertRaisesRegex(qjb.QjbError, 'ERR_QJB_LIMIT'):
                qjb.pack_entry(self.source, self.output, ['commander'], cache)
        self.assertEqual(self.output.read_bytes(), b'previous')
        self.assertFalse(list(self.root.glob('.qjb-*')))

    def test_locked_package_closure(self):
        import npm_inputs

        entry = self.source / 'main.mjs'
        selected = []

        def fake_verify_package(name, package, cache, limits):
            selected.append(name)
            self.assertEqual(cache, self.root / 'cache')
            return {'LICENSE': b'MIT', 'package.json': json.dumps(package['manifest']).encode()}, {}

        cache = self.root / 'cache'
        cache.mkdir()
        with patch.object(npm_inputs, 'verify_package', side_effect=fake_verify_package):
            qjb.pack_entry(entry, self.output, ['@clack/prompts'], cache)
        expected = {'@clack/prompts', '@clack/core', 'fast-string-width',
                    'fast-string-truncated-width', 'fast-wrap-ansi', 'sisteransi'}
        self.assertCountEqual(selected, expected)
        report = qjb.verify(self.output)
        self.assertEqual(report['manifest']['entry'], 'app/main.mjs')
        with zipfile.ZipFile(self.output) as archive:
            self.assertEqual(archive.read('app/main.mjs'), entry.read_bytes())
            self.assertEqual(set(archive.namelist()), {APP, BUILD, RESOURCES, 'app/main.mjs'} |
                             {f'app/node_modules/{name}/{file}' for name in expected
                              for file in ('LICENSE', 'package.json')})

    def test_locked_package_refusals_preserve_output(self):
        cache = self.root / 'cache'
        cache.mkdir()
        entry = self.source / 'main.mjs'
        self.output.write_bytes(b'previous')
        args = ['pack', entry, '--npm-cache', cache]
        for extra in ([], ['--npm', 'unknown'], ['--npm', 'commander'],
                      ['--npm', 'commander', '--entry', 'other.mjs']):
            with self.subTest(extra=extra):
                self.cli(*args, *extra, '-o', self.output, success=False)
                self.assertEqual(self.output.read_bytes(), b'previous')
        for path in (entry, cache / 'commander-15.0.0.tgz'):
            with self.subTest(path=path):
                err = self.cli(*args, '--npm', 'commander', '-o', path, success=False)
                self.assertIn(b'ERR_QJB_PATH', err)
        self.assertFalse((cache / 'commander-15.0.0.tgz').exists())
        self.assertEqual(entry.read_bytes(), (FIXTURE / 'main.mjs').read_bytes())

        large = self.source / 'large.mjs'
        with large.open('wb') as stream:
            stream.truncate(qjb_zip.MAX_FILE + 1)
        err = self.cli('pack', large, '--npm', 'commander', '--npm-cache', cache,
                       '-o', self.output, success=False)
        self.assertIn(b'ERR_QJB_LIMIT', err)
        self.assertEqual(self.output.read_bytes(), b'previous')

    def test_locked_package_cleanup_before_publish(self):
        import npm_inputs

        cache = self.root / 'cache'
        cache.mkdir()
        self.output.write_bytes(b'previous')
        create = tempfile.TemporaryDirectory

        @contextmanager
        def fail_cleanup(**kwargs):
            with create(**kwargs) as path:
                yield path
            raise OSError('stage cleanup failed')

        with patch.object(tempfile, 'TemporaryDirectory', fail_cleanup), \
                patch.object(npm_inputs, 'verify_package', return_value=({'LICENSE': b'MIT'}, {})), \
                self.assertRaisesRegex(OSError, 'stage cleanup failed'):
            qjb.pack_entry(self.source / 'main.mjs', self.output, ['commander'], cache)
        self.assertEqual(self.output.read_bytes(), b'previous')
        self.assertEqual(list(self.root.glob('.qjb-*')), [])

    def test_locked_package_bad_metadata(self):
        cache = self.root / 'cache'
        cache.mkdir()
        self.output.write_bytes(b'previous')
        for data in (b'{', b'[]', b'\xff', b'[' * 1500):
            with self.subTest(data=data[:3]):
                (cache / 'commander-15.0.0.json').write_bytes(data)
                err = self.cli('pack', self.source / 'main.mjs', '--npm', 'commander',
                               '--npm-cache', cache, '-o', self.output, success=False)
                self.assertIn(b'ERR_QJB_INTEGRITY', err)
                self.assertEqual(self.output.read_bytes(), b'previous')

    def test_cli_pack_inspect_verify(self):
        self.cli('pack', self.source, '-o', self.output)
        result = json.loads(self.cli('inspect', self.output, '--json'))
        self.cli('verify', self.output)
        self.assertEqual(result['signature'], 'unsigned')
        self.assertEqual(hashlib.sha256(self.output.read_bytes()).hexdigest(),
                         '1bf2681c0ab2ca096a2d87880a5e6bfb805951a7fe4c2725b698a264f0f75d31')
        with zipfile.ZipFile(self.output) as archive, self.output.open('rb') as raw:
            self.assertIsNone(archive.testzip())
            paths = [APP, BUILD, RESOURCES, 'app/assets/labels.json', 'app/greet.mjs',
                     'app/main.mjs', 'app/package.json']
            self.assertEqual(archive.namelist(), paths)
            app = json.loads(archive.read(APP))
            self.assertEqual(app, result['manifest'])
            self.assertEqual(app, {
                'schema': 'qaplet.app.v1', 'name': 'app', 'version': '0.0.0',
                'entry': 'app/main.mjs', 'moduleType': 'module', 'engine': 'quickjs',
                'nodeCompatibility': 'node24-subset', 'assets': {'root': 'app/assets'},
                'requirements': {'capabilities': [], 'platforms': []},
                'integrity': {'manifestVersion': 1, 'digestAlgorithm': 'sha256'},
            })
            self.assertEqual(json.loads(archive.read(BUILD)), result['buildInfo'])
            self.assertEqual(result['buildInfo']['schema'], 'qaplet.build-info.v1')
            resources = json.loads(archive.read(RESOURCES))
            self.assertEqual(resources, result['resources'])
            self.assertEqual(resources['schema'], 'qaplet.resources.v1')
            self.assertEqual([r['path'] for r in resources['members']], [p for p in paths if p != RESOURCES])
            self.assertEqual([m['path'] for m in result['members']], paths)
            for m in result['members']:
                path = m['path']
                info = archive.getinfo(path)
                self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
                self.assertEqual(info.flag_bits, 0x800)
                self.assertEqual(info.date_time, (1980, 1, 1, 0, 0, 0))
                self.assertEqual(info.external_attr >> 16, 0o100644)
                self.assertEqual((m['size'], m['crc32']), (info.file_size, info.CRC))
                raw.seek(m['dataOffset'])
                data = raw.read(m['size'])
                self.assertEqual(data, archive.read(path))
                if path.startswith('app/'):
                    self.assertEqual(data, (FIXTURE / path[4:]).read_bytes())
                if path != RESOURCES:
                    row = next(r for r in resources['members'] if r['path'] == path)
                    self.assertEqual((row['size'], row['sha256'], row['compression']),
                                     (len(data), hashlib.sha256(data).hexdigest(), 'STORE'))
                    self.assertTrue(row['purpose'])

    def test_deterministic_cjs_and_nested_package(self):
        sources = {'cli.cjs': b"require('dep')", 'node_modules/dep/index.js': b'exports.ok = true',
                   'node_modules/dep/package.json': b'{"main":"index.js"}',
                   'node_modules/dep/LICENSE': b'MIT\n', 'assets/空.bin': b''}
        original = os.scandir
        orders = []

        @contextmanager
        def ordered_scan(folder):
            with original(folder) as entries:
                children = sorted(entries, key=lambda child: child.name, reverse=reverse)
                if folder == resolved_base:
                    orders.append([child.name for child in children])
                yield iter(children)

        for name, reverse, stamp in [('a', False, 1), ('b', True, 1700000000)]:
            base = self.root / name
            items = reversed(sources.items()) if reverse else sources.items()
            for path, data in items:
                file = base / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(data)
                os.utime(file, (stamp, stamp))
            resolved_base = base.resolve(strict=True)
            with self.subTest(reverse=reverse), patch.object(os, 'scandir', ordered_scan):
                qjb.pack(base, self.root / (name + '.qjb'), entry='cli.cjs')
        self.assertEqual(len(orders), 2)
        self.assertEqual(orders[0], list(reversed(orders[1])))
        self.assertEqual((self.root / 'a.qjb').read_bytes(), (self.root / 'b.qjb').read_bytes())
        report = qjb.verify(self.root / 'a.qjb')
        self.assertEqual(report['manifest']['moduleType'], 'commonjs')
        self.assertEqual(report['manifest']['entry'], 'app/cli.cjs')
        with zipfile.ZipFile(self.root / 'a.qjb') as archive:
            for path, data in sources.items():
                self.assertEqual(archive.read('app/' + path), data)

    def test_output_directory_identities(self):
        alias = self.root.resolve(strict=True) / 'another-path'
        nested = alias / 'nested'
        nested.mkdir(parents=True)
        original = Path.stat

        # Model a bind mount: resolve() leaves the path distinct but stat()
        # identifies a source directory, potentially above the output parent.
        def stat(path, *args, **kwargs):
            return original(target if path == alias else path, *args, **kwargs)

        for target in (self.source, self.source / 'assets'):
            for parent in (alias, nested):
                with self.subTest(target=target, parent=parent):
                    output = parent / 'old.qjb'
                    output.write_bytes(b'previous')
                    with patch.object(Path, 'stat', stat), self.assertRaisesRegex(qjb.QjbError, 'ERR_QJB_PATH'):
                        qjb.pack(self.source, output)
                    self.assertEqual(output.read_bytes(), b'previous')
                    self.assertEqual(list(parent.glob('.qjb-*')), [])

        if os.name == 'nt':
            # Construct the argument as a string. Joining the leaf here would
            # already reinterpret its drive before the packer sees it.
            parent = self.root.resolve()
            other_drive = 'D:' if parent.drive.upper() != 'D:' else 'C:'
            leaves = [other_drive + 'report.qjb', 'report.qjb:extra', 'report.qjb::$DATA',
                      r'folder:extra\report.qjb']
            if len(parent.drive) == 2:
                leaves.append(parent.drive + 'report.qjb')
            for leaf in leaves:
                requested = str(parent) + '\\' + leaf
                with self.subTest(output=leaf), patch.object(os, 'replace', side_effect=AssertionError(
                        'attempted to publish an ambiguous Windows path')):
                    with self.assertRaisesRegex(qjb.QjbError, 'ERR_QJB_PATH'):
                        qjb.pack(self.source, requested)
            if len(parent.drive) == 2:
                with self.subTest(output='drive-relative'), patch.object(tempfile, 'NamedTemporaryFile',
                        side_effect=AssertionError('attempted drive-relative output')):
                    with self.assertRaisesRegex(qjb.QjbError, 'ERR_QJB_PATH'):
                        qjb.pack(self.source, parent.drive + 'relative.qjb')
        else:
            loop = self.root / 'loop'
            loop.symlink_to(loop.name, target_is_directory=True)
            for args in [('pack', self.source, '-o', loop / 'out.qjb'),
                         ('pack', loop / 'source', '-o', self.output),
                         ('inspect', loop / 'in.qjb'), ('verify', loop / 'in.qjb')]:
                with self.subTest(cycle=args):
                    error = self.cli(*args, success=False)
                    self.assertIn(b'ERR_QJB_PATH', error)

    def test_scan_directory_budget_is_independent_of_member_count(self):
        for index in range(7):
            (self.source / f'empty-{index}').mkdir()
        # Eight subdirectories, four files and three generated members.
        with patch.object(qjb, 'MAX_MEMBERS', 7):
            qjb.pack(self.source, self.output)
        self.assertEqual(len(qjb.verify(self.output)['members']), 7)
        with patch.object(qjb, 'MAX_SOURCE_DIRECTORIES', 7), self.assertRaisesRegex(qjb.QjbError, 'ERR_QJB_LIMIT'):
            qjb.pack(self.source, self.output)

    def write_config(self, data):
        config = self.source / APP
        config.parent.mkdir()
        config.write_bytes(data)
        return config

    def test_total_includes_only_stored_manifest_bytes(self):
        qjb.pack(self.source, self.output)
        before = self.output.read_bytes()
        with zipfile.ZipFile(self.output) as archive:
            total = sum(info.file_size for info in archive.infolist())
            self.write_config(archive.read(APP).ljust(65536))
        with patch.object(qjb_zip, 'MAX_TOTAL', total):
            qjb.pack(self.source, self.output)
            qjb.verify(self.output)
        self.assertEqual(self.output.read_bytes(), before)
        with patch.object(qjb_zip, 'MAX_TOTAL', total - 1), self.assertRaisesRegex(qjb.QjbError, 'ERR_QJB_LIMIT'):
            qjb.pack(self.source, self.output)
        self.assertEqual(self.output.read_bytes(), before)

    def test_entry_never_accepts_archive_prefix(self):
        (self.source / 'app').mkdir()
        (self.source / 'app/main.mjs').write_bytes(b'')
        self.cli('pack', self.source, '--entry', 'app/main.mjs', '-o', self.output, success=False)
        self.assertFalse(self.output.exists())
        # The file itself remains addressable through the explicit package manifest.
        qjb.pack(self.source, self.output)
        app = qjb.verify(self.output)['manifest']
        self.write_config(encoded({**app, 'entry': 'app/app/main.mjs'}))
        qjb.pack(self.source, self.output)
        self.assertEqual(qjb.verify(self.output)['manifest']['entry'], 'app/app/main.mjs')

    def test_sigterm_cleans_up_before_publication(self):
        # Signal at the edges of acquisition and publication, without sleeps.
        driver = """
import os, signal, sys, tempfile
phase, mode, signame, scripts = sys.argv[1:5]
sys.argv = sys.argv[5:]
sys.path.insert(0, scripts)
import qjb

sig = getattr(signal, signame)
received = []

class CallerHandler:
    def __eq__(self, other):
        return other is signal.SIG_DFL

    def __call__(self, number, frame):
        received.append(number)

handlers = {signal.SIGTERM: signal.SIG_DFL, signal.SIGINT: signal.default_int_handler}
if mode == 'custom':
    handlers[sig] = CallerHandler()
elif mode == 'ignored':
    handlers[sig] = signal.SIG_IGN
for number, handler in handlers.items():
    signal.signal(number, handler)

def send(number):
    if os.name == 'posix':
        os.kill(os.getpid(), number)
    else:
        signal.raise_signal(number)  # Windows CRT signal delivery.

owner, name = {'create': (tempfile, 'NamedTemporaryFile'),
               'stage': (tempfile, 'TemporaryDirectory'),
               'directory': (qjb, 'write_directory')}.get(phase, (os, 'replace'))
original = getattr(owner, name)
def interrupt(*args, **kwargs):
    if phase == 'stage':
        kwargs['dir'] = os.path.dirname(sys.argv[-1])
    if phase in ('replace', 'failed'):
        send(sig)
        if phase == 'failed':
            raise OSError('publication failed')
    result = original(*args, **kwargs)
    if phase != 'replace':
        send(sig)
        if mode == 'mixed':
            send(signal.SIGTERM if sig == signal.SIGINT else signal.SIGINT)
    return result
setattr(owner, name, interrupt)
try:
    sys.exit(qjb.main())
finally:
    for number, handler in handlers.items():
        if signal.getsignal(number) is not handler:
            raise AssertionError('signal handler was not restored')
    if received != ([sig] if mode == 'custom' else []):
        raise AssertionError('unexpected caller signal delivery')
"""
        for sig in (signal.SIGINT, signal.SIGTERM):
            cases = [('stage', 'default', 128 + sig),
                     ('create', 'default', 128 + sig), ('directory', 'default', 128 + sig),
                     ('replace', 'default', 0), ('published', 'default', 0), ('failed', 'default', 1),
                     ('directory', 'custom', 0), ('directory', 'ignored', 0), ('directory', 'mixed', 128 + sig)]
            for phase, mode, expected in cases:
                with self.subTest(signal=sig.name, phase=phase, mode=mode):
                    output = self.root / f'{sig.name}-{phase}-{mode}' / 'sample.qjb'
                    output.parent.mkdir()
                    output.write_bytes(b'previous')
                    inputs = [self.source]
                    if phase == 'stage':
                        inputs = [self.source / 'main.mjs', '--npm', 'commander', '--npm-cache', self.source]
                    run = subprocess.run([sys.executable, '-B', '-c', driver, phase, mode, sig.name, CLI.parent,
                                          CLI, 'pack', *inputs, '-o', output], capture_output=True, timeout=15)
                    self.assertEqual(list(output.parent.iterdir()), [output])
                    self.assertEqual(run.returncode, expected, run.stderr)
                    if expected == 0:
                        self.assertEqual(qjb.verify(output)['manifest']['entry'], 'app/main.mjs')
                    else:
                        self.assertEqual(output.read_bytes(), b'previous')
                        if expected == 1:
                            self.assertIn(b'ERR_QJB_IO', run.stderr)
                    self.assertNotIn(b'Traceback', run.stderr)

    def test_reject_bad_file_both_cli_modes(self):
        self.output.write_bytes(b'not a QJB')
        self.cli('inspect', self.output, '--json', success=False)
        self.cli('verify', self.output, success=False)
        self.cli('pack', self.source, '--entry', '../main.mjs', '-o', self.output, success=False)
        self.assertEqual(self.output.read_bytes(), b'not a QJB')

    def test_portable_preflight_is_opt_in_and_checks_integrity_first(self):
        qjb.pack(self.source, self.output)
        self.assertIn(b'static', self.cli('verify', '--portable', self.output))
        for name, diagnostic in [('native.NoDe', b'native addon'), ('\u4f8b.txt', b'ASCII')]:
            with self.subTest(name=name):
                member = self.source / name
                member.write_bytes(b'payload')
                qjb.pack(self.source, self.output)
                self.cli('verify', self.output)
                err = self.cli('verify', self.output, '--portable', success=False)
                self.assertIn(diagnostic, err)
                self.assertIn(ascii('app/' + name).encode(), err)
                damaged = self.output.read_bytes().replace(b'payload', b'PAYLOAD', 1)
                self.output.write_bytes(damaged)
                err = self.cli('verify', self.output, '--portable', success=False)
                self.assertIn(b'ERR_QJB_INTEGRITY', err)
                member.unlink()

    def test_portable_preflight_reports_declared_requirements(self):
        qjb.pack(self.source, self.output)
        manifest = qjb.verify(self.output)['manifest']
        config = self.write_config(b'')
        for key, value in [('capabilities', 'node:fs'), ('platforms', 'linux-x64'),
                           ('name', 'custom'), ('version', '1.2.3')]:
            with self.subTest(key=key):
                delta = {key: value} if key in ('name', 'version') else {
                    'requirements': {**manifest['requirements'], key: [value]}}
                config.write_text(json.dumps({**manifest, **delta}), encoding='utf-8')
                qjb.pack(self.source, self.output)
                self.cli('verify', self.output)
                err = self.cli('verify', '--portable', self.output, success=False)
                self.assertIn(b'ERR_QJB_MANIFEST', err)
                self.assertIn(key.encode(), err)
                self.assertIn(value.encode(), err)

    def test_manifest_input_and_fail_closed(self):
        qjb.pack(self.source, self.output)
        app = qjb.verify(self.output)['manifest']
        app.update(name='example', version='1.2.3',
                   requirements={'capabilities': ['node:fs'], 'platforms': ['linux-x64']})
        config = self.write_config(json.dumps(app).encode('utf-8'))
        qjb.pack(self.source, self.output)
        self.assertEqual(qjb.verify(self.output)['manifest'], app)
        before = self.output.read_bytes()
        with self.assertRaises(qjb.QjbError):
            qjb.pack(self.source, self.output, entry='main.mjs')
        for delta in [{'schema': 'qaplet.app.v2'}, {'name': ''}, {'entry': 'app/absent.mjs'},
                      {'entry': 'app/assets/labels.json'}, {'entry': 'app/../main.mjs'},
                      {'moduleType': 'commonjs'}, {'engine': 'other'}, {'tlsVerify': False},
                      {'requirements': {'capabilities': 'all', 'platforms': []}},
                      {'integrity': {'manifestVersion': True, 'digestAlgorithm': 'sha256'}},
                      {'assets': {'root': 'app/..'}}, {'name': '\udfff'}]:
            with self.subTest(delta=delta), self.assertRaises(qjb.QjbError):
                config.write_text(json.dumps({**app, **delta}), encoding='utf-8')
                qjb.pack(self.source, self.output)
        for value in [b'{"name":"again",' + json.dumps(app).encode()[1:], b'[]', b'\xff', b'NaN',
                      b'[' * 2000 + b']' * 2000, b' ' * 65536 + b'{}']:
            with self.subTest(value=value[:32]), self.assertRaises(qjb.QjbError):
                config.write_bytes(value)
                qjb.pack(self.source, self.output)
        self.assertEqual(self.output.read_bytes(), before)

    def test_bounded_reads_and_no_extraction(self):
        payload = self.source / 'assets/binary'
        payload.write_bytes(bytes(range(256)) * 4097)
        original = Path.open
        reads = []

        class CheckedReader:
            def __init__(self, stream):
                self.stream = stream

            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.stream.close()

            def __getattr__(self, key):
                return getattr(self.stream, key)

            def read(self, size=-1):
                if not 0 <= size <= 65536:
                    raise AssertionError(f'unbounded read of {size}')
                reads.append(size)
                return self.stream.read(size)

        def watch(path, mode='r', *args, **kwargs):
            stream = original(path, mode, *args, **kwargs)
            return CheckedReader(stream) if mode == 'rb' else stream

        with patch.object(Path, 'open', watch):
            qjb.pack(self.source, self.output)
            self.assertGreater(sum(reads), payload.stat().st_size)
            reads.clear()
            qjb.verify(self.output)
            self.assertGreater(sum(reads), payload.stat().st_size)
        self.assertEqual(set(self.root.iterdir()), {self.source, self.output})

    def test_limits_and_failure_atomicity(self):
        with self.assertRaises(qjb.QjbError):
            qjb.pack(self.source, self.source / 'recursive.qjb')
        with self.assertRaises(qjb.QjbError):
            qjb.pack(self.source, self.output, entry='missing.mjs')
        self.output.write_bytes(b'previous')
        with patch.object(os, 'replace', side_effect=OSError('publication failed')):
            with self.assertRaises(OSError):
                qjb.pack(self.source, self.output)
        self.assertEqual(set(self.root.iterdir()), {self.source, self.output})
        for separator in filter(None, (os.sep, os.altsep)):
            for suffix in (separator, separator + '.', separator + '..'):
                # Keep the raw spelling through argv, including the last separator.
                with self.subTest(suffix=suffix, existing=True):
                    self.output.write_bytes(b'previous')
                    error = self.cli('pack', self.source, '-o', str(self.output) + suffix, success=False)
                    self.assertIn(b'ERR_QJB_PATH', error)
                    self.assertEqual(self.output.read_bytes(), b'previous')
                with self.subTest(suffix=suffix, existing=False), tempfile.TemporaryDirectory(dir=self.root) as tmp:
                    missing = Path(tmp) / 'missing.qjb'
                    with self.assertRaisesRegex(qjb.QjbError, 'ERR_QJB_PATH'):
                        qjb.pack(self.source, str(missing) + suffix)
                    self.assertFalse(missing.exists())
        self.assertEqual(set(self.root.iterdir()), {self.source, self.output})
        with (self.source / 'oversize').open('wb') as stream:
            stream.truncate(16 * 1024 * 1024 + 1)
        with self.assertRaisesRegex(qjb.QjbError, 'ERR_QJB_LIMIT'):
            qjb.pack(self.source, self.output)
        self.assertEqual(self.output.read_bytes(), b'previous')

    def test_ambiguous_assets_root_and_reserved_metadata(self):
        for index, name in enumerate(('assets', 'ASSETS/data.txt', '.qaplet/unexpected.json')):
            with self.subTest(name=name):
                folder = self.root / str(index)
                file = folder / name
                file.parent.mkdir(parents=True)
                file.write_bytes(b'x')
                (folder / 'main.mjs').write_bytes(b'')
                with self.assertRaises(qjb.QjbError):
                    qjb.pack(folder, self.output)

    def test_unicode_entry_on_ascii_console(self):
        (self.source / '文.mjs').write_bytes(b'')
        with patch.dict(os.environ, PYTHONIOENCODING='ascii'):
            self.cli('pack', self.source, '--entry', '文.mjs', '-o', self.output)
            self.cli('verify', self.output)
            info = json.loads(self.cli('inspect', self.output, '--json'))
            self.assertEqual(info['manifest']['entry'], 'app/文.mjs')

    def test_source_modified_between_passes(self):
        temporary = tempfile.NamedTemporaryFile

        def mutate(*args, **kwargs):
            file = self.source / 'main.mjs'
            file.write_bytes(b'x' * file.stat().st_size)
            return temporary(*args, **kwargs)

        with patch.object(tempfile, 'NamedTemporaryFile', mutate):
            with self.assertRaisesRegex(qjb.QjbError, 'ERR_QJB_INTEGRITY'):
                qjb.pack(self.source, self.output)
        self.assertEqual(list(self.root.iterdir()), [self.source])

    def test_source_links_rejected(self):
        outside = self.root / 'outside'
        outside.write_bytes(b'outside')
        os.link(outside, self.source / 'hardlink')
        with self.assertRaises(qjb.QjbError):
            qjb.pack(self.source, self.output)
        if os.name == 'posix':
            fifo = self.root / 'fifo'
            fifo.mkdir()
            (fifo / 'main.mjs').write_bytes(b'')
            os.mkfifo(fifo / 'pipe')
            with self.assertRaises(qjb.QjbError):
                qjb.pack(fifo, self.output)
            for link in [outside, self.source]:
                folder = self.root / ('link-to-' + link.name)
                folder.mkdir()
                (folder / 'main.mjs').write_bytes(b'')
                (folder / 'alias').symlink_to(link)
                with self.assertRaises(qjb.QjbError):
                    qjb.pack(folder, self.output)
        self.assertFalse(self.output.exists())


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()


def store_zip(rows):
    """Independent fixture encoder, including names that zipfile silently truncates."""
    local = bytearray()
    directory = bytearray()
    for name, data in rows:
        name = name.encode() if isinstance(name, str) else name
        header = struct.pack('<5H3I2H', 20, 0x800, 0, 0, 33, binascii.crc32(data),
                             len(data), len(data), len(name), 0)
        directory += b'PK\1\2\x14\3' + header + struct.pack('<3H2I', 0, 0, 0, 0o100644 << 16, len(local)) + name
        local += b'PK\3\4' + header + name + data
    return local + directory + struct.pack('<I4H2IH', 0x06054b50, 0, 0, len(rows), len(rows),
                                           len(directory), len(local), 0)


class QjbRejection(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.file = Path(work.name) / 'input.qjb'
        qjb.pack(FIXTURE, self.file)
        self.raw = self.file.read_bytes()
        with zipfile.ZipFile(self.file) as archive:
            self.files = {n: archive.read(n) for n in archive.namelist()}
        self.assertEqual(store_zip(self.files.items()), self.raw)

    def reject(self, data, error='ERR_QJB_'):
        self.file.write_bytes(data)
        with self.assertRaisesRegex(qjb.QjbError, error):
            qjb.verify(self.file)

    def test_end_and_headers(self):
        central = self.raw.index(b'PK\1\2')
        second = self.raw.index(b'PK\1\2', central + 1)
        end = len(self.raw) - 22
        for label, position, value in [
            ('disk', end+4, 1), ('start disk', end+6, 1), ('disk count', end+8, 0),
            ('count', end+10, 0), ('directory length', end+12, 0), ('directory offset', end+16, 0),
            ('comment', end+20, 1), ('end marker', end, 0), ('signature', central, 0),
            ('made by', central+5, 0), ('version', central+6, 45), ('encryption', central+8, 1),
            ('descriptor', central+8, 8), ('deflate', central+10, 8), ('size', central+20, 0),
            ('length', central+24, 0), ('name length', central+28, 0), ('extra', central+30, 1),
            ('member comment', central+32, 1), ('member disk', central+34, 1),
            ('symlink', central+41, 0xa1), ('gap', central+42, 1),
            ('local magic', 0, 0), ('local flags', 7, 0), ('local method', 8, 8),
            ('local crc', 14, self.raw[14] ^ 1), ('local size', 18, 0), ('local extra', 28, 1),
            ('local name', 30, 65), ('payload', 30+len(APP), 0),
        ]:
            with self.subTest(label=label):
                changed = bytearray(self.raw)
                changed[position] = value
                self.assertNotEqual(changed, self.raw)
                self.reject(changed)
        for offset, number in [(second + 42, 0), (second + 42, 1), (central + 42, 0xffffffff),
                               (end + 16, 0xffffffff), (central + 24, 0xffffffff)]:
            with self.subTest(offset=offset, number=number):
                changed = bytearray(self.raw)
                struct.pack_into('<I', changed, offset, number)
                self.reject(changed)
        for data in [self.raw + b'x', b'x' + self.raw, self.raw[:-1], self.raw[:20], b'']:
            self.reject(data)
        for count in [8193, 65535]:
            changed = bytearray(self.raw)
            struct.pack_into('<HH', changed, end+8, count, count)
            self.reject(changed, 'ERR_QJB_LIMIT')

    def test_unsafe_names_and_collisions(self):
        for name in ['../main', '/app/main', 'C:/app/main', 'app/./main', 'app/../x', 'app//x', 'app/',
                     'app/\\x', 'app/dir/C:x', 'app/NUL.txt', 'app/com1', 'app/a.', 'app/b /c',
                     'app/a\0b', 'app/a\u0085b', 'app/a?b', 'app/a#b', 'app/%2e%2e',
                     'app/e\u0301', b'app/\xff',
                     'app/' + 'a' * 513, 'app/' + 'a/' * 32 + 'x']:
            with self.subTest(name=name):
                self.reject(store_zip([*self.files.items(), (name, b'')]), 'ERR_QJB_(PATH|LIMIT)')
        for name in ['app/main.mjs', 'app/Main.mjs', 'app/assets', 'app/Assets/foo', 'app/main.mjs/sub']:
            with self.subTest(name=name):
                self.reject(store_zip(sorted([*self.files.items(), (name, b'')])), 'ERR_QJB_PATH')
        self.reject(store_zip(list(reversed(self.files.items()))))
        for name in [APP, RESOURCES, BUILD, 'app/main.mjs']:
            self.reject(store_zip([(p, v) for p, v in self.files.items() if p != name]))

    def test_aggregate_and_individual_limits_before_payload_reads(self):
        total = sum(map(len, self.files.values()))
        with patch.object(qjb_zip, 'MAX_TOTAL', total), patch.object(qjb_zip, 'MAX_MEMBERS', len(self.files)):
            qjb.verify(self.file)
        with patch.object(qjb_zip, 'MAX_TOTAL', total - 1):
            self.reject(self.raw, 'ERR_QJB_LIMIT')
        changed = bytearray(self.raw)
        central = changed.index(b'PK\1\2')
        struct.pack_into('<II', changed, central + 20, 65537, 65537)
        self.reject(changed, 'ERR_QJB_LIMIT')
        central = changed.index(b'PK\1\2', central + 1)
        changed = bytearray(self.raw)
        struct.pack_into('<II', changed, central + 20, 16777217, 16777217)
        self.reject(changed, 'ERR_QJB_LIMIT')

    def test_matching_but_incorrect_crc(self):
        changed = bytearray(self.raw)
        central = changed.index(b'PK\1\2')
        changed[14] ^= 1
        changed[central + 16] ^= 1
        self.reject(changed, 'ERR_QJB_INTEGRITY.*CRC')

    def reindexed(self, path, data):
        index = json.loads(self.files[RESOURCES])
        row = next(item for item in index['members'] if item['path'] == path)
        row.update(size=len(data), sha256=hashlib.sha256(data).hexdigest())
        files = {**self.files, path: data, RESOURCES: encoded(index)}
        return store_zip(files.items())

    def test_invalid_build_info_with_updated_index(self):
        build = encoded({**json.loads(self.files[BUILD]), 'compiler': 'unverified'})
        self.reject(self.reindexed(BUILD, build), 'ERR_QJB_INTEGRITY.*build-info')

    def test_valid_crc_does_not_replace_sha256(self):
        files = {**self.files, 'app/main.mjs': b'x' * len(self.files['app/main.mjs'])}
        self.reject(store_zip(files.items()), 'ERR_QJB_INTEGRITY')
        for field, value in [('sha256', '0' * 64), ('size', 0), ('compression', 'DEFLATE'),
                             ('purpose', 'other'), ('path', 'app/not-present')]:
            with self.subTest(field=field):
                index = json.loads(self.files[RESOURCES])
                index['members'][-1][field] = value
                self.reject(store_zip({**self.files, RESOURCES: encoded(index)}.items()), 'ERR_QJB_INTEGRITY')

    def test_invalid_manifest_with_consistent_index_and_crc(self):
        app = json.loads(self.files[APP])
        for value in [encoded({**app, 'entry': 'app/missing.mjs'}), encoded({**app, 'schema': 'old'}),
                      b'{"name":"new",' + self.files[APP][1:], b'null', b'\xff']:
            self.reject(self.reindexed(APP, value), 'ERR_QJB_MANIFEST')
