# M3 第 43 票 · 第三十五轮 GitHub 验收

五个平台独立回读均通过本轮接入的合同、1,000 次 Node 生命周期和 100 次混合资源测试。macOS ARM64 首次排队取消，定向重跑消费同一份 Ubuntu 供件并通过。两次尝试的原始身份均保留。

- 固定源码 19052016d172e49313a62851719e93387181d129。[M3 GitHub Actions](https://github.com/moorefu/qaplet/actions/runs/46718903444)
- 八份原始 ZIP 独立回读摘要 fee3b94418b4630b922ae563454ad494f6aa105979e836545e2791fa3928218c。[归档矩阵](F:/qaplet-m3-build-work-20261201/archive-replay-46718903444/archive-provider-summary.json)
- 同提交 M0 Full 门禁及实际 ARM64 来宾通过。独立原件读取确认 65,536 字节页和 241 项 SDK 合同。[M0 GitHub Actions](https://github.com/moorefu/qaplet/actions/runs/46718903643) · [64 KiB 原件与回读](F:/qaplet-m3-build-work-20261201/m0-native-replay-46718903643/verified.json)

| 目标 | 首次或重跑 | 独立确认通过 | 必需用例待运行 | 未通过 |
| --- | ---: | ---: | ---: | ---: |
| linux-x64 | 1 | 366 | 66 | 0 |
| linux-arm64 | 1 | 363 | 64 | 0 |
| win-x64 | 1 | 360 | 71 | 0 |
| darwin-x64 | 1 | 356 | 68 | 0 |
| darwin-arm64 | 2 | 356 | 68 | 0 |

本轮新增包外 C 执行控制、同步文件和目录原生检查。Linux 各新增 15 项，Windows 新增 14 项，两种 macOS 各新增 10 项。固定 Node 的四项 macOS 同步文件差分由下一轮源码启动实跑。

正式矩阵为 incomplete，第 43 票继续为 in_progress。
