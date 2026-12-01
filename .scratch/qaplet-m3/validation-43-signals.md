# 第 43 票原生信号验证

Ubuntu WSL x64 从交付的 `240d7f025a3b0c5cfde5821866b7cac7923ddde9` SDK ZIP 在包外链接普通 C Host 与受控探针。固定配方为 `e40f141ce1cc69ca5d20632ec79761fe59c5a6650573da58e16de9561a2f4758`，SDK 聚合为 `d8487710fe8db299b2bc6fca0fdb30905e40fcd6ba041d2a6f757e1adb8f32a0`。两个 Host 使用相同的包内公开头、静态归档和锁定夹具，分别审计 x86_64、AArch64 符号、链接图、PE 导入和重打包命令。

| Ubuntu 原件 | SHA-256 |
| --- | --- |
| `signals-c/build.json` | `076fd3934f6126f2337050d542d1cd2f8818321a755e6ca077e922c2b1280894` |
| `qaplet-node-signals.com` | `406fc1ac0b5025c9e001273e040bad4024dad3e6141bb8459d8ceb0552018da8` |
| `qaplet-node-signals-wake-fault.com` | `54cd299f3d568a1a107fb493c213ed294c0061c92fe966b15ca3d16a720c216b` |
| `qaplet.com` | `123f3074808bf1f902ea46b540bfeba8cccfcbdc18167b56562c1c1790451825` |

Windows x64 和 Ubuntu WSL x64 各通过 `35-explicit-sdk-signals`。普通 Host 逐项核对 owner 回调、满队列 FIFO 与 Runtime 隔离、默认 SIGTERM 应用码 143、stop 首因和发布者退役。两端的受控 `send` 拒绝和 owner 等待交接各自通过。包装符号和执行参数决定探针身份，两项受控结果保留在独立记录中。

同字节 CLI 通过 Linux x64 控制 PTY 九项和 Windows x64 私有 Console 八项。原始记录包含实际 POSIX PID 和信号名称或 Windows `GenerateConsoleCtrlEvent(0, 0)` 及隔离成员、raw Ctrl+C 字节或输入记录、退出和终端恢复。Windows 的应用 SIGTERM 路径来自显式 SDK 注入。两端使用固定、签名的 Node v24.21.0。Windows Node 默认 raw 终止仍保留 `[520, 936, 936]` 模式及代码页，进入前为 `[503, 936, 936]`，作为 Oracle 恢复差异保留。Qaplet 恢复原值。Linux PTY 可在同一原件中同时观察到 raw LF 和恢复后的 CRLF。

GitHub R35 供件提交 `19052016d172e49313a62851719e93387181d129` 的归档 CLI 与本地密封供件的 CLI 摘要及长度一致。使用归档 CLI 另跑同一驱动，结果为 Linux 9/9 与 Windows 8/8，同样复现 Windows Node Oracle 的默认 raw 恢复差异。

| 原始收据 | SHA-256 |
| --- | --- |
| `signals-c-linux-x64-first/lane.json` | `30aa0c5f4af72b3539dbed3f43baf15f09aa06509fdc8de5e8daef00eee15cbf` |
| `signals-c-win-x64-first/lane.json` | `7a985c9469d483df9add7aed08d9c9b7bef38e7d8fcda6b1724343abe7faf320` |
| `signals-cli-linux-x64-final/lane.json` | `e7d9304d1a594600ece075ce6aed3eb2922f2193d8829e9f7c50a1b79c86fb43` |
| `signals-cli-win-x64-final/lane.json` | `454383f7c229cd253b39b3cac42f35bac7ac689053b6d3d3d494f068e54390ff` |

原始命令、现场报告及终端记录位于 `F:/qaplet-m3-build-work-20261201/r40-signal-contracts/`。原件归档 `signals-originals.zip` 共 238,764,362 字节，SHA-256 为 `d01173a4e986da498b554d58be839d29e434166ab07c646cf3ad1ac70cef0863`。Windows 从新解包目录复核两端结果，并分别拒绝伪造的监督清理、重算摘要的 C owner 原始输出、借用其它 Console 原件路径，以及替换实际 POSIX 信号名称的报告。每个拒绝对照保留另一端结果。

另外三个原生目标的 SDK 信号验收留待实际运行，第 43 票保持 `in_progress`。
