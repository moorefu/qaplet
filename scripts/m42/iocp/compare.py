# SPDX-License-Identifier: MIT
"""Verify Ubuntu producer identities and run the two short Windows probes."""
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def measure(folder, name, *args):
    result = subprocess.run([str(folder / name), *args], cwd=folder,
                            text=True, capture_output=True, timeout=15)
    print(result.stdout, end="")
    print(result.stderr, file=sys.stderr, end="")
    result.check_returncode()
    return dict(stdout=result.stdout.splitlines(), stderr=result.stderr,
                exit=result.returncode)


def series(lines, prefix, count, column):
    rows = [line.split(",") for line in lines if line.startswith(prefix + ",")]
    index = len(prefix.split(","))
    require([int(row[index]) for row in rows] == list(range(-1, count)),
            f"unexpected {prefix} samples")
    return [int(row[column]) for row in rows[1:]]


def summary(wakes, waits, cpu):
    return dict(wake_ns=wakes, median_wake_us=statistics.median(wakes) / 1000,
                wait_ns=waits, wait_cpu_us=cpu)


def main(folder):
    require(os.name == "nt", "Windows consumer only")
    hashes = {}
    for name in ("probe.com", "bounded.com"):
        hashes[name] = hashlib.sha256((folder / name).read_bytes()).hexdigest()
    manifest = (folder / "binaries.sha256").read_text().splitlines()
    require(manifest == [f"{digest}  {name}" for name, digest in hashes.items()],
            "Ubuntu binary identity mismatch")
    report = dict(host=platform.platform(), machine=platform.machine(), sha256=hashes)
    report["iocp"] = measure(folder, "probe.com")
    native = report["iocp"]["stdout"]
    require(native[-1].startswith("PASS "), "missing lifecycle result")
    report["poll"] = measure(folder, "bounded.com", "64", "9", "poll")
    report["wait"] = measure(folder, "bounded.com", "64", "3", "wait")
    waits = report["wait"]["stdout"]
    report["comparisons"] = dict(
        iocp=summary(series(native, "wake,64", 9, 3), series(native, "wait,64", 3, 3),
                     series(native, "wait,64", 3, 4)),
        bounded=summary(series(report["poll"]["stdout"], "poll,64,wake", 9, 8),
                        series(waits, "64", 3, 2), series(waits, "64", 3, 3)))
    print(json.dumps(report["comparisons"], indent=2))
    with (folder / "windows.json").open("x") as output:
        json.dump(report, output, indent=2)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
