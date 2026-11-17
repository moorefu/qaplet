# 15: JSON 模块与缓存桥接

**What to build:** CJS/ESM JSON、类型属性/default、解码及无后缀缓存桥接可用；后缀身份和单 JSON 限额正确。

**Blocked by:** [12 Node 文件判型与完整 ESM URL 身份](12-node-format-esm-identity.md)

**Status:** ready-for-agent
**Execution state:** not_started
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q10、Q33、Q34
**User stories:** US-028
**Contract coverage:** B08、B09、B22
**Acceptance coverage:** AC-M3-02、GX-05

## Acceptance criteria

- [ ] CJS require JSON与ESM带with type=json均可用，ESM仅default；缺失/错误属性、非法JSON和文件解码逐case对照Oracle。
- [ ] 无query/hash的同文件URL按Oracle桥接CJS缓存，分别覆盖两端先加载、修改/删除cache及对象身份；带后缀URL独立并占相应模块额。
- [ ] 单JSON1MiB、单源码/缓存/模块及所属JS/native总额同时约束；预检超限、实际分配失败与解码失败不混同。
- [ ] 普通失败与ESMjob固定失败按层分类，不把JSON失败一概永久负缓存，不因CJS删除回滚副作用/ESM图。
- [ ] 旧M1源码入口/URL限制不改变；导出、类型、错误通道及精确已知差异可由CLI/包外C和Oracle复验。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。
