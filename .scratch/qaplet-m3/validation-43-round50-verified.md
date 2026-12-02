# 第 43 票第 50 轮原件复核

2026-12-02，GitHub M3 第 50 轮和 M0 同一提交均已运行。五台原生宿主均完成至少 1,000 次生命周期和 100 次混合周期。第 43 票继续为 `in_progress`，严格矩阵结论为 `incomplete`。 [M3 运行](https://github.com/moorefu/qaplet/actions/runs/46790343152) · [M0 运行](https://github.com/moorefu/qaplet/actions/runs/46790343220)

| 原生目标 | 通过 | 未运行 | 未通过 | 生命周期／混合 |
| --- | ---: | ---: | ---: | ---: |
| Linux x64 | 408 | 24 | 0 | 1,000／100 |
| Windows x64 | 400 | 31 | 0 | 1,000／100 |
| Linux ARM64 | 394 | 32 | 1 | 1,000／100 |
| macOS x64 | 388 | 33 | 1 | 1,000／100 |
| macOS ARM64 | 388 | 33 | 1 | 1,000／100 |

原始 source 为 `f51280e0ef6db2e5b0b1474fa3ce5ff519d75296`，recipe 为 `def0e41d05920a3b5eedb0b3b27f31f585196f919fcdfa2ccfc8a29abb705bf6`。逐一复核同一 run 和 attempt 的九份提供者 ZIP、签名 Node 的选择和退出记录、SDK 与 1,230 个配方输入、五次独立原生读取及工作负载收据。复核报告 SHA-256 为 `67df25599143faa0edfa233e1d1f8bd3eb2b2a2aa5cdecf8be007391f991ecbd`。 [原件目录和矩阵](F:/qaplet-m3-build-work-20261201/archive-replay-46790343152/archive-provider-recheck.json) · [Ubuntu 供件复核](F:/qaplet-m3-build-work-20261201/archive-replay-46790343152/verified-provider-supply.json)

两台 ARM64 的 `05-sdk-listeners` 均在 `gc` 模式报告公开的 `QAPLET_JS_EXCEPTION`，标准错误摘要相同。复现确认普通分配路径在累积循环对象时触及监听器限额。macOS ARM64 的搬迁用例通过。Intel Mac `18-active-execution` 的三条 `execution-c` 命令正常退出，旧读取规则要求最后一次存活采样达到 30.8 秒，本次采样为 30.775 秒，进程在 31.218 秒前退出。原轮保留未通过，后续候选以声明的 30 秒和原始采样重新校验。 [Linux ARM64 原因](F:/qaplet-m3-build-work-20261201/actions-46790343152/diagnose-linux-arm64-event-gc.json) · [macOS ARM64 原因和搬迁](F:/qaplet-m3-build-work-20261201/actions-46790343152/diagnose-darwin-arm64-event-gc-and-relocation.json) · [Intel Mac 采样](F:/qaplet-m3-build-work-20261201/actions-46790343152/diagnose-darwin-x64-execution-control.json)

同提交的 M0 实际 65,536 字节页 ARM64 来宾通过 241 项。独立 Full Core 回读使用 13 份嵌套 ZIP，确认六目标 235 项和七个要求作业成功。此次结论保留 64 KiB 来宾、旧阶段回归和原生 M3 矩阵各自的执行范围。 [64 KiB 原件复核](F:/qaplet-m3-build-work-20261201/m0-native-replay-46790343220/verified.json) · [Full Core 回读](F:/qaplet-m3-build-work-20261201/m0-native-replay-46790343220/full-core-independently-replayed.json)
