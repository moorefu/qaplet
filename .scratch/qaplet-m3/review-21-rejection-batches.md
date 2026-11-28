# 第 21 票普通异常与拒绝事件复审

固定比较 `a554360913b784d06e1c70dcae92535f1d30a945…9509f460ee79dd85278dc13071a0a8ccbf28985d`。两轴 packet 位于 `out/qaplet-m3/reviews/21-continued-9509f46/`。公开反例使用固定 Windows x86_64 Node v24.21.0 与 Ubuntu 供应源码 `0d41fb00877d459538702d40ada6078955edbb99` 的 APE。两边执行同一 fixture 字节并记录进程和输出。

## Standards

- `scripts/node_exception_acceptance.py` 核验探索索引摘要，还需用索引条目核验对应宿主的报告及 fixture 索引。现有入口的固定 Node 实跑约束行为，子原件的身份绑定仍需补齐。
- 补充拒绝事件尚待交付且有实际原生执行者仍存活的负例，分别核验 Runtime 关闭与原生退役。现有包外 C 已覆盖待拒绝记录的 stop/close 交付抑制及关闭后引擎归零。
- 独立核对 QuickJS overlay、候选与晋级输入锁，已成对匹配。审查确认 owner 在取出拒绝前先准入分派，初次报告后只保留 Promise 自身的标记。

## Spec

- 删除 Error 自有 `stack` 后拒绝同一值。Node 在 monitor 和 uncaught 监听器交付 `UnhandledPromiseRejection` 及 `ERR_UNHANDLED_REJECTION`，Qaplet 交付原始 TypeError。产品检查点位于 `src/execution.c` 的 rejection Error 分类。原件在 `out/qaplet-m3/21-spec-continued-observations/`。
- 同一初始批次拒绝 A、B。A 的 `unhandledRejection` 监听器为 B 补加处理器。Node 仍按原 Promise 身份交付 A、B，随后运行 B 的 catch。Qaplet 在补加处理器时从初始队列移除 B。原件在 `out/qaplet-m3/21-initial-batch-continued-observation/`。
- A 的 `unhandledRejection` 监听器抛错，随后由 uncaught 监听器处理。Node 结束这一批，Qaplet 继续交付 B。原件在 `out/qaplet-m3/21-unhandled-listener-throw-batch/`。

晚处理队列的重入用例和监听器安排的 nextTick、Promise job 顺序另有匹配结果，保存在 `out/qaplet-m3/21-spec-continued-observations/` 和 `out/qaplet-m3/21-checkpoint-composed-observation/`。修复继续对照两类队列的各自行为。

当前集成已接收第 14、22 票。对当前第 14 票引擎快照核对 109 个文件后，独立重放上述第 21 票 overlay 可应用，只改动 `quickjs.c` 和 `quickjs.h`。该原件只证明可应用性，记录于 `out/qaplet-m3/14-21-overlay-preflight/receipt.json`。组合供应与修复后的执行待验证。
