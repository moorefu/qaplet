# 29 · File stream ownership review repair

The repair branch `codex/qaplet-m3-29-review-repair` starts from ticket head `74f8863e88a9c2c074f8c55ba663cb6bb4bbabe7` and contains integration `6f11b5bb20d7d4ebada5deeffb3b8cf21b6c479f`. The original Standards and Spec packets are in `out/qaplet-m3/reviews/continue-6f11b5b/29/` in the main repository. Independent review of the repair remains pending.

- A write destroyed while a real successful positioned write is held reports the completed native count. The controlled consumer observes the destroy before native return, the late close, and the six actual disk bytes and matching `bytesWritten`.
- FileHandle close follows its attached stream owners. It drains the writer through captured methods, continues across a throwing `prefinish` listener, waits for both attached streams and the descriptor, and rejects with the original exception. Windows original Node v24.21.0 with the locked flags exits 1 with uncaught `prefinish failed` on this case. Qaplet keeps the close Promise and physical retirement observable. The source, command, and stderr are in `out/qaplet-m3/29-repair-oracle-locked/`.
- A two-listener cap allows the first ReadStream close listener and rejects the second. Admission rolls back the first listener, and a later close on the same usable descriptor completes.
- A real Linux FIFO occupies the sole shared operation slot. An unrelated idle stream requests close and retains its native handle while waiting. After the FIFO releases the slot, the public driver stays responsive while a controlled wrapper holds the idle stream at the OS close boundary on a worker. Only physical release permits its close callback. The aborted stream independently verifies error before close. The stop case still observes retained work and a busy destroy until the real FIFO read retires, with application callbacks suppressed. The worker rule covers active asynchronous file stream close. Runtime shutdown retains the existing native cleanup path.

The previous frozen SDK at `779351545bccaf8f0ee4c6de58dd74a9ad0812ad` reproduces the four failures under `out/qaplet-m3/29-review-red-final2-linux/`. Its stop case passes. The earlier `29-review-red-final-linux/` saturation run records the immediate close on the owner thread. The repair marks the logical descriptor closing, holds the callback in that descriptor's already charged record, and schedules with the same shared worker quota once a slot opens.

The intermediate `437ddcc` SDK passed the destroyed write, listener admission, and held-close regressions. Its FileHandle hook case exposed propagation of the public close rejection into the attached streams' error events. The final implementation keeps a physical completion for stream destruction and reports lifecycle hook failures through the public close Promise.

The corrected product is frozen at `377c4f6a0424b16f6be3e6d64505b9393fc58f56`. Ubuntu 22.04 WSL x86_64 with 4096-byte pages ran `python3 scripts/dev.py build-sdk --source-ref 377c4f6a0424b16f6be3e6d64505b9393fc58f56 --output-dir out/qaplet-m3/29-repair-sdk-final` from the repair worktree and used the main repository's physical `.cache/`. The Windows consumer runs use the Ubuntu-supplied bytes. The FileHandle consumer uses the default native operation data limit so longer temporary paths fit on Windows. The separate low-budget case retains its 64-byte setting.

| Supply identity | SHA-256 |
| --- | --- |
| Recipe | `c01d9fb5ba8091bdda22d2d07a36c46229823d00e90ca1ab09759908a0a64d25` |
| SDK | `86ec05b29427aad842e3bfdbea740a7fe3b79eba42599b294a4b028f1b5cc4fa` |
| SDK ZIP | `fb6617e47a347bcee9d0d4d86ebd04c93a97491597cb3b677204d5057f2466ee` |
| Core APE | `b51c1d3d6816301883ccf55d796135620b8d321daaf0442987199ee38c04fd32` |
| Producer receipt | `a55c2b36a6a17c8e4ebce8b49ce1b0217a4460cb64cd186a7ce6f497f5995526` |
| Workflow receipt | `5e046a4a397f5d8f1a2ce8b3c2d0a2f85c1bce705ec2c48f699022f671951db9` |

The main workspace retains commands, raw outputs, input identities, and temporary-workspace cleanup in the following directories.

- `out/qaplet-m3/29-repair-c-377c4f6-linux-x64/` records eight package-only C cases. It includes real FIFO stop, real FIFO saturation with a controlled close hold, and the separate write and allocator fault controls.
- `out/qaplet-m3/29-repair-c-377c4f6-win-x64/` records the six applicable cases using the same two consumer binaries. The FIFO cases are Linux-only.
- `out/qaplet-m3/29-repair-cli-377c4f6-linux-x64/` and `out/qaplet-m3/29-repair-cli-377c4f6-win-x64/` record five ordinary CLI cases per host against the fixed Node oracle. The product-only unsupported case also passed on both hosts. These cases have zero npm inputs.
- `out/qaplet-m3/29-repair-neighbors-377c4f6/` records six async-file Oracle cases, three Readable cases, 43 Writable cases, 12 capability contract tests, generated-source checks, and the Linux unsupported case.

The exact identity audit is `out/qaplet-m3/29-repair-evidence-377c4f6.json`, SHA-256 `d892b1229c02cb787ac403d5de425ee7ded842717520590b14c4c4565347e5d7`. It checked all 1,818 frozen source files against Git, all 1,075 recipe files against the frozen source, all 873 distributed files, 872 ZIP members and their CRCs, and the byte identity of the Windows C executables with their Ubuntu inputs. It also records the 31 raw Windows checkout text files that equal the frozen Git bytes after CRLF-to-LF normalization. The supplied snapshot used the exact Git bytes.

