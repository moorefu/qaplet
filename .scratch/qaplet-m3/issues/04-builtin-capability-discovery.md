# 04: 内建发现、能力查询与真实 API 形状

**What to build:** 打通内建注册、CLI/SDK 查询及类型同源校验；partial/unsupported、缺导出/方法与真实身份可观察。

**Blocked by:** [01 固定 Node Oracle 差分闭环](01-node-oracle-differential.md)、[03 显式 Node 模式与最小文件应用](03-node-mode-file-entry.md)

**Status:** ready-for-agent
**Execution state:** completed；本票真实 partial 内建与查询、预算/错误/退役及匹配源码定向验收完成；后续 API 与平台门禁保持各票范围。
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q15、Q44、Q45、Q46
**User stories:** US-039、US-131、US-132、US-134
**Contract coverage:** B02、B20、B21
**Acceptance coverage:** AC-M3-02、AC-M3-07、GX-08

## Acceptance criteria

- [x] 建立内建注册身份和能力矩阵的可验证单一来源，qaplet capabilities --json、SDK 静态/实例查询与声明类型同源生成或一致性校验。
- [x] 提供 module.builtinModules/isBuiltin 的已注册集合及 bare/node:/仅前缀名称规则，partial 身份不表示初始化必成功或所有 API 可用。
- [x] 已知未提供 Node 模块明确拒绝，不由同名 npm 包替代；未实现导出/方法保持缺失，保留 missing export SyntaxError、缺方法 TypeError 等自然形状。
- [x] 支持状态细化到模块/导出/方法/选项/profile/platform，附 Node 目标/flags、case、差异和证据；未验不标 verified，unsupported 负测不晋级支持。
- [x] 通过 CLI、包外 C 和固定 Oracle 检查身份/导出行为，分别查询供应能力与实例 stdio/backend 动态能力，不假冒 Node/V8/addon 身份。
- [x] 为后续票提供真实注册与声明扩展方式，不以万能 Proxy/假函数填齐未来 API；相应错误保留预定通道。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。 记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-18: Claimed by implement_04 on codex/qaplet-m3-04 at integration a37220b (accepted 0e0bc66 and 9326cbe ancestors). Applying implement-spec/tdd at the confirmed public CLI/package-only C/fixed raw Oracle seams Q5/Q47/Q53. Initial provider is named-only node:module; no unsupported Module constructor/default facade is invented. Static registration and actual instance attachment remain separate copied queries.

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18: Product frozen at cf117635f4593286adcb07fb2e2bc95c28d89283 after independent helper-retirement and evidence-admission fixes. Final Ubuntu sealed SDK supply, outside-source package-only C/CLI 19 cases, native Windows identical-byte 20 cases, fixed original Linux/Windows Oracle common 2 matches each, real POSIX static-route 3 cases and six generator CLI contracts pass. Default Module remains an exact expected mismatch on both Oracle hosts; synchronous Windows Node output pipes remain explicitly unsupported. Current matrix is not globally promoted to verified. Source/recipe/SDK/CLI hashes, all raw/evidence/cleanup pointers, retained failed fixture attempts and later not_run scope: [04 validation](../validation-04.md). Triage label preserved; no parent M3/platform completion claimed.

2026-11-18：最终合入 `23e3c46`。旧回归发现帮助文本预期缺少已有 capabilities 命令，独立修正 `e11c309` 后因配方改变重新供应；engine 45、loop 68、包外 C 19、Windows 同字节 20、真实静态输出三项全部通过，两端原版 Oracle 公共用例各两项匹配、默认 Module 差异仍保留。新 delta 两轴均零发现。见[帮助合同回归](../04-help-contract-validation.md)、[实施记录](../implementation.md)及 `out/qaplet-m3/04-help-revalidation-receipts.json`。本票 completed，父规格和后续正式门槛保持未完成。
