# SPDX-License-Identifier: MIT
"""Host contracts for the private APE resource injector."""
from contextlib import contextmanager
from functools import partial
import os
from pathlib import Path
import platform
import struct
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import build_ape
from ci_tiers import required_suite
import qjb
import qjb_embed
from qjb_embed_cases import RESOURCE, check_probe, prepare_probe

load_tests = partial(required_suite, module=__name__)


def host_fixture(path, second_machine=183):
    """Small non-executable container for header and ZIP mutation tests only."""
    data = bytearray(2048)
    shell = b"MZqFpD=''\n"
    for machine, offset, start in ((62, 1024, 1280), (second_machine, 1080, 1344)):
        header = struct.pack('<16sHHIQQQIHHHHHH', b'\x7fELF\x02\x01', 2, machine, 1,
                             start, offset, 0, 0, 64, 56, 1, 0, 0, 0)
        shell += b"printf '" + b''.join(b'\\%03o' % b for b in header) + b"'\n"
        struct.pack_into('<IIQQQQQQ', data, offset, 1, 5, start, start, 0, 64, 64, 65536)
    data[:len(shell)] = shell
    path.write_bytes(data)
    with zipfile.ZipFile(path, 'a') as z:
        z.writestr('.symtab.amd64', b'preserve me')


@unittest.skipUnless(sys.platform == 'linux' and platform.freedesktop_os_release().get('ID') == 'ubuntu',
                     'APE producer runs on Ubuntu')
