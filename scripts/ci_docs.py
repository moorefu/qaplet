"""Offline checks for changed Markdown. Never run examples or follow web links."""
from pathlib import Path
import re
import stat
from urllib.parse import unquote, urlsplit

from ci_doc_impact import ROADMAP, SKILLS


def _local(root, relative):
    """Walk one component at a time, refusing links and Windows junctions."""
    if relative.startswith("/") or re.search(r"[\\:\x00-\x1f]", relative):
        raise ValueError(f"unsafe path {relative!r}")
    path = root
    for part in relative.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if path == root:
                raise ValueError(f"path escapes repository {relative!r}")
            path = path.parent
            continue
        if part.endswith((" ", ".")):
            raise ValueError(f"ambiguous path {relative!r}")
        path /= part
        info = path.lstat()
        if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode))):
            raise ValueError(f"unsafe link or special file {relative!r}")
    return path


def _markdown(path, *, strict):
    text = path.read_text(encoding="utf-8")
    if strict and (not text.strip() or not text.endswith("\n") or "\0" in text):
        raise ValueError("expected nonempty Markdown with a final newline and no NUL")
    prose, blocks = [], []
    fence = ""
    for n, line in enumerate(text.splitlines(), 1):
        if strict and line.rstrip(" \t") != line:
            raise ValueError(f"line {n}: trailing whitespace")
        if fence:
            if re.fullmatch(r" {0,3}" + fence[0] + "{%d,}" % len(fence), line.rstrip()):
                blocks.append((language, "\n".join(body)))
                fence = ""
            else:
                body.append(line)
            continue
        opening = re.match(r" {0,3}(`{3,}|~{3,})(.*)", line)
        if opening:
            fence, language = opening[1], opening[2].strip()
            start, body = n, []
        else:
            if strict and re.match(r"^(?:<<<<<<< |=======\s*$|>>>>>>> |#{1,6}[^\s#\d])", line):
                raise ValueError(f"line {n}: conflict marker or malformed heading")
            prose.append(line)
    if strict and fence:
        raise ValueError(f"line {start}: unclosed fence")
    return "\n".join(prose), blocks


def _anchors(prose):
    anchors = set(re.findall(r"""<a\s+(?:id|name)=["']([^"']+)["']""", prose, re.I))
    for heading in re.findall(r"^ {0,3}#{1,6}[ \t]+(.+)$", prose, re.M):
        heading = re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", heading)
        slug = re.sub(r"[^\w -]", "", heading.strip().lower()).replace(" ", "-")
        name, index = slug, 0
        while name in anchors:
            index += 1
            name = f"{slug}-{index}"
        anchors.add(name)
    return anchors


def _links(prose):
    # Keep link labels containing code, ignore link-shaped text in code spans.
    prose = re.sub(r"(?<!`)(`+)(?!`)[^`\n]*\1", "CODE", prose)
    labels = set()
    references = set()
    for line in prose.splitlines():
        definition = re.match(r"^ {0,3}\[([^]]+)\]:\s*(\S+)", line)
        if definition:
            labels.add(definition[1].casefold())
            yield definition[2].strip("<>")
            continue
        for label, ref in re.findall(r"\[([^][]+)\]\[([^][]*)\]", line):
            references.add((ref or label).casefold())
        for match in re.finditer(r"\[[^][\n]*\]\(", line):
            dest = re.match(r"""(<[^>]+>|(?:[^\s()]|\([^()]*\))+)(?:\s+["'][^"']*["'])?\)""",
                            line[match.end():].lstrip())
            if not dest:
                raise ValueError(f"invalid Markdown link {line[match.start():][:100]}")
            yield dest[1].strip("<>")
    if references - labels:
        raise ValueError(f"missing link definition {min(references - labels)!r}")


def _check_link(root, source, link, cache):
    url = urlsplit(link)
    if (url.scheme in ("http", "https") and url.hostname) or url.scheme == "mailto":
        return
    relative = unquote(url.path, errors="strict")
    if not link or url.scheme or url.netloc or link.startswith("/") or relative.startswith("/"):
        raise ValueError(f"unsafe link {link!r}")
    target = source
    if relative:
        base = source.parent.relative_to(root).as_posix()
        target = _local(root, f"{base}/{relative}")
    if url.fragment and target.suffix.lower() == ".md":
        if target not in cache:
            cache[target] = _anchors(_markdown(target, strict=False)[0])
        if unquote(url.fragment, errors="strict") not in cache[target]:
            raise ValueError(f"missing anchor {link!r}")


