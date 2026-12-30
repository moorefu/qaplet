# SPDX-License-Identifier: MIT
"""Contract fixtures for qualification replay. No native execution is claimed."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import verification_product as profile
from version import product_version


TEMPLATES = dict(cli=b"cli", service=b"cli", gui=b"gui")


def observations():
    calls = []

    def run(image, args, stdout=""):
        calls.append(dict(image=image, exit=0, args=args, stdout=stdout, stderr=""))

    cli = "qaplet-one.com"
    run(cli, ["--version"], f"qaplet {product_version()} (Embed SDK ABI 1)")
    store = dict(name="data", size=3, offset="0000000000065536", store="assets.qap", zip64=True,
                 compression="STORE", readAt=True, stream=True, block=262144,
                 sha256=hashlib.sha256(b"M7\n").hexdigest())
    run(cli, ["pack", "app", "--store", "data.txt", "-o", "app.qjb"],
        json.dumps(dict(store, command="pack", integrity="written")))
    run(cli, ["verify", "app.qjb", "--assets"],
        json.dumps(dict(store, command="verify", integrity="matches-unsigned-qjb")))
    images = {}
    for name in ("cli", "service", "gui"):
        run(cli, ["compile", "app.qjb", "--mode", name, "-o", name + ".com"])
        run(name + ".com", [])
        images[name] = dict(sha256=("a" if name == "gui" else "b") * 64,
                            version=product_version(), prefix=hashlib.sha256(TEMPLATES[name]).hexdigest())
    return dict(images=images, commands=calls, qjb="c" * 64)


class ProductProof(unittest.TestCase):
    def test_startup_binds_the_bundled_arm64_loader(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            loader = "loaders/ape-aarch64.elf"
            files = {loader: dict(sha256="a" * 64), "official-arm64/ape-aarch64.elf": dict(sha256="b" * 64)}
            files.update({"product/" + key: dict(sha256="c" * 64) for key in profile.FILES})
            producer = SimpleNamespace(files=files, file_sha="f" * 64)
            for page in (4096, 65536):
                raw = dict(host=dict(os="Linux", execution_arch="aarch64", page_size=page), loader=files[loader])
                path = root / "runtime_startup.json"
                path.write_text(json.dumps(raw), encoding="ascii")
                self.assertEqual(profile.binding(producer, "linux-arm64", root)["loader"], loader)
                raw["loader"] = files["official-arm64/ape-aarch64.elf"]
                path.write_text(json.dumps(raw), encoding="ascii")
                with self.assertRaises(ValueError):
                    profile.binding(producer, "linux-arm64", root)

    def test_required_modes_and_exact_store(self):
        good = observations()
        profile.validate(good, TEMPLATES)
        for index in range(len(good["commands"])):
            bad = deepcopy(good)
            bad["commands"][index]["exit"] = 1
            with self.assertRaises(ValueError):
                profile.validate(bad, TEMPLATES)
        bad = deepcopy(good)
        bad["commands"][2]["stdout"] = "{}"
        with self.assertRaises(ValueError):
            profile.validate(bad, TEMPLATES)
        for name, field, value in (("service", "version", "stale"), ("gui", "prefix", "f" * 64),
                                   ("cli", "sha256", ""), ("gui", "sha256", "b" * 64)):
            bad = deepcopy(good)
            bad["images"][name][field] = value
            with self.assertRaises(ValueError):
                profile.validate(bad, TEMPLATES)

    def test_mixed_producer_or_target_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(profile, "prefixes", return_value=TEMPLATES):
            root = Path(tmp)
            files = {}
            for name in profile.FILES:
                (root / name).write_bytes(name.encode())
                files["product/" + name] = dict(sha256=profile._sha256(root / name))
            producer = SimpleNamespace(files=files, file_sha="f" * 64)
            sub = root / "win-x64/_executions"
            sub.mkdir(parents=True)
            (sub / "runtime_startup.json").write_text(json.dumps(
                dict(host=dict(os="Windows", execution_arch="x86_64"))), encoding="ascii")
            record = dict(origin=profile.binding(producer, "win-x64", sub), observed=observations())
            path = sub / "release_product.json"
            path.write_text(json.dumps(record), encoding="ascii")
            profile.readback(producer, ["win-x64"], root, root)
            with self.assertRaises(OSError):
                profile.readback(producer, ["win-x64", "linux-arm64"], root, root)
            for field in ("target", "manifest", "recipe", "fixture", "inputs", "version"):
                wrong = deepcopy(record)
                wrong["origin"][field] = "wrong"
                path.write_text(json.dumps(wrong), encoding="ascii")
                with self.assertRaises(ValueError):
                    profile.readback(producer, ["win-x64"], root, root)
            path.write_text(json.dumps(record), encoding="ascii")
            (root / "qaplet-one.com").write_bytes(b"other")
            with self.assertRaises(ValueError):
                profile.readback(producer, ["win-x64"], root, root)
