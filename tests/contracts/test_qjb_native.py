# SPDX-License-Identifier: MIT
"""Exercise the STORE receipt checks independently of native tool availability."""
from functools import partial
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from ci_tiers import required_suite
import crypto_sha256 as crypto
import dns_work_check as joint
import qjb_digest as digest
import qjb_native as native
from workflow_support import identity

load_tests = partial(required_suite, module=__name__)


class NativeEvidence(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.launch = ["loader", "verifier"]

    def capture(self, label, source, stage, code, output=b""):
        record = dict(argv=[*self.launch, str(self.root / source)], exit_code=code, timed_out=False)
        for channel, data in (("stdout", output), ("stderr", b"")):
            path = self.root / f"{label}.{channel}.log"
            path.write_bytes(data)
            record[channel + "_log"] = str(path)
        return dict(case=label, command=record, expected_stage=stage, expected_returncode=code, returncode=code)

    def test_missing_source_is_not_a_rejected_package(self):
        row = self.capture("open-control", "absent.qjb", "open", 2)
        native.validate_control(row, self.root, self.launch)
        for data in (dict(exit_code=True), dict(exit_code=3), dict(exit_code=4), dict(timed_out=True),
                     dict(argv=[*self.launch, "other.qjb"]), dict(stderr_log=row["command"]["stdout_log"])):
            with self.subTest(data=data), self.assertRaises(ValueError):
                native.validate_control(dict(row, command={**row["command"], **data}), self.root, self.launch)
        path = self.root / "absent.qjb"
        path.write_bytes(b"")
        with self.assertRaises(ValueError):
            native.validate_control(row, self.root, self.launch)

    def test_retained_matrix_and_raw_bytes(self):
        rows = []
        for name, stage, code, entry in (("ok", "success", 0, "app/x.js"), ("bad", "content", 1, None),
                                          ("truncated", "index", 3, None)):
            filename = name + ".qjb"
            data = name.encode()
            (self.root / filename).write_bytes(data)
            row = self.capture(name, filename, stage, code, b"app/x.js\n" if entry else b"")
            rows.append(dict(row, entry=entry, size=len(data), sha256=hashlib.sha256(data).hexdigest()))
        with self.assertRaises(ValueError):
            native.validate_cases(rows, self.root, self.launch)
        with patch.object(native, "CASES", native.case_identity(rows)):
            native.validate_cases(rows, self.root, self.launch)
            for damaged in (rows[:-1], rows[::-1], rows[:1] * 3,
                            [rows[0], dict(rows[1], expected_stage="index"), rows[2]]):
                with self.assertRaises(ValueError):
                    native.validate_cases(damaged, self.root, self.launch)
            for fields in (dict(exit_code=2), dict(exit_code=True), dict(timed_out=True), dict(argv=[])):
                wrong = dict(rows[1], command={**rows[1]["command"], **fields})
                with self.assertRaises(ValueError):
                    native.validate_cases([rows[0], wrong, rows[2]], self.root, self.launch)
            for name in ("bad.qjb", "ok.stdout.log", "truncated.stderr.log"):
                path = self.root / name
                original = path.read_bytes()
                path.write_bytes(original + b"!")
                with self.assertRaises(ValueError):
                    native.validate_cases(rows, self.root, self.launch)
                path.write_bytes(original)

    def test_final_store_check_uses_retained_files(self):
        control = self.capture("open-control", "absent.qjb", "open", 2)
        case = self.capture("index", "index.qjb", "index", 3)
        package = self.root / "index.qjb"
        package.write_bytes(b"x")
        case.update(size=1, entry=None, sha256=hashlib.sha256(b"x").hexdigest())
        missing, log = self.root / "open-control.json", self.root / "cases.jsonl"
        missing.write_text(json.dumps(control), encoding="utf-8")
        log.write_text(json.dumps(case) + "\n", encoding="utf-8")
        image = self.root / "verifier"
        image.write_bytes(b"exe")
        source = self.root / "inputs"
        paths = [ROOT / name for name in (*native.UNITS, *native.HEADERS)]
        crypto.stage(source, crypto.snapshot(crypto.inputs(), native.DRIVER, paths))
        result = dict(binary=identity(image), log=identity(log), control=identity(missing),
                      launch=self.launch, inputs=[identity(native.DRIVER)],
                      captures=digest.captures([control["command"], case["command"]]))
        report = dict(supplier={}, commands=[], captures=[], qjb_verify=result)
        with patch.object(native, "CASES", native.case_identity([case])), patch.object(digest, "recheck"):
            with patch.object(joint, "recheck_supplier"):
                joint.finalize(report, None, None, None, qjb=True)
            for path in (image, log, missing, package, self.root / "index.stderr.log",
                         source / "driver.c", source / "qjb_index.h", source / "crypto_sha256.c",
                         source / "third_party/mbedtls/sha256.c"):
                original = path.read_bytes()
                for action in ("delete", "replace"):
                    injected = []

                    def change(*_):
                        try:
                            if action == "delete":
                                path.unlink()
                                self.assertFalse(path.exists())
                            else:
                                path.write_bytes(original + b"!")
                                self.assertNotEqual(original, path.read_bytes())
                        except OSError as exc:
                            self.fail(str(exc))
                        injected.append(action)

                    with self.subTest(path=path.name, action=action), patch.object(
                            joint, "recheck_supplier", side_effect=change):
                        with self.assertRaises((ValueError, OSError)):
                            joint.finalize(report, None, None, None, qjb=True)
                        self.assertEqual(injected, [action])
                    path.write_bytes(original)
