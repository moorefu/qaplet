# M3 01–03 初始两轴审查

2026-11-18。固定 base 为规划提交 `679061c`，head 为 `6b61676`。本记录只评估前三票增量，不能签发正式 M3 完成。两轴以独立 fresh context 审查，先生成并验证对应 packet，收齐后在此聚合。

原始报告保存在主工作区 `out/qaplet-m3/reviews/initial-6b61676/`。Standards 使用 `standards/` packet；Spec 在同一 head 的 `runtime-6b61676/spec/` 与 `validated-6b61676/spec/` 更新 packet 中取得已完成供应与消费的公共事实快照。报告不改写原始执行成绩。

## Standards

未发现文档标准违规。一个可选 P3 Fowler 判断：`src/loop.c` 的宿主停留恢复与原生等待恢复路径重复计算暂停时长、饱和更新 deadline 并清零暂停标记；可提取要求持锁的小型恢复函数。

生命周期负测正确区分 CLOSED、执行者物理退出与 native quiescence；审查未发现为得到零计量而提前释放 worker 所用数据的行为。此轴是静态审查，不签发新增执行成绩。

## Spec

一个 P1：`src/execution.c` 与 `src/modules.c` 在普通应用异常或已接受启动失败后标记 APP_FINISHED，但只关闭 process/I/O 路径；work、timer、keepalive 仍保持可运行或可接受状态。父合同 B03 要求应用最终完成后启动托管清理并拒绝普通新工作，不能等到宿主显式 close 才开始。

公开 C 复现消费固定 `6b61676` 的已验 SDK ZIP，在包外 Ubuntu 编译执行，观察到：

```text
entry_code=7 app=2 app_reason=2 lifecycle=0 termination=0 retained_timers=1 new_timer_code=0
```

原件为 `out/qaplet-m3/reviews/initial-6b61676/spec-failure-probe.{c,py,json}`。该轴未发现额外独立缺项或越界实现；后续 04–48 不纳入本次增量完成判定。

## 修复与重新验收

新的修复 agent 从固定 head 的独立 worktree 领取上述两项，先在公开 C 接缝增加失败用例，再统一收口应用结束清理，保留应用原因、核心 OPEN、原生清理诊断和物理未退出资源责任。修复已在新产品提交`0e0bc66`完成，重新供应与新 head 的两轴 packet 均已生成和核验，独立复审无新增发现；原初审发现保留，不改写为从未发生。完整验收及剩余范围见[修复记录](initial-review-fixes.md)。

上述“尚未关闭”描述保留初始审查时点。2026-11-18，fresh fix 已在 `0e0bc66` 固定产品并重新供应，公开红绿、匹配源码 engine/loop/OS/Windows/Oracle/full 检查及 fresh 静态 delta 审查均完成；03 的 first-use 资源标准现已完成。实际边界、原件和未实跑范围见[修复验收](initial-review-fixes.md)。正式 M3 完成仍不在本次范围。

初始 head 的完整本地 `make check` 已在 Ubuntu 原生临时文件系统通过（507 项、239 项因所需专用平台/输入未提供而跳过）；实际 SDK engine、loop、包外 C、Windows 与同 fixture Oracle 检查另有独立原件。既有通过不覆盖本次新发现的缺陷，也不替代修复后验证。