# Immutable first preview, including the download and embedded SHA256SUMS.
VERSION = "0.1.0-alpha.1"
ARCHIVE = f"qaplet-{VERSION}.zip"
RELEASE = "https://github.com/moorefu/qaplet/releases/"
TAG = RELEASE + "tag/v" + VERSION
DOWNLOAD = RELEASE + "download/v" + VERSION + "/"
ZIP_SHA = "839e5085aa759c2180ac82df451e304d6037c0cd640468b8a1e5405a451b7268"
OUTER_SHA = "068a04058ef561a564871b519aefdb0e00a7a2dfe643f73020985f0c610c82a8"
INNER_SHA = "a979f0795af8f7ad1589ab8cfbf99dcce8ceaa02a6dec70fa2ec1910b63e3432"
CLI = f"qaplet {VERSION} (Embed SDK ABI 1)"
READMES = ("README.md", "README.zh-CN.md")


def _require(content, *items):
    for item in items:
        if item not in content:
            raise ValueError(f"missing or inconsistent {item!r}")


def _examples(root, blocks):
    if [lang for lang, _ in blocks] != ["powershell", "bash", "powershell", "sh",
                                        "powershell", "sh", "c", "sh", "sh"]:
        raise ValueError("expected Windows/Linux install, convert, capabilities and C/SDK examples")
    win, linux, ps, sh, ps_caps, sh_caps, c, toolchain, sdk = (body for _, body in blocks)
    if toolchain != r"""test "$(wc -c < cosmocc-5.1.0.zip)" = 443880999 &&
  printf '%s  %s\n' 5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69 cosmocc-5.1.0.zip |
  sha256sum --strict -c -""":
        raise ValueError("verify the approved Cosmopolitan archive before installation")
    _require(win, f"$file = '{ARCHIVE}'", f"Hash $file -Algorithm SHA256).Hash -ne '{ZIP_SHA}'",
             "Expand-Archive -LiteralPath $file -DestinationPath .\\preview", "throw $path")
    for block, hashes in ((win, [OUTER_SHA, ZIP_SHA, INNER_SHA]), (linux, [OUTER_SHA, INNER_SHA])):
        if re.findall(r"'([0-9a-f]{64})'", block) != hashes:
            raise ValueError("installation checksums missing or out of order")
    before, extract, after = linux.partition(f"unzip -q {ARCHIVE} -d preview")
    if not extract:
        raise ValueError("missing preview extraction")
    for stage, digest in ((before, OUTER_SHA), (after, INNER_SHA)):
        _require(stage, digest, "sha256sum --strict -c SHA256SUMS")
    examples = f"qaplet-examples-{VERSION}.zip"
    _require(ps, f"Expand-Archive .\\{examples} .", "Get-Content .\\upper.txt")
    _require(sh, f"unzip -q {examples}", "chmod +x ape-x86_64.elf qaplet.com", "cat upper.txt")
    convert = "run --compat=node examples/commander-transform.mjs -- --source examples/input.txt --output upper.txt"
    for cli, block, caps in ((r".\qaplet.com", ps, ps_caps), ("./ape-x86_64.elf ./qaplet.com", sh, sh_caps)):
        _require(block.splitlines(), f"{cli} --version", f"{cli} {convert}")
        _require(caps.splitlines(), f"{cli} capabilities --json")
    _require(c, "qaplet_run_entry(", "QAPLET_PHASE_PENDING", "qaplet_post_event(")
    if c not in _local(root, "examples/application-node.c").read_text(encoding="utf-8"):
        raise ValueError("C example differs from examples/application-node.c")
    _require(sdk, f"unzip -q qaplet-sdk-{VERSION}.zip -d embed\ncd embed", 'SDK="$PWD/sdk"',
             '"$TOOLCHAIN/bin/cosmocc"', '-I "$SDK/include"', '"$SDK/application-node.c"',
             '"$SDK/lib/libqaplet.a" -lm -lpthread -o application-node.com',
             '"$TOOLCHAIN/bin/ape-x86_64.elf" "$HOST" "$SDK/modules/application-node.mjs" stdout')


