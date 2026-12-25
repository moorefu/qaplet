#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline, locked, RAM-only ARM64 full-system TCG guest transport."""
import argparse
import base64
import gzip
import hashlib
import json
import lzma
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shlex
import shutil
import stat
import struct
import sys
import tempfile
import time
import uuid

from build_ape import BuildError, identity, run
from evidence import read_json
from foundation import ROOT, host_facts, now, sha256
from nightly_toolchain import write_json
from startup import ci_facts
from guest_observation import ResourceSampler, kernel_observation

LOCK = ROOT / "guests/arm64.lock.json"


def checked(path, expected):
    if not path.is_file():
        raise BuildError("Missing locked guest input: " + str(path), "blocked")
    if path.stat().st_size != expected["size_bytes"] or sha256(path) != expected["sha256"]:
        raise BuildError("Guest input SHA-256/length mismatch: " + str(path))
    return {"path": str(path.resolve()), "sha256": expected["sha256"], "size_bytes": expected["size_bytes"]}


def verify(args, report, directory):
    lock = read_json(LOCK)
    profile = lock["profiles"][str(args.page_size)]
    report["guest_lock"] = identity(LOCK)
    selected = [*lock["common_packages"], *profile["packages"]]
    report["inputs"] = []
    # Check bytes before invoking any tool, writing a cache or doing network I/O.
    for name in [*lock["metadata"], *selected]:
        expected = lock["metadata"].get(name) or lock["packages"][name]
        report["inputs"].append(checked(args.cache / "inputs" / name, expected))
    if platform.system() != "Linux":
        raise BuildError("Guest input signature verification requires Ubuntu", "blocked")
    for name in ("noble-updates-InRelease",):
        run(report, directory, "signature", ["gpgv", "--keyring", args.keyring, args.cache / "inputs" / name], 30)
    release = (args.cache / "inputs/noble-updates-InRelease").read_text()
    index_name = "noble-updates-main-arm64-Packages.xz"
    meta = lock["metadata"][index_name]
    if not re.search(r"^ " + meta["sha256"] + r"\s+" + str(meta["size_bytes"]) + r" main/binary-arm64/Packages.xz$", release, re.M):
        raise BuildError("Locked Packages index is absent from verified Ubuntu InRelease")
    index = lzma.decompress((args.cache / "inputs" / index_name).read_bytes()).decode()
    paragraphs = [{line.split(": ", 1)[0]: line.split(": ", 1)[1] for line in paragraph.splitlines() if ": " in line and not line.startswith(" ")}
                  for paragraph in index.split("\n\n")]
    for name in selected:
        expected = lock["packages"][name]
        if not any(item.get("Filename") == expected["archive_path"] and item.get("SHA256") == expected["sha256"] and
                   item.get("Size") == str(expected["size_bytes"]) and item.get("Architecture") == "arm64" for item in paragraphs):
            raise BuildError("Package is absent from signed locked ARM64 index: " + name)
    report["signature_chain"] = {"signer_fingerprint": lock["signer_fingerprint"], "keyring": identity(args.keyring),
                                 "index": index_name, "status": "pass"}
    return lock, profile, selected


def fetch(args, report, directory):
    lock = read_json(LOCK)
    profile = lock["profiles"][str(args.page_size)]
    (args.cache / "inputs").mkdir(parents=True, exist_ok=True)
    for name in [*lock["metadata"], *lock["common_packages"], *profile["packages"]]:
        item = lock["metadata"].get(name) or lock["packages"][name]
        destination = args.cache / "inputs" / name
        if destination.exists():
            checked(destination, item)
            continue
        url = item.get("url") or lock["archive_base_url"] + item["archive_path"]
        part = destination.with_suffix(destination.suffix + ".part-" + report["report_id"])
        try:
            deadline = time.monotonic() + 190
            for attempt in range(1, 4):
                remaining = deadline - time.monotonic()
                if remaining <= 1:
                    raise BuildError("Locked guest download deadline exhausted: " + name)
                part.unlink(missing_ok=True)
                record, status, _ = run(report, directory, "fetch-" + name + "-attempt-" + str(attempt),
                    ["curl", "--fail", "--show-error", "--location", "--proto", "=https", "--tlsv1.2",
                     "--connect-timeout", "20", "--max-time", str(max(1, min(180, int(remaining - 1)))),
                     "--write-out", "%{http_code}", "--output", part, url], remaining, expected=None)
                if record["exit_code"] == 0 and not record["timed_out"]:
                    checked(part, item)
                    part.replace(destination)
                    break
                if record["timed_out"] or record["exit_code"] != 22 or status.strip() not in (
                        "408", "429", "500", "502", "503", "504") or attempt == 3:
                    raise BuildError("Locked guest download failed after " + str(attempt) + " attempt(s): " + name + "; see raw logs")
                time.sleep(min(1, max(0, deadline - time.monotonic())))
        finally:
            part.unlink(missing_ok=True)
    verify(args, report, directory)


