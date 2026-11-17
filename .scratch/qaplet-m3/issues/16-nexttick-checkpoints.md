# 16: nextTick 与可续接 Node 检查点

**What to build:** CJS/ESM/回调中的 nextTick/Promise/queueMicrotask 顺序正确；小配额续接和 host:/qaplet:* 混用不插入假阶段。

**Blocked by:** [12 Node 文件判型与完整 ESM URL 身份](12-node-format-esm-identity.md)

**Status:** ready-for-agent
**Execution state:** not_started
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q12、Q20、Q38
**User stories:** US-043、US-044
**Contract coverage:** B07、B20、B22
**Acceptance coverage:** AC-M3-08、GX-07

## Acceptance criteria

- [ ] 独立nextTick队列在CJS顶层、ESM顶层、普通回调与Promise/queueMicrotask上下文中符合固定Oracle相对顺序。
- [ ] 每推进合计256个nextTick/jobs、32交付、256KiB I/O；用小公开quota强制跨调用续接，证明未插入假检查点、I/O或新阶段。
- [ ] nextTick/jobs/交付计入不可跨driver重置的累计账本，无限链可受限终止；精确活跃时间和总deadline由18补齐。
- [ ] host:/qaplet:*保留其输入/资源语义，外部ready进入声明I/O-ready类别并执行Node检查点；旧M2调度保持。
- [ ] 业务事件FIFO、饱和拒绝与stop独立控制路径保持；关闭/FAILED后不领取用户jobs，不让待办持有关闭Context并产生UAF。
- [ ] 声明错误/拒绝检查点与后续21组合可扩展，不能用旧四类轮转或native64KiB分块改写Node可观察交付。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。
