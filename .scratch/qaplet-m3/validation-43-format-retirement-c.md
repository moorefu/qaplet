# 第 43 票 · R30 模块格式包外 C 退役

本轮把第 12 票已有的五个公开 C 夹具接入原生格式回放。Linux WSL x64 和 Windows x64 消费同一 Ubuntu 编译的 APE。Linux 通过 22 项，Windows 通过 19 项。两端均包含原有 17 项。[第 12 票](issues/12-node-format-esm-identity.md) · [第 43 票](issues/43-native-platform-matrix.md)

| 用例 | 公开观察 | Linux WSL x64 | Windows x64 |
| --- | --- | --- | --- |
| `12-c-native-held` | 保持 Buffer backing 占用，在导入边界捕获 `ERR_QAPLET_LIMIT` 后自然结束 | 通过 | 通过 |
| `12-c-native-held-unhandled` | 保持同样占用，未捕获导入映射为 `QAPLET_RESOURCE_LIMIT` 且首因为空 | 通过 | 通过 |
| `12-c-warning-drain-deadline` | 实际非阻塞管道已满，执行期限结束后完成关闭、quiesce 和销毁 | 通过 | `not_run` |
| `12-c-warning-drain-error` | 实际管道读端关闭，保留 JS 异常与清理阶段的 `EPIPE`，完成 quiesce 和销毁 | 通过 | `not_run` |
| `12-c-warning-drain-stop` | 实际非阻塞管道已满，Host 观察到等待后发出 stop，完成关闭、quiesce 和销毁 | 通过 | `not_run` |

三项管道用例由原有 C Host 创建受控 POSIX 管道。回放逐项绑定命令、fixture 原字节、外层三路原始文件和进程组或 Job 的回收记录。退出时两端的实际监督记录均为零存留进程。Windows 使用直接 PE 路径和 Job。Linux 使用锁定的 x86_64 ELF loader 和内核 `6.6.87.2-microsoft-standard-WSL2`。两端页大小均为 4,096 字节。

Ubuntu 供件源码为 `3b80bd409dec5ed9e975b61bf38a52da229d0dda`，配方 SHA-256 为 `978d5646ab3d01e3e4780c1eafce4c22fda78bd590598a5b84054a9fe7694060`，SDK ZIP SHA-256 为 `40be13607685267e722d72afa0e9a9ee14fc555345b61859faf5220791d891cc`。包外 C APE 的 SHA-256 为 `257b88344cdf2737e513b2fbe7b3fc20d2378fdddec91c0508226ff7438a0de8`。编译和审计原件在 `F:/qaplet-m3-build-work-20261201/out/sdk-3b80bd4/combined/supply/format-c/build.json`，SHA-256 为 `da31b502ba6223248f12fd255eda09205878118a9c515b7cc3a9540f5e1715fb`。

以下路径相对于 `F:/qaplet-m3-build-work-20261201/out/r30-format-c`。

| 证据 | SHA-256 |
| --- | --- |
| `linux-retry/lane.json` | `dd17f56b95616c1333dcd35dad7e030614e8515be6d8553e5ee751f72a5cb9e1` |
| `windows-final/lane.json` | `3d06d35402f62bb021c80fd03336ab6df1ef1c9065bd827457fb5a4a195ee9a7` |
| `file-only-replay/verified.json` | `7826035150fec304844de315871fa0ee6d481fcf1afa96b732b6768d4215e93b` |
| `r20-format-replay.json` | `fcf4fd7c8d148d41ac8863b5fdd0a0116d2e486974d5631f866ec50a84c7cd93` |
| `linux-final/lane.json` | `0e6ce8d54c39a30e96cc72c3400d9aecf97f52b47798f423db867ce10e98c1bf` |

独立矩阵回读使用只含文件的 ZIP 提取两端原始 lane，复现全部 22／19 项。改用另一管道模式、留下进程或借用未捕获版 fixture 的对照分别被拒绝。将现有 Windows 警告排空收据放到 POSIX 行仍为 `not_run`。第二十轮五个原生目标的历史原件分别重放 17 项通过，新增的五行仍为 `not_run`。本轮的 macOS 和 Linux ARM64 新用例待实跑。[第二十轮原件](validation-43-round20-verified.md)

首个已执行的 Linux lane 中，stop C Host 返回 0，但 UTC 采样在该用例由 `16:37:42.321552` 回退至 `16:37:40.891677`。严格回放保留 `Evidence interval is reversed`，随后同件在新目录复验通过。两次准备期间的 worktree 路径解析与审计工作目录拒绝也保存在证据根目录。

