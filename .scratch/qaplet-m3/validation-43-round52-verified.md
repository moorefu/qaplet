# 第 52 轮五原生合同回放

2026-12-02，独立重放源码 `e0791fc69dedf1f173ed6804a6756c9c09a79b09` 的五个原生目标。第 52 轮同一次 GitHub attempt 的 16 份原 ZIP 已保存。每份 ZIP 的名称、作业、字节数和 SHA-256 均与 GitHub 目录核对。回放对每个目标分别解析供应及实际运行原件。[GitHub 原始作业](https://github.com/moorefu/qaplet/actions/runs/46827333798) · [归档及回放汇总](F:/qaplet-m3-build-work-20261201/archive-replay-46827333798/archive-provider-recheck.json)

| 原生目标 | 合同通过 | 未运行或缺原件 | 已运行未通过 | 生命周期 | 混合资源 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Linux x64 | 431 | 0 | 1 | 1,000 | 100 |
| Windows x64 | 430 | 0 | 1 | 1,000 | 100 |
| Linux ARM64 | 426 | 0 | 1 | 1,000 | 100 |
| macOS x64 | 290 | 132 | 0 | 1,000 | 100 |
| macOS ARM64 | 289 | 132 | 1 | 1,000 | 100 |

两种 x64 主机复现 `20-unsettled-custom` 的已登记差异。Qaplet 与固定 Node 的有符号应用结果均为 −1，同平台实际 OS 退出值相同。Qaplet stderr 包含 `UNSETTLED_ENTRY`，固定 Node stderr 为空。回放保留 `comparison=mismatch`、`execution=fail` 与 `parity=false`。[Linux x64 回放](F:/qaplet-m3-build-work-20261201/archive-replay-46827333798/linux-x64/independent-summary.json) · [Windows x64 回放](F:/qaplet-m3-build-work-20261201/archive-replay-46827333798/win-x64/independent-summary.json)

两种原生 ARM64 的 Commander Host `stack-fit` 和 `stack-heap` 均在 `qaplet_create_m3` 退出 1。共同出错点是原来 8 MiB 的初始化预算，stdout 为空。Linux ARM64 原 SDK 的实际 4 KiB 来宾诊断测得引擎初始化峰值为 8,810,432 字节。提高测试初始预算及验证堆栈压力的候选测试另行记录。[Linux ARM64 回放](F:/qaplet-m3-build-work-20261201/archive-replay-46827333798/linux-arm64/independent-summary.json) · [预算诊断](F:/qaplet-m3-build-work-20261201/archive-replay-46827333798/diagnostic-commander-init-caps-v2/guest.json) · [macOS ARM64 回放](F:/qaplet-m3-build-work-20261201/archive-replay-46827333798/darwin-arm64/independent-summary.json)

两个 macOS 作业达到作业时限时位于第一个原生 TTY 用例，保留同一次作业上传的主 ZIP 和独立 Node ZIP。前序 CommonJS 根目录探针中的原版 Node 以 −9 结束，stdout 和 stderr 均为空。原版 Clack 终端观察器超过 72 秒，未生成完整报告。ARM64 产品一侧留下的配置把 bracketed-paste 控制序列的一部分存进 label。TTY 归档中留有第一个用例的夹具，后续作业步骤跳过。[macOS x64 回放](F:/qaplet-m3-build-work-20261201/archive-replay-46827333798/darwin-x64/independent-summary.json) · [macOS x64 作业日志](F:/qaplet-m3-build-work-20261201/actions-46827333798/r52-darwin-job-143278630497.log) · [macOS ARM64 作业日志](F:/qaplet-m3-build-work-20261201/actions-46827333798/r52-darwin-job-143278630487.log)

五目标的两组生命周期工作负载均达到各自次数并通过回读。第 43 票执行状态为 `in_progress`，五原生正式验收仍有上表的缺项和未通过项。第 52 轮实际 64 KiB 与 Linux、Windows 本地 Full 各自保留同一源码的独立原件。
