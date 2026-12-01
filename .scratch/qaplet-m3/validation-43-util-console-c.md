# M3 第 43 票 · util 与 console 原生验收

2026-12-02，Ubuntu WSL x64 与 Windows x64 分别通过六个运行用例，独立回读各确认五项必需目录结果。Ubuntu 使用第二十轮已封存产品的公开头文件、静态归档和示例 C 源码链接三个消费者。两端消费相同的 Host 和 CLI 字节。两种 macOS 与 Linux ARM64 已接入同一工作流，实际原件待取得。第 43 票继续为 `in_progress`。

| 必需目录 | 原始运行 | 观察 |
| --- | --- | --- |
| `31-util-budget` | `host-node-util.c` 的 `budget` 与原 `budget.mjs` | 配置的 UTF-8 和 stdout/stderr 限额、拒绝后的运行及清理。stdout 为 `ok\n`，stderr 为 `other?\n`。 |
| `31-util-diagnostic` | 同一 C Host 的 `diagnostic` 与原 `diagnostic.mjs` | JS exception 结束，短诊断正确截断，禁止的 Proxy/getter 回调未执行，清理后静默退出。 |
| `31-util-defaults` | 封存产品 CLI 执行原 `defaults.mjs` | 默认 UTF-8 边界、缺失 API 和拒绝错误字段。stdout 正好 1,048,576 字节，另保留完整 29 字节 stderr。 |
| `31-console-held` | 原 `held.mjs` 分别由 `stop` 与 `close` 驱动 | 受控持有实际写入。两次都核对关闭后的等待超时与 destroy BUSY，随后放行执行者、完成回收并销毁。 |
| `31-util-allocator` | 原 `allocator.mjs` 由 `engine` 驱动 | 受控 malloc 实际返回 NULL。已捕获异常的应用仍进入 Memory FAILED，后续 stop/close 不覆盖首因。 |

当前原件位于 [r29-util-console-c](F:/qaplet-m3-build-work-20261201/r29-util-console-c/)。Ubuntu WSL x64 的实测页大小为 4096 字节。这三个普通场景使用实际重定向的常规文件。受控写入和分配路径使用原第 31 票的标准流与 checkpoint 故障 Host。专用用例没有 Oracle 或 npm 执行输入。原 Node Oracle 及真实管道用例仍按原路线计分。

| 原件 | SHA-256 |
| --- | --- |
| 供件源码 | `c2c8543fece898ccc2a66110ab65df0c2c655b39`（Git commit） |
| SDK recipe | `46af470acb668ec4ac2bbe3316e34905187ccee810a4839e278cc2f9197c16c4` |
| SDK 内容身份 | `500fd37af1964907b478d85e1f6b9ca29c11211c7d90edadad6c0cee2c1d8741` |
| SDK ZIP | `93bf6534c22e6c0311d1910c20f0cabb3b3db61dcc9c975ffd96fbff6626b728` |
| CLI APE | `123f3074808bf1f902ea46b540bfeba8cccfcbdc18167b56562c1c1790451825` |
| Ubuntu 独立链接收据 `supply/util-console-c/build.json` | `566230c3f976ff1783a1e25e770f1a06a04b2f83f1a8588f24431278f393529e` |
| Linux x64 `lane.json` | `1d11797d90ed3ef1b8f5ed487437541c073c2bd6cf2f6d9d64a97241f133faf0` |
| Windows x64 `lane.json` | `317d381b1bb4cdf96c7120f7e74c23d4f6b330b0844549ef17d8982fec7f5851` |
| 文件 ZIP `supply-artifact.zip` | `fa61503065da6c3701eea59650b04e7859c038a8ac3a24e26f73d5b066cbafde` |
| 文件 ZIP `native-linux-x64.zip` | `adb7abe4430fcaffcd6ff33902e1c1503610f4e3d347579fa931ef8b0fd8d67c` |
| 文件 ZIP `native-win-x64.zip` | `ffe0da1b0b318db4afaaa976488125b17b610106d75fb9734985820033fc813c` |

`*-argv.json` 记录封存、链接和原生运行的实际命令。两端的 `independent-*-matrix.json` 从提取后的文件 ZIP 独立回读，使用显式路径映射保留原命令 cwd；每个 cwd 含实际执行的封存夹具的原字节。对照重写 stdout 并更新摘要时，仅拒绝 `31-util-defaults`。篡改 cwd 后同一用例被拒。移除直接 close 原件时，`31-console-held` 保持 `not_run`。两端正式矩阵仍为 `incomplete`。
