# SPDX-License-Identifier: MIT
"""Supply the historical Runtime Preview matrix only to R1 reader tests."""
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace
import zipfile

ROOT = Path(__file__).resolve().parents[2]
MATRIX_SHA256 = "5bb058d1af8fb98486888d7837697f8334b914d6f67f28264179b2a158ffef87"
INPUTS_SHA256 = "ff2f3eee372123125adc02fa8b6f9333081be9552b2229c199b15481be0061e2"
DECLARATIONS_SHA256 = "fa919adbbd876ef2e020ad5edcc31f643792ce1678095d1b38b3a123b23331e5"
LOCK_SHA256 = "d5a03e5fd7f716d68c83ce3ac3ad2a02fe6117fd30ff2c81c5bd3f584932ac16"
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


def preview_environment():
    # The child's checkout is the original pinned Alpha, independent of any
    # candidate authorization in the current product's test process.
    return {k: v for k, v in os.environ.items()
            if k not in ("QAPLET_VALIDATION_LOCK_SHA256", "QAPLET_VALIDATION_REF")}


def runtime_preview_tree(root):
    from input_lock import InputLock

    raw = HISTORICAL_MATRIX.read_bytes()
    archive = (HISTORICAL_ROOT / "inputs.zip").read_bytes()
    if hashlib.sha256(raw).hexdigest() != MATRIX_SHA256 or hashlib.sha256(archive).hexdigest() != INPUTS_SHA256:
        raise ValueError("historical release identity mismatch")
    declarations = (HISTORICAL_ROOT / "declaration-inputs.zip").read_bytes()
    if hashlib.sha256(declarations).hexdigest() != DECLARATIONS_SHA256:
        raise ValueError("historical declaration inputs mismatch")
    matrix = json.loads(raw)
    # Keep the readers under test current. The Alpha generator imports
    # its own provider tables and validates the matching Buffer source.
    shutil.copytree(ROOT / "scripts", root / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    (root / "tests/fixtures/node-exceptions").mkdir(parents=True)
    (root / "compat").mkdir(parents=True)
    (root / "compat/matrix.json").write_bytes(raw)
    # This fixture predates VERSION. Only the digest-checked Alpha input may supply it.
    (root / "VERSION").write_bytes((matrix["identity"]["version"] + "\n").encode("ascii"))
    for payload in (archive, declarations):
        with zipfile.ZipFile(io.BytesIO(payload)) as frozen:
            frozen.extractall(root)
    lock = root / "toolchains/qaplet.lock.json"
    if hashlib.sha256(lock.read_bytes()).hexdigest() != LOCK_SHA256:
        raise ValueError("historical lock mismatch")
    inputs = json.loads(lock.read_bytes())
    files = {"compat/matrix.schema.json", "toolchains/node-oracle.lock.json", "include/qaplet.h",
             *(case["source"] for case in matrix["cases"]),
             *(row["path"] for row in inputs["manifests"].values()),
             *(row["path"] for row in inputs["metadata"] + inputs["recipes"])}
    for name in files:
        if not (root / name).exists():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, root / name)

    # Verify all the bound bytes before any code runs in the disposable tree.
    # The actual readers also resolve this lock in normal build mode.
    locked = InputLock(lock, purpose="probe")
    if (locked.value["lock_state"] != "pinned" or
            locked.component("quickjs")["commit"] != matrix["identity"]["engine_commit"]):
        raise ValueError("historical engine mismatch")
    hashes = {}
    for name in HISTORICAL_OUTPUTS:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HISTORICAL_ROOT / name, target)
        hashes[name] = hashlib.sha256(target.read_bytes()).hexdigest()
    if hashlib.sha256(json.dumps(hashes, sort_keys=True).encode("ascii")).hexdigest() != (
            "8c0a238f1f945c2a06ef5d4405af19a6b1b67a12a85cbeb56d01e3ca8c96d4a3"):
        raise ValueError("historical release identity mismatch")
    return locked


if __name__ == "__main__":
    # Run in a fresh interpreter so the reader, SDK catalog and lock resolver
    # all observe the same physical checkout without replacing their methods.
    sys.path.insert(0, str(Path.cwd() / "scripts"))
    import m2_native_matrix

    build = Path(sys.argv[1])
    args = SimpleNamespace(**json.loads(sys.argv[2]))
    try:
        line = m2_native_matrix.preview_contract(
            args, json.loads(build.read_bytes()), build, build.parent, {})
    except ValueError as error:
        print(error, file=sys.stderr)
        sys.exit(2)
    sys.stdout.buffer.write(line)
