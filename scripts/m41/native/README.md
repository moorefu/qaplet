# M4.1 R3 native TCP loopback

Run from Ubuntu with a writable /var/tmp and a
prepopulated pinned Cosmopolitan 5.1.0 cache with its official-assimilate
Linux x86_64 tool view. Use a fresh output directory.

```bash
mkdir -p "$OUT"
bash "$REPO/scripts/m41/native/build.sh" "$REPO" "$CACHE" "$OUT" > "$OUT/build.log" 2>&1
```

Consume the same output on Windows x64 with PowerShell 7 and Python 3.
The runner checks the Ubuntu binary digest before and after execution.

```powershell
& "$Repo/scripts/m41/native/windows.ps1" -OutputDir $Out
python -B "$Repo/scripts/m41/native/summarize.py" $Out
```

Each repetition opens a fresh nonblocking IPv4 pair on 127.0.0.1 port zero.
The first path alternates by size and repetition. The raw arm uses Cosmopolitan
send/recv. The other links src/tcp_transport.c with a standalone three-handle
owner, including the transport's Windows write readiness check. Neither arm
uses the JS runtime or the M2 reactor. Both use a single thread, TCP_NODELAY
on both ends, one outstanding echo, 16 KiB max per call and a full drain after
each successful send. Short transfers and retryable errors are handled.

Each size has five paired repetitions. Each repetition warms up for one
eighth of its measured rounds. Rounds are min(2048, 16 MiB / message size).
CLOCK_MONOTONIC covers a full request and equal-size echo. Aggregate MiB/s
is twice the message size times rounds divided by summed RTT and 2^20.
Setup, warmup, sequence stamping, byte comparisons, FIN and teardown are
excluded. Every round compares both receive buffers to the original. Before
printing each row the client sends FIN, the peer observes EOF and returns a
checked byte, then the peer sends FIN and the client observes EOF.

The summary uses medians of five per-run values. RTT percentiles use nearest
rank within each run. At 1 MiB only 16 samples contribute per run, so p95
and p99 are maxima. This short, serialized echo test measures loopback
goodput and latency. It cannot establish saturated throughput, reactor or
JS performance, endurance, or a universal transport overhead.
