# 26 同步文件独立审查

2026-11-19：两份独立报告均收齐并核对摘要后聚合。本候选尚未接收，票26继续in_progress。

- Base：`830520a024c9f006d961e5670aae8224b6a5a1d8`；head：`1d207453ec852e59acdd672efbe8c6779c77473b`。
- 测试产品：`d2d2bde8d98d279ff9a01cc48caab93bbced2c75`，供应为 `out/qaplet-m3/26-sdk-13`，recipe `638a055eb3df2d26201d6f49f162e6e1694e0f714e044c6c1d7ad82f80675922`。
- 两轴材料分别生成、验证后派发给fresh上下文，见 `out/qaplet-m3/reviews/26-sync-files-d2d2bde-1d20745/dispatch.json`。报告与实际probe原件保留，不覆盖初轮结果。
- Standards报告SHA256：`74cd399b104e72b1fca7dc2668c1d0be9932405509b898732b623b28f37ceab8`。
- Spec报告SHA256：`f8bcff0ae031d2124d33654950abbbcc00f507ba7bf58a7d4183020c588d6474`。

## Standards

# Standards review

Fixed base: `830520a024c9f006d961e5670aae8224b6a5a1d8`.
Fixed head: `1d207453ec852e59acdd672efbe8c6779c77473b`.

No actionable findings. No documented-standard breach or sufficiently substantive Fowler heuristic finding was identified in the changed hunks.

The review used only the Standards packet and permitted fixed-head source context. The governing references were AGENTS.md, GLOSSARY.md, ADRs 0005–0012, the agent conventions, development/environment/SDK documentation, Node Oracle documentation, input-lock documentation, and .gitattributes. Tool-enforced formatting and generated-output consistency were excluded from findings.

In particular, `src/node_files.c`, `src/execution.c`, and `src/runtime.c` retain uncertain-close records and native responsibility, revoke logical authority, and keep native retirement distinct from application completion and CLOSED. The new public C consumers and acceptance runners distinguish ordinary, controlled native, controlled allocator, and engine evidence; uncertain ownership is not reported as complete cleanup. Capability entries remain partial/not_run, with declarations checked against their provider metadata.

All twelve supplied Fowler heuristics were considered as judgment calls, not mandatory rules. No speculative abstraction or repeated structure warranted a requested refactor in this scoped change.

This is a static Standards review, not a new execution result or a compatibility/acceptance certification. No product files were changed and no probes were run.

## Spec

Reviewed fixed base `830520a024c9f006d961e5670aae8224b6a5a1d8` through head `1d207453ec852e59acdd672efbe8c6779c77473b`, using only the Spec packet and fixed-head implementation. Two wrong-behavior findings; no additional scope-creep finding.

- **[P2] Validate the complete BigInt read extent.** Spec `.scratch/qaplet-m3/spec.md:359`: “read/write 返回实际短计数，position/当前游标与编码/Buffer 重载按 Oracle。” At fixed-head `src/node_files.js:64` and `:76`, `position()` checks the BigInt alone, without the requested length. `readSync(ownedFd, new Uint8Array(1), 0, 1, 9223372036854775807n)` therefore reaches the OS and throws `Error/EINVAL` with `syscall='read'`. Fixed original Node 24.21.0 rejects it before I/O with `RangeError/ERR_OUT_OF_RANGE` and no syscall field. Applications consequently receive an OS failure instead of the required argument error. Pass the effective length into position validation and reject overflowing extents while retaining the zero-length short circuit. Identical assertion-only Windows CLI probe: `spec-probes/position.mjs`; raw runs and identities: `spec-probes/report.json`, `product.stderr`.

- **[P2] Preserve whole-file numeric operand classification.** Spec `.scratch/qaplet-m3/spec.md:418`: “声明内 Node/OS 错误 | 仅比较实际存在的 class/code/errno/syscall/path/dest，保留 throw/回调/Promise 通道”. At fixed-head `src/node_files.js:107–109` and `:119–122`, every number becomes a borrowed fd and is routed through `fd()`. Consequently `readFileSync(1.5)`, `writeFileSync(1.5, 'x')`, and `appendFileSync(1.5, 'x')` throw `RangeError/ERR_OUT_OF_RANGE`; the fixed Oracle treats these operands as invalid paths and throws `TypeError/ERR_INVALID_ARG_TYPE`. The same mismatch affects NaN, Infinity, and 2147483648, including UTF-8 read options. Preserve the Oracle's distinction between whole-file fd/path admission and low-level fd validation. Identical assertion-only probe `spec-probes/high-numbers-all.mjs` passes Oracle and fails all sixteen product checks; receipts: `spec-probes/high-numbers-all/report.json` and `product.stderr`.

Both probes used SHA-verified supplied SDK13 APE bytes, the fixed original Oracle and required flags, cleared ambient NODE_OPTIONS/NODE_PATH, regular-file stdin/stdout/stderr, bounded normal-user execution and actual reap. These are public behavior checks, separate from the retained controlled-native/engine evidence.

## 后续

Standards：0项，无最严重项。Spec：2项，均P2；分别是BigInt读取extent的参数边界与整文件数字操作数分类。不跨轴重排。

fresh修复者在自有branch/worktree重放相同公开反例，修复后冻结新源码、重新供应并做适用定向验证。之后生成、验证新head的完整两轴材料；每轴只提供自己的前次报告。接收与合入由有效复审和fresh merger完成，父M3与正式门禁仍未完成。
