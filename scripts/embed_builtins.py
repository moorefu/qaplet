#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile private factory declarations against existing Node identities."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from capabilities import CRYPTO_EXPORTS

ROOT = Path(__file__).resolve().parents[1]
# Positional native ABI. No service lookup is exposed to JS.
SERVICES = {"node:crypto": {"start": 0, "append": 2, "finish": 1}}
IMPORTS = {"node:buffer": "Buffer"}


def literal(data):
    """Emit UTF-8 as exact bytes. Fixed width octal avoids C escape ambiguity."""
    data.decode("utf-8")

    def escape(b):
        return chr(b) if 32 <= b < 127 and b not in (34, 63, 92) else "\\%03o" % b

    return "\n".join('  "' + "".join(map(escape, line)) + '"'
                     for line in data.splitlines(keepends=True) or [b""])


def ordered(factories, builtins):
    known = {b["id"]: b for b in builtins}
    ids, names = {}, set()
    for item in factories:
        for name in [item["id"], *item["aliases"]]:
            if name in names:
                raise ValueError("Duplicate builtin name: " + name)
            names.add(name)
        ids[item["id"]] = item
    done, result = set(), []

    def visit(key, stack):
        if key in stack:
            raise ValueError("Factory cycle: " + " -> ".join(stack + [key]))
        if key in done:
            return
        if key not in ids:
            if key in IMPORTS and known.get(key, {}).get("registered"):
                return
            raise ValueError("Missing dependency: " + " -> ".join(stack + [key]))
        item = ids[key]
        for dep in item["dependencies"]:
            visit(dep, stack + [key])
        done.add(key)
        result.append(item)

    for key in sorted(ids):
        visit(key, [])
    for item in result:
        key = item["id"]
        if key not in known or key not in SERVICES:
            raise ValueError("Unknown factory: " + key)
        if item["aliases"] != ([key[5:]] if known[key]["bare"] else []):
            raise ValueError("Alias drift: " + key)
        if item["bindings"] != list(SERVICES[key]):
            raise ValueError("Missing or undeclared binding: " + key)
        if item["dependencies"] != ["node:buffer"] or item["load"] != "after-buffer":
            raise ValueError("Unsupported initialization order: " + key)
    if set(ids) != set(SERVICES):
        raise ValueError("Missing factory: " + str(sorted(set(SERVICES) - set(ids))))
    return result


# This is a deliberately small grammar for the current trusted source, not
# an application parser or a security sandbox. Reject unfamiliar syntax.
TOKEN = re.compile(r"""//[^\r\n\u2028\u2029]*|'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*" """
                   r"""|\#[A-Za-z_]\w*|[A-Za-z_]\w*|=>|\.(?!\.)|[{}(),;:?=!|&]|\s+""", re.X)
INTRINSICS = {"Function", "String", "ArrayBuffer", "TypeError", "undefined"}
KEYWORDS = {"return", "class", "function", "const", "if", "typeof", "throw", "new", "this", "null"}


def check_references(key, body, params):
    """Check free names in simple block-scoped factories with plain parameters."""
    tokens, pos = [], 0
    while pos < len(body):
        match = TOKEN.match(body, pos)
        if not match:
            raise ValueError(f"{key}: unsupported syntax at byte {len(body[:pos].encode())}")
        token, pos = match[0], match.end()
        if not token.isspace() and not token.startswith("//"):
            tokens.append(token)
    def parameters_end(start):
        if tokens[start:start+1] != ["("]:
            return None
        end = start + 1
        while end < len(tokens) and (tokens[end].isidentifier() or tokens[end] == ","):
            end += 1
        return end if tokens[end:end+2] == [")", "{"] else None

    def enter_parameters(name, end):
        scopes.append(set(tokens[name+2:end:2]))
        return end + 1

    scopes = [set(params)]
    class_depth = None
    i = 0
    while i < len(tokens):
        word = tokens[i]
        prev = tokens[i-1] if i else ""
        # Only declarations and class methods introduce parameters. A call
        # followed by a new block may be separated by automatic semicolon insertion.
        method = (len(scopes) == class_depth and prev in {"{", "}", ";"}
                  and (word.isidentifier() or word.startswith("#")))
        if method and (end := parameters_end(i + 1)) is not None:
            i = enter_parameters(i, end)
        elif word == "this" and (class_depth is None or len(scopes) <= class_depth):
            raise ValueError(key + ": receiver outside an instance method")
        elif word == "{":
            scopes.append(set())
        elif word == "}":
            if len(scopes) == 1:
                raise ValueError(key + ": unexpected closing brace")
            if len(scopes) == class_depth:
                class_depth = None
            scopes.pop()
        elif word in ("function", "class", "const"):
            # Only statement declarations bind names in the surrounding block.
            # Names of class/function expressions are local to the expression.
            if prev not in {"{", ";", "}"} or len(scopes) == class_depth:
                raise ValueError(key + ": expected a statement declaration")
            if i+1 >= len(tokens) or not tokens[i+1].isidentifier():
                raise ValueError(key + ": expected a declaration")
            i += 1
            scopes[-1].add(tokens[i])
            if word == "class":
                if class_depth is not None:
                    raise ValueError(key + ": unsupported nested class")
                class_depth = len(scopes) + 1
            elif word == "function":
                end = parameters_end(i + 1)
                if end is None:
                    raise ValueError(key + ": expected plain parameters")
                i = enter_parameters(i, end)
        elif word.isidentifier() and prev != "." and word not in KEYWORDS | INTRINSICS:
            if not any(word in scope for scope in scopes):
                raise ValueError(f"{key}: undeclared factory reference {word}")
        i += 1
    if len(scopes) != 1:
        raise ValueError(key + ": unclosed factory block")



