# SPDX-License-Identifier: MIT
"""Read owner counters from matching manual m41/layers profile runs."""
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from m42.profile import inject


def read(directory, workload):
    runs = workload["warmup"] + workload["repeats"]
    expected = [(n, i, i < workload["warmup"]) for n in workload["counts"] for i in range(runs)]
    rows = {}
    for line in (directory / "raw.jsonl").read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if rec["runtime"] != "qaplet":
            continue
        counters = [json.loads(s[4:]) for s in rec["stderr"].splitlines() if s.startswith("M42 ")]
        if rec["exit"] or rec["problems"] or rec["server_errors"] or not counters:
            raise ValueError(f"invalid sample in {directory}")
        batches = [json.loads(s) for s in rec["stdout"].splitlines() if s]
        if ([(b["count"], b["iteration"], b["warmup"]) for b in batches] != expected or
                any(len(b["samples"]) != b["count"] or any("error" in sample for sample in b["samples"])
                    for b in batches)):
            raise ValueError("incomplete or failed batch")
        key = rec["layer"], rec["size"], rec["connections"]
        if key in rows or (key[0] == "file" and rec["verified_files"] != key[2]):
            raise ValueError(f"duplicate or incomplete {key}")
        rows[key] = counters[-1]  # cumulative, including warmup and shutdown
    connections = sum(workload["counts"]) * runs
    matrix = {(layer, size, connections) for layer in workload["layers"] for size in workload["sizes"]}
    if not matrix or rows.keys() != matrix:
        raise ValueError(f"incomplete workload in {directory}")
    return rows


def identity(directory, profile):
    meta = json.loads((directory / "meta.json").read_bytes())
    tool = profile / "qaplet-one.com"
    if hashlib.sha256(tool.read_bytes()).hexdigest() != meta["qaplet_sha256"]:
        raise ValueError("profile binary mismatch")
    hashes = json.loads((profile / "instrumented.json").read_bytes())
    # Replay the same instrumentation on each actual treatment source.
    commit = (profile / "source.txt").read_text().strip()
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("invalid source identity")
    raw = subprocess.check_output(["git", "show", commit + ":src/net_socket.c"], cwd=ROOT).decode()
    pair = [hashlib.sha256(data.encode()).hexdigest() for data in (raw, inject("net_socket.c", raw))]
    if hashes.pop("net_socket.c") != pair or len(hashes) != 6:
        raise ValueError("incomplete profile")
    workload = {k: meta["args"][k] for k in ("warmup", "repeats", "layers", "sizes", "counts", "timeout")}
    return workload, hashes, meta["sources"], meta["versions"], meta["platform"]


def compare(old, new, before_profile, after_profile):
    baseline_id = identity(old, before_profile)
    if baseline_id != identity(new, after_profile):
        raise ValueError("collection settings, platform or instrumentation differ")
    baseline, candidate = read(old, baseline_id[0]), read(new, baseline_id[0])
    if baseline.keys() != candidate.keys():
        raise ValueError("different workload sets")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["layer", "bytes", "connections", "counter", "before", "after"])
    for key, values in baseline.items():
        if values.keys() != candidate[key].keys():
            raise ValueError("different instrumentation")
        for counter, value in values.items():
            writer.writerow([*key, counter, value, candidate[key][counter]])


if __name__ == "__main__":
    compare(*map(Path, sys.argv[1:]))
