#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and verify the single loader bundle consumed by native CI jobs.

The bundle is produced once on Ubuntu.  Native jobs only select a platform
entry and verify the bytes they consume.  This module never compiles a loader.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path

from foundation import now


PLATFORMS = {
    "darwin-x64": {"os": "Darwin", "arch": "x86_64", "loader": "ape-x86_64.macho", "route": "native-macho", "abi": "cosmopolitan-ape-loader-v1"},
    "darwin-arm64": {"os": "Darwin", "arch": "aarch64", "loader": "ape-aarch64.macho", "route": "native-macho", "abi": "cosmopolitan-ape-loader-v1"},
    "linux-x64": {"os": "Linux", "arch": "x86_64", "loader": "ape-x86_64.elf", "route": "native-elf", "abi": "cosmopolitan-ape-loader-v1"},
    "linux-arm64": {"os": "Linux", "arch": "aarch64", "loader": "ape-aarch64.elf", "route": "native-elf", "abi": "cosmopolitan-ape-loader-v1"},
    "windows-x64": {"os": "Windows", "arch": "x86_64", "loader": None, "route": "Windows PE CreateProcess", "abi": "windows-pe-createprocess-v1"},
}
TARGET_ALIASES = {"win-x64": "windows-x64"}
COMMON_OBJECTS = ("ape.o", "ape-no-modify-self.o")
SCHEMA_VERSION = 1
BUNDLE_VERSION = "qaplet-loader-bundle.v1"


def digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return {"path": str(path), "size_bytes": path.stat().st_size, "sha256": hasher.hexdigest()}


def portable_record(record, path, root):
    """Keep bundle metadata independent of the producer checkout path."""
    result = dict(record)
    result["path"] = path.relative_to(root).as_posix()
    return result


def bundle_digest(root):
    """Hash the deterministic payload, excluding the self-describing manifest."""
    hasher = hashlib.sha256()
    for path in sorted(item for item in root.rglob("*")
                       if item.is_file() and item.relative_to(root).as_posix() not in {"manifest.json", "SHA256SUMS"}):
        relative = path.relative_to(root).as_posix().encode("utf-8")
        hasher.update(len(relative).to_bytes(4, "big"))
        hasher.update(relative)
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                hasher.update(block)
    return hasher.hexdigest()


