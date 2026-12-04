# SPDX-License-Identifier: MIT
"""Check the M3 catalog's explicit SDK and native terminal applicability."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))

import node_oracle
from m3_checkpoint_c import record_path
from m3_native_matrix import Originals, catalog
from m3_signals_cli import map_signed_originals, verify_oracle
from workflow_support import identity, write_json


class SignalsCatalog(unittest.TestCase):
    def test_sdk_route_requires_ordinary_execution_on_every_native_target(self):
        inventory = catalog()
        case = inventory['cases']['35-explicit-sdk-signals']
        self.assertEqual(case['applicable'], [row['target'] for row in inventory['native']])
        self.assertEqual(case['c_route'], {'lane': 'signals_c', 'modes': ['35-explicit-sdk-signals']})
        for controlled in ('35-signal-wake-fault', '35-signal-wait-handoff'):
            self.assertNotIn(controlled, inventory['cases'])

    def test_system_routes_only_credit_the_declared_native_backend(self):
        cases = catalog()['cases']
        for case, target, driver in (('35-posix-signals', 'linux-x64', 'scripts/node_tty_pty.py'),
                                     ('35-console-sigint', 'win-x64', 'scripts/node_signals_console.py')):
            self.assertEqual(cases[case]['applicable'], [target])
            self.assertEqual(cases[case]['native_route'], {'lane': 'signals_cli', 'target': target, 'driver': driver})



class SignalOracleArchive(unittest.TestCase):
    def test_independent_acquisition_requires_the_physical_target_archive(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            target = 'win-x64'
            filename = 'node-test-win-x64.zip'
            release = 'https://example.test/'
            staged, provider, cache = (root / name for name in ('staged', 'provider', 'downloaded-cache'))
            for directory in (staged / 'cache/executables' / target, provider / 'acquisition-raw', cache):
                directory.mkdir(parents=True)
            executable = staged / 'cache/executables' / target / 'node.exe'
            executable.write_bytes(b'node executable bytes')
            archive = cache / filename
            with ZipFile(archive, 'w') as bundle:
                bundle.writestr(filename.removesuffix('.zip') + '/node.exe', executable.read_bytes())
            archived = {**identity(archive), 'path': '/recorded/cache/' + filename,
                        'status': 'verified', 'source': release + filename}
            fingerprint = 'A' * 40
            lock = root / 'node-oracle.lock.json'
            write_json(lock, {'version': 'test', 'source': release, 'checksums_source': release + 'SHASUMS256.txt',
                              'signature_primary_fingerprints': [fingerprint], 'flags': [],
                              'targets': {target: {'archive': filename, 'binary': 'node.exe',
                                                   'sha256': archived['sha256']}}})
            checksums = cache / 'SHASUMS256.txt'
            checksums.write_text(f"{archived['sha256']}  {filename}\n", encoding='utf-8')
            sums = {**identity(checksums), 'path': '/recorded/cache/SHASUMS256.txt',
                    'source': release + checksums.name}
            signature = cache / 'SHASUMS256.txt.sig'
            signature.write_bytes(b'signature bytes')
            sig = {**identity(signature), 'path': '/recorded/cache/SHASUMS256.txt.sig'}
            keyring = provider / 'release-key.gpg'
            keyring.write_bytes(b'keyring bytes')
            key = identity(keyring)
            logs = {}
            for stream, data in (('stdout', f'[GNUPG:] VALIDSIG {fingerprint}'.encode()), ('stderr', b'')):
                log = provider / 'acquisition-raw' / f'signature.{stream}.log'
                log.write_bytes(data)
                logs[stream] = identity(log)
                shutil.copyfile(log, staged / log.name)
            for item in (lock, checksums, signature, keyring):
                shutil.copyfile(item, staged / item.name)
            staged_archive = staged / 'cache' / filename
            shutil.copyfile(archive, staged_archive)
            receipt = provider / 'acquisition.json'
            write_json(receipt, {'schema': 'qaplet.node-oracle.v1', 'action': 'acquire', 'status': 'pass',
                                 'version': 'test', 'lock': identity(lock), 'checksums': sums,
                                 'targets': {target: archived},
                                 'signature': {'obtained': True, 'verification': 'verified',
                                               'signing_fingerprints': [fingerprint], 'original': sig,
                                               'source': release + signature.name, 'keyring': key,
                                               'command': {'exit_code': 0, 'timed_out': False, 'logs': logs,
                                                           'stdout_log': logs['stdout']['path'],
                                                           'stderr_log': logs['stderr']['path'],
                                                           'argv': ['gpgv', '--status-fd=1', '--keyring', key['path'],
                                                                    sig['path'], sums['path']]}}})
            staged_receipt = staged / receipt.name
            shutil.copyfile(receipt, staged_receipt)
            oracle = {'acquisition': identity(staged_receipt), 'archive': identity(staged_archive),
                      'executable': identity(executable)}

            def verify(independent=True):
                originals = Originals([])
                map_signed_originals(originals, receipt, cache)
                return verify_oracle(originals, oracle, record_path(staged), target,
                                     independent_acquisition=identity(receipt) if independent else None)

            with (patch('node_oracle.LOCK', lock), patch('m3_native_matrix.verify_profile_probe')):
                self.assertEqual(verify(), [str(executable)])
                archive.unlink()
                self.assertEqual(verify(independent=False), [str(executable)])
                with self.assertRaisesRegex(FileNotFoundError, filename):
                    verify()
                archive.write_bytes(b'changed archive')
                with self.assertRaisesRegex(ValueError, 'digest or length changed'):
                    verify()
                archive.unlink()
                archive.hardlink_to(staged_archive)
                with self.assertRaisesRegex(ValueError, 'same physical case file'):
                    verify()
