# 04 首次独立两轴审查

2026-11-18。固定 base `a37220b`、head `d5c41ef`；两轴 packet 分别生成并验证后，fresh reviewer 独立审查。后续 `eff0ff3` 增加查询测试及生成器校验，运行时查询实现尚未改变。此记录仅聚合已收齐结果，不替代供应或实际平台执行。

## Standards

一个 P2：`src/io.c` 的能力查询从 `e->pending` 推导 `helper_active`，但结果完成会先清空 pending，线程仍可能处于通知、函数返回/TLS 或等待实际 join 阶段。`docs/agents/review.md` 要求逻辑完成与执行者物理退出、join 和原生清理分别证明，查询不能提前表示 helper 已不活跃。

## Spec

一个 P2：相同路径不满足 04/B02/B21 的真实实例状态查询合同。普通 I/O 完成或取消后，容量虽仍正确保留，新查询却可能报告 `helper_active:false`；需要独立于 pending 指针跟踪对应物理退役责任。未发现其他已确认的本票缺项；本次为静态审查，未签发新增平台成绩。

## 修复状态

独立修复 agent 已从 `eff0ff3` 的新 worktree 领取此项，主实施者保持 I/O/查询实现不变。修复须保持实际 attachment 与尚未退役操作/辅助线程的区别，必要时明确使用 retained 字段含义；增加确定性负测，保留 userdata 和容量直到真实退出/join，查询本身不执行 JS、OS 探测或收集动作。修复将合回 04 后重新固定最终产品输入与供应，当前 04 未宣称完成。

原始两轴报告与 packet 保存在主工作区 `out/qaplet-m3/reviews/04-d5c41ef/`；原始失败、供应和后续验证各按真实源码保留，不将早期成绩改称最终通过。

## 固定最终产品的复审

物理退役查询修复合入 `d4d5fe0`：查询分别报告当前 attachment/backend 与尚未真实退出/join 的 helper、retained backend；公开取消场景及单独标记的 TLS 退出受控场景均保留到实际屏障。该头 Spec 复审无发现，Standards 发现一个 P2：生成器只排除受控 allocator，尚可能接纳其他受控 helper/system probe 的报告。

第二个独立修复扩大 report/case 层的受控证据排除，并禁止 absent shape 因拒绝测试通过而晋级 verified；普通同报告 case 和显式 false 标志仍按实际范围处理。最终产品固定为 `cf117635f4593286adcb07fb2e2bc95c28d89283`。新的两轴 packet 均先验证再派发；Spec 为零 actionable findings，Standards 为零 documented breaches，另有一个可选重复代码建议（两个包外消费者的文件路由 runner）。此建议不阻塞本票，后续修改仍须保留真实 route 与 timeout 元数据。

最终报告分别保存在 `out/qaplet-m3/reviews/04-cf11763/standards-report.md` 与 `spec-report.md`；中间头报告保存在 `04-d4d5fe0/`。静态复审不签发实际执行成绩，产品供应与各宿主消费另见本票验收记录。根集成者补跑的旧 engine/loop 合同在同一产品字节上各只有 `qaplet.help` 精确文本失败，正在独立修复消费者帮助合同并保留原始失败，完成前不将这两次回归写为通过。

帮助合同随后在 `e11c309` 补齐已有 `capabilities --json` 行；因消费者工具亦是配方输入，旧供应复用被严格拒绝并保留，Ubuntu 重新供应。新头的单独 Standards/Spec packet 验证后独立复审均零发现，报告位于 `out/qaplet-m3/reviews/04-help-e11c309/`。新配方 engine 45 项、loop 68 项及包外 C/Windows/Oracle/真实静态路由复验通过，原始失败保持原状态；摘要见 `04-help-revalidation-receipts.json`。04 最终合入 `23e3c46`，不表示父 M3 或正式平台门槛完成。
