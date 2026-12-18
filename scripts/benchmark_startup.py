# SPDX-License-Identifier: MIT
"""Observe local --version process launches using already verified inputs."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
from statistics import median
import subprocess
import time

from evidence_store import metadata, physical
from foundation import host_facts
from workflow_support import identity, parse_evidence_json


def _cpu_model():
    if os.name == "nt":
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    with Path("/proc/cpuinfo").open(encoding="ascii", errors="replace") as stream:
        for line in stream:
            key, _, value = line.partition(":")
            if key.strip() == "model name":
                return value.strip()


def _memory_bytes():
    if os.name != "nt":
        pages = os.sysconf("SC_PHYS_PAGES")
        return pages * os.sysconf("SC_PAGE_SIZE") if pages > 0 else None

    class MemoryStatusEx(ctypes.Structure):
        _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                    ("total_phys", ctypes.c_uint64), ("remaining", ctypes.c_uint64 * 6)]

    status = MemoryStatusEx(ctypes.sizeof(MemoryStatusEx))
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return status.total_phys


def environment() -> dict:
    """Stable host observations only. Volume capacity says nothing about its medium."""
    def observe(read):
        try:
            return read() or "unverified"
        except (OSError, ValueError):
            return "unverified"

    host = host_facts()
    clock = time.get_clock_info("monotonic")
    total = observe(lambda: shutil.disk_usage(".").total)
    return dict(os=host["os"], kernel=host["kernel"], arch=host["cpu"], execution_arch=host["execution_arch"],
                page_size=host["page_size"], cpu_model=observe(_cpu_model), logical_cpus=observe(os.cpu_count),
                memory_bytes=observe(_memory_bytes),
                timer=dict(name="monotonic_ns", implementation=clock.implementation,
                           monotonic=clock.monotonic, resolution_seconds=clock.resolution),
                storage=dict(scope="cwd", total_bytes=total, medium="unverified") if type(total) is int else total)


def _inputs(cli, loader, expected, repeats):
    if type(repeats) is not int or not 3 <= repeats <= 101 or not isinstance(expected, bytes) or not expected:
        raise ValueError("Expected version bytes and 3..101 total launches")
    paths = [cli] if loader is None else [loader, cli]
    if any(not path.is_absolute() or not path.is_file() for path in paths):
        raise ValueError("Explicit absolute CLI and loader files required")
    return [*map(str, paths), "--version"], dict(cli=identity(cli), loader=identity(loader) if loader else None)


def _line(value):
    return (json.dumps(value, sort_keys=True) + "\n").encode()


def _ref(name, data):
    return dict(path=name, size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def _sample(index, argv, start, end, code, stdout, stderr):
    if type(start) is not int or type(end) is not int or not 0 <= start < end:
        raise ValueError(f"Invalid monotonic timestamps at sample {index}")
    return dict(index=index, argv=argv, started_monotonic_ns=start, finished_monotonic_ns=end,
                elapsed_ns=end - start, exit_code=code, timed_out=code is None,
                stdout=_ref(f"{index:03}.stdout", stdout), stderr=_ref(f"{index:03}.stderr", stderr))


def _result(inputs, samples):
    times = [row["elapsed_ns"] for row in samples]
    return dict(scope="cli-version-startup", **inputs, stdin=_ref("stdin.bin", b""),
                samples_log=_ref("samples.jsonl", b"".join(map(_line, samples))),
                repeats=len(times), samples=samples, first_ns=times[0], subsequent_median_ns=median(times[1:]))


def _write(path, data):
    with path.open("xb") as stream:
        stream.write(data)


def measure(directory: Path, cli: Path, loader: Path | None, expected: bytes, repeats: int) -> dict:
    """Time spawn through exit and pipe collection. The first launch has no cache guarantee."""
    argv, inputs = _inputs(cli, loader, expected, repeats)
    directory = physical(directory)
    directory.mkdir()
    _write(directory / "stdin.bin", b"")
    samples = []
    with (directory / "samples.jsonl").open("xb") as log:
        for index in range(1, repeats + 1):
            timeout = None
            with (directory / "stdin.bin").open("rb") as stdin:
                start = time.monotonic_ns()
                try:
                    proc = subprocess.run(argv, executable=argv[0], cwd=directory, stdin=stdin,
                                          capture_output=True, timeout=30)
                except subprocess.TimeoutExpired as error:
                    timeout = error
                    code, stdout, stderr = None, error.stdout or b"", error.stderr or b""
                else:
                    code, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
                end = time.monotonic_ns()
            row = _sample(index, argv, start, end, code, stdout, stderr)
            _write(directory / row["stdout"]["path"], stdout)
            _write(directory / row["stderr"]["path"], stderr)
            log.write(_line(row))
            if timeout:
                raise timeout
            if code != 0 or stdout != expected or stderr:
                raise ValueError(f"Unexpected --version result at sample {index}")
            samples.append(row)
    measured = _result(inputs, samples)
    _write(directory / "result.json", _line(measured))
    if _line(verify(directory, cli, loader, expected, repeats)) != _line(measured):
        raise ValueError("Startup files differ from the in-memory measurement")
    return measured


def verify(directory: Path, cli: Path, loader: Path | None, expected: bytes, repeats: int) -> dict:
    """Rebuild the result from fixed local originals without executing the CLI."""
    argv, inputs = _inputs(cli, loader, expected, repeats)
    directory = physical(directory)
    files = {"stdin.bin", "samples.jsonl", "result.json"}
    files.update(f"{i:03}.{channel}" for i in range(1, repeats + 1) for channel in ("stdout", "stderr"))
    if {path.name for path in directory.iterdir()} != files:
        raise ValueError("Missing or unexpected startup evidence")
    for name in files:
        info = metadata(directory / name)
        if not stat.S_ISREG(info["mode"]) or info["nlink"] != 1:
            raise ValueError(f"Expected an independent regular file: {name}")
    lines = (directory / "samples.jsonl").read_bytes().splitlines(keepends=True)
    if (directory / "stdin.bin").read_bytes() or len(lines) != repeats:
        raise ValueError("Invalid stdin or sample count")

    samples = []
    previous = 0
    for index, line in enumerate(lines, 1):
        raw = parse_evidence_json(line)
        stdout = (directory / f"{index:03}.stdout").read_bytes()
        stderr = (directory / f"{index:03}.stderr").read_bytes()
        if not isinstance(raw, dict) or stdout != expected or stderr:
            raise ValueError(f"Invalid --version capture at sample {index}")
        row = _sample(index, argv, raw.get("started_monotonic_ns"), raw.get("finished_monotonic_ns"),
                      0, stdout, stderr)
        # Canonical bytes distinguish false from 0 and reject extra fields.
        if line != _line(row) or row["started_monotonic_ns"] < previous:
            raise ValueError(f"Inconsistent startup sample {index}")
        previous = row["finished_monotonic_ns"]
        samples.append(row)
    result = _result(inputs, samples)
    if (directory / "result.json").read_bytes() != _line(result):
        raise ValueError("Startup identity, original digest or statistics changed")
    return result
