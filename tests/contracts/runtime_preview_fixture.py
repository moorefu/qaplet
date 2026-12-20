# SPDX-License-Identifier: MIT
"""Supply the historical Runtime Preview matrix only to R1 reader tests."""
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
MATRIX_SHA256 = "5bb058d1af8fb98486888d7837697f8334b914d6f67f28264179b2a158ffef87"
HISTORICAL_ROOT = ROOT / "tests/fixtures/runtime-preview-alpha1"
HISTORICAL_MATRIX = HISTORICAL_ROOT / "compat/matrix.json"
HISTORICAL_OUTPUTS = (
    "src/capabilities_generated.h", "src/version_generated.h",
    "types/cjs-types.d.ts", "types/cjs.d.ts", "types/node-abort.d.ts",
    "types/node-buffer.d.ts", "types/node-checkpoints.d.ts",
    "types/node-child_process.d.ts", "types/node-errors.d.ts",
    "types/node-events.d.ts", "types/node-format.d.ts", "types/node-fs.d.ts",
    "types/node-module.d.ts", "types/node-os.d.ts", "types/node-path.d.ts",
    "types/node-performance.d.ts", "types/node-process.d.ts",
    "types/node-readline.d.ts", "types/node-stream.d.ts", "types/node-timers.d.ts",
    "types/node-tty.d.ts", "types/node-url.d.ts", "types/node-util.d.ts",
)


def runtime_preview_tree(root):
    from input_lock import MANIFESTS, RECIPE_PATHS

    # Read the immutable historical bytes directly. The current main matrix is
    # a separate contract and must not be projected into the release identity.
    raw = HISTORICAL_MATRIX.read_bytes()
    matrix = json.loads(raw)
    if hashlib.sha256(raw).hexdigest() != MATRIX_SHA256:
        raise ValueError("historical release identity mismatch")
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
    def headers(check=False):
        # Historical generated declarations are immutable release inputs. The
        # current generator is validated by the current-main contract, while
        # this reader checks the archived Alpha.1 bytes directly.
        names = HISTORICAL_OUTPUTS
        for name in names:
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            expected = HISTORICAL_ROOT / name
            if not check:
                shutil.copyfile(expected, target)
            elif not target.is_file() or target.read_bytes() != expected.read_bytes():
                raise ValueError("historical release identity mismatch: " + name)
        hashes = {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in names}
        if hashlib.sha256(json.dumps(hashes, sort_keys=True).encode("ascii")).hexdigest() != (
                "8c0a238f1f945c2a06ef5d4405af19a6b1b67a12a85cbeb56d01e3ca8c96d4a3"):
            raise ValueError("historical release identity mismatch")

    headers()
    return headers
