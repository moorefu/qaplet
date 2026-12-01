# 第 43 票 · 非 TTY Readline

Ubuntu 使用 `c2c8543fece898ccc2a66110ab65df0c2c655b39` 的原密封本地 SDK 及仓库根锁定工具链，在包外从 SDK 的公开头文件、静态库和 C 示例链接一个 Readline Host。Ubuntu WSL x64 与 Windows x64 使用同一 Host、CLI 和 JS 夹具，均通过六项当前用例。原始字节独立回读在两端各计六项。新增 CI 路线配置五原生宿主，本次实际运行两个本地 x64 宿主。第 43 票整体矩阵仍未齐备。

| 合同 | 原件核对 |
| --- | --- |
| `33-readline-flow` | 真管道输入的 13 个字节，分块 CR/LF/CRLF、UTF-8、尾行和 EOF。固定 C 源还核对 IO 完成计数及退休。 |
| `33-readline-limits` | 低额度拒绝保留待结算 question、history、CR 和不完整 UTF-8 状态。固定 C 源核对监听回落与 quiesce。 |
| `33-readline-close` | 空管道写端仍开，公开 close 后验证 Context 和原生资源清理、销毁，以及待定 question 无回调。 |
| `33-readline-stop` | 同样保留空管道写端，显式请求 SDK stop，确认 `QAPLET_EXECUTION_STOPPED` 与清理。按受控 SDK stop 标记。 |
| `33-readline-failed` | 同样保留空管道写端，配置总超时引发 `QAPLET_DEADLINE_EXCEEDED`，确认清理。按受控 SDK deadline 标记。 |
| `33-readline-default-limits` | 固定 CLI 夹具的退出、标准流及 `result.json` 原始字节。核对默认 UTF-8 额度拒绝、history 额度和 Promise question 的错误。 |

Windows 首次使用同步匿名 stdin 管道，四项需要 SDK attach 的用例在创建 Runtime 时拒绝。该报告保留在 `win-x64/lane.json`。通过的 Windows 轮次使用继承的 overlapped 字节管道。POSIX 使用设置了 `O_NONBLOCK` 的管道。两端分别核对真实预填数据后 EOF、空管道写端保留至进程退出，以及各自的进程清理。

回读原件在 `F:/qaplet-m3-build-work-20261201/out/r27-readline-c/`。Ubuntu 供件在 `E:/qaplet-m3-build-work-20261129/m3-r20-url-format-staged-worktree/out/sdk-c2c8543/combined/supply/`。本地供应身份与 GitHub 官方 SDK 各自保留。

| 对象 | SHA-256 |
| --- | --- |
| SDK 配方 | `46af470acb668ec4ac2bbe3316e34905187ccee810a4839e278cc2f9197c16c4` |
| 本地 SDK | `500fd37af1964907b478d85e1f6b9ca29c11211c7d90edadad6c0cee2c1d8741` |
| SDK ZIP | `93bf6534c22e6c0311d1910c20f0cabb3b3db61dcc9c975ffd96fbff6626b728` |
| CLI APE | `123f3074808bf1f902ea46b540bfeba8cccfcbdc18167b56562c1c1790451825` |
| Readline Host APE | `9666a7f28c6cda3049151d8719cf7d9c9d606d89102ddba9d448a502d12ec3db` |
| `readline-c/build.json` | `be1db6e4653154331039bb0250f24147593e3545a4a032efcde58e63cf99e195` |
| `linux-x64-final/lane.json` | `a31a6ce51716e2763408196e2bc2544c2dd03500c773363deb0ff79a99ac5293` |
| `win-x64-overlapped/lane.json` | `4253c03fcd449d67342f68108e557e474c605bf940d11af6110d94c77b11ace2` |
| `independent-matrix.json` | `00adaadfe455e24b4cdf27b5be90fe43487577753c7aa85c1ffa9dfddb1998c8` |
