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
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from verification_model import SCHEMA_VERSION
from verification_artifact_inventory import artifact_class, _inspection, _semantic_digest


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
    # Reports may be produced in WSL, hosted Ubuntu, or a checked-out worktree.
    # Keep the logical cache/source identity while removing those runner roots.
    for marker, token in (("/.cache/", "<cache>/"), ("/out/", "<out>/")):
        if marker in text:
            text = text[text.index(marker) + 1:].replace(marker[1:], token, 1)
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
    import inspect
    from verification_public_c import DRIVERS
    paths = [
        "GNUmakefile", "Makefile", "scripts/verification_producer.py", "scripts/build_supply.sh", "scripts/offline_integrity.py",
        "VERSION", "scripts/version.py", "scripts/product_workspace.py", "scripts/capabilities.py", "compat/matrix.json",
        "scripts/build_ape.py", "scripts/startup_loaders.py", "scripts/sdk.py",
        "scripts/probe_cli.py", "scripts/m2_waker.py", "scripts/m2_stdio.py", "scripts/m2_process.py",
        "scripts/fetch_locked_toolchain.py", "scripts/quickjs_source.py", "scripts/verification_public_c.py",
        "scripts/sdk_node_endurance.py", "scripts/sdk_node_mixed.py", "scripts/sdk_m2_cycles.py",
        "scripts/catalog/workloads.json", "scripts/ci_network.py", "scripts/verification_product.py", "scripts/qjb_preview.py", "scripts/m4_provider.py",
        "toolchains/m4-tls-candidate.lock.json", "scripts/native_io.py", "scripts/m2_tty.py", "scripts/catalog/contracts.json",
        *("scripts/" + Path(inspect.getfile(client.run)).name for client in DRIVERS.values()),
    ]
    values = {path: _file_digest(root / path) for path in paths}
    return _json_digest(values)


def _input_summary(output_dir: Path, plan: dict[str, Any]) -> dict[str, Any]:
    """Capture logical producer inputs separately from output file inventory."""
    root = _repo_root()
    toolchain_report = _read_json(output_dir / "inputs" / "nightly-toolchain.json") or {}
    toolchain_acquisition = _read_json(output_dir / "toolchain-acquisition.json") or {}
    quickjs_report = _read_json(output_dir / "inputs" / "quickjs-source.json") or {}
    ape_report = _read_json(output_dir / "ape-helpers.json") or {}
    loaders_report = _read_json(output_dir / "loaders-acquisition.json") or {}
    toolchain = toolchain_report.get("toolchain") or {}
    archive = (toolchain_acquisition.get("artifact") or {}).get("sha256") or (toolchain.get("archive") or {}).get("sha256", "")
    expanded_files = [{key: item.get(key) for key in ("path", "sha256", "size_bytes", "executable", "kind")}
                      for item in toolchain.get("files", []) if isinstance(item, dict)]
    source = quickjs_report.get("source") or {}
    patches = [{key: item.get(key) for key in ("path", "sha256")}
               for item in source.get("patches", []) if isinstance(item, dict)]
    ape_source = ape_report.get("source") or {}
    ape_files = [{key: (_path_token(str(item.get(key, "")), root) if key == "path" else item.get(key))
                  for key in ("path", "sha256", "size_bytes", "git_blob_sha1")}
                 for item in ape_source.get("files", []) if isinstance(item, dict)]
    loader_acquisition = loaders_report.get("acquisition") or {}
    loaders = _read_json(output_dir / "loaders" / "helpers.json") or {}
    loader_sources = [{"file": Path(item["path"]).name, "sha256": item["sha256"]}
                      for item in (loaders.get("source") or {}).get("inputs", [])]
    compiler_identity = {key: value for key, value in toolchain.items()
                         if key in {"compiler", "compilers", "versions", "version", "binutils", "zig"}}
    linker_identity = {key: value for key, value in toolchain.items()
                       if "link" in key.lower() or key in {"ld", "lld"}}
    env = _normalized_environment(root)
    lock_path = root / "toolchains" / "qaplet.lock.json"
    return {
        "schema_version": 1,
        "source_tree_digest": _json_digest(plan.get("source", {}).get("tree", "")),
        "submodule_state_digest": _git_submodule_digest(root),
        "toolchain_lock_digest": _file_digest(lock_path),
        "toolchain_archive_digest": archive or "",
        "toolchain_expanded_tree_digest": _json_digest(expanded_files),
        "quickjs_tree_digest": source.get("git_tree_oid", ""),
        "patchset_digest": _json_digest(patches),
        "ape_helper_digest": _json_digest({"commit": ape_source.get("commit", ""), "files": ape_files}),
        "loader_input_digest": _json_digest({"sources": loader_sources, "sha256": loader_acquisition.get("sha256", ""),
                                               "size_bytes": loader_acquisition.get("size_bytes", 0),
                                               "url": loader_acquisition.get("url", "")}),
        "build_script_digest": _build_script_digest(root),
        "recipe_digest": _json_digest({"cosmocc": _read_json(lock_path),
                                        "quickjs": {"lock_sha256": source.get("lock_sha256", ""), "commit": source.get("commit", "")},
                                        "patches": patches}),
        "compiler_identity_digest": _json_digest(compiler_identity),
        "linker_identity_digest": _json_digest(linker_identity),
        "normalized_environment": env["values"],
        "normalized_path_digest": env["path_digest"],
        "normalized_environment_digest": env["digest"],
    }


