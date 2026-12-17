# SPDX-License-Identifier: MIT
"""Run the M6 read probe in the existing M0 supply job without a second SDK."""
import json
from pathlib import Path
from types import SimpleNamespace

import build_ape
from crypto_sha256 import physical_bytes
import qjb_digest
from qjb_embed_cases import prepare_probe, probe_cases
from workflow_support import identity, parse_evidence_json

ROOT = Path(__file__).resolve().parents[1]
UNITS = ("tests/native/qjb_embed.c", "src/qjb_index.c")
SUPPORT = ("src/qjb_index.h", "scripts/qjb_embed.py", "scripts/qjb_embed_cases.py",
           "scripts/qjb_embed_check.py", "scripts/qjb.py", "scripts/build_ape.py", "scripts/ape_helpers.py")


def inventory(directory):
    files = []
    for path in sorted(directory.rglob("*")):
        if path.is_symlink() or path.resolve() != path:
            raise ValueError("Aliased probe input")
        if not path.is_dir():
            if not path.is_file():
                raise ValueError("Unexpected probe input")
            files.append(identity(path))
    return files


def check_case(result, row, case):
    image, member, code, stdout, extra = case
    cmd = row["command"]
    if (cmd["argv"] != [result["loader"], str(image), member]
            or cmd["cwd"] != str(Path(result["directory"]) / "cwd")
            or row["environment"] != extra or row["expected"] != code.name
            or cmd["timed_out"] is not False or type(cmd["exit_code"]) is not int
            or cmd["exit_code"] != int(code) or physical_bytes(Path(cmd["stdout_log"])) != stdout
            or physical_bytes(Path(cmd["stderr_log"])) != b""):
        raise ValueError("Incorrect embedded probe execution")


def retain(path, result, row, case):
    result["cases"].append(row)
    with path.open("x" if len(result["cases"]) == 1 else "a", encoding="utf-8") as log:
        log.write(json.dumps(row, sort_keys=True) + "\n")
    check_case(result, row, case)


def recheck(result):
    directory = Path(result["directory"])
    if inventory(directory) != result["images"]:
        raise ValueError("Changed embedded probe inputs")
    for item in [*result["inputs"], result["log"]]:
        if identity(Path(item["path"])) != item:
            raise ValueError("Changed probe source, host, package or invocation log")
    rows = [parse_evidence_json(line) for line in physical_bytes(Path(result["log"]["path"])).splitlines()]
    if len(rows) != 10 or rows != result["cases"]:
        raise ValueError("Incomplete or changed embedded probe coverage")
    expected = probe_cases(directory, Path(result["package"]))
    for row, case in zip(rows, expected, strict=True):
        check_case(result, row, case)


def exercise(output, report, cache, tree, loader, env):
    result = report["qjb_embed"] = {"status": "fail", "loader": str(loader), "cases": []}
    work = output / "embed"
    (work / "tmp").mkdir(parents=True)
    directory = work / "replay"
    package = output / "store/cases/default.qjb"
    result.update(directory=str(directory), package=str(package),
                  inputs=[identity(ROOT / name) for name in (*UNITS, *SUPPORT)] + [identity(package)])
    args = SimpleNamespace(helper_source_cache=cache / "sources/ape-loader", build_dir=work / "helpers",
                           compile_timeout=180, timeout=30)
    start = len(report["commands"])
    helpers = build_ape.prepare_portable_helpers(args, report, output, tree)
    objects = []
    for source in UNITS:
        obj = work / (Path(source).stem + ".o")
        command = [tree / "bin/cosmocc", "-Os", "-D_GNU_SOURCE", "-Wall", "-Werror",
                   "-I", ROOT / "src", "-c", ROOT / source, "-o", obj]
        build_ape.run(report, output, "compile-" + obj.stem, command, args.compile_timeout, work, env)
        objects.append(obj)
    host = work / "probe.com"
    build_ape.link_portable(args, report, output, tree, helpers, "qjb-embed", objects, host, work, env)
    result["inputs"].append(identity(host))
    prepare_probe(host, package, directory)
    result["images"] = inventory(directory)
    build_ape.run(report, output, "pecheck-embedded", [tree / "bin/pecheck", directory / "moved host/renamed.com"],
                  args.timeout, work, env)
    # Never inherit ZipOS selectors into positive or negative controls.
    base = {k: v for k, v in env.items() if k not in ("COSMOPOLITAN_INIT_ZIPOS", "COSMOPOLITAN_DISABLE_ZIPOS")}
    report["captures"].extend(qjb_digest.captures(report["commands"][start:]))
    log = work / "cases.jsonl"
    for index, case in enumerate(probe_cases(directory, package)):
        image, member, code, _, extra = case
        environment = {**base, **extra}
        record, _, _ = build_ape.run(report, output, f"zipos-{index}", [loader, image, member], 15,
                                     directory / "cwd", environment, expected=None)
        report["captures"].extend(qjb_digest.captures([record]))
        selectors = {k: environment[k] for k in ("COSMOPOLITAN_INIT_ZIPOS", "COSMOPOLITAN_DISABLE_ZIPOS")
                     if k in environment}
        retain(log, result, dict(environment=selectors, expected=code.name, command=record), case)
    result["log"] = identity(log)
    recheck(result)
    result["status"] = "pass"
