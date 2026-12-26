#!/usr/bin/env python3
"""Controlled QEMU boundary fixture, never evidence of actual guest execution."""
import gzip
import hashlib
import os
from pathlib import Path
import re
import sys


if "--version" in sys.argv:
    print("QEMU emulator version 6.2.0")
    sys.exit(0)

archive = Path(sys.argv[sys.argv.index("-initrd") + 1]).read_bytes()
# The kernel also accepts a raw newc base followed by the compressed job overlay.
split = archive.startswith(b"070701")
if not split:
    archive = gzip.decompress(archive)
offset = 0
files = {}
while True:
    header = archive[offset:offset + 110]
    size, namesize = int(header[54:62], 16), int(header[94:102], 16)
    name = archive[offset + 110:offset + 110 + namesize - 1].decode("utf-8")
    offset = (offset + 110 + namesize + 3) & ~3
    if int(header[14:22], 16) & 0o170000 == 0o100000:
        files[name] = archive[offset:offset + size]
    offset = (offset + size + 3) & ~3
    if name == "TRAILER!!!":
        if not split:
            break
        archive = gzip.decompress(archive[(offset + 511) & ~511:])
        offset = 0
        split = False
token = re.search(rb"QAPLET_[0-9a-f]{32}", files["init"])[0].decode("ascii")
body = "".join(token + " " + line + "\n" for line in (
    "FACT os Linux", "FACT architecture aarch64", "FACT kernel 6.8.0-147-generic-64k",
    "FACT page_size 65536", "FACT page_size_alias 65536", "FACT smaps_kib 64",
    "HASH /payload/probe " + hashlib.sha256(files["payload/probe"]).hexdigest(),
    "CASE probe CWD /", "CASE probe START 2026-11-03T10:55:26Z", "CASE probe EXIT 7",
    "CASE probe STDOUT Zml4dHVyZQo=", "CASE probe STDERR ", "CASE probe END 2026-11-03T10:55:26Z",
    "HASH_AFTER /payload/probe " + hashlib.sha256(files["payload/probe"]).hexdigest(), "DONE "))
mode = os.environ.get("QAPLET_TRANSPORT_FIXTURE", "console-loss")
if mode in ("sdk-late-success", "sdk-valid", "sdk-overlap"):
    sdk_payloads = sorted((name, content) for name, content in files.items()
                          if name.startswith("payload/") and name != "payload/probe")
    body = token + " INIT_SHA256 " + hashlib.sha256(files["init"]).hexdigest() + "\n" + body
    for name, content in sdk_payloads:
        digest = hashlib.sha256(content).hexdigest()
        for record in ("HASH", "HASH_AFTER"):
            boundary = token + " " + record + " /payload/probe "
            body = body.replace(boundary, f"{token} {record} /{name} {digest}\n" + boundary)
    # The combined SDK and standalone deadline fixtures order their commands differently.
    prefix = body[:body.index(token + " CASE probe CWD")]
    suffix = body[body.index(token + " HASH_AFTER"):]
    cases = re.findall(r"CASE ([\w.-]+) CWD ", files["init"].decode("utf-8"))
    records = []
    for index, case in enumerate(cases):
        start = 10 if mode == "sdk-overlap" else 10 + 2 * index
        late = case == "probe" and mode == "sdk-late-success"
        end = f"{start + 1}.01" if late else f"{start}.25"
        stamp = f"2026-11-03T10:55:{26 + 2 * index}Z"
        for value in ("CWD /", "START " + stamp, f"UPTIME {start}.00 {end}",
                      "EXIT 7" if case == "probe" else "EXIT 0",
                      "STDOUT Zml4dHVyZQo=" if case == "probe" else "STDOUT ", "STDERR ", "END " + stamp):
            records.append(f"{token} CASE {case} {value}\n")
    body = prefix + "".join(records) + suffix
console = "\n".join(line for line in body.splitlines() if " CASE probe START " not in line) + "\n"
if mode == "missing-channel":
    console = body
sys.stdout.write(console)
if "-chardev" in sys.argv and mode != "missing-channel":
    option = sys.argv[sys.argv.index("-chardev") + 1]
    target = Path(option.split("path=", 1)[1].split(",", 1)[0])
    if mode == "missing-start":
        body = console
    elif mode == "duplicate-start":
        body += token + " CASE probe START 2026-11-03T10:55:26Z\n"
    elif mode == "missing-done":
        body = body.replace(token + " DONE \n", "")
    elif mode == "false-success":
        body = body.replace("CASE probe EXIT 7", "CASE probe EXIT 0")
    raw = body.encode("ascii")
    footer = token + " JOURNAL " + str(len(raw)) + " " + hashlib.sha256(raw).hexdigest() + "\n"
    if mode == "bad-footer":
        footer = footer.replace(hashlib.sha256(raw).hexdigest(), "0" * 64)
    target.write_bytes(raw + footer.encode("ascii"))
sys.exit(9 if mode == "qemu-fail" else 0)
