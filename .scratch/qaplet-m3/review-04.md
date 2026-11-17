# 04 首次独立两轴审查

2026-11-18。固定 base `a37220b`、head `d5c41ef`；两轴 packet 分别生成并验证后，fresh reviewer 独立审查。后续 `eff0ff3` 增加查询测试及生成器校验，运行时查询实现尚未改变。此记录仅聚合已收齐结果，不替代供应或实际平台执行。

## Standards

一个 P2：`src/io.c` 的能力查询从 `e->pending` 推导 `helper_active`，但结果完成会先清空 pending，线程仍可能处于通知、函数返回/TLS 或等待实际 join 阶段。`docs/agents/review.md` 要求逻辑完成与执行者物理退出、join 和原生清理分别证明，查询不能提前表示 helper 已不活跃。

## Spec

一个 P2：相同路径不满足 04/B02/B21 的真实实例状态查询合同。普通 I/O 完成或取消后，容量虽仍正确保留，新查询却可能报告 `helper_active:false`；需要独立于 pending 指针跟踪对应物理退役责任。未发现其他已确认的本票缺项；本次为静态审查，未签发新增平台成绩。

## 修复状态

独立修复 agent 已从 `eff0ff3` 的新 worktree 领取此项，主实施者保持 I/O/查询实现不变。修复须保持实际 attachment 与尚未退役操作/辅助线程的区别，必要时明确使用 retained 字段含义；增加确定性负测，保留 userdata 和容量直到真实退出/join，查询本身不执行 JS、OS 探测或收集动作。修复将合回 04 后重新固定最终产品输入与供应，当前 04 未宣称完成。

原始两轴报告与 packet 保存在主工作区 `out/qaplet-m3/reviews/04-d5c41ef/`；原始失败、供应和后续验证各按真实源码保留，不将早期成绩改称最终通过。
