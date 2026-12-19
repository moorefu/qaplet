# SPDX-License-Identifier: MIT
"""Read owner counters from matching manual m41/layers profile runs."""
import csv
import hashlib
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


def identity(directory, profile):
    meta = json.loads((directory / "meta.json").read_bytes())
    tool = profile / "qaplet-one.com"
    if hashlib.sha256(tool.read_bytes()).hexdigest() != meta["qaplet_sha256"]:
        raise ValueError("profile binary mismatch")
    hashes = json.loads((profile / "instrumented.json").read_bytes())
    # net_socket.c is the treatment. Other instrumented units must match.
    if len(hashes.pop("net_socket.c")) != 2 or len(hashes) != 6:
        raise ValueError("incomplete profile")
    workload = {k: meta["args"][k] for k in ("warmup", "repeats", "layers", "sizes", "counts", "timeout")}
    return workload, hashes, meta["sources"], meta["versions"], meta["platform"]


def compare(old, new, before_profile, after_profile):
    if identity(old, before_profile) != identity(new, after_profile):
        raise ValueError("collection settings, platform or instrumentation differ")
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
