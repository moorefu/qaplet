# SPDX-License-Identifier: MIT
"""Manual loopback download measurements. One fresh client process per batch."""
import argparse
import asyncio
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "scripts/m41/layers"), str(ROOT / "scripts")]
from fixture import Fixture, payload
from run import WINDOWS, distribution, invoke, locked_node
from m4_tls_test import credentials
from m43.counters import check_snapshot

MIB = 1 << 20
UNIT = payload(MIB)
JS = [f"D{i}" for i in range(3, 11)]
NATIVE = ["D0", "D1", "D2"]
FILES = ("D8", "D9", "D10")
HASH = ("D7", "D9", "D10")
TLS = ("D2", "D4", "D10")
# Keep large objects single-stream and cap the file sweep at 16 MiB per batch.
BALANCED = [
    ((16, 64, 1), NATIVE + JS),
    ((1, 4, 4), NATIVE + JS),
    ((1, 16, 16), ["D0", "D1", "D2", "D3", "D4", "D6"]),
    ((1, 64, 64), ["D0", "D1", "D3", "D6"]),
    ((64, 256, 1), ["D0", "D1", "D2", "D3", "D4", "D5", "D6", "D7"]),
    ((256, 1024, 1), ["D0", "D1", "D3", "D6"]),
]


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while data := stream.read(MIB):
            digest.update(data)
    return digest.hexdigest()


class Download(Fixture):
    def __init__(self, layer, mib, kib, root):
        super().__init__("tls" if layer in TLS else "tcp", 0, root)
        self.http = layer in JS[2:]
        self.block = kib * 1024
        self.repeats = mib
        self.body = UNIT
        if layer == "D10":
            encoder = zlib.compressobj(wbits=31)
            self.body = b"".join(encoder.compress(UNIT) for _ in range(mib)) + encoder.flush()
            self.repeats = 1
        self.wire = len(self.body) * self.repeats
        encoding = b"Content-Encoding: gzip\r\n" if layer == "D10" else b""
        self.header = (b"HTTP/1.1 200 OK\r\nConnection: close\r\n" + encoding +
                       b"Content-Length: %d\r\n\r\n" % self.wire)
        self.completed = 0

    async def exchange(self, reader, writer, index):
        if self.http:
            await self.read_get(reader, index)
            writer.write(self.header)
        else:
            if await reader.readexactly(1) != b"!":
                raise ValueError("missing trigger")
            self.requests_per_connection[index] += 1
        data = memoryview(self.body)
        for _ in range(self.repeats):
            for pos in range(0, len(data), self.block):
                writer.write(data[pos:pos+self.block])
                await writer.drain()
        self.completed += 1


def validate(batch, layer, size, count, expected, work):
    samples = batch["samples"]
    if len(samples) != count or not 0 < batch["elapsed"] < math.inf:
        raise ValueError("invalid batch")
    operation = {"D3": "tcp", "D4": "tls", "D5": "http"}.get(layer, "fetch")
    if layer in JS and batch["operation"] != operation:
        raise ValueError("client operation mismatch")
    if layer in JS and batch["features"] != [layer in TLS, layer in FILES, layer in HASH]:
        raise ValueError("client/server layer mismatch")
    if layer in JS and (not batch["lag"] or any(not 0 <= t < math.inf for t in batch["lag"])):
        raise ValueError("invalid lag samples")
    for i, sample in enumerate(samples):
        if "error" in sample:
            raise ValueError(str(sample))
        if (sample["bytes"] != size or not 1 <= sample["chunks"] <= size or
                not 0 <= sample["firstMs"] <= sample["ms"] <= batch["elapsed"]):
            raise ValueError("invalid transfer")
        if layer in HASH and sample["sha256"] != expected:
            raise ValueError("client SHA-256 mismatch")
        if layer in FILES and sha(work / f"body-{i}") != expected:
            raise ValueError("file SHA-256 mismatch")


