# SPDX-License-Identifier: MIT
"""Manual M4.1 JS layer measurements with an existing network kit and locked Node."""
import argparse
import asyncio
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import ssl
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile

from fixture import Fixture, TLS_LAYERS, payload

HERE = Path(__file__).resolve().parent
LAYERS = ("tcp", "http", "fetch", "sse", "ws", "file", *TLS_LAYERS)
WINDOWS = os.name == "nt"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def locked_node(repo, cache):
    lock = json.loads((repo / "toolchains/node-oracle.lock.json").read_bytes())
    target = "win-x64" if WINDOWS else "linux-x64"
    spec = lock["targets"][target]
    folder = cache / "node-oracle" / lock["version"]
    archive = folder / spec["archive"]
    binary = folder / "executables" / target / Path(spec["binary"]).name
    if digest(archive.read_bytes()) != spec["sha256"]:
        raise ValueError("Node archive digest mismatch")
    member = "node-" + lock["version"] + "-" + target + "/" + spec["binary"]
    if WINDOWS:
        with zipfile.ZipFile(archive) as z:
            original = z.read(member)
    else:
        with tarfile.open(archive, "r|xz") as tar:
            original = next(tar.extractfile(entry).read() for entry in tar if entry.name == member)
    if binary.read_bytes() != original:
        raise ValueError("Node executable differs from locked archive")
    return [str(binary), *lock["flags"]], dict(spec, version=lock["version"], exe_sha256=digest(original))


def distribution(values):
    data = sorted(values)
    if not data:
        return None
    return {**{"p" + str(p): data[math.ceil(len(data)*p/100)-1] for p in (50, 95, 99)},
            "p999": data[math.ceil(len(data)*.999)-1], "max": data[-1], "n": len(data)}


def summarize(case, batches, count):
    rows = [b for b in batches if b["count"] == count and not b["warmup"]]
    samples = [s for b in rows for s in b["samples"]]
    ok = [s["ms"] for s in samples if "error" not in s]
    errors = {}
    for sample in samples:
        if "error" in sample:
            key = sample["error"]
            errors[key] = errors.get(key, 0) + 1
    elapsed = sum(b["elapsed"] for b in rows)
    rate = 1000 * len(ok) / elapsed if elapsed else None
    size = case["size"] * {"ws": 4, "sse": 4, "reuse": 2}.get(case["layer"], 1)
    return dict(case, count=count, batches=len(rows), ok=len(ok), failed=len(samples)-len(ok),
                errors=errors, latency_ms=distribution(ok), batch_ms=distribution([b["elapsed"] for b in rows]),
                lag_ms=distribution([x for b in rows for x in b["lag"]]),
                sessions_s=rate, MiB_s=rate * size / 2**20 if rate is not None else None)


def invoke(cmd, work, timeout):
    try:
        proc = subprocess.run(cmd, cwd=work, capture_output=True, timeout=timeout)
        return proc.returncode, proc.stdout.decode(errors="replace"), proc.stderr.decode(errors="replace")
    except subprocess.TimeoutExpired as e:
        return "timeout", (e.stdout or b"").decode(errors="replace"), (e.stderr or b"").decode(errors="replace")


async def measure(args, commands, root, layer, size, raw):
    fixture = Fixture(layer, size, root)
    expected = digest(payload(size))
    rows = []
    async with await fixture.start() as server:
        port = server.sockets[0].getsockname()[1]
        for name in commands:
            case = dict(runtime=name, layer=layer, size=size)
            cmd = commands[name].copy()
            if name == "node" and layer == "sse":
                cmd.append("--experimental-eventsource")
            cmd.append(str(HERE / "client.mjs"))
            if name == "qaplet":
                cmd.append("--")
            cmd += [layer, str(port), str(size), expected, ",".join(map(str, args.counts)),
                    str(args.warmup), str(args.repeats)]
            problems = []
            start = len(fixture.requests_per_connection)
            offset = len(fixture.errors)
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                work = Path(tmp)
                if layer in TLS_LAYERS:
                    (work / "issuer.pem").write_bytes((root / "issuer.pem").read_bytes())
                rc, stdout, stderr = await asyncio.to_thread(invoke, cmd, work, args.timeout)
                batches = []
                verified = 0
                for line in stdout.splitlines():
                    try:
                        batch = json.loads(line)
                    except ValueError:
                        problems.append("Invalid stdout line")
                        continue
                    count, i = batch["count"], batch["iteration"]
                    if len(batch["samples"]) != count or batch["warmup"] != (i < args.warmup):
                        problems.append("Invalid batch")
                    for j, sample in enumerate(batch["samples"]):
                        if layer in ("file", "https-file") and "error" not in sample:
                            path = work / f"body-{count}-{i}-{j}"
                            try:
                                valid = digest(path.read_bytes()) == expected
                            except OSError:
                                valid = False
                            if valid:
                                verified += 1
                            else:
                                sample["error"] = "File mismatch"
                                problems.append("File mismatch " + path.name)
                    batches.append(batch)
                if [(b["count"], b["iteration"]) for b in batches] != [
                        (n, i) for n in args.counts for i in range(args.warmup + args.repeats)]:
                    problems.append("Missing or misordered batches")
                if rc != 0:
                    problems.append(f"Exit {rc}")
                observed = fixture.requests_per_connection[start:]
                if layer in TLS_LAYERS:
                    sessions = sum(args.counts) * (args.warmup + args.repeats)
                    per_session = 2 if layer == "reuse" else 1
                    if len(observed) != sessions or any(n != per_session for n in observed):
                        problems.append(f"Expected {sessions} connections with {per_session} requests each")
                        if layer == "reuse":
                            # The fixture cannot attribute a broken pair to a specific sample.
                            for batch in batches:
                                for sample in batch["samples"]:
                                    sample.setdefault("error", "Unverified reuse")
                failed_counts = sorted({b["count"] for b in batches for s in b["samples"] if "error" in s})
                if fixture.errors[offset:]:
                    problems.append("Server errors")
                record = dict(case, command=cmd, exit=rc, stderr=stderr, stdout=stdout,
                              connections=len(observed), requests_per_connection=observed,
                              server_errors=fixture.errors[offset:],
                              verified_files=verified, problems=problems, failed_counts=failed_counts)
                print(json.dumps(record), file=raw, flush=True)
                print(name, layer, size, rc, problems, failed_counts, stderr[:240] if rc else "", flush=True)
                for count in args.counts:
                    issues = problems + (["Client errors"] if count in failed_counts else [])
                    rows.append(summarize(dict(case, problems=issues), batches, count))
    return rows


