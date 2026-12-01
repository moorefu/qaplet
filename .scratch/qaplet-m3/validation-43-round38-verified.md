# M3 第 43 票 · 第三十八轮 macOS 同步文件验收

固定源码 9b0b7a8596f52f964fa448b4afe211c79fc0ec04。五个宿主独立回读八份 GitHub 原始 ZIP，各通过 1,000 次 Node 生命周期和 100 次混合资源测试。[GitHub Actions](https://github.com/moorefu/qaplet/actions/runs/46726515973)

| 目标 | 通过 | 必需用例待运行 | 未通过 |
| --- | ---: | ---: | ---: |
| linux-x64 | 366 | 66 | 0 |
| linux-arm64 | 363 | 64 | 0 |
| win-x64 | 360 | 71 | 0 |
| darwin-x64 | 358 | 64 | 2 |
| darwin-arm64 | 358 | 64 | 2 |

两个 macOS 目标实际通过 26-sync-files 和 26-spans。26-numeric-flags 上固定 Node v24.21.0 退出 0，Qaplet code=7 且文件效果不同。26-options 两边的显式偏移写入均覆盖开头字节，同时命中夹具的末字节断言。该案两端各产出相同的 10 个文件字节 784234d806df42002100。

两端失败与其他原件均按原提交保留。回读摘要 SHA-256 36c39b00c61325fb50b104cc466211be30b8543cfcd3739079ce77e646efdc1e。[五平台原件与差异](F:/qaplet-m3-build-work-20261201/archive-replay-46726515973/archive-provider-summary.json)

正式 M3 为 incomplete，第 43 票继续为 in_progress。
