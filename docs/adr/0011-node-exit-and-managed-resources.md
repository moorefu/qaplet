# Node 应用退出需要专门传播，原生资源保持 Runtime 托管

2026-11-06，用户确认 M3 Q17–Q19：自然无保活工作时 beforeExit 可复活应用，最终 exit 仅同步执行一次；正常 process.exit 跳过 beforeExit，在 exit 后不可被 catch/finally 或 async/Promise 包装吞掉并继续外层 JS。现有协作式 SDK stop 和 QuickJS 单次 uncatchable 标记不能证明这一强合同，因此选择专门的应用终止传播与敏感场景探针作为实施前提，不能用宿主进程 exit 或既有 stop 成绩替代；SDK stop/FAILED/close 保持原生清理而不运行用户退出钩子，核心失败不能被普通异常监听器恢复。

Q26/Q27 同时确认：SDK 的每条 Node 标准流由宿主显式选择接入或忽略，借用流关闭不终结宿主句柄，也不遗留共享 flags 或终端模式改变；创建的直接子进程保持 Qaplet Runtime 托管，unref 只改变保活，应用终止仍取消并回收。该选择优先保证嵌入宿主和资源责任完整，明确缩小 Node 的脱离/背景进程能力：detached/fork/IPC、整树管理及隐式 shell 不在首线，支持声明记录托管差异，kill(signal) 不能静默等同于强制 cancel。

来源：[M3 设计](../../.scratch/qaplet-m3/design.md)、[ADR 0008](0008-node-mode-and-host-process-boundary.md)、[ADR 0010](0010-node-application-and-active-execution.md)。Q39–Q42已收口信号、输出排空和应用结果边界，具体Oracle/OS码及传播效果须以Q51的实际探针验证；本ADR不表示引擎传播或平台合同已实现/验收。

2026-11-07，Q39–Q42确认CLI与宿主显式路由的信号分开，raw CtrlC走输入路径；ChildProcess.kill首线仅支持经验证的SIGTERM/SIGKILL，任意PID process.kill不在首线。输出采用统一异步队列：自然完成等待已接受写入及回调，显式exit不保证排空；应用原因/有符号码与核心首因、原生清理分开，CLI累计5秒清理未完成时报告失败，不以应用码0掩盖，相关平台差异明确记录。