def base_spec(page_size):
    """Only the selected kernel, package bytes and static newc recipe affect the cache key."""
    lock = read_json(LOCK)
    profile = lock["profiles"][str(page_size)]
    derived = read_json(LOCK.with_name("arm64-derived.lock.json"))
    kernel = derived["profiles"][str(page_size)]
    packages = {name: {k: lock["packages"][name][k] for k in ("sha256", "size_bytes")}
                for name in [*lock["common_packages"], *profile["packages"]]}
    if (derived["schema_version"] != 1 or derived["kind"] != "arm64-package-derived-identities"
            or derived["guest_lock_sha256"] != sha256(LOCK)
            or kernel["packages"] != {name: packages[name] for name in profile["packages"]}
            or kernel["kernel_release"] != profile["kernel_release"]
            or kernel["image_page_code"] != {4096: 1, 65536: 3}[page_size]
            or any(kernel[key] != profile[key] for key in ("image", "config") if key in profile)):
        raise BuildError("Guest base derivation differs from the locked ARM64 profile")
    return dict(kernel, format="newc-v1", arch="aarch64", page_size=page_size, packages=packages,
                rootfs_files=lock["rootfs_files"], rootfs=derived["base_cpio"])


def base_manifest(spec):
    return (json.dumps(spec, sort_keys=True, separators=(",", ":")) + "\n").encode()


def base_key(page_size):
    return hashlib.sha256(base_manifest(base_spec(page_size))).hexdigest()


def base_members(profile, lock):
    release = profile["kernel_release"]
    return {"compressed_kernel": Path(profile["packages"][0].removesuffix(".deb")) / "boot" / ("vmlinuz-" + release),
            "config": Path(profile["packages"][1].removesuffix(".deb")) / "usr/lib/linux" / release / "config",
            **{name: Path(item["package"].removesuffix(".deb")) / item["path"]
               for name, item in lock["rootfs_files"].items()}}


def legacy_tree(root, page_size):
    # Historical full unpack included Ubuntu symlinks. Bind their text and never follow them.
    records = {}
    for path in root.rglob("*"):
        if path.is_symlink():
            value = "link:" + os.readlink(path)
        elif path.is_dir():
            value = "directory"
        elif path.is_file() and path.stat().st_nlink == 1:
            value = sha256(path)
        else:
            raise BuildError("Unexpected historical guest base entry: " + str(path))
        records[path.relative_to(root).as_posix()] = value
    locked = read_json(LOCK.with_name("arm64-derived.lock.json"))["legacy_tree_sha256"]
    if hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest() != locked[str(page_size)]:
        raise BuildError("Historical guest base tree differs from the pinned extraction")


def verify_base(cache, page_size, *, legacy=False):
    """Recheck actual files against the repository, never against a restored manifest alone."""
    lock = read_json(LOCK)
    profile = lock["profiles"][str(page_size)]
    root = cache / "unpacked" / profile["id"]
    if not root.is_dir() or root.absolute() != root.resolve():
        raise BuildError("Missing or redirected guest base directory")
    spec = base_spec(page_size)
    members = base_members(profile, lock)
    binding, base = {}, b""
    if legacy:
        legacy_tree(root, page_size)
    else:
        expected = {root / path for path in [*members.values(), "Image", "base.cpio", "base.json"]}
        directories = {root / parent for path in members.values() for parent in path.parents}
        for path in root.rglob("*"):
            if path.is_symlink() or not (path in directories and path.is_dir() or
                                        path in expected and path.is_file() and path.stat().st_nlink == 1):
                raise BuildError("Unexpected guest base entry: " + str(path))
            expected.discard(path)
        if expected:
            raise BuildError("Incomplete guest base: " + str(sorted(expected)[0]))
        raw = base_manifest(spec)
        key = hashlib.sha256(raw).hexdigest()
        manifest = checked(root / "base.json", {"sha256": key, "size_bytes": len(raw)})
        with (root / "base.cpio").open("rb") as stream:
            base = stream.read(spec["rootfs"]["size_bytes"] + 1)
        if len(base) != spec["rootfs"]["size_bytes"] or hashlib.sha256(base).hexdigest() != spec["rootfs"]["sha256"]:
            raise BuildError("Guest base newc differs from the locked rootfs")
        binding.update(key=key, manifest=manifest, rootfs=dict(spec["rootfs"], path=str(root.resolve() / "base.cpio")))
    for name, path in members.items():
        if name in lock["rootfs_files"]:
            checked(root / path, lock["rootfs_files"][name])
        else:
            binding[name] = checked(root / path, spec[name])
    binding["kernel"] = checked(root / "Image", spec["image"])
    configuration = (root / members["config"]).read_text().splitlines()
    if "CONFIG_ARM64_" + ("64K" if page_size == 65536 else "4K") + "_PAGES=y" not in configuration:
        raise BuildError("Kernel config does not select requested ARM64 page size")
    with (root / "Image").open("rb") as stream:
        header = stream.read(64)
    if header[56:60] != b"ARM\x64" or (struct.unpack_from("<Q", header, 24)[0] >> 1) & 3 != spec["image_page_code"]:
        raise BuildError("Kernel Image header architecture/page flag mismatch")
    return binding, base


