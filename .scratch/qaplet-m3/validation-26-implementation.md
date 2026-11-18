# 26 implementation validation

**Classification:** aggregate. This is an execution/identity summary, not an independent Standards or Spec review. Ticket Status remains ready-for-agent and Execution remains in_progress pending the root reviews and merge.

## Frozen current inputs

- Product source: `d2d2bde8d98d279ff9a01cc48caab93bbced2c75`; latest integration `830520a` is merged. No engine input, host setting, CI, push, or PR change.
- SDK supplier: [26-sdk-13](../../out/qaplet-m3/26-sdk-13/sdk-build.json), Ubuntu only. Recipe `638a055eb3df2d26201d6f49f162e6e1694e0f714e044c6c1d7ad82f80675922`; SDK `73b66434f6666fd4158ae4698830ba70478479d07a16de0f1abfb7f383b1e5b5`; CLI `f79da284639b833f3ee1571e616737ebaeb604489da3582bf0586f0922fd79ad`.
- Current neutral identities, raw receipts, retained-path maps, source/recipe verification and final documentation head are collected in [the handoff index](../../out/qaplet-m3/26-handoff/evidence-index.json).
- Root independently verified 491 recipe files and 1002 frozen source files. One owned worktree Markdown CRLF preimage was retained and restored byte-for-byte from the frozen file; no Git blob or recipe changed. Root also verified 354 distribution files, 325 SDK components and 353 exact ZIP members. Those audits remain byte/member checks, not semantic reviews.

## Current execution

| Seam | Actual scope and result |
| --- | --- |
| [Windows file differential](../../out/qaplet-m3/26-complete-windows/report.json) | 8 assertion-only fixtures, identical fixed Node v24.21.0 flags, supplied SDK13 bytes: pass |
| [Linux file differential](../../out/qaplet-m3/26-complete-linux/report.json) | Same 8 plus real permission/mode fixture on native `/tmp`, normal UID: pass |
| [Linux product isolation](../../out/qaplet-m3/26-complete-isolation-linux/report.json), [Windows product isolation](../../out/qaplet-m3/26-complete-isolation-windows/report.json) | Deliberate logical-fd lifetime and pristine dependency capture; product-only, not Node parity: pass |
| [Sealed package C](../../out/qaplet-m3/26-complete-c/consumer.json) | Public header/archive only, compiled outside checkout on Ubuntu; ordinary owner/reentry, private cwd, cross-Runtime fd, file/native/storage limits, stop and legacy controls: pass |
| [Same supplied C bytes on Windows](../../out/qaplet-m3/26-complete-c-windows/report.json) | Ordinary C case and five separately marked controlled cases: pass; all three streams regular files |
| [Own-source local check](../../out/qaplet-m3/26-retained-local-checks/check-26-07/workflow.json) | Native Ubuntu snapshot, exact product source: 525 contract tests, 248 explicit external-evidence skips, native bootstrap: pass |

The fixed Oracle binaries were rehashed against the lock and their original archive members in [oracle-inputs.json](../../out/qaplet-m3/26-final-identities/oracle-inputs.json). Original signature verification is inherited from acquisition, not rerun here. `NODE_OPTIONS` and `NODE_PATH` are removed for fixture children. Source, fixture, executable, flags, OS, argv, stdout/stderr, exit, timeout and reap facts are retained. Linux `/tmp` data is mapped to retained byte copies; actual mode observations remain in the original native receipts.

## Ownership and failure proof

The ordinary C seam observes an owned fd through a public Host callback before stop, checks Host cwd remains unchanged while the application changes its private cwd, and rejects foreign fd authority. After `qaplet_run` returns EXECUTION_STOPPED, the completed owner checkpoint has called application shutdown, including file shutdown and loop/waker shutdown; that barrier explains native handles zero. Zero is not asserted merely at STOP_REQUESTED. Close followed by QUIESCENT then destroy proves the successful cases' Runtime retirement.

Controlled native read/write probes retain actual short counts and a written prefix before ENOSPC. The deadline case requires the delayed native-read event, then the core deadline result after return; it does not claim hard syscall preemption. The heap case requires public capture of the live file before actual engine allocation refusal. The calloc refusal window requires an actual refusal event, no allocation ordinal/count assertion, no file creation, MEMORY_LIMIT first cause and preservation after a later stop.

The controlled close case returns EIO after a real close and replacement open. It verifies authority revocation, replacement still open, CLOSED plus non-QUIESCENT, actual cleanup errno/domain, and destroy BUSY. Its `native_cleanup_complete` is deliberately false. Process exit is not Runtime quiescence and is not promoted to successful ownership retirement. This synchronous module creates no worker/helper; unrelated CJS held-executor evidence remains in its original accepted scope.

Logical-fd EBADF produces the Node-facing fields without inventing a native syscall. The public C/JSON seam checks fresh native history NONE/0, actual OS ENOENT domain/value from C errno, and preservation of that history after another logical rejection. Closed-fd readFile errors retain the Oracle's fstat versus UTF-8 read syscall shape.

The Node-only DataView byteLength adapter preserves valid empty zero, detached/OOB TypeError, descriptor/name/brand and ordinary overrides, with post-open exception/truncation ordering. It uses native error branding and captured prototypes; unknown exceptions and latched core/OOM causes are rethrown. Public legacy eval controls before and after Node Runtime use keep the supplied engine's legacy behavior. Engine bytes are unchanged.

## Retained earlier scope and limits

All earlier suppliers and raw runs keep their original source/recipe identities. In particular: initial packaging and generated-EOL failures; baseline missing-fs reds; original Node's fd reuse observation; early Windows path-field and getter reds; invalid low-storage consumer configuration; missing pread wrapper routing; SDK04 whole-file backing refusal; and SDK08 detached DataView failure are not relabeled as current passes. Previous positive runs likewise remain their original scope. The current complete catalog uses SDK13 directly, so no old binary bridge substitutes for current product execution.

[External compiler retention](../../out/qaplet-m3/26-handoff/external-retention.json) preserves exact SDK members and generated compiler work before removing only the verified owned `/tmp/qaplet-sdk-consumer-*` directories. Raw reports retain their original path spelling. Reusable inputs and build caches stay under main `.cache/`; final artifacts and receipts stay under main `out/`.

macOS, Linux ARM64/actual 64K, long duration, full M1/M2 evidence replay and formal M3 gates are not_run here. Callback/Promise fs, FileHandle, directory APIs, streams and stdio mapping are outside ticket 26. Capability entries remain partial; no module-wide or formal M3 support is inferred. Independent Standards/Spec judgement and root merge remain required.
