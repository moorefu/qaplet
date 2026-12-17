# SPDX-License-Identifier: MIT
"""Verify the original Mbed TLS bytes before native execution."""
from functools import partial
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from ci_tiers import required_suite
import crypto_sha256 as crypto
import qjb_digest as digest

load_tests = partial(required_suite, module=__name__)


class QjbDigest(unittest.TestCase):
    def test_lock_and_isolated_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "origin"
            shutil.copytree(crypto.VENDOR, raw)
            files = crypto.inputs(raw)
            self.assertEqual(len(files), 13)
            driver = root / "driver.c"
            driver.write_bytes(digest.DRIVER.read_bytes())
            (root / "sha256.h").write_bytes(b"#error shadow")
            work = root / "stage"
            staged = crypto.snapshot(files, driver)
            crypto.stage(work, staged)
            crypto.check_stage(work, staged)
            self.assertEqual((work / "third_party/mbedtls/sha256.h").read_bytes(), files["sha256.h"])
            for name in (*files, "source.lock.json"):
                with self.subTest(name=name):
                    path = raw / name
                    saved = path.read_bytes()
                    path.write_bytes(bytes([saved[0] ^ 1]) + saved[1:])
                    with self.assertRaises(ValueError):
                        crypto.inputs(raw)
                    path.unlink()
                    with self.assertRaises(ValueError):
                        crypto.inputs(raw)
                    path.write_bytes(saved)
            (raw / "sha256.h").write_bytes(b"irrelevant after snapshot")
            crypto.check_stage(work, staged)
            (work / "third_party/mbedtls/sha256.h").write_bytes(b"replacement")
            with self.assertRaises(ValueError):
                crypto.check_stage(work, staged)

    def test_reject_shadow_and_false_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "stage"
            files = crypto.inputs()
            staged = crypto.snapshot(files, digest.DRIVER)
            crypto.stage(work, staged)
            adapter = work / "crypto_sha256.h"
            original = adapter.read_bytes()
            adapter.write_bytes(original + b"changed")
            with self.assertRaises(ValueError):
                crypto.check_stage(work, staged)
            adapter.write_bytes(original)
            (work / "sha256.h").write_text("#error shadow", encoding="ascii")
            with self.assertRaises(ValueError):
                crypto.check_stage(work, staged)
            if sys.platform == "linux":
                raw = Path(tmp) / "original"
                shutil.copytree(crypto.VENDOR, raw)
                self.assertEqual(crypto.inputs(raw), files)
                link = raw / "sha256.c"
                link.unlink()
                link.symlink_to(crypto.VENDOR / "sha256.c")
                with self.assertRaisesRegex(ValueError, "physical digest input: sha256.c"):
                    crypto.inputs(raw)

        hexdigest = "0123456789abcdef" * 4
        rows = [f"{n} {hexdigest}\n".encode() for n in (1, 7, 55, 56, 63, 64, 65, 4096, 65536)]
        expected = b"".join(rows)
        with tempfile.TemporaryDirectory() as tmp:
            from foundation import command
            record, text, _ = command([sys.executable, "-B", "-c",
                f"import sys; sys.stdout.buffer.write({expected!r})"], Path(tmp), "wire")
            self.assertEqual(record["exit_code"], 0)
            self.assertIsInstance(text, str)
            digest.check_output(record, hexdigest)
            Path(record["stdout_log"]).write_bytes(expected[:-1])
            with self.assertRaises(ValueError):
                digest.check_output(record, hexdigest)
        for bad in (b"", expected[:-1], expected + rows[-1], b"".join(reversed(rows)),
                    rows[0] * 9, expected.replace(b"0123", b"0124")):
            with self.assertRaises(ValueError):
                digest.compare(bad, hexdigest)

    def test_retained_captures(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            records = []
            for i in range(3):
                stdout, stderr = root / f"{i}.out", root / f"{i}.err"
                stdout.write_bytes(b"abc")
                stderr.write_bytes(b"")
                records.append(dict(stdout_log=str(stdout), stderr_log=str(stderr)))
            saved = digest.captures(records)
            for name in ("0.out", "0.err"):
                path = root / name
                data = path.read_bytes()
                path.write_bytes(b"xyz")
                with self.assertRaises(ValueError):
                    digest.check_captures(records, saved)
                path.unlink()
                with self.assertRaises(ValueError):
                    digest.check_captures(records, saved)
                path.write_bytes(data)
            digest.check_captures(records, saved)

    def test_late_changes_fail_the_combined_result(self):
        from unittest.mock import patch
        import dns_work_check as joint
        from workflow_support import identity

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()

            def fixture(name, data):
                path = root / name
                path.write_bytes(data)
                return identity(path)

            commands = []
            sample = fixture("sample", b"abc")
            binary = fixture("hash.com", b"image")
            crypto.stage(root / "inputs", crypto.snapshot(crypto.inputs(), digest.DRIVER))
            source = fixture("sha256.c", b"source")
            answer = dict(digest.vectors())[b"abc"]
            body = b"".join(f"{n} {answer}\n".encode() for n in digest.STEPS)
            sdk_logs = [f"{when}-{kind}-verify" for when in ("before", "after")
                        for kind in ("source", "toolchain")]
            for label in (*sdk_logs[:2], "compile-dns", "execute-dns", "compile-hash",
                          *(f"vector-{n}" for n in range(22)), *sdk_logs[2:]):
                stdout = fixture(label + ".out", body if label.startswith("vector-") else b"checked")
                stderr = fixture(label + ".err", b"")
                commands.append(dict(stdout_log=stdout["path"], stderr_log=stderr["path"],
                                     exit_code=0, timed_out=False))
            result = dict(command_offset=4, captures=digest.captures(commands[4:27]),
                          vectors=[dict(input=sample, expected=answer, status="pass") for _ in range(22)],
                          binary=binary, inputs=[source])
            report = dict(supplier={}, commands=commands, qjb_sha256=result,
                          captures=digest.captures(commands))
            report["qjb_verify"] = {"status": "pass"}
            with patch.object(joint, "recheck_supplier"), patch("qjb_native.recheck") as verify:
                joint.finalize(report, None, None, None, qjb=True)
                verify.assert_called_once_with(report["qjb_verify"])
                verify.side_effect = ValueError("fixture mismatch")
                with self.assertRaisesRegex(ValueError, "fixture mismatch"):
                    joint.finalize(report, None, None, None, qjb=True)
            for name in ("execute-dns.out", "compile-dns.err", "vector-0.out", "vector-0.err",
                         "sample", "hash.com", "sha256.c", "inputs/driver.c", "inputs/crypto_sha256.h",
                         *(label + ext for label in sdk_logs for ext in (".out", ".err"))):
                path = root / name
                original = path.read_bytes()
                for mode in ("delete", "replace"):
                    injected = []

                    def change(*_):
                        try:
                            if mode == "delete":
                                path.unlink()
                                self.assertFalse(path.exists())
                            else:
                                path.write_bytes(b"changed")
                                self.assertNotEqual(path.read_bytes(), original)
                        except OSError as exc:
                            self.fail(f"Could not inject {mode} for {name}: {exc}")
                        injected.append((name, mode))

                    with self.subTest(name=name, mode=mode), patch("qjb_native.recheck"), patch.object(
                            joint, "recheck_supplier", side_effect=change):
                        with self.assertRaises((ValueError, OSError)):
                            joint.finalize(report, None, None, None, qjb=True)
                        self.assertEqual(injected, [(name, mode)])
                    path.write_bytes(original)

    def test_vector_coverage(self):
        vectors = list(digest.vectors())
        digest.check_vectors(vectors)
        for damaged in (vectors[:-1], list(reversed(vectors)), [vectors[0]] + vectors[:-1],
                        [(b"wrong input", vectors[0][1])] + vectors[1:]):
            with self.assertRaises(ValueError):
                digest.check_vectors(damaged)
