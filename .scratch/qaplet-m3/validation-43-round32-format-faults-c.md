# 第 43 票第 32 轮受控模块格式 C 验收

Ubuntu 22.04 WSL2 从既有封存 SDK ZIP 提取公开 C 源、头、两种架构的静态库和原始 JS 夹具。封存产品源码为 `240d7f025a3b0c5cfde5821866b7cac7923ddde9`。与实施基线 `2ee7df9e880c25b17b5f377b9d8352e33b713c17` 的 1,230 个配方文件逐字节一致。Ubuntu 使用仓库根物理缓存中的锁定工具链链接两个包外 Host，各保存 7 条编译、链接、重打包及审计命令和原始输出，并清除临时编译目录。

| 供件或制品 | SHA-256 |
| --- | --- |
| SDK 配方 | `e40f141ce1cc69ca5d20632ec79761fe59c5a6650573da58e16de9561a2f4758` |
| SDK 成员集合 | `d8487710fe8db299b2bc6fca0fdb30905e40fcd6ba041d2a6f757e1adb8f32a0` |
| 原 SDK ZIP | `2ff5d8f26ac8a8e59b69f06f1659fc2ceacad428aef29eee8c038c4af282e6c5` |
| `qaplet-node-format-faults.com` | `559df517333affdcba1abd63852621ca7d988281ee4a250edc9328cd9ab90e58` |
| `qaplet-node-format-close.com` | `4ecbcb89ebe48be067830568cbd803a8c3271bc674e01396c967908f7dfd28ba` |

Windows x64 10.0.22000 直接执行 PE，Ubuntu WSL2 x64 6.6.87.2 通过锁定 ELF 加载器执行同一对 APE。两者实测页大小为 4,096 字节，stdin 和 stderr 均为空，运行过程独立回收。Windows 通过六项，Ubuntu WSL2 通过五项。三个其余原生目标等待实跑，Windows 专用 canonical 行在 POSIX 保持 `not_run`。第 43 票继续 `in_progress`。

| 用例 | 受控断言 |
| --- | --- |
| `12-c-allocation-calloc` · `12-c-allocation-malloc` | 业务操作内分别令 `calloc` 或 `malloc` 返回 NULL。观察内存上限首因、停止后首因保留、模块和引擎清理及新 Runtime 可用。 |
| `12-c-allocation-realpath` | 对指定目标的 OS `realpath` 调用注入 `ENOMEM`。核对 error、code、errno、syscall、path 和同路径重试，随后正常关闭销毁。 |
| `12-c-close-package` · `12-c-close-source` | 对 package 或源码流注入 `fclose` 失败。已保留的不确定位占用句柄预算，cleanup 为 errno `EINTR`，关闭后仍不可 quiesce 或销毁。受控 Host 真实释放保留流，公开 Runtime 继续保留不确定位。 |
| `12-c-close-canonical` | Windows 实际创建并测量指向自有目录的 junction，对命名目标句柄注入 `CloseHandle` 拒绝。观察 Win32 错误 5、预算与保留所有权，同样由受控 Host 释放实际句柄。受监督的 C 进程退出后删除 junction，保留原始创建输出。 |

这些分数的 `kind` 明确标识受控作用域。close 收据保留 `unknown_ownership_retained=true` 和 `native_cleanup_complete=false`。实际 OS 覆盖归独立入口。两台宿主均独立回读了两端的原始收据和只含普通文件的 ZIP 提取内容。Windows 原件副本上分别将作用域改为 ordinary、改写 stdout 并更新摘要、使用同字节硬链接借用另一收据的 stdout。每次仅拒绝被改动的一项，其余五项继续通过。第 20 轮五份原始 Format 收据仍各有原先 17 项通过，后续五项保持待执行。

| 原件 | 回读 |
| --- | --- |
| [配方逐字节核对](F:/qaplet-m3-build-work-20261201/out/r32-format-faults-c/recipe-equivalence.json) · [Ubuntu 编译及审计](F:/qaplet-m3-build-work-20261201/out/r32-format-faults-c/supply/format-faults-c/build.json) | [第 20 轮回读](F:/qaplet-m3-build-work-20261201/out/r32-format-faults-c/historical-r20-format-replay.json) |
| [Windows 原件](F:/qaplet-m3-build-work-20261201/out/r32-format-faults-c/win-x64/lane.json) · [Ubuntu WSL2 原件](F:/qaplet-m3-build-work-20261201/out/r32-format-faults-c/linux-x64/lane.json) | [Windows 原件回读](F:/qaplet-m3-build-work-20261201/out/r32-format-faults-c/independent-windows-fixed-matrix.json) · [Ubuntu WSL2 原件回读](F:/qaplet-m3-build-work-20261201/out/r32-format-faults-c/independent-wsl-fixed-matrix.json) |
| [仅文件的 ZIP](F:/qaplet-m3-build-work-20261201/out/r32-format-faults-c/file-only-originals.zip) | [Windows ZIP 回读](F:/qaplet-m3-build-work-20261201/out/r32-format-faults-c/independent-windows-file-only-fixed-matrix.json) · [Ubuntu WSL2 ZIP 回读](F:/qaplet-m3-build-work-20261201/out/r32-format-faults-c/independent-wsl-file-only-fixed-matrix.json) |
| 收据遭修改的拒绝对照 | [作用域](F:/qaplet-m3-build-work-20261201/out/r32-format-faults-c/negative-scope-matrix.json) · [stdout 字节](F:/qaplet-m3-build-work-20261201/out/r32-format-faults-c/negative-stream-matrix.json) · [硬链接借用](F:/qaplet-m3-build-work-20261201/out/r32-format-faults-c/negative-borrow-matrix.json) |
