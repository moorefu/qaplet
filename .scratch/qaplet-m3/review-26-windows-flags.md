# 26 Windows flags 完整复审聚合

2026-11-19：两个 fresh 独立完整报告均返回后创建本 aggregate。原三轮报告及审查材料保持原字节。
固定完整范围 `7459d2c113136520c24aa0aaaeb4e1cfbd729523...d9a6cb0dcfa956fa621e39d6a4ecd31223e51e38`，36 commits；产品 `9bf6f9bc6378564e5089ca2701d145ea7783a6a6`。
两包生成、验证后派发，root独立复验；旧journal和聚合均排除，12份不变要求前缀只在Spec，当前完整源及各自最近独立报告分别隔离。边界记录见 `out/qaplet-m3/26-handoff-materials-verification.json`。
26仍in_progress、未合入或接收。新P1由隔离测试文件及包外公开C重现，须fresh修复后匹配新供应并完整双轴复审；旧SDK02通过与新失败各保留原scope。未实跑正式平台/耐久门禁不晋级。

## Standards

Base: `7459d2c113136520c24aa0aaaeb4e1cfbd729523`.
Head: `d9a6cb0dcfa956fa621e39d6a4ecd31223e51e38`.

Reviewed the full 36-commit range using the verified Standards packet, including the original file provider, subsequent repairs, Windows ownership implementation, packaging, declarations and fixtures. Independent verification passed all 800 packet members; packet SHA-256 is `1cb533b9208d5032999a1044b882162afc7c2ecc04ee0ac1cb4fc5773a75db51`.

No documented-standard breach found. The previous P3 product dispatcher finding is fixed: `src/node_files.c:17–18` names the eight operations and `src/node_files.js:5–6` provides matching names. The earlier Oracle environment correction remains present.

- **[P3] Possible Mysterious Name — judgment heuristic.** The added fault protocol still uses opaque numeric commands across languages. `tests/native/sdk_node_files_faults.c:38,41–46` contains `armed==16`, `armed==14`, `armed==9` and `armed==8`; corresponding fixtures use `arm(16)`, `arm(14)`, `arm(9)` and `arm(8)` in `host-windows-flush.mjs:2`, `host-windows-deadline.mjs:2`, `host-windows-copy-failure.mjs:2` and `host-windows-map-failure.mjs:2`. These represent different flush, delay, copy and section-creation controls. Reviewers must cross-reference both sides to discover their meanings. Give these controls descriptive C enum names and named fixture constants or host exports. This is a maintainability suggestion, not a hard rule or demonstrated execution failure.

All twelve Fowler heuristics were considered. Static review preserves instance membership, admission before effects, sticky allocation first cause, actual HANDLE versus mapped-byte accounting, and uncertain-close retention. CLOSED, owner handoff, executor exit/join and native quiescence remain distinct. Existing held-executor evidence retains its original scope; it is not a new-head execution result. Capability declarations remain partial/not_run.

No builds or new product executions were performed. Packet verification receipts are in `standards-probes/`; no product/Git/CI files changed. No opposite-axis report, excluded journal or aggregate narrative was opened.

原报告 SHA256 `03404915e18b00bf48f934054b0453821532429237d5d8a6df1759fd2803e14a`。

## Spec

Reviewed the full packet diff `7459d2c113136520c24aa0aaaeb4e1cfbd729523...d9a6cb0dcfa956fa621e39d6a4ecd31223e51e38` and all 36 commit identities. Packet SHA `d60690c50ed9df402daac819e89bbbdd14ac967361f74888ed9f6e4ad4c5d986` verifies. One incorrectly implemented requirement; no separate missing-feature or unasked-scope finding.

- **[P1] Admit the mapping section before arming temporary-file deletion.** B22 (`.scratch/qaplet-m3/spec.md:492`) requires “所有接受先同时检查 count、字节、元数据和所属总额”; B20 (`:415`) makes quantitative preflight refusal “仅拒绝操作，不接受新数据，不变 core FAILED”. Fixed-head `src/node_files_windows.inc:66–76` calls `CreateFile` with `DELETE_ON_CLOSE` before `windows_section` checks the second handle slot. With one native slot available, opening an existing nonempty file using `FILEMAP|TEMPORARY` therefore reaches recoverable `RangeError/ERR_QAPLET_LIMIT`, then failure cleanup closes the file and deletes existing user data. This is admission ordering, not a demand to roll back an actual OS failure. Admit the required responsibility before applying the destructive flag while preserving actual-handle accounting and one-slot empty opens. Fresh sealed package-only public C control exits 0; the owned assertion variant exits 256. A second probe validates that exact RangeError/code before writing its marker; after actual bounded reap the marker exists and the original payload file is absent. See `spec-probes/admission-report.json` and `admission-confirm-report.json`.

The previous five-public-Windows-flags finding is repaired: independent identical assertion fixtures now pass all 20 flag/API combinations on current SDK02 and fixed Node 24.21.0. Eleven Windows CLI differential cases pass, including numeric boundaries, getters, detached views, read extents and borrowed descriptors (`spec-probes/report.json`). Full source review also covered finite admission, partial effects, logical fd isolation/nonreuse, shutdown, allocation/core first cause, uncertain handles/views, capability/type/package wiring and retained evidence boundaries. No new Linux/formal-host/soak acceptance is inferred; failed-probe process reaping does not establish Runtime cleanup. Owned probe directories remain retained.

原报告 SHA256 `fe70401678efb44ebf84904eca116392b0e3caa156f77f325a1f9256a213f14b`。

两轴分别计数：Standards 1项P3判断性smell、无规范硬违规；Spec 1项P1。本轴最高分别P3/P1；未跨轴合并或重排。
