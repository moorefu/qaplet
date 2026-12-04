# 17 timer validation and review handoff

The fixed integration base is `586d27561f29ee1a7743960a36de345958a50712`. The ordinary Ubuntu 22.04 producer built immutable product `f41ccfa9ae90601c702940d787dc464021999f23` in this worktree using the main workspace cache. Both later acceptance changes are outside the SDK recipe. `39429cf7e70d19ac3db4d7b9c46ceb7e577e10ab` restores the timer declaration generator to the two capability-test copies and records allocator failure facts. `663f2c54a4a081ee774fc64f20a026bf63323c36` adds the independent allocation-conversion fixture.

| Identity | SHA-256 |
| --- | --- |
| Recipe | `f292ecf4325d268cbcc85e9eb618dafe56ca210f5bf342d6284e65b950c5f721` |
| SDK | `d9add7ee9d1c86d82d6e42ac273cf00d520ab0ae3b9982da4f57dbf3cdfbda00` |
| SDK ZIP | `c4b8326b59d16eefc368d2f95b67afeb33fd085d93aee29f8696f83c4331bc1a` |
| CLI APE | `97f537af40279caf39ebc66fb179b943bac5584534422021d5f5c7839f60e860` |
| Default Host APE | `af3f338da63b17e1076ac7fe5d3c04251b64e18573138f0e41cf08783bd6e4b1` |
| Raw producer report | `5afc4fd9dff315a967858928100f25db72883c72507e1c2f2c242f0b2391126f` |

The producer is in `out/qaplet-m3/17-gc-fixed-sdk-f41ccfa/`. The validation paths below are relative to `out/qaplet-m3/17-gc-validation-f41ccfa/` in this worktree. The independent supplier reader checked 1,329 Git blobs, the complete recipe, the distributed component inventory, 582 archive members, and the packaged declaration reference closure. Producer and targeted consumer processes completed their waits. The Linux native consumers used the locked x86_64 APE loader. External consumers preserved actual x86_64 and aarch64 compile objects and linked images. Runtime execution here was x86_64 on Linux and native Windows.

| Slice | Result | Evidence |
| --- | --- | --- |
| Callback and Promise timer CLI | Seven exact public fixtures passed on product and locked Node v24.21.0 on both hosts under the three locked flags. Two additional Qaplet capacity fixtures and the declared runtime shape fixture passed on both hosts. The shape fixture observed the natural missing method TypeError and missing export SyntaxError for Promise interval. | `cli-{linux,windows}/`, `capacity-{linux,windows}/`, `shape-{linux,windows}/` |
| Terminal retirement | All six modes passed on both hosts using the same Ubuntu-built Host. The frozen C and fixture bytes remain from `42bd72a9115c6b03f15309d0733125933f6f75cd`. App exit and Core stop released SDK callback storage while preserving independent user-owned backing. The close case observed retained storage before close and zero after actual close. | `terminal-inputs/`, `terminal-{linux,windows}/` |
| Sealed public C SDK | All seven modes passed on both hosts using the same Ubuntu-built Host. Small and roomy quotas preserved phase and checkpoint order during actual 65,536-byte logical stdout writes. Capacity one remained charged after unref and recovered through explicit cancel. Low configured native byte and handle limits refused admission before publication. | `package-{linux,windows}/` |
| Held worker retirement | The `f41ccfa` Host refused a second operation at the configured one-operation limit while the first worker was held. The real callback and its TLS destructor formed separate native barriers. Zero and finite quiesce returned WAIT_TIMEOUT and destroy returned BUSY through both barriers. Releasing the destructor led to actual native quiescence and destroy on both hosts. | `held-{linux,windows}/` |
| Controlled GC | Original independently frozen `ae452923839beb67a4a385fc68803d13819d31df` passed all six storage observations on both hosts. Active and retained fired payloads survived collection. The reachable fired handle refreshed successfully. Unreachable fired cycles released their payloads, preserving the independent 2 MiB backing. | `gc-{linux,windows}/` |
| Controlled first cause | The public delay conversion forced an actual named `malloc` refusal on both hosts. MEMORY_LIMIT remained the Core first cause after stop and close. Timer clock EIO before stop retained CONTROL_FAILURE. Stop before a later clock EIO retained STOPPED with separate EIO details. All three cases reached actual native quiescence. | `faults-large-{linux,windows}/` |
| Accepted Abort regression | All 14 sealed public C cases and 11 matching-source locked Node comparisons passed on both hosts. The C cases used the same two Ubuntu-produced portable images. | `neighbors/node-abort-consume/`, `abort-windows/`, `abort-cli-{linux,windows}/` |
| Accepted checkpoint regression | All 21 sealed public C cases and 13 matching-source locked Node comparisons passed on both hosts. The C cases used the same two Ubuntu-produced portable images. | `neighbors/node-checkpoints-consume/`, `checkpoint-c-windows/`, `checkpoint-cli-{linux,windows}/` |

The [earlier checkpoint](17-fixed-sdk-checkpoint.md) preserves the four terminal storage failures on `03759ab`, the first fixed `13ef16f` results, the held-worker harness correction, and the controlled GC failure on `13ef16f`. The allocator probe on `f41ccfa` initially observed zero named NULLs because its small allocations fit an existing engine arena. Its original failed wrapper and diagnostic replay remain `faults-linux/` and `faults-diagnostics-linux/`. The large public conversion reached the allocator and preserved the original assertions.

The first native local check on `f41ccfa` failed 45 capability subcases because the separate temporary fixture copies omitted `node_timers_types.py`. Ubuntu reran the repository local check on `39429cf` with those copies corrected. The workflow passed with 279 tests passed and 248 conditional skips. The real system C bootstrap also passed. Raw reports are under `out/qaplet-m3/17-local-check-{f41ccfa,39429cf}/`. The initial observations retain their original source and outcome.

The initial legacy catalog recorded 233 of 235 passes with the stock 60-second process supervisor. The unchanged `m3-runtime` fixture failed its 50 ms entry assertion and `m3-cjs` reached the supervisor timeout during a case containing 1,024 Runtime cycles. The initial report and raw logs remain in `neighbors/run/`.

The same `f41ccfa` supplier passed all 235 Ubuntu catalog cases with the existing accepted regular-file adapter and 180-second process supervisor. The unchanged `m3-runtime` case finished in 2.526 seconds and the unchanged CJS case in 59.690 seconds. Both children exited zero and were reaped. The full replay is `legacy-linux-regular180/`, and the separate direct comparison against the accepted `4ca040a` images is `legacy-baseline-4ca040a/`. The first failures remain valid observations for their original invocation.

Ticket 17 remains ready-for-agent and in progress pending independent Standards and Spec review and root acceptance. Other native platforms, actual ARM64 64 KiB page-size execution, soak, and release sign-off remain separate M3 gates.
