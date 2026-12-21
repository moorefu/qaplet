# SPDX-License-Identifier: MIT
"""Validate the two short R3 runs and print medians across five repetitions."""
import csv
import hashlib
import math
from pathlib import Path
import statistics
import sys

SIZES = (64, 1024, 16384, 65536, 1048576)
PATHS = ("cosmocc", "qaplet")


def verify(root, name, manifest):
    data = (root / name).read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    expected = (root / manifest).read_text(encoding="ascii").strip()
    if expected != f"{actual}  {name}":
        raise ValueError(f"SHA-256 mismatch for {name}")


def results(root, host, os_name):
    verify(root, host + ".csv", host + ".sha256")
    rows = {}
    with (root / (host + ".csv")).open(newline="", encoding="ascii") as f:
        for row in csv.DictReader(f):
            size = int(row["bytes"])
            rep = int(row["rep"])
            key = (size, row["path"], rep)
            rounds = min(2048, 16777216 // size)
            payload = 2 * rounds * size
            elapsed = int(row["elapsed_ns"])
            rate = float(row["MiB_s"])
            mean = float(row["mean_rtt_us"])
            p50, p95, p99 = (float(row[f"p{p}_rtt_us"]) for p in (50, 95, 99))
            if not (key not in rows and row["os"] == os_name and size in SIZES
                    and key[1] in PATHS and 1 <= rep <= 5 and elapsed > 0
                    and int(row["rounds"]) == rounds and int(row["warmup"]) == rounds // 8
                    and int(row["block_bytes"]) == 16384 and int(row["payload_bytes"]) == payload
                    and row["contents"] == row["half_close"] == "ok"
                    and math.isclose(rate, payload * 1e9 / elapsed / 1048576, abs_tol=1e-6)
                    and math.isclose(mean, elapsed / 1000 / rounds, abs_tol=1e-6)
                    and 0 < p50 <= p95 <= p99 <= elapsed / 1000 + 0.001):
                raise ValueError(f"invalid {host} row {row}")
            rows[key] = rate, p50, p95, p99
    for size in SIZES:
        metrics = []
        for path in PATHS:
            runs = [rows[size, path, i] for i in range(1, 6)]
            metrics.append([statistics.median(values) for values in zip(*runs)])
        raw, tcp = metrics
        yield [host, size, *raw, *tcp, round(tcp[0] / raw[0], 5)]


if __name__ == "__main__":
    directory = Path(sys.argv[1])
    verify(directory, "r3.exe", "binary.sha256")
    records = [*results(directory, "ubuntu", "linux"), *results(directory, "windows", "windows")]
    output = csv.writer(sys.stdout, lineterminator="\n")
    output.writerow(["host", "bytes", *(f"{p}_{k}" for p in PATHS for k in
                     ("MiB_s", "p50_us", "p95_us", "p99_us")), "qaplet_over_cosmocc_MiB_s"])
    output.writerows(records)
