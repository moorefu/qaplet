# Node 模式一实例运行一次应用，等待不消耗活跃执行期限

2026-11-06，用户确认正式 M3 Q6/Q12/Q16：Node 模式一 Runtime 承载一次应用启动，多次驱动推进同一应用，暂时空闲与有限驱动返回不等于应用完成，最终完成后重新启动需要新 Runtime。该模式采用独立 nextTick 队列并按固定 Oracle 区分 CJS/ESM 及回调上下文时序，避免将旧模式的重复求值、Promise 检查点和 Node 应用退出混为同一合同；Q17/Q18确定beforeExit/exit首线，见 [ADR 0011](0011-node-exit-and-managed-resources.md)，Q42进一步确定应用结果与Runtime生命周期、核心首因和原生清理分别报告。

Node 模式独立采用累计活跃执行期限，纯原生等待和交还宿主的停留不消耗该期限，owner 上的 JS 与同步 native 调用计入，配额暂停不重置累计执行量。该选择允许顶层等待交互输入，同时保留有限执行与调度量预算；它是 [ADR 0007](0007-m1-cooperative-resource-failure.md) 中含等待绝对期限的显式模式分界，旧 M1/M2 入口继续遵循原计时，不承诺同步 native 的硬抢占，也不改变核心终止首因或停止后不运行用户 JS 的原则。后续Q20/Q29/Q38/Q51已确认30秒活跃期限与100000累计调度默认、入口未结算共享/之后按回调及完整检查点记账、配额不改阶段和敏感探针，应用总deadline默认不设但可显式配置有限值；新增有限子额见设计表，具体原型与实现由规格承接。

来源：[M3 设计 Q6/Q12/Q16](../../.scratch/qaplet-m3/design.md)；[ADR 0008](0008-node-mode-and-host-process-boundary.md)确定模式及宿主作用域，[ADR 0005](0005-m1-runtime-lifetime-boundary.md)的旧模式重复求值与资源生命周期保持原范围。
