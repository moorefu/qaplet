# M4.1 manual loopback comparisons

Run from the repo with Python 3.10+, the existing Network artifact, OpenSSL CLI for TLS, and the prepopulated Node oracle cache. No downloads or builds. Use a new output directory for each run. Use `--repo` when running outside `scripts/m41/layers`, and `--cache` to point at the main checkout's physical .cache.

```sh
python3 -B scripts/m41/layers/run.py --tool out/m41/steady/qaplet-one.com --out out/m41/example
```

On Windows use `python -B`. On WSL add `--scratch /var/tmp` for native temporary files. Default is one 1024-byte size, batches of 1 and 4, one warmup then three repeats each, with a 20-second timeout per child. Append any one of these sets to a new run.

| Scope | Arguments |
| --- | --- |
| All layers | `--sizes 128 8192 --counts 1 8 --repeats 5` |
| HTTPS and file checks | `--layers tls https https-file slow reuse file --sizes 131072 --counts 1 3 --warmup 0 --repeats 1` |
| Bulk | `--layers tcp tls http fetch file --sizes 65536 1048576 --counts 1 4 --repeats 3` |
| First burst | `--sizes 128 --counts 65 --warmup 0 --repeats 1` |
| Successive bursts | `--layers tcp http fetch --sizes 128 --counts 64 65 96 --repeats 2` |

A nonzero exit flags errors including expected limit observations. Inspect raw logs even when all children exit zero. Keep file sweeps bounded since each child retains all its files until Python rechecks them. The harness creates disposable credentials through the M4 fixture and uses the locked Node archive digest, binary bytes and flags. Node SSE also needs `--experimental-eventsource`.

## Measurement

* Each layer and size uses one Python asyncio listener on 127.0.0.1 with an ephemeral port. Both clients run sequentially on that listener, alternating order between cases. One fresh process per runtime, layer and size handles all requested counts. Each batch issues concurrent sessions on fresh connections. Completion means verified EOF, consumed body, last SSE message or WebSocket close. A batch does not wait for every native handle to retire. Prior batches can affect limit results. Use one count, zero warmup and one repeat to isolate a first burst.
* TCP and TLS send a one-byte trigger. All TLS cases use a disposable M4 CA, localhost SNI, TLS 1.3 and HTTP/1.1 ALPN. HTTP GET, streaming fetch and file use identical uncompressed HTTP/1.1 responses with connection close. SSE and WebSocket use four ordered, distinct ASCII messages of the selected size per connection, sent together. WebSocket includes a masked close handshake.
* `https` streams a GET through node:https. `slow` pauses that stream for a requested 5 ms before the first read and between chunks. Each sample records its pause count. Actual delay depends on timer granularity and chunking.
* `reuse` measures two sequential, independently verified HTTPS GETs per session, including the first handshake. Each session has its own keep-alive agent. The second request must report reusedSocket. The server closes after the second response and records requests_per_connection in raw.jsonl. The harness requires exactly one connection per session including warmups, with two GETs on each. Failed connection accounting invalidates the entire reuse case. Throughput counts both bodies per successful pair.
* Binary payloads are verified by length and SHA-256. `file` (HTTP fetch) and `https-file` (HTTPS GET) add exclusive open, synchronous writes, fsync and close. Python independently checks file bytes after child exit. Missing, unreadable or corrupt files fail their sample before latency and rate calculations. Raw stdout retains the original client result. The negative control below changes one byte after each batch's client finishes and checks both all-failed and mixed batches.
* `meta.json` captures identities and parameters. `raw.jsonl` holds each command, return code, stdout, stderr, file verification count, server connections and errors. Parse each stdout line as JSON for per-session milliseconds, errors, batch time and timer samples. Warmups stay in raw data. `summary.json` excludes warmup observations, but flags problems including warmup failures. Latency uses successful sessions only and nearest-rank percentiles. Rates divide completed sessions or validated payload MiB by summed batch wall time. They exclude startup and inter-batch waits. Treat failed batches separately.
* Timer lag measures nonnegative lateness of recursively scheduled 2 ms timeouts, including the first pending tick after batch completion. Timer granularity affects short batches. All timing includes the Python fixture, local scheduling and client validation. This is a manual development comparison, with no endurance or release claim.

Run the readback regression with a fresh output directory. Expected mismatch messages precede PASS.

```sh
python3 -B scripts/m41/layers/check_readback.py . .cache out/m41/steady/qaplet-one.com out/m41/readback-example
```
