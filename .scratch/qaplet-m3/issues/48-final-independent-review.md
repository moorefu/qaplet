# 48: 正式两轴审查与最终集成验收

**What to build:** 生成并验证独立 Standards/Spec packet，处理发现并重验受影响输入，完整保留 M3/发布门禁边界。

**Blocked by:** [47 严格证据读取与全范围判定](47-strict-evidence-reader.md)

**Status:** ready-for-agent
**Execution state:** not_started
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q1、Q5、Q52、Q53
**User stories:** US-138、US-140
**Contract coverage:** B24
**Acceptance coverage:** GX-12

## Acceptance criteria

- [ ] 固定待结案base/head与证据选择，依仓库约定分别生成Standards/Spec packet并验证摘要/成员/audience边界，派发时仅提供对应轴材料。
- [ ] 取得独立两轴审查并聚合发现，核对本票依赖与父规格Q1–Q53/US1–140/AC12/GX12及完整预算覆盖；事实调查不替代正式审查。
- [ ] 修复发现后形成新head/packet并完成适用复验；产品/引擎/recipe/声明字节变更重取受影响构建、消费者、平台/耐久证据，不改旧成绩。
- [ ] 最终公开CLI/包外纯C/固定Oracle、真实Commander/Clack、五原生/实际64K、循环/长测和严格reader均满足其门槛；必需欠项不得以审批或汇总替代。
- [ ] 首因、应用结果、native物理保留、终端恢复、强exit纯JS续行和异步关闭负向场景逐项核对，无未处理的有效发现。
- [ ] 记录可复验最终集成结论与失败/缺失历史；M3通过不自动完成M2欠项、M4/M5/M6、M8 24h或长期镜像等release-ready门禁。
- [ ] 本票创建不授权现在实现或修改父规格；未来执行最终结案时报告真实完成状态和证据，不以预算/进度替代验收。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票按父规格对应正式门槛验收；缺必需目标/原件不得标完成。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-08：恢复因磁盘空间中断的已确认48票发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。
