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
                            version=product_version(), subsystem=2 if name == "gui" else 3)
    return dict(images=images, commands=calls, qjb="c" * 64)


class ProductProof(unittest.TestCase):
    def test_required_modes_and_exact_store(self):
        good = observations()
        profile.validate(good)
        for index in range(len(good["commands"])):
            bad = deepcopy(good)
            bad["commands"][index]["exit"] = 1
            with self.assertRaises(ValueError):
                profile.validate(bad)
        bad = deepcopy(good)
        bad["commands"][2]["stdout"] = "{}"
        with self.assertRaises(ValueError):
            profile.validate(bad)
        for name, field, value in (("service", "version", "stale"), ("gui", "subsystem", 3),
                                   ("cli", "sha256", ""), ("gui", "sha256", "b" * 64)):
            bad = deepcopy(good)
            bad["images"][name][field] = value
            with self.assertRaises(ValueError):
                profile.validate(bad)

    def test_mixed_producer_or_target_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(profile, "inspect_product"):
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
