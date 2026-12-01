# 第 43 票原生 TTY／Console 复验

## 最初运行与归档

Ubuntu 22.04 WSL2 x86_64 和 Windows x64 使用同一封存供应。Ubuntu 在包外重新链接公开 C Host，Windows 消费同一 APE。SDK 供应提交为 `240d7f025a3b0c5cfde5821866b7cac7923ddde9`。实际集成基线 `9127de467c2474fd472ef6fba95d60894b256a79` 的 1,230 项配方输入与供应的 Git blob 及工作树原始字节逐项一致。固定 Node 为签名的 v24.21.0 对应宿主发行物。该组用例无 npm 输入。

| 原件 | SHA-256 |
| --- | --- |
| SDK 构建报告 | `1a116d1535bc4d4b72584cffbf5d2b81a40b9dc9d2a244c1b4f5be1e5950f8a8` |
| SDK 配方 | `e40f141ce1cc69ca5d20632ec79761fe59c5a6650573da58e16de9561a2f4758` |
| SDK 聚合 | `d8487710fe8db299b2bc6fca0fdb30905e40fcd6ba041d2a6f757e1adb8f32a0` |
| SDK ZIP | `2ff5d8f26ac8a8e59b69f06f1659fc2ceacad428aef29eee8c038c4af282e6c5` |
| CLI APE | `123f3074808bf1f902ea46b540bfeba8cccfcbdc18167b56562c1c1790451825` |
| TTY Host APE | `3f9f791914e9fc0d7fc6b024ff03c4db927375e3778795aae50809e442568e9a` |

| 目录用例 | Ubuntu WSL2 x64 | Windows x64 |
| --- | --- | --- |
| `32-tty-raw` | 真控制 PTY，原版 Node 和产品接收单个 Ctrl+C 字节，读回完整模式／共享 flags，并重新写入借用端点 | 此归档只证明 Linux 控制 PTY 的 raw 用例 |
| `32-tty-resize` | 产品和固定 Node 观察到最终 100×33，两次 `TIOCSWINSZ` 实际成功 | 产品观察到 100×33，固定 Node 在两次成功的系统 resize 后触发原夹具期限，退出 1 |
| `32-tty-sdk-restoration` | 八条 Host 路由、句柄额度拒绝／回滚／重试、公开快照和物理退役通过 | 私有系统 ConPTY 内十条 Host 路由通过，包括直写 Console UTF-16 键记录及 native resize，包括额度拒绝／回滚／重试 |
| `32-tty-stream-close` | 关闭输入后仍写入输出，原始模式／flags 和借用端点恢复 | 产品输入关闭后仍写入输出，三路 mode 和两种 CP 恢复，父进程再次写入同一 Console |
| `32-tty-unicode` | 固定 Node 和产品通过实际逐字节输入及 Unicode 输出，产品夹具验证 `io` 明确拒绝 | 产品和原版 Node 在私有系统 ConPTY 分别通过逐字节和分标量输入、raw Ctrl+C 与屏幕输出，且读回完整模式／代码页 |

首次 Windows 原件 `win-x64-first` 显示直接 ConPTY 启动的 CLI 和 Node 未获得可用的标准 Console 句柄。后续使用独立启动器显式继承 `CONIN$` 和 `CONOUT$`。第二次运行的 `win-x64` 原始记录显示 ConPTY 在 `tty:ready` 中插入 OSC 标题，旧等待门未写入输入并导致监督器强杀。最终运行使用实际 raw mode 读回作为输入门。保留这两次非通过原件。初次 Ubuntu 运行在读取已解包 Node 的 basename 时失败。后续实际运行的 Linux Host 原件显示 Cosmopolitan 的公开 C `termios` 有 20 项控制字符，而 Python 系统 PTY 读回有 32 项。两个读回分别验证各自完整长度。

原件、执行命令、收据和只含文件的独立重放 ZIP 位于
`F:/qaplet-m3-build-work-20261201/r36-tty/`。用 `scripts/m3_ci.py run --lane tty-c` 执行出原件，然后通过 `scripts/m3_native_matrix.py evaluate` 和 `tty_c` 收据选择重放。Linux ARM64、macOS ARM64 和 macOS x64 的适用用例待实际运行。第 43 票保持 `in_progress`。


