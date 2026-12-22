#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and seal the single portable verification supply.

The producer owns shared inputs and writes a stage-free manifest.  Consumer
jobs should download this manifest and never reconstruct the portable supply.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from typing import Any

from verification_model import SCHEMA_VERSION


def _sha256(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(chunk)
            digest.update(chunk)
    return digest.hexdigest(), size


def _json_digest(value: Any) -> str:
    """Return a stable digest for a JSON-compatible value."""
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _path_token(value: str, root: Path) -> str:
    """Make environment values independent of the checkout location."""
    text = value.replace("\\", "/")
    replacements = {
        root.resolve().as_posix(): "<repo>",
        (root / "out").resolve().as_posix(): "<out>",
        (root / ".cache").resolve().as_posix(): "<cache>",
    }
    for source, token in sorted(replacements.items(), key=lambda item: len(item[0]), reverse=True):
        text = text.replace(source, token)
    return text


_ENVIRONMENT_KEYS = (
    "AR", "CC", "CFLAGS", "CPPFLAGS", "CXX", "LANG", "LC_ALL", "LD", "LDFLAGS",
    "MAKEFLAGS", "PYTHONHASHSEED", "RANLIB", "SOURCE_DATE_EPOCH", "STRIP", "TZ",
    "ZIG",
)


def _normalized_environment(root: Path) -> dict[str, Any]:
    values = {key: _path_token(os.environ.get(key, ""), root) for key in _ENVIRONMENT_KEYS}
    # PATH is useful for diagnosing compiler selection, but must be logical rather
    # than an absolute runner-specific string.
    normalized_path = os.pathsep.join(
        _path_token(part, root) for part in os.environ.get("PATH", "").split(os.pathsep)
    )
    return {"values": values, "path_digest": _json_digest(normalized_path),
            "digest": _json_digest({"values": values, "path": normalized_path})}


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _file_digest(path: Path) -> str:
    if not path.is_file():
        return ""
    return _sha256(path)[0]


def _git_submodule_digest(root: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "submodule", "status", "--recursive"],
            check=False, capture_output=True, text=True,
        )
        state = "\n".join(line.strip() for line in result.stdout.splitlines() if line.strip())
    except OSError:
        state = "git-unavailable"
    return _json_digest(state)


def _build_script_digest(root: Path) -> str:
    paths = [
        "GNUmakefile", "Makefile", "scripts/verification_producer.py",
        "scripts/build_ape.py", "scripts/startup_loaders.py", "scripts/sdk.py",
        "scripts/m2_waker.py", "scripts/m2_stdio.py", "scripts/m2_process.py",
        "scripts/fetch_locked_toolchain.py", "scripts/quickjs_source.py",
    ]
    values = {path: _file_digest(root / path) for path in paths}
    return _json_digest(values)


