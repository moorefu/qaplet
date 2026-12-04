# 21: 普通异常与拒绝事件

**What to build:** 默认 throw、monitor/uncaught/unhandled/rejectionHandled 及监听器分支可差分，普通应用失败不混同核心 FAILED。

**Blocked by:** [20 自然完成、退出钩子与应用结果](20-natural-finish-app-result.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q19、Q44
**User stories:** US-054、US-069、US-070
**Contract coverage:** B06、B20
**Acceptance coverage:** AC-M3-08、GX-04

## Acceptance criteria

- [x] Node默认unhandled-rejection throw策略及uncaughtExceptionMonitor/uncaughtException/unhandledRejection/rejectionHandled按固定Oracle实现。
- [x] 无人处理的普通异常/拒绝使应用失败，已声明监听可改变普通默认行为；CJS/ESM入口、回调、迟加处理与监听器自身抛错分别验收。
- [x] 普通应用失败与core FAILED分开；预算/OOM/不可恢复控制故障即使catch或监听也保留核心终止和首次原因。
- [x] 错误class/code及实际存在字段与同步/callback/Promise通道按来源验证；不把Promise结果偷换成同步throw。
- [x] 诊断有界安全复制，不执行用户getter/Proxy/toString；短/零缓冲、截断与所需长度按SDK合同，不能由异常文本推断首因。
- [x] 其他rejection模式、domain/capture callback保持未支持；正常退出/stop/close后的监听和拒绝记录不继续执行用户JS，类型/矩阵准确。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-19：仅提前完成固定原版Node的有界参考探索，本票仍not_started、依赖20未解锁。原件索引 `out/qaplet-m3/21-exception-events-exploration/index.json`（SHA256 `4a0e57edb2156d8a59ad546ff0925125fb40a156319637863658662b3f2443cc`），说明在共享外部笔记 `qaplet-m3-21-exception-events-exploration.md`。Linux/Windows各16组×CJS/ESM，共64次实际执行；固定三flag、清除四项规范Node环境变量、全部有界退出并reap。覆盖根/回调/Promise异常、早/迟处理、monitor及监听器自身抛错；ESM根失败的origin和拒绝事件路径与CJS区分。root独立核对318索引项、323个物理文件、14个固定Git blob及两宿主32份相同fixture和启动后轨迹，记录 `out/qaplet-m3/21-root-verification.json`。这不是Qaplet差分或验收；安全诊断、预算/真实OOM、core FAILED、stop/close和其余平台未实跑，仍须实施本票时完成。

2026-11-28，在依赖 20 已接收的基线实施并验证本票。普通 Ubuntu 供应的 `0d41fb00877d459538702d40ada6078955edbb99` 在 Ubuntu 和 Windows x86_64 通过固定 Node、公开 C、当前 capability 及适用邻票回归。原红线、受控产物、实际 OS 错误和独立故障各自保存，见[本地验收](../21-validation.md)。交独立审查与根接收。

2026-11-28：复审反例、证据绑定及 held-native 负例修复已完成本地核验。普通供应包含已接收的 14/22，Ubuntu 和 Windows 同字节消费均通过。独立复审与集成接收待后续确认。详见 [复审修复验证](../21-rejection-repair-validation.md)。

2026-11-28，具名钩子与能力证据跟进以 `26bdfd8` 冻结。Ubuntu 和 Windows x86_64 通过固定 Node 对照、包外 C 与独立故障回放，见[跟进验证](../21-review-followup-validation.md)。交集成接收。

2026-11-28，具名钩子、拒绝事件与退休屏障完成两端声明本地范围验收。组合 `cc78447` 重放包括固定 Node、包外 C 和真实 worker 持有负例。接收范围及原件身份见[合入验收](../validation-21-23-27-merge.md)。
