# SPDX-License-Identifier: MIT
import ast
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import embed_builtins as embed


class EmbeddedFactories(unittest.TestCase):
    def test_exact_bytes(self):
        for data in (b"", b'""\\\r\n\n\x007??/', "中文🍠\n".encode(),
                     (ROOT / "src/node_crypto.js").read_text(encoding="utf-8").encode()):
            encoded = embed.literal(data)
            decoded = b"".join(ast.literal_eval("b" + line.strip()) for line in encoded.splitlines())
            self.assertEqual(decoded, data)
        with self.assertRaises(UnicodeError):
            embed.literal(b"\xff")

    def test_regenerate_and_check(self):
        embed.generate(check=True)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("src/builtins.json", "src/node_crypto.js", "compat/matrix.json",
                         "src/install_fs.js", "src/install_codec.js", "src/install_archive.js"):
                (root / name).parent.mkdir(exist_ok=True)
                shutil.copyfile(ROOT / name, root / name)
            dest = root / "src/node_crypto_source.h"
            for _ in range(2):
                embed.generate(root=root)
                self.assertEqual(dest.read_bytes(), (ROOT / "src" / dest.name).read_bytes())
            dest.write_bytes(b"drift")
            with self.assertRaisesRegex(ValueError, "drift"):
                embed.generate(check=True, root=root)
            self.assertEqual(dest.read_bytes(), b"drift")
            js = root / "src/node_crypto.js"
            original = js.read_bytes()

            def mutate(before, after):
                self.assertIn(before, original)
                changed = original.replace(before, after)
                self.assertNotEqual(changed, original)
                js.write_bytes(changed)

            mutate(b"#token;", b"#token = missingStart();")
            with self.assertRaisesRegex(ValueError, "undeclared factory reference missingStart"):
                embed.generate(root=root)
            mutate(b"start()", b"start(...missingArgs)")
            with self.assertRaisesRegex(ValueError, "unsupported syntax"):
                embed.generate(root=root)
            mutate(b"const from =", b"const helper = this.missingService; const from =")
            with self.assertRaisesRegex(ValueError, "receiver outside"):
                embed.generate(root=root)
            for body in ("start(missingService)\n{}", "// note\u2028missingService()",
                         "// note\u2029missingService()"):
                mutate(b"throw e;", body.encode() + b"; throw e;")
                with self.assertRaisesRegex(ValueError, "undeclared factory reference missingService"):
                    embed.generate(root=root)
            for expr in (b"function missingStart() {}", b"class missingStart {}"):
                mutate(b"#token;",
                                                b"#helper = " + expr + b"; #token = missingStart();")
                with self.assertRaisesRegex(ValueError, "statement declaration"):
                    embed.generate(root=root)
            for name in (b"undeclared", b"globalThis.service", b"input2", b"algorithm"):
                mutate(b"append(this.#token", name + b"(this.#token")
                with self.assertRaisesRegex(ValueError, "undeclared"):
                    embed.generate(root=root)
            mutate(b"start, append", b"start, hidden")
            with self.assertRaisesRegex(ValueError, "signature"):
                embed.generate(root=root)

    def test_private_dependencies(self):
        item, = json.loads((ROOT / "src/builtins.json").read_bytes())["factories"]
        known = json.loads((ROOT / "compat/matrix.json").read_bytes())["builtins"]
        for rows, message in (
                ([item, item], "Duplicate"),
                ([item, dict(item, id="node:x")], "Duplicate"),
                ([dict(item, aliases=["fs"])], "Alias"),
                ([dict(item, dependencies=["internal/unavailable"])], "Missing dependency"),
                ([dict(item, bindings=["start", "append"])], "binding"),
                ([dict(item, bindings=["start", "append", "finish", "fs"])], "binding"),
                ([dict(item, dependencies=["node:x"]),
                  dict(item, id="node:x", aliases=[], dependencies=["node:crypto"])],
                 "node:crypto -> node:x -> node:crypto")):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                embed.ordered(rows, known)