def costed(cmd, work, timeout):
    """Process totals include startup and shutdown. Capture to files to avoid pipe stalls."""
    stats = {}
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        with subprocess.Popen(cmd, cwd=work, stdout=out, stderr=err) as child:
            try:
                if WINDOWS:
                    import ctypes as ct
                    child.wait(timeout=timeout)
                    handle = ct.c_void_p(int(child._handle))
                    times = [ct.c_uint64() for _ in range(4)]
                    # PROCESS_MEMORY_COUNTERS starts with two DWORDs then eight SIZE_Ts.
                    class Memory(ct.Structure):
                        _fields_ = [("size", ct.c_uint32), ("faults", ct.c_uint32),
                                    ("values", ct.c_size_t * 8)]
                    mem = Memory()
                    mem.size = ct.sizeof(mem)
                    io = (ct.c_uint64 * 6)()
                    kernel = ct.windll.kernel32
                    if not (kernel.GetProcessTimes(handle, *map(ct.byref, times)) and
                            ct.windll.psapi.GetProcessMemoryInfo(handle, ct.byref(mem), mem.size) and
                            kernel.GetProcessIoCounters(handle, ct.byref(io))):
                        raise ct.WinError()
                    stats.update(cpuMs=(times[2].value + times[3].value) / 10000,
                                 peakWorkingSet=mem.values[0], readOperations=io[0], writeOperations=io[1])
                else:
                    until = time.monotonic() + timeout
                    peak = 0
                    status_file = Path(f"/proc/{child.pid}/status")
                    while True:
                        pid, status, usage = os.wait4(child.pid, os.WNOHANG)
                        if pid:
                            break
                        if time.monotonic() >= until:
                            raise subprocess.TimeoutExpired(cmd, timeout)
                        # wait4.ru_maxrss may include the Python parent's
                        # pre-exec high water. Sample the live image instead.
                        try:
                            for line in status_file.read_text().splitlines():
                                if line.startswith("VmHWM:"):
                                    peak = max(peak, int(line.split()[1]) * 1024)
                                    break
                        except OSError:
                            pass
                        time.sleep(.005)
                    child.returncode = os.waitstatus_to_exitcode(status)
                    stats.update(cpuMs=(usage.ru_utime + usage.ru_stime) * 1000,
                                 sampledVmHWM=peak or None, wait4MaxRss=usage.ru_maxrss * 1024)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
                return "timeout", "", "", {}
        out.seek(0)
        err.seek(0)
        return child.returncode, out.read().decode(errors="replace"), err.read().decode(errors="replace"), stats


async def measure(args, root, name, command, layer, case, iteration, expected, raw):
    mib, kib, count = case
    size = mib * MIB
    fixture = Download(layer, mib, kib, root)
    issues = []
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        work = Path(tmp)
        if layer in TLS:
            (work / "issuer.pem").write_bytes((root / "issuer.pem").read_bytes())
        server = await fixture.start()
        try:
            port = server.sockets[0].getsockname()[1]
            cmd = [*command, layer, str(port), str(size), str(count), str(kib * 1024)]
            start = time.perf_counter()
            stats = {}
            if args.process_cost:
                if name not in ("native", "node"):
                    cmd.append("usage")
                rc, stdout, stderr, stats = await asyncio.to_thread(costed, cmd, work, args.timeout)
            else:
                rc, stdout, stderr = await asyncio.to_thread(invoke, cmd, work, args.timeout)
            wall = (time.perf_counter() - start) * 1000
        finally:
            await fixture.settle(server)
        if rc != 0:
            issues.append(f"exit {rc}")
        if fixture.errors or fixture.requests_per_connection != [1]*count or fixture.completed != count:
            issues.append("fixture mismatch")
        row = dict(runtime=name, layer=layer, MiB=mib, KiB=kib, count=count, iteration=iteration,
                   wireBodyBytes=fixture.wire, expected=expected, processMs=wall, issues=issues)
        try:
            batch = json.loads(stdout)
            validate(batch, layer, size, count, expected, work)
            if args.process_cost:
                row.update(process=stats, usage=batch.get("usage"))
                if name not in ("native", "node"):
                    usage = row["usage"]
                    if not isinstance(usage, dict):
                        raise ValueError("missing usage")
                    for key in ("engineBytes", "nativeBytes"):
                        value, peak = usage[key], usage[key[:-5] + "PeakBytes"]
                        if type(value) is not int or type(peak) is not int or not 0 <= value <= peak:
                            raise ValueError("invalid runtime memory")
                if layer in FILES:
                    row["writeSyncCalls"] = sum(s["writes"] for s in batch["samples"])
            profiles = [json.loads(s[4:]) for s in stderr.splitlines() if s.startswith("M42 ")]
            for profile in profiles:
                check_snapshot(profile)
            row["instrumentation"] = "measured" if profiles else "not available"
            if profiles:
                row["profile"] = profiles[-1]
            if not issues:
                samples = batch["samples"]
                row.update(MiB_s=mib * count * 1000 / batch["elapsed"], elapsed=batch["elapsed"],
                           latencyMs=distribution([s["ms"] for s in samples]),
                           firstMs=distribution([s["firstMs"] for s in samples]),
                           chunks=sum(s["chunks"] for s in samples), lagMs=distribution(batch.get("lag", [])))
        except (ValueError, KeyError, TypeError, OSError) as error:
            issues.append(str(error))
        print(json.dumps(dict(row, command=cmd, exit=rc, stdout=stdout, stderr=stderr,
                              requests=fixture.requests_per_connection, completed=fixture.completed,
                              serverErrors=fixture.errors)), file=raw, flush=True)
        print(name, layer, case, iteration, issues or round(row["MiB_s"], 2),
              stderr[:200] if rc else "", flush=True)
        return row


