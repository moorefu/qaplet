# 12 修复候选完整复审聚合

2026-11-19：两个fresh独立完整报告均返回后创建本aggregate；此前原报告/材料保持原字节。
固定完整范围 `23e7d837f7e078f80118e0c6a65637fb6d2a9c5c...51801acfef987059b2d5960362b68f0102b8c4d6`，19 commits、141个完整变更Git引用；产品/夹具 `fb6df11aaf6860323c2391be42541ad2191833f5`。
两包派发前生成并验证，root复验并检查axis/公共边界；12份不变要求前缀只在Spec，journal/聚合排除，各轴仅自己的最近报告/探针。
12保持in_progress、尚未合入或接收。原三项Spec与前轮Standards问题已修复，但本轮仍有错误合同及准入policy重复需fresh收口，再匹配新供应和完整复审。新旧执行成绩及原件范围不改签。

## Standards

Reviewed the full `23e7d837f7e078f80118e0c6a65637fb6d2a9c5c...51801acfef987059b2d5960362b68f0102b8c4d6` range: 19 commits and 141 product paths in the verified Standards packet, SHA-256 `9ad9fcd438317b216ff9c0fa317eb41d5fad4fd40724ae40b94451253fc56843`. Generated output and mechanical lock fields were considered with their generators; tooling-enforced formatting is excluded.

No documented-standard breach identified. The prior Oracle-environment finding is repaired: the shared subprocess helper removes and records all four required variables. Two packet-only Python child checks passed, including an explicit environment; these establish helper isolation, not new Node/product/platform acceptance. The prior close-ledger duplication is repaired by `qaplet_source_close`, including conditional legacy accounting and uncertain ownership retention.

- **P3 — Possible Duplicated Code: centralize native-handle admission (judgment call).** `src/node_module_store.c:119–124,225–230`, `src/modules.c:517–522`, and `src/cjs.c:187–194` repeat the same locked policy: read `snapshot.termination_reason`, reject a non-OPEN lifecycle, test `qaplet_native_handles_room_locked(...,1)`, then increment the current/peak handle ledger. For example: `if(!admission && r->snapshot.lifecycle!=QAPLET_OPEN)admission=QAPLET_BAD_STATE;` followed by `int handles=!admission&&qaplet_native_handles_room_locked(r,1);`. One admission-policy change therefore needs coordinated edits across canonicalization and three readers. Extract one shared reservation helper returning the typed admission result, while preserving caller-specific error construction and the lock boundary. This concerns reservation, separately from the repaired shared close operation; no documented rule forbids it and no correctness failure is claimed.

The inspected held-executor and uncertain-close tests preserve CLOSED, handoff, physical completion/join, and quiescence as distinct observations. No new product execution or formal platform/soak claim was made. Probe identities, raw logs, commands, actual exits, and cleanup scope are retained in `standards-probes/`.

原报告 SHA256 `45a8b2b1d68d5d6ac36a0875593a333b3ee7b88f7838923eba9e0b15addf1a72`。

## Spec

Spec review: changes requested. Reviewed the complete `23e7d837f7e078f80118e0c6a65637fb6d2a9c5c...51801acfef987059b2d5960362b68f0102b8c4d6` range: 19 commits, 141 changed product references. Packet SHA-256 `1347be15bb0a172f83b73a6e82040a73390fe6fe86390450907f2c08978b7255`; all 3,090 context files and both packet files verified.

1. **[P2] Preserve the declared unsupported error for recognized deferred ESM formats.** B20 explicitly requires “已识别未支持模块/选项/模式” to return “ERR_QAPLET_UNSUPPORTED”; ticket 12 explicitly applies B20 on first integration. At fixed-head `src/node_module_store.c:339–342`, `qaplet_node_check_esm_extension()` labels every non-js/mjs/cjs suffix unknown. Consequently dynamic imports of existing `.json`, `.node`, `.wasm`, `.ts`, `.mts` and `.cts` targets reject with `TypeError/ERR_UNKNOWN_FILE_EXTENSION`. Those same recognized formats are explicitly guarded as unsupported for main/CJS requests at `src/cjs.c:269–275`. Fresh unchanged assertion-only public Windows fixtures reproduce all six wrong codes, preventing applications from reliably distinguishing an intentionally unavailable format from an unknown extension. Bodies remain unexecuted. This is a partial B20 requirement and implemented-looking wrong behavior; implementing JSON/interop is not requested. Keep truly unknown `.xyz` on its Oracle-compatible error and classify recognized deferred formats before that fallback.

No separate unasked behavior or scope creep finding. The prior BOM and arbitrary-extension execution defects now pass fresh same-file Windows checks on both current Qaplet and fixed Node. The prior Oracle evidence gap is repaired: retained Linux/Windows original-Node mutation runs use the actual public-C drivers/targets, with the safe-diagnostic getter difference explicitly isolated.

Full-scope inspection covered B08/B09 and applicable B20–B22, compiler/rejection ownership, capabilities/types, low-limit and lifecycle/retirement cases. Supplied runs were inspected, not independently rerun; historical artifacts, missing temporary-object identity, unrun formal hosts/soak and optional Windows file-symlink privilege retain their recorded limits.

Fresh script, inputs, exact commands, hashes, raw stdio, exits and cleanup are in `spec-probes/report.json`; scope notes are in `spec-probes/scope-audit.json`. Actual current CLI `9164a766…` and Node `ba4e6d11…` were rehashed. All 16 children were actually reaped without timeout. Deferred-format Oracle observations are not claimed as parity.

原报告 SHA256 `995055acc95e2a93cd24743d76eee01def6ca2b134d731eb3e84a66e43d4d22b`。

两轴分别计数：Standards 1项P3判断性smell、无规范硬违规；Spec 1项P2。本轴最高分别P3/P2；未跨轴合并或重排。
