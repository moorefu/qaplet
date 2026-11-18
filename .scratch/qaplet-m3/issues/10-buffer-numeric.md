# 10: Buffer 数值读写

**What to build:** 补齐整数、可变长、BigInt/BigUInt64 与浮点读写，大小端/越界/错误通道按 Oracle 验收。

**Blocked by:** [09 Buffer 构造、文本与共享 backing](09-buffer-text-backing.md)

**Status:** ready-for-agent
**Execution state:** implemented_pending_review；selected numeric interface、matching-source two-host public/C/resource checks complete；declared NaN representation profile remains partial and awaits independent Spec judgment。
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q21
**User stories:** US-059
**Contract coverage:** B11、B20
**Acceptance coverage:** AC-M3-03、GX-04

## Acceptance criteria

- [ ] 补齐声明的 Int/UInt8/16/32、1–6字节LE/BE、BigInt/BigUInt64 64位、Float/Double LE/BE全部读写。
- [ ] 固定Oracle差分各数值类型的正常结果、大小端、符号、offset/length、边界/越界及非法数值输入，不以宿主整数溢出替代JS合同。
- [ ] 共享视图上的读写保持9的backing与别名责任，不为数值接口重复分配或绕过单Buffer/实例额度。
- [ ] 错误class/code及同步通道按真实来源验证，预检拒绝后仍可用，实际分配失败仍保留核心终止。
- [ ] 相应类型/导出/矩阵及case完整，未声明扩展数值API不由Buffer存在自动支持。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。 记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18：09经完整独立审查修复后已合入8b713578；本票由新鲜上下文实施者从该已接收基线领取。沿用Q5／Q47／Q53，数值接口保持实际backing/别名责任、错误通道和单一能力源；原版Node参考探索仅为输入，不当作产品通过。

2026-11-18：独立实现及最终供应7975a1e完成62项数值方法/别名、5069条原版字面量观察及匹配源码双宿主29文件/九原件/公开capabilities/冻结七合同/相同封存包外C。实际共享backing满额、拒绝恢复、heap首因、numeric coercion stop及物理退役通过。NaN sign/payload roundtrip差异以独立八case profile及partial矩阵声明保留，不称Oracle parity；见[实施验证](../validation-10.md)。Status保留ready-for-agent，awaiting root fresh Standards/Spec packets and independent acceptance；父M3与未运行平台/64K/耐久/发布门禁不晋级。
