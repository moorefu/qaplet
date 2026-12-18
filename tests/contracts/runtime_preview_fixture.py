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

    raw = (ROOT / "compat/matrix.json").read_bytes().replace(
        b'"version": "0.2.0-alpha.2"', b'"version": "0.1.0-alpha.1"', 1)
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
    capabilities.generate(root=root)
