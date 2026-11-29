# Node 标准终端流

Node 模式按宿主的 attach/ignore 选择建立标准流。真实 TTY 或 Console 上的
`process.stdin` 为 `tty.ReadStream`，输出为 `tty.WriteStream`。命名导入和
`process` 属性使用相同实例。首线 `isatty(fd)` 查询 Runtime 已授权的标准描述符
0、1、2。终端类用于运行期类型判断，独立构造会拒绝。

`stdin.setRawMode(true)` 和 `stdin.setRawMode('raw')` 在当前独占租约上启用 raw，
`false` 恢复原输入模式。独占范围覆盖同一终端的标准流别名及同进程的其它 Runtime。
`'io'` 返回 `ERR_QAPLET_UNSUPPORTED`。raw Ctrl+C 进入输入流。
`tty.ReadStream` 的初始 HWM 为 0，Stream 与原生 I/O 硬限仍然生效。关闭输入方向时，
先退役该方向的 I/O 和 raw 模式，输出可以继续使用；共享状态仍由终端租约负责恢复。

输出对象建立时读回 `columns`、`rows`；`getWindowSize()` 返回当前观察到的尺寸。
Runtime 活跃时由 owner 观察系统窗口尺寸，连续变化可合并。观察不保活，也不改变
宿主信号处理器。旧 C 终端的显式 resize 通知独立运行。

Linux PTY 输入是字节流。Windows Console 的 raw 适配器消费真实 KEY_EVENT，
按 UTF-8 交付 Unicode 标量，并转换基础编辑键（方向、Home/End、Insert/Delete、
Page Up/Down）。ConPTY 字节入口和直接 Console UTF-16 记录分别取证。
ConPTY 可用带字符的 Alt 释放事件传递组合字符和补充字符，普通键释放会被过滤。
Windows 输出使用系统 Console Unicode API，按固定 80×24 起始终端抓取输出。
输出块包含完整 UTF-8 序列；显示依赖终端与字体。

Windows x86_64 独立 CLI 在 PE 入口读回继承的三路 Console 模式和输入、输出代码页。
在 Runtime、标准流及 CLI 输出收尾后，退出前恢复并核对这些值。没有建立 Runtime
的 `--version` 也走同一退出路径。包外 SDK 宿主的恢复基线仍由进入 SDK 时实际
借用的标准流决定。

Ubuntu 用 `scripts/dev.py build-sdk` 固定源提交，随后执行
`scripts/sdk.py node-tty-consume` 编译并运行包外 C 应用。
`scripts/node_tty_pty.py` 捕获 Linux CLI 真 PTY 的模式、共享 flags 和原始记录。
Windows `scripts/node_tty_console.py --case host --producer REPORT` 核对
同一 Ubuntu 供应的 C 应用和脚本摘要，在系统 ConPTY 复跑并读取完整 Console mode。
原始模式/flags 相等、原句柄仍可写和物理资源退役共同构成恢复证据。

## Node 进程信号

独立 CLI 将 Linux 的 `SIGINT`、`SIGTERM` 和 Windows 的 Console Ctrl+C 交给 owner。
`process.on()` 与 `process.once()` 的信号监听收到信号名称和数值，不使应用保活。
移除最后一个对应监听后，下一次该信号走默认应用终止路径。默认终止跳过
`beforeExit` 和 `exit`，完成原生清理后，Linux 按实际信号结束，Windows Ctrl+C
使用 `0xC000013A`。raw Ctrl+C 保持终端输入的 `0x03` 字节。

嵌入宿主通过 `qaplet_post_signal()` 显式投递。宿主须将异步信号转交普通线程、
保持目标 Runtime 存活并在 destroy 前退役投递者。SDK 不登记进程全局信号处理器。
每种身份最多一个待派发标记，可合并且独立于业务队列。无监听时 SDK 记录
`QAPLET_APP_REASON_SIGINT`／`QAPLET_APP_REASON_SIGTERM` 和应用码 130／143，
由宿主决定进程后续行为。Windows 支持订阅及显式投递 SIGTERM，原生 Console
投递范围为 Ctrl+C。

`scripts/node_tty_pty.py --case signal-int` 和 `scripts/node_signals_console.py --case listen`
分别使用控制 PTY 和私有 Console；相同 JS fixture 可用于固定 Node 对照。
`scripts/sdk.py node-signals-consume` 在 Ubuntu 以封装 SDK 编译包外 Host，Windows 通过
`scripts/sdk_node_signals.py --build-report` 消费同一 Host 字节。旧模式 CLI 的中断转协作 stop 由原
`scripts/m2_cli_signal*` 入口独立验证。