def prepare(args, report, directory, lock, profile, selected):
    if platform.system() != "Linux" or platform.freedesktop_os_release().get("ID") != "ubuntu":
        raise BuildError("Guest image assembly requires Ubuntu", "blocked")
    root = args.cache / "unpacked" / profile["id"]
    if root.absolute() != root.resolve():
        raise BuildError("Redirected guest base directory")
    members = base_members(profile, lock)

    def static_files(path):
        return {name: (stat.S_IFREG | 0o755, (path / members[name]).read_bytes()) for name in lock["rootfs_files"]}

    hit = root.exists()
    if not hit:
        root.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root.parent) as work:
            extracted = Path(work) / "extracted"
            stage = Path(work) / "unpacked" / profile["id"]
            for name in selected:
                target = extracted / name.removesuffix(".deb")
                target.mkdir(parents=True)
                run(report, directory, "unpack-" + name, ["dpkg-deb", "-x", args.cache / "inputs" / name, target], 60)
            for member in members.values():
                dest = stage / member
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(extracted / member, dest)
            source = (stage / members["compressed_kernel"]).read_bytes()
            (stage / "Image").write_bytes(gzip.decompress(source) if source[:2] == b"\x1f\x8b" else source)
            (stage / "base.cpio").write_bytes(cpio(static_files(stage), section="base"))
            (stage / "base.json").write_bytes(base_manifest(base_spec(args.page_size)))
            verify_base(Path(work), args.page_size)
            for path in stage.rglob("*"):
                if path.is_file():
                    path.chmod(0o444)
            try:
                stage.rename(root)
            except OSError:
                if not root.exists():
                    raise
    legacy = hit and not any((root / name).exists() for name in ("base.json", "base.cpio"))
    binding, base = verify_base(args.cache, args.page_size, legacy=legacy)
    report["base_cache"] = {"hit": hit, "legacy": legacy, "directory": str(root)}
    report["qemu"] = {"host_arch": report["host"]["execution_arch"], "guest_arch": "aarch64", "acceleration": "tcg,thread=single",
        "machine": lock["qemu"]["machine"], "cpu": lock["qemu"]["cpu"], "smp": 1, "memory_mib": 512,
        **{name: binding[name] for name in ("kernel", "compressed_kernel", "config")},
        "image_page_code": {4096: 1, 65536: 3}[args.page_size]}
    if not legacy:
        report["qemu"]["base"] = binding
    return root / "Image", static_files(root) if legacy else {}, base


LONG_LIFECYCLE_CASE = 'm3-lifecycle-1000'
LONG_LIFECYCLE_TIMEOUT = 3400
SDK_64K_WATCHDOG = 'sdk-64k'
SDK_64K_RUN_TIMEOUT = 2400
SDK_DEVELOPMENT_WATCHDOG = 'sdk-64k-development'
SDK_DEVELOPMENT_TIMEOUT = 600
SDK_DEVELOPMENT_COMMAND_TIMEOUT = 30
SDK_64K_CJS_CASE = 'qaplet-host.m3-cjs'
SDK_64K_CJS_TIMEOUT = 1800
SDK_64K_CJS_ARGV = ['/payload/ape-aarch64.elf', '/payload/qaplet-host.com', '--m3-cjs',
                   '/payload/sdk/modules/cjs-entry.cjs']


def command_timeout(item, default, *, long_lifecycle=False, sdk_64k=False):
    if long_lifecycle and sdk_64k:
        raise BuildError('Guest watchdog profiles are mutually exclusive')
    if sdk_64k and item['case_id'] == SDK_64K_CJS_CASE:
        value = item.get('timeout_seconds')
        if item['argv'] != SDK_64K_CJS_ARGV or type(value) is not int or value != SDK_64K_CJS_TIMEOUT:
            raise BuildError(f'64 KiB SDK command timeout requires the exact CJS Host invocation and {SDK_64K_CJS_TIMEOUT} seconds')
        return SDK_64K_CJS_TIMEOUT
    if long_lifecycle and item['case_id'] != LONG_LIFECYCLE_CASE:
        raise BuildError('Extended command timeout requires the M3 single lifecycle workload')
    maximum = LONG_LIFECYCLE_TIMEOUT if long_lifecycle else 300
    value = item.get('timeout_seconds', default)
    if type(value) is not int or not 1 <= value <= maximum:
        raise BuildError(f'Command timeout_seconds must be an integer in 1..{maximum}')
    return value


def manifest(args, path=None):
    data = read_json(path or args.manifest)
    if data.get("schema_version") != 1 or data.get("page_size") != args.page_size:
        raise BuildError("Manifest version/page size mismatch")
    if not isinstance(data.get("files"), list) or not data["files"] or not isinstance(data.get("commands"), list) or not data["commands"]:
        raise BuildError("Manifest requires nonempty files and commands")
    paths = set()
    for item in data["files"]:
        target = PurePosixPath(item["guest_path"])
        if not target.is_absolute() or target.parts[:2] != ("/", "payload") or ".." in target.parts or str(target) in paths or any(char in item["guest_path"] for char in "\\\r\n\0"):
            raise BuildError("Payload paths must be unique safe absolute /payload paths")
        paths.add(str(target))
        path = Path(item["path"]).resolve()
        if not path.is_file():
            raise BuildError("Missing payload: " + str(path), "blocked")
        if not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) or sha256(path) != item["sha256"]:
            raise BuildError("Payload SHA-256 mismatch: " + str(path))
        item.update(path=str(path), size_bytes=path.stat().st_size)
    long_lifecycle = getattr(args, 'long_lifecycle', False)
    sdk_64k = getattr(args, 'sdk_64k', False)
    if long_lifecycle and len(data['commands']) != 1:
        raise BuildError('Extended command timeout requires exactly one lifecycle command')
    cases = set()
    for item in data["commands"]:
        case = item["case_id"]
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", case) or case in cases:
            raise BuildError("Command case IDs must be unique safe identifiers")
        cases.add(case)
        argv = item["argv"]
        if not isinstance(argv, list) or not argv or any(not isinstance(arg, str) or "\x00" in arg for arg in argv) or argv[0] not in paths:
            raise BuildError("Command requires string argv and a supplied executable")
        if type(item.get("expected_exit_code")) is not int or not 0 <= item["expected_exit_code"] <= 255:
            raise BuildError("Command expected_exit_code must be 0..255")
        command_timeout(item, 60, long_lifecycle=long_lifecycle, sdk_64k=sdk_64k)
        for key in ("expected_stdout", "expected_stderr", "stderr_contains"):
            if key in item and not isinstance(item[key], str):
                raise BuildError("Optional output assertions must be strings")
    if sdk_64k and SDK_64K_CJS_CASE not in cases:
        raise BuildError('64 KiB SDK watchdog requires the CJS Host command')
    if "sdk_development_plan_id" in data:
        if (sdk_64k or long_lifecycle or args.operation != "run" or args.page_size != 65536
                or args.timeout != SDK_DEVELOPMENT_TIMEOUT or args.command_timeout != SDK_DEVELOPMENT_COMMAND_TIMEOUT
                or not re.fullmatch(r"[0-9a-f]{64}", data["sdk_development_plan_id"] or "")
                or any("timeout_seconds" in command for command in data["commands"])
                or SDK_64K_CJS_CASE in cases):
            raise BuildError("Development SDK requires the short 64 KiB watchdog and a tier plan")
    return data


