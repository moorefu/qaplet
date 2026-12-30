# SPDX-License-Identifier: MIT
"""Exercise the shipped CLI and its embedded host on every qualification target."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

from qjb_preview import gui_subsystem_offset
from verification_lineage import _sha256
from version import product_version
from workflow_support import parse_evidence_json

FILES = ("qaplet-one.com", "app-host.com", "matrix.json")
MODES = ("cli", "service", "gui")
PROFILE = ("--m4-provider", "--installer", "--large-archives", "--app-modes", "--check-builtins")
SOURCE = """import { openResource } from 'qaplet:fs';
import { configureLimits } from 'qaplet:archive';
import { writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import process from 'node:process';
import index from './asset-index.mjs';
if (typeof createServer !== 'function') throw Error('Network profile required');
configureLimits({maxInputBytes: 256 * 1024 * 1024});
const reader = await openResource(index, 'data');
try {
  const bytes = await reader.read(0, 3);
  if (bytes.length !== 3 || bytes[0] !== 77 || bytes[1] !== 55 || bytes[2] !== 10)
    throw Error('STORE content mismatch');
} finally {
  await reader.close();
}
if (reader.resourceUsage().active) throw Error('Reader still active');
writeFileSync('observed.txt', process.versions.qaplet);
"""


def inspect_product(folder):
    host = (folder / "app-host.com").read_bytes()
    with zipfile.ZipFile(folder / "qaplet-one.com") as tool:
        if tool.namelist().count("qaplet/app-host.com") != 1 or tool.read("qaplet/app-host.com") != host:
            raise ValueError("Product CLI does not embed the supplied host")
    matrix = parse_evidence_json((folder / "matrix.json").read_bytes())
    if matrix["identity"]["version"] != product_version():
        raise ValueError("Combined product matrix version differs from VERSION")
    return gui_subsystem_offset(host)


def loader_path(target, raw):
    from verification_runner import _expected_host
    system, arch = _expected_host(target)
    if (raw["host"]["os"], raw["host"]["execution_arch"]) != (system, arch):
        raise ValueError("Wrong product test machine")
    if system == "Windows":
        if raw.get("loader") != {"status": "not_applicable", "route": "Windows PE CreateProcess"} or raw.get("loader_manifest"):
            raise ValueError("Expected direct Windows PE execution")
        return None
    # Follow runtime.startup's bundled loader, including the 4 KiB native row.
    if target == "linux-arm64" and raw["host"]["page_size"] not in (4096, 65536):
        raise ValueError("Unexpected ARM64 page size")
    return "loaders/ape-" + arch + (".macho" if system == "Darwin" else ".elf")


def binding(producer, target, directory):
    startup = directory / "runtime_startup.json"
    raw = parse_evidence_json(startup.read_bytes())
    loader = loader_path(target, raw)
    inputs = {name: producer.files["product/" + name]["sha256"] for name in FILES}
    if loader and producer.files[loader]["sha256"] != raw["loader"]["sha256"]:
        raise ValueError("Incorrect product loader")
    return dict(target=target, manifest=producer.file_sha, startup=_sha256(startup), inputs=inputs,
                loader=loader, version=product_version(), recipe=list(PROFILE),
                fixture=hashlib.sha256(SOURCE.encode()).hexdigest())


def prefixes(folder):
    """Reconstruct exactly the retained part of the supplied unsigned host."""
    from qjb_offsets import _host_directory
    host = folder / "app-host.com"
    subsystem = inspect_product(folder)
    with host.open("rb") as stream:
        start, _ = _host_directory(stream, host.stat().st_size)
        if subsystem + 2 > start:
            raise ValueError("Subsystem outside product host prefix")
        stream.seek(0)
        data = stream.read(start)
    gui = data[:subsystem] + b"\x02\x00" + data[subsystem + 2:]
    with zipfile.ZipFile(host) as archive:
        directory = host.read_bytes()[start:-22]  # ZIP32 with no comment, checked above.
        if start != archive.start_dir:
            raise ValueError("Unexpected host central directory")
    return {"gui": gui, "cli": data, "service": data, "directory": directory}


def exercise(folder, loader, work):
    """Retain real process output and a file observation even for the GUI subsystem."""
    folder = folder.resolve()
    templates = prefixes(folder)
    cli = folder / FILES[0]
    cli.chmod(cli.stat().st_mode | 0o100)
    app = work / "app"
    app.mkdir()
    (app / "main.mjs").write_bytes(SOURCE.encode())
    (work / "data.txt").write_bytes(b"M7\n")
    commands = []

    def execute(image, *args):
        run = subprocess.run([*loader, image, *args], cwd=work, timeout=60, capture_output=True)
        commands.append(dict(image=image.name, args=list(args), exit=run.returncode,
                             stdout=run.stdout.decode().strip(), stderr=run.stderr.decode().strip()))
        if run.returncode:
            raise ValueError(f"Product process failed: {commands[-1]}")

    execute(cli, "--version")
    execute(cli, "pack", "app", "--store", "data.txt", "-o", "app.qjb")
    execute(cli, "verify", "app.qjb", "--assets")
    images = {}
    for mode in MODES:
        image = work / (mode + ".com")
        execute(cli, "compile", "app.qjb", "--mode", mode, "-o", image.name)
        with image.open("rb") as stream:
            prefix = templates[mode]
            if stream.read(len(prefix)) != prefix:
                raise ValueError("Compiled image changed the " + mode + " host prefix")
            with zipfile.ZipFile(stream) as archive:
                stream.seek(archive.start_dir)
                central = templates["directory"]
                if stream.read(len(central)) != central:
                    raise ValueError("Compiled image changed the host central directory")
                if archive.read("qaplet/app.qjb") != (work / "app.qjb").read_bytes():
                    raise ValueError("Compiled image changed the embedded QJB")
        image.chmod(image.stat().st_mode | 0o100)
        execute(image)
        marker = work / "observed.txt"
        images[mode] = dict(version=marker.read_bytes().decode("ascii"), prefix=hashlib.sha256(prefix).hexdigest(),
                            directory=hashlib.sha256(central).hexdigest(), sha256=_sha256(image))
        marker.unlink()
    return dict(commands=commands, images=images, qjb=_sha256(work / "app.qjb"))


def validate(observed, templates):
    calls = observed["commands"]
    expected = [(FILES[0], ["--version"]), (FILES[0], ["pack", "app", "--store", "data.txt", "-o", "app.qjb"]),
                (FILES[0], ["verify", "app.qjb", "--assets"])]
    for mode in MODES:
        name = mode + ".com"
        expected.extend([(FILES[0], ["compile", "app.qjb", "--mode", mode, "-o", name]), (name, [])])
    if ([(c["image"], c["args"]) for c in calls] != expected
            or any(type(c["exit"]) is not int or c["exit"] != 0 or c["stderr"] for c in calls)
            or calls[0]["stdout"] != f"qaplet {product_version()} (Embed SDK ABI 1)"):
        raise ValueError("Incomplete or unsuccessful product executions")
    for row, integrity in zip(calls[1:3], ("written", "matches-unsigned-qjb")):
        expected = dict(command=row["args"][0], name="data", size=3, offset="0000000000065536",
                        store="assets.qap", zip64=True, compression="STORE", readAt=True, stream=True,
                        block=262144, integrity=integrity, sha256=hashlib.sha256(b"M7\n").hexdigest())
        if parse_evidence_json(row["stdout"].encode()) != expected:
            raise ValueError("Unexpected STORE evidence")
    images = observed["images"]
    for digest in [observed["qjb"], *(item["sha256"] for item in images.values())]:
        if not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("Missing application digest")
    if (set(images) != set(MODES) or images["cli"] != images["service"]
            or images["gui"]["sha256"] == images["cli"]["sha256"]
            or any(images[m]["version"] != product_version()
                   or images[m]["prefix"] != hashlib.sha256(templates[m]).hexdigest()
                   or images[m]["directory"] != hashlib.sha256(templates["directory"]).hexdigest()
                   for m in MODES)):
        raise ValueError("Wrong application host identity or subsystem")


def consume(producer, target, directory):
    root = producer.path.resolve().parent
    origin = binding(producer, target, directory)
    for name, digest in origin["inputs"].items():
        if _sha256(root / "product" / name) != digest:
            raise ValueError("Product supply differs from manifest")
    prefix = [root / origin["loader"]] if origin["loader"] else []
    for path in prefix:
        if _sha256(path) != producer.files[origin["loader"]]["sha256"]:
            raise ValueError("Product loader differs from manifest")
        path.chmod(path.stat().st_mode | 0o100)
    with tempfile.TemporaryDirectory() as tmp:
        actual = exercise(root / "product", prefix, Path(tmp))
    with (directory / "release_product.json").open("x", encoding="utf-8") as stream:
        json.dump(dict(origin=origin, observed=actual), stream, sort_keys=True)
    validate(actual, prefixes(root / "product"))
    return _sha256(directory / "release_product.json")


def startup_cases(status="pass"):
    return {"product." + mode: status for mode in MODES}


def replay_startup(producer, target, directory, digest):
    path = directory / "release_product.json"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Product execution changed since startup")
    receipt = parse_evidence_json(raw)
    if binding(producer, target, directory) != receipt["origin"]:
        raise ValueError("Product execution does not belong to this startup")
    return receipt


def readback(producer, targets, results, combined):
    templates = prefixes(combined)
    identities = {name: _sha256(combined / name) for name in FILES}
    reference = None
    receipts = {}
    if not targets:
        raise ValueError("No native product observations")
    for target in targets:
        directory = results / target / "_executions"
        receipt = parse_evidence_json((directory / "release_product.json").read_bytes())
        origin = binding(producer, target, directory)
        if origin != receipt["origin"] or origin["inputs"] != identities:
            raise ValueError("Product test does not bind the combined qualification supply")
        actual = receipt["observed"]
        validate(actual, templates)
        artifacts = (actual["images"], actual["qjb"])
        if reference is not None and reference != artifacts:
            raise ValueError("Application bytes differ across native product runs")
        reference = artifacts
        receipts[target] = _sha256(directory / "release_product.json")
    return dict(version=product_version(), recipe=list(PROFILE), inputs=identities,
                images=reference[0], qjb=reference[1], observations=receipts)
