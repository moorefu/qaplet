# SPDX-License-Identifier: MIT
"""Exercise startup evidence with a local stand-in, never a supplied Qaplet."""
from functools import partial
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from ci_tiers import required_suite
import benchmark_startup as bench

load_tests = partial(required_suite, module=__name__)
PYTHON = Path(sys.executable).resolve()
VERSION = b"fixture \xff\n"


class Startup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.out = self.root / "run"
        self.cli = self.root / "test cli.py"
        self.cli.write_text(
            "import os, stat, sys\n"
            "if sys.argv[1:] != ['--version'] or not stat.S_ISREG(os.fstat(0).st_mode) or os.read(0, 1):\n"
            "    sys.exit(2)\n"
            f"sys.stdout.buffer.write({VERSION!r})\n", encoding="ascii")
        self.args = (self.out, self.cli, PYTHON, VERSION, 3)

    def test_loader_and_read_only_replay(self):
        with patch("time.monotonic_ns", side_effect=[10, 90, 100, 103, 110, 118]):
            result = bench.measure(*self.args)
        self.assertEqual(result["first_ns"], 80)
        self.assertEqual(result["subsequent_median_ns"], 5.5)
        self.assertEqual([s["elapsed_ns"] for s in result["samples"]], [80, 3, 8])
        for sample in result["samples"]:
            self.assertEqual(sample["argv"], [str(PYTHON), str(self.cli), "--version"])
            self.assertEqual(sample["exit_code"], 0)
            for channel, data in (("stdout", VERSION), ("stderr", b"")):
                ref = sample[channel]
                self.assertEqual((self.out / ref["path"]).read_bytes(), data)
                self.assertEqual(ref["sha256"], hashlib.sha256(data).hexdigest())
        with patch("subprocess.Popen", side_effect=AssertionError("re-execution")):
            self.assertEqual(bench.verify(*self.args), result)
        with self.assertRaises(FileExistsError):
            bench.measure(*self.args)

    def test_direct_and_bounds(self):
        args = (self.out, PYTHON, None, VERSION)
        with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, VERSION, b"")) as run:
            for count in (2, 102, 3.0, True):
                with self.assertRaises(ValueError):
                    bench.measure(*args, count)
            with self.assertRaises(ValueError):
                bench.measure(self.out, Path("python"), None, VERSION, 3)
            run.assert_not_called()
            result = bench.measure(*args, 101)
            self.assertEqual(run.call_count, 101)
            self.assertEqual(run.call_args.args[0], [str(PYTHON), "--version"])
            self.assertEqual(result, bench.verify(*args, 101))

    def test_bad_observation_preserves_raw_bytes(self):
        for i, (code, stdout, stderr) in enumerate(((3, VERSION, b""), (0, b"", b""), (0, VERSION, b"\xff"))):
            directory = self.root / str(i)
            with patch("subprocess.run", return_value=subprocess.CompletedProcess([], code, stdout, stderr)):
                with self.assertRaises(ValueError):
                    bench.measure(directory, *self.args[1:])
            self.assertEqual((directory / "001.stdout").read_bytes(), stdout)
            self.assertEqual((directory / "001.stderr").read_bytes(), stderr)
            self.assertEqual(json.loads((directory / "samples.jsonl").read_bytes())["exit_code"], code)

    def test_extra_file_during_measurement(self):
        with self.cli.open("a", encoding="ascii") as stream:
            stream.write("open('unexpected', 'ab').close()\n")
        with self.assertRaises(ValueError):
            bench.measure(*self.args)

    def test_timeout_is_not_a_sample(self):
        failure = subprocess.TimeoutExpired([], 30, output=b"partial", stderr=b"error")
        with patch("subprocess.run", side_effect=failure), self.assertRaises(subprocess.TimeoutExpired):
            bench.measure(*self.args)
        self.assertEqual((self.out / "001.stdout").read_bytes(), b"partial")
        self.assertEqual((self.out / "001.stderr").read_bytes(), b"error")
        row = json.loads((self.out / "samples.jsonl").read_bytes())
        self.assertTrue(row["timed_out"])
        self.assertIsNone(row["exit_code"])
        self.assertFalse((self.out / "result.json").exists())

    def test_originals_and_identity(self):
        bench.measure(*self.args)
        for name in ("stdin.bin", "002.stdout", "001.stderr", "result.json", self.cli):
            path = self.out / name
            original = path.read_bytes()
            path.write_bytes(original + b"!")
            with self.subTest(name=name), self.assertRaises(ValueError):
                bench.verify(*self.args)
            path.write_bytes(original)
        for changed in ((None, VERSION, 3), (PYTHON, b"other", 3), (PYTHON, VERSION, 4)):
            with self.assertRaises(ValueError):
                bench.verify(self.out, self.cli, *changed)
        (self.root / "alias").hardlink_to(self.out / "001.stdout")
        with self.assertRaises(ValueError):
            bench.verify(*self.args)

    def test_inconsistent_records_even_with_updated_log_digest(self):
        result = bench.measure(*self.args)
        log = self.out / "samples.jsonl"
        lines = log.read_bytes().splitlines(keepends=True)
        first = json.loads(lines[0])
        for edit in (dict(elapsed_ns=first["elapsed_ns"] + 1), dict(exit_code=False), dict(argv=["other"]),
                     dict(stdout=dict(first["stdout"], sha256="0" * 64))):
            row = dict(first, **edit)
            result["first_ns"] = row["elapsed_ns"]
            log.write_bytes((json.dumps(row, sort_keys=True) + "\n").encode() + b"".join(lines[1:]))
            result["samples"][0] = row
            result["samples_log"].update(sha256=hashlib.sha256(log.read_bytes()).hexdigest(),
                                         size_bytes=log.stat().st_size)
            (self.out / "result.json").write_bytes((json.dumps(result, sort_keys=True) + "\n").encode())
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                bench.verify(*self.args)

    def test_inventory_and_order(self):
        bench.measure(*self.args)
        log = self.out / "samples.jsonl"
        lines = log.read_bytes().splitlines(keepends=True)
        for changed in (lines[::-1], lines[1:], lines + lines[:1]):
            log.write_bytes(b"".join(changed))
            with self.assertRaises(ValueError):
                bench.verify(*self.args)
        log.write_bytes(b"".join(lines))
        path = self.out / "002.stdout"
        path.rename(self.out / "extra")
        with self.assertRaises(ValueError):
            bench.verify(*self.args)
        (self.out / "extra").rename(self.root / "missing")
        with self.assertRaises(ValueError):
            bench.verify(*self.args)

    def test_environment(self):
        facts = bench.environment()
        self.assertEqual(json.loads(json.dumps(facts)), facts)
        for key in ("os", "kernel", "arch", "cpu_model", "logical_cpus", "memory_bytes", "storage"):
            self.assertTrue(facts[key])
        self.assertTrue(facts["timer"]["monotonic"])
        with patch("shutil.disk_usage", side_effect=OSError):
            self.assertEqual(bench.environment()["storage"], "unverified")
