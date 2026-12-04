# 第 43 票 Stream CLI 与固定 Node 差分

Ubuntu 生产供件来自 `240d7f025a3b0c5cfde5821866b7cac7923ddde9`。实施基点为 `2ee7df9e880c25b17b5f377b9d8352e33b713c17`，其 1,230 项配方文件逐项与供件相符。SDK 配方为 `e40f141ce1cc69ca5d20632ec79761fe59c5a6650573da58e16de9561a2f4758`，SDK 成员集合为 `d8487710fe8db299b2bc6fca0fdb30905e40fcd6ba041d2a6f757e1adb8f32a0`。SDK ZIP 及 CLI APE 的摘要分别为 `2ff5d8f26ac8a8e59b69f06f1659fc2ceacad428aef29eee8c038c4af282e6c5` 和 `123f3074808bf1f902ea46b540bfeba8cccfcbdc18167b56562c1c1790451825`。原件记录了 Ubuntu SDK 生产报告、原始签名验证及 Node v24.21.0 的平台归档和实际执行文件。本轮未使用 npm。

两端通过 `scripts/m3_native_matrix.py oracle --suite stream-contracts` 执行所选差分。Windows 10.0.22000 x64 直接运行同一 PE；Ubuntu WSL2 x64 通过锁定的 `ape-x86_64.elf`，内核为 `6.6.87.2-microsoft-standard-WSL2`。两端实测页大小为 4,096 字节。每项保留实际 argv、消除了 Node 注入环境变量后的固定配置探针、stdout、stderr、夹具结果文件和进程退役收据。

| 目录用例 | 每端实际结果 |
| --- | --- |
| `22-stream-identity` | 裸名与 `node:`、CJS 与 ESM 及构造器继承通过原夹具断言。原始 Node 退出码为 1，首个错误是既有夹具的 `legacy base pipe stays absent` 断言。Qaplet 退出码为 0 并写出 19 字节标记。保留已声明的 `Stream.prototype.pipe` 差异。 |
| `22-writable-oracle` | 16 个固定行为组分别以实际 CJS 和 ESM 模块运行，32 份结果与同宿主 Node 逐字匹配。以第 22 票既有逻辑文件适配方式收集结果，并核对原始 CJS 主体和 ESM 转换后主体。 |
| `23-readable-oracle` | 原始 CJS 夹具检查局部读取、解码、EOF 和对象迭代，结果与同宿主 Node 逐字匹配。 |
| `23-readable-lifecycle` | 原始 CJS 夹具检查构造、流动消费、终止和解码边界，结果与同宿主 Node 逐字匹配。 |

每端收集 35 项实际观察，回读后新增四项正式目录成绩。归档只有文件成员，大小为 187,723,594 字节，SHA-256 为 `4e61df6e2922df18026080cc0c98b49942078e2ac79a02d32ec7049f7cce5a6d`。独立 Windows 与 Ubuntu WSL 读取器从归档还原收据，利用路径映射按原宿主的参数和 fixture 结构逐项检查。删除 Windows Readable 结果或改变其实测值并重算收据摘要，均拒绝 `23-readable-oracle`，同一范围的其余三项继续通过。

旧供件 `c2c8543f` 上的 `22-writable-budget`、`23-readable-budget` 及 `23-readable-default-limits` 在 Windows 与 WSL 同样回读通过，仍归各自供件。显式新套件是现有完整 CI 套件之外的独立选择。Linux ARM64 及两种 macOS 尚待实际执行。第 43 票保持 `in_progress`，本次选择矩阵为 `incomplete`。

| 原件 | 回读与对照 |
| --- | --- |
| [Ubuntu 供件血缘](F:/qaplet-m3-build-work-20261201/out/sdk-240d7f0/combined/supply/lineage.json) · [原始 Node 签名收据](E:/qaplet-m3-build-work-20261129/archive-replay-46656610220/oracle-inputs/out/m3-ci/oracle/acquisition.json) | [只含文件的原件 ZIP](F:/qaplet-m3-build-work-20261201/r31-stream-oracle/stream-contracts-originals.zip) |
| [Windows 执行与原件索引](F:/qaplet-m3-build-work-20261201/r31-stream-oracle/native-win-x64/index.json) · [Ubuntu WSL 执行与原件索引](F:/qaplet-m3-build-work-20261201/r31-stream-oracle/native-linux-x64/index.json) | [Windows 独立回读](F:/qaplet-m3-build-work-20261201/r31-stream-oracle/archive-windows-verified-matrix.json) · [Ubuntu WSL 独立回读](F:/qaplet-m3-build-work-20261201/r31-stream-oracle/archive-wsl-verified-matrix.json) |
| [删除 Readable 原件](F:/qaplet-m3-build-work-20261201/r31-stream-oracle/archive-missing-readable-matrix.json) · [改变结果并更新摘要](F:/qaplet-m3-build-work-20261201/r31-stream-oracle/archive-mismatched-readable-matrix.json) | [旧 Stream C 与默认预算回读](F:/qaplet-m3-build-work-20261201/r31-stream-oracle/historical-stream-budget-replay.json) |
