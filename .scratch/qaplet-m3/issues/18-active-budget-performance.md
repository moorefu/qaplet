# 18: 活跃账本、总期限与 performance

**What to build:** 30 秒/100000 活跃账本、跨驱动计量和可选总 deadline 可查询；实际长等待、宿主停留、GC/native 与无限链验收。

**Blocked by:** [16 nextTick 与可续接 Node 检查点](16-nexttick-checkpoints.md)

**Status:** ready-for-agent
**Execution state:** in_progress
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q16、Q20、Q25、Q51
**User stories:** US-046、US-047、US-048、US-049、US-050、US-101
**Contract coverage:** B07、B15、B22
**Acceptance coverage:** AC-M3-07、AC-M3-08、GX-07

## Acceptance criteria

- [ ] Node默认活跃30秒/nextTick+jobs+交付100000；根入口未结算共用账本，之后每回调及完整检查点独立，跨driver/quota不重置。
- [ ] 实际根入口等待超过30秒和返回宿主长停留均不耗活跃时间；owner JS、GC、同步native计入，不冒称精确CPU或native硬抢占。
- [ ] 配置有限应用总deadline时等待/宿主停留计入应用经过时间，默认不设置；执行耗尽永久FAILED，有限驱动等待耗尽是普通返回。
- [ ] performance.now从实例创建连续计时且包含等待，全局与perf_hooks.performance同对象；起点差异记录，不冒充Node进程时钟原点。
- [ ] 跨检查点/同步native/GC/无限nextTick与Promise链、时钟或控制故障有实际敏感probe与公开case，不能仅依赖模拟时钟。
- [ ] 旧M1/M2含等待绝对30秒合同回归通过；底层引擎/recipe变更和probe身份单列，不能用旧source成绩替代。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-19：前置16已正式接收；由fresh implement_18_active_budget从当前已接收集成基线c1030f3领取，独立工作树推进。沿用Q5／Q47／Q53，真实30秒以上等待与Host停留、owner JS／GC／同步native、总deadline、performance同对象、旧M1/M2绝对期限分别留证；首次资源／错误／能力／物理退役不延后。当前先做源码及既有公开供包red／固定Oracle观察；新编译供包由root协调容量及CPU时序，不采纳尚未接收13／19功能。Status与DAG保持，父M3与正式门禁未完成。
