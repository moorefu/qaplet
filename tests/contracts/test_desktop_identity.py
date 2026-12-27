# SPDX-License-Identifier: MIT
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.desktop.check import verify


class DesktopIdentity(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.trial = Path(temp.name)
        self.identity = self.trial / 'identity.json'
        self.hashes = {}
        for name in ('qaplet.com', 'desktop.com', 'desktop.qjb', 'README.md', 'LICENSE',
                     'THIRD_PARTY_NOTICES.md', 'source/main.mjs', 'source/http.mjs', 'source/settings.mjs', 'source/package.json',
                     'source/console.js', 'source/index.html', 'source/console.css',
                     'source/node_modules/hono/package.json', 'source/node_modules/hono/LICENSE'):
            path = self.trial / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(name.encode())
            self.hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.trusted = self.save()
        self.assertEqual(verify(self.trial, self.trusted), self.hashes)

    def save(self):
        raw = json.dumps(dict(sha256=self.hashes, npm_lock_sha256='1'*64, builder_sha256='2'*64)).encode()
        self.identity.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def test_altered_file_and_matching_local_manifest_are_rejected(self):
        (self.trial / 'desktop.com').write_bytes(b'other')
        with self.assertRaisesRegex(RuntimeError, 'Changed trial member'):
            verify(self.trial, self.trusted)
        self.hashes['desktop.com'] = hashlib.sha256(b'other').hexdigest()
        self.save()
        with self.assertRaisesRegex(RuntimeError, 'build receipt'):
            verify(self.trial, self.trusted)

    def test_extraneous_member(self):
        (self.trial / 'source/extra.mjs').touch()
        with self.assertRaisesRegex(RuntimeError, 'inventory'):
            verify(self.trial, self.trusted)

    def test_missing_file_and_omitted_entry_point(self):
        (self.trial / 'source/main.mjs').unlink()
        with self.assertRaisesRegex(RuntimeError, 'inventory'):
            verify(self.trial, self.trusted)
        del self.hashes['source/main.mjs']
        with self.assertRaisesRegex(RuntimeError, 'Incomplete trial'):
            verify(self.trial, self.save())

    def test_dependency_license_cannot_be_omitted_from_the_manifest(self):
        license_file = 'source/node_modules/hono/LICENSE'
        (self.trial / license_file).unlink()
        del self.hashes[license_file]
        with self.assertRaisesRegex(RuntimeError, 'Incomplete trial'):
            verify(self.trial, self.save())

    def test_unlisted_dependency_file(self):
        del self.hashes['source/node_modules/hono/LICENSE']
        with self.assertRaisesRegex(RuntimeError, 'inventory'):
            verify(self.trial, self.save())

    def test_duplicate_member_key(self):
        text = self.identity.read_text(encoding='utf-8').replace('"sha256": {', '"sha256": {"desktop.com":"",')
        self.identity.write_bytes(text.encode())
        with self.assertRaisesRegex(RuntimeError, 'Duplicate'):
            verify(self.trial, hashlib.sha256(text.encode()).hexdigest())
