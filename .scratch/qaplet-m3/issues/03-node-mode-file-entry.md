# 03: 显式 Node 模式与最小文件应用

**What to build:** CLI/包外 C 可创建并运行最小 ESM 文件；固定模式、单次启动、显式 stdio 配置、Node eval 拒绝及旧 ABI 回归。

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent
**Execution state:** completed；初始公开实现、APP_FINISHED 托管清理修复及匹配源码本地验证已完成；后续 Node 面与正式平台门禁保持各票范围。
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q1、Q3、Q6、Q26、Q42、Q43
**User stories:** US-001、US-002、US-003、US-004、US-005、US-006、US-007、US-008、US-009、US-010、US-011、US-012、US-013、US-014
**Contract coverage:** B01、B02、B03、B04、B17、B22
**Acceptance coverage:** AC-M3-01、GX-01

## Acceptance criteria

- [x] 独立 M3 创建/配置/快照支持创建后固定的 Node 模式，CLI run --compat=node 与包外纯 C Host 可运行并关闭最小 ESM 文件；必要模式隔离先保持旧入口检查为绿。
- [x] 单 Runtime 只接受一次应用文件启动，多次驱动推进同一应用；快照区分执行/应用/核心/native，有限返回不隐式新建应用；自然钩子和最终完成细节由20扩展。
- [x] Node eval 在启动前后均拒绝：CLI 模式/参数错误2；SDK 保留正常 ABI/线程/重入/生命周期检查。旧 run/eval 和旧创建行为不变。
- [x] 新结构独立 size/ABI/未知位/尾部校验，旧结构/嵌套布局/数值不改；配置数组/字符串复制，诊断缓冲所有权和短缓冲行为可验。
- [x] 每条 stdio 必须明确 attach/ignore，验证原生映射安全及初始化失败清理，不暗接管宿主；Node Stream/TTY 对象面由30/32交付，不暴露占位方法。
- [x] owner/WRONG_THREAD、全驱动调用范围 BUSY、回调重入拒绝、创建失败回收及基本 close/quiesce/destroy 责任通过包外 C 验证；宿主仍可创建/使用其他 Runtime。
- [x] 创建查询呈现 B22 规定的有效默认限额，非法/溢出配置拒绝；新增能力在实际实现前维持准确缺失/partial 状态。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。 记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18: Claimed by implement_03 in codex/qaplet-m3-03, based on integration planning 679061c. Applying implement-spec and tdd; confirmed public CLI/package-only C/Oracle seams Q5/Q47/Q53. First vertical slice is explicit factory, minimal ESM, one start, eval refusal, separate state and safe close.

2026-11-18: Product frozen at 6b616764c25a4660e93813f903b3d24b32386d02; Ubuntu immutable SDK supply, engine44/loop67 selected cases, outside-checkout C+OS/fault6 cases, Windows supplied-byte9 cases, and fixed Oracle2 fixtures passed. Full source/recipe/SDK/APE/commands/raw/cleanup pointers and deferred scope: [03 validation](../validation-03.md). The last first-use criterion remains unchecked: independent Spec APP_FINISHED cleanup finding requires a fresh implementation fix before closure. Default triage label preserved; no ticket completion claimed.

2026-11-18: Fresh review fix c6a7527 is frozen with integration at 0e0bc66d879b1bb71b7040c90576f81f823ba992. Both ordinary-exception and accepted-startup-failure public C cases are red on the old SDK and green on the new sealed package. Managed work/timer/keepalive/I/O/process cleanup now begins on APP_FINISHED, rejects new operations and preserves application/core/cleanup separation and physically held workers. Matching Ubuntu SDK supply, engine44, loop67, publicC/OS6, Windows9, fixed Oracle2 and real closed-stdin checks pass; full native-fs check passes507 with239 normal dedicated skips. Both fresh static delta reviews report no actionable findings. [Fix evidence and durable raw pointers](../initial-review-fixes.md). All criteria in this ticket's implemented slice are complete; no parent M3/platform completion is claimed.
