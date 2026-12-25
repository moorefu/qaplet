# SPDX-License-Identifier: MIT
"""Exercise each OS probe through its public CLI, including merged Guest originals."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
PROBES = ("process", "tty", "waker")


def invoke(name, producer, artifact, output, *args, guest=None):
    operation = ["import-guest", "--guest-report", guest] if guest else ["run"]
    return subprocess.run([sys.executable, SCRIPTS / f"m2_{name}.py", *operation,
                           "--build-report", producer, "--artifact", artifact,
                           "--report", output, *args], capture_output=True, text=True, timeout=20)


def supply(name):
    key = f"QAPLET_TEST_M2_{name.upper()}_PRODUCER"
    if not os.environ.get(key):
        raise unittest.SkipTest("Explicit Ubuntu probe producer required")
    producer = Path(os.environ[key])
    return producer, producer.parent / f"artifacts/m2-{name}.com"


def original_guest(name):
    key = f"QAPLET_TEST_M2_{name.upper()}_GUEST_REPORT"
    if not os.environ.get(key):
        raise unittest.SkipTest("Explicit real full-system guest report required")
    if not os.environ.get(f"QAPLET_TEST_M2_{name.upper()}_PRODUCER"):
        raise ValueError("Guest replay needs the matching Ubuntu producer")
    return Path(os.environ[key])


def guest_variant(work, name, original, change):
    guest = json.loads(original.read_bytes())
    directory = Path("evidence") / guest["report_id"]
    shutil.copytree(original.parent / directory, work / directory)
    suite, = [case for case in guest["cases"] if case["case_id"] == f"m2-{name}.suite"]
    rows = [json.loads(line) for line in suite["actual"]["stdout"].splitlines()]
    facts = {row["case_id"]: row["actual"] for row in rows}
    case, field, wrong = {"process": ("process.inheritance", "unexpected_descriptors", 1),
                          "waker": ("waker.prepared", "observed", 0),
                          "tty": ("lease.close", "restored_all_fields", False)}[name]
    if change == "missing":
        rows = [row for row in rows if row["case_id"] != case]
    elif change == "duplicate":
        rows.append(rows[0])
    elif change == "false-success":
        facts[case][field] = wrong
    elif change == "payload-changed":
        guest["guest"]["file_sha256_after"][suite["argv"][1]] = "1" * 64
    elif change == "missing-mode-fields":
        facts["lease.close"].update(before={}, restored={}, modified={"unproven": 1})
    elif change == "different-mode-fields":
        facts["lease.normal"]["restored"]["lflag"] ^= 0x20000000
    elif change == "resize-after-exit":
        facts["tty.resize"]["query_before_child_exit"] = False
    elif change == "cancel-ready":
        facts["tty.borrowed"]["borrowed_ready_on_cancel"] = False
    elif change in ("arm64", "x86_64"):
        facts["facts"]["arch"] = change
    else:
        raise ValueError(change)
    suite["actual"]["stdout"] = "".join(json.dumps(row) + "\n" for row in rows)
    data = suite["actual"]["stdout"].encode()
    (work / directory / Path(suite["stdout_log"]["path"]).name).write_bytes(data)
    suite["stdout_log"].update(sha256=hashlib.sha256(data).hexdigest(), size_bytes=len(data))
    output = work / "guest.json"
    output.write_text(json.dumps(guest), encoding="utf-8")
    return output


class ProbeCLI(unittest.TestCase):
    def check_run(self, work, name, producer, artifact, *args, guest=None, expected=1):
        report = Path(work) / "report.json"
        result = invoke(name, producer, artifact, report, *args, guest=guest)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return json.loads(report.read_bytes())

    def test_missing_input(self):
        for name in PROBES:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                report = self.check_run(work, name, work / "missing.json", work / "missing.com", expected=2)
                self.assertEqual(report["status"], "blocked")
                self.assertFalse(report["product_support_verified"])
                self.assertEqual(report["commands"], [])

    def test_immutable_artifact(self):
        for name in PROBES:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                artifact = Path(tmp) / "supplied.com"
                artifact.write_bytes(b"immutable supplied bytes")
                result = invoke(name, Path(tmp) / "missing.json", artifact, artifact)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(artifact.read_bytes(), b"immutable supplied bytes")

    def test_changed_artifact(self):
        for name in PROBES:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                producer, supplied = supply(name)
                artifact = Path(tmp) / "changed.com"
                artifact.write_bytes(supplied.read_bytes() + b"changed")
                report = self.check_run(tmp, name, producer, artifact)
                self.assertIn("SHA-256/length", report["reason"])
                self.assertEqual(report["commands"], [])

    def test_timeout(self):
        for name in PROBES:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                loader = "LOADERS" if name == "process" else "LOADER"
                path = os.environ.get(f"QAPLET_TEST_M2_{name.upper()}_{loader}")
                options = ["--loader-dir" if name == "process" else "--loader", path] if path else []
                report = self.check_run(tmp, name, *supply(name), *options, "--probe-mode", "hang", "--timeout", "1")
                timeout = next(case for case in report["cases"] if case["case_id"] == "runner.timeout")
                self.assertTrue(timeout["actual"]["timed_out"])
                self.assertTrue(timeout["actual"]["process_reaped"])
                self.assertFalse(report["product_support_verified"])

    def test_guest_replay(self):
        for name in PROBES:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                original = original_guest(name)
                self.check_run(tmp, name, *supply(name), guest=original, expected=0)
                changes = ["missing", "duplicate", "false-success", "payload-changed"]
                if name == "tty":
                    changes += ["missing-mode-fields", "different-mode-fields", "resize-after-exit", "cancel-ready"]
                for change in changes:
                    with self.subTest(change=change), tempfile.TemporaryDirectory() as work:
                        guest = guest_variant(Path(work), name, original, change)
                        report = self.check_run(work, name, *supply(name), guest=guest)
                        self.assertEqual(report["status"], "fail")
                        self.assertEqual(report["commands"], [])

    def test_guest_architecture(self):
        original = original_guest("tty")
        for architecture, expected in (("arm64", 0), ("x86_64", 1)):
            with self.subTest(architecture=architecture), tempfile.TemporaryDirectory() as work:
                guest = guest_variant(Path(work), "tty", original, architecture)
                report = self.check_run(work, "tty", *supply("tty"), guest=guest, expected=expected)
                fact = next(case for case in report["cases"] if case["case_id"] == "facts")
                self.assertEqual(fact["actual"]["arch"], architecture)
                self.assertEqual(fact["status"], "pass" if expected == 0 else "fail")