# Extension modules are eagerly captured after node:fs and node:buffer, only
# in the installer profile. No lookup by arbitrary module or service name.
INSTALLER = {
    "fs": ("fs", {"lock": 1, "unlock": 1, "syncDirectory": 1, "replace": 2,
                  "chmod": 2, "symlink": 2, "readlink": 1, "mkdtemp": 1}),
    "compression": ("codec", {"create": 3, "process": 4, "close": 1}),
    "archive": ("archive", {"walk": 11, "budget": 1, "cleanup": 3}),
}


def installer_header(root, specs, *, codec_only=False):
    if [s["id"] for s in specs] != ["qaplet:" + k for k in INSTALLER]:
        raise ValueError("Installer module order or identity drift")
    parts = ["/* Generated by scripts/embed_builtins.py. Do not edit. */"]
    factories = []
    for spec in specs:
        key = spec["id"]
        suffix, services = INSTALLER[key[7:]]
        if codec_only and suffix != "codec":
            continue
        stem = "install_" + suffix
        path = f"src/{stem}.js"
        params = spec["parameters"]
        names = spec["namedExports"]
        imports = {"fs": ["fs", "Buffer", "process", "resources"],
                   "codec": ["fs", "Buffer"], "archive": ["fs", "resources"]}[suffix]
        if (len(params) > 12 or len(params) != len(set(params)) or
                set(params) - set(imports) != services.keys() or
                [p for p in params if p in imports] != imports):
            raise ValueError("Unknown or missing installer service: " + key)
        source = (root / path).read_text(encoding="utf-8")
        factory = re.fullmatch(r"// SPDX-License-Identifier: MIT\n\(\(([^)]*)\)\s*=>\s*\{(.*)"
                               r"return\s*\{([^{}]*)\};\s*}\)\s*", source, re.S)
        def identifiers(value):
            return [word.strip() for word in value.split(",")]
        if (not factory or identifiers(factory[1]) != params or identifiers(factory[3]) != names
                or len(set(names)) != len(names) or not all(re.fullmatch(r"[a-zA-Z]\w*", n) for n in names)):
            raise ValueError("Installer factory signature or export drift: " + key)
        data = source.encode()
        parts.append(f"/* {path} | {len(data)} bytes | {hashlib.sha256(data).hexdigest()} */")
        parts.append(f"static const char {stem}_source[] =\n{literal(data)};")
        for binding in services:
            parts.append(f"extern JSValue {stem}_{binding}(JSContext *, JSValueConst, int, JSValueConst *);")
        parts.append(f"static const builtin_argument {stem}_args[] = {{")
        for param in params:
            fn = stem + "_" + param if param in services else "NULL"
            parts.append(f'  {{"{param}", {fn}, {services.get(param, 0 if param == "Buffer" else -1)}}},')
        parts.append("};")
        parts.append(f"static const char *const {stem}_exports[] = {{" + ", ".join(map(json.dumps, names)) + "};")
        parts.append(f'static const builtin_factory {stem}_factory = {{\n'
                     f'  "{key}", "<{key}>", {stem}_source, sizeof {stem}_source - 1,\n'
                     f'  {stem}_args, {len(params)}, {stem}_exports, {len(names)}\n}};')
        factories.append("&" + stem + "_factory")
    parts.append("static const builtin_factory *const installer_factories[] = {\n  " +
                 ", ".join(factories) + "\n};")
    return ("\n".join(parts) + "\n").encode()


