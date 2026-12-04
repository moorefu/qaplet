# 37: execFile 超时、取消与输出上限

**What to build:** 每路 maxBuffer、Abort/timeout/完成竞争保留部分输出并只结算一次，未物理退出仍占额。

**Blocked by:** [36 Node spawn 与托管直接子进程](36-spawn-managed-child.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q25、Q40
**User stories:** US-119
**Contract coverage:** B15、B16、B20、B22
**Acceptance coverage:** AC-M3-09、GX-03、GX-05

## Acceptance criteria

- [x] 提供声明execFile，继承spawn的shell=false、当前实例视图/提交快照、托管归属与stdio规则，不隐式交给shell或系统Node。
- [x] stdout/stderr默认各1MiB maxBuffer，边界/溢出按Oracle保留已取得部分输出；回调/事件/close顺序可观察。
- [x] Abort、timeout、实际退出和输出完成的两种明确先后及竞争只结算一次，信号/默认选项按已声明平台子集验证。
- [x] timeout或取消成功不表示硬抢占/子进程已物理退出；未reap/未退出I/O持续占child/handle/work/字节额度。
- [x] 部分输出、编码、Unicode、断管与创建错误保留对应错误通道/字段，普通OS失败不core FAILED；不可恢复核心故障首因不被覆盖。
- [x] 应用结束/unref/stop/FAILED/close仍最终托管取消/reap，无重复用户回调或提前释放输出；未选信号/选项明确unsupported。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29，第 36 票完成本地验收，从集成基线 `6a30d22` 在 `codex/qaplet-m3-37` 独立工作树领取。

2026-11-29，第 36 票完成声明本地验收，本票可从集成分支领取。见[第 31、36 票合入验收](../validation-31-36-merge.md)。

2026-11-29，已在 `codex/qaplet-m3-37` 实现托管 `execFile`。Linux 和 Windows x86_64 的固定 CLI 对照、包外 C 额度与退役验证，以及后续 Buffer 重载修正见[第 37 票验证](../validation-37-execfile.md)。等待独立审查与合入。

2026-11-29，Linux／Windows x86_64 声明本地范围已接收。独立 Standards／Spec 发现的监听顺序、显式 `encoding: undefined` 和持有子进程时的 timeout→Abort 差异已修复。同一 Ubuntu SDK 完成双宿主 CLI 和包外 C 验证，第 38 票已解锁。见[第 37 票合入验收](../validation-37-merge.md)。