def _application_readme(root, name, prose, links, blocks):
    _require(prose, "# Qaplet — Portable Application Runtime",
             "qaplet <version> (Embed SDK ABI 1)", "process.version", "process.versions.qaplet")
    _require(links, "VERSION", "README.md" if name == "README.zh-CN.md" else "README.zh-CN.md")
    for component, guide in (("qaplet", "portable-applications"), ("desktop-starter", "desktop-starter"),
                             ("data-explorer", "data-explorer")):
        _require(prose, f"{component}-<version>.zip")
        _require(links, f"docs/guides/{guide}.md")
    _, examples = _markdown(_local(root, "docs/guides/portable-applications.md"), strict=False)
    if [language for language, _ in blocks] != ["powershell", "bash"] or blocks != examples[:2]:
        raise ValueError("Quick start differs from the included application guide")
    for _, body in blocks:
        _require(body, "--version", "pack pulse", "verify quick.qjb --portable", "compile quick.qjb", "--check")


def _preview(root, name, prose, links, blocks):
    if name not in (*READMES, "CHANGELOG.md", "docs/INDEX.md", ROADMAP):
        return
    if name in READMES and (root / "VERSION").is_file():
        _application_readme(root, name, prose, links, blocks)
        return
    _require(links, TAG)
    _require(prose, f"[v{VERSION}", "Runtime Preview")
    if re.search(r"\bABI (?!1\b)\d|0\.1\.0-alpha\.(?!1\b)\d", prose):
        raise ValueError("conflicting first preview version or ABI")
    current = (root / "VERSION").is_file()
    for link in links:
        if current and link == RELEASE + "tag/v0.2.0-alpha.2":
            continue
        if link.startswith(RELEASE) and link not in (TAG, DOWNLOAD + ARCHIVE, DOWNLOAD + "SHA256SUMS",
                                                     RELEASE + "tag/v0.2.0-alpha.1",
                                                     RELEASE + "download/v0.2.0-alpha.1/qaplet-0.2.0-alpha.1.zip",
                                                     RELEASE + "download/v0.2.0-alpha.1/SHA256SUMS"):
            raise ValueError(f"unexpected preview URL {link!r}")
    if current and name in ("docs/INDEX.md", "CHANGELOG.md"):
        _require(links, RELEASE + "tag/v0.2.0-alpha.1", RELEASE + "tag/v0.2.0-alpha.2")
        _require(prose, "Embed SDK ABI 1", "capabilities --json")
        if name == "docs/INDEX.md":
            _require(links, "../README.md", "../README.zh-CN.md")
        else:
            _require(links, DOWNLOAD + ARCHIVE)
            _require(prose, "Networking, native Node add-ons and standalone packaging are outside this first preview")
        return
    if name not in READMES:
        _require(prose, "`v0.2.0-alpha.1`", "`v0.1.0`")
    if name == "docs/INDEX.md":
        _require(prose, "release_ready=false", "capabilities --json", "Embed SDK ABI 1")
        _require(links, "../README.md", "../README.zh-CN.md")
        return
    _require(links, DOWNLOAD + ARCHIVE)
    if name == "CHANGELOG.md":
        _require(prose, "Embed SDK ABI 1", "trusted code", "Networking, native Node add-ons",
                 "standalone application packaging are outside its scope")
        return
    _require(links, DOWNLOAD + "SHA256SUMS")
    _require(prose, CLI, "34,198,632", "ape-aarch64.elf", f"{ARCHIVE}]({DOWNLOAD}{ARCHIVE})")
    if name == ROADMAP:
        _require(prose, "preview_ready=true", "release_ready=false", f"qaplet-sdk-{VERSION}.zip",
                 f"qaplet-examples-{VERSION}.zip", "包内无 macOS 加载器", "不承诺：完整 Node.js API",
                 "网络产品 API、QJB、应用编译器", "signed_attestation=false")
        return
    _require(links, "README.md" if name == "README.zh-CN.md" else "README.zh-CN.md")
    _require(prose, "880037446")
    _require(links, "toolchains/cosmocc.acquisition.json", "compat/matrix.json", "examples/application-node.c", "examples/SDK-README.md",
             "https://github.com/jart/cosmopolitan/releases/download/5.1.0/cosmocc-5.1.0.zip")
    _require(prose, "sdk/lib/.aarch64/libqaplet.a", "host-survived", "converted",
             "HELLO QAPLET", "examples/cli.mjs -- config.json", "run --compat=node app.mjs")
    if name == "README.md":
        _require(prose, "Run trusted code only", "no signed build attestation", "active loopback",
                 "no macOS loader", "43 files", "21 of 72", "572 are partial", "28 unsupported",
                 "Networking, native Node add-ons, QJB packages and the application compiler are unavailable")
    else:
        _require(prose, "只运行可信代码", "没有签名构建证明", "启用回环接口", "不含 macOS 加载器",
                 "43 个文件", "72 个内置模块中有 21 个已注册", "572 项部分支持", "28 项不支持",
                 "不提供网络 API、Node 原生扩展、QJB 打包或应用编译器")
    if re.findall(r"`([0-9a-f]{64})`", prose) != [ZIP_SHA, OUTER_SHA, INNER_SHA]:
        raise ValueError("inconsistent SHA-256 table")
    _examples(root, blocks)


