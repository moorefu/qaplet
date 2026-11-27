# 19 修整后完整独立两轴复审

Classification: aggregate。两轴均已返回后逐轴原文聚合；全文不进入任一轴common材料。

固定base／merge-base `ed8db32feda74e8f0675df5013f2186e70439294`，完整head `4f68b5aae56d4bf3dab91951646e448520ed6e34`，产品 `4ca040ad805c15220aaaa04c67b82f1990bc9807`。fresh复审覆盖完整18 commits、74 nonjournal files、八个引擎补丁及实际完整编译quickjs.c/h，不是六份helper修改delta。

packet目录 `out/qaplet-m3/reviews/19-exit-ed8-4f68/{standards,spec}`；内容／audience经root核对，build后由准备者和root分别verify PASS才派fresh上下文。Standards packet SHA `f6b8baf6ef96f167fa290f3cb8cfad071a4cfe792b83d37656dda2abdfb3f605`；Spec packet SHA `1b3936cc2ea4a49eb64753c21dd0ee678fe643bbcb5f3ca75340b2ecc211558c`；共同完整diff SHA `a873c21969fccbc81c68ba4cae1f1a4444c96b75876b4ee8d789a6094599aa86`。旧Std报告只入Std，旧Spec报告／probe只入Spec，旧Std inline-only identityprobe未造文件。

新报告原件SHA分别为 `1b876b865acebaba4c5c9faf48740193f5fce5fa5e72e797fe22cfd5daed318a`、`a3ea852e6c9f8f13dbab0e15d9f60ff8ee74c8d5a78fa01a2cdb9610c96d3d40`。以下原文保留，各轴不合并排名。

## Standards

Standards review: ed8db32feda74e8f0675df5013f2186e70439294...4f68b5aae56d4bf3dab91951646e448520ed6e34

Documented-standard breaches: none found. Fowler baseline heuristic findings: none remaining.

The prior Duplicated Code recommendation is resolved: `src/execution.c:118-123` owns callback exception admission, capture and classification; `src/js_async.c`, `src/js_io.c`, `src/node_checkpoints.c` and `src/work.c` call that helper while retaining local JS value ownership. Event/timer paths return their local delivery code and retain their separate bookkeeping; they do not duplicate the same previous-error policy.

Scope: fresh Standards-only review of the complete 18-commit, 74-file nonjournal diff, all eight ordered engine overlays, applicable frozen repository rules, surrounding runtime/test contexts and actual compiled QuickJS c/h snapshots. The checked boundaries include ADR 0005/0007/0008/0010/0011/0012 and `docs/agents/review.md`: Core first cause, application completion, root settlement, owner handoff, physical executor exit/join and native quiescence remain distinct. The held-executor consumer keeps operation/data capacity charged, observes WAIT_TIMEOUT and BUSY destroy, then releases the gate before quiescence. The ordinary C consumer uses only `qaplet.h`; controlled engine probes use their separate engine seam.

Verification: packet verification and the supplied packet.json SHA-256 passed. Only this axis's mapped immutable snapshots and its supplied prior Standards report were read. Supplied strong/weak execution evidence retains its original scope; expected weak failures do not establish native cleanup. No new product execution, compilation, timing probe or broad validation was performed. These static conclusions confer no new SDK, platform, timing, cleanup or acceptance grade.

## Spec

SPEC review: 0 findings.

Verified the SPEC packet and its expected packet.json SHA-256 before review. Reviewed the full ed8db32feda74e8f0675df5013f2186e70439294...4f68b5aae56d4bf3dab91951646e448520ed6e34 range: 18 commits, 74 complete changed nonjournal files, and the eight-patch engine input. Requirements were the unchanged ticket 19 prefix, parent specification/design/coverage, and applicable shared lifecycle, error, capability and budget contracts.

- Missing or partial requirements: no actionable ticket 19 omission identified. Dedicated irreversible termination crosses synchronous, nested, async/Promise, native callback and job boundaries. Application completion, root settlement, Core first cause and native retirement remain separate. SDK stop/FAILED/close do not execute user exit hooks. The public held-executor consumer retains charged work/data and requires WAIT_TIMEOUT and BUSY before release, then quiescence before destruction.
- Unasked scope creep: none identified. Engine patches and explicit locks, CLI code mapping, capability/types and focused consumers support strong exit. Timer completion, exact active accounting, natural finish, exception recovery and formal platform gates retain their separately assigned scope.
- Implemented-looking but incorrect requirements: none identified. The shared exception helper checks Core first, then application/error state; callers retain exception freeing and delivery responsibility. Actual compiled quickjs.c/h match the pinned input; native/class returns, unwind, jobs and interrupt returns preserve the lifetime latch without changing interrupt cadence. Exit argument conversion, listener throws/nesting and signed application codes have fixed-Oracle cases. Public retained backing observations and separately labelled weakening probes test pure-JS continuation sensitivity; actual allocator NULL is distinguished from quota refusal and OS errors.

Validation basis: static review plus inspection of supplied source-bound execution and raw records, including current Linux/Windows CLI differential and sealed public-C consumers. No additional execution or rebuild was performed. Historical unchanged-engine evidence retains its original source and causal scope; it is not a new repaired-source M0 run. Missing inner reap metadata remains missing, with frozen wait code and explicit outer reap evidence considered separately. This review does not certify formal M3/platform completion.

## 处置

Standards：0 documented breaches／0 remaining heuristics；Spec：0 findings。两轴均为静态及原source-bound执行证据查阅，无新增执行／编译／计时／平台成绩。原P3重复策略已由owner helper收拢，五处调用保持Core-first求值与本地JSValue所有权及交付账目。

当前交fresh merger正常无快进合入并独立核对MAIN raw／Git／候选／产品／冻结recipe、静态SDK与归档成员、已封存链及适用轻量主入口；合入验收完成前仍不将19标为completed。源与锁input405不手工拼接生成头。完整候选原件、旧两轴与历史M0输入因果范围均保留。临时先19后13组合的集成顺序不改变票据DAG。父M3、其他子票与正式43–48／release门禁仍未完成。
