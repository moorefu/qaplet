# 12 完整两轴审查聚合

2026-11-19：本文件在两个 fresh 独立报告均返回后创建，仅为 aggregate，不进入下轮两轴公共材料。
固定完整范围 `3f030f8790d9ac2c5b3441c5c697c5a6d8d13a01...9da0b677840df98faca98f145d7726f2ca808d5a`，13 commits；产品/夹具 `6d6bd8f30b8a888dbe025bbf5112a9d61489ccf0`。
两包派发前已生成并验证，root另行复验；全101个变更Git文件、所选受控原件及12份不变ticket要求前缀分别快照，Comments和聚合均排除。边界记录见 `out/qaplet-m3/12-handoff-materials-verification.json`。
12保持in_progress，尚未合入或接收；后续fresh修复者处理全部发现，再对新head完整复审。现有普通/受控成绩、原失败、20项path-only临时路径限制均保留各自范围，不能改签新源码。

## Standards

Reviewed the full product range `3f030f8790d9ac2c5b3441c5c697c5a6d8d13a01...9da0b677840df98faca98f145d7726f2ca808d5a` using the verified Standards packet (packet SHA-256 `18a61f489a73eff2ec76edbc7ddb15d125bf5148518e4f86b642d6bd700a673b`). Generated artifacts and mechanical lock fields were considered with their generating changes; tooling-enforced formatting is excluded.

- **P2 — Documented validation-rule breach:** `scripts/node_format_acceptance.py:23–24` and `scripts/node_format_os_acceptance.py:47` remove only `NODE_OPTIONS` and `NODE_PATH`. The Oracle environment contract in `docs/development/node-oracle.md:53–54` also requires removing `NODE_EXTRA_CA_CERTS` and `NODE_ICU_DATA` and recording the removed names. Both runners call the fixed-head `scripts/node_buffer_acceptance.py:24–30` helper, whose subprocess inherits the remaining environment. Ambient values can therefore change Oracle startup or diagnostics while these runners issue ordinary pass/fail results. Centralize a four-variable sanitized subprocess environment and record its cleared names in both receipts. This is a static runner defect; it does **not** establish that any retained execution actually had either variable set.

- **P3 — Possible Duplicated Code (judgment call):** new `src/node_module_store.c:214–218` and `src/modules.c:481–486` repeat the existing `src/cjs.c:196–200` close/ledger sequence: `int result=file ? fclose(file) : close(fd)` followed by `--r->native_handles`, uncertain-handle retention, and first cleanup-error recording. This makes one ownership-policy correction require coordinated edits in three readers. Extract a shared accounted-source-close helper, preserving the legacy reader's conditional Node accounting. No documented standard forbids this duplication; this is the Fowler heuristic, not a correctness finding.

No other documented-standard breach identified. Static review only; no new product/platform executions. CLOSED, handoff, physical completion, and quiescence remain distinct in the inspected ownership paths and held-executor negative test.

原报告 SHA256 `0fb48e4565064bf427d9685333d498e1908108dcd5b2d8b6fcb108641b6e98ed`。

## Spec

Spec review: changes requested. Full range `3f030f8...9da0b67`, all 13 commits; verified Spec packet SHA-256 `042a110fb268e9ceccd102eb22db4534b67811976a428cd03f206174daeed553`. Findings use fixed-head packet lines.

1. **[P2] Accept Node-valid BOM package metadata.** Ticket requires “最近package type…均按固定Oracle”; B08 requires Node format selection. At `src/node_module_store.c:263–265`, package text reaches `JS_ParseJSON` without removing its initial UTF-8 BOM. A valid BOM-prefixed `{"type":"module"}` therefore becomes `ERR_INVALID_PACKAGE_CONFIG`, preventing its ordinary `.js` module from loading. Fresh unchanged assertion-only Windows fixture: final ordinary Qaplet exits 1 (`MODULE_LOAD`), fixed Node exits 0. This leaves the package-format requirement partial.

2. **[P2] Reject unknown ESM extensions before executing their bodies.** Ticket requires “格式/加载/链接/求值错误…有真实平台证据”; B20 says “已识别未支持模块/选项/模式…不伪成功、不隐式降级”. At `src/node_module_store.c:340–342`, every extension other than `.mjs`/`.cjs` receives package/typeless selection, and `src/modules.c:542–545` accepts the resulting ESM. Consequently `import('./target.xyz')` under `type:module` executes its side effect; Node rejects with `ERR_UNKNOWN_FILE_EXTENSION`. The fresh same-file assertion passes Node and fails Qaplet. Arbitrary-extension execution is also an unrequested expansion beyond declared file formats.

3. **[P2] Supply the required Oracle cache/failure probes.** Ticket explicitly requires “成功/缺失package配置、无效配置及已建ESMjob失败分类有实际Oracleprobe”. The provided packet supplies product C mutation checks (`tests/native/sdk_node_format.c:43–67`) and ordinary fixed-file Oracle comparisons, but I found no retained original-Node mutation runs establishing these cache/retry distinctions. C-only checks cannot establish the promised Oracle boundary. This is a provided-evidence gap, not a claim that no such run exists elsewhere.

Fresh probe inputs, exact commands, hashes, raw stdio, exits and cleanup are in `spec-probes/report.json` and `spec-probes/extension-observer-report.json`; ordinary APE `7a80594f…`, SDK `7e061af9…`, recipe `5cce7e42…`, original Node 24.21.0, exact three flags and four cleared Node environment variables are bound there. All eight children were actually reaped; no timeout. The empty-query/hash hypothesis failed both sides and is discarded. Registered loader-URL hardening remains an additional T04 case difference, not parity evidence. Historical controlled runs, platform omissions and unavailable original temporary paths retain their narrower scope; future tickets 13–15 are not required here.

原报告 SHA256 `766bf1ab1d8d036e7db40357b221dd5d6b2a4a91d509528fe30574755b31a94d`。

两轴分别计数：Standards 2项（P2规范问题、P3判断性smell），本轴最高P2；Spec 3项P2，本轴最高P2。未跨轴合并或重排。
