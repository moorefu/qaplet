# 26 admission 修复后的完整独立复审

2026-11-19：两份独立报告均已返回后聚合。固定 base `bc71a449e0322d546914763bd7c94b086b17e1e6`，head `d4a75bbabc6e7a64527a61e8337957afaf7d7d00`，产品 `f5d39f422943abf54d0d67ebab41fbdac2df042d`。范围为原始26全票及全部修复的44个提交、72个完整非journal变更文件，不是最后修复delta。

先生成、分别验证并直接检查分类及公共叙述，再派发fresh两轴。whole issue Comments排除，Spec使用固定Git且前后相同的12份要求前缀，Standards无ticket前缀；各轴只收到自身最新旧报告/probes。公共材料仅规范、完整源码、执行事实与中性字节/绑定证明。独立审查者再次重验各自packet；本聚合不进入任一packet。

材料与原报告均在 `out/qaplet-m3/reviews/26-sync-files-f5d39f4-d4a75bb/`。Standards packet SHA256 `8df8a6c1ad308d0690825e3f6245efae17411ec8d1473374f086ad3d7ee238d7`，Spec packet SHA256 `3127225fb6c82e5c635863f184c6af8416f57398937b2c3ec1cce53fe8c657e8`。原报告各自保留，不改写旧发现或历史失败。

## Standards

# Standards review

Base: `bc71a449e0322d546914763bd7c94b086b17e1e6`.
Head: `d4a75bbabc6e7a64527a61e8337957afaf7d7d00`.

Reviewed the complete 44-commit feature-and-repairs range, not only the admission repair: all 72 changed nonjournal files, including the C/JS provider, Windows mappings, lifecycle integration, capability declarations, packaging, public consumers and fixtures. The packet's 2,419 recorded members passed independent SHA-256/size, exact-membership, audience and selection checks. Packet SHA-256: `8df8a6c1ad308d0690825e3f6245efae17411ec8d1473374f086ad3d7ee238d7`.

**Findings: 0 documented-standard breaches; 0 actionable Fowler heuristic findings.** All twelve supplied heuristics were considered; tooling-enforced consistency checks were not reported as findings. The prior opaque fault-control finding is repaired by the named `file_fault` enum, exported Host constants and corresponding fixture imports (`tests/native/sdk_node_files_faults.c:14–29,85–105`).

Static review found no conflict with ADR 0007's sticky allocation/termination cause, ADR 0008's instance-owned logical fd boundary, ADR 0010's synchronous-native active time, or ADR 0012's declaration/evidence boundary. Capability entries remain `partial/not_run`.

In particular, FILEMAP|TEMPORARY reserves capacity before destructive open; actual successful native creations alone increase handle counters/peaks. Empty opens retire unused reservations, and growth admits section/view responsibilities before extension. Uncertain section/file close and view unmap retain their actual responsibilities without blind retry. Managed CLOSED, owner handoff, executor return/exit/join and native quiescence remain separate. The synchronous mapped-copy delay control observes BUSY before native return; uncertainty cases explicitly require non-QUIESCENT/BUSY rather than claiming cleanup success (`docs/agents/review.md:22–24`).

No build or new product execution was performed, and historical evidence was not promoted to this head. Only the supplied Standards packet and review skill were consulted; no opposite-axis report or excluded journal was opened. Verification command/identity receipt: `standards-probes/packet-verification.json`; no child processes were started by that verification script.

## Spec

No actionable Spec findings: no missing/partial ticket-26 requirement, unasked scope, or incorrectly implemented requirement identified.

Reviewed the complete fixed range `bc71a449e0322d546914763bd7c94b086b17e1e6...d4a75bbabc6e7a64527a61e8337957afaf7d7d00`: all 44 commit identities and the packet's 72 complete changed nonjournal files, including the original feature and every repair. Independently verified the Spec packet; `packet.json` SHA256 is `3127225fb6c82e5c635863f184c6af8416f57398937b2c3ec1cce53fe8c657e8`. Normative assessment used ticket/dependency requirement prefixes, parent specification/design/coverage and applicable ADRs, including full B14/B20/B22 and Q5/Q47/Q53.

The previous OPEN-admission finding is repaired. `src/node_files.c` reserves worst-case file-plus-section capacity before `windows_open` performs the original `CreateFile` with temporary deletion/create/truncate effects. Unused reservation retires after an empty/directory open; only successful native creations increase actual handle counts/peaks. Later mapped growth jointly admits section/view responsibility before extension. The conservative two-slot TEMPORARY|FILEMAP reservation does not assert two actual handles. Successful OPEN followed by independent whole-file READ refusal remains a later-stage partial-effect case under B14, not a blanket exemption from admission ordering.

Full-feature review covered logical-fd authority/nonreuse, borrowed-fd ownership/cursors, validation/getter ordering, short/partial I/O, bounded paths/data/native storage, platform flags/errors, allocation/core first cause, cleanup uncertainty, shutdown barriers and capability/type/package wiring.

Fresh Windows execution passed 12 identical assertion-only CLI fixtures on current supplied SDK02 and fixed Node v24.21.0 with required flags. Four ambient Node variables were cleared/recorded; all three stdio streams were regular files and every process was bounded and actually reaped. Fourteen separately identified supplied package-only C cases also passed: ordinary ownership/admission, partial I/O, deadline, heap/allocator refusal and Windows native failures/retention. Uncertain-resource cases deliberately retain non-quiescent/BUSY state; their process completion is not Runtime cleanup. See `spec-probes/report.json` and `spec-probes/c-report.json`.

These fresh results establish their Windows cases only. Retained Ubuntu evidence keeps its original identity; no new Linux, formal-platform, 64K or soak acceptance is inferred.

## 分轴结论与后续

Standards：0 documented-standard breaches、0 actionable smells。Spec：0 actionable findings。两轴原报告SHA256分别为 `15592cc1a79587ffb678ef0bd389f7aed59dfac7ed6b2263d56f617f85411aff`、`f6403812d629040d08e4ffd94d5381dad56bb70f202e94a17b67edf8b664dd08`。原OPEN准入P1和命名P3已关闭；本次新鲜Windows执行为12组公开CLI差分和14组包外C，其他Linux/历史/受控执行保持各自实际身份。

交fresh merger核对主集成、产品字节、原件、状态及适用定向入口后接收。本聚合本身不把Execution改为completed。父M3、正式平台、实际64K与耐久仍未完成；12及其他票无提前验收。