def _input_summary(output_dir: Path, plan: dict[str, Any]) -> dict[str, Any]:
    """Capture logical producer inputs separately from output file inventory.

    Build reports contain runner paths, timestamps and report UUIDs.  This summary
    deliberately selects the locked identities and content digests so a comparison
    can distinguish input drift from ordinary report metadata differences.
    """
    root = _repo_root()
    toolchain_report = _read_json(output_dir / "inputs" / "nightly-toolchain.json") or {}
    toolchain_acquisition = _read_json(output_dir / "toolchain-acquisition.json") or {}
    quickjs_report = _read_json(output_dir / "inputs" / "quickjs-source.json") or {}
    ape_report = _read_json(output_dir / "ape-helpers.json") or {}
    loaders_report = _read_json(output_dir / "loaders-acquisition.json") or {}

    toolchain = toolchain_report.get("toolchain") or {}
    archive = (toolchain_acquisition.get("artifact") or {}).get("sha256")
    if not archive:
        archive = (toolchain.get("archive") or {}).get("sha256", "")
    expanded_files = [
        {key: item.get(key) for key in ("path", "sha256", "size_bytes", "executable", "kind")}
        for item in toolchain.get("files", []) if isinstance(item, dict)
    ]
    expanded_digest = _json_digest(expanded_files)

    source = quickjs_report.get("source") or {}
    patches = [
        {key: item.get(key) for key in ("path", "sha256")}
        for item in source.get("patches", []) if isinstance(item, dict)
    ]
    ape_source = ape_report.get("source") or {}
    ape_files = [
        {
            key: (_path_token(str(item.get(key, "")), root) if key == "path" else item.get(key))
            for key in ("path", "sha256", "size_bytes", "git_blob_sha1")
        }
        for item in ape_source.get("files", []) if isinstance(item, dict)
    ]
    loader_acquisition = loaders_report.get("acquisition") or {}
    compiler_identity = {
        key: value for key, value in toolchain.items()
        if key in {"compiler", "compilers", "versions", "version", "binutils", "zig"}
    }
    linker_identity = {
        key: value for key, value in toolchain.items()
        if "link" in key.lower() or key in {"ld", "lld"}
    }
    env = _normalized_environment(root)
    lock_path = root / "toolchains" / "cosmocc.lock.json"
    source_tree = plan.get("source", {}).get("tree", "")
    return {
        "schema_version": 1,
        "source_tree_digest": _json_digest(source_tree),
        "submodule_state_digest": _git_submodule_digest(root),
        "toolchain_lock_digest": _file_digest(lock_path),
        "toolchain_archive_digest": archive or "",
        "toolchain_expanded_tree_digest": expanded_digest,
        "quickjs_tree_digest": source.get("git_tree_oid", ""),
        "patchset_digest": _json_digest(patches),
        "ape_helper_digest": _json_digest({"commit": ape_source.get("commit", ""), "files": ape_files}),
        "loader_input_digest": _json_digest({
            "sha256": loader_acquisition.get("sha256", ""),
            "size_bytes": loader_acquisition.get("size_bytes", 0),
            "url": loader_acquisition.get("url", ""),
        }),
        "build_script_digest": _build_script_digest(root),
        "recipe_digest": _json_digest({
            "cosmocc": _read_json(lock_path),
            "quickjs": {"lock_sha256": source.get("lock_sha256", ""), "commit": source.get("commit", "")},
            "patches": patches,
        }),
        "compiler_identity_digest": _json_digest(compiler_identity),
        "linker_identity_digest": _json_digest(linker_identity),
        "normalized_environment": env["values"],
        "normalized_path_digest": env["path_digest"],
        "normalized_environment_digest": env["digest"],
    }


def build(plan: dict[str, Any], output_dir: Path, files: list[Path] | None = None, scan: bool = False) -> dict[str, Any]:
    if plan.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("portable producer requires semantic plan schema version 2")
    output_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    selected_files = files or []
    if scan:
        selected_files = [path for path in sorted(output_dir.rglob("*"))
                          if path.is_file() and path.name not in {"manifest.json", "producer.json"}]
    for path in selected_files:
        if not path.is_file():
            raise ValueError("producer input is not a file: " + str(path))
        sha256, size = _sha256(path)
        try:
            name = path.resolve().relative_to(output_dir.resolve()).as_posix()
        except ValueError:
            name = path.name
        entries.append({"name": name, "sha256": sha256, "size_bytes": size})
    manifest_body = {"schema_version": 1, "artifact_kind": "portable_supply",
                     "source_commit": plan.get("source", {}).get("commit", os.environ.get("GITHUB_SHA", "")),
                     "source_tree": plan.get("source", {}).get("tree", ""),
                     "plan_id": plan.get("plan_id", ""), "producer": entries,
                     "selected_contracts": [item["id"] for item in plan.get("contracts", [])],
                     "selected_targets": list(plan.get("targets", [])),
                     "workloads": list(plan.get("workloads", [])),
                     "delivery_intent": plan.get("delivery_intent"), "verification_level": plan.get("verification_level")}
    manifest_body["input_summary"] = _input_summary(output_dir, plan)
    manifest_body["manifest_sha256"] = hashlib.sha256(json.dumps(manifest_body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    path = output_dir / "manifest.json"
    path.write_text(json.dumps(manifest_body, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest_body


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("build", "build-supply", "verify"))
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--file", action="append", default=[])
    parser.add_argument("--scan", action="store_true", help="hash all files already produced below --output")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        with args.plan.open(encoding="utf-8") as stream:
            plan = json.load(stream)
        if args.operation in {"build", "build-supply"}:
            if not args.output:
                raise ValueError("build requires --output")
            result = build(plan, args.output, [Path(item) for item in args.file], args.scan)
        else:
            manifest = args.manifest or (args.output / "manifest.json" if args.output else None)
            if not manifest or not manifest.is_file():
                raise ValueError("verify requires --manifest or --output containing manifest.json")
            with manifest.open(encoding="utf-8") as stream:
                result = json.load(stream)
            if result.get("artifact_kind") != "portable_supply" or result.get("source_commit") != plan.get("source", {}).get("commit"):
                raise ValueError("portable supply manifest does not match semantic plan")
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"status": "pass", "artifact_kind": result.get("artifact_kind")}))
        return 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        result = {"status": "fail", "reason": str(error)}
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