只含文件的归档为 `final-originals.zip`，230,044,542 字节，SHA-256 为
`489f6aa327e3419a3342a5f427de8ad31fe9a0d92dcfc3ffe63a126a1f2b879a`。
Linux 和 Windows 分别提取归档并独立回读 Ubuntu 五项通过、Windows 三项通过与
一项 resize 差异。归档重放保留另外三个平台的缺项，整体矩阵为 `incomplete`。

## 私有 ConPTY 原生复验

2026-12-02，源码 `1bbd9b16070800f8e1477565c6119ae00a9f820f` 使用同一封存 SDK 和签名 Node 重跑。Ubuntu WSL2 x64 五项通过。Windows x64 通过 `32-tty-raw`、`32-tty-unicode`、`32-tty-stream-close` 和 `32-tty-sdk-restoration`。

Windows 的 `32-tty-raw` 在私有 ConPTY 先读取宿主模式，确认产品与固定 Node 都进入 raw，再各写入一个 `03` 字节。实际输入模式分别为 `504` 和 `520`，退出后两端恢复模式与代码页 `[503,15,15,437,1252]`，借用端点各写入 16 字节并确认子进程、ConPTY、句柄及读取任务已回收。`32-tty-resize` 的产品通过。固定 Node 在两次成功的 `ResizePseudoConsole` 系统调用后触发原夹具的 3 秒期限并退出 1，归档重放保留该项未通过。

只含文件的 `originals.zip` 有 1,245 个文件，共 412,562,638 字节，SHA-256 为 `67a58ee1918cba866b89abe68d2ab0c4ba95aca8b9ca040aee74ab7ec61fc4d8`。Windows 与 Ubuntu 分别提取同一归档并独立回放，得到上述相同结果。`32-tty-raw` 对五个声明的目标均为必需项，Linux ARM64、macOS ARM64 和 macOS x64 仍为 `not_run`。第 43 票继续为 `in_progress`。[原件目录](F:/qaplet-m3-build-work-20261201/r36-r37-review-fix-proof/) · [Windows 独立回读](F:/qaplet-m3-build-work-20261201/r36-r37-review-fix-proof/win-x64-summary.json) · [Ubuntu 独立回读](F:/qaplet-m3-build-work-20261201/r36-r37-review-fix-proof/linux-x64-summary.json)

## Windows 原生 Console resize

独立私有 Console 内，封存 Qaplet 和签名 Node v24.21.0 均以原始 `tty-resize.mjs`
启动。监督器在 80×24 的屏幕上读到 `tty:ready` 并看到夹具写出的空文件
`resize.ready` 后，调用 `SetConsoleScreenBufferSize` 和 `SetConsoleWindowInfo`。
两个进程各读回 90×31、100×33 的窗口和缓冲区尺寸，经原夹具的 `resize` 回调和
`getWindowSize()` 验证最终 100×33 后退出 0。该路径没有注入按键或窗口事件。
退出后读回三路 mode 和两种代码页，确认只剩 Console 所有者。借用输出端点继续
写入并读回独立标记。运行与回放绑定固定夹具、实际子进程镜像、签名发行物、
工作目录、监督器退出和 Job 退役，以及私有屏幕的前后帧。

Windows `32-tty-resize` 使用此路由。上节 ConPTY 的固定 Node 期限失败保留为
原历史结果。GitHub 的 `tty-c` 路由使用同一 Ubuntu 审计供给与签名 Node 原件，
只调度 Linux x64 和 Windows x64。Linux ARM64、macOS ARM64、macOS x64 的目录
适用性保持原声明，远端运行待取得。第 43 票保持 `in_progress`。

最初的独立探针、封存执行与文件归档回放记录分别见
[Console 探针](F:/qaplet-m3-build-work-20261201/out/r36-classic-console-resize/summary.json)
和 [x64 原件及回放](F:/qaplet-m3-build-work-20261201/r36-classic-tty-proof/)。
