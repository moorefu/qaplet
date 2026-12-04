# 06: EventTarget 与 Abort 组合取消

**What to build:** Event/Target、AbortController/Signal、timeout/any 可用；已取消/竞争与监听清理有公开验收。

**Blocked by:** [04 内建发现、能力查询与真实 API 形状](04-builtin-capability-discovery.md)

**Status:** ready-for-agent
**Execution state:** completed；本票 EventTarget/Abort、观察保留/有限预算/错误/退役责任、匹配源码定向验收、最终独立复审及根合入完成；正式平台/耐久门禁保持后续票范围。
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q25、Q29、Q36
**User stories:** US-068、US-100
**Contract coverage:** B12、B15、B19、B22
**Acceptance coverage:** AC-M3-04、AC-M3-07、AC-M3-08、GX-05

## Acceptance criteria

- [x] 提供声明的 Event/EventTarget、AbortController/Signal 基础及 timeout/any，以实际异步取消场景验证监听、reason、已经取消和重复取消。
- [x] EventTarget 使用自身合同而非 EventEmitter 代替；取消/完成竞争至多一次结果，监听与组合信号保留/清理按 Oracle 验证。
- [x] timeout/any 可在当前通用原生调度上使用，无需假造尚未提供的 Node timer API；回调只由 owner 执行。
- [x] 每 EventTarget256及实例4096监听硬限与原生 timer/句柄总额共同生效；0默认、超限拒绝、真实分配故障分别验收。
- [x] stop/close/FAILED 后不运行新用户监听，原生尚未退役继续计费；Abort 不声明副作用回滚或 syscall 已退出。
- [x] 全局/内建身份、支持选项与类型一致，实际差分与原生故障身份分开留证。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。 记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18：领取06，独立分支 `codex/qaplet-m3-06`／worktree `.cache/worktrees/qaplet-m3-06` 从已接收集成 `63cc7d82e2a51ab5ff95e9d11b642fbf609e3782` 建立并核验祖先。沿用已确认Q5／Q47／Q53接缝；首个 EventTarget 原始fixture以固定Node原件及锁定flags运行成功，同字节输入在04供应APE上失败（code7：EventTarget缺失），原件、摘要与真实退出码见主工作区 `out/qaplet-m3/06-red-fixed-profile/`。原版Node额外 `--expose-gc` 的弱引用观察仅为受控引擎probe，不作为普通差分／平台验收。产品实现与预算／生命周期验收进行中，本条不表示完成。

2026-11-18：06 实现及本地验收完成。最终产品/纯C fixture source `6e362cf842ac289560c74e2471288cc3d7cd5a4b`，Ubuntu frozen SDK 及 sealed 包外纯C通过，Windows 消费同字节 CLI/两份 C APE：普通 CLI 固定原版 Node 原始fixture差分两宿主各10/10，公开 C 两宿主各9个普通case及单列受控 GC case通过。真实 generic timer 保持/owner 回调、回调内 timer 物理计费、EE+ET 共享总额、signal-option 私有算法预算、可捕获 intrinsic 错误、stop/close/真实 OOM 首因及 quiesce/destroy 均有 raw receipt。相关 engine45／loop68通过，六项 capability negative/drift与 preflight通过。保留早期 harness/retention reds，受控引擎probe不晋级普通差分或未跑平台。详见 [06 验证与交接](../validation-06.md)；triage label 保持 ready-for-agent，最终 aggregate review/integration 由父实施者完成。

2026-11-18: A fresh independent implementer fixes both first-review ownership regressions from clean original handoff31f5 in a separate worktree, preserves accepted05/11 union, and consumes only07 concrete eager constructor/value prefactor. Final frozen product da16dfc has fresh Ubuntu SDK, sealed C and identical-byte Windows runs, locked ordinary raw Node differential, separately labelled old/new controlled GC corpus and matching-source engine45/loop68 checks. The advisory numeric dispatcher is given concrete operation names/contracts. See [review-fix validation](../validation-06-review-fix.md); old validation/source identities remain unchanged. Status ready-for-agent, execution pending independent re-review and root acceptance; parent unchanged.

2026-11-18：最终共享观察责任复审两轴均零新发现，候选 `aa2e8eaa9c437d7ca2cbd14249dae2cf4baa1e9a` 以 `42fbd888e201b2510ec2b7795673e075833b4df5` 无快进合入。固定普通供应 `f540927b176bb817d7a3f8bcbda8a8398c98d721` 的244项配方与主工作区raw/Git/index逐字相同，Ubuntu匹配配方预检通过；原件和普通/受控GC分界见[合入验收](../validation-06-merge.md)。本票范围completed，triage仍ready-for-agent；仅含07具体eager constructor-value前置接缝，不签发07全票或09输入，父规格/设计原字节保留。
