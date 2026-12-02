# 第 52 轮 Linux 与 Windows 本地 Full 长测

2026-12-02，Ubuntu WSL2 x64 与原生 Windows x64 消费同一份第 52 轮 Ubuntu 供应。产品提交为 `e0791fc69dedf1f173ed6804a6756c9c09a79b09`，SDK 配方为 `893fe21061ac391ca065dffa4c1fb0c8ebdf158acb6b7862c5f05c8d3f3458b8`，SDK 内容标识为 `ff0f48f12445c59caf807808407ef4595a93eea91a463283cb8d654d15843efd`。[GitHub 供应作业](https://github.com/moorefu/qaplet/actions/runs/46827333798)

| 主机 | 混合生命周期 | 单应用 OPEN 长测 | 固定资源基线 |
| --- | --- | --- | --- |
| Ubuntu WSL2 x64 | 10,000 次，1,161.705 秒 | 3,614.630 秒，120 轮，2,391 个测量批次 | 6 个文件描述符，1 个线程 |
| Windows x64 | 10,000 次，2,211.362 秒 | 3,603.054 秒，120 轮，2,376 个测量批次 | 139 个句柄，7 个线程 |

两份混合负载分别进行三次独立预热。每端的 OPEN 长测在同一个应用内交替执行 idle/load/cancel，每轮 idle 都采到了原生 owner 等待样本。四组负载均正常退出，原生采样器退出码均为 0。原始报告记录实际回收，运行无外部超时或强制终止。[Ubuntu 混合原件](F:/qaplet-m3-build-work-20261201/out/local-full-e0791fc-46827333798/full-mixed-linux-x64/run/report.json) · [Windows 混合原件](F:/qaplet-m3-build-work-20261201/out/local-full-e0791fc-46827333798/full-mixed-win-x64/run/report.json) · [Ubuntu OPEN 原件](F:/qaplet-m3-build-work-20261201/out/local-full-e0791fc-46827333798/soak-linux-x64/run/report.json) · [Windows OPEN 原件](F:/qaplet-m3-build-work-20261201/out/local-full-e0791fc-46827333798/soak-win-x64/run/report.json)

Ubuntu 和 Windows 分别通过 `verify-local-full` 读回全部四份原件，结果一致。供应 lineage 的 SHA-256 为 `5f25ad8c71e59f284adc511973e32ab3e762ca14d33725e4d8b046a0e9ce499c`，Ubuntu endurance producer 的 SHA-256 为 `db083e961201ba7a08e157f2434861c88f5520321f5e126938a18ee337fb23ab`。[Ubuntu 回读](F:/qaplet-m3-build-work-20261201/out/local-full-e0791fc-46827333798/verified-local-full-from-ubuntu.json) · [Windows 回读](F:/qaplet-m3-build-work-20261201/out/local-full-e0791fc-46827333798/verified-local-full-from-windows.json)

本记录确认 `e0791fc` 的 #46 本地 Full 刷新，`formal_ci` 为 `null`。五原生平台工作负载、实际 ARM64 64 KiB 和正式结案在各自的验证记录中判定。