def _digest_layers(input_summary: dict[str, Any], layers: dict[str, list]) -> dict[str, str]:
    canonical_fields = {key: value for key, value in input_summary.items()
                        if key not in {"normalized_environment", "normalized_path_digest", "normalized_environment_digest"}}
    return {"canonical_input_digest": _json_digest(canonical_fields),
            "portable_artifact_digest": _json_digest(layers["portable_canonical"]),
            "host_derived_semantic_digest": _json_digest(layers["host_derived"]),
            "diagnostic_lineage_digest": _json_digest(layers["diagnostic_only"])}


def build(plan: dict[str, Any], output_dir: Path, files: list[Path] | None = None, scan: bool = False) -> dict[str, Any]:
    if plan.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("portable producer requires semantic plan schema version 2")
    output_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    layers = {"portable_canonical": [], "host_derived": [], "diagnostic_only": []}
    selected_files = files or []
    if scan:
        # The external SDK fixture consumes its own nested manifest.
        generated = {output_dir / name for name in ("manifest.json", "producer.json")}
        selected_files = [path for path in sorted(output_dir.rglob("*"))
                          if path.is_file() and path not in generated]
    for path in selected_files:
        if not path.is_file():
            raise ValueError("producer input is not a file: " + str(path))
        try:
            name = path.resolve().relative_to(output_dir.resolve()).as_posix()
        except ValueError:
            name = path.name
        kind = artifact_class(name)
        logical = re.sub(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}", "<uuid>", name)
        if kind == "host_derived":
            metadata = _inspection(path)
            sha256, size = metadata["sha256"], metadata["size_bytes"]
            if not sha256:
                raise ValueError("missing loader input: " + name)
            layers[kind].append({"name": logical, "semantic_digest": _semantic_digest(metadata)})
        else:
            sha256, size = _sha256(path)
            layers[kind].append({"name": logical, "sha256": sha256, "size_bytes": size})
        entries.append({"name": name, "sha256": sha256, "size_bytes": size})
    manifest_body = {"schema_version": 1, "artifact_kind": "portable_supply",
                     "source_commit": plan.get("source", {}).get("commit", os.environ.get("GITHUB_SHA", "")),
                     "source_tree": plan.get("source", {}).get("tree", ""),
                     "origin": plan.get("source", {}),
                     "plan_id": plan.get("plan_id", ""), "producer": entries,
                     "selected_contracts": [item["id"] for item in plan.get("contracts", [])],
                     "selected_targets": list(plan.get("targets", [])),
                     "workloads": list(plan.get("workloads", [])),
                     "delivery_intent": plan.get("delivery_intent"), "verification_level": plan.get("verification_level")}
    manifest_body["input_summary"] = _input_summary(output_dir, plan)
    manifest_body["digest_layers"] = _digest_layers(manifest_body["input_summary"], layers)
    manifest_body["manifest_sha256"] = hashlib.sha256(json.dumps(manifest_body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    path = output_dir / "manifest.json"
    path.write_text(json.dumps(manifest_body, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest_body


def distribute_loaders(plan, supply):
    from input_lock import consume_identity, check_loader_bundle, same_content
    from startup import linux_loader_entries
    from verification_catalog import load_targets
    from workflow_support import identity, read_json, write_json

    directory = supply / "loaders"
    targets = load_targets()
    from verification_plan import standalone
    supplemental = "darwin_native" in plan.get("artifacts", ())
    if supplemental:
        from verification_catalog import validate_platforms
        validate_platforms(plan)
    if (not plan["targets"] or set(plan["targets"]) - targets.keys()
            or ("linux-x64" not in plan["targets"] and not standalone(plan) and not supplemental)):
        raise ValueError("Invalid native loader selection")
    producer = read_json(supply / "core/build-info.json")
    if (producer["status"], producer["report_kind"], producer["host"]["os"]) != ("pass", "ape-build", "Linux"):
        raise ValueError("Native loaders require the successful Linux APE producer")
    locked = consume_identity(producer, {})
    portable = producer["portable_helpers"]
    if "evidence_bundle" in plan.get("artifacts", ()) or any(targets[t].os_family == "darwin" for t in plan["targets"]):
        bundle = read_json(directory / "helpers.json")
        if bundle["status"] != "pass" or bundle["operation"] != "build":
            raise ValueError("Full loader build required for macOS")
        consume_identity(bundle, {})
        check_loader_bundle(bundle, locked, portable["loader"])
        return
    launcher = producer["build"]["launcher"]
    entries = linux_loader_entries(launcher, portable, locked)
    directory.mkdir()
    for entry in entries:
        path = directory / entry["file"]
        shutil.copyfile(entry["path"], path)
        if not same_content(identity(path), entry):
            raise ValueError("Distributed ELF bytes differ from the portable producer")
    write_json(directory / "helpers.json", dict(
        schema_version=1, report_kind="ape-loaders", operation="distribute", status="pass",
        host=producer["host"], input_lock=producer["input_lock"], helpers=entries,
        source={"launcher": launcher, "inputs": [launcher, portable["loader"]]}))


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
            if args.operation == "build-supply" and args.scan:
                from verification_public_c import HANDOFF
                handoff = args.output / HANDOFF
                if handoff.is_file():
                    from workflow_support import identity
                    if identity(args.output / "loaders/helpers.json") != _read_json(handoff)["loaders"]:
                        raise ValueError("Loader manifest changed after client builds")
                elif plan["targets"] != ["win-x64"]:
                    distribute_loaders(plan, args.output)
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
