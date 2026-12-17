# SPDX-License-Identifier: MIT
"""Verify the SHA-256 subset from the exact Cosmopolitan release commit."""
import hashlib
from pathlib import Path

import crypto_sha256 as crypto

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "tests/native/qjb_sha256.c"
STEPS = (1, 7, 55, 56, 63, 64, 65, 4096, 65536)
ORDERED_VECTORS_SHA256 = "6f46e7f6cb29c9d4d3af60285fb25a59ae187cff911e3ceaaedcb2f7ba8ae294"


def compare(output, digest):
    if output != b"".join(f"{n} {digest}\n".encode("ascii") for n in STEPS):
        raise ValueError("Incomplete or incorrect streaming SHA-256 result")


def check_output(record, expected):
    # sdk.run also returns decoded diagnostics. Only compare the raw captures.
    if record["exit_code"] != 0 or record["timed_out"] or Path(record["stderr_log"]).read_bytes():
        raise ValueError("SHA-256 fixture failed or wrote diagnostics")
    compare(Path(record["stdout_log"]).read_bytes(), expected)


def vectors():
    known = {
        b"": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        b"abc": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq":
            "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1",
        b"a" * 1_000_000: "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0",
    }
    yield from known.items()
    for size in (1, 55, 56, 57, 63, 64, 65, 119, 120, 127, 128, 129, 4095, 4096, 4097, 65535, 65536, 65537):
        data = (bytes(range(256)) * (1 + size // 256))[:size]
        yield data, hashlib.sha256(data).hexdigest()


def check_vectors(cases):
    # Bind each input length, binary digest and expected answer, in order.
    answers = hashlib.sha256()
    for data, expected in cases:
        answers.update(len(data).to_bytes(4, "big") + hashlib.sha256(data).digest() + bytes.fromhex(expected))
    if answers.hexdigest() != ORDERED_VECTORS_SHA256:
        raise ValueError("Wrong SHA-256 vector set or order")


def captures(records):
    from workflow_support import identity

    paths = [Path(record[key]) for record in records for key in ("stdout_log", "stderr_log")]
    if len(paths) != len(set(paths)) or any(p.is_symlink() or not p.is_file() or p.resolve() != p for p in paths):
        raise ValueError("Missing or aliased native capture")
    return [identity(p) for p in paths]


def check_captures(records, expected):
    if captures(records) != expected:
        raise ValueError("Changed native captures")


def recheck(report):
    from workflow_support import identity

    result = report["qjb_sha256"]
    crypto.check_retained(result["binary"], DRIVER)
    start = result["command_offset"]
    records = report["commands"][start:start + 23]
    check_captures(records, result["captures"])
    if len(records) != 23 or len(result["vectors"]) != 22:
        raise ValueError("Incomplete digest verification")
    for record, item in zip(records[1:], result["vectors"]):
        check_output(record, item["expected"])
        if item["status"] != "pass" or identity(Path(item["input"]["path"])) != item["input"]:
            raise ValueError("Changed digest input or result")
    for retained in [result["binary"], *result["inputs"]]:
        if identity(Path(retained["path"])) != retained:
            raise ValueError("Changed digest fixture or inputs")


def exercise(output, report, tree, loader, env):
    import sdk
    from workflow_support import identity

    result = report["qjb_sha256"] = {"status": "fail", "lock_sha256": crypto.LOCK_SHA256, "vectors": []}
    files = crypto.inputs()
    work = output / "digest"
    (work / "tmp").mkdir(parents=True)
    source = work / "inputs"
    recorded = [*crypto.originals(files), DRIVER, Path(__file__)]
    result["inputs"] = [identity(path) for path in recorded]
    staged = crypto.snapshot(files, DRIVER)
    crypto.stage(source, staged)
    env = crypto.compiler_environment(env)
    binary = work / "hash.com"
    command = crypto.compiler_command(tree, source, [], binary)
    crypto.check_stage(source, staged)
    result["command_offset"] = len(report["commands"])
    compile_record, _, _ = sdk.run(report, output, "compile-qjb-hash", command, 180, work, env)
    result["captures"] = captures([compile_record])
    crypto.check_stage(source, staged)
    result["binary"] = identity(binary)
    cases = tuple(vectors())
    check_vectors(cases)
    result.update(vector_set=ORDERED_VECTORS_SHA256, steps=list(STEPS))
    for i, (data, expected) in enumerate(cases):
        path = work / f"sample-{i}"
        path.write_bytes(data)
        item = {"input": identity(path), "expected": expected, "status": "fail"}
        result["vectors"].append(item)
        record, _, _ = sdk.run(report, output, f"qjb-hash-{i}", [loader, binary, path], 20, work, env)
        check_output(record, expected)
        result["captures"].extend(captures([record]))
        if identity(path) != item["input"]:
            raise ValueError("Changed SHA-256 vector")
        item["status"] = "pass"
    if len(result["vectors"]) != 22 or identity(binary) != result["binary"]:
        raise ValueError("Incomplete SHA-256 vector execution or changed binary")
    if crypto.inputs() != files or result["inputs"] != [identity(path) for path in recorded]:
        raise ValueError("SHA-256 fixture inputs changed during validation")
    recheck(report)
    result["status"] = "pass"
