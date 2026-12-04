"""Exercise the SDK package reader with semantically incompatible physical copies."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from sdk import BuildError, check_package, digest, relative_identity


def rewrite_manifest(producer, supplied, field, replacement):
    """Build a self-consistent receipt and ZIP so integrity checks reach the changed field."""
    producer = copy.deepcopy(producer)
    package = producer['package']
    member_name = 'sdk/manifest.json'
    path = supplied / member_name
    manifest = json.loads(path.read_bytes())
    manifest[field] = replacement
    path.write_text(json.dumps(manifest) + '\n', encoding='utf-8')
    observed = relative_identity(path, supplied)
    package['manifest'] = observed
    for item in (*package['members'], *producer['distribution'], *producer['sdk']['components']):
        if item['file'] == member_name:
            item.update(observed)
    producer['sdk']['sha256'] = digest([{key: item[key] for key in ('file', 'sha256', 'size_bytes')}
                                        for item in producer['sdk']['components']])
    path = supplied / package['file']
    with ZipFile(path, 'w', ZIP_DEFLATED) as archive:
        for item in package['members']:
            archive.write(supplied / item['file'], item['file'])
    for item in producer['distribution']:
        if item['file'] == package['file']:
            item.update(relative_identity(path, supplied))
    package.update(relative_identity(path, supplied))
    return producer


class SDKPackageVersionContract(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('QAPLET_SDK_BUILD_REPORT') and os.environ.get('QAPLET_SDK_ARTIFACT_DIR'),
                         'Actual Ubuntu SDK producer and its supplied directory required')
    def test_package_reader_rejects_coherent_unsupported_schema_version_and_abi(self):
        producer = json.loads(Path(os.environ['QAPLET_SDK_BUILD_REPORT']).read_bytes())
        original = Path(os.environ['QAPLET_SDK_ARTIFACT_DIR']) / producer['package']['file']
        for field, value, message in (
            ('schema_version', 2, 'unsupported schema version'),
            ('schema_version', True, 'unsupported schema version'),
            ('version', '99.0.0', 'unsupported SDK version'),
            ('abi_version', 999, 'ABI/capabilities/defaults/recipe mismatch'),
            ('abi_version', True, 'ABI/capabilities/defaults/recipe mismatch'),
            ('abi_version', 1.0, 'ABI/capabilities/defaults/recipe mismatch'),
        ):
            with self.subTest(field=field, value=value), tempfile.TemporaryDirectory() as external:
                supplied = Path(external)
                with ZipFile(original) as archive:
                    archive.extractall(supplied)
                mutated = rewrite_manifest(producer, supplied, field, value)
                with self.assertRaisesRegex(BuildError, message):
                    check_package(mutated, supplied)


if __name__ == '__main__':
    unittest.main()