def merge_manifests(args, report):
    output = args.manifest.resolve()
    files, commands, sources = {}, {}, []
    for path in args.input_manifest:
        if path.resolve() == output:
            raise BuildError("Combined manifest may not overwrite an input manifest")
        data = manifest(args, path)
        sources.append(identity(path))
        for item in data["files"]:
            key = item["guest_path"]
            if key in files and (files[key]["sha256"], files[key]["size_bytes"]) != (item["sha256"], item["size_bytes"]):
                raise BuildError("Conflicting guest payload bytes: " + key)
            files.setdefault(key, item)
        for item in data["commands"]:
            if item["case_id"] in commands:
                raise BuildError("Duplicate guest command case ID: " + item["case_id"])
            commands[item["case_id"]] = item
    combined = {"schema_version": 1, "page_size": args.page_size, "files": list(files.values()),
                "commands": list(commands.values()), "input_manifests": sources}
    write_json(output, combined)
    report.update(manifest=identity(output), input_manifests=sources,
                  payload_count=len(files), command_count=len(commands))


def cpio(files, *, section="full"):
    """Preserve historical single archives. New boots append a gzip newc to the raw locked base."""
    if section not in ("full", "base", "overlay"):
        raise BuildError("Unknown guest archive section")
    archive = bytearray()
    inode = 0
    def add(name, mode, payload=b"", major=0, minor=0):
        nonlocal inode
        inode += 1
        name = name.encode() + b"\0"
        values = [inode, mode, 0, 0, 1, 0, len(payload), 0, 0, major, minor, len(name), 0]
        archive.extend(b"070701" + "".join(f"{v:08x}" for v in values).encode() + name)
        archive.extend(b"\0" * (-len(archive) % 4))
        archive.extend(payload)
        archive.extend(b"\0" * (-len(archive) % 4))
    directories = {"bin", "sbin", "usr/bin", "lib/aarch64-linux-gnu", "proc", "sys", "dev", "dev/pts", "tmp", "etc", "payload"}
    if section == "overlay":
        directories.clear()
        if "init" not in files or any(name != "init" and (not name.startswith("payload/")
                or ".." in PurePosixPath(name).parts or str(PurePosixPath(name)) != name) for name in files):
            raise BuildError("Only init and payload files may enter a guest overlay")
    for name in files:
        directories.update(str(parent) for parent in PurePosixPath(name).parents if str(parent) != ".")
    if section == "overlay":
        directories.discard("payload")
    for name in sorted(directories):
        add(name, stat.S_IFDIR | 0o755)
    for name, (mode, content) in sorted(files.items()):
        add(name, mode, content)
    if section != "overlay":
        add("bin/sh", stat.S_IFLNK | 0o777, b"busybox")
        for applet in ("dd", "gzip", "uname", "mkdir", "chmod", "rm", "cat", "tail", "od", "cp", "mv", "sed"):
            add("bin/" + applet, stat.S_IFLNK | 0o777, b"busybox")
        add("dev/ptmx", stat.S_IFLNK | 0o777, b"pts/ptmx")
        add("dev/console", stat.S_IFCHR | 0o600, major=5, minor=1)
        add("dev/null", stat.S_IFCHR | 0o666, major=1, minor=3)
    add("TRAILER!!!", 0)
    archive.extend(b"\0" * (-len(archive) % 512))
    return bytes(archive) if section == "base" else gzip.compress(bytes(archive), mtime=0)


def elapsed_guest_centiseconds(endpoints):
    """Decode the kernel's two monotonic uptime samples without rounding."""
    if not re.fullmatch(r'[0-9]+\.[0-9]{2} [0-9]+\.[0-9]{2}', endpoints):
        raise ValueError("Malformed guest command uptime")
    start, finish = (int(sample.replace(".", "")) for sample in endpoints.split())
    if finish < start:
        raise ValueError("Guest command uptime is reversed")
    return finish - start


