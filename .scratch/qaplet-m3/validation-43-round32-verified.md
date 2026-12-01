# M3 第 43 票 · 第三十二轮 GitHub 验收

2026-12-02，五个平台独立回读均通过已接入的合同、1,000 次 Node 生命周期和 100 次混合资源测试。四个平台使用首轮原件。macOS ARM64 首轮在排队阶段取消，重试从同一供件执行并成功，两个尝试的身份均保留。

- 公开源码 `9127de467c2474fd472ef6fba95d60894b256a79`。[GitHub Actions](https://github.com/moorefu/qaplet/actions/runs/46709385993)
- 八份原始 ZIP 独立回读摘要 `d762fc37edc6e0b3485ed698a9c900ca4aa7adce3e0dcac51ea21f706f6b1792`。[归档矩阵](F:/qaplet-m3-build-work-20261201/archive-replay-46709385993/archive-provider-summary.json)
- 同提交实际 ARM64 来宾的 65,536 字节页和 241 项必需用例独立复核通过。[来宾原件与回读](F:/qaplet-m3-build-work-20261201/m0-guest-only-replay-46709386281/verified.json)

| 目标 | 独立确认通过 | 必需用例待运行 | 未通过 |
| --- | ---: | ---: | ---: |
| `linux-x64` | 351 | 81 | 0 |
| `linux-arm64` | 348 | 79 | 0 |
| `win-x64` | 346 | 85 | 0 |
| `darwin-x64` | 346 | 78 | 0 |
| `darwin-arm64` | 346 | 78 | 0 |

正式矩阵仍为 `incomplete`，第 43 票继续为 `in_progress`。Windows-only canonical close 与 POSIX pipe warning drain 的原始受控后端适用性已分别绑定。
