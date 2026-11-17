# M3 实施记录

2026-11-18，用户调用 `/implement-spec`，要求先固化当前规划，再从 01、02、03 按依赖推进，沿用 Q5／Q47／Q53 测试边界。

- 集成分支：`codex/qaplet-m3`。
- 规划基线：`679061c`，独立提交规格、设计、48 张任务、覆盖表、术语和 ADR；本次实施不重写父规格的已确认合同。
- 初始任务图：48 张票，无环；初始 frontier 为 01、02、03，三票交付后下一张可解锁票为 04。实际领取与验收以各票记录为准。
- 测试接缝：公开文件 CLI、包外纯 C Host、固定原版 Node 的同一原始 fixture；真实 OS/终端与受控故障/引擎 probe 分别保留证据。
- 构建与缓存：Ubuntu 供应构建和 SDK，其他宿主消费供应字节；可复用输入使用主工作区 `.cache/`，原始日志和报告使用 `out/`。
- 初始 Windows 只读执行上下文与仓库预检均通过，原件位于主工作区 `out/qaplet-m3/start/`；这不表示产品构建或 M3 功能通过。
- 独立审查使用 [context 分类](review-context.json)，在实现合入后固定 base/head，分别生成并验证 Standards/Spec packet 后派发。

当前没有签发正式 M3 完成或 release-ready；旧 M1/M2 原件和正式欠项保留各自范围。

## 01–03 已交付

2026-11-18，前三票及独立审查修复已合入 `9326cbe`，固定产品源码为 `0e0bc66`。规划基线与父规格原字节保持不变；后续 frontier 为 04。

| 任务 | 结果与原件入口 |
| --- | --- |
| 01 | 五个目标的原版 Oracle archive 摘要及固定签名验证；公开 CLI 同 fixture 正负差分、缺跑/运行失败/不匹配分开。见[验收记录](validation-01.md)；原件保存于 `out/qaplet-m3/01-node-oracle-retained/`。 |
| 02 | 七个原 npm 包、完整显式依赖图、SRI/SHA/许可证/源码审计与安全离线展开；Windows/隔离 Ubuntu 各七项合同测试通过。见[验收记录](npm-input-validation.md)。 |
| 03 | 独立 M3 创建/快照、一次文件应用、Node eval 拒绝、显式 stdio、旧 ABI、预算及资源责任。初始供应见[记录](validation-03.md)，最终应用结束清理与接受边界见[审查修复验收](initial-review-fixes.md)。 |

最终固定输入 SDK 的 engine 44 项、loop 67 项（有重叠）、包外 C/OS 六项、Windows 九项、同 fixture Oracle 两项及闭合 stdin 负测通过。完整本地检查运行 507 项、239 项因专用平台/输入未提供而跳过；不以这些 skip 声称平台通过。两轴初审分别报告一个可选重复代码判断和一个应用结束清理问题，修复后的新 head 独立复审均无新增发现。

后续仍须实现 04–48 的实际能力与正式门槛；Node API、自然结束钩子、CJS/Resolver、更多平台、实际 64K、循环长测及严格 reader 尚未由前三票签发完成。
