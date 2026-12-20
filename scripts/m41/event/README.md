# M4.1 R2 event library experiment

This is a short prototype, independent of Qaplet's build. No JS integration or SDK changes. Use an empty new output name with an existing parent directory, path components without spaces and an Ubuntu x86-64 host. Requires Bash, Python 3, GNU tar, patch, coreutils, binutils and the locked Cosmopolitan 5.1.0 cache. With the project toolchain already supplied, build.sh is offline.

```bash
# From the repo. For linked worktrees point cache to the primary checkout.
cache=$PWD/.cache
src=$PWD/scripts/m41/event
out=$PWD/out/r2-event
# Optional explicit online population if the archives are absent
bash "$src/fetch.sh" "$cache/sources/m41-event"
# Optional system emulation requires cpio, qemu-system-aarch64 and supplied guest inputs
export GUEST="$cache/guests/unpacked/ubuntu-noble-6.8.0-147-4k"
bash "$src/build.sh" "$cache" "$out" "$PWD"
```

The last argument is the Qaplet baseline with scripts/nightly_toolchain.py, defaulting to three levels above this directory. Unset GUEST to skip emulation. When present, the repository's official-assimilate-linux-x86_64-v1 helper tree is checked and consumed read-only. WSL with Windows interop enabled needs this existing native helper tree. The first line in build.log gives the retained /var/tmp scratch path. The standalone guest.sh accepts the producer bin directory, toolchain bin directory and unpacked guest directory. It uses the ARM64 loader to run the same APEs, SHA-256 checks on both sides of execution, no virtual NIC and one bounded boot. It assumes the supplied guest kernel and hashes it for provenance.

Run the Windows consumer in PowerShell with the Ubuntu output root.

```powershell
./scripts/m41/event/windows.ps1 -OutputDir ./out/r2-event
```

The optional sampling handshake is for the two host runners only. Each phase blocks until a one-byte acknowledgement so the host can query live handles or file descriptors and threads. No timed sampling or worker pool jobs. The standalone iocp.exe control uses x86-64 Windows imports, exits 77 elsewhere and is outside the portable test set.

## Builds and limits

* SHA256SUMS pins the upstream GitHub libevent release tag archive and dist.libuv.org release archive at the URLs in fetch.sh. Digests were measured on first download. No upstream signature verification or change to production locks. Keep the generated NOTICE alongside any local copies.
* compile.sh builds 17 core libevent objects including its poll backend, bundled compat/sys/queue.h and its own config.sh LP64 settings. Thread support is disabled. No DNS extras, HTTP, TLS, zlib, libevent_pthreads or system event libraries. evutil accepts numeric scopes only in this build.
* libuv uses its Unix sources plus posix-poll, posix-hrtime, no-fsevents and no-proctitle. Both library and consumer must include uv/posix.h before uv.h. This affects the public loop layout. The archive is a subset without a complete platform API. Scope IDs in uv_ip6_addr, interface name lookup by index and source-specific multicast return UV_ENOSYS. Compiler warnings in uv_ip_name and uv__udp_prep_pkt concern AF_INET6. Only IPv4 TCP was exercised.
* libuv still includes filesystem, process, signal, threading and work queue code. uv_loop_init initializes signal machinery and an internal async handle. Its POSIX backend uses an array of pollfd and offers no single waitable kernel backend FD. libevent's poll method similarly scans descriptors. No inference about scalability, timer precision, cross-thread wake, cancellation races, DNS, file watchers, TLS, UDP, IPv6, high FD counts or long runs.
* uv_poll_t watches an existing socket. The owner closes it after uv_poll_stop and the close callback. uv_tcp_t owns its three sockets and closes all three via callbacks before uv_loop_close. Library shutdown is called once per process after all loops finish. The control and libevent/uv_poll_t probes verify no early readiness, send a byte and check delivery. uv_tcp_t issues an actual asynchronous connect, accept, write and read.
* Neither Unix build selects the native Windows backend at runtime. Upstream libuv src/win/core.c uses completion ports, src/win/poll.c includes AFD polling and src/win/tcp.c uses overlapped sockets. libevent event_iocp.c has separate completion workers. Both native paths require Win32 headers absent from this toolchain. The separate iocp.c control owns its Winsock client from creation, avoiding conversion from a Cosmopolitan descriptor. It depends on the private __imp_closesocket import and Windows x64 calling convention. It demonstrates one completion, without a general adapter, cancellation, storage lifetime under late completions or ABI guarantees.
