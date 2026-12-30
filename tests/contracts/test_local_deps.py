# SPDX-License-Identifier: MIT
"""Local object reuse has its own evidence and no implicit cache lookup."""
from contextlib import redirect_stderr
from copy import deepcopy
from io import StringIO
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import local_deps
import m4_provider
import qjb_preview
import sdk


class LocalDepsTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, CI="", GITHUB_ACTIONS="")
        env.start()
        self.addCleanup(env.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.cache = self.base / ".cache"
        self.source = self.base / "engine"
        self.source.mkdir()
        (self.source / "VERSION").write_text("engine-version", encoding="ascii")
        self.report = dict(source=dict(path=str(self.source), sha256="source"),
                           input_lock=dict(input_id="lock"),
                           native_toolchain=dict(tree="/compiler", recipe="native", layout_sha256="layout",
                                                 helper_set_sha256="tools", source_archive_sha256="archive"))
        self.profile = dict(builder="sdk")

    def open(self, choice, report=None, profile=None):
        work = Path(tempfile.mkdtemp(dir=self.base))
        return local_deps.LocalDeps(self.cache, choice, work, report or self.report, profile or self.profile)

    def seed(self):
        local = self.open("seed")
        for path in local.paths:
            (local.work / path).parent.mkdir(exist_ok=True, parents=True)
            (local.work / path).write_bytes(str(path).encode())
        return local.finish()

    def test_independent_digest_after_product_version_change(self):
        product = self.base / "VERSION"
        product.write_text("first", encoding="ascii")
        seed = self.seed()
        self.assertFalse(seed["release_ready"])
        self.assertEqual(len(seed["files"]), 10)
        product.write_text("second", encoding="ascii")
        other = self.open(seed["sha256"])
        self.assertIn('-DCONFIG_VERSION="engine-version"', other.flags)
        with patch.object(local_deps, "run") as compile_command:
            other.quickjs(None, None, "compile", None, None, 60)
            compile_command.assert_not_called()
        self.assertEqual(other.finish()["mode"], "reuse")
        for path in other.paths:
            self.assertEqual((other.work / path).read_bytes(), str(path).encode())
        with self.assertRaisesRegex(ValueError, "inputs"):
            self.open(seed["sha256"], profile=dict(builder="qjb_preview"))
        for section, key in (("source", "sha256"), ("input_lock", "input_id"),
                             ("native_toolchain", "helper_set_sha256"), ("native_toolchain", "layout_sha256")):
            changed = deepcopy(self.report)
            changed[section][key] = "different"
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "inputs"):
                self.open(seed["sha256"], changed)
        (self.source / "VERSION").write_text("other-engine-version", encoding="ascii")
        with self.assertRaisesRegex(ValueError, "inputs"):
            self.open(seed["sha256"])

    def test_each_architecture_and_pinned_receipt_are_required(self):
        seed = self.seed()
        receipt = Path(seed["path"])
        for name in ("quickjs.o", ".aarch64/quickjs.o", receipt.name):
            file = receipt.parent / name
            raw = file.read_bytes()
            file.write_bytes(raw + b"!")
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "digest"):
                self.open(seed["sha256"])
            file.write_bytes(raw)
        (receipt.parent / ".aarch64/dtoa.o").unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            self.open(seed["sha256"])

    def test_no_unpinned_fallback_or_output_aliases(self):
        for choice in ("", "../seed", "latest", "A" * 64):
            with self.subTest(choice=choice), self.assertRaises(ValueError):
                self.open(choice)
        with self.assertRaises(ValueError):
            self.open("a" * 64)
        seed = self.seed()
        with self.assertRaises(ValueError):
            local_deps.validate(self.cache, "seed", [Path(seed["path"])])
        with self.assertRaises(ValueError):
            local_deps.validate(self.cache, "seed", [self.base])
        for marker in ("CI", "GITHUB_ACTIONS"):
            with patch.dict(os.environ, {marker: "true"}), self.assertRaisesRegex(ValueError, "CI"):
                self.open("seed")

    def test_sdk_rejects_probes_flags_and_consumers_before_setup(self):
        for args in (["run"], ["build", "--controlled-probe"], ["build", "--cflag=-O3"]):
            with patch.object(sys, "argv", ["sdk.py", *args, "--local-deps", "seed"]), \
                    patch("product_workspace.build_cache", return_value=self.cache), \
                    redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
                sdk.main()
            self.assertEqual(error.exception.code, 2)
        self.assertFalse(self.cache.exists())

    def test_default_builds_do_not_select_development_objects(self):
        with patch.object(sys, "argv", ["qjb_preview.py", "build", "-o", "unused"]), \
                patch.object(qjb_preview, "build") as command:
            qjb_preview.main()
        self.assertIsNone(command.call_args.kwargs["local_deps"])
        with patch.object(sys, "argv", ["sdk.py", "build", "--report", str(self.base / "result.json")]), \
                patch("product_workspace.build_cache", return_value=self.cache), \
                patch.object(sdk, "build") as build:
            build.side_effect = lambda args, report, directory: report.update(status="pass")
            self.assertEqual(sdk.main(), 0)
        self.assertIsNone(build.call_args.args[0].local_deps)
        self.assertFalse(self.cache.exists())

    def test_combined_requires_all_three_locked_families(self):
        self.profile = dict(builder="qjb_preview", installer=True, m4=True)
        host = self.cache / "host"
        host.mkdir(parents=True)
        for tool in ("cmake", "ninja"):
            (host / tool).write_bytes(tool.encode())
        with patch.object(local_deps.shutil, "which", side_effect=lambda name: str(host / name)):
            seed = self.seed()
            self.assertEqual(len(seed["files"]), 20)
            (host / "ninja").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "inputs"):
                self.open(seed["sha256"])
            (host / "ninja").write_bytes(b"ninja")
            cached = self.open(seed["sha256"])
            with patch.object(m4_provider, "unpack", return_value=self.source) as unpack, \
                    patch.object(m4_provider.subprocess, "run") as build:
                _, libs = m4_provider.build(cached.work, self.cache, self.base, local=cached)
                unpack.assert_called_once()
                build.assert_not_called()
            self.assertEqual(len(libs), 3)
            with self.assertRaisesRegex(ValueError, "archives differ"):
                cached.installer(self.cache, cached.work / "installer")
            for name in ("lib/library/.aarch64/libmbedtls.a", "installer/lib/libarchive.a"):
                path = Path(seed["path"]).parent / name
                raw = path.read_bytes()
                path.write_bytes(b"altered")
                with self.assertRaisesRegex(ValueError, "digest"):
                    self.open(seed["sha256"])
                path.write_bytes(raw)
