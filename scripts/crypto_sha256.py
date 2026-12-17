# SPDX-License-Identifier: MIT
"""Verify the SHA-256 subset from the exact Cosmopolitan release commit."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "third_party/mbedtls"
ADAPTER = (ROOT / "src/crypto_sha256.c", ROOT / "src/crypto_sha256.h")
LOCK_SHA256 = "6d1265cccdcac8d05d71dc85826674395b973a3fae3a0cc5a3195171452bc24f"


def physical_bytes(path):
    if path.is_symlink() or not path.is_file() or path.resolve() != path.absolute():
        raise ValueError(f"Missing physical digest input: {path.name}")
    return path.read_bytes()


def inputs(directory=VENDOR):
    lock = physical_bytes(directory / "source.lock.json")
    if hashlib.sha256(lock).hexdigest() != LOCK_SHA256:
        raise ValueError("Changed SHA-256 source lock")
    files = {}
    for name, record in json.loads(lock)["files"].items():
        data = physical_bytes(directory / name)
        if len(data) != record["size_bytes"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise ValueError(f"Changed SHA-256 input: {name}")
        files[name] = data
    return files


def originals(files):
    return [Path(__file__), VENDOR / "source.lock.json", *ADAPTER, *(VENDOR / name for name in files)]


def snapshot(files, driver, sources=()):
    """Pin the adapter and the consumer in the same closed include tree."""
    staged = {"third_party/mbedtls/" + name: data for name, data in files.items()}
    staged["driver.c"] = physical_bytes(driver)
    for path in (*ADAPTER, *sources):
        if path.name in staged:
            raise ValueError("Duplicate private source name")
        staged[path.name] = physical_bytes(path)
    return staged


def stage(work, staged):
    work.mkdir()
    (work / "third_party/mbedtls").mkdir(parents=True)
    for name, data in staged.items():
        (work / name).write_bytes(data)


def check_stage(work, staged):
    expected = {work / name: data for name, data in staged.items()}
    allowed = set(expected) | {work / "third_party", work / "third_party/mbedtls"}
    if set(work.rglob("*")) != allowed or any(physical_bytes(p) != b for p, b in expected.items()):
        raise ValueError("Unexpected SHA-256 compiler input")


def check_retained(binary, driver, sources=()):
    # Rebuild the expected closure from the final verified originals. This
    # also rejects a late include shadow or a missing file in either stage.
    work = Path(binary["path"]).parent / "inputs"
    check_stage(work, snapshot(inputs(), driver, sources))


def compiler_command(tree, source, units, binary):
    mbed = source / "third_party/mbedtls"
    return [tree / "bin/cosmocc", "-Os", "-fwrapv", "-Wall", "-Werror",
            "-D_COSMO_SOURCE", "-include", "stdbool.h", "-I" + str(source),
            source / "driver.c", *(source / path.name for path in units), source / "crypto_sha256.c",
            mbed / "sha256.c", mbed / "zeroize.c", mbed / "notice.c", "-o", binary]


def compiler_environment(env):
    # No inherited search path may override the staged closure.
    excluded = {"CPATH", "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH", "OBJC_INCLUDE_PATH",
                "GCC_EXEC_PREFIX", "COMPILER_PATH", "LIBRARY_PATH"}
    return {key: value for key, value in env.items() if key not in excluded}
