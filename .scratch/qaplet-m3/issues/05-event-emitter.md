# 05: EventEmitter 事件闭环

**What to build:** 实现声明的监听/查询/派发、once 重入及 error 语义；警告与每对象/实例硬限独立。

**Blocked by:** [04 内建发现、能力查询与真实 API 形状](04-builtin-capability-discovery.md)

**Status:** ready-for-agent
**Execution state:** completed；本票声明的 EventEmitter、有限预算/错误/退役及匹配源码定向验收、独立复审和合入完成；后续组合及正式平台门禁保留各票范围。
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q22、Q29
**User stories:** US-063、US-064、US-065、US-066、US-067
**Contract coverage:** B12、B20、B22
**Acceptance coverage:** AC-M3-04、GX-05

## Acceptance criteria

- [x] 实现 EventEmitter 的 on/addListener/once/off/removeListener/removeAllListeners/emit、prependListener/prependOnceListener、listeners/rawListeners/listenerCount/eventNames、set/getMaxListeners。
- [x] 同 fixture 差分同步注册顺序、this、重复监听、派发中增删、once 递归和 wrapper 查询，以及 newListener/removeListener 通知。
- [x] 无人监听 error 同步抛错，监听后的正常/抛错路径符合 Oracle；清理后不重复回调。
- [x] 每对象256、实例4096监听硬限首次接入即执行；Node warning 与 setMaxListeners 独立，合法0/Infinity不解除硬限，预检拒绝不 core FAILED。
- [x] 内建默认/命名身份、缺失 API 形状和类型/矩阵准确；captureRejections、EventEmitterAsyncResource、events.on异步迭代不偷加支持。
- [x] 正常关闭/stop/FAILED 后监听引用安全释放，不执行用户清理回调；实际分配拒绝仍保留核心首因。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。 记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18: Claimed by implement_05 from accepted integration 63cc7d82e2a51ab5ff95e9d11b642fbf609e3782 on codex/qaplet-m3-05. Applying implement-spec/TDD at confirmed Q5/Q47/Q53 public CLI, package-only C and fixed original Oracle seams. First slice introduces independent immutable Node resource capacities and shared listener/backing accounting; old ABI and low-heap behavior remain frozen.

2026-11-18: Shared resource prefactor frozen at e7eed9d73e0dec85f313a768ed37a3aa0079ecc5. Exact Ubuntu SDK supply and outside-source sealed-package ordinary C consumer pass; native Windows normal-user context passes identical consumer APE bytes. Restricted Windows startup failures and fixture corrections remain separately recorded. Independent limits/factory/getters preserve old layouts, finite defaults, intersecting capacities and the old low-heap MEMORY_LIMIT path; typed listener/backing ledgers are shared with06/09. See [prefactor validation](../validation-05-resources.md). This is an early shared-code handoff only: ticket05 remains in_progress; no EventEmitter, Buffer or full-platform acceptance is claimed.

2026-11-18: Full declared EventEmitter implementation frozen at 6d885a8013cf81dc5ce21fac631e968a70cf8d64. Ubuntu immutable SDK and outside-source public C/CLI21 cases pass; native Windows identical bytes22 cases pass, including the confirmed auxiliary-handle admission correction. Fixed original Node common9 matches on each host; missing async-resource/captureRejections true remain two exact unsupported mismatches on each. Engine45/loop68/TTY37 replays pass on the final SDK. Native owner-state cycle retirement, shared managed warnings with whole-payload IO transfer, ordinary quota recovery and separately controlled helper-exit/engine probes are recorded in [05 validation](../validation-05.md). Earlier016 passing checks and its supplemental Native3 red remain separate originals, never promoted. Readiness is for fresh independent acceptance; root will separately serialize06 mutable-default/mixed-ledger evidence and11 CJS constructor-value integration without public ABI growth. No push/CI/PR or full-platform claim.

2026-11-18: A fresh implementer fixes both independent review findings on an own worktree from a1dab56: queued warnings reserve shared operation-data bytes at admission and transfer that reservation into IO through physical retirement; reentrant remove-all preserves the pinned Node bounded traversal. Concrete warning submission duplication is consolidated. A related confirmed B12 once-wrapper notification identity difference is also fixed. Product sourcedbc761063f3eeca9eaca28a73b18805756e2a82c includes latest integration docs; 06 and future CJS constructor-value integration remain separate. Fresh original-Node/product red and 26-case Ubuntu development green are retained; final immutable supplier and consumer receipts are tracked in [review-fix validation](../validation-05-review-fix.md). Status remains ready-for-agent, execution pending independent re-review/merge, parent unchanged.

2026-11-18：最终交接 `0204757e3fe3157f79525eb35a71d218f329b1a1` 经新鲜两轴 delta 复审均零发现，合入 `eec8b230d44fcf89425e60afb1374a322e251d89`；实际供应产品仍为 `dbc761063f3eeca9eaca28a73b18805756e2a82c`。见[复审聚合](../review-05.md)、[最终定向验收](../validation-05-review-fix.md)、[实施记录](../implementation.md)及主工作区 `out/qaplet-m3/05-merge-dbc7610/{initial.json,final.json,preflight.json}`。188 个配方文件与供应报告及不可变源快照原字节一致，父规格/设计原字节保持；既有 513 项完整检查继续归属旧 6d 源码，最终 engine45/loop68/TTY37 成绩归属 dbc。执行状态仅签发本票完成，保留 ready-for-agent 标签并解锁07；06共享默认值、11 CJS constructor-value 组合、09 backing、正式多平台/64K/耐久/发布仍未签发。原05输出已保留并映射于 `out/qaplet-m3/05-worktree-retention.json`，旧根完整检查输出另见 `05-check-retention.json`；本次不清理工作树。
