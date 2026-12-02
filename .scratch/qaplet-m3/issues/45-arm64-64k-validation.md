# 45: 实际 ARM64 64K 验收

**What to build:** 真实64K 内核下跑新合同、1000 生命周期和100混合；记录真实页信息，不用 qemu-user 替代。

**Blocked by:** [42 可搬迁 CLI/SDK 与包外 C 应用](42-relocatable-sdk-c-host.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q49、Q50
**User stories:** US-139
**Contract coverage:** B24
**Acceptance coverage:** AC-M3-01、AC-M3-02、AC-M3-03、AC-M3-04、AC-M3-05、AC-M3-06、AC-M3-07、AC-M3-08、AC-M3-09、AC-M3-10、AC-M3-11、AC-M3-12、GX-10

## Acceptance criteria

- [x] 在实际ARM64 64K kernel运行当前供应产品/SDK/包外C及新Node合同；记录guest/native身份、实际页大小、loader/provider输入和完整命令。
- [x] 原生优先，缺口允许固定完整系统QEMU补充；qemu-user或仅静态ELF检查不算64K覆盖。
- [x] 至少1000次Node应用生命周期及100次混合资源，固定warmup基线、真实次数与最终native退休，无累积泄漏。
- [x] 覆盖适用模块/预算/强exit/active账本/晚完成/资源复用等新合同；真实backend不适用与必需未跑清晰区分，不用旧64K成绩外推。
- [x] Oracle运行平台/页信息单列，同fixture差分和产品64K证明各自真实；不能把4K Oracle信息替换成64K实跑身份。
- [x] 缺原件、坏摘要、外层timeout/强杀或未完成清理都不能通过；失败修复形成新输入后重跑受影响合同和循环。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票按父规格对应正式门槛验收；缺必需目标/原件不得标完成。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-08：恢复因磁盘空间中断的已确认48票发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29：固定 42 的 `e559ef4` 产品供应。Linux aarch64/65536 完整系统客体通过单进程 1000 生命周期及 100 混合资源，warmup 独立并保持 native/OS 基线。公开 Node、包外纯 C、实系统 PTY/权限/信号、原版 Commander/Clack 及独立同页 ARM64 Node Oracle 均留实际身份与原件。失败与严格拒绝见[验证记录](../validation-45-arm64-64k.md)，43 的独立正式原生行和父规格门禁另行跟进。

2026-11-29：上列勾选指向 `e559ef4`。后续 warning 修订进入独立产品供应，需按新 source/recipe 重新构建包外消费者并实跑受影响门禁和循环。

2026-11-29，`48b9423` 的实际 ARM64 64 KiB 门槛已验收。当前独立包外 Host 实际完成 1,000 次生命周期和 100 次混合资源，公开 Node／Oracle、SDK、终端后端及原版应用均有对应当前原件。执行状态为 `completed`。第 43 票另有独立的原生 ARM64 行。[当前供件和原件](../validation-48b9423-platform.md)

2026-12-02，第 52 轮固定源码 `e0791fc` 的实际 ARM64 64 KiB 来宾完成 1,000 次生命周期、100 次混合资源及当前合同，原件已严格回读。[第 52 轮实际 64 KiB 补充验收](../validation-44-45-round52-verified.md)