def init_script(data, token, timeout, *, long_lifecycle=False, sdk_64k=False):
    lines = ["#!/bin/sh", "export PATH=/bin:/usr/bin:/sbin", "export TMPDIR=/tmp", "export HOME=/tmp", "export LC_ALL=C", "export TZ=UTC",
             "/bin/busybox mount -t proc proc /proc", "/bin/busybox mount -t sysfs sysfs /sys", "/bin/busybox mount -t devtmpfs devtmpfs /dev",
             "/bin/busybox mkdir -p /dev/pts", "/bin/busybox mount -t devpts -o newinstance,ptmxmode=0666,mode=0620 devpts /dev/pts",
             "/bin/busybox ln -sf pts/ptmx /dev/ptmx", "/bin/busybox ip link set lo up",
             "/bin/busybox date -u -s " + shlex.quote(now()[:19].replace("T", " ")) + " >/dev/null",
             'test "$(/bin/busybox cat /sys/class/virtio-ports/vport0p1/name)" = org.qaplet.evidence || { /bin/busybox poweroff -f; exit 1; }',
             ': >/tmp/qaplet-evidence || { /bin/busybox poweroff -f; exit 1; }',
             "qaplet_record() {",
             # Evaluate each record once. The RAM journal is authoritative;
             # the console remains a diagnostic mirror with its original bytes.
             '  printf \'%s\\n\' "$1" >>/tmp/qaplet-evidence || { /bin/busybox poweroff -f; exit 1; }',
             '  printf \'%s\\n\' "$1"',
             "}"]
    def emit(kind, expression):
        lines.append("qaplet_record " + shlex.quote(token + " " + kind + " ") + expression)
    if sdk_64k:
        if "sdk_development_plan_id" in data:
            # The booted /init digest in the sealed journal also binds the plan.
            lines.append("# SDK development plan " + data["sdk_development_plan_id"])
        lines += ["qaplet_read_uptime() {",
                  '  read -r uptime idle </proc/uptime || { /bin/busybox poweroff -f; exit 1; }',
                  "}"]
        emit("INIT_SHA256", '"$(/bin/busybox sha256sum /init | /bin/busybox cut -d \' \' -f 1)"')
    for key, command in (("os", "/bin/busybox uname -s"), ("architecture", "/bin/busybox uname -m"),
                         ("kernel", "/bin/busybox uname -r"), ("page_size", "/usr/bin/getconf PAGESIZE"),
                         ("page_size_alias", "/usr/bin/getconf PAGE_SIZE"),
                         ("smaps_kib", "/bin/busybox awk '/KernelPageSize/ {print $2; exit}' /proc/self/smaps")):
        emit("FACT " + key, '"$(' + command + ')"')
    for item in data["files"]:
        emit("HASH " + item["guest_path"], '"$(/bin/busybox sha256sum ' + shlex.quote(item["guest_path"]) + " | /bin/busybox cut -d ' ' -f 1)\"")
    lines += ['test "$(/bin/busybox uname -m)" = aarch64 || /bin/busybox poweroff -f',
              'test "$(/usr/bin/getconf PAGESIZE)" = ' + str(data["page_size"]) + ' || /bin/busybox poweroff -f']
    for index, item in enumerate(data["commands"]):
        prefix = "CASE " + item["case_id"]
        # Every shell/header control must extract its own embedded loader;
        # a previous successful payload may not mask another payload's bytes.
        temporary = "/tmp/command-" + item["case_id"]
        lines += ["/bin/busybox mkdir -p " + shlex.quote(temporary), "export TMPDIR=" + shlex.quote(temporary),
                  "export HOME=" + shlex.quote(temporary)]
        emit(prefix + " CWD", '"$(/bin/busybox pwd)"')
        emit(prefix + " START", '"$(/bin/busybox date -u +%Y-%m-%dT%H:%M:%SZ)"')
        deadline = command_timeout(item, timeout, long_lifecycle=long_lifecycle, sdk_64k=sdk_64k)
        if sdk_64k:
            # Keep the live START marker outside the measured interval.
            lines += ["qaplet_read_uptime", "started_uptime=$uptime"]
        lines.append("/bin/busybox timeout -s KILL " + str(deadline) + " " + shlex.join(item["argv"]) + " >/tmp/stdout 2>/tmp/stderr")
        lines.append("rc=$?")
        if sdk_64k:
            lines += ["qaplet_read_uptime", 'finished_at=$(/bin/busybox date -u +%Y-%m-%dT%H:%M:%SZ)']
            emit(prefix + " UPTIME", '"$started_uptime $uptime"')
        emit(prefix + " EXIT", '"$rc"')
        emit(prefix + " STDOUT", '"$(/bin/busybox base64 /tmp/stdout | /bin/busybox tr -d \'\\n\')"')
        emit(prefix + " STDERR", '"$(/bin/busybox base64 /tmp/stderr | /bin/busybox tr -d \'\\n\')"')
        emit(prefix + " END", '"$finished_at"' if sdk_64k else '"$(/bin/busybox date -u +%Y-%m-%dT%H:%M:%SZ)"')
    for item in data["files"]:
        emit("HASH_AFTER " + item["guest_path"], '"$(/bin/busybox sha256sum ' + shlex.quote(item["guest_path"]) + " | /bin/busybox cut -d ' ' -f 1)\"")
    emit("DONE", "")
    # Open the evidence port only after payload execution. No evidence FD is
    # inherited by a product process and its stdin/stdout/stderr stay unchanged.
    lines += ['journal_size=$(/bin/busybox wc -c </tmp/qaplet-evidence)',
              'journal_sha=$(/bin/busybox sha256sum /tmp/qaplet-evidence)',
              'journal_sha=${journal_sha%% *}',
              '{ /bin/busybox cat /tmp/qaplet-evidence && printf \'%s JOURNAL %s %s\\n\' ' + shlex.quote(token) + ' "$journal_size" "$journal_sha"; } >/dev/vport0p1',
              'test "$?" = 0 || { /bin/busybox poweroff -f; exit 1; }']
    lines.append("/bin/busybox poweroff -f")
    return ("\n".join(lines) + "\n").encode()


