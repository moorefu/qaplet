# SPDX-License-Identifier: MIT
"""Read owner counters from matching manual m41/layers profile runs."""
import csv
import json
from pathlib import Path
import sys


def read(directory):
    rows = {}
    for line in (directory / "raw.jsonl").read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if rec["runtime"] != "qaplet":
            continue
        counters = [json.loads(s[4:]) for s in rec["stderr"].splitlines() if s.startswith("M42 ")]
        if rec["exit"] or rec["problems"] or rec["server_errors"] or not counters:
            raise ValueError(f"invalid sample in {directory}")
        key = rec["layer"], rec["size"], rec["connections"]
        if key in rows or (key[0] == "file" and rec["verified_files"] != key[2]):
            raise ValueError(f"duplicate or incomplete {key}")
        rows[key] = counters[-1]  # cumulative, including warmup and shutdown
    if not rows:
        raise ValueError(f"empty input in {directory}")
    return rows


def compare(old, new):
    baseline, candidate = read(old), read(new)
    if baseline.keys() != candidate.keys():
        raise ValueError("different workload sets")
    writer = csv.writer(sys.stdout)
    writer.writerow(["layer", "bytes", "connections", "counter", "before", "after"])
    for key, values in baseline.items():
        if values.keys() != candidate[key].keys():
            raise ValueError("different instrumentation")
        for counter, value in values.items():
            writer.writerow([*key, counter, value, candidate[key][counter]])


if __name__ == "__main__":
    compare(*map(Path, sys.argv[1:]))
