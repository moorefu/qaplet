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