def protocol_stream(qemu, token, read, *, sdk_64k=False):
    """Read a complete guest-created journal, or the strict legacy console."""
    protocol = qemu.get("protocol")
    if protocol is None:
        if sdk_64k:
            raise ValueError("64 KiB SDK guest requires a sealed journal for the booted /init")
        return read(qemu["serial_log"]).decode("utf-8", "replace")
    if (set(protocol) != {"version", "transport", "device", "name", "log"} or
            protocol["version"] != 2 or protocol["transport"] != "virtio-serial-journal" or
            protocol["device"] != "/dev/vport0p1" or protocol["name"] != "org.qaplet.evidence"):
        raise ValueError("Unsupported guest evidence protocol")
    raw = read(protocol["log"])
    body, separator, footer = raw.rpartition((token + " JOURNAL ").encode("ascii"))
    if not separator or not re.fullmatch(rb"[0-9]+ [0-9a-f]{64}\n", footer):
        raise ValueError("Missing complete guest journal seal")
    size, digest = footer.rstrip(b"\n").split(b" ")
    if len(body) != int(size) or hashlib.sha256(body).hexdigest().encode("ascii") != digest:
        raise ValueError("Guest journal SHA-256/length mismatch")
    records = body.splitlines()
    if not body.endswith(b"\n") or any(not line.startswith((token + " ").encode("ascii")) for line in records):
        raise ValueError("Malformed guest journal record")
    if sdk_64k:
        prefix = (token + " INIT_SHA256 ").encode("ascii")
        expected = prefix + qemu["init"]["sha256"].encode("ascii")
        if records[0] != expected or any(line.startswith(prefix) for line in records[1:]):
            raise ValueError("64 KiB SDK guest journal must bind the booted /init to its sidecar exactly once")
        body = body.partition(b"\n")[2]
    return body.decode("utf-8")


