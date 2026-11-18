# 26 平台修复版审查与材料边界记录

2026-11-19：两份报告均返回并核对摘要后记录；本候选不接收，票26继续in_progress。

- Base `a4c22d5682b397bbbca16d094b80665fc7f7643b`；head `bc5a50ddf2598ef29f9bbf1356979c1f5d841124`；产品 `4722235a1b5a7679b0fa2e1eb04b80441768f40a`。
- 供应 `out/qaplet-m3/26-platform-fix-sdk-03`；recipe `35f1d233ab554c5158354e61bcc91954ef434423b831b252311c6ba4eb86174f`。运行/中间失败/旧原件保持各自身份，95338文件索引不重签。
- 两轴材料分别生成、验证、fresh派发，见 `out/qaplet-m3/reviews/26-sync-files-4722235-bc5a50d/dispatch.json`。
- 材料缺陷：票26被整体标记reference，Comments中的旧Spec修复结论摘要因reference diff规则进入Standards diff。未暴露对轴报告正文，但仍是分类缺陷；Standards下列结果仅保留为带边界限制的静态观察，不据此签发独立通过。原packet/报告不覆盖。
- 已证明base/head的票据需求正文（Comments之前）完全同字节，见 `out/qaplet-m3/26-ticket-reference-bc5a50d/proof.json`。下轮以原路径aggregate隔离执行journal，提供该fixed-head干净需求前缀与相等性证明；若需求前缀改变则必须保留其规范diff，不能隐藏。补齐fixed Design reference；每轴只附自己的最新前次报告/probe。
- Standards报告SHA256 `974c234bc8be1b2aafab1738799b8d4f236cac5f60858ba8ad2b74e8c6610e46`；Spec报告SHA256 `99269bccfd27e3ecdc87b90d66427e22b17ecf1836c68105c0b8bbcafc13e8ac`。
- 范围更正：父B14的“基本”修饰Stats/Dirent，不能据此为flag参数自行创设缩减。固定Node公共文档明确列出的五个Windows UV flags仍属待实现；matrix标unsupported只说明缺项，不是合同豁免。

## Standards（静态观察，材料边界限制）

# Standards review

Base: `a4c22d5682b397bbbca16d094b80665fc7f7643b`.
Head: `bc5a50ddf2598ef29f9bbf1356979c1f5d841124`.
Reviewed the complete feature diff and permitted frozen implementation/reference contexts in the verified Standards packet.

No documented-standard breach found. The previous Standards finding is resolved: `scripts/node_files_acceptance.py:8,13–14,19,23` removes and records all four ambient variables required by `docs/development/node-oracle.md:53–54`.

- **[P3] Possible smell — Mysterious Name (judgment heuristic).** The new cross-language dispatcher uses unnamed operation numbers: `src/node_files.c:108–125` distinguishes 7, 6, and 4, while `src/node_files.js:21,50,60–61` sends those values and 0/3. These encode unrelated actions such as checking a native exception, validating paths/flags, opening, and closing. A reader must inspect both implementations to determine what each call does, and a changed literal can select a different valid operation. Give the protocol operations descriptive names in the JS provider and a matching C enum (or generate both from one small definition). This is a maintainability suggestion, not a documented rule violation or demonstrated behavior failure.

All twelve supplied Fowler heuristics were considered; no other sufficiently substantive actionable smell was identified. Static ownership review preserves instance membership, admission before effects, core first cause, and uncertain-close responsibility. CLOSED, owner handoff, physical exit/join, and native quiescence remain distinct; uncertain close retains BUSY and does not claim cleanup success. Capability declarations remain partial/not_run.

No builds, product executions, or new behavioral probes were performed. Retained execution identities and byte audits are not promoted into new semantic results. No product files were changed. No opposite-axis report or linked aggregate narrative was opened; the issue diff contained only a generic statement that earlier Spec findings were repaired, from which no conclusion was inferred.

## Spec

Reviewed the full feature diff `a4c22d5682b397bbbca16d094b80665fc7f7643b...bc5a50ddf2598ef29f9bbf1356979c1f5d841124` and its complete commit list against the verified Spec packet. One missing/partial requirement; no additional wrong-implementation or unasked-scope finding.

- **[P2] Implement the documented Windows numeric open flags instead of excluding them.** SPEC `.scratch/qaplet-m3/spec.md:352` requires “基本 Stats/Dirent、encoding、flag、mode、recursive、force、withFileTypes”; `:23` requires “使用固定原版 Node v24.21.0 对声明合同做同用例差分”. Fixed-head `src/node_files.c:52–54` rejects all five publicly documented Windows `UV_FS_O_FILEMAP`, `UV_FS_O_TEMPORARY`, `UV_FS_O_SHORT_LIVED`, `UV_FS_O_SEQUENTIAL`, and `UV_FS_O_RANDOM` flags. These belong to the [fixed public file-open contract](https://nodejs.org/download/release/v24.21.0/docs/api/fs.html#file-open-constants), independently of additional internal libuv constants. Applications requesting these valid flags cannot open/read/write/append files; temporary-file deletion semantics are unavailable. The same numeric decoder affects `openSync` and the three whole-file APIs. Labeling these options unsupported in the capability matrix records the omission without satisfying B14; no approved scope exception is supplied. Fresh identical assertion-only `spec-probes/windows-public-flags.mjs` passes all 20 flag/API combinations on original Node (exit 0), while the current supplied product rejects all 20 with `ERR_QAPLET_UNSUPPORTED` (exit 1). `spec-probes/report.json` binds SDK03 CLI bytes, archive-verified Oracle, fixture, frozen documentation excerpt, all three flags, four cleared ambient variables, regular-file streams, resulting files and actual bounded reaps. This finding is Windows-specific.

The prior basic numeric Windows finding is repaired: the exact original fixture hash is replayed successfully against 4722235/SDK03. Read-extent and whole-file numeric-operand repairs remain present. Full-source review also covered overload/getter order, encodings/modes, fd isolation/nonreuse, admission and actual storage, partial effects, source-separated errors, stop/FAILED and close ownership. Current package-only C evidence retains uncertain-close cleanup=false/non-QUIESCENT/destroy BUSY. CLOSED, owner handoff, executor retirement and native quiescence remain distinct; earlier blocked/failed reports and unrun formal platform gates retain their own scope.

## 后续

Standards：0项文档硬违规，1项P3命名启发式，且本轮不签发独立通过。Spec：1项P2，最严重为五个公开Windows flags缺失。不跨轴重排。

另一fresh修复者实现五个已声明Windows flags并验证真实资源语义，同时为私有操作协议命名。FILEMAP/TEMPORARY及访问提示等按固定公开文档/原版源码和OS事实落实；不能透传冲突位或以透明记录替代实现。新的资源须同时遵守有限预检、实际分配/OS失败来源、stop/close/真实退役。冻结新源码和匹配供应后，使用干净需求材料重新进行完整fresh两轴审查，再由fresh merger接收。父M3与正式门禁仍未完成。
