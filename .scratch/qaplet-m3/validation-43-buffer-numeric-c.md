# 第 43 票 Buffer 与数值接口包外 C 验收

Ubuntu 22.04 WSL2 x64 从本地封存的 R20 供件中提取公开头、两种架构的静态库、`host-node-buffer.c` 和六份实际使用的 JS 夹具，在检出目录之外重新链接一个消费镜像。用锁定的仓库根 `.cache/` 工具链编译并审计两种 CPU 符号表、链接图和 PE 导入。收据记录七条编译、链接、重打包和审计命令及各自原始输出，临时编译目录已退役。

| 供件身份 | 数值 |
| --- | --- |
| 产品源码 | `c2c8543fece898ccc2a66110ab65df0c2c655b39` |
| SDK 配方 SHA-256 | `46af470acb668ec4ac2bbe3316e34905187ccee810a4839e278cc2f9197c16c4` |
| 本地 R20 SDK 成员集合 SHA-256 | `500fd37af1964907b478d85e1f6b9ca29c11211c7d90edadad6c0cee2c1d8741` |
| 本地 R20 SDK ZIP SHA-256 | `93bf6534c22e6c0311d1910c20f0cabb3b3db61dcc9c975ffd96fbff6626b728` |
| 包外 Buffer C APE SHA-256，5,909,356 字节 | `bb4d1e30a638916be137c4d69e15c7148e027d98a9c9ac9b6c26159ac62621a5` |

| 宿主 | 实跑与独立回读 |
| --- | --- |
| Windows x64 10.0.22000，4 KiB，PE 直接执行 | `09-buffer-public-c`、`10-numeric-public-c` 通过 |
| Ubuntu WSL2 x64 6.6.87.2-microsoft-standard-WSL2，4 KiB，锁定 ELF 加载器 | `09-buffer-public-c`、`10-numeric-public-c` 通过 |

每台宿主实际运行同一聚合夹具一次。Buffer 断言覆盖 `allocUnsafe` 清零、共享 backing 计量和传输、预检后的恢复、真实堆额度和 stop 后物理退役。数值断言覆盖满 backing 时的 Double、BigInt、可变宽度整数、共享别名访问、同步越界后的 Float 恢复，以及数值强制转换中的 stop。实际命令结束后从原始普通文件标准流重放，严格核对所选镜像、六份密封夹具、启动参数、退出状态和完整退役输出。读取流内容前先校验各物理路径、精确长度及流文件无别名。改写且重新计算摘要的部分退役输出、以及被重定向的密封数值 stop 夹具各自拒绝两项计分。

Windows x64 和 Ubuntu WSL2 x64 另用同一 SDK ZIP 中的 `numeric-nan-profile.mjs` 对 Qaplet 和签名的 Node v24.21.0 各执行八条断言。Qaplet 写入正 quiet NaN，Node 保持读入的符号与 payload。两端各自满足夹具中对应的字节要求；能力矩阵仍记录该差异，`10-numeric-nan-profile` 保持待计分。Stream 组合及两种 macOS、Linux ARM64 的新增路线仍待执行。第 43 票继续为 `in_progress`。

最终供件、构建原件和外部退役收据位于 `E:/qaplet-m3-build-work-20261129/m3-r20-url-format-staged-worktree/out/sdk-c2c8543/combined/supply/buffer-c/`。实际两端、独立回读、负向对照、NaN 与早期原件位于 `E:/qaplet-m3-build-work-20261129/m3-r26-buffer-numeric-c-worktree/out/r26-buffer-c/`。首次尝试在 WSL 读取 Windows 格式的 worktree 元数据时停止。下一次链接成功，严格回读拒绝审计所用的另一 checkout。最终重链使用 R20 相同字节的审计助手，从原供件 checkout 执行审计；此前两次原件单独保留。
