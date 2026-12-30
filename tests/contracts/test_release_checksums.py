# SPDX-License-Identifier: MIT
"""Offline checks of the three-file Alpha checksum contract."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from input_lock import InputLock

if __package__:
    from .runtime_preview_fixture import MATRIX_SHA256, preview_environment, runtime_preview_tree
else:
    from runtime_preview_fixture import MATRIX_SHA256, preview_environment, runtime_preview_tree

COMMIT = "ab" * 20
NAMES = ("qaplet.com", "qaplet-sdk.zip", "ape-aarch64.elf")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class ReleaseChecksums(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        checkout = tempfile.TemporaryDirectory()
        cls.addClassCleanup(checkout.cleanup)
        root = Path(checkout.name)
        cls.historical = runtime_preview_tree(root)
        cls.script = root / "scripts/release_checksums.py"

    def setUp(self):
        (ROOT / "out").mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(dir=ROOT / "out")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.report = self.root / "supply.json"
        self.sums = self.root / "SHA256SUMS"
        self.supply = dict(scope="alpha-sdk-supply", source_commit=COMMIT, status="pass", supply_status="pass",
                           version="0.1.0-alpha.1", target_version="0.1.0-alpha.1", sdk_abi=1,
                           cli_version_contract="qaplet 0.1.0-alpha.1 (Embed SDK ABI 1)\n",
                           input_lock=self.historical.identity(), producer_ci=None,
                           matrix_sha256=MATRIX_SHA256,
                           preview_ready=False, release_ready=False, signed_attestation=False,
                           producer_depfiles="unproven", libc_source="unproven",
                           required_helper_inputs={"basis": "locked-recipe-depfiles"},
                           recipe_sha256="12" * 32, build_sha256="34" * 32, build_recipe_sha256="56" * 32,
                           evaluator=dict(path="/producer/scripts/release_alpha.py", sha256="78" * 32, size_bytes=123))
        lines = []
        for key, name in zip(("cli", "sdk_archive", "loader"), NAMES):
            data = b"\0" + name.encode() + b"\r\n"
            (self.root / name).write_bytes(data)
            self.supply[key] = dict(sha256=sha(data), size_bytes=len(data))
            lines.append(f"{sha(data)}  {name}\n")
        self.supply["executables"] = {"qaplet": self.supply["cli"]}
        self.expected = "".join(lines).encode("ascii")
        self.pin = self.fixture(self.supply)

    def fixture(self, body):
        raw = json.dumps(body).encode()
        self.report.write_bytes(raw)
        return sha(raw)

    def invoke(self, *options, files=NAMES, pin=None, source=COMMIT, check=False, code=0):
        args = [sys.executable, "-B", str(self.script), *options, "--supply-report", self.report.name,
                "--supply-sha256", pin or self.pin, "--source-commit", source, *files]
        if check:
            args.extend(["--check", self.sums.name])
        result = subprocess.run(args, cwd=self.root, env=preview_environment(), capture_output=True, timeout=30)
        self.assertEqual(result.returncode, code, result.stderr or result.stdout)
        if code:
            self.assertTrue(result.stderr)
            self.assertNotIn(b"Traceback", result.stderr)
        else:
            self.assertEqual(result.stderr, b"")
        self.assertEqual(result.stdout, b"" if check or code else self.expected)
        return result.stdout

    def test_rehearsal_rejects_resealed_version_notes_and_extra_files(self):
        from release_checksums import DOCUMENTS, ORIGINALS, verify_rehearsal
        from verification_lineage import _digest
        from verification_model import SCHEMA_VERSION
        import sdk

        gate = dict(source=dict(commit=COMMIT, run_id="42", attempt="1"), plan_id="plan")
        package = dict(version=sdk.PACKAGE_VERSION, abi_version=sdk.RUNTIME_METADATA["abi_version"])
        supplier = self.root / "supplier"
        original = supplier / "artifacts/sdk/manifest.json"
        original.parent.mkdir(parents=True)
        original.write_text(json.dumps(package), encoding="utf-8")
        folder = self.root / "kit"
        folder.mkdir()
        for name in (*DOCUMENTS, *(name for _, name in ORIGINALS), "SHA256SUMS"):
            (folder / name).write_bytes(b"wrong")
        product = dict(version=package["version"])
        record = dict(schema_version=SCHEMA_VERSION, artifact_kind="rehearsal", profile="embed-sdk",
                      qualified_product=product,
                      release_ready=False, publish_authorized=False, source=gate["source"], originals=[],
                      plan_id="plan", supply_sha256="supply", gate_sha256=_digest(gate), sdk_abi=package["abi_version"],
                      files={name: {} for _, name in ORIGINALS}, documents=dict.fromkeys(DOCUMENTS,
                      dict(sha256=sha(b"wrong"), size_bytes=5)))

        def rejected(version, reason):
            body = dict(record, version=version)
            (folder / "manifest.json").write_text(json.dumps(dict(body, manifest_sha256=_digest(body))), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, reason):
                verify_rehearsal(folder, supplier, gate, [], "supply", product)

        rejected("wrong", "Wrong rehearsal identity")
        record["qualified_product"] = dict(version="wrong")
        rejected(package["version"], "Wrong rehearsal identity")
        record["qualified_product"] = product
        rejected(package["version"], "Incorrect release notes")
        (folder / "assembly.json").touch()
        rejected(package["version"], "Unexpected candidate inventory")

    def test_exact_reproducible_output_and_read_only_verification(self):
        (self.root / "other.zip").write_bytes(b"unselected")
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        self.invoke()
        self.sums.write_bytes(self.invoke())
        self.invoke(check=True)
        self.assertEqual({p.name: p.read_bytes() for p in self.root.iterdir()},
                         {**before, "SHA256SUMS": self.expected})

    def test_current_product_cannot_replace_the_pinned_alpha_inputs(self):
        # Reading the current identity for a refusal requires no build approval.
        current = InputLock(purpose="probe").identity()
        self.assertNotEqual(current, self.supply["input_lock"])
        pin = self.fixture(dict(self.supply, input_lock=current))
        self.invoke(pin=pin, code=1)
        self.sums.write_bytes(self.expected)
        self.invoke(pin=pin, check=True, code=1)

    def test_report_is_pinned_as_bytes_for_both_operations(self):
        self.sums.write_bytes(self.expected)
        self.invoke(source="cd" * 20, code=1)
        self.report.write_bytes(self.report.read_bytes() + b"\n")
        self.invoke(code=1)
        self.invoke(check=True, code=1)
        duplicate = b'{"status":"fail",' + self.report.read_bytes()[1:]
        self.report.write_bytes(duplicate)
        self.invoke(pin=sha(duplicate), code=1)

    def test_selection_cannot_be_overridden(self):
        self.sums.write_bytes(self.expected)
        for option, value in (("--source-commit", "cd" * 20), ("--supply-sha256", "ef" * 32),
                              ("--supply-report", "other.json"), ("--check", "other")):
            with self.subTest(option=option):
                self.invoke(option, value, check=True, code=2)

    def test_unproven_claims_cannot_be_upgraded_or_omitted(self):
        self.sums.write_bytes(self.expected)
        for field, claim in (
            ("producer_depfiles", "verified"), ("libc_source", "verified"),
            ("required_helper_inputs", {"basis": "producer-depfiles"}),
            ("preview_ready", True), ("release_ready", True), ("signed_attestation", True),
        ):
            missing = self.supply.copy()
            del missing[field]
            for body in (missing, {**self.supply, field: claim}):
                pin = self.fixture(body)
                for check in (False, True):
                    with self.subTest(field=field, missing=field not in body, check=check):
                        self.invoke(pin=pin, check=check, code=1)

    def test_contradictions_even_with_a_new_report_digest(self):
        for key, value in (
            ("scope", "build"), ("status", "fail"), ("supply_status", "fail"),
            ("version", "0.1.0"), ("target_version", "0.1.0"), ("sdk_abi", True),
            ("cli_version_contract", "qaplet 0.1.0\n"), ("source_commit", "cd" * 20),
            ("matrix_sha256", "fe" * 32), ("input_lock", {**self.supply["input_lock"], "lock_state": "pending"}),
            ("preview_ready", 0), ("release_ready", 0), ("signed_attestation", 0),
            ("producer_ci", {"commit": "cd" * 20}),
            ("evaluator", {**self.supply["evaluator"], "path": "/producer/scripts/other.py"}),
            ("build_sha256", "unknown"), ("executables", {"qaplet": self.supply["loader"]}),
            ("loader", {**self.supply["loader"], "size_bytes": float(self.supply["loader"]["size_bytes"])}),
            ("sdk_archive", {**self.supply["sdk_archive"], "file": "other.zip"}),
        ):
            with self.subTest(key=key):
                self.invoke(pin=self.fixture({**self.supply, key: value}), code=1)

    def test_exact_selection_and_unaliased_names(self):
        cli, sdk, loader = NAMES
        for path in (self.root / "renamed.elf", self.root / "other" / loader):
            path.parent.mkdir(exist_ok=True)
            path.write_bytes((self.root / loader).read_bytes())
            self.invoke(files=(cli, sdk, path), code=1)
        self.invoke(files=(cli, sdk), code=2)
        self.invoke(files=(*NAMES, cli), code=2)
        self.invoke(files=(cli, sdk, cli), code=1)
        self.invoke(files=(cli, sdk, "other/../" + loader), code=1)
        (self.root / "alias").hardlink_to(self.root / loader)
        self.invoke(code=1)

    def test_each_original_required_even_if_the_manifest_agrees_with_the_report(self):
        self.sums.write_bytes(self.expected)
        for name in NAMES:
            with self.subTest(name=name):
                path = self.root / name
                raw = path.read_bytes()
                for changed in (b"x" + raw[1:], raw[:-1], None):
                    if changed is None:
                        path.unlink()
                    else:
                        path.write_bytes(changed)
                    self.invoke(check=True, code=1)
                self.invoke(code=1)
                path.write_bytes(raw)

    def test_modified_bytes_and_matching_manifest_cannot_replace_pinned_originals(self):
        path = self.root / NAMES[-1]
        original = path.read_bytes()
        changed = b"x" + original[1:]
        path.write_bytes(changed)
        self.sums.write_bytes(self.expected.replace(sha(original).encode(), sha(changed).encode()))
        self.invoke(code=1)
        self.invoke(check=True, code=1)

    def test_manifest_is_compared_as_a_whole_and_never_selects_files(self):
        self.invoke(check=True, code=1)
        cli, sdk, loader = self.expected.splitlines(keepends=True)
        for changed in (cli + sdk, cli + cli + loader, self.expected + cli, sdk + cli + loader,
                        self.expected.replace(b"qaplet.com", b"../qaplet.com"),
                        self.expected.replace(b"\n", b"\r\n"), b"0" * 64 + self.expected[64:]):
            with self.subTest(manifest=changed):
                self.sums.write_bytes(changed)
                self.invoke(check=True, code=1)
                self.assertEqual(self.sums.read_bytes(), changed)


if __name__ == "__main__":
    unittest.main()
