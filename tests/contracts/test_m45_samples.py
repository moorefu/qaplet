# SPDX-License-Identifier: MIT
import tempfile
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from m45.samples.check import project_slug, verify_packaged_artifacts


class PackagedIdentity(unittest.TestCase):
    def test_project_slug_preserves_scoped_package_identity(self):
        self.assertEqual(project_slug("@clack/prompts"), "_at_clack__prompts")
        self.assertEqual(project_slug("axios"), "axios")

    def test_rejects_artifact_changed_between_cases(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = {key: root / key for key in ("cli", "qjb", "ape")}
            for path in files.values():
                path.write_bytes(b"original-" + path.name.encode())
            identity = {key: __import__("hashlib").sha256(path.read_bytes()).hexdigest()
                        for key, path in files.items()}
            verify_packaged_artifacts(files["cli"], files["qjb"], files["ape"], identity)
            files["qjb"].write_bytes(b"replacement")
            with self.assertRaisesRegex(ValueError, "qjb"):
                verify_packaged_artifacts(files["cli"], files["qjb"], files["ape"], identity)


if __name__ == "__main__":
    unittest.main()