def binary_format(path):
    magic = path.read_bytes()[:4]
    if magic[:4] == b"\x7fELF":
        return "ELF"
    if magic[:2] == b"MZ":
        return "PE/APE"
    if magic in (b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xca\xfe\xba\xbe"):
        return "Mach-O"
    return "unknown"


def file_record_if_present(path, root):
    """Return a portable identity for an optional toolchain executable."""
    if not path.is_file():
        return None
    return portable_record(digest(path), path, root)


def command_identity(arguments, source_commit, cosmopolitan_commit, toolchain_lock_sha256):
    payload = json.dumps({"arguments": arguments, "source_commit": source_commit,
                          "cosmopolitan_commit": cosmopolitan_commit,
                          "toolchain_lock_sha256": toolchain_lock_sha256},
                         sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def write_sha256sums(root):
    rows = []
    for path in sorted(item for item in root.rglob("*")
                       if item.is_file() and item.relative_to(root).as_posix() not in {"manifest.json", "SHA256SUMS"}):
        rows.append(f"{digest(path)['sha256']}  {path.relative_to(root).as_posix()}\n")
    (root / "SHA256SUMS").write_text("".join(rows), encoding="utf-8")


def verify_sha256sums(root):
    sums = root / "SHA256SUMS"
    require(sums.is_file(), "SHA256SUMS is required")
    expected = {}
    for line in sums.read_text(encoding="utf-8").splitlines():
        sha, relative = line.split("  ", 1)
        expected[relative] = sha
    actual = {}
    for path in sorted(item for item in root.rglob("*")
                       if item.is_file() and item.relative_to(root).as_posix() not in {"manifest.json", "SHA256SUMS"}):
        actual[path.relative_to(root).as_posix()] = digest(path)["sha256"]
    require(actual == expected, "SHA256SUMS does not match the immutable bundle payload")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical_target(target):
    return TARGET_ALIASES.get(target, target)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def helper_map(helpers):
    require(helpers.get("schema_version") == 1 and helpers.get("report_kind") == "ape-loaders" and
            helpers.get("status") == "pass", "A passing ape-loaders manifest is required")
    result = {}
    for item in helpers.get("helpers", []):
        key = (item.get("os"), item.get("arch"))
        require(key not in result, "Duplicate loader platform: " + repr(key))
        result[key] = item
    return result


def copy_record(source, destination, *, shared=False, origin=None):
    require(source.is_file(), "Loader input missing: " + str(source))
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    destination.chmod(source.stat().st_mode | 0o444)
    record = digest(destination)
    record.update(file=destination.name)
    if shared:
        record["shared"] = True
    if origin:
        record["origin"] = origin
    return record


def build(args):
    final_output = args.output_dir.resolve()
    require(not final_output.exists(), "Loader bundle output must be new and absent")
    staging = final_output.with_name(final_output.name + ".tmp-" + uuid.uuid4().hex)
    output = staging
    output.mkdir(parents=True, exist_ok=False)
    try:
        helpers = read_json(args.helpers.resolve())
        producer_report = getattr(args, "producer_report", None)
        if producer_report:
            producer = read_json(producer_report.resolve())
            args.toolchain_root = Path(producer["native_toolchain"]["original_tree"])
        require(args.toolchain_root is not None, "A verified producer report or toolchain root is required")
        available = helper_map(helpers)
        toolchain = args.toolchain_root.resolve()
        toolchain_lock_path = getattr(args, "toolchain_lock", None)
        lock = read_json(toolchain_lock_path.resolve()) if toolchain_lock_path else None
        cosmopolitan_commit = getattr(args, "cosmopolitan_commit", None) or (lock or {}).get("source", {}).get("github", {}).get("tag_commit")
        toolchain_archive_sha256 = getattr(args, "toolchain_archive_sha256", None) or (lock or {}).get("archive", {}).get("sha256")
        toolchain_lock_sha256 = getattr(args, "toolchain_lock_sha256", None) or (digest(toolchain_lock_path)["sha256"] if toolchain_lock_path else None)
        require(cosmopolitan_commit and toolchain_archive_sha256 and toolchain_lock_sha256,
                "Cosmopolitan lock identity is required")
        common = {}
        for name in COMMON_OBJECTS:
            source = toolchain / "x86_64-linux-cosmo" / "lib" / name
            common[name] = source
            require(source.is_file(), "Locked toolchain object missing: " + str(source))

    # Keep one copy of each executable loader and one canonical helpers
    # manifest at the bundle root. Platform directories contain only their
    # selected view and shared link inputs.
        helpers_path = output / "helpers.json"
        shutil.copyfile(args.helpers.resolve(), helpers_path)
        helpers_record = portable_record(digest(helpers_path), helpers_path, output)
        root_loaders = {}
        for entry in available.values():
            source = args.loader_dir.resolve() / entry["file"]
            destination = output / entry["file"]
            record = portable_record(copy_record(source, destination, origin=entry.get("origin")), destination, output)
            record["format"] = binary_format(destination)
            root_loaders[entry["file"]] = record
        official_arm = getattr(args, "official_arm_loader", None)
        official_arm_record = None
        if official_arm:
            official_path = output / "ape-aarch64.official.elf"
            official_arm_record = portable_record(
                copy_record(official_arm.resolve(), official_path,
                            origin="unchanged official cosmocc loader for 4 KiB ARM64 route"),
                official_path, output)
            official_arm_record["format"] = binary_format(official_path)

        platforms = {}
        started = now()
        for target, spec in PLATFORMS.items():
            directory = output / target
            directory.mkdir()
            files = []
            for name, source in common.items():
                destination = directory / name
                files.append(portable_record(
                    copy_record(source, destination, shared=True,
                                origin="single Ubuntu supply from x86_64-linux-cosmo/lib/" + name),
                    destination, output))
            loader = spec["loader"]
            if loader is None:
                selected = {"status": "not_applicable", "route": spec["route"], "abi": spec["abi"]}
            else:
                key = (spec["os"], spec["arch"])
                require(key in available, "No supplied loader for " + target)
                entry = available[key]
                require(entry.get("file") == loader, "Loader filename differs for " + target)
                source = args.loader_dir.resolve() / loader
                observed = digest(source)
                require(observed["sha256"] == entry["sha256"] and observed["size_bytes"] == entry["size_bytes"],
                        "Supplied loader SHA-256 differs for " + target)
                selected = {**root_loaders[loader], "os": spec["os"], "arch": spec["arch"],
                            "root_file": loader, "abi": spec["abi"]}
                require(selected["format"] == ("Mach-O" if spec["os"] == "Darwin" else "ELF"),
                        "Loader format differs for " + target)
            selection = {"target": target, "os": spec["os"], "arch": spec["arch"],
                         "abi": spec["abi"], "loader": selected, "bundle_root": "../"}
            selection_path = directory / "selection.json"
            write_json(selection_path, selection)
            files.append(portable_record(digest(selection_path) | {"file": selection_path.name},
                                         selection_path, output))
            platforms[target] = {
                "os": spec["os"], "arch": spec["arch"], "route": spec["route"], "abi": spec["abi"],
                "loader_kind": "none" if loader is None else selected["format"],
                "loader": selected, "files": files + ([] if loader is None else [selected]),
            }
            if target == "linux-arm64" and official_arm_record:
                platforms[target]["fallback_loader"] = official_arm_record
        cosmocc = toolchain / "bin" / "cosmocc"
        cosmocc_record = None
        cosmocc_version = getattr(args, "cosmocc_version", None)
        if cosmocc.is_file():
            cosmocc_record = portable_record(digest(cosmocc), cosmocc, toolchain)
            if not cosmocc_version:
                completed = subprocess.run([str(cosmocc), "--version"], capture_output=True, text=True, timeout=30, check=False)
                cosmocc_version = (completed.stdout or completed.stderr).strip().splitlines()[0] if (completed.stdout or completed.stderr) else "unknown"
        compiler = next((path for path in (toolchain / "bin").glob("*-cosmo-gcc") if path.is_file()), None)
        linker = next((path for path in (toolchain / "bin").glob("*-cosmo-ld") if path.is_file()), None)
        build_arguments = list(args.build_arguments)
        manifest = {
        "schema_version": SCHEMA_VERSION,
        "report_kind": "loader-bundle",
        "bundle_version": BUNDLE_VERSION,
        "status": "pass",
        "created_at": started,
        "source_commit": args.source_commit,
        "cosmopolitan_commit": cosmopolitan_commit,
        "toolchain": {"root": "verified producer native_toolchain original_tree",
                       "lock_sha256": toolchain_lock_sha256,
                       "archive_sha256": toolchain_archive_sha256,
                       "toolchain_sha256": toolchain_archive_sha256,
                       "cosmocc": cosmocc_record,
                       "cosmocc_version": cosmocc_version,
                       "compiler": file_record_if_present(compiler, toolchain) if compiler else None,
                       "linker": file_record_if_present(linker, toolchain) if linker else None},
        "build": {"host": "Ubuntu x86_64", "producer": "scripts/startup_loaders.py",
                  "arguments": build_arguments,
                  "command_identity": command_identity(build_arguments, args.source_commit,
                                                        cosmopolitan_commit, toolchain_lock_sha256),
                  "helpers_report_sha256": helpers_record["sha256"]},
            "platforms": platforms,
            "inputs": {"helpers_manifest": helpers_record,
                       "common_objects": {name: portable_record(digest(path), path, toolchain) for name, path in common.items()}},
        }
        write_json(output / "manifest.json", manifest)
        manifest["bundle_sha256"] = bundle_digest(output)
        write_json(output / "manifest.json", manifest)
        write_sha256sums(output)
        report = {**manifest, "finished_at": now(), "output_dir": str(final_output),
                  "bundle_bytes": sum(path.stat().st_size for path in output.rglob("*") if path.is_file())}
        write_json(args.report, report)
        os.replace(output, final_output)
        return report
    except Exception:
        shutil.rmtree(output, ignore_errors=True)
        raise


def verify(args):
    root = args.bundle.resolve()
    manifest = read_json(root / "manifest.json")
    require(manifest.get("schema_version") == SCHEMA_VERSION and manifest.get("bundle_version") == BUNDLE_VERSION,
            "Unsupported loader bundle manifest")
    expected_source = getattr(args, "source_commit", None)
    if expected_source:
        require(manifest.get("source_commit") == expected_source,
                "Loader bundle source commit differs from the selected workflow commit")
    require(manifest.get("bundle_sha256") == bundle_digest(root),
            "Loader bundle payload SHA-256 mismatch")
    verify_sha256sums(root)
    expected_abi = getattr(args, "abi", None)
    targets = [canonical_target(args.target)] if args.target else list(PLATFORMS)
    checked = []
    for target in targets:
        require(target in manifest["platforms"], "Unknown loader bundle target: " + target)
        item = manifest["platforms"][target]
        spec = PLATFORMS[target]
        require(item.get("os") == spec["os"] and item.get("arch") == spec["arch"],
                "Loader bundle platform identity differs for " + target)
        require(item.get("abi") == spec["abi"], "Loader bundle ABI differs for " + target)
        expected_kind = "none" if spec["loader"] is None else ("Mach-O" if spec["os"] == "Darwin" else "ELF")
        require(item.get("loader_kind") == expected_kind, "Loader bundle format differs for " + target)
        if expected_abi:
            require(item.get("abi") == expected_abi, "Loader bundle ABI differs for " + target)
        for record in item["files"]:
            path = root / record.get("root_file", target + "/" + record["file"])
            observed = digest(path)
            require(observed["sha256"] == record["sha256"] and observed["size_bytes"] == record["size_bytes"],
                    "Loader bundle SHA-256 mismatch: " + target + "/" + record["file"])
        if item.get("fallback_loader"):
            record = item["fallback_loader"]
            observed = digest(root / record["file"])
            require(observed["sha256"] == record["sha256"] and observed["size_bytes"] == record["size_bytes"],
                    "Loader bundle fallback SHA-256 mismatch: " + target)
        checked.append({"target": target, "loader": item["loader"], "files": len(item["files"])})
    result = {"status": "pass", "manifest": digest(root / "manifest.json"), "checked": checked}
    if args.report:
        write_json(args.report, result)
    print(json.dumps(result, sort_keys=True))
    return result


def select(args):
    target = canonical_target(args.target)
    verify_args = argparse.Namespace(bundle=args.bundle, target=target, report=None,
                                     source_commit=getattr(args, "source_commit", None),
                                     abi=getattr(args, "abi", None))
    verify(verify_args)
    manifest = read_json(args.bundle.resolve() / "manifest.json")
    selected = manifest["platforms"][target]
    loader = selected["loader"]
    loader_path = None if loader.get("status") == "not_applicable" else str(args.bundle.resolve() / loader["root_file"])
    print(json.dumps({"status": "pass", "target": target, "requested_target": args.target, "root": str(args.bundle.resolve()),
                      "platform_dir": str(args.bundle.resolve() / target),
                      "loader_path": loader_path, "loader": loader}, sort_keys=True))
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    build_parser = sub.add_parser("build")
    build_parser.add_argument("--loader-dir", type=Path, required=True)
    build_parser.add_argument("--helpers", type=Path, required=True)
    build_parser.add_argument("--toolchain-root", type=Path)
    build_parser.add_argument("--producer-report", type=Path)
    build_parser.add_argument("--official-arm-loader", type=Path)
    build_parser.add_argument("--output-dir", type=Path, required=True)
    build_parser.add_argument("--report", type=Path, required=True)
    build_parser.add_argument("--source-commit", required=True)
    build_parser.add_argument("--toolchain-lock", type=Path)
    build_parser.add_argument("--cosmopolitan-commit")
    build_parser.add_argument("--toolchain-lock-sha256")
    build_parser.add_argument("--toolchain-archive-sha256")
    build_parser.add_argument("--build-arguments", nargs=argparse.REMAINDER, default=[])
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("--bundle", type=Path, required=True)
    verify_parser.add_argument("--target", choices=tuple(PLATFORMS) + tuple(TARGET_ALIASES))
    verify_parser.add_argument("--report", type=Path)
    verify_parser.add_argument("--source-commit")
    verify_parser.add_argument("--abi")
    select_parser = sub.add_parser("select")
    select_parser.add_argument("--bundle", type=Path, required=True)
    select_parser.add_argument("--target", choices=tuple(PLATFORMS) + tuple(TARGET_ALIASES), required=True)
    select_parser.add_argument("--source-commit")
    select_parser.add_argument("--abi")
    args = parser.parse_args()
    if args.operation == "build":
        print(json.dumps(build(args), sort_keys=True))
    elif args.operation == "verify":
        verify(args)
    else:
        select(args)


if __name__ == "__main__":
    main()
