# 47: 严格证据读取与全范围判定

**What to build:** 独立绑定全部输入/原件，错源/坏摘要/缺失/矛盾/必需 skip/fail/not_run/timeout 均不能签发通过。

**Blocked by:** [43 五原生合同与生命周期验收](43-native-platform-matrix.md)、[44 新输入的 M0/M1/M2 回归连续性](44-new-input-regression-continuity.md)、[45 实际 ARM64 64K 验收](45-arm64-64k-validation.md)、[46 Linux/Windows 混合长测](46-linux-windows-soak.md)

**Status:** ready-for-agent
**Execution state:** in_progress
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q47、Q49、Q52
**User stories:** US-135、US-136、US-138、US-140
**Contract coverage:** B21、B24
**Acceptance coverage:** GX-09、GX-10、GX-11、GX-12

## Acceptance criteria

- [ ] 对43–46及功能/真实应用/供应记录建立严格只读判定入口，独立绑定产品source/recipe、消费者、Oracle/npm/SDK/APE/loader/provider ZIP和raw日志。
- [ ] 错source/配方/摘要、缺原件/日志、重复矛盾、缺必需case及必需skip/fail/not_run/timeout均失败关闭，用负向原件证明reader不会假通过。
- [ ] 逐API/选项/profile/platform/case核验支持、已知差异、实际结果和能力/类型/查询一致；不整模块屏蔽，不以unsupported负测晋级verified。
- [ ] 分别汇总Useful CLI本地、正式M3、M2既有欠项和release-ready，缺必需平台/原件保持正式未完成，旧报告不改当前身份。
- [ ] 生命周期零计量/释放断言对应实际managed closed、owner handoff、physical completion/join、native quiescence屏障，保留执行者未退出的负向场景。
- [ ] 实际64K/原生/长测/旧回归/故障probe输入均分开报告；最终产品/声明字节若变化，刷新受影响供应与验收，不回写旧证据。
- [ ] 输出可供48固定审查的完整判定及原件选择，严格读取本身的通过不等于正式两轴审查已完成。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票按父规格对应正式门槛验收；缺必需目标/原件不得标完成。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-08：恢复因磁盘空间中断的已确认48票发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-12-02，严格入口接入同供应的五原生原件，以及显式选择的 Linux／Windows 本地 Full
与实际 ARM64 64 KiB 两组耐久记录。补充项在供应验证后独立回读，按各自范围报告。
第 52 轮的 [五原生](../validation-43-round52-verified.md)、[连续性和实际 64 KiB](../validation-44-45-round52-verified.md)
及 [本地 Full](../validation-46-round52-verified.md) 保留原产品身份。五原生合同仍有缺项或失败，
第 44 票全部连续性输入及正式全范围判定仍待严格接入。第 47 票保持 `in_progress`。

2026-12-02，第 53 轮记录同源原生、M0 Core 与旧 SDK／C9 连续性、实际 64 KiB 和双宿主长测的独立回读。正式全范围判定仍为 `incomplete`，本票保持 `in_progress`。[第 53 轮原件和回读](../validation-43-46-round53-verified.md)
