# 第 43 票 Abort／EventTarget 包外 C 验证

Ubuntu x64 从本次密封 SDK ZIP 铺开公开头、两个 CPU 的 SDK 静态库、C 源码和八份 JS 夹具，在源树外链接并审计一份消费 APE。五个原生作业的 `abort-c` 路线使用相同供件。Windows 直接执行 PE，其他平台使用各自固定加载器。矩阵选择的 `abort_c` 项绑定同一供件、宿主、夹具、命令、退出码及三个标准流，只有明确选择且严格重放通过的目录用例计分。

| 范围 | 公开观察 |
| --- | --- |
| EventTarget、信号选项、EventEmitter 共享记账 | 对象与实例限额、拒绝形状、重复和已取消项、解绑后恢复、两种事件源共享预算 |
| 真实通用 timer 和组合信号 | owner 回调、进行中额度、实际退役后重新接纳、取消 reason 和迟到取消 |
| Stop 和 pending close | Stop 禁止后续用户监听。Pending 应用关闭后，监听、timer 和引擎资源释放，SDK 可 quiesce 和 destroy |
| 实例隔离和监听异常 | 默认值隔离、0 和 Infinity 保持硬限，监听异常经 owner 推进结算，Core 维持 OPEN |

## 实际执行

基线 `25f5b2846e8192103d02ad3c8ba7f92d0b610ae0` 的两份原始收据各有三项通过及五项失败。失败都发生在同一个旧的推进后监听计数断言。保持密封归档不变的诊断 C 观察证明五项均达到 Core OPEN／阶段 DONE，应用 FINISHED／NATURAL，剩余 listener 和 timer 均为零。当前 [Node 应用结束合同](../../docs/development/sdk.md#node-application-finish) 要求 `qaplet_run` 推进至应用结束。C 夹具现在断言该完成原因及资源退役；原有在途额度、取消、owner 和终止断言仍各由真实场景执行。

Ubuntu 重新以精确夹具提交 `b79610e7eee1dcc0e331a653fa285c2a403f85a2` 构建和密封 SDK。该供件的两架构公开静态库和 CLI 字节与红例供件一致。Ubuntu WSL x64 与 Windows x64 都执行同一份新消费 APE，八项均通过。三种其余原生目标待新工作流实跑。原版 Node 差分和受控引擎探针保留各自范围，第 43 票继续进行。

矩阵对 `linux-x64/lane.json` 和 `win-x64/lane.json` 的独立重放分别计入八项通过。七份篡改副本分别测试删除原始流、在成功尾行前加入输出并更新摘要、变更 scope、改写 stop 参数、改写编译头路径、替换密封夹具并更新摘要，以及把 deliberate OOM 作为普通用例提交。读取器均拒绝相应得分。

Ubuntu 的原 `sdk.py node-abort-consume` 回归另有 14 项通过。由 Windows 消费同一旧入口产生的镜像，独立重跑的 deliberate OOM 与五项 wrapped GC 均通过。正式普通矩阵保留这两类受控项的原范围。

| 输入 | SHA-256 |
| --- | --- |
| SDK recipe | `ad35e5b2f4462ffd76142f187fd824bad99693f285a9636489d5f29b6596f708` |
| SDK | `fc674047870c8c4ade776978b32f35d2f7f5d6e4fc6c6ad398487117803a515d` |
| 密封 ZIP | `1581af741ac78041437a5c166bf4eab216f0cd628564a5ccc02a0129e46b8557` |
| Abort C 消费 APE | `17c69f426aa3339141916d4dd3fad2207f47a7b8e32a1bcb94a3b9874b992a2f` |

[旧供件两端原件](E:/qaplet-m3-build-work-20261129/m3-r13-abort-c-worktree/out/abort-25f5b28/) · [公开状态诊断](E:/qaplet-m3-build-work-20261129/m3-r13-abort-c-tmp/terminal-observation/observations.json) · [精确新供件和原始执行](E:/qaplet-m3-build-work-20261129/m3-r13-abort-c-worktree/out/abort-b79610e/)
