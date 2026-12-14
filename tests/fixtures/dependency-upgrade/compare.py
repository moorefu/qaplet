#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Paired Linux x64 observations on supplied SDK builds. No acceptance verdict."""
import argparse
import ctypes
import hashlib
import json
import mmap
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import tempfile
import time


HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def supply(root):
    producer = json.loads((root / "sdk-build.json").read_bytes())
    cli = root / "artifacts/qaplet.com"
    loader = root / "loader/ape-x86_64.elf"
    product = next(row for row in producer["artifacts"] if row["name"] == "qaplet")
    unified = root / "source/toolchains/qaplet.lock.json"
    manifest = root / "source/toolchains/cosmocc.lock.json"
    if (digest(unified) != producer["input_lock"]["sha256"] or
            digest(manifest) != json.loads(unified.read_bytes())["manifests"]["cosmocc"]["sha256"]):
        raise ValueError("Frozen manifests do not match the SDK")
    official = next(row for row in json.loads(manifest.read_bytes())["files"] if row["path"] == "bin/" + loader.name)
    if (producer["status"] != "pass" or digest(cli) != product["sha256"]
            or digest(loader) != official["sha256"]):
        raise ValueError("Input differs from the selected producer")
    return {"input": producer["input_lock"], "cli": product["sha256"], "loader": official["sha256"],
            "argv": [str(loader), str(cli)], "samples": []}


def run(argv, *args):
    start = time.perf_counter_ns()
    result = subprocess.run([*argv, *args], check=True, capture_output=True, text=True, timeout=30)
    elapsed_ms = (time.perf_counter_ns() - start) / 1e6
    if result.stderr:
        raise ValueError(result.stderr)
    return result.stdout.strip(), elapsed_ms


def resident(stream, warm=False):
    size = os.fstat(stream.fileno()).st_size
    pages = (size + mmap.PAGESIZE - 1) // mmap.PAGESIZE
    vector = (ctypes.c_ubyte * pages)()
    with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_COPY) as mapping:
        if warm:
            mapping[::mmap.PAGESIZE]  # Fault each page for the positive control.
        address = ctypes.addressof(ctypes.c_char.from_buffer(mapping))
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.mincore(ctypes.c_void_p(address), ctypes.c_size_t(size), vector):
            raise OSError(ctypes.get_errno(), "mincore")
    return sum(value & 1 for value in vector), pages


def cold_start(row):
    """Evict only private, byte-checked copies. The host's backing storage may still be warm."""
    cache = HERE.parents[2] / ".cache/build"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache, prefix="startup-") as temp:
        paths = []
        counts = {}
        for label, src in zip(("loader", "cli"), row["argv"]):
            path = Path(temp) / Path(src).name
            shutil.copyfile(src, path)
            path.chmod(0o700)
            if digest(path) != row[label]:
                raise ValueError("Cold startup copy differs from supply")
            paths.append(str(path))
            with path.open("rb+") as stream:
                os.fsync(stream.fileno())
                touched, total = resident(stream, warm=True)
                if touched != total or resident(stream)[0] != total:
                    raise ValueError("Could not confirm warm executable pages")
                os.posix_fadvise(stream.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
                counts[label] = {"pages": total, "residentBeforeLaunch": resident(stream)[0]}
        if any(r["residentBeforeLaunch"] for r in counts.values()):
            raise ValueError("Could not evict private executable pages")
        answer, elapsed = run(paths, "eval", "--source", "21*2")
        if answer != "42":
            raise ValueError("Unexpected cold startup result")
        row.setdefault("privateCopyPages", []).append(counts)
        return elapsed


def idle(argv):
    source = "import('qaplet:timers').then(t=>new Promise(r=>t.setTimeout(()=>r(42),1500)))"
    with subprocess.Popen([*argv, "eval", "--source", source], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True) as process:
        def read_cpu():
            parts = Path(f"/proc/{process.pid}/stat").read_text().rsplit(")", 1)[1].split()
            return (int(parts[11]) + int(parts[12])) / os.sysconf("SC_CLK_TCK")

        time.sleep(0.3)
        start, cpu = time.monotonic(), read_cpu()
        status = Path(f"/proc/{process.pid}/status").read_text()
        rss = int(status.split("VmRSS:")[1].split()[0])
        time.sleep(0.9)
        percent = 100 * (read_cpu() - cpu) / (time.monotonic() - start)
        stdout, stderr = process.communicate(timeout=10)
        if process.returncode or stdout.strip() != "42" or stderr:
            raise ValueError("Idle workload did not complete")
        return {"rssKiB": rss, "idleCpuPercent": percent}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suppliers", nargs="+", type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--cold-executables", action="store_true",
                        help="Also measure fresh processes with nonresident Linux loader and CLI pages")
    args = parser.parse_args()
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        parser.error("Requires Linux x64")
    rows = [supply(root.resolve()) for root in args.suppliers]
    workload = HERE / "workload.mjs"
    regression = (HERE / "collections.js").read_text()
    for row in rows:
        if run(row["argv"], "eval", "--source", regression)[0] != "100":
            raise ValueError("QuickJS #638 regression")
    for i in range(8):
        for row in rows[::1 if i % 2 == 0 else -1]:
            argv = row["argv"]
            answer, startup = run(argv, "eval", "--source", "21*2")
            if answer != "42":
                raise ValueError("Unexpected startup result")
            values, total = run(argv, "run", "--compat=node", str(workload))
            sample = dict(startupMs=startup, nodeWorkloadMs=total, **json.loads(values), **idle(argv))
            if args.cold_executables:
                sample["coldExecutableMs"] = cold_start(row)
            row["samples"].append(sample)
    for row in rows:
        row["median"] = {key: statistics.median(s[key] for s in row["samples"]) for key in row["samples"][0]}
    with args.report.open("x", encoding="utf-8") as output:
        json.dump(dict(host=platform.platform(), cache="fresh processes, warm unless coldExecutableMs",
                       coldScope="Linux private executable pages only, underlying host caches uncontrolled",
                       fixtures={name: digest(HERE / name) for name in ("workload.mjs", "collections.js", "compare.py")},
                       suppliers=rows), output, indent=2)


if __name__ == "__main__":
    main()
