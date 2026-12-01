# M3 #43 public C execution evidence

2026-12-02. Windows x64 and Ubuntu 22.04 WSL2 x64 each ran 27 package-external C variants using the same four Ubuntu-linked images. Both hosts passed `18-execution-config`, `18-application-deadline`, `18-active-execution`, `18-performance-pre-entry` and `18-controlled-execution`. The ordinary images ran 15 ordinary variants and one deliberately held-executor variant. The separately linked probe image ran 11 controlled variants, including its reference modes. Windows kernel `10.0.22000` and Linux kernel `6.6.87.2-microsoft-standard-WSL2` each reported native x86_64 execution and 4 KiB pages.

The configuration host covered defaults, finite overrides, ABI and bad input, foreign-thread query, HostNotify refusal and legacy unsupported behavior. The deadline host ran finite driver wait, before- and after-entry Host dwell, and stop-first ordering. The active host ran shared root and callback ledgers across drivers, separate callback ledgers, effective limits, infinite Promise and nextTick work, shared dispatch, owner JavaScript, synchronous native calls, and the legacy M1/M2 absolute deadlines. Its long Host dwell fixture also covers pre-entry and post-entry `performance.now()`. The held executor case verifies physical-pending cancellation, destroy BUSY, and quiescence after release and retirement.

| Observed leader exit interval | Windows x64 | Ubuntu WSL2 x64 |
| --- | --- | --- |
| Native wait and application deadline | 1.276–1.292 s | 1.275–1.286 s |
| Host dwell and application deadline | 2.571–2.586 s | 2.563–2.573 s |
| Stop first | 1.338–1.353 s | 1.338–1.349 s |
| Long Host dwell and pre-entry performance sample | 31.765–31.781 s | 31.766–31.776 s |
| Held executor deadline and retirement | 1.278–1.294 s | 1.284–1.294 s |
| Legacy M1 absolute deadline | 31.005–31.020 s | 31.009–31.019 s |
| Legacy M2 absolute deadline | 30.010–30.026 s | 30.034–30.045 s |

The probe image used `--wrap` for `clock_gettime`, `JS_ExecutePendingJob`, `poll`, `malloc` and `send`. Both architecture symbol inventories contain all five wrapper definitions on the probe and zero of these definitions on the ordinary images. The modes exercised engine GC, clock refusal at creation, pump and performance sampling, and first-cause ordering against stop, allocation refusal and wake failure. The C assertions ran against actual supervised processes. Each command retains exact regular-file stdio, byte counters and the monotonic leader interval. The owner scope was a non-breakaway Job on Windows and a POSIX process group on WSL. Both recorded zero retained processes and complete cleanup across every variant.

The Ubuntu supplier source was `240d7f025a3b0c5cfde5821866b7cac7923ddde9` with recipe `e40f141ce1cc69ca5d20632ec79761fe59c5a6650573da58e16de9561a2f4758`. All 1,230 recipe inputs matched the integration base `2ee7df9e880c25b17b5f377b9d8352e33b713c17`, donor Git blobs and implementation worktree bytes. The sealed SDK identity was `d8487710fe8db299b2bc6fca0fdb30905e40fcd6ba041d2a6f757e1adb8f32a0` and its ZIP SHA-256 was `2ff5d8f26ac8a8e59b69f06f1659fc2ceacad428aef29eee8c038c4af282e6c5`. The existing SDK driver used the sealed public header, static archives, four original C sources and original case fixtures in a temporary external build tree, then removed it. The first successful link recorded the implementation checkout as audit cwd. The retained rerun bound that cwd to the sealed donor checkout and produced byte-identical images.

| Original | SHA-256 |
| --- | --- |
| Configuration image | `4395ed7d25dbcd462fef7fd246611940838c5d0551a74def792d0a758dcbdb39` |
| Deadline image | `582249ac31737638a0df128f9a5f72cc5d4895c997a1d0485e3d4749b7a6daa4` |
| Active image | `c4451c4a88c93b70ad07bc0877feb91bdc2522dbc79291a2f4f6d1131124091c` |
| Link-wrapped probe image | `1a527ae9f9782127333078c12305412b34b6b74b3f46daff03d710df93939a1d` |
| Ubuntu build receipt | `d48b627a3dc8bd94b6f0e83948ba90c00ea70c7afb47b6e6c5ea4730431a88ac` |
| Windows lane | `1511e924b80573756ad999644a7bd41a867be5dec61d87934be2e24826c102f5` |
| Ubuntu WSL lane | `22a5205e77536264bdd8a29dbc8ab3cbb92ec7db91a80477db79131a798dd309` |
| File-only ZIP | `094ee681c1b1da53e3a173a58d83f8b9baa7d845b78ab112663ec0135ce76c4e` |

The independent readers ran on Windows and Ubuntu WSL against separate extractions of the 104,785,575-byte ZIP. The first Windows replay exposed equivalent Windows/WSL receipt paths to the same archived leaf. The reader now checks the mapped physical file identity and the same ZIP replayed successfully on both hosts. Windows archive controls exercised an absent stdout, hard-linked stderr borrowed from a sibling with identical bytes, and a malformed receipt with the sibling absent and link still present. The preflight reported the surviving linked leaves before receipt parsing. Replays also rejected a falsified capture byte counter and each cross-scope image substitution. The affected contracts stayed nonpassing while unrelated contracts and the Ubuntu results retained credit. The M3 Python contract suite ran 140 tests per host, with three expected Windows skips and zero failures.

Run `scripts/m3_ci.py build-execution-c` on the Ubuntu supplier, `scripts/m3_ci.py run --lane execution-c` on each host, and `scripts/m3_native_matrix.py evaluate` with `native.<target>.execution_c` receipt selections. Commands, raw captures, the recipe comparison, independent controls and ZIP are under [R35 execution evidence](F:/qaplet-m3-build-work-20261201/r35-execution-c/). The [Ubuntu build receipt and audit originals](F:/qaplet-m3-build-work-20261201/out/sdk-240d7f0/combined/supply/execution-c/) are under the existing sealed supply.

The existing Node performance and root-wait Oracle routes remain in the catalog. Oracle and npm inputs are inapplicable to these C invocations. This selection leaves 429 other rows pending on Windows and 428 on Ubuntu WSL. Linux ARM64 and both macOS targets have no selected C receipts in this local matrix. #43 stays `in_progress`.