def network_header(dest, root=ROOT):
    """Only the opt-in producer embeds the private network factories."""
    items = json.loads((root / 'src/builtins.json').read_bytes())['network']
    if [s['key'] for s in items] != ['dns', 'socket', 'compat', 'http', 'ws', 'desktop']:
        raise ValueError('Network factory order drift')
    parts = ['/* Generated by scripts/embed_builtins.py */']
    specs = json.loads((root / 'src/builtins.json').read_bytes())['installer']
    parts.extend(['#ifndef QAPLET_INSTALLER', installer_header(root, specs, codec_only=True).decode(), '#endif'])
    modules = []
    for index, item in enumerate(items):
        key = item['key']
        data = (root / f'src/network_{key}.js').read_text(encoding='utf8').encode()
        signature = re.search(r'^\s*\(function\s*\(([^)]*)\)', data.decode(), re.M)
        params = item['params']
        if not signature or [a.strip() for a in signature[1].split(',')] != params:
            raise ValueError('Network factory signature drift: ' + key)
        parts.append(f'static const char {key}_source[] =\n{literal(data)};')
        parts.append(f'static const builtin_argument {key}_args[] = {{')
        for name in params:
            kind = 0 if name in ('URL', 'Buffer', 'EventEmitter', 'entropy', 'defer', 'nonce') else -1
            parts.append(f'  {{"{name}", NULL, {kind}}},')
        parts.append('};')
        fields = list(item['modules'])
        if key == 'ws':
            fields.append('WebSocket')
        if key == 'http':
            fields.extend(['fetch', 'Headers', 'Request', 'Response', 'EventSource', 'MessageEvent'])
        parts.append(f'static const char *const {key}_fields[] = {{' +
                     ', '.join(map(json.dumps, fields)) + '};')
        parts.append(f'static const builtin_factory {key}_spec = {{\n'
                     f'  "{key}", "<qaplet:{key}>", {key}_source, sizeof {key}_source - 1,\n'
                     f'  {key}_args, {len(params)}, {key}_fields, {len(fields)}\n}};')
        for field, names in item['modules'].items():
            module = {'promises': 'dns/promises', 'strictAssert': 'assert/strict'}.get(field, field)
            parts.append(f'static const char *const {field}_names[] = {{' +
                         ', '.join(map(json.dumps, names)) + '};')
            identifier = 'qaplet:desktop' if key == 'desktop' else 'node:' + module
            modules.append(f'  {{"{identifier}", {index}, "{field}", {field}_names, {len(names)}}},')
    parts.extend(['static const network_module modules[] = {', *modules, '};'])
    dest.write_bytes(('\n'.join(parts) + '\n').encode())


def generate(check=False, root=ROOT):
    spec = json.loads((root / "src/builtins.json").read_bytes())
    matrix = json.loads((root / "compat/matrix.json").read_bytes())
    if spec["schema"] != 1:
        raise ValueError("Unknown factory schema")
    dest = root / "src/installer_source.h"
    generated = installer_header(root, spec["installer"])
    if check:
        if not dest.is_file() or dest.read_bytes() != generated:
            raise ValueError("Embedded installer source drift")
    else:
        dest.write_bytes(generated)
    for item in ordered(spec["factories"], matrix["builtins"]):
        key = item["id"]
        short = key[5:]
        if (item["source"] != f"src/node_{short}.js" or
                item["filename"] != f"<qaplet:node-{short}>" or
                item["namedExports"] != sorted(set(CRYPTO_EXPORTS) - {"default"})):
            raise ValueError("Factory source or export drift: " + key)
        # Preserve the original read_text() universal newline semantics.
        source = (root / item["source"]).read_text(encoding="utf-8")
        params = item["bindings"] + [IMPORTS[d] for d in item["dependencies"]]
        factory = re.match(r"\(\(([^)]*)\)\s*=>", source.removeprefix("// SPDX-License-Identifier: MIT\n"))
        if not factory or [p.strip() for p in factory[1].split(",")] != params:
            raise ValueError("Private factory signature mismatch: " + key)
        check_references(key, factory.string[factory.end():], params)
        data = source.encode()
        text = ("/* Generated by scripts/embed_builtins.py. Do not edit. */\n"
                f"/* {item['source']} | {len(data)} bytes | {hashlib.sha256(data).hexdigest()} */\n"
                f"static const char {short}_source[] =\n{literal(data)};\n")
        text += f"static const builtin_argument {short}_args[] = {{\n"
        for binding in item["bindings"]:
            text += f'  {{"{binding}", {binding}, {SERVICES[key][binding]}}},\n'
        for dep in item["dependencies"]:
            text += f'  {{"{IMPORTS[dep]}", NULL, 0}},\n'
        names = ", ".join(map(json.dumps, item["namedExports"]))
        text += ("};\n"
                 f"static const char *const {short}_exports[] = {{{names}}};\n"
                 f"static const builtin_factory {short}_factory = {{\n"
                 f'  "{key}", "{item["filename"]}", {short}_source, sizeof {short}_source - 1,\n'
                 f"  {short}_args, {len(params)}, {short}_exports, {len(item['namedExports'])}\n"
                 "};\n")
        dest = root / f"src/node_{short}_source.h"
        if check:
            if not dest.is_file() or dest.read_bytes() != text.encode():
                raise ValueError("Embedded source drift: " + key)
        else:
            dest.write_bytes(text.encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    generate(parser.parse_args().check)
