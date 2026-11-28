# M3 23 Readable 本地验证

[本票](issues/23-readable-decoding-iterator.md) 的冻结产品源码为 `e037eee0ac5c49c7b513a4685887ca8db6fbeb9e`。Ubuntu-22.04 从 Git 主仓库供应 SDK，使用物理仓库根 `.cache/`；Windows 消费同一 CLI 字节。SDK 配方 `3c1e4ea03971ef78527f67d927042083e7a675886f37281e3aed40e1fa2a1efc`，SDK `bcd38e36af5e8d687ddfa28fc2e50c82e774dd29c7087c071939c9bab53b588c`，CLI APE `dd4c59a1cbe9a867fab9175e28e34bb50afcea1c703812e800c5574b544e23db`。命令、输入锁、宿主测量和原始编译日志见[供应报告](../../out/qaplet-m3/23-sdk-e037eee/sdk-build.json)与[工作流记录](../../out/qaplet-m3/23-sdk-e037eee/workflow.json)。

## 红→绿与最终范围

- [相同原始 tracer 的红线](../../out/qaplet-m3/23-readable-tracer/index.json) 使用 `b33574e7ef2673004b7c0111c9858f98d9414947`。固定 Node Oracle 在 Windows 和 Linux 可运行该输入，旧产品缺少 `Readable`。最小实现 `9d3a54dcac2f761f0f1e6ba5885fc39da47b9f3a` 经[Linux](../../out/qaplet-m3/23-linux-tracer-9d3a54d/report.json)和[Windows](../../out/qaplet-m3/23-win-tracer-9d3a54d/supplier-binding.json)重放同一 CRLF 原件 `a3b37ec453f06ad78ba3af0b2a7c79963a10b6f203a9956deeadff67a3e2eb9b`。
- [扩大后的 Linux 红线](../../out/qaplet-m3/23-linux-cli-d241a04/report.json) 保留 `autoDestroy:false` 的非法 push 错误事件与调用返回错序。原 tracer 和默认资源上限在该次产品上通过；顺序修复进入最终候选。
- [最终 Linux CLI 比较](../../out/qaplet-m3/23-linux-cli-e037eee/report.json) 和[最终 Windows CLI 供应绑定](../../out/qaplet-m3/23-windows-raw-e037eee/supplier-binding.json) 使用固定 Node `v24.21.0`。两条 Oracle 轨覆盖字节及对象模式、HWM、同步和异步读取、暂停和恢复、EOF、Unicode 及多种分块编码、销毁后显式读、正常及提前结束的迭代、错误和 Abort、`emitClose:false` 下等待中的迭代，以及 CJS/ESM `Readable` 身份和同步。独立产品轨验证默认 128 个 Stream、每侧 1 MiB 或 256 项、Runtime 8 MiB 和 4,096 项。测试使用公开 CLI，npm 输入为空。
- [声明验证](../../out/qaplet-m3/23-readable-tracer/types-e037eee.json) 用 TypeScript 6.0.3 核对供应 SDK 的声明与 Readable、Writable 类型用例，诊断数为 0。`ReadableByteOutput` 提供带编码的 `toString` 和字节视图形状。能力生成检查和 12 项能力合同测试通过；能力矩阵保留 `partial`。

## 计费与终结屏障

字节模式公开长度采用字节数或解码后 UTF-16 单元，对象模式采用条目。队列预算按实际保留字节（保留文本按 UTF-8 字节计）、对象条目和未完成解码状态计费；调用者持有的 Buffer 别名仍由 backing 预算覆盖。正常 `push(false)` 表示已接受，硬限在入队前以 `RangeError` / `ERR_QAPLET_LIMIT` 拒绝。已关闭且仍可显式读取的队列保留资源费用，显式读取或回收后归还。

关闭端点、取消 Qaplet Runtime 交付和释放 Qaplet Context 是不同屏障。包外纯 C 在低配置下观测共享 Stream 数、每侧和 Runtime 队列上限、解码分段字节、保留 backing、拒绝后的原始队列，以及等待中的迭代在 stop 和直接关闭后的静默及清零。最终 SDK 的 [Readable C](../../out/qaplet-m3/23-c-readable-e037eee/report.json) 与 [Writable 回归 C](../../out/qaplet-m3/23-c-writable-e037eee/report.json) 均通过，`native_cleanup_complete=true`。包外解包路径和保留输入随报告记录。