def check(root: Path, paths: list[str], *, preview=True) -> dict:
    """Validate changed Markdown only. Linked documents supply anchors, never a second lint scope."""
    if not isinstance(paths, list) or any(not isinstance(name, str) for name in paths):
        raise ValueError("expected a list of changed paths")
    try:
        root = root.resolve(strict=True)
    except (OSError, RuntimeError) as error:
        raise ValueError(f"invalid repository root {root}") from error
    files = sorted({name for name in paths if name.lower().endswith(".md")})
    cache = {}
    readme_blocks = None
    count = examples = 0
    for name in files:
        try:
            if any(part in ("", ".", "..") for part in name.split("/")):
                raise ValueError("expected a repository-relative changed path")
            path = _local(root, name)
            prose, blocks = _markdown(path, strict=True)
            links = list(_links(prose))
            for link in links:
                _check_link(root, path, link, cache)
            if preview:
                _preview(root, name, prose, links, blocks)
            if name in READMES:
                if readme_blocks is not None and blocks != readme_blocks:
                    raise ValueError("English and Chinese README examples differ")
                readme_blocks = blocks
            count += len(links)
            examples += len(blocks)
        except (OSError, ValueError) as error:
            raise ValueError(f"{name}: {error}") from error
    return {"status": "pass", "files": files, "links": count, "code_blocks": examples}


def _check_skills(root):
    agents, _ = _markdown(_local(root, "AGENTS.md"), strict=False)
    references = {
        "design-principles": ("AGENTS.md", "docs/architecture.md", "docs/adr/0014-embedded-builtins.md"),
        "project-goals": ("VERSION", ROADMAP, "scripts/catalog/contracts.json"),
        "empirical-research": ("AGENTS.md", "docs/development.md", "docs/agents/review.md"),
    }
    routes = list(_links(agents))
    for path, name in SKILLS.items():
        text = _local(root, path).read_text(encoding="utf-8")
        metadata, end, body = text.removeprefix("---\n").partition("\n---\n")
        if (not text.startswith("---\n") or not end or not body.strip()
                or not re.fullmatch(rf"name: {re.escape(name)}\ndescription: [^\s#].*", metadata)
                or metadata.partition("description: ")[2].strip().lower() in {"''", '""', "~", "null"}):
            raise ValueError(f"invalid skill metadata: {path}")
        if agents.count(f"[{name}]({path})") != 1 or routes.count(path) != 1:
            raise ValueError(f"missing or duplicate AGENTS.md route: {path}")
        prose, _ = _markdown(_local(root, path), strict=True)
        links = {link.partition("#")[0] for link in _links(prose)}
        _require(links, *("../../../" + ref for ref in references[name]))


def check_change(root: Path, paths: list[str], *, preview=True) -> dict:
    """Run on the checkout in both the plan and its independent recomputation."""
    files = set(paths)
    if preview and files.intersection((*READMES, "docs/guides/portable-applications.md")):
        files.update(READMES)
        # The published kit can lag the source VERSION. Both guides must name
        # the same tag and show the version that replaces the placeholder.
        releases = set()
        for name in READMES:
            prose, _ = _markdown(_local(root, name), strict=True)
            tags = [link.removeprefix(RELEASE + "tag/v") for link in _links(prose)
                    if link.startswith(RELEASE + "tag/v")]
            if len(tags) != 1 or not re.fullmatch(r"\d+\.\d+\.\d+(?:-[\w.-]+)?", tags[0]):
                raise ValueError(f"{name}: expected one published kit version")
            _require(prose, f"[v{tags[0]}]({RELEASE}tag/v{tags[0]})", f"`{tags[0]}`")
            releases.update(tags)
        if len(releases) != 1:
            raise ValueError("English and Chinese README kit versions differ")
    if files.intersection(SKILLS) or "AGENTS.md" in files and (root / ".agents/skills").exists():
        _check_skills(root)
        files.update(SKILLS)
        files.add("AGENTS.md")
    return check(root, sorted(files), preview=preview)
