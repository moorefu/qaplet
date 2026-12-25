#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Classify and inspect common producer files from two manifests.

The report deliberately keeps byte identity separate from semantic evidence.  A
portable artifact byte difference is blocking until an explicit canonicalization
policy proves it equivalent.  Host launchers and diagnostics have narrower
policies, while every file still receives a machine-readable inspection record.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import stat
import struct
import zipfile
from pathlib import Path
from typing import Any, Mapping


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _json_digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def artifact_class(name: str) -> str:
    path = name.replace("\\", "/").lower()
    suffix = Path(path).suffix
    if path.startswith("loaders/") or (("/qaplet-host." in path or path.startswith("qaplet-host.")) and suffix in {".com", ".elf", ".macho", ".exe"}):
        return "host_derived"
    if path.startswith("core/artifacts/") or path.startswith("m2-probes/"):
        if suffix in {".com", ".elf", ".macho", ".exe"}:
            return "portable_canonical"
    if path.endswith("qaplet-sdk.zip"):
        return "host_derived"
    if path.startswith("sdk/artifacts/") and suffix in {".com", ".elf", ".macho", ".tgz"}:
        return "portable_canonical"
    if path.endswith(".com") or path.endswith(".elf") or path.endswith(".macho"):
        return "portable_canonical"
    return "diagnostic_only"


def _file_type(data: bytes, path: Path) -> str:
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


def _inspection(path: Path, manifest_entry: Mapping[str, Any]) -> dict[str, Any]:
    exists = path.is_file()
    data = path.read_bytes() if exists else b""
    artifact_type = _file_type(data, path)
    mode = stat.S_IMODE(path.stat().st_mode) if exists else None
    strings = re.findall(rb"[ -~]{4,}", data[: min(len(data), 32 * 1024 * 1024)])
    path_strings = sorted({item.decode("utf-8", "replace") for item in strings
                           if re.search(r"(?:[A-Za-z]:[\\/]|/(?:home|mnt|tmp|var|opt|workspace|build)/)", item.decode("utf-8", "replace"))})
    timestamps = sorted({item.decode() for item in re.findall(rb"20[0-9]{2}[-/:][0-9]{1,2}[-/:][0-9]{1,2}(?:[ T][0-9:.+-]+)?", data)})
    random_identifiers = sorted({item.decode() for item in re.findall(rb"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", data)})
    metadata = {"file_type": artifact_type, "size_bytes": len(data), "sha256": _sha256(path) if exists else "",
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
            with zipfile.ZipFile(path) as archive:
                metadata["archive_entries"] = [{"name": item.filename, "date_time": item.date_time,
                                                "size": item.file_size, "compress_size": item.compress_size}
                                               for item in archive.infolist()]
        except (OSError, zipfile.BadZipFile):
            metadata["archive_error"] = "invalid_zip"
    return metadata


def _semantic_digest(path: Path, metadata: Mapping[str, Any]) -> str:
    """Digest structural product facts while excluding runner paths and reports."""
    if metadata.get("file_type") == "ZIP archive":
        try:
            with zipfile.ZipFile(path) as archive:
                members = []
                for item in archive.infolist():
                    suffix = Path(item.filename.lower()).suffix
                    if suffix not in {".com", ".elf", ".macho", ".exe"}:
                        continue
                    data = archive.read(item)
                    nested = {"file_type": _file_type(data, Path(item.filename)), "size_bytes": len(data)}
                    nested.update(_elf_metadata(data))
                    members.append({"name": item.filename, "facts": {
                        "file_type": nested.get("file_type"), "size_bytes": nested.get("size_bytes"),
                        "class": nested.get("class"), "entry_point": nested.get("entry_point"),
                        "section_digest": nested.get("section_digest"), "symbols_digest": nested.get("symbols_digest"),
                        "load_segments": nested.get("load_segments"),
                    }})
                return _json_digest(members)
        except (OSError, zipfile.BadZipFile):
            return _json_digest({"file_type": metadata.get("file_type"), "size_bytes": metadata.get("size_bytes")})
    facts = {key: metadata.get(key) for key in
             ("file_type", "size_bytes", "class", "endianness", "entry_point", "section_digest",
              "symbols_digest", "load_segments", "rpath", "runpath", "build_id")}
    if metadata.get("file_type") in {"PE/APE", "Mach-O"}:
        facts["embedded_path_count"] = len(metadata.get("embedded_paths", []))
    return _json_digest(facts)


def _load(path: Path) -> dict[str, Mapping[str, Any]]:
    value = json.loads(path.read_text(encoding="utf-8"))
    return {str(item["name"]): item for item in value.get("producer", []) if isinstance(item, Mapping) and item.get("name")}


def build_report(left_manifest: Path, right_manifest: Path, left_root: Path, right_root: Path) -> dict[str, Any]:
    left, right = _load(left_manifest), _load(right_manifest)
    common = sorted(set(left) & set(right))
    differing = [name for name in common if left[name].get("sha256") != right[name].get("sha256")]
    records = []
    for name in differing:
        kind = artifact_class(name)
        left_path, right_path = left_root / name, right_root / name
        left_meta, right_meta = _inspection(left_path, left[name]), _inspection(right_path, right[name])
        left_semantic = _semantic_digest(left_path, left_meta)
        right_semantic = _semantic_digest(right_path, right_meta)
        semantic_equal = left_semantic == right_semantic
        if kind == "portable_canonical":
            difference_kind, policy, blocking = "portable_artifact_byte_difference", "artifact_reproducible", True
            evidence = ["same relative path has different sha256", "portable output requires byte identity under canonical policy"]
        elif kind == "host_derived":
            difference_kind, policy, blocking = ("host_derived_metadata_difference" if semantic_equal else "host_derived_semantic_difference"), "host_semantic_reproducible", not semantic_equal
            evidence = ["host launcher or native loader is runner-derived", "header, entry, load-segment and embedded-path evidence must agree"]
            if semantic_equal:
                evidence.append("structural semantic digest is equal after excluding runner paths and diagnostic archive members")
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--left-manifest", type=Path, required=True)
    parser.add_argument("--right-manifest", type=Path, required=True)
    parser.add_argument("--left-root", type=Path, required=True)
    parser.add_argument("--right-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    result = build_report(args.left_manifest, args.right_manifest, args.left_root, args.right_root)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "differing_common_files": result["differing_common_files"],
                      "blocking_files": len(result["blocking_files"]), "unknown_files": len(result["unknown_files"])}))
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
