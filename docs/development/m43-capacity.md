# M4.3 P4 · Manual TCP capacity

2026-12-19, local development only. Keep the product at 64. One real
`qaplet-one.com run --compat=node` process per row and host, one Python
loopback peer. Ubuntu 22.04 WSL2 x64 built each fat APE. Windows x64
consumed identical bytes through 512. No release, endurance or other host claim.

| Live TCP | APE cap | Linux p50 / p95 µs | Windows p50 / p95 µs | Linux close + retire ms | Windows close + retire ms |
|---:|---:|---:|---:|---:|---:|
|64|64|317 / 449|523 / 658|0.80 + 2.50|0.76 + 4.62|
|128|256|352 / 485|505 / 794|1.53 + 2.86|1.65 + 11.52|
|256|256|331 / 402|558 / 705|2.90 + 2.60|3.09 + 13.07|
|512|512|368 / 586|806 / 1153|6.38 + 4.91|7.03 + 15.75|
|1024|4096|673 / 910|—|14.22 + 10.98|—|
|4096|4096|1191 / 1704|—|81.49 + 50.52|—|

Sequential numeric connects, auto backend, one sparse echo on the last
socket at a time. Peer wall RTT includes TCP, scheduling and JS. Three warmups
then 21 samples, nearest-rank p95. Some host runs overlapped. These
short samples cannot establish a speedup or all-active throughput. Child CPU
during each 500 ms idle sample was below counter resolution. At 4096, opening
took 1355 ms. Peer accepts matched networkSockets throughout the table.
At all seven full-profile points the extra connect failed with an actual
`RangeError` whose message was exactly `socket limit`. A pass verifies this
observable rejection. In these builds the synchronous RangeError is thrown
at the socket-count check in [socket_open](../../src/net_socket.c). Transport
exhaustion can produce the same message but arrives as an asynchronous Error
through network_socket.js. The public snapshot cannot prove how many handles
or registrations would remain if the count guard were raised. The generic
fixture conservatively records rejectionCause as unproven. Below cap the fixture skips
the extra attempt and records a null cause.
All JS closes settled with the full census still present. Subsequent 2 ms
timer checks observed zero sockets and queued bytes. The last two columns
separate those intervals. Held minus retired nativeBytes was 216 B/socket,
excluding engine heap, retained pools, OS memory and stack arrays.

## Admission controls

- [M4.2 trial](m42-report.md) at e73c25e3 supplies the 64 baseline.
  e1edc99ee4d1b44ae14d930ccf314e7de860ee64 has the same runtime sources.
  Manual builds set QAPLET_NET_MAX and give native_handles and
  reactor_registrations 16 extra slots each in generated copies. With a
  256 socket cap and 272 handles, registration budgets 256 and 257 stopped
  at 252 and 253 accepts respectively on both hosts (code 7, socket limit).
  The wake channel and three standard streams share registrations.
- Linux with cap 4096 and 4112 slots in each ledger passed 1024 but stopped
  at 1364 accepts with Node resource limit exceeded. This fixture retains
  connect, error and close listeners on each socket. Changing only the
  aggregate listener budget from 4096 to 16384 enabled the last two rows.
  Workload-specific headroom is not a proposed default.
- Linux RLIMIT_NOFILE was 10240 / 1048576 unchanged. The existing
  `out/m42/capacity/latest.csv` Windows Cosmopolitan 5.1 probe recorded
  EMFILE (errno 24) at 1021 **including** the wake stand-in for both poll
  and WSAPoll. This is a separate libc probe result. It establishes neither
  a Windows OS limit nor a CLI count. No Windows trials above 512.

## Local evidence and replay

Under `out/m43/capacity`, read `summary.json` in
`strict-linux-{64,256,512,4096}` and `strict2-windows-{64,256,512}`.
The initial sandboxed `strict-windows-64` timed out with zero accepts and
is excluded. Windows reruns ran outside the sandbox. Earlier negative controls
are `control-{linux,windows}-256`, `{linux,windows}-256` and `final-linux-4096`.
The successful APE SHA-256 values are

```text
64   b9f450f0c3302e143f9c4d8a1733e92fff8d3de87a1e0db732570111f2da3235
256  ab33f0c3911c9808651dd24ebd5d04dc92a6d0ed1a195b9f38678b26c0c1c4a0
512  4cc435c692ad10946dc41afd978d4a58d04b2c000665063621b18f55b4473a1c
4096 e25b66202906ba0da20c0add41c1d26e7676ef9f278b87070497f9c1ef0102fd
```

Run from the checkout with fresh output names. Use the same R and L on
each host. Check summary hashes against the supplied files.

```bash
R=/mnt/d/Workspace/dairn/qaplet
L=$R/out/m43/capacity
P=scripts/m43/capacity/run.py
python3 -B "$P" "$R/out/m42/trial/qaplet-one.com" 64 "$L/replay-linux-64"
for n in 256 512; do
  python3 -B "$P" "$L/headroom/$n/qaplet-one.com" "$n" "$L/replay-linux-$n"
done
python3 -B "$P" "$L/large/4096/qaplet-one.com" 4096 "$L/replay-linux-4096"
```

```powershell
$R = 'D:/Workspace/dairn/qaplet'
$L = "$R/out/m43/capacity"
$P = 'scripts/m43/capacity/run.py'
python -B $P "$R/out/m42/trial/qaplet-one.com" 64 "$L/replay-windows-64"
foreach ($n in 256,512) {
  python -B $P "$L/headroom/$n/qaplet-one.com" $n "$L/replay-windows-$n"
}
```

For a new build use the provisioned isolated Ubuntu snapshot at the full
revision above, with its pinned cache links and CMake/Ninja environment.
Here M is the checkout containing the manual scripts. W is the unique
scratch parent of the stock snapshot. The measured runs reused the initial
preview archives and helpers via scratch relinks (`reuse.py`, `headroom.log`,
`large.log`). The consolidated recipe below builds common inputs once and
replaces the same archive members before each pair of links. Its full
from-scratch execution has not been repeated. Use the new output hashes
and `rebuilt/$n` paths for a new series.

```bash
cd "$W/source"
test "$(git rev-parse HEAD)" = e1edc99ee4d1b44ae14d930ccf314e7de860ee64
export TMPDIR="$W" PYTHONPATH="$PWD/scripts"
python3 -B "$M/scripts/m43/capacity/profiles.py" "$W/rebuild.py"
python3 -Bu "$W/rebuild.py" build --m4-provider --installer --check-builtins -o "$L/rebuilt"
sha256sum "$L"/rebuilt/*/qaplet-one.com
```

## Multiple runtimes

Each instance owns its event-loop registrations, sockets, handle budget,
listener ledger, TLS sessions and at most one 64 KiB bulk receive scratch.
HTTP keep-alive connections count as live until retired. Pending WebSocket
payload accounting is per peer and overlaps native write storage. Never add
the TLS socket subset to the total. There are no new aggregate HTTP/WS gauges.
For N runtimes budget the sum of all live descriptors plus each wake channel,
stdio use, backend descriptors and process-wide overhead against the process
limit. Shared PSA state is counted once. Per-instance headroom does not reserve
process capacity. These trials launched isolated CLI processes. Simultaneous
in-process contention and per-protocol recovery across SDK owners remain untested.
