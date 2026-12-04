# M3 第十二轮 GitHub 原件复核

2026-12-01 的 M3 作业在 `codex/m3-acceptance` 对 `ba7d2494e1403df6a578eea69af0f4fa05dc0694` 运行，首次执行成功。Ubuntu 生产者、签名 Node 输入、npm 输入和五份原生 ZIP 共八份原件均按 GitHub provider 的大小和 SHA-256 校验，之后用固定提交的读取器独立回放。 [GitHub 运行](https://github.com/moorefu/qaplet/actions/runs/46593263817)

Ubuntu 供应 artifact `15460935726` 的 recipe 为 `58f98f3953fbeeffb7919aa32d6c9f0cd67ab90414701d7616900cf81f50788c`，SDK 集合为 `d81828eb0f82f2d75d3d4a1468f299772de2a38c523889b6979d6c85dfefad40`，实际 SDK ZIP 为 `039bf80c012c88ebe3b4f94e44675bcf118b3d9e1369a4495364c75e4eb51966`。

| 原生目标 | Artifact ID | 通过 | 失败 | 必需待跑 |
| --- | ---: | ---: | ---: | ---: |
| Linux x64 | 15460279255 | 221 | 0 | 212 |
| Linux ARM64 | 15460872597 | 220 | 0 | 208 |
| Windows x64 | 15459689234 | 218 | 0 | 216 |
| macOS Intel | 15462151408 | 218 | 0 | 207 |
| macOS ARM64 | 15460899134 | 218 | 0 | 207 |

五个平台分别通过 1,000 次生命周期与 100 次混合场景。每个平台的三组包外 C 原件各回放通过普通检查点 17 项、Path/URL 5 项、模块格式 12 项，检查点另外保留 4 项通过的受控结果。新增的 26 项普通用例包括 Path/URL 和模块格式 C 17 项、签名 Node 文件系统 6 项和性能 3 项。文件系统与性能差分要求两侧各自提供整数退出码及有效的带时区时间区间。五个平台的 Commander 各 12 项通过。Clack 实际终端原件分别回放通过 Linux x64 9 项、Windows x64 8 项。

Intel Mac 的 `12-long-query` 原始报告记录 Qaplet 退出 0，记录起止间隔为 4.344595 秒。固定 Node 退出 0，记录间隔为 0.227565 秒。该同一用例在第十轮的超时记录继续按原提交保存。

原件目录为 `E:/qaplet-m3-build-work-20261129/actions-46593263817`。独立回放目录为 `E:/qaplet-m3-build-work-20261129/archive-replay-46593263817`。其中 `archive-replay-summary.json` 的 SHA-256 为 `8e87dad1612a9c179824172a16004a3e2b9f2e69e0ce6bc2f37db00f0ee00307`，`commander-originals-replay.json` 的 SHA-256 为 `9ea53496e5e44a682bc0f290c9275d228f3fa2af21ad77c252d3059adaabf327`。当前矩阵状态为 `ci-partial`，第 43 票仍在验收。
