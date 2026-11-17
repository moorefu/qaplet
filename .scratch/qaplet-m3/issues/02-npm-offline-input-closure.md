# 02: 真实 npm 原包与离线依赖闭包

**What to build:** 核验 Commander 与 Clack 七个原包的 SRI/SHA/许可证/完整依赖，离线复验且拒绝篡改或缺包。

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent
**Execution state:** completed；原始npm输入闭包就绪，产品兼容/Oracle应用执行未在本票验收。
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q28、Q48、Q52
**User stories:** US-130
**Contract coverage:** B23
**Acceptance coverage:** AC-M3-12、GX-09

## Acceptance criteria

- [x] 固定 commander 15.0.0、@clack/prompts 1.8.1、@clack/core 1.5.1、sisteransi 1.0.5、fast-wrap-ansi 0.2.0、fast-string-width 3.0.2、fast-string-truncated-width 3.0.2，依赖边与父规格一致。
- [x] 取得七个原 tarball 并核验 registry SRI、独立 SHA、许可证、manifest 和静态/动态依赖；记录范围内明确选版，不称 npm 默认解析。
- [x] 离线重放输入核验与完整依赖闭包；缺原件、缺叶子、摘要不符或元数据矛盾均明确失败，已有局部缓存不能冒充完整锁。
- [x] 不运行安装脚本、不改上游 import、不换假包、不以 bundle 替代真实文件/node_modules 输入；发现未声明依赖须保留可见，不能删掉后通过。
- [x] 输出可被后续真实应用和 Oracle case 共同消费的固定输入身份；本票完成仅表示原包闭包就绪，不表示 Commander/Clack 已兼容。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。 记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-18：集成到`9dd9cd4`后的预检发现测试文本操作未显式声明编码；修正为UTF-8后仓库预检及七项原包合同测试通过（无skip）。输入CLI/锁/原包未变化；原访问受限失败与授权上下文通过日志分别保留在`out/qaplet-m3/02-npm-inputs/`。

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18：领取02，codex/qaplet-m3-02 从集成679061c起步；沿用用户已确认Q5/Q47/Q53公开接缝，以npm输入工具CLI核验真实七原件/离线文件输入，采用implement-spec/tdd。原件准备不晋级为Node/Commander/Clack产品兼容成绩。

2026-11-18：完成原始七包锁、公开fetch/verify/materialize CLI及真实原件正负合同；Windows和Ubuntu隔离网络namespace各7项测试无skip，完整核验/真实node_modules物化/离线重放均exit 0。原件位于主.cache/npm-m3-02-reacquired，原始日志及负测复制件位于主out/qaplet-m3/02-npm-inputs；见[完整核验与接力记录](../npm-input-validation.md)。保持ready-for-agent triage角色不变；本执行状态不晋级为应用兼容或M3完成。未新增Runtime/SDK/native资源，适用B20/B21/B22工具输入预算与错误/清理边界已核对。
