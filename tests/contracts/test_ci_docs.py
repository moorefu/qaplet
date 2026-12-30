"""Contracts for incremental, offline documentation checks."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import ci_docs


class Docs(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "repo"
        self.root.mkdir()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_only_changed_markdown_and_direct_targets(self):
        self.write("README.md", "# 中文 Header!\n[stale](gone.md)\n~~~")
        self.write("docs/note.md", """# Notes
[guide](../README.md#%E4%B8%AD%E6%96%87-header)
[local](#notes-1) [details][ref]
## Notes
<a id="s0"></a>
[ref]: #s0
""")
        result = ci_docs.check(self.root, ["deleted.c", "docs/note.md", "docs/note.md"])
        self.assertEqual(result["files"], ["docs/note.md"])
        self.assertEqual(result["links"], 3)
        self.assertEqual(ci_docs.check(self.root, [])["files"], [])
        with self.assertRaisesRegex(ValueError, "README.md"):
            ci_docs.check(self.root, ["README.md"])

    def test_examples_and_external_urls_are_inert(self):
        self.write("guide.md", """[external](https://example.invalid/x)
`[fake](gone.md)`
````python
raise RuntimeError()
```
[fake](gone.md)
````
~~~sh
exit 1
~~~
""")
        with patch("socket.socket", side_effect=AssertionError), patch("subprocess.Popen", side_effect=AssertionError):
            result = ci_docs.check(self.root, ["guide.md"])
        self.assertEqual((result["links"], result["code_blocks"]), (1, 2))

    def test_legacy_readme_still_checks_local_links_before_bilingual_release(self):
        self.write("README.md", "# Legacy\n")
        ci_docs.check(self.root, ["README.md"], preview=False)
        self.write("README.md", "# Legacy\n[missing](gone.md)\n")
        with self.assertRaises(ValueError):
            ci_docs.check(self.root, ["README.md"], preview=False)

    def test_bad_markdown(self):
        self.write("other.md", "```\n# Fake\n```\n")
        for text in ("", "no newline", "trailing \n", "```sh\n~~~\n", "~~~~\n~~~\n", "#Title\n",
                     "<<<<<<< ours\n", "[bad](gone.md)\n", "[bad](other.md#fake)\n", "[x](#absent)\n",
                     "[bad](other.md\n", "![image](missing.png)\n", "[link][missing]\n"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "note.md"):
                self.write("note.md", text)
                ci_docs.check(self.root, ["note.md"])
        self.write("note.md", "").write_bytes(b"\xff\n")
        with self.assertRaises(ValueError):
            ci_docs.check(self.root, ["note.md"])

    def test_reject_escapes_in_input_and_links(self):
        outside = self.write("../outside.md", "# Outside\n")
        for name in ("../outside.md", outside.as_posix(), "C:/outside.md", r"..\outside.md", "//host/a.md"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                ci_docs.check(self.root, [name])
        for url in ("../../outside.md", "%2e%2e/%2e%2e/outside.md", "file:///outside.md",
                    r"..\..\outside.md", "//host/a.md", "C:/outside.md", "%2Foutside.md"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.write("docs/n.md", f"[outside]({url})\n")
                ci_docs.check(self.root, ["docs/n.md"])

    def test_symlink_escape(self):
        outside = self.write("../other/outside.md", "# Outside\n").parent
        alias = self.root / "alias"
        if sys.platform == "win32":
            # A directory junction does not require the CreateSymbolicLink privilege.
            import _winapi
            _winapi.CreateJunction(str(outside), str(alias))
        else:
            alias.symlink_to(outside, target_is_directory=True)
        self.write("notes.md", "[escape](alias/outside.md#outside)\n")
        for path in ("notes.md", "alias/outside.md"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                ci_docs.check(self.root, [path])

    def test_application_readmes_follow_version_and_offline_guide(self):
        files = [*ci_docs.READMES, "docs/INDEX.md", "CHANGELOG.md"]
        ci_docs.check(ROOT, files)
        source = ROOT / "README.md"
        prose, blocks = ci_docs._markdown(source, strict=True)
        links = list(ci_docs._links(prose))
        self.write("VERSION", "4.2.1-rc.7+driver")
        guide = "docs/guides/portable-applications.md"
        self.write(guide, (ROOT / guide).read_text(encoding="utf-8"))
        ci_docs._preview(self.root, "README.md", prose, links, blocks)
        with self.assertRaisesRegex(ValueError, "qaplet <version>"):
            ci_docs._preview(self.root, "README.md", prose.replace("<version>", "4.2.1-rc.7+driver"), links, blocks)
        with self.assertRaisesRegex(ValueError, "Quick start"):
            ci_docs._application_readme(self.root, "README.md", prose, links, blocks[::-1])

    def test_release_notes_checked_independently(self):
        text = f"""# Changelog
Next `v0.2.0-alpha.1` and stable `v0.1.0`
## [v0.1.0-alpha.1]({ci_docs.TAG}) · Runtime Preview
[release ZIP]({ci_docs.DOWNLOAD}qaplet-0.1.0-alpha.1.zip)
Embed SDK ABI 1 for trusted code. Networking, native Node add-ons and standalone application packaging are outside its scope.
"""
        self.write("CHANGELOG.md", text)
        ci_docs.check(self.root, ["CHANGELOG.md"])
        for old in ("v0.2.0-alpha.1", "ABI 1", "trusted code", "/download/", "outside"):
            with self.subTest(old=old), self.assertRaises(ValueError):
                self.write("CHANGELOG.md", text.replace(old, "wrong"))
                ci_docs.check(self.root, ["CHANGELOG.md"])

    def test_index_and_roadmap_are_independent(self):
        for name in ("README.md", "README.zh-CN.md"):
            self.write(name, "")
        shared = f"[v0.1.0-alpha.1]({ci_docs.TAG}) Runtime Preview `v0.2.0-alpha.1` `v0.1.0` release_ready=false\n"
        index = shared + "[en](../README.md) [zh](../README.zh-CN.md) `capabilities --json` Embed SDK ABI 1\n"
        roadmap = shared + f"""preview_ready=true signed_attestation=false
[{ci_docs.ARCHIVE}]({ci_docs.DOWNLOAD}{ci_docs.ARCHIVE}) 34,198,632 [校验]({ci_docs.DOWNLOAD}SHA256SUMS)
{ci_docs.CLI} qaplet-sdk-0.1.0-alpha.1.zip qaplet-examples-0.1.0-alpha.1.zip ape-aarch64.elf
包内无 macOS 加载器。不承诺：完整 Node.js API、网络产品 API、QJB、应用编译器。
"""
        for name, text in (("docs/INDEX.md", index), (ci_docs.ROADMAP, roadmap)):
            self.write(name, text)
            ci_docs.check(self.root, [name])
            self.write(name, text.replace("release_ready=false", "release_ready=true"))
            with self.assertRaises(ValueError):
                ci_docs.check(self.root, [name])

    def test_readme_examples_and_limits(self):
        c = "qaplet_run_entry();\nif (phase == QAPLET_PHASE_PENDING) qaplet_post_event();"
        self.write("examples/application-node.c", c + "\n")
        for name in ("README.zh-CN.md", "compat/matrix.json", "examples/SDK-README.md", "toolchains/cosmocc.acquisition.json"):
            self.write(name, "")
        text = rf"""# Qaplet
[中文](README.zh-CN.md) [v0.1.0-alpha.1 · Runtime Preview]({ci_docs.TAG})
[Download {ci_docs.ARCHIVE}]({ci_docs.DOWNLOAD}{ci_docs.ARCHIVE}) 34,198,632 bytes
[SHA256SUMS]({ci_docs.DOWNLOAD}SHA256SUMS)
Run trusted code only. There is no signed build attestation. Check 43 files.
`{ci_docs.ZIP_SHA}` `{ci_docs.OUTER_SHA}` `{ci_docs.INNER_SHA}`
```powershell
$file = '{ci_docs.ARCHIVE}'
if ((Get-FileHash .\SHA256SUMS -Algorithm SHA256).Hash -ne '{ci_docs.OUTER_SHA}') {{ throw 'bad' }}
if ((Get-FileHash $file -Algorithm SHA256).Hash -ne '{ci_docs.ZIP_SHA}') {{ throw 'bad' }}
Expand-Archive -LiteralPath $file -DestinationPath .\preview
if ((Get-FileHash .\preview\SHA256SUMS -Algorithm SHA256).Hash -ne '{ci_docs.INNER_SHA}') {{ throw $path }}
```
```bash
printf '%s  SHA256SUMS\n' '{ci_docs.OUTER_SHA}' | sha256sum -c -
sha256sum --strict -c SHA256SUMS
unzip -q {ci_docs.ARCHIVE} -d preview
cd preview
printf '%s  SHA256SUMS\n' '{ci_docs.INNER_SHA}' | sha256sum -c -
sha256sum --strict -c SHA256SUMS
```
Linux needs active loopback. ARM uses ape-aarch64.elf. The ZIP has no macOS loader.
```powershell
Expand-Archive .\qaplet-examples-0.1.0-alpha.1.zip .
.\qaplet.com --version
.\qaplet.com run --compat=node examples/commander-transform.mjs -- --source examples/input.txt --output upper.txt
Get-Content .\upper.txt
```
```sh
unzip -q qaplet-examples-0.1.0-alpha.1.zip
chmod +x ape-x86_64.elf qaplet.com
./ape-x86_64.elf ./qaplet.com --version
./ape-x86_64.elf ./qaplet.com run --compat=node examples/commander-transform.mjs -- --source examples/input.txt --output upper.txt
cat upper.txt
```
Expect `qaplet 0.1.0-alpha.1 (Embed SDK ABI 1)`, `converted`, `HELLO QAPLET`.
Try `examples/cli.mjs -- config.json` or `run --compat=node app.mjs`.
[matrix](compat/matrix.json) Networking, native Node add-ons, QJB packages and the application compiler are unavailable.
21 of 72 builtins. 572 are partial, 28 unsupported.
```powershell
.\qaplet.com capabilities --json
```
```sh
./ape-x86_64.elf ./qaplet.com capabilities --json
```
[host](examples/application-node.c)
```c
{c}
```
[SDK](examples/SDK-README.md) sdk/lib/.aarch64/libqaplet.a
[toolchain](https://github.com/jart/cosmopolitan/releases/download/5.1.0/cosmocc-5.1.0.zip)
[asset 880037446](toolchains/cosmocc.acquisition.json)
```sh
test "$(wc -c < cosmocc-5.1.0.zip)" = 443880999 &&
  printf '%s  %s\n' 5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69 cosmocc-5.1.0.zip |
  sha256sum --strict -c -
```
```sh
unzip -q qaplet-sdk-0.1.0-alpha.1.zip -d embed
cd embed
SDK="$PWD/sdk"
"$TOOLCHAIN/bin/cosmocc" -I "$SDK/include" "$SDK/application-node.c" "$SDK/lib/libqaplet.a" -lm -lpthread -o application-node.com
HOST="$PWD/application-node.com"
"$TOOLCHAIN/bin/ape-x86_64.elf" "$HOST" "$SDK/modules/application-node.mjs" stdout
```
Look for host-survived.
"""
        self.write("README.md", text)
        ci_docs.check(self.root, ["README.md"])
        for old in ("sha256sum --strict -c SHA256SUMS", "880037446", "443880999", "5b315854a170", "34,198,632", ci_docs.INNER_SHA, "0.1.0-alpha.1", "--compat=node", "--version",
                    "--json", "unavailable", "trusted code", "qaplet_post_event", "sdk/lib/.aarch64",
                    "qaplet-sdk-", "libqaplet.a", "HELLO QAPLET", "no macOS loader", "SDK ABI 1"):
            with self.subTest(old=old), self.assertRaises(ValueError):
                self.write("README.md", text.replace(old, "wrong", 1))
                ci_docs.check(self.root, ["README.md"])
