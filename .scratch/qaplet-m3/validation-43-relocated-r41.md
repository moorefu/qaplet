# 第 43 票 · 搬迁供应与公开 C 入口

当前原生矩阵可独立计分 `43-same-supply-relocated` 和 `03-sdk-entry-boundary`。Ubuntu 从封存 ZIP 取公开头、双架构静态库和已有 C 源码，包外编译两个 APE，并保留编译、链接、重打包、符号和 PE 导入记录。五个原生作业使用同一 Ubuntu 供件，按实际宿主选择锁定 loader 或直接启动 Windows PE。消费者从含空格的临时搬迁目录启动，应用工作目录与原供件、源码目录、公开 SDK 目录分离。原始 stdin/stdout/stderr、Host JSONL 和实例查询、外部进程监督及临时目录清理随各自原件保留。

Ubuntu WSL2 x64 与 Windows x64 均实测 4 KiB。两端各通过十个搬迁用例和独立的公开 C 入口用例。搬迁用例包括三个活动 Host 模式、三个拒绝和回滚模式、CLI 能力查询、文件执行、缺入口和缺导入。独立 C 入口复用原有 `sdk_m3_runtime.c`，检查固定 Node 模式、一次入口、所有者线程和回调边界、eval 拒绝、旧工厂运行时及资源退役。执行环境的 PATH 为空。两次本地执行均无 Node/npm 路线，网络隔离保持未测。

本地实跑消费 `240d7f025a3b0c5cfde5821866b7cac7923ddde9` 的封存 SDK，配方 `e40f141ce1cc69ca5d20632ec79761fe59c5a6650573da58e16de9561a2f4758`，ZIP `2ff5d8f26ac8a8e59b69f06f1659fc2ceacad428aef29eee8c038c4af282e6c5`。该配方亦见 R38 `9b0b7a8596f52f964fa448b4afe211c79fc0ec04` 的 GitHub 供应。将本分支 1,230 项配方输入逐项与 R38 原件比较，路径、长度、摘要均相同。保留了旧供件路径被读取器拒绝的演练。最终本地演练在新路径封存供件并重新编译两个 Host。

原件根目录为 `F:/qaplet-m3-build-work-20261201/r41-relocated-native/`。构建和执行通过 `scripts/m3_ci.py build-relocated` 及 `run --lane relocated`，重放通过 `scripts/m3_native_matrix.py evaluate`。每个重放选择包含共同 `handoff` 及原生目标的 `relocated` lane 引用。

| 原件 | SHA-256 |
| --- | --- |
| `supply/lineage.json` | `7290426a1fb01c8e7a0b7edeab1a857d4935fc3858b557d970bf5736190ba585` |
| `supply/relocated/build.json` | `0c1450a3601f18dccb3edca49c214fba44a54a9e0eca8b39fb89e00845135467` |
| `supply/relocated/artifacts/qaplet-node-example.com` | `4a7b24b814c0cc4d0868d241ecd263b832ad6d3de1519e3b9f51c52b3eaa70bb` |
| `supply/relocated/artifacts/qaplet-node-entry-boundary.com` | `16ef596f69f52ecca03cdb7d9161f0e1cffb5de97b1e8b3e03c71aa572170e19` |
| `linux-x64/lane.json` | `e0d33e6ea138f49a549a9a44d0b2d61cc7371814daec504045227a8cc0ae08c4` |
| `win-x64/lane.json` | `ae1dcd74ed880ddbb2c914e3c13f5b8b4432b34653fc83c03a7b70fbf8f543c6` |

`independent-final/` 保留从 Ubuntu 独立回读两端原件的选择和矩阵。更改模式旗标、工作目录、入口路径、Node 环境、stdout 原始字节或事件字节，借用另一用例的 sidecar，以及用布尔值替代事件整数的八项对照均被拒绝。独立 C 入口在这些对照中仍通过。两端各执行 160 个 M3 工具合同和 16 个工作流合同，Windows 的四项平台限定测试跳过。

macOS x64、macOS ARM64 和 Linux ARM64 的新增路线等待原生作业执行。本票保持 `in_progress`。
