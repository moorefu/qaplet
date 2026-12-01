# 第 43 票包外 Path/URL C 本地证据

Ubuntu x64 用固定提交 `25f5b2846e8192103d02ad3c8ba7f92d0b610ae0` 的密封 SDK 在源码检出目录之外编译了单个消费镜像。编译只使用包中的公开头、包外 C 源码和静态库。收据保留两种架构的库、五份 JS 夹具、编译与重打包命令、链接图和 APE 审计原件。完成后清理临时编译目录。加载器沿用此前独立验证的锁定供件。

| 身份 | SHA-256 |
| --- | --- |
| SDK 配方 | `27f63a29cb37374392d07cfacba7be028c1e201a004a38c8504afc18082e9e80` |
| SDK 成员集合 | `ef5981580f350d321dac3511127d190e1fbf0acaf0f45668dc83c4f2d3dc912a` |
| SDK ZIP | `0a86b8423ce7761f72d81df4fc53b24b2040f460898ae5e2f46116ed5d9d912f` |
| 包外 Path/URL C APE（5,842,046 字节） | `0f8f4b4310b080f5ea088dc16b4cb4c7d488fec5a943897da70295938e590bf3` |

| 本地宿主 | 实跑和只读重放 |
| --- | --- |
| Windows x64 10.0.22000，4 KiB，直接 PE 执行 | 5/5 |
| Ubuntu WSL2 x64 6.6.87.2-microsoft-standard-WSL2，4 KiB，锁定 ELF 加载器 | 5/5 |

逐项计入 `08-c-limits`、`08-c-native`、`08-c-isolation`、`08-c-pending` 和 `08-c-stop`。实际执行统一使用普通文件作为三个标准流。读取器核对命令及其工作目录、被选供件字节、实际退出和公开快照，且只有退役标记落盘才通过。六类独立副本拒绝验证通过，覆盖缺失 stdout、仅有标记的 stdout、错误控制范围、错误模式参数、错误编译头路径和替换密封夹具。复用读取器后，已有检查点证据在两端仍各重放 17 项普通与 4 项受控用例，保留原供件的身份。

本地原件根为 `E:/qaplet-m3-build-work-20261129/m3-r12-path-c-worktree/out/local-path-c-final/`。供应、两端原始收据和选择及重放结果分别保存在 `supply/`、`linux-x64/`、`win-x64/` 和 `strict-replay/`。两个 macOS 目标和 Linux ARM64 仍待实际运行。`08-c-precheck-heap`、`08-c-heap`、`08-c-gc` 和真实 Windows 盘符／UNC 保留独立范围。只读平台矩阵仍为 `incomplete`，第 43 票保持 `in_progress`。

