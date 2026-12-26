#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Classify and inspect common producer files from two manifests.

Portable artifacts, including the SDK, require byte identity. Native loader
bundles and diagnostic records have separate comparison policies.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import stat
import struct
import zipfile
from pathlib import Path
from typing import Any, Mapping


def _json_digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def artifact_class(name: str) -> str:
    path = name.replace("\\", "/").lower()
    if path.startswith("loaders/"):
        return "host_derived"
    if (path.endswith((".com", ".elf", ".macho", "qaplet-sdk.zip"))
            or path.startswith(("core/artifacts/", "m2-probes/")) and path.endswith(".exe")
            or path.startswith("sdk/artifacts/") and path.endswith(".tgz")):
        return "portable_canonical"
    return "diagnostic_only"


def _file_type(data: bytes) -> str:
    if data.startswith(b"\x7fELF"):
        return "ELF/APE"
    if data.startswith(b"MZ"):
        return "PE/APE"
    if data[:4] in {b"\xfe\xed\xfa\xce", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xcf\xfa\xed\xfe"}:
        return "Mach-O"
    if data.startswith(b"PK\x03\x04"):
        return "ZIP archive"
    if data.startswith(b"\x1f\x8b"):
        return "gzip archive"
    if data.startswith(b"7z\xbc\xaf\x27\x1c"):
        return "7z archive"
    return "text" if b"\x00" not in data[:4096] else "binary"


def _elf_metadata(data: bytes) -> dict[str, Any]:
    result: dict[str, Any] = {"class": None, "endianness": None, "entry_point": None,
                              "sections": [], "section_digest": "", "load_segments": [],
                              "symbols_digest": "", "rpath": [], "runpath": [], "build_id": None}
    if not data.startswith(b"\x7fELF") or len(data) < 64:
        return result
    elf_class = data[4]
    endian = "little" if data[5] == 1 else "big"
    order = "<" if endian == "little" else ">"
    result["class"] = "ELF32" if elf_class == 1 else "ELF64" if elf_class == 2 else f"ELF{elf_class}"
    result["endianness"] = endian
    try:
        if elf_class == 2:
            entry, phoff, shoff = struct.unpack_from(order + "QQQ", data, 24)
            phentsize, phnum, shentsize, shnum, shstrndx = struct.unpack_from(order + "HHHHH", data, 54)
            phfmt = order + "IIQQQQQQ"
            shfmt = order + "IIQQQQIIQQ"
        else:
            entry, phoff, shoff = struct.unpack_from(order + "III", data, 24)
            phentsize, phnum, shentsize, shnum, shstrndx = struct.unpack_from(order + "HHHHH", data, 42)
            phfmt = order + "IIIIIIII"
            shfmt = order + "IIIIIIIIII"
        result["entry_point"] = f"0x{entry:x}"
        for index in range(min(phnum, 256)):
            offset = phoff + index * phentsize
            if offset + struct.calcsize(phfmt) > len(data):
                break
            fields = struct.unpack_from(phfmt, data, offset)
            if elf_class == 2:
                p_type, flags, p_offset, vaddr, _paddr, filesz, memsz, align = fields
            else:
                p_type, p_offset, vaddr, _paddr, filesz, memsz, flags, align = fields
            if p_type == 1:
                result["load_segments"].append({"offset": p_offset, "vaddr": vaddr, "filesz": filesz,
                                                "memsz": memsz, "flags": flags, "align": align})
        sections: list[dict[str, Any]] = []
        raw_sections: list[tuple[int, int, int, int, int, int, int]] = []
        for index in range(min(shnum, 4096)):
            offset = shoff + index * shentsize
            if offset + struct.calcsize(shfmt) > len(data):
                break
            fields = struct.unpack_from(shfmt, data, offset)
            if elf_class == 2:
                name, kind, flags, addr, file_offset, size, _link, _info, align, entsize = fields
            else:
                name, kind, flags, addr, file_offset, size, _link, _info, align, entsize = fields
            raw_sections.append((name, kind, flags, addr, file_offset, size, entsize))
        names = b""
        if 0 <= shstrndx < len(raw_sections):
            _, _, _, _, string_offset, string_size, _ = raw_sections[shstrndx]
            names = data[string_offset:string_offset + string_size]
        for index, (name_offset, kind, flags, addr, file_offset, size, entsize) in enumerate(raw_sections):
            end = names.find(b"\\0", name_offset) if name_offset < len(names) else -1
            name = names[name_offset:end].decode("utf-8", "replace") if end >= 0 else f"section-{index}"
            sections.append({"index": index, "name": name, "type": kind, "flags": flags,
                             "address": addr, "offset": file_offset, "size": size, "entry_size": entsize})
            if name in {".symtab", ".dynsym"} and file_offset + size <= len(data):
                result["symbols_digest"] = hashlib.sha256((result["symbols_digest"] + hashlib.sha256(data[file_offset:file_offset + size]).hexdigest()).encode()).hexdigest()
        result["sections"] = sections
        result["section_digest"] = _json_digest([{key: section[key] for key in ("name", "type", "flags", "size", "entry_size")} for section in sections])
        build_ids = re.findall(rb"[0-9a-fA-F]{32,64}", data[: min(len(data), 4 * 1024 * 1024)])
        result["build_id"] = build_ids[0].decode() if build_ids else None
    except (struct.error, ValueError, IndexError):
        result["parse_error"] = "invalid_or_truncated_elf"
    return result


def _native_metadata(data: bytes, artifact_type: str) -> dict[str, Any]:
    """Provide header/section facts for PE/APE and Mach-O slices as well."""
    result: dict[str, Any] = {"header": {}, "sections": [], "symbols_digest": "",
                              "entry_point": None, "load_segments": [], "rpath": [],
                              "runpath": [], "build_id": None}
    if artifact_type == "PE/APE":
        result["header"] = {"magic": data[:2].decode("latin1", "replace")}
        pe = data.find(b"PE\x00\x00")
        if pe >= 0 and pe + 24 <= len(data):
            machine, section_count, timestamp, _symbol_ptr, _symbol_count, optional_size, characteristics = struct.unpack_from("<HHIIIHH", data, pe + 4)
            result["header"].update({"pe_offset": pe, "machine": machine, "section_count": section_count,
                                     "timestamp": timestamp, "characteristics": characteristics})
            optional = pe + 24
            if optional + optional_size <= len(data) and optional_size >= 32:
                magic = struct.unpack_from("<H", data, optional)[0]
                entry_offset = 16
                image_offset = 24 if magic == 0x10B else 24
                result["entry_point"] = f"0x{struct.unpack_from('<I', data, optional + entry_offset)[0]:x}"
                result["header"]["optional_magic"] = magic
                result["header"]["image_base"] = struct.unpack_from("<I" if magic == 0x10B else "<Q", data, optional + image_offset)[0]
            section_table = optional + optional_size
            for index in range(min(section_count, 256)):
                offset = section_table + index * 40
                if offset + 40 > len(data):
                    break
                name = data[offset:offset + 8].split(b"\0", 1)[0].decode("latin1", "replace")
                virtual_size, virtual_address, raw_size, raw_offset = struct.unpack_from("<IIII", data, offset + 8)
                result["sections"].append({"name": name, "virtual_size": virtual_size, "virtual_address": virtual_address,
                                           "raw_size": raw_size, "raw_offset": raw_offset})
    elif artifact_type == "Mach-O" and len(data) >= 32:
        magic = data[:4].hex()
        result["header"] = {"magic": magic, "cpu_type": struct.unpack_from(">I", data, 4)[0],
                            "cpu_subtype": struct.unpack_from(">I", data, 8)[0],
                            "file_type": struct.unpack_from(">I", data, 12)[0],
                            "command_count": struct.unpack_from(">I", data, 16)[0]}
        result["entry_point"] = None
    return result


def _inspection(path: Path) -> dict[str, Any]:
    exists = path.is_file()
    data = path.read_bytes() if exists else b""
    artifact_type = _file_type(data)
    mode = stat.S_IMODE(path.stat().st_mode) if exists else None
    strings = re.findall(rb"[ -~]{4,}", data[: min(len(data), 32 * 1024 * 1024)])
    path_strings = sorted({item.decode("utf-8", "replace") for item in strings
                           if re.search(r"(?:[A-Za-z]:[\\/]|/(?:home|mnt|tmp|var|opt|workspace|build)/)", item.decode("utf-8", "replace"))})
    timestamps = sorted({item.decode() for item in re.findall(rb"20[0-9]{2}[-/:][0-9]{1,2}[-/:][0-9]{1,2}(?:[ T][0-9:.+-]+)?", data)})
    random_identifiers = sorted({item.decode() for item in re.findall(rb"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", data)})
    metadata = {"file_type": artifact_type, "size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest() if exists else "",
                "permissions": oct(mode) if mode is not None else None, "symlink": path.is_symlink(),
                "embedded_paths": path_strings[:200], "timestamps": timestamps[:100],
                "random_identifiers": random_identifiers[:100],
                "compression": "zip" if artifact_type == "ZIP archive" else "gzip" if artifact_type == "gzip archive" else None,
                "archive_entries": []}
    if artifact_type.startswith("ELF"):
        metadata.update(_elf_metadata(data))
    elif artifact_type in {"PE/APE", "Mach-O"}:
        metadata.update(_native_metadata(data, artifact_type))
    if artifact_type == "ZIP archive" and exists:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                metadata["archive_entries"] = [{"name": item.filename, "date_time": item.date_time,
                                                "size": item.file_size, "compress_size": item.compress_size}
                                               for item in archive.infolist()]
        except (OSError, zipfile.BadZipFile):
            metadata["archive_error"] = "invalid_zip"
    return metadata


def _semantic_digest(metadata: Mapping[str, Any]) -> str:
    """Preserve all archive bytes. Only native loader comparisons use structural facts."""
    if metadata.get("file_type") == "ZIP archive":
        return metadata["sha256"]
    facts = {key: metadata.get(key) for key in
             ("file_type", "size_bytes", "class", "endianness", "entry_point", "section_digest",
              "symbols_digest", "load_segments", "rpath", "runpath", "build_id")}
    if metadata.get("file_type") in {"PE/APE", "Mach-O"}:
        facts["embedded_path_count"] = len(metadata.get("embedded_paths", []))
    return _json_digest(facts)


def _load(path: Path) -> dict[str, Mapping[str, Any]]:
    from workflow_support import parse_evidence_json
    entries = parse_evidence_json(path.read_bytes())["producer"]
    if not isinstance(entries, list) or not entries:
        raise ValueError("Empty producer inventory")
    files = {}
    for item in entries:
        name = item["name"]
        if (not isinstance(name, str) or Path(name).as_posix() != name or Path(name).is_absolute()
                or name in ("", ".") or ".." in Path(name).parts or ":" in name or "\\" in name
                or name in files or not re.fullmatch("[0-9a-f]{64}", item["sha256"])):
            raise ValueError("Invalid or duplicate producer file")
        files[name] = item
    return files


def build_report(left_manifest: Path, right_manifest: Path, left_root: Path, right_root: Path) -> dict[str, Any]:
    left, right = _load(left_manifest), _load(right_manifest)
    if left.keys() != right.keys():
        raise ValueError("Producer inventories differ")
    from workflow_support import identity
    for root, entries in ((left_root, left), (right_root, right)):
        for name, expected in entries.items():
            original = root / name
            if not original.is_file() or original.resolve() != root.resolve() / name:
                raise ValueError("Missing or aliased producer file: " + name)
            measured = identity(original)
            if type(expected.get("size_bytes")) is not int or any(
                    measured[k] != expected.get(k) for k in ("sha256", "size_bytes")):
                raise ValueError("Producer inventory differs from original: " + name)
    common = sorted(left)
    differing = [name for name in common if left[name].get("sha256") != right[name].get("sha256")]
    records = []
    for name in differing:
        kind = artifact_class(name)
        left_path, right_path = left_root / name, right_root / name
        left_meta, right_meta = _inspection(left_path), _inspection(right_path)
        left_semantic = _semantic_digest(left_meta)
        right_semantic = _semantic_digest(right_meta)
        semantic_equal = left_semantic == right_semantic
        if kind == "portable_canonical":
            difference_kind, policy, blocking = "portable_artifact_byte_difference", "artifact_reproducible", True
            evidence = ["same relative path has different sha256", "portable output requires byte identity under canonical policy"]
        elif kind == "host_derived":
            difference_kind, policy, blocking = ("host_derived_metadata_difference" if semantic_equal else "host_derived_semantic_difference"), "host_semantic_reproducible", not semantic_equal
            evidence = ["host launcher or native loader is runner-derived", "header, entry, load-segment and embedded-path evidence must agree"]
            if semantic_equal:
                evidence.append("native loader structural facts agree")
        else:
            difference_kind, policy, blocking = "diagnostic_metadata_difference", "lineage_reproducible", False
            evidence = ["report, log, map, source or debug file is diagnostic-only", "difference is retained for lineage and does not block product bytes"]
        records.append({"path": name, "artifact_class": kind, "policy": policy, "blocking": blocking,
                        "left": {"manifest": left[name], "inspection": left_meta},
                        "right": {"manifest": right[name], "inspection": right_meta},
                        "difference_kind": difference_kind, "evidence": evidence,
                        "semantic_digest": {"left": left_semantic, "right": right_semantic, "equal": semantic_equal}})
    counts: dict[str, int] = {}
    for record in records:
        counts[record["artifact_class"]] = counts.get(record["artifact_class"], 0) + 1
    unknown = [name for name in differing if artifact_class(name) not in {"portable_canonical", "host_derived", "diagnostic_only"}]
    blocking = [record["path"] for record in records if record["blocking"]]
    return {"schema_version": 1, "left_manifest": str(left_manifest), "right_manifest": str(right_manifest),
            "common_files": len(common), "differing_common_files": len(differing), "unknown_files": unknown,
            "classification_counts": counts, "blocking_files": blocking, "records": records,
            "status": "fail" if unknown or blocking else "pass"}


def compare_sdk(left_manifest, right_manifest, left_root, right_root, *, origin=None, supply=None):
    """Recheck both original distributions before comparing the complete ZIP."""
    import sdk
    from workflow_support import parse_evidence_json

    ci = sdk.ci_facts() if origin is None else origin
    builds = []
    for manifest, root in ((left_manifest, left_root), (right_manifest, right_root)):
        raw = manifest.read_bytes()
        build = parse_evidence_json(raw)
        recipe = build["sdk_recipe"]
        if (build["scope"] != "build" or build["status"] != "pass" or recipe["working_tree_dirty"] is not False
                or (ci and (recipe["git_commit"] != ci["commit"] or any(
                    build["ci"][key] != ci[key] for key in ("commit", "run_id", "run_attempt"))))):
            raise ValueError("SDK build origin differs")
        if supply is not None:
            if build["input_lock"]["sha256"] != origin["inputs"]:
                raise ValueError("SDK input lock differs from plan")
            if root == left_root:
                produced = {name.removeprefix("sdk/artifacts/"): (item["sha256"], item["size_bytes"])
                            for name, item in supply.items() if name.startswith("sdk/artifacts/")}
                if produced != {item["file"]: (item["sha256"], item["size_bytes"]) for item in build["distribution"]}:
                    raise ValueError("SDK supply differs from distribution")
        files = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
        if files != {item["file"] for item in build["distribution"]}:
            raise ValueError("Unexpected SDK distribution inventory")
        sdk.check_package(build, root)
        builds.append((build, hashlib.sha256(raw).hexdigest()))
    (left, first_digest), (right, second_digest) = builds
    if (left_root.samefile(right_root) or left["report_id"] == right["report_id"]
            or left["build_directory"] == right["build_directory"]):
        raise ValueError("Two independent SDK builds required")
    if (left["sdk_recipe"] != right["sdk_recipe"] or left["input_lock"]["sha256"] != right["input_lock"]["sha256"]
            or left["package"] != right["package"]):
        raise ValueError("SDK recipe, input lock or archive bytes differ")
    # Linker maps and command logs contain absolute build paths. Compare the
    # delivered SDK, default CLI and ARM loader directly, including their names.
    def products(build):
        return {item["file"]: (item["sha256"], item["size_bytes"]) for item in build["distribution"]
                if item["file"] in ("qaplet-sdk.zip", "qaplet.com", "ape-aarch64.elf")}

    if len(products(left)) != 3 or products(left) != products(right):
        raise ValueError("SDK distribution bytes differ")
    return dict(status="pass", commit=left["sdk_recipe"]["git_commit"], builds=[first_digest, second_digest],
                members=len(left["package"]["members"]), sha256=left["package"]["sha256"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", action="store_true", help="Compare independent SDK builds and sealed packages")
    parser.add_argument("--left-manifest", type=Path, required=True)
    parser.add_argument("--right-manifest", type=Path, required=True)
    parser.add_argument("--left-root", type=Path, required=True)
    parser.add_argument("--right-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    compare = compare_sdk if args.sdk else build_report
    from build_ape import BuildError
    try:
        result = compare(args.left_manifest, args.right_manifest, args.left_root, args.right_root)
    except (BuildError, OSError, KeyError, TypeError, ValueError, zipfile.BadZipFile) as exc:
        result = dict(status="fail", reason=str(exc))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.sdk or "reason" in result:
        print(json.dumps(result))
        return int(result["status"] != "pass")
    print(json.dumps({"status": result["status"], "differing_common_files": result["differing_common_files"],
                      "blocking_files": len(result["blocking_files"]), "unknown_files": len(result["unknown_files"])}))
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