async def main(args):
    args.out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=args.scratch or args.out) as tmp:
        root = Path(tmp)
        os.environ.update(TMPDIR=tmp, TEMP=tmp, TMP=tmp)
        for key in ("NODE_OPTIONS", "NODE_TLS_REJECT_UNAUTHORIZED", "NODE_USE_ENV_PROXY",
                    "NODE_EXTRA_CA_CERTS", "SSLKEYLOGFILE"):
            os.environ.pop(key, None)
        if "D10" in args.layers:
            if any(info[4][0] not in ("127.0.0.1", "::1") for info in socket.getaddrinfo("localhost", 0)):
                raise ValueError("non-loopback localhost")
            os.environ["NODE_EXTRA_CA_CERTS"] = str(root / "issuer.pem")
        if set(args.layers).intersection(TLS):
            if WINDOWS and "OPENSSL_CONF" not in os.environ:
                config = root / "openssl.cnf"
                config.write_text("[req]\ndistinguished_name=dn\n[dn]\n")
                os.environ["OPENSSL_CONF"] = str(config)
            credentials(root)

        commands = {}
        node_id = None
        if not args.no_node and set(JS).intersection(args.layers):
            node, node_id = locked_node(ROOT, args.cache)
            commands["node"] = [*node, "--dns-result-order=ipv4first", str(HERE / "client.mjs")]
        prefix = [] if WINDOWS else ["/bin/bash"]
        tools = dict(args.tool)
        for name, path in tools.items():
            commands[name] = [*prefix, str(path), "run", "--compat=node", str(HERE / "client.mjs"), "--"]
        if args.native:
            tools["native"] = args.native
            commands["native"] = [*prefix, str(args.native)]
        hashes = {name: sha(path) for name, path in tools.items()}
        sources = [Path(__file__), HERE / "client.mjs", ROOT / "scripts/m41/layers/run.py",
                   ROOT / "scripts/m41/layers/fixture.py", ROOT / "scripts/m4_tls_test.py",
                   ROOT / "scripts/m43/counters.py", ROOT / "scripts/m42/profile.py"]
        meta = dict(platform=platform.platform(), python=sys.version, openssl=ssl.OPENSSL_VERSION,
                    zlib=zlib.ZLIB_RUNTIME_VERSION, timestamp=time.time(), node=node_id,
                    sha256=hashes, args=vars(args), backend=os.getenv("QAPLET_NET_BACKEND"),
                    sources={str(p.relative_to(ROOT)): sha(p) for p in sources})
        (args.out / "meta.json").write_text(json.dumps(meta, default=str, indent=2))
        rows = []
        with (args.out / "raw.jsonl").open("x", encoding="utf8") as raw:
            schedule = BALANCED if args.balanced else [(case, args.layers) for case in args.case]
            for case, layers in schedule:
                selected = [layer for layer in args.layers if layer in layers]
                if not selected:
                    continue
                digest = hashlib.sha256()
                for _ in range(case[0]):
                    digest.update(UNIT)
                for index, layer in enumerate(selected):
                    names = [k for k in commands if (k == "native") == (layer in NATIVE)]
                    for i in range(args.repeats):
                        shift = (index + i) % len(names)
                        for name in names[shift:] + names[:shift]:
                            rows.append(await measure(args, root, name, commands[name], layer,
                                                      case, i, digest.hexdigest(), raw))
        if hashes != {name: sha(path) for name, path in tools.items()}:
            raise ValueError("client binary changed")
        (args.out / "summary.json").write_text(json.dumps(rows, indent=2))
        return int(any(r["issues"] for r in rows))


def tool(text):
    name, sep, path = text.partition("=")
    if not sep or not name or name in ("native", "node") or not Path(path).is_file():
        raise argparse.ArgumentTypeError("expected NAME=APE with existing file")
    return name, Path(path).resolve()


def case(text):
    m, k, n = map(int, text.split(":"))
    if m not in (1, 16, 64, 256) or k not in (4, 8, 16, 32, 64, 128, 256, 512, 1024) or n not in (1, 4, 16, 64):
        raise argparse.ArgumentTypeError("unsupported MiB:KiB:count")
    return m, k, n


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", action="append", type=tool, default=[], metavar="NAME=APE")
    parser.add_argument("--native", type=lambda s: Path(s).resolve())
    parser.add_argument("--cache", type=Path, default=ROOT / ".cache")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scratch", type=Path)
    parser.add_argument("--process-cost", action="store_true", help="Windows or Linux process totals")
    parser.add_argument("--no-node", action="store_true")
    parser.add_argument("--layers", nargs="+", choices=NATIVE + JS, default=JS)
    cases = parser.add_mutually_exclusive_group()
    cases.add_argument("--case", action="append", type=case, metavar="MiB:KiB:count")
    cases.add_argument("--balanced", action="store_true", help="sparse size, write and concurrency sweep")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args()
    if not args.balanced and not args.case:
        args.case = [(1, 64, 1)]
    if len(args.layers) != len(set(args.layers)) or (args.case and len(args.case) != len(set(args.case))):
        parser.error("duplicate layer or case")
    args.cache = args.cache.resolve()
    args.out = args.out.resolve()
    if args.scratch:
        args.scratch = args.scratch.resolve()
    if set(NATIVE).intersection(args.layers) and not args.native:
        parser.error("D0-D2 require --native")
    if set(JS).intersection(args.layers) and args.no_node and not args.tool:
        parser.error("no JS client")
    if len(dict(args.tool)) != len(args.tool) or min(args.repeats, args.timeout) < 1:
        parser.error("require distinct tools and positive repeats and timeout")
    sys.exit(asyncio.run(main(args)))
