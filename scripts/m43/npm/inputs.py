# SPDX-License-Identifier: MIT
"""Acquire only locked registry archives. Validate again on every offline use."""
import argparse
import base64
import concurrent.futures
import hashlib
import json
from pathlib import Path
import re
import sys
import urllib.request

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import npm_inputs

LOCK = HERE / "inputs.json"
PINS = npm_inputs.parse_json(LOCK.read_bytes())
LIMITS = dict(expanded_bytes=8 << 20, members=4096)
MAX_BYTES = 2 << 20


def read_package(cache, path, fetch=False):
    version, sri = PINS["packages"][path].split()
    if not re.fullmatch(r"(node_modules/[a-z0-9][a-z0-9.-]*/)*node_modules/[a-z0-9][a-z0-9.-]*", path) or \
            not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError(path)
    name = path.split("/")[-1]
    archive = cache / f"{name}-{version}.tgz"
    missing = not archive.exists()
    if missing and fetch:
        url = f"https://registry.npmjs.org/{name}/-/{archive.name}"
        opener = urllib.request.build_opener(npm_inputs.NoRedirect)
        with opener.open(url, timeout=25) as response:
            raw = response.read(MAX_BYTES + 1)
    else:
        raw = npm_inputs.original(archive, MAX_BYTES)
    actual = base64.b64encode(hashlib.sha512(raw).digest()).decode()
    if len(raw) > MAX_BYTES or sri != "sha512-" + actual:
        raise ValueError(f"Invalid size or integrity for {archive}")
    files = npm_inputs.archive_files(raw, LIMITS)
    manifest = npm_inputs.parse_json(files["package.json"])
    if (manifest["name"], manifest["version"]) != (name, version):
        raise ValueError(f"Wrong package identity for {archive}")
    if missing:
        with archive.open("xb") as stream:
            stream.write(raw)
    return manifest, files


def materialize(cache, source, project):
    version = PINS["roots"][project]
    source.mkdir()
    (source / "main.mjs").write_bytes((HERE / (project + ".mjs")).read_bytes())
    (source / "package.json").write_bytes(json.dumps({"dependencies": {project: version}}).encode())
    packages = {}
    pending = ["node_modules/" + project]
    while pending:
        path = pending.pop()
        if path in packages:
            continue
        manifest, files = read_package(cache, path)
        packages[path] = manifest["version"]
        for filename, data in files.items():
            target = source / path / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(data)
        # Resolve from this package outward, preserving npm's nested mime versions.
        for dep in manifest.get("dependencies", {}):
            parent = path
            while True:
                candidate = (parent + "/" if parent else "") + "node_modules/" + dep
                if candidate in PINS["packages"]:
                    pending.append(candidate)
                    break
                if not parent:
                    raise ValueError(f"Missing {dep} required by {path}")
                parent = parent.rpartition("node_modules/")[0].rstrip("/")
    if packages["node_modules/" + project] != version:
        raise ValueError(project)
    return packages


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    cache = args.cache.resolve()
    if args.fetch:
        cache.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        tasks = {pool.submit(read_package, cache, path, args.fetch): path
                 for path in PINS["packages"]}
        for task in concurrent.futures.as_completed(tasks):
            path = tasks[task]
            print(path, len(task.result()[1]), flush=True)
