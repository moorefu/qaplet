# 第 43 票 Writable 与 Readable 包外 C 验收

`stream-c` 在 Ubuntu 22.04 WSL2 x64 从同一份密封 SDK 提取公开头、两种架构的静态库、原有包外 C Host 和各自的 `budget.mjs`、`stop.mjs`。锁定的 D 盘仓库根缓存供应工具链。两个 Host 各保存七条编译、链接、重打包和审计命令及原始输出。临时编译目录已清理。CI 只在 Ubuntu 供应阶段链接，五个原生目标消费同一对 APE。

| 输入与制品 | SHA-256 |
| --- | --- |
| R20 本地 Ubuntu SDK 配方 | `46af470acb668ec4ac2bbe3316e34905187ccee810a4839e278cc2f9197c16c4` |
| SDK 成员集合 | `500fd37af1964907b478d85e1f6b9ca29c11211c7d90edadad6c0cee2c1d8741` |
| SDK ZIP | `93bf6534c22e6c0311d1910c20f0cabb3b3db61dcc9c975ffd96fbff6626b728` |
| Writable Host APE，5,842,729 字节 | `b731cbb469321c40ebf2c4daad5ec87949bfb51a0898a7f224a29c24d1adade4` |
| Readable Host APE，5,841,251 字节 | `725007d51a9f80f4f23fddcaec1ec12b127aed8f14a5d455c80bb482b22bbd6d` |

两端使用同一 SDK 产品源码 `c2c8543fece898ccc2a66110ab65df0c2c655b39`。同一对 Host 分别在 Windows 10.0.22000 x64 直接执行 PE、Ubuntu WSL2 x64 通过锁定 ELF 加载器运行。两宿主实测页大小为 4,096 字节。原始 stdout 各为 82 和 52 字节，两端逐字节相同。stdin 和 stderr 均为空。在 Windows 和 Ubuntu WSL 上分别独立运行读取器，重放两端原件，均确认以下三项通过。

| 用例 | 实际验收范围 |
| --- | --- |
| `22-writable-budget` | 配置的公开对象、字节和队列硬限，同步拒绝后的重用和真实退役。丢弃回调与真实延迟 timer 的 held write 场景在同一 C 调用中分别观察 stop 和直接 close。 |
| `23-readable-budget` | 配置的公开队列及 backing 计量、解码转换拒绝后保留数据、held decoder／iterator 在 stop 和直接 close 下的 Context 退役。 |
| `23-readable-default-limits` | 已有 `product-cli` 路线实际验证默认对象数、侧与实例预算，读取 `budget.trace` 的固定内容。 |

两个 C 用例各以一份聚合 raw 收据计一次分。held 场景使用用户态 hook 或待完成的 iterator 以及真实 timer。单独的故障注入、固定 Node Oracle 差分、`22-stream-identity` 及 Linux ARM64 和两种 macOS 本轮保持待运行。第 43 票仍为 `in_progress`。

回读在计算标准流摘要前核对实际普通文件身份、路径、精确长度、同例和跨例别名。替换 Writable stdout 为首条成功标记并更新摘要，以及以 Writable 的 stop 夹具替换 Readable 的实际参数，各只拒绝相应一项，另一项通过。

| 原件 | 选择与回读 |
| --- | --- |
| [本地重新封存血缘](F:/qaplet-m3-build-work-20261201/r28-stream-c/supply/lineage.json) | [Ubuntu 包外 C 构建及审计](F:/qaplet-m3-build-work-20261201/r28-stream-c/supply/stream-c/build.json) |
| [Ubuntu WSL2 C 原件](F:/qaplet-m3-build-work-20261201/r28-stream-c/native-linux-x64/lane.json) · [Windows C 原件](F:/qaplet-m3-build-work-20261201/r28-stream-c/native-win-x64/lane.json) | [Windows 独立回读](F:/qaplet-m3-build-work-20261201/r28-stream-c/independent-windows-matrix.json) · [Ubuntu WSL2 独立回读](F:/qaplet-m3-build-work-20261201/r28-stream-c/independent-ubuntu-wsl-matrix.json) |
| [Ubuntu WSL2 CLI 原件](F:/qaplet-m3-build-work-20261201/r28-stream-c/product-linux-x64/lane.json) · [Windows CLI 原件](F:/qaplet-m3-build-work-20261201/r28-stream-c/product-win-x64/lane.json) | [部分标记拒绝](F:/qaplet-m3-build-work-20261201/r28-stream-c/partial-writable-marker-matrix.json) · [夹具替换拒绝](F:/qaplet-m3-build-work-20261201/r28-stream-c/substituted-readable-fixture-matrix.json) |