共享计费修改后的 [Writable CLI 回归](../../out/qaplet-m3/23-writable-linux-regression-e037eee/report.json) 在同一 SDK 上通过全部 43 项，包含固定 Node 的 CJS/ESM 比较、生命周期、默认硬限和公开能力发现。

本地结论限定在记录中的 Linux / Windows x64 执行。完整平台、耐久与 64K 门禁保持 `not_run`，管道及组合流仍由后续票负责。

## 审查修复的定向复验

修复的冻结源码为 `9f37cece5bb2506ab8018b7a2732f81c4842b63b`，包含集成基线 `49c7120`。Ubuntu 从独立源码快照供应 SDK，共用主仓库 `.cache/`。配方 `f84d52dc071adb86e016e1d739fabd2b21a41448a11e67905cb2e20014fca12b`，SDK `b31e0beb8ce2da71981ed037173c3e02ae7a3db470c915da662ea00ec297c0cb`，CLI APE `03bdadeca262b75d9d65d10ab20397db44929a72280882e400d073342118a59f`。原始编译日志与输入绑定见[供应记录](../../out/qaplet-m3/23-sdk-9f37cec/sdk-build.json)和[构建工作流](../../out/qaplet-m3/23-sdk-9f37cec/workflow.json)。

- 旧供应物在 Ubuntu 上重放原件，分别复现[用户修改 Array species 后的读取失败](../../out/qaplet-m3/23-review-repair/species-linux-red/report.json)、[UTF-16LE 队列错误拒绝](../../out/qaplet-m3/23-review-repair/decoded-linux-red/report.json)及[直接调用 `Readable(options)` 失败](../../out/qaplet-m3/23-review-repair/callable-linux-red/report.json)。
- [Linux x64](../../out/qaplet-m3/23-linux-cli-9f37cec/report.json)和[Windows x64](../../out/qaplet-m3/23-windows-cli-9f37cec/report.json)消费同一 APE，各通过三项公开 CLI 用例。两项对照固定 Node v24.21.0，一项验证产品预算，npm 输入均为空。回归覆盖跨块读取、更改 Array species 后的内容及公开长度、共享 1 MiB 原始 backing 的两次 UTF-16LE 推入、输出侧超限及恢复，以及直接调用与继承构造。
- [包外 C 构建](../../out/qaplet-m3/23-c-linux-replay-9f37cec/report.json)在 Ubuntu 链接并审计供应 ZIP 中的静态 SDK，首次执行阶段要求显式 loader。使用同一已审计 C APE 的[锁定 loader Linux x64 重放](../../out/qaplet-m3/23-review-repair/c-linux-x64/report.json)和 [Windows x64 原生消费](../../out/qaplet-m3/23-review-repair/c-win-x64/report.json)均通过，`native_cleanup_complete=true`。公开资源快照核对低限下编码输入独立拒绝、实际保留的四字节和两条目、超限后读取以及 stop 和直接 close 清零。
- [SDK 声明检查](../../out/qaplet-m3/23-review-repair/types-9f37cec.json)使用 TypeScript 6.0.3，Readable 和 Writable 用例共零诊断。生成文件核对与 12 项能力合同测试通过。
- 同一 Ubuntu 供应物通过 [Writable CLI 的全部 43 项回归](../../out/qaplet-m3/23-writable-linux-replay-9f37cec/report.json)。

字节读取在变更资源账本前备好返回值及剩余条目。编码输入受单 Buffer 上限、backing 和引擎堆约束，队列预检按保留文本的 UTF-8 字节和待完成解码状态计费。显式传入已有接收者的 `Readable.call(receiver, options)` 返回新实例，此差异已登记在能力矩阵，并由 [Linux 定向对照](../../out/qaplet-m3/23-review-repair/legacy-linux/report.json)复验。此次复验范围是记录中的本地 x64 执行，矩阵的通用平台执行状态仍为 `not_run`。
