#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Verify the explicit M3 original npm input closure without npm or scripts."""
import argparse
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "toolchains/npm-m3.lock.json"


class InputError(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def require(condition, code, message):
    if not condition:
        raise InputError(code, message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "invalid_json", "Duplicate JSON key: " + key)
        result[key] = value
    return result


def parse_json(data):
    def invalid_constant(value):
        raise InputError("invalid_json", "Non-JSON numeric constant: " + value)
    return json.loads(data, object_pairs_hook=unique_object, parse_constant=invalid_constant)


def plain_path(path):
    path = path.absolute()
    require(path == path.resolve() and not any(p.is_symlink() for p in (path, *path.parents)),
            "unsafe_path", "Filesystem aliases are not accepted: " + str(path))
    return path


def inside(path, root):
    return path == root or root in path.parents


def original(path, limit):
    plain_path(path)
    require(path.is_file(), "missing_resource", "Missing original input: " + str(path))
    require(path.stat().st_nlink == 1 and path.stat().st_size <= limit,
            "unsafe_input", "Input must be a bounded regular single-link file: " + str(path))
    return path.read_bytes()


def read_lock(path):
    lock = parse_json(original(path, 2 * 1024 * 1024))
    require(lock.get("schema_version") == 1 and lock.get("profile") == "qaplet-m3-original-npm",
            "invalid_lock", "Unsupported npm input lock")
    packages = lock["packages"]
    require(isinstance(packages, dict) and len(packages) == 7, "incomplete_closure", "Exactly seven original packages required")
    limits = lock["limits"]
    for key, maximum in {"archive_bytes": 2097152, "expanded_bytes": 8388608,
                         "members": 1024, "metadata_bytes": 1048576}.items():
        require(type(limits[key]) is int and 0 < limits[key] <= maximum,
                "invalid_lock", "Invalid or excessive archive budget: " + key)
    filenames = set()
    for name, package in packages.items():
        require(re.fullmatch(r"(?:@[a-z0-9_-]+/)?[a-z0-9_-]+", name), "invalid_lock", "Unsafe package name")
        for kind in ("archive", "registry"):
            filename = package[kind]["file"]
            require(re.fullmatch(r"[a-z0-9.-]+", filename) and filename not in filenames,
                    "invalid_lock", "Unsafe or duplicate original filename")
            filenames.add(filename)
        version = package["version"]
        require(re.fullmatch(r"\d+\.\d+\.\d+", version), "invalid_lock", "Unreviewed package version")
        registry_url = "https://registry.npmjs.org/" + name.replace("/", "%2f") + "/" + version
        archive_url = "https://registry.npmjs.org/" + name + "/-/" + name.split("/")[-1] + "-" + version + ".tgz"
        require(package["registry"]["url"] == registry_url and package["archive"]["url"] == archive_url,
                "invalid_lock", "Original URLs must name exact official registry inputs")
        for dependency, version in package["dependencies"].items():
            require(dependency in packages and packages[dependency]["version"] == version,
                    "incomplete_closure", "Missing selected dependency: " + dependency)
    reached = set()

    def visit(name):
        require(name in packages, "incomplete_closure", "Unknown root: " + name)
        if name not in reached:
            reached.add(name)
            for dependency in packages[name]["dependencies"]:
                visit(dependency)

    for name in lock["roots"]:
        visit(name)
    require(reached == set(packages), "incomplete_closure", "Unreachable package in selected closure")
    return lock


def archive_files(raw, limits):
    # Bound decompression before tarfile processes extended headers or members.
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as compressed:
        expanded = compressed.read(limits["expanded_bytes"] + 1)
    require(len(expanded) <= limits["expanded_bytes"], "archive_budget", "Archive expansion exceeds budget")
    files, seen, file_keys, implied_directories, total = {}, set(), set(), set(), 0
    with tarfile.open(fileobj=io.BytesIO(expanded), mode="r:") as archive:
        for index, member in enumerate(archive):
            require(index < limits["members"], "archive_budget", "Archive member count exceeds budget")
            parts = member.name.split("/")
            require(parts[0] == "package" and all(p and p not in (".", "..") for p in parts)
                    and not any(re.search(r'[\\:\x00-\x1f<>"|?*]|[. ]$', p) for p in parts)
                    and not any(re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", p) for p in parts),
                    "unsafe_archive", "Unsafe archive member: " + member.name)
            key = member.name.casefold()
            require(key not in seen, "unsafe_archive", "Duplicate or case-colliding archive member")
            require(member.isfile() or member.isdir(), "unsafe_archive", "Archive links/special files are forbidden")
            require(not member.sparse, "unsafe_archive", "Sparse archive members are forbidden")
            ancestors = {"/".join(parts[:i]).casefold() for i in range(1, len(parts))}
            require(not (ancestors & file_keys) and (member.isdir() or key not in implied_directories),
                    "unsafe_archive", "Archive file/directory collision")
            seen.add(key)
            implied_directories.update(ancestors)
            if member.isdir():
                continue
            file_keys.add(key)
            require(len(parts) > 1 and member.size >= 0, "unsafe_archive", "Invalid archive file")
            total += member.size
            require(total <= limits["expanded_bytes"], "archive_budget", "Archive files exceed budget")
            files["/".join(parts[1:])] = archive.extractfile(member).read()
    return files


def selected_in_range(version, declared):
    # The seven original declarations contain only exact versions or ^x.y.z.
    match = re.fullmatch(r"(\^?)(\d+)\.(\d+)\.(\d+)", declared)
    require(match is not None, "metadata_contradiction", "Unreviewed dependency range: " + declared)
    current = tuple(map(int, version.split(".")))
    base = tuple(map(int, match.groups()[1:]))
    if not match.group(1):
        return current == base
    upper = (base[0] + 1, 0, 0) if base[0] else ((0, base[1] + 1, 0) if base[1] else (0, 0, base[2] + 1))
    return base <= current < upper


def verify_package(name, package, cache, limits):
    metadata_raw = original(cache / package["registry"]["file"], limits["metadata_bytes"])
    metadata = parse_json(metadata_raw)
    require(isinstance(metadata, dict), "invalid_json", "Expected registry metadata object: " + name)
    raw = original(cache / package["archive"]["file"], limits["archive_bytes"])
    archive = package["archive"]
    require(len(raw) == archive["size_bytes"] and digest(raw) == archive["sha256"],
            "digest_mismatch", "Original tarball SHA-256/size mismatch: " + name)
    algorithm, encoded = archive["integrity"].split("-", 1)
    require(algorithm == "sha512" and base64.b64encode(hashlib.sha512(raw).digest()).decode() == encoded
            and hashlib.sha1(raw).hexdigest() == archive["sha1"],
            "digest_mismatch", "Original tarball registry SRI/SHA-1 mismatch: " + name)
    files = archive_files(raw, limits)
    require({p: {"sha256": digest(b), "size_bytes": len(b)} for p, b in files.items()} == package["files"],
            "manifest_mismatch", "Original package file inventory changed: " + name)
    manifest = parse_json(files["package.json"])
    require(digest(files["package.json"]) == package["manifest_sha256"] and manifest == package["manifest"],
            "manifest_mismatch", "Original package manifest changed: " + name)
    require(manifest["name"] == name and manifest["version"] == package["version"],
            "metadata_contradiction", "Package identity contradicts lock: " + name)
    for field in ("name", "version", "license", "dependencies", "optionalDependencies", "peerDependencies",
                  "peerDependenciesMeta", "bundledDependencies", "bundleDependencies", "engines", "type",
                  "exports", "main", "imports", "bin", "scripts", "devDependencies"):
        require(metadata.get(field) == manifest.get(field), "metadata_contradiction",
                "Registry/archive manifest contradiction: " + name + ":" + field)
    dist = metadata["dist"]
    require(all(dist.get(k) == archive[v] for k, v in [("tarball", "url"), ("integrity", "integrity"), ("shasum", "sha1")]),
            "metadata_contradiction", "Registry/archive distribution contradiction: " + name)
    require(dist.get("fileCount") == len(files) and dist.get("unpackedSize") == sum(map(len, files.values())),
            "metadata_contradiction", "Registry file count/unpacked size contradicts original archive: " + name)
    require(len(metadata_raw) == package["registry"]["size_bytes"] and digest(metadata_raw) == package["registry"]["sha256"],
            "digest_mismatch", "Original registry metadata SHA-256/size mismatch: " + name)
    for field in ("optionalDependencies", "peerDependencies", "bundledDependencies", "bundleDependencies"):
        require(not manifest.get(field), "incomplete_closure", "Unreviewed runtime dependency class: " + field)
    dependencies = manifest.get("dependencies", {})
    require(set(dependencies) == set(package["dependencies"]), "incomplete_closure", "Manifest dependency edges differ: " + name)
    require(all(selected_in_range(package["dependencies"][d], r) for d, r in dependencies.items()),
            "metadata_contradiction", "Selected version violates original published range: " + name)
    license_info = package["license"]
    require(manifest["license"] == license_info["spdx"] == "MIT"
            and digest(files[license_info["file"]]) == license_info["sha256"]
            and b"Permission is hereby granted" in files[license_info["file"]],
            "license_mismatch", "Original MIT license missing or changed: " + name)
    audited = package["source_audit"]["files"]
    require({a["file"] for a in audited} == {p for p in files if p.endswith((".js", ".mjs", ".cjs"))},
            "incomplete_audit", "Runtime source audit does not cover every JS file: " + name)
    for audit in audited:
        require(not audit["dynamic"], "incomplete_audit", "Unreviewed dynamic dependency: " + name)
        lines = files[audit["file"]].decode("utf-8").splitlines()
        for entry in audit["static"]:
            specifier = entry["specifier"]
            require(specifier in lines[entry["line"] - 1], "incomplete_audit", "Static dependency evidence changed")
            if specifier.startswith("."):
                target = (Path(audit["file"]).parent / specifier).as_posix()
                require(target in files, "incomplete_closure", "Missing package-relative dependency: " + target)
            elif not specifier.startswith("node:"):
                dependency = "/".join(specifier.split("/")[:2]) if specifier.startswith("@") else specifier.split("/")[0]
                require(dependency in dependencies, "incomplete_closure", "Undeclared static dependency: " + specifier)
    return files, {"name": name, "version": package["version"], "archive_sha256": digest(raw),
                   "registry_sha256": digest(metadata_raw), "integrity": archive["integrity"],
                   "manifest_sha256": package["manifest_sha256"], "license": license_info,
                   "file_count": len(files), "source_audit": package["source_audit"]}


def verify(lock, cache, report):
    contents = {}
    report["packages"] = []
    for name, package in lock["packages"].items():
        files, receipt = verify_package(name, package, cache, lock["limits"])
        contents[name] = files
        report["packages"].append(receipt)
    report["graph"] = {name: package["dependencies"] for name, package in lock["packages"].items()}
    return contents


def materialized_manifest(lock, lock_sha256):
    return {"schema_version": 1, "profile": lock["profile"], "lock_sha256": lock_sha256,
            "graph": {n: p["dependencies"] for n, p in lock["packages"].items()},
            "originals": {n: p["archive"]["sha256"] for n, p in lock["packages"].items()}}


def verify_materialized(directory, lock, lock_sha256, *, case_files=None):
    plain_path(directory)
    require(directory.is_dir(), "missing_resource", "Missing materialized application inputs")
    expected = dict(case_files or {})
    expected["npm-inputs.json"] = None
    for name, package in lock["packages"].items():
        for relative, identity in package["files"].items():
            expected["node_modules/" + name + "/" + relative] = identity
    expected_directories = {parent.as_posix() for name in expected
                            for parent in Path(name).parents if parent != Path(".")}
    found = set()
    for entry in directory.rglob("*"):
        plain_path(entry)
        require(entry.is_file() or entry.is_dir(), "materialized_mismatch", "Unexpected special materialized member")
        if entry.is_dir():
            require(entry.relative_to(directory).as_posix() in expected_directories,
                    "materialized_mismatch", "Unexpected materialized directory")
        if entry.is_file():
            relative = entry.relative_to(directory).as_posix()
            require(relative in expected and entry.stat().st_nlink == 1,
                    "materialized_mismatch", "Unexpected materialized file or hardlink: " + relative)
            found.add(relative)
            identity = expected[relative]
            if identity:
                require(entry.stat().st_size == identity["size_bytes"] and digest(entry.read_bytes()) == identity["sha256"],
                        "materialized_mismatch", "Materialized original file changed: " + relative)
            else:
                receipt = parse_json(original(entry, 1024 * 1024))
                require(receipt == materialized_manifest(lock, lock_sha256), "materialized_mismatch", "Materialization receipt differs")
    require(found == set(expected), "materialized_mismatch", "Materialized original file missing")


def materialize(output, contents, lock, lock_sha256):
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="npm-materialize-", dir=output.parent) as temporary:
        stage = Path(temporary) / "application"
        stage.mkdir()
        for name, files in contents.items():
            for relative, data in files.items():
                target = stage / "node_modules" / name / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        (stage / "npm-inputs.json").write_text(json.dumps(materialized_manifest(lock, lock_sha256), indent=2) + "\n", encoding="utf-8")
        verify_materialized(stage, lock, lock_sha256)
        require(not output.exists(), "output_collision", "Materialization output already exists")
        stage.rename(output)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise InputError("download_failed", "Redirected original input URL is not accepted")


def fetch(lock, cache, report):
    report["downloads"] = []
    inputs = [(p[kind], lock["limits"]["archive_bytes" if kind == "archive" else "metadata_bytes"])
              for p in lock["packages"].values() for kind in ("registry", "archive")]
    # Validate ALL existing originals before any network operation. Never repair.
    for item, limit in inputs:
        path = cache / item["file"]
        if path.exists() or path.is_symlink():
            raw = original(path, limit)
            require(len(raw) == item["size_bytes"] and digest(raw) == item["sha256"],
                    "digest_mismatch", "Preexisting original differs from lock: " + item["file"])
    cache.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="npm-fetch-", dir=cache.parent) as temporary:
        stage = Path(temporary) / "inputs"
        stage.mkdir()
        opener = urllib.request.build_opener(NoRedirect)
        for item, limit in inputs:
            path = cache / item["file"]
            if path.exists():
                raw = original(path, limit)
            else:
                with opener.open(item["url"], timeout=30) as response:
                    raw = response.read(limit + 1)
                    report["downloads"].append({"url": item["url"], "http_status": response.status,
                                                "size_bytes": len(raw), "sha256": digest(raw)})
                require(len(raw) == item["size_bytes"] and digest(raw) == item["sha256"],
                        "digest_mismatch", "Downloaded original differs from lock: " + item["file"])
            (stage / item["file"]).write_bytes(raw)
        verify(lock, stage, report)
        if not cache.exists():
            stage.rename(cache)
        else:
            # Existing files are rechecked. Exclusive creation cannot overwrite.
            for item, limit in inputs:
                target = cache / item["file"]
                if target.exists() or target.is_symlink():
                    raw = original(target, limit)
                    require(len(raw) == item["size_bytes"] and digest(raw) == item["sha256"],
                            "digest_mismatch", "Original changed during acquisition")
            for item, _ in inputs:
                target = cache / item["file"]
                if not target.exists():
                    with target.open("xb") as stream:
                        stream.write((stage / item["file"]).read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["fetch", "verify", "materialize"])
    parser.add_argument("--lock", type=Path, default=LOCK)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--output", type=Path, help="New application input directory containing real node_modules")
    parser.add_argument("--materialized", type=Path, help="Also verify an existing materialized application input directory")
    args = parser.parse_args()
    report = {"schema_version": 1, "command": args.command, "status": "fail", "network": "disabled",
              "product_compatibility": "not_run", "install_scripts": "not_run",
              "recipe": {"path": str(Path(__file__).resolve()), "sha256": digest(Path(__file__).read_bytes())},
              "invocation": {"argv": sys.argv, "cwd": str(Path.cwd()), "host": platform.platform(),
                             "time_utc": datetime.now(timezone.utc).isoformat()}}
    writable_report = False
    try:
        cache, output, lock_path = plain_path(args.cache), plain_path(args.report), plain_path(args.lock)
        require(not inside(output, cache) and output != lock_path and not output.exists(),
                "output_collision", "Report must be new and outside original input cache/lock")
        target = plain_path(args.output or args.materialized) if (args.output or args.materialized) else None
        if target:
            require(not any(inside(target, p) or inside(p, target) for p in (cache, lock_path, output)),
                    "output_collision", "Application input path must not overlap cache, lock or report")
        writable_report = True
        require((args.command == "materialize") == bool(args.output), "invalid_arguments", "materialize requires --output")
        require(not args.materialized or args.command == "verify", "invalid_arguments", "--materialized requires verify")
        if target:
            require(not args.output or not target.exists(), "output_collision", "Materialization output must be new")
        lock = read_lock(lock_path)
        source = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10)
        require(source.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}\n?", source.stdout),
                "source_identity", "Cannot identify npm input consumer source commit")
        report["source_commit"] = source.stdout.strip()
        report["lock"] = {"path": str(lock_path), "sha256": digest(lock_path.read_bytes())}
        if args.command == "fetch":
            report["network"] = "explicit_fetch"
            fetch(lock, cache, report)
        contents = verify(lock, cache, report)
        if args.command == "materialize":
            materialize(target, contents, lock, report["lock"]["sha256"])
            report["materialized"] = str(target)
        elif target:
            verify_materialized(target, lock, report["lock"]["sha256"])
            report["materialized"] = str(target)
        report["status"] = "pass"
    except (InputError, OSError, ValueError, KeyError, TypeError, AttributeError, IndexError,
            OverflowError, subprocess.TimeoutExpired, tarfile.TarError, EOFError) as error:
        report["error"] = {"code": getattr(error, "code", "invalid_input"), "message": str(error)}
    if writable_report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"status": report["status"], "error": report.get("error"), "report": str(args.report)}))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