The restricted Windows execution context timed out before displaying `--version` for both the prior and first repair APE. The ordinary Windows user context displayed both versions immediately and ran the final replays. The control reports are `out/qaplet-m3/29-repair-windows-startup-restricted.json` and `out/qaplet-m3/29-repair-windows-startup-ordinary-user.json`. Darwin, ARM64 runtime execution, actual 64 KiB pages and durability retain their prior milestone scope.

## Promise hooks and held stream retirement follow-up

The follow-up branch `codex/qaplet-m3-29-species-repair` starts at `744b6520268d68686b3b3cc11e0f1af0ac1f0748` and contains integration `6f11b5bb20d7d4ebada5deeffb3b8cf21b6c479f`. The frozen product commit is `c6e94d9850ead9206b12de7ca9506b40f2feb90b`. The separate consumer test commit is `801070e037aaa661a663e51c52fecbe6902d71fd`. Evidence paths below are under this follow-up worktree's `out/`.

- The frozen `377c4f6` product failed both public CLI paths with a throwing guest Promise constructor/species getter. The direct `FileHandle.close()` path failed during the call, and the stream-first path delivered the getter error through the stream. The red exits and stderr are in `29-species-direct-red/` and `29-species-stream-red/`.
- The corrected runtime selects the intrinsic species for the private physical completion. Concurrent public callers share an ordinary close Promise. The same fixture drives direct FileHandle close and stream-first destruction, observes the stream close with both poison getters active, checks `EBADF` on the previous descriptor, and reopens under a one-descriptor limit in the C consumer. The corrected direct CLI replay is in `29-species-close-cli-c6e94d9/`.
- The unchanged review counterexample is an observed divergence under Promise mutation. Locked Node v24.21.0 invoked the getter once and rejected the close Promise asynchronously. Qaplet fulfilled the close Promise with zero getter calls. Both closed the stream and retired the descriptor. The compared files are in `29-species-promise-hook-difference-c6e94d9/report-raw/`. The ordinary first-error case still returns the original `prefinish` error from public close.
- The real Linux FIFO consumer independently processes stop, direct close, and a dispatch-limit failure while a FileHandle-owned read remains in the kernel. It verifies the lifecycle and first cause, retained operation and buffer charges, and busy destroy before release. Releasing the byte permits quiescence and zero retained operations, operation data, and native handles. Guest events, file callbacks, and Node exit hooks are observed through the host callback. The four held FIFO modes, including the existing abort and saturated-close case, also pass against the `377c4f6` baseline in `29-held-controls-377c4f6/`.

Ubuntu 22.04 WSL x86_64 with 4096-byte pages ran `python3 scripts/dev.py build-sdk --source-ref c6e94d9850ead9206b12de7ca9506b40f2feb90b --output-dir out/29-species-sdk-c6e94d9` with the main repository `.cache/`. The clean source snapshot, commands, and passing SDK and workflow receipts are in `29-species-sdk-c6e94d9/`.

| Supply identity | SHA-256 |
| --- | --- |
| Recipe | `78527a612c369ffc322807432b21e5059fa56795473cf8fa3b5b891163cc0df7` |
| SDK | `90fe0293104f76adbc2cf166da2439b0d8678d93ac63cb7dac3f58f93a4dfae0` |
| SDK ZIP | `a71ed5bb11c9c324671abed0254520bedff5c008ee816a2afe1cd4735e16b2bf` |
| Core CLI APE | `ea830dc6493c0b7302065c631a27f986f2c7d73976e620363cb4b2e2644bf638` |
| Producer receipt | `88802b9fca755af2b5a0d1c93bdb5bbd1518c0df9202df0445bb4e07b9ba0fd4` |
| Workflow receipt | `62c3b1beeabdd0bf5bfc8a034765ea0fca1cea965803dab3d721a76902127130` |

- `29-species-c-linux-c6e94d9/` records eleven package-only C cases, their fixture and executable hashes, raw outputs, and temporary workspace cleanup. `29-species-c-win-c6e94d9/` records all seven applicable cases on Windows x64 using the same two executables. The real FIFO cases ran on Ubuntu only.
- `29-species-file-stream-oracle-c6e94d9/` and `29-species-cli-win-c6e94d9/` record five file-stream CLI matches on each host using the same APE and the per-host locked Node v24.21.0. The product-only unsupported case passed on both hosts. The ticket fixtures have zero npm inputs.
- `29-species-neighbors-c6e94d9/` records six async-file, three Readable, 43 Writable, and 12 capability contract cases, as well as embedded-source and generated-capability checks. `29-species-preflight.json` records the passing Ubuntu worktree preflight.

The Linux-only capability profile `29-filehandle-close-promise-hooks` records the observed mismatch with an attached ReadStream and a throwing `Promise.prototype.constructor` getter. The evidence record binds the exact reports for `377c4f6` and `c6e94d9`. The checked-in CJS fixture matches the bytes used in both reports. Its separate replay suite reproduced both `c6e94d9` comparison outputs byte for byte in `29-species-capability-tracked-replay/`. The catalog generation check, Ubuntu preflight, and all twelve capability contract tests passed on the updated source.

The three held FIFO cases also pass with an assertion that exactly one native handle remains charged after Runtime close and before the read is released. It is the FileHandle's pending read descriptor after the idle guard descriptor has closed. The final snapshot reports zero handles. The Ubuntu replay against the frozen `c6e94d9` SDK is in `29-species-held-handles-c6e94d9/`.
