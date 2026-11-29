# 29 · File stream ownership validation

The [review repair validation](validation-29-review-repair.md) covers the later repair. This record describes the earlier frozen product.

The isolated branch is `codex/qaplet-m3-29`. Implementation started at accepted integration `cdc630d68dc71e07822a103fac4781e181429ac4`. The frozen product is `779351545bccaf8f0ee4c6de58dd74a9ad0812ad`, which includes integration `6f11b5bb20d7d4ebada5deeffb3b8cf21b6c479f`. The final test-fixture changes are external consumer inputs. The frozen product recipe matches all corresponding current checkout bytes. Local acceptance remains pending independent review.

## Product supply

Ubuntu 22.04 WSL x86_64, actual 4096-byte pages, produced the SDK with `python3 scripts/dev.py build-sdk --source-ref 779351545bccaf8f0ee4c6de58dd74a9ad0812ad --output-dir out/qaplet-m3/29-native-sdk-7793515` in the isolated worktree. It used the main repository's physical `.cache/`. The SDK receipts are in that worktree's output directory. The remaining evidence paths below are relative to the main repository.

| Supply identity | SHA-256 |
| --- | --- |
| Recipe | `6de9b8f5e28973227dbdb500887f5ba4cb14ad7f2e6426fc7d0c3231b27364e6` |
| SDK | `296712b66d9a9a625b3411724f83b4b78b94ba12b88f7204f0339f0c14ffafac` |
| SDK ZIP | `d4cacce89d0343bc329c3966b3b3af083f3857c66939fbe3b27966a5ac1f5ca5` |
| Core APE | `e148f42316d11258a3cd578094768cddbe007647b0bd20ecc7c8373246024c25` |
| Producer receipt | `691bfff7dd7f0060d1bf5694e065a0f72b0ed4691a56ec9a7dffaba86aaa3cca` |
| Workflow receipt | `a009e8684b6991a4f0186311ccc1e67adfe7e3a6b1d6e403a26c46bb6c6e38ea` |

`out/qaplet-m3/29-final-evidence-7793515.json` binds the producer, initial frozen CLI runs, C inputs and types. It verifies 1,813 source files against their Git blobs, 1,075 recipe files against the checkout and frozen files, 873 distributed files, and all 872 ZIP members and CRCs. Its SHA-256 is `ddc9fb5e1606032a3a258e3b01997965677d443c09dd3d2853ce844cd6d42e0c`.

## Public CLI and Node Oracle

The final same-byte APE matched the pinned original Node v24.21.0 on five cases each on Ubuntu x64 and Windows x64. The fixtures cover path, file URL, numeric fd and FileHandle factories, Readable and Writable composition, real data and cursor, 64 KiB read HWM, write backpressure, split UTF-8 decoding, encodings, flags, owned and borrowed completion, suppressed close, explicit close, Abort, and asynchronous ENOENT fields. The unsupported custom fs, Windows HANDLE and fsync requests passed the product-only test on both hosts. Source bytes, executable identity, exact command and raw output are in the reports. The fixtures use zero npm packages.

| Report | SHA-256 |
| --- | --- |
| `out/qaplet-m3/29-cli-final2-linux-x64/report.json` | `a1ab533e41ae69606dc78f327f51e311514c60f10c2277c918f6bdf47dd0e286` |
| `out/qaplet-m3/29-cli-final2-win-x64/report.json` | `586c41d66618bc0de3b9a81baafbd7377f757dab22429ea5fc50d3ecab7e2984` |
| `out/qaplet-m3/29-posix-mode-7793515/inputs.sha256` | `88afecc46b3c9e9bd7224286611cf7c60b3b17b74157e72326f131b32b8ab5ca` |

The final Windows runner used regular-file stdio and removed each temporary workspace. The pinned Windows executable also ran under the initial supervisor, whose pipes caused Qaplet startup to return UNSUPPORTED before running the fixtures. That result remains at `29-cli-600540f-win-x64`. The later URL fixture uses paths derived from its isolated entry URL. The initial Linux mode run observed DrvFS permissions in both engines. A separate native Ubuntu temporary filesystem confirmed actual mode `0600` in both engines and matching file/error bytes.

## Package-only C

Ubuntu linked two portable consumers using the frozen `qaplet.h` and `libqaplet.a`, with no Qaplet private headers. Ordinary and controlled binaries have SHA-256 `d350facb3bd3ece149963c2ee6b8f820e125dfde8942d632d96161bb429bbbc1` and `12590bfc869bc8dd3d5771386917c5ab29b185adac42b648e210eeb40da07a90`. The Windows executions use these same binaries. Results, compiler/linker argv, cleanups and inputs are in `out/qaplet-m3/29-c-7793515-linux-x64/` and `out/qaplet-m3/29-c-7793515-win-x64/`.

- Linux real FIFO stop held the worker inside the kernel read. Close was idempotent. Zero-time quiesce timed out and destroy returned BUSY until the peer made the syscall return. Operation bytes and native handle ownership remained charged and reached zero after quiescence. No user stream callback ran after stop.
- Linux real FIFO Abort held the same physical ownership. An unrelated owned stream closed while the sole worker operation slot remained occupied. The aborted stream emitted error and close only after the peer released the real read. Normal closes use the shared worker. If admission is already saturated, the existing file record carries cleanup and the owner physically closes it when its last user has retired. The close completion is deferred.
- Both hosts passed the regular-file low-limit case. It covers descriptor and Stream count, per-side and instance queue bytes, native operation bytes, managed Buffer, recovery after rejection, and actual retirement. A two-byte native I/O block yielded a single public five-byte read result.
- Both hosts passed the separate controlled partial-write and allocator cases. A two-byte successful prefix followed by injected ENOSPC survived on disk. The write callback, error and close had the expected order. An SDK calloc refusal kept the first cause MEMORY_LIMIT and prevented deferred application cleanup from running.

The original saturation probe failed on the b0ce5a8 SDK while stop passed. The controlled partial write failed on 600540f. Original results are in `29-held-red2-linux-x64` and `29-controlled-partial-red-linux-x64`. Linux FIFO checks on Windows remain `not_run`.

## Regression and scope

The frozen APE passed six async-file Oracle cases, three Readable cases, and 43 Writable cases in Ubuntu. Ubuntu source preflight, embedded-source checks, 12 capability contract tests, and exact CLI capability JSON comparison passed. TypeScript 6.0.3 accepts the supported factories and overloads and rejects unselected options with no application diagnostics. Strict declaration-library checking still reports the existing TS2430 in the unchanged Buffer declaration. The type receipt is `out/qaplet-m3/29-types-probe.json`.

Ordinary scope is the tested x64 hosts. Darwin, ARM64 runtime execution, actual 64 KiB pages and formal durability retain `not_run` or their existing milestone status.