async def run(args):
    if platform.machine().lower() not in ("x86_64", "amd64") or sys.platform not in ("win32", "linux"):
        raise ValueError("Requires Windows or Linux x64")
    sys.path.insert(0, str(args.repo / "scripts"))
    from m4_client_test import credentials
    node, identity = locked_node(args.repo, args.cache)
    ape = ([] if WINDOWS else ["/bin/bash"]) + [str(args.tool)]
    commands = {"qaplet": [*ape, "run", "--compat=node"], "node": node}
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=args.scratch or args.out) as tmp:
        root = Path(tmp)
        os.environ["TMPDIR"] = os.environ["TEMP"] = os.environ["TMP"] = tmp
        os.environ.pop("NODE_OPTIONS", None)
        meta = dict(platform=platform.platform(), python=sys.version, openssl=ssl.OPENSSL_VERSION,
                    start_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), node=identity,
                    qaplet_sha256=digest(args.tool.read_bytes()), args=vars(args),
                    sources={p:digest((HERE / p).read_bytes()) for p in ("run.py","fixture.py","client.mjs")},
                    versions={k:subprocess.check_output([*v,"--version"], cwd=root, timeout=15).decode().strip()
                              for k,v in (("qaplet",ape), ("node",node))})
        if meta["versions"]["node"] != identity["version"]:
            raise ValueError("Node version mismatch")
        (args.out / "meta.json").write_text(json.dumps(meta, indent=2, default=str))
        if any(layer in TLS_LAYERS for layer in args.layers):
            # Some Windows OpenSSL builds point to a build-time drive by default.
            if WINDOWS and "OPENSSL_CONF" not in os.environ:
                config = root / "openssl.cnf"
                config.write_text("[req]\ndistinguished_name=dn\n[dn]\n")
                os.environ["OPENSSL_CONF"] = str(config)
            credentials(root)
        rows = []
        with (args.out / "raw.jsonl").open("x", encoding="utf-8") as raw:
            for layer in args.layers:
                for size in args.sizes:
                    rows.extend(await measure(args, commands, root, layer, size, raw))
                    commands = dict(reversed(list(commands.items())))
        (args.out / "summary.json").write_text(json.dumps(rows, indent=2))
        return int(any(r["problems"] for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    path = lambda s: Path(s).resolve()
    parser.add_argument("--tool", type=path, required=True)
    parser.add_argument("--repo", type=path, default=HERE.parents[2])
    parser.add_argument("--cache", type=path)
    parser.add_argument("--out", type=path, required=True)
    parser.add_argument("--scratch", type=path)
    parser.add_argument("--layers", nargs="+", choices=LAYERS, default=LAYERS)
    parser.add_argument("--sizes", nargs="+", type=int, default=[1024])
    parser.add_argument("--counts", nargs="+", type=int, default=[1, 4])
    parser.add_argument("--warmup", type=int, default=1)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=20, help="Seconds per child")
    args = parser.parse_args()
    args.cache = args.cache or args.repo / ".cache"
    if min(args.repeats, args.timeout, *args.sizes, *args.counts) < 1 or args.warmup < 0:
        parser.error("positive values required except warmup may be zero")
    if len(set(args.counts)) != len(args.counts):
        parser.error("duplicate counts")
    limit = 16378 if "sse" in args.layers else 65535 if "ws" in args.layers else 16*1024**2
    if max(args.sizes) > limit:
        parser.error(f"maximum size for selected layers is {limit}")
    sys.exit(asyncio.run(run(args)))
