# Windows IOCP experiment for M4.2

This standalone APE tests whether a single owner can wait on 64 outstanding
TCP receives, wake for control work and safely retire requests. It changes
no Runtime behavior, builtins, dependencies, SDK or ABI. It requires Windows
x64 for execution (exit 77 elsewhere). All traffic stays on IPv4 loopback.

## Replay

From the checkout on Ubuntu, pass a fresh output directory and the existing
physical cache. The producer reuses M4.1's pinned toolchain verification.
It builds the M4.1 bounded reactor from the same checkout as the probe.

```sh
bash scripts/m42/iocp/build.sh "$L/ape" "$R/.cache"
```

On Windows, point the consumer at that directory. It verifies both SHA-256
values before running either APE, limits each child to 15 seconds and writes
a new `windows.json` with host, hashes, output and samples. Use a fresh
report destination for each run. To run only the functional probe after
verifying its identity, execute `probe.com` without arguments.

```powershell
python -B scripts/m42/iocp/compare.py D:/Workspace/dairn/qaplet/out/m42/io-backend/ape
```

## Ownership and checks

* The probe balances WSAStartup/WSACleanup. It creates non-inheritable
  overlapped sockets, including the accept target and bound client.
  WSAIoctl resolves AcceptEx and ConnectEx per issuing socket. Both packets
  must arrive before the context updates. The pinned 5.1.0 headers supply
  GUIDs, structures, constants and IOCP calls. The two extension signatures
  and six Winsock import slots are local compatibility code to recheck on
  upgrade. No raw handle is obtained from a libc descriptor.
* The port has one consumer. Keys identify stable slots with one operation
  each. A submission failure other than pending creates no packet obligation.
  Inline success and pending each create one. Slot storage, including the
  OVERLAPPED and data, stays live until dequeue. Reuse follows drain.
  The half-close case checks both directions with three-byte reads, ordered
  payload, EOF and a response after FIN. The probe handles short sends but
  does not force one. It replaces the finished pair before timing.
* With 64 reads armed, a joined helper posts a control packet. Subsequent
  helpers simulate a peer sending to the final read. After idle waits the
  owner expires one read and explicitly cancels another. Both must return
  failed packets with ERROR_OPERATION_ABORTED. A one-byte send on the
  opposite endpoint must succeed inline for the late-success test. The
  owner retires it and calls CancelIoEx before dequeue. ERROR_NOT_FOUND
  still requires draining the successful packet. A provider that defers
  this send fails the fixture instead of silently skipping the race.
* Shutdown cancels 62 remaining reads, closes sockets, drains failed
  completions, checks an empty queue and closes the port. Counters must
  balance. Process handle counts are diagnostic. A failed drain fails the
  process with static storage still live. Production must keep ownership
  through the last packet even on errors.

## Integration boundary

`src/nt_completion.h` only posts a control wake and classifies dequeues.
Call it under the Cosmo x86-64 compile guard and IsWindows() runtime guard.
Reserve key zero and a null operation for wake. Stop and join producers
before releasing the port. A failed dequeue with an operation still
delivers I/O. A timeout alone cannot release its buffer.

A Runtime implementation would need to create its own sockets from the
start, check permissions and charge handles and pinned buffers, bound
dispatch by the existing owner budget, and recompute deadlines after
each wake. Keep JS callbacks and terminal-state decisions on the owner.
Provide distinct read/write operation storage for full duplex and retain
TLS ciphertext until completion. Existing fd readiness cannot transfer
ownership by attaching a port to libc's sockets. Keep the existing path
available for unsupported hosts. This probe covers neither TLS nor Runtime
integration, slow-reader backpressure, forced numeric handle reuse or
endurance. Removing the probe and private header rolls back the experiment.

## Short local evidence

Ubuntu 22.04.5 x86-64 produced both APEs with pinned Cosmopolitan 5.1.0.
Windows 11 AMD64 build 22000 verified and ran those bytes.

| Artifact | SHA-256 |
| --- | --- |
| probe.com | `4980695a4d93b259cd7662a013b0260f89e694eecdc8352c23e3e9d47675a52c` |
| bounded.com | `91c8bd53878cc4a447d9871b78ebcbaecfbe792f94efb8a01d17bb082c457c88` |

One pass opened and closed 131 sockets including replacements. All 218
submissions drained, with 14 inline successes, 64 aborted reads and one
late success. Process handles dropped from 218 to 88, matching 129 live
sockets plus the port. One cross-thread post took 7.1 µs.

| 64 active watches | Last socket median (range), µs | Idle 180 ms elapsed range, ms |
| --- | ---: | ---: |
| IOCP | 32.1 (20.3–58.8) | 180.34–180.75 |
| M4.1 bounded poll | 2057.0 (2036.8–3017.2) | 181.20–181.68 |

After one warmup per case, nine wake samples measure from just before a
delayed peer sends one byte to owner delivery. The peer sleeps about 2 ms
before starting the clock. The IOCP receive is preposted. The bounded path
uses libc send, poll and recv, including its full-set recheck. These are
different end-to-end paths. Three idle samples each recorded zero CPU µs
at the available resolution. Setup, throughput and Runtime callback latency
are outside this comparison. These small samples support further integration
testing and give no percentile or release guarantee.
