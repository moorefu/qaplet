# 12 组合源码的完整独立复审

2026-11-19：两轴均返回后聚合。base `230022d35fa26b078ab4eb8eca443243795abf46`，head `f5bbd07aaa97611b6c756febffbb907333466ebb`，产品 `44c90856785da44c476e808650a59845405604e8`。覆盖原12全票、全部修复及已接收26组合的24提交／163完整非journal变更文件，包括83处08说明压缩，不是最后修复delta。

两套packet先生成并分别验证；根检查公共Markdown及94种JSON自由叙述，独立材料审计检查151份嵌套叙述、排除4份混合准备记录。whole issue Comments及根聚合不进入材料，Spec独有12份固定Git相同要求前缀，Standards无票据前缀；各轴只收到自己最新第二轮报告／探针。完整源码和执行事实保留原生产者及字节身份。意图损坏的JSON和0xff fixture不作为报告解析失败。fresh审查者重新核对各自packet，报告不足400词。

packet目录 `out/qaplet-m3/reviews/12-format-url-44c9085-f5bbd07/`。Standards SHA `7086e54940b11331c9ab4205ba251513efe9b785e0efded20dcff428a22dee9b`，Spec SHA `e807ff47424e756b0da140bb381a6ddd0e9609d50b623ca7d33e07dd848c30d6`。本聚合保持在两轴之外；原报告、探针和先前发现不改写。

## Standards

# Standards

Reviewed the complete `230022d35fa26b078ab4eb8eca443243795abf46...f5bbd07aaa97611b6c756febffbb907333466ebb` packet: 24 commits, 163 changed non-journal paths, including original ticket 12, repairs and accepted-file integration. Independently verified all 9,414 context hashes, both payload hashes, exact membership and common/Standards audience boundary. Packet SHA-256: `7086e54940b11331c9ab4205ba251513efe9b785e0efded20dcff428a22dee9b`.

No documented-standard breach identified. Reviewed the full Fowler baseline as heuristics; tooling-enforced style is excluded.

The prior admission-duplication finding is closed: `qaplet_source_reserve` and `qaplet_source_open_complete` share policy, reserve capacity before opening, and count only successful actual handles. Legacy accounting remains conditional. Shared close preserves uncertain ownership and the first cleanup diagnostic. Format-service/FS initialization and shutdown remain paired. Typed compilation/resource failure, recoverable quota rejection and actual allocation failure remain distinct; candidate roots retire without user jobs. The held-executor negative case retains data/operations through CLOSED until actual native retirement, separately from warning IO completion and owner handoff.

- **P3 — Repeated Switches (judgment call): SDK consumer registration remains scattered.** In `scripts/sdk.py:521–558,1345,1375,1393`, adding this consumer extends separate operation lists, module selection, fixture-call selection and final dispatch. The new hunks include `if args.operation == "node-format-consume":` and, independently, `elif args.operation == "node-format-consume":`, plus `"node-format-consume":package_consume`. A later consumer rename or routing change requires coordinating those sites. Consider one consumer descriptor table supplying its module, fixture arguments and output policy to both parser and dispatcher. This extends an existing pattern; it is a maintenance judgment, not a documented prohibition or demonstrated behavior failure.

The 83 path/URL difference edits preserve the substantive algorithm provenance, encoding limits/behavior, private cwd and platform-evidence qualifications. Capability/type generation and public CLI/sealed-SDK boundaries remain aligned. Controlled engine/native probes are distinguished from public compatibility acceptance. No builds, product probes, platform acceptance or new execution results were claimed.

## Spec

Spec review: changes requested. Reviewed the complete `230022d35fa26b078ab4eb8eca443243795abf46...f5bbd07aaa97611b6c756febffbb907333466ebb` range: 24 commits and 163 changed nonjournal Git files. The Spec packet was independently reverified.

1. **[P2] Translate actual Windows module-open errors to the Oracle’s JS identity.** Spec B20 (`.scratch/qaplet-m3/spec.md:418`) requires “优先对齐实际存在的 class/code/errno/syscall/path/dest”; line 423 separately requires “同平台 Oracle 的归一化值” while retaining native diagnostic values. At `src/modules.c:287–296`, `node_open_error()` turns an actual Windows access-denied source open into `Error/EACCES/errno -13`: its only Windows errno translation handles ENOENT. Fresh same-file public CLI probes deny ReadData on an existing `.mjs` and catch its dynamic import. Fixed Node v24.21.0 produces `Error/EPERM/-4048`; supplied Qaplet produces `Error/EACCES/-13`. Both preserve `syscall='open'`, the target path, and an unexecuted body. Applications matching Node permission errors therefore take the wrong branch. Capture the actual Windows error before cleanup and apply its Node/libuv translation, preserving native history independently. The current controlled-open fixture checks only `code='EACCES'`, so it misses this ordinary OS discrepancy.

No additional missing/partial requirement or unasked behavior finding. The previous six deferred ESM-format errors are repaired. Static review covered complete format selection, compiler FunctionBody/five bindings and typed provenance, rejection candidate ownership, full canonical URL identities, layered failure caching, BOM/raw-source quotas, reserved versus actual handles and failed opens, legacy isolation, paired file initialization/shutdown, stop/unknown-close/held-executor retirement barriers, dynamic capabilities/types and SDK catalog union. All 83 Path/URL prose edits preserve their earlier meaning; byte audits alone were not treated as semantic proof. Controlled URL/getter differences were assessed individually.

Supplied combined Linux/Windows CLI/C evidence was inspected; it was not independently rerun. Historical exact `53cf1f5` engine regression retains its own identity. Unrun formal platforms, endurance gates and optional Windows file symlinks retain their limits.

Fresh inputs, executable hashes, commands, original three Oracle flags, four cleared environment variables and raw logs are in `spec-probes/acl-report.json`. All eight children were actually reaped without timeout; the isolated ACL was restored and the target reread. No product source was edited.

## 分轴结论与后续

Standards：0 documented-standard breaches，1项P3 Repeated Switches判断，属于SDK消费者登记的维护建议，未观察行为失败。Spec：1项P2，Windows实际拒绝模块源读取的JS Error/code/errno与同平台固定Oracle不同。原报告SHA256分别为 `a8e7ffb22321efee9a071774bdef7ad5bbc3d53f21d4c40649cb65dca932a474`、`178bc979e909ca6db76aca79409b0a805f24fa6dfc6a13a3d53ef7798cbefc9f`。

交fresh实施者处理实际Windows错误捕获／Node归一化并保留native诊断，覆盖相邻模块源路径与真实OS正负闭环；同步用最小消费者描述表收口P3重复登记，保持catalog顺序／case IDs／fixture参数／输出策略及旧消费语义。新source独立普通供应及适用验证后，生成全票新鲜两轴材料，不把本轮旧成绩改为新source结果。12继续in_progress；已接收26与父规格／设计／ADR保持，正式平台／64K／耐久／严格证据未晋级。
