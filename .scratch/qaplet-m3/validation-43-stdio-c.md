# M3 #43 package-external standard-stream evidence

2026-12-02. The `stdio-c` lane ran on Windows x64 kernel `10.0.22000` with direct PE invocation and on Ubuntu 22.04 WSL2 x64 kernel `6.6.87.2-microsoft-standard-WSL2` through the sealed ELF loader. Both measured native x86_64 execution and 4 KiB pages. Four supervised invocations per host credited the following three matrix cases.

| Matrix case | Public contract observed by the sealed C consumers |
| --- | --- |
| `30-sdk-stdio` | Explicit attach, ignore and unset validation across the three standard streams. The file route exercised binary stdin and EOF, discarded output, Stream identity, copied stdout bytes, operation and event saturation, natural completion, cancellation on explicit exit and typed creation rollback. The independent borrowed-pipe route checked the wrong-direction refusal and native error domain, preserved the Host pipe mode and handle, reused the original handle and read the exact ordered binary contents. |
| `30-controlled-held-close` | The platform write wrapper held the real file helper at its copied buffer. Direct managed close reached CLOSED with an unset termination reason, a cancelled operation still charged for its data and helper, zero-time quiescence returning wait timeout and destroy returning BUSY. Release preserved the bytes. The later wait observed actual quiescence, zero operations, zero operation data, zero helpers and successful destroy. |
| `30-controlled-held-stop` | The same write gate was exercised in a separate invocation. The owner observed `QAPLET_EXECUTION_STOPPED` before managed close and the first cause remained after it. The runtime retained the cancelled operation, data and helper while the gate was held. Release led to the exact file write, helper retirement, quiescence and successful destroy. |

Only the controlled image uses the `write` and `WriteFile` link wrappers. Both architecture symbol audits verify that split. The ordinary file invocation captured 10 stdin bytes and 31 stdout bytes. The borrowed-pipe invocation captured its 83-byte observation after the Host pipe data and ownership assertions. Each controlled invocation captured the actual 19-byte held native output. All stderr captures were empty. Each invocation retained its real launcher, arguments, working directory, a bounded monotonic leader observation, the fstat results for three regular-file capture descriptors and zero retained processes at supervisor cleanup. SDK cleanup was asserted inside the sealed C programs through the public API.

The Ubuntu relink used the sealed historical supplier at `240d7f025a3b0c5cfde5821866b7cac7923ddde9` with recipe `e40f141ce1cc69ca5d20632ec79761fe59c5a6650573da58e16de9561a2f4758`. The relink retained the ten compiler and fixture inputs and fourteen compile, link, repack and audit commands. Compiler output was written to a temporary directory outside the source trees. The audit commands ran from the historical supplier's actual checkout. The retained package ZIP and the official R38 Ubuntu ZIP from run `46726515973` have distinct package identities. The two archives, retained inputs and 1,230 recipe file records were compared. Both public static archives, the public header, the two original C sources and the five invoked JavaScript fixtures matched byte for byte.

| Original | SHA-256 |
| --- | --- |
| Ordinary C image | `9f6e0f805b07758195039bbf290faee5799c997fa21e6d935b807b1ab40934ca` |
| Controlled C image | `c5103176cf34235f439309ab528e7f544105dfd36585981df52a7e3194719cef` |
| Ubuntu external build | `f5ba79f10581b66e9d5b6fc53eeafca77f3dff560bf96537dae253c2fff878c6` |
| Windows lane | `3d64ed908d23e757616b25ff1d28b1bc5a2e11ae74faa432d6d2e9ad325ae5d1` |
| Ubuntu WSL lane | `a87145c04539159b0186fe45498edfd838ec096445cfeba2d6655695c8997037` |
| File-only ZIP, 88,287,701 bytes | `3ec1ad5e33c01fca05cb8444347d9d6462a1f86671afe576ee4a4e2fce384115` |

Independent Windows and Ubuntu WSL readers replayed both native lanes from separate extractions of the file-only ZIP. Five scoped controls each rejected only the affected slot. They changed the stop invocation to close, replaced the held stdout with different same-length bytes and a matching digest, hard-linked the stdin capture outside the case, replaced the integer Windows active-process count with a Boolean, or removed the ordinary borrowed-pipe route.

The workflow builds the consumers with `scripts/m3_ci.py build-stdio-c` on the Ubuntu supplier. Each native target uses `scripts/m3_ci.py run --lane stdio-c`. Matrix selections use `native.<target>.stdio_c`. The local receipts leave Linux ARM64 and both macOS targets pending, along with the independent fixed Node comparisons in this selection. #43 remains `in_progress`.

| Evidence | Original |
| --- | --- |
| SDK and build | [Ubuntu relink](F:/qaplet-m3-build-work-20261201/r42-sdk-stdio-proof/supply/stdio-c/build.json) · [R38 byte comparison](F:/qaplet-m3-build-work-20261201/r42-sdk-stdio-proof/official-r38-sdk-bindings.json) |
| Native | [Windows](F:/qaplet-m3-build-work-20261201/r42-sdk-stdio-proof/native-win-x64/lane.json) · [Ubuntu WSL](F:/qaplet-m3-build-work-20261201/r42-sdk-stdio-proof/native-linux-x64/lane.json) |
| Transport | [File-only ZIP](F:/qaplet-m3-build-work-20261201/r42-sdk-stdio-proof/file-only.zip) · [Windows replay](F:/qaplet-m3-build-work-20261201/r42-sdk-stdio-proof/file-only-windows-matrix.json) · [Ubuntu WSL replay](F:/qaplet-m3-build-work-20261201/r42-sdk-stdio-proof/file-only-ubuntu-wsl-matrix.json) |
| Refusals | [Changed command](F:/qaplet-m3-build-work-20261201/r42-sdk-stdio-proof/stop-as-close-matrix.json) · [Changed bytes](F:/qaplet-m3-build-work-20261201/r42-sdk-stdio-proof/same-length-substitute-matrix.json) · [Capture hard link](F:/qaplet-m3-build-work-20261201/r42-sdk-stdio-proof/hardlink-outside-capture-matrix.json) · [Wrong cleanup type](F:/qaplet-m3-build-work-20261201/r42-sdk-stdio-proof/false-cleanup-count-matrix.json) · [Absent route](F:/qaplet-m3-build-work-20261201/r42-sdk-stdio-proof/missing-pipe-route-matrix.json) |
