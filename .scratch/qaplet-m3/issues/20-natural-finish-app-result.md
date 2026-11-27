# 20: 自然完成、退出钩子与应用结果

**What to build:** beforeExit 可复活、exit 同步一次、TLA 未结算原因及有符号 exitCode 与核心/native 状态分离。

**Blocked by:** [17 Node timers 与阶段偏序](17-node-timers-phases.md)、[19 process.exit 强终止传播](19-strong-process-exit.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q6、Q17、Q18、Q42
**User stories:** US-051、US-052、US-055、US-056
**Contract coverage:** B03、B05、B06
**Acceptance coverage:** AC-M3-08、GX-03

## Acceptance criteria

- [x] 真正无保活工作才发beforeExit，监听器新建工作可复活并再次自然空闲；有限pump/run_once返回和暂时无ready不触发。
- [x] 最终exit仅同步一次不能以异步工作复活；Promise本身不保活，未结算入口/TLA不能伪装根入口成功。
- [x] 应用状态/原因/有符号exitCode与执行phase、核心生命周期/首因、native阶段分别查询；exit(7)不是core FAILED，也不自动CLOSED。
- [x] exitCode转换/Int32读回、钩子修改、TLA有效13及实际OS退出映射按固定Oracle/同平台probe；最终码改0仍保留未结算原因。
- [x] 最终完成拒收新顶层入口与普通业务投递，重新启动创建新Runtime；启动托管清理且仍显式close/quiesce/destroy。
- [x] 保活释放以owner结果/Promise交接及完整检查点为屏障，worker仅发布完成不能提前自然退出；后续输出排空由30组合验证。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-27：产品候选 `e79d3fa847e8915b7c22a617af4596f8e343574b` 合成已接收的 13／17／19。固定 Ubuntu 供应的 CLI 与包外 C 在 Linux x86_64、Windows x86_64 完成本票纵向对照与适用定向回归。应用结果、微任务 scope 差异、真实资源回收、封装和 raw 报告详见[20 验收记录](../20-validation.md)。Execution 保持 in_progress，交独立审查与根接收。

2026-11-27：按独立 Spec／Standards 发现完成组合未结算与 exit hook 异常、声明一致性及 runner 修整。固定产品 `1b4c0af0ba4a142a4b2df040c1b0c5b617dc44e1` 的两宿主 CLI 和封装外 C 定向复验、真实旧封装红线及完整身份见[审查修整记录](../20-review-fix-validation.md)。Execution 保持 in_progress，交独立复审与根接收。

2026-11-27：复审后的应用退出码与 driver stop 来源修整，合成已接收的 15。最终固定 `9a8afe3879c7a1bfc738b803e1c9ed0e76c7f37d` 的 paired CLI、`0a9da6c` 的同字节封装外 C 和受控边界、旧 red 及归档成员桥接证据见[来源与退出码复验](../20-provenance-validation.md)。Execution 保持 in_progress，交独立复审与根接收。

2026-11-27：最终 `38cbadd7acb32c042a8d748327e1e18a3e83cb69` 通过两宿主普通 12 项与编译矩阵复验。自定义未结算退出码的 stderr 差异单独保留为 mismatch，运行身份、回归控制与归档比对见[对照与证据范围](../20-differential-validation.md)。Execution 保持 in_progress，交独立复审与根接收。

2026-11-27：最终 Standards／Spec 均零发现，以 `ffbe06d54f8269ee91b8ddc8d61dd17352867b50` 无快进合入。声明的 Linux／Windows x86_64 本地范围已接收，解锁 21。已知 stderr 差异、受控 stop、公开 C 和原生退役各自保留原始运行范围。外部 producer 与最终 idle claim 的非受控特定交错仍待实测；正式门禁见[合入验收](../validation-20-merge.md)。
