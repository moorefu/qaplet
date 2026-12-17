# SPDX-License-Identifier: MIT
"""Exercise the private STORE verifier using the existing validated native tools."""
import hashlib
import json
from pathlib import Path

import crypto_sha256 as crypto
import qjb_digest
from workflow_support import identity


def supplier(build, artifacts):
    import local_check
    producer = local_check.validate_supplier(build, artifacts, local_check.current_recipe())
    if producer["sdk"]["recipe_id"] != producer["sdk_recipe"]["sha256"]:
        raise ValueError("SDK recipe identity differs from the selected supply")
    return producer


def recheck_supplier(build, artifacts, producer, observed):
    if supplier(build, artifacts) != producer or identity(build) != observed:
        raise ValueError("Selected SDK producer or distribution changed during validation")


def finalize(report, build, artifacts, producer, *, qjb):
    recheck_supplier(build, artifacts, producer, report["supplier"])
    qjb_digest.check_captures(report["commands"], report["captures"])
    if qjb:
        qjb_digest.recheck(report)
        recheck(report["qjb_verify"])


ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "tests/native/qjb_verify.c"
UNITS = ("src/qjb_verify.c", "src/qjb_index.c")
HEADERS = ("src/qjb_verify.h", "src/qjb_index.h")
SUPPORT = ("scripts/qjb_verify_cases.py", "scripts/qjb_manifest.py", "scripts/qjb_zip.py",
           "scripts/qjb_digest.py", "scripts/qjb_native.py", "scripts/foundation.py")
# SHA-256 of ordered [label, byte count, original ZIP digest, expected entry, exit].
# Regenerate only after reviewing the actual additions and refusals in run_cases.
CASES = "c2943caae1e93c4b93d1cc24895d92a36c2ad0c961d04431e3daa26b061cbc36"


def case_identity(rows):
    matrix = [[row[key] for key in ("case", "size", "sha256", "entry", "returncode")] for row in rows]
    return hashlib.sha256(json.dumps(matrix, separators=(",", ":")).encode()).hexdigest()


def validate_command(row, directory, launch, filename, code, stage, expected):
    label = row["case"]
    cmd = row["command"]
    if (cmd["argv"] != [*launch, str(directory / filename)] or cmd["timed_out"] is not False or
            row["expected_stage"] != stage or any(type(n) is not int or n != code
            for n in (cmd["exit_code"], row["returncode"], row["expected_returncode"]))):
        raise ValueError(f"Invalid QJB execution: {label}")
    for channel, data in (("stdout", expected), ("stderr", b"")):
        path = directory / f"{label}.{channel}.log"
        if cmd[channel + "_log"] != str(path) or crypto.physical_bytes(path) != data:
            raise ValueError(f"Invalid QJB capture: {label}")


def validate_control(row, directory, launch):
    absent = directory / "absent.qjb"
    if row["case"] != "open-control" or absent.exists() or absent.is_symlink():
        raise ValueError("Missing-file control requires an absent input")
    validate_command(row, directory, launch, absent.name, 2, "open", b"")


def validate_cases(rows, directory, launch):
    if case_identity(rows) != CASES:
        raise ValueError("Changed or incomplete QJB case set")
    stages = {0: "success", 1: "content", 3: "index"}
    for row in rows:
        source = directory / (row["case"] + ".qjb")
        data = crypto.physical_bytes(source)
        if len(data) != row["size"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise ValueError(f"Changed QJB fixture: {source.name}")
        code = row["returncode"]
        expected = (row["entry"] + "\n").encode("ascii") if row["entry"] else b""
        validate_command(row, directory, launch, source.name, code, stages[code], expected)


def recheck(result):
    crypto.check_retained(result["binary"], DRIVER, (ROOT / name for name in (*UNITS, *HEADERS)))
    for item in [result["log"], result["control"], result["binary"], *result["inputs"]]:
        if identity(Path(item["path"])) != item:
            raise ValueError("QJB fixture bytes changed")
    directory = Path(result["log"]["path"]).parent
    control = json.loads(crypto.physical_bytes(directory / "open-control.json"))
    rows = [json.loads(line) for line in crypto.physical_bytes(directory / "cases.jsonl").splitlines()]
    validate_control(control, directory, result["launch"])
    validate_cases(rows, directory, result["launch"])
    qjb_digest.check_captures([control["command"], *(r["command"] for r in rows)], result["captures"])


def exercise(output, report, tree, loader, env):
    import qjb_verify_cases
    import sdk

    result = report["qjb_verify"] = {"status": "fail", "case_set": CASES}
    work = output / "store"
    (work / "tmp").mkdir(parents=True)
    files = crypto.inputs()
    units = [ROOT / name for name in UNITS]
    headers = [ROOT / name for name in HEADERS]
    paths = [*crypto.originals(files), DRIVER, *units, *headers, *(ROOT / name for name in SUPPORT)]
    result["inputs"] = [identity(path) for path in paths]
    source = work / "inputs"
    staged = crypto.snapshot(files, DRIVER, [*units, *headers])
    crypto.stage(source, staged)
    binary = work / "verify.com"
    command = crypto.compiler_command(tree, source, units, binary)
    crypto.check_stage(source, staged)
    record, _, _ = sdk.run(report, output, "compile-qjb-verify", command, 180, work,
                           crypto.compiler_environment(env))
    report["captures"].extend(qjb_digest.captures([record]))
    crypto.check_stage(source, staged)
    result["binary"] = identity(binary)
    directory = work / "cases"
    directory.mkdir()
    launch = [str(loader), str(binary)]
    try:
        cases = qjb_verify_cases.run_cases(launch, directory)
    except RuntimeError as exc:
        raise ValueError(f"Native QJB case failed: {exc}") from exc
    control = directory / "open-control.json"
    preflight = json.loads(crypto.physical_bytes(control))
    log = directory / "cases.jsonl"
    if cases != [json.loads(line) for line in crypto.physical_bytes(log).splitlines()]:
        raise ValueError("Native QJB records disagree with the retained log")
    commands = [preflight["command"], *(r["command"] for r in cases)]
    result.update(launch=launch, count=len(cases), log=identity(log), control=identity(control),
                  captures=qjb_digest.captures(commands))
    recheck(result)
    result["status"] = "pass"