class QjbEmbed(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.base = self.work / 'host.com'
        host_fixture(self.base)
        self.package = self.work / 'input.qjb'
        qjb.pack(ROOT / 'tests/contracts/fixtures/qjb', self.package)
        self.output = self.work / 'app.com'

    def test_store_preserves_slices_and_resources(self):
        before = self.base.read_bytes()
        qjb_embed.embed(self.base, self.package, self.output)
        self.assertEqual(self.base.read_bytes(), before)
        self.assertEqual(build_ape.headers(self.output, ()), build_ape.headers(self.base, ()))
        with zipfile.ZipFile(self.output) as z:
            self.assertEqual(z.namelist(), ['.symtab.amd64', RESOURCE])
            self.assertEqual(z.read('.symtab.amd64'), b'preserve me')
            info = z.getinfo(RESOURCE)
            self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
            self.assertEqual(info.date_time, (1980, 1, 1, 0, 0, 0))
            self.assertEqual(info.external_attr >> 16, 0o100444)
            self.assertEqual(z.read(info), self.package.read_bytes())
        first = self.output.read_bytes()
        qjb_embed.embed(self.base, self.package, self.output)
        self.assertEqual(self.output.read_bytes(), first)

    def test_ascii_host_utf8_flag_survives_directory_rewrite(self):
        with zipfile.ZipFile(self.base) as z:
            header = z.infolist()[0].header_offset
            directory = z.start_dir
        data = bytearray(self.base.read_bytes())
        struct.pack_into('<H', data, header + 6, 0x800)
        struct.pack_into('<H', data, directory + 8, 0x800)
        self.base.write_bytes(data)
        qjb_embed.embed(self.base, self.package, self.output)
        with zipfile.ZipFile(self.output) as z:
            records = data[directory:-22]
            self.assertEqual(self.output.read_bytes()[z.start_dir:z.start_dir + len(records)], records)
        # Inconsistent originals must still fail before replacing the old output.
        old = self.output.read_bytes()
        struct.pack_into('<H', data, directory + 8, 0)
        self.base.write_bytes(data)
        with self.assertRaises(qjb.QjbError):
            qjb_embed.embed(self.base, self.package, self.output)
        self.assertEqual(self.output.read_bytes(), old)

    def test_input_aliases_and_occupied_resource(self):
        for path in (self.base, self.package):
            before = path.read_bytes()
            alias = self.work / ('alias-' + path.name)
            os.link(path, alias)
            for target in (path, alias, str(path) + '/.'):
                with self.assertRaises(qjb.QjbError):
                    qjb_embed.embed(self.base, self.package, target)
            self.assertEqual(path.read_bytes(), before)
        qjb_embed.embed(self.base, self.package, self.output)
        with self.assertRaises(qjb.QjbError):
            qjb_embed.embed(self.output, self.package, self.work / 'duplicate.com')

    def test_reject_input_changed_after_verify(self):
        verify = qjb.verify

        def truncate(path):
            details = verify(path)
            path.write_bytes(path.read_bytes()[:-1])
            return details

        with mock.patch.object(qjb, 'verify', truncate), self.assertRaises(qjb.QjbError):
            qjb_embed.embed(self.base, self.package, self.output)
        self.assertFalse(self.output.exists())

    def test_reject_damaged_host_resource(self):
        self.base.write_bytes(self.base.read_bytes().replace(b'preserve me', b'corrupt zip'))
        with self.assertRaises(qjb.QjbError):
            qjb_embed.embed(self.base, self.package, self.output)
        self.assertFalse(self.output.exists())

    def test_input_close_failure_preserves_old_output(self):
        real_open = Path.open

        @contextmanager
        def fail_close(path, *args, **kwargs):
            with real_open(path, *args, **kwargs) as stream:
                yield stream
            # Only the copy pass, not the earlier qjb.verify() read.
            if path == failing and stage.called:
                raise OSError('input close failed')

        for failing in (self.base, self.package):
            with self.subTest(input=failing.name):
                self.output.write_bytes(b'old')
                original = set(self.work.iterdir())
                with (mock.patch.object(qjb, 'atomic_output', wraps=qjb.atomic_output) as stage,
                      mock.patch.object(Path, 'open', fail_close),
                      self.assertRaisesRegex(OSError, 'input close failed')):
                    qjb_embed.embed(self.base, self.package, self.output)
                self.assertEqual(set(self.work.iterdir()), original)
                self.assertEqual(self.output.read_bytes(), b'old')

    def test_probe_retains_each_invocation_across_recheck(self):
        import qjb_embed_check as probe
        from workflow_support import identity

        directory = self.work / 'replay'
        prepare_probe(self.base, self.package, directory)
        result = dict(directory=str(directory), package=str(self.package), loader='loader',
                      inputs=[identity(self.package)], images=probe.inventory(directory), cases=[])
        records = self.work / 'cases.jsonl'
        for i, case in enumerate(probe.probe_cases(directory, self.package)):
            image, member, code, stdout, extra = case
            out, err = self.work / f'{i}.out', self.work / f'{i}.err'
            out.write_bytes(stdout)
            err.write_bytes(b'')
            cmd = dict(argv=['loader', str(image), member], cwd=str(directory / 'cwd'),
                       timed_out=False, exit_code=int(code), stdout_log=str(out), stderr_log=str(err))
            row = dict(command=cmd, environment=extra, expected=code.name)
            if i == 0:
                out.write_bytes(b'wrong')
                rejected = self.work / 'rejected.jsonl'
                with self.assertRaises(ValueError):
                    probe.retain(rejected, dict(result, cases=[]), row, case)
                self.assertEqual(probe.parse_evidence_json(rejected.read_bytes()), row)
                out.write_bytes(stdout)
            probe.retain(records, result, row, case)
        result['log'] = identity(records)
        probe.recheck(result)
        for path in (records, self.work / '0.out', err, directory / 'moved host/renamed.com'):
            original = path.read_bytes()
            for defect in ('change', 'delete'):
                with self.subTest(path=path, defect=defect):
                    if defect == 'change':
                        path.write_bytes(original + b'!')
                    else:
                        path.unlink()
                    with self.assertRaises((ValueError, OSError)):
                        probe.recheck(result)
                    path.write_bytes(original)
        result['cases'][-1]['environment'] = {}
        with self.assertRaises(ValueError):
            probe.recheck(result)

    def test_distinct_valid_cwd_decoys(self):
        directory = self.work / 'replay'
        prepare_probe(self.base, self.package, directory)
        cwd = directory / 'cwd'
        entry = qjb.verify(self.package)['manifest']['entry']
        with zipfile.ZipFile(self.package) as package:
            for name in ('app.qjb', RESOURCE, 'zip/' + RESOURCE):
                with self.subTest(name=name), zipfile.ZipFile(cwd / name) as decoy:
                    self.assertEqual(qjb.verify(cwd / name)['manifest']['entry'], entry)
                    self.assertNotEqual(decoy.read(entry), package.read(entry))
                    self.assertEqual((cwd / entry).read_bytes(), decoy.read(entry))
                    missing, = set(decoy.namelist()) - set(package.namelist())
                    self.assertTrue(missing.startswith('app/'))
                    self.assertEqual((cwd / missing).read_bytes(), decoy.read(missing))
                    self.assertTrue(decoy.read(missing))
        (cwd / RESOURCE).write_bytes(self.package.read_bytes())
        with self.assertRaisesRegex(ValueError, 'cwd decoy changed'):
            check_probe(directory, self.package)

    def test_corrupt_only_named_resource_with_identical_earlier_member(self):
        with zipfile.ZipFile(self.base, 'a') as host:
            host.writestr('other.qjb', self.package.read_bytes())
        directory = self.work / 'replay'
        prepare_probe(self.base, self.package, directory)
        for name in ('frame.com', 'crc.com'):
            with self.subTest(name=name), zipfile.ZipFile(directory / 'moved host' / name) as image:
                self.assertEqual(image.testzip(), RESOURCE)
                self.assertEqual(image.read('other.qjb'), self.package.read_bytes())

    def test_bad_inputs_and_failed_publication_preserve_old_output(self):
        self.output.write_bytes(b'old')
        original = set(self.work.iterdir())
        with mock.patch.object(os, 'replace', side_effect=OSError('publication failed')):
            with self.assertRaisesRegex(OSError, 'publication failed'):
                qjb_embed.embed(self.base, self.package, self.output)
        data = self.base.read_bytes()
        host_fixture(self.base, second_machine=62)
        with self.assertRaises(build_ape.BuildError):
            qjb_embed.embed(self.base, self.package, self.output)
        self.base.write_bytes(data)
        self.package.write_bytes(self.package.read_bytes()[:-1])
        with self.assertRaises(qjb.QjbError):
            qjb_embed.embed(self.base, self.package, self.output)
        self.assertEqual(self.output.read_bytes(), b'old')
        self.assertEqual(set(self.work.iterdir()), original)