def execute(args, report, directory):
    data = manifest(args)  # Reject changed payloads before touching guest inputs.
    long_lifecycle = getattr(args, 'long_lifecycle', False)
    sdk_64k = getattr(args, 'sdk_64k', False)
    if long_lifecycle:
        report['watchdog_scope'] = LONG_LIFECYCLE_CASE
    if sdk_64k:
        report['watchdog_scope'] = SDK_64K_WATCHDOG
    if "sdk_development_plan_id" in data:
        sdk_64k = True  # Keep SDK clock, sealed /init and per-command uptime evidence.
        report.update(watchdog_scope=SDK_DEVELOPMENT_WATCHDOG, plan_id=data["sdk_development_plan_id"])
    report["manifest"] = identity(args.manifest)
    report["files"] = data["files"]
    lock, profile, selected = verify(args, report, directory)
    image, files, base = prepare(args, report, directory, lock, profile, selected)
    token = "QAPLET_" + report["report_id"].replace("-", "")
    for item in data["files"]:
        files[item["guest_path"].lstrip("/")] = (stat.S_IFREG | 0o755, Path(item["path"]).read_bytes())
    files["init"] = (stat.S_IFREG | 0o755, init_script(data, token, args.command_timeout, long_lifecycle=long_lifecycle, sdk_64k=sdk_64k))
    work = args.cache / "build" / report["report_id"]
    work.mkdir(parents=True)
    initrd = work / "initramfs.cpio.gz"
    initrd.write_bytes(base + cpio(files, section="overlay") if base else cpio(files))
    (directory / "init").write_bytes(files["init"][1])
    report["qemu"]["rootfs"] = identity(initrd)
    report["qemu"]["init"] = identity(directory / "init")
    if not shutil.which(args.qemu):
        raise BuildError("Full-system qemu-system-aarch64 executable is missing", "blocked")
    _, version, _ = run(report, directory, "qemu-version", [args.qemu, "--version"], 10)
    found = re.search(r"QEMU emulator version (\d+\.\d+\.\d+)", version)
    if not found or found[1] != lock["qemu"]["version"]:
        raise BuildError("QEMU version differs from locked " + lock["qemu"]["version"], "blocked")
    report["qemu"]["version"] = version.strip()
    executable = shutil.which(args.qemu)
    report["qemu"]["executable"] = identity(Path(executable))
    journal = directory / "qemu-evidence.log"
    report["qemu"]["protocol"] = {"version": 2, "transport": "virtio-serial-journal",
        "device": "/dev/vport0p1", "name": "org.qaplet.evidence", "log": {"path": str(journal)}}
    argv = [args.qemu, "-machine", lock["qemu"]["machine"], "-cpu", lock["qemu"]["cpu"],
            "-accel", "tcg,thread=single", "-smp", "1", "-m", "512M", "-display", "none", "-serial", "stdio",
            "-monitor", "none", "-nic", "none", "-no-reboot", "-kernel", image, "-initrd", initrd,
            "-append", "console=ttyAMA0 rdinit=/init panic=-1",
            "-chardev", "file,id=qaplet-evidence,path=" + str(journal).replace(",", ",,"),
            "-device", "virtio-serial-device", "-device", "virtserialport,chardev=qaplet-evidence,name=org.qaplet.evidence"]
    sampler = ResourceSampler(directory, args.qemu, min(args.timeout, 900))
    try:
        with sampler:
            if sdk_64k:
                started_ns = time.monotonic_ns()
            executed, serial, errors = run(report, directory, "qemu-serial", argv, args.timeout, expected=None)
            if sdk_64k:
                finished_ns = time.monotonic_ns()
                executed["elapsed_seconds"] = (finished_ns - started_ns) / 1_000_000_000
                clock = directory / "qemu-clock.json"
                write_json(clock, {"report_id": report["report_id"], "started_at": executed["started_at"],
                                   "finished_at": executed["finished_at"], "started_monotonic_ns": started_ns,
                                   "finished_monotonic_ns": finished_ns})
                report["qemu"]["clock"] = identity(clock)
    finally:
        report['resource_observation'] = sampler.summary()
        if long_lifecycle or sdk_64k:
            report['resource_observation']['scope_limit_seconds'] = min(args.timeout, 900)
        report['kernel_observation'] = kernel_observation((directory / 'qemu-serial.stdout.log', directory / 'qemu-evidence.log'))
    report["cleanup"] = {"qemu_exited": executed["exit_code"] is not None, "timed_out": executed["timed_out"],
                         "process_group_cleanup": "foundation.command terminates the QEMU process group on timeout",
                         "ram_only": True, "disks": [], "network": "none", "host_global_changes": False}
    report["qemu"]["serial_log"] = identity(Path(executed["stdout_log"]))
    report["qemu"]["stderr_log"] = identity(Path(executed["stderr_log"]))
    if journal.is_file():
        report["qemu"]["protocol"]["log"] = identity(journal)
    if executed["timed_out"]:
        raise BuildError("Full-system guest deadline exceeded; QEMU process group terminated and raw serial retained")
    serial = protocol_stream(report["qemu"], token, lambda entry: Path(entry["path"]).read_bytes(), sdk_64k=sdk_64k)
    rows = [line.rstrip("\r").split(" ", 2)[1:] for line in serial.splitlines() if line.startswith(token + " ")]
    facts, hashes, hashes_after, records = {}, {}, {}, {}
    done = 0
    for kind, value in rows:
        if kind == "FACT":
            key, content = value.split(" ", 1)
            if key in facts:
                raise BuildError("Duplicate guest fact")
            facts[key] = int(content) if key in ("page_size", "page_size_alias", "smaps_kib") else content
        elif kind in ("HASH", "HASH_AFTER"):
            key, content = value.rsplit(" ", 1)
            destination = hashes if kind == "HASH" else hashes_after
            if key in destination:
                raise BuildError("Duplicate guest payload hash")
            destination[key] = content
        elif kind == "CASE":
            case, key, content = value.split(" ", 2)
            record = records.setdefault(case, {})
            if key in record:
                raise BuildError("Duplicate guest command field")
            record[key] = content
        elif kind == "DONE":
            done += 1
        else:
            raise BuildError("Unknown guest protocol record")
    report["guest"] = {**facts, "execution_mode": "emulated-system", "file_sha256": hashes, "file_sha256_after": hashes_after,
                       "clock": "Isolated guest UTC seeded from host immediately before boot; host command brackets preserved"}
    if facts.get("os") != "Linux" or facts.get("architecture") != "aarch64" or facts.get("page_size") != args.page_size or facts.get("page_size_alias") != args.page_size or facts.get("smaps_kib") != args.page_size // 1024 or facts.get("kernel") != profile["kernel_release"]:
        raise BuildError("Guest actual OS/architecture/kernel/page size does not match locked target")
    if hashes != {item["guest_path"]: item["sha256"] for item in data["files"]}:
        raise BuildError("Guest transferred payload SHA-256 differs from original files")
    if hashes_after != hashes:
        raise BuildError("Guest payload bytes changed during execution")
    fields = {"CWD", "START", "END", "EXIT", "STDOUT", "STDERR"}
    if sdk_64k:
        fields.add("UPTIME")
    for item in data["commands"]:
        raw = records.get(item["case_id"], {})
        if set(raw) != fields:
            raise BuildError("Missing complete guest execution: " + item["case_id"])
        stdout = base64.b64decode(raw["STDOUT"], validate=True)
        stderr = base64.b64decode(raw["STDERR"], validate=True)
        out = directory / (item["case_id"] + ".stdout.log")
        err = directory / (item["case_id"] + ".stderr.log")
        out.write_bytes(stdout)
        err.write_bytes(stderr)
        code = int(raw["EXIT"])
        deadline = command_timeout(item, args.command_timeout, long_lifecycle=long_lifecycle, sdk_64k=sdk_64k)
        timing = {}
        if sdk_64k:
            timing["elapsed_centiseconds"] = elapsed_guest_centiseconds(raw["UPTIME"])
        within_deadline = timing.get("elapsed_centiseconds", 0) <= deadline * 100
        passed = code == item["expected_exit_code"] and code != 137 and within_deadline
        text_out, text_err = stdout.decode("utf-8", "replace"), stderr.decode("utf-8", "replace")
        passed = passed and ("expected_stdout" not in item or text_out == item["expected_stdout"])
        passed = passed and ("expected_stderr" not in item or text_err == item["expected_stderr"])
        passed = passed and ("stderr_contains" not in item or item["stderr_contains"] in text_err)
        report["cases"].append({"case_id": item["case_id"], "status": "pass" if passed else "fail", "argv": item["argv"],
            "cwd": raw["CWD"],
            "started_at": raw["START"], "finished_at": raw["END"],
            "timeout_seconds": deadline, **timing,
            "guest_temporary_directory": "/tmp/command-" + item["case_id"],
            "expected": {key: value for key, value in item.items() if key.startswith("expected_") or key == "stderr_contains"}, "exit_code": code,
            "actual": {"stdout": text_out, "stderr": text_err, "exit_code": code},
            "stdout_log": identity(out), "stderr_log": identity(err), "serial_log": report["qemu"]["serial_log"],
            "protocol_log": report["qemu"]["protocol"]["log"],
            "reason": ("Actual full-system guest command and returned raw bytes" if within_deadline
                       else "SDK guest command exceeded deadline: " + item["case_id"])})
    # A successful shell fragment cannot turn a kernel timeout/panic into green.
    if executed["exit_code"] != 0 or executed["timed_out"] or done != 1 or set(records) != {item["case_id"] for item in data["commands"]}:
        raise BuildError("Full-system guest did not complete cleanly; see serial log")
    for case in report["cases"]:
        if case.get("elapsed_centiseconds", 0) > case["timeout_seconds"] * 100:
            raise BuildError(case["reason"])
    if any(case["status"] != "pass" for case in report["cases"]):
        raise BuildError("Guest command failed expected exit contract")
    # Recheck every original byte after execution; the transport never patches APEs.
    manifest(args)
    verify(args, report, directory)
    if base and verify_base(args.cache, args.page_size)[0] != report["qemu"]["base"]:
        raise BuildError("Guest base changed during execution")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("verify", "fetch", "prepare", "merge-manifests", "run"))
    parser.add_argument("--cache", type=Path, default=ROOT / ".cache/guests")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--input-manifest", type=Path, action="append", default=[])
    parser.add_argument("--page-size", type=int, choices=(4096, 65536), default=65536)
    parser.add_argument("--qemu", default="qemu-system-aarch64")
    parser.add_argument("--keyring", type=Path, default=Path("/usr/share/keyrings/ubuntu-archive-keyring.gpg"))
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--command-timeout", type=int, default=30)
    watchdog = parser.add_mutually_exclusive_group()
    watchdog.add_argument('--long-lifecycle', action='store_true', help='Allow one explicit extended M3 lifecycle watchdog')
    watchdog.add_argument('--sdk-64k', action='store_true', help='Use the fixed watchdog for the 64 KiB SDK suite')
    args = parser.parse_args()
    if args.operation == "run" and not args.manifest:
        parser.error("run requires --manifest")
    if args.operation == "merge-manifests" and (not args.manifest or not args.input_manifest):
        parser.error("merge-manifests requires --input-manifest and output --manifest")
    if args.manifest and args.manifest.resolve() == args.report.resolve():
        parser.error("manifest and report paths must be distinct")
    if args.long_lifecycle and (args.operation != 'run' or args.page_size != 65536 or args.timeout <= LONG_LIFECYCLE_TIMEOUT):
        parser.error('The extended M3 lifecycle watchdog requires a 64 KiB run and outer timeout over 3400 seconds')
    if args.sdk_64k and (args.operation != 'run' or args.page_size != 65536 or
                        args.timeout != SDK_64K_RUN_TIMEOUT or args.command_timeout != 60):
        parser.error(f'The SDK watchdog requires a 64 KiB run, --timeout {SDK_64K_RUN_TIMEOUT} and --command-timeout 60')
    outer_limit = 3600 if args.long_lifecycle else 900
    if args.sdk_64k:
        outer_limit = SDK_64K_RUN_TIMEOUT
    if not 1 <= args.timeout <= outer_limit or not 1 <= args.command_timeout <= 60:
        parser.error(f'timeout must be 1..{outer_limit} and command-timeout 1..60')
    args.cache, args.report = args.cache.resolve(), args.report.resolve()
    directory = args.report.parent / "evidence" / str(uuid.uuid4())
    directory.mkdir(parents=True)
    report = {"schema_version": 1, "report_kind": "arm64-guest" if args.operation == "run" else "arm64-guest-inputs", "report_id": directory.name, "started_at": now(),
              "finished_at": None, "status": "not_run", "reason": "", "host": host_facts(), "guest": None, "qemu": None,
              "cases": [], "commands": [], "files": [], "inputs": [], "cleanup": None,
              "ci": ci_facts(),
              "source": {"runner": identity(Path(__file__)), "lock": identity(LOCK),
                         "resource_observer": identity(ROOT / 'scripts/guest_observation.py')}}
    try:
        if args.operation == "run":
            execute(args, report, directory)
        elif args.operation == "merge-manifests":
            merge_manifests(args, report)
        elif args.operation == "prepare":
            lock, profile, selected = verify(args, report, directory)
            prepare(args, report, directory, lock, profile, selected)
        elif args.operation == "fetch":
            fetch(args, report, directory)
        else:
            verify(args, report, directory)
        report.update(status="pass", reason="Locked guest " + args.operation + " completed; no physical hardware/performance claim")
    except BuildError as error:
        report.update(status=error.status, reason=str(error))
    except (OSError, ValueError, KeyError, TypeError, struct.error, lzma.LZMAError) as error:
        report.update(status="fail", reason=str(error))
    report["finished_at"] = now()
    write_json(args.report, report)
    print(json.dumps({"status": report["status"], "reason": report["reason"], "report": str(args.report)}))
    return {"pass": 0, "fail": 1, "blocked": 2}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
