# SPDX-License-Identifier: MIT
"""Supply the historical Runtime Preview matrix only to R1 reader tests."""
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
MATRIX_SHA256 = "5bb058d1af8fb98486888d7837697f8334b914d6f67f28264179b2a158ffef87"


def runtime_preview_tree(root):
    from input_lock import MANIFESTS, RECIPE_PATHS
    import capabilities

    # Reconstruct only the historical projection. The published digest below
    # still covers every byte, including order and formatting of the old rows.
    matrix = json.loads((ROOT / "compat/matrix.json").read_bytes())
    matrix["identity"]["version"] = "0.1.0-alpha.1"
    later_cases = {"crypto-stream", "crypto-vectors", "crypto-subset", "fsync"}
    later_entries = {"sync-fsyncSync", "sync-fsync", "sync-FileHandle.prototype.sync"}
    matrix["cases"] = [case for case in matrix["cases"] if case["id"] not in later_cases]
    matrix["entries"] = [row for row in matrix["entries"] if row["id"] not in later_entries]
    raw = (json.dumps(matrix, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if hashlib.sha256(raw).hexdigest() != MATRIX_SHA256:
        raise ValueError("Expected the original v0.1.0-alpha.1 matrix")
    (root / "compat").mkdir(parents=True)
    (root / "compat/matrix.json").write_bytes(raw)
    lock = "toolchains/qaplet.lock.json"
    files = {lock, *MANIFESTS.values(), *RECIPE_PATHS, "compat/matrix.schema.json",
             "toolchains/node-oracle.lock.json", "src/node_buffer.js", "include/qaplet.h",
             *(case["source"] for case in json.loads(raw)["cases"]),
             *(row["path"] for row in json.loads((ROOT / lock).read_bytes())["metadata"])}
    for name in files:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, root / name)
    # Recreate the original three export tables only inside the synthetic
    # checkout. Both initial generation and check_source use the real reader.
    import node_files_types as fs
    from unittest.mock import patch
    generate = capabilities.generate

    def headers(check=False):
        with patch.dict(fs.METHODS), patch.dict(fs.FILE_HANDLE), patch.dict(fs.IMPLEMENTED):
            for name in ("fsyncSync", "fsync"):
                del fs.METHODS[name]
                del fs.IMPLEMENTED["node:fs", name]
            del fs.FILE_HANDLE["sync"]
            del fs.IMPLEMENTED["node:fs/promises", "FileHandle.prototype.sync"]
            generate(check=check, root=root)
            names = capabilities.outputs(matrix, raw)
        hashes = {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in names}
        if hashlib.sha256(json.dumps(hashes, sort_keys=True).encode("ascii")).hexdigest() != (
                "8c0a238f1f945c2a06ef5d4405af19a6b1b67a12a85cbeb56d01e3ca8c96d4a3"):
            raise ValueError("Historical Runtime Preview output drift")

    headers()
    return headers
