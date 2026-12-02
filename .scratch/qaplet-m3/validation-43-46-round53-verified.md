# 第 53 轮 M3 验收原件

2026-12-02，固定产品源码 `bd96f970e28769aaca0813ca17aa48c1a16edb81`，Ubuntu SDK 配方 SHA-256 为 `010c56964767dadb32f3d072d80d93da649be76ca29ba3b5b6158311855ea6fe`。GitHub 首轮 16 个原始 ZIP 的摘要、长度及成员均已核对。读回覆盖 Ubuntu 供件的 1,232 项配方、958 个 SDK 成员、五个经签名验证的 Node 原件及对应 npm 和 TypeScript 输入。[M3 GitHub 作业](https://github.com/moorefu/qaplet/actions/runs/46859268583) · [原件和实际 64 KiB 用例回执](F:/qaplet-m3-build-work-20261201/out/r53-strict-actual64k-cases-bd96f970/verified.json)

## 第 43 票

| 原生目标 | 通过合同 | 非通过 | 待运行 | 实际生命周期和混合循环 |
| --- | ---: | ---: | ---: | --- |
| Linux x64 | 431 | 1 | 0 | 1,000 和 100 均通过 |
| Windows x64 | 430 | 1 | 0 | 1,000 和 100 均通过 |
| Linux ARM64 | 427 | 0 | 0 | 1,000 和 100 均通过 |
| macOS x64 | 412 | 2 | 8 | 1,000 和 100 均通过 |
| macOS ARM64 | 412 | 2 | 8 | 1,000 和 100 均通过 |

Linux ARM64 通过 Commander Host 的栈预算用例。两种 x64 主机的 `20-unsettled-custom` 原件保留 `comparison=mismatch`、`execution=fail` 与 `parity=false`。Qaplet 与固定 Node 同为有符号应用结果 −1，同平台 OS 退出值相同。Qaplet stderr 为 `qaplet: UNSETTLED_ENTRY`，固定 Node stderr 为空。[Linux x64 回读](F:/qaplet-m3-build-work-20261201/archive-replay-46859268583/linux-x64/independent-summary.json) · [Windows x64 回读](F:/qaplet-m3-build-work-20261201/archive-replay-46859268583/win-x64/independent-summary.json)

两个 macOS 的成功与长等待 Clack 用例在产品和 Oracle 两端都留下了准确的 41 字节配置。Clack、TTY 和 Readline 的监督器在应用退出后对原 PTY 回读时收到 `ENOTTY`。相关失败和后续未运行的用例保持原结果。[Intel 原始日志](F:/qaplet-m3-build-work-20261201/actions-46859268583/r53-darwin-x64-job-143388903347.log) · [Apple Silicon 原始日志](F:/qaplet-m3-build-work-20261201/actions-46859268583/r53-darwin-arm64-job-143388903423.log) · [Apple XNU 会话退出处理](https://github.com/apple-oss-distributions/xnu/blob/xnu-11215.81.4/bsd/kern/kern_exit.c#L2071-L2118)

两个 macOS 的已签名 Node 在独立根内执行探针及 `--version` 时均以 `SIGKILL` 结束，stdout 与 stderr 均为空。相同的复制 Node 在根外正常输出 `v24.21.0`。根内的两个应用合同均未启动，保留 `not_run`。本轮保留了 cache 的实际所有者、保护标志和系统日志。[原件定位记录](F:/qaplet-m3-build-work-20261201/out/m3-r53-darwin-owned-root-exploration/evidence.md)

独立 Useful CLI 本地回读通过。Commander 在 Ubuntu x64 与 Windows x64 各通过 12 项，Clack 在 Ubuntu PTY 通过 9 项、Windows Console 通过 8 项。回执保留负向场景。聚合读取器的 Useful CLI 仍为 `not_evaluated`。[本地回读原件](F:/qaplet-m3-build-work-20261201/out/r53-local-useful-cli-readback/verified.json)

## 第 44 票

五个原生目标各完成 229 项旧 SDK 和 14 项公开示例，三种适用目标的 C9 各完成 1,000 次生命周期和 100 次混合。M0 首轮缺 Apple Silicon 原件，重跑补齐后 GitHub 的启动矩阵、完整 Core 和总门禁均通过。独立回读核对了第二次官方原件中的六个 Core 目标、235 项、13 个原始 transport、241 项 64 KiB 来宾 SDK，以及五个原生 SDK。历史 M2 正式欠项仍保持原判定。[M0 GitHub 重跑](https://github.com/moorefu/qaplet/actions/runs/46859268748/attempts/2) · [M0 官方重跑原件回读](F:/qaplet-m3-build-work-20261201/m0-native-replay-46859268748/attempt2-official-replay/verified.json) · [旧 SDK 和 C9 回执](F:/qaplet-m3-build-work-20261201/archive-replay-46859268583/m3-legacy-continuity-verified.json)

## 第 45 票

实际 Linux AArch64 完整系统 QEMU 来宾内，两项页大小 API 均为 65,536 字节，`smaps` 为 64 KiB。九条路线均正常结束。单进程 1,000 次生命周期用时 1,179.763 秒，100 次混合用时 164.046 秒。两条耐久路线完成三个 warmup，稳定为 6 个 FD、1 个线程。通过 28 项公开合同、19 个 checkpoint、8 项混合 C、2 项 SDK TTY、21 项签名 Node 差分及 29 组实际平台案例。拒绝四种改动原件的负向选择。[实际 64 KiB 验收索引](F:/qaplet-m3-build-work-20261201/m3-r53-actual64k-bd96f97/validation-index.json)

## 第 46 票

| 本地目标 | 10,000 次混合 | 120 轮持续 OPEN | 原生进程和采样器 |
| --- | ---: | ---: | --- |
| Ubuntu x64 | 1,007.462 秒 | 3,601.227 秒 | 均自然以 0 退出 |
| Windows x64 | 2,008.991 秒 | 3,601.139 秒 | 均自然以 0 退出 |

两端均以同一 Ubuntu 供件进行实跑。记录保留 warmup、进度、原生与采样进程状态、资源基线、退役屏障、超时和外部终止状态。Windows 与 Ubuntu 两个独立回读均通过。[四项长测回执](F:/qaplet-m3-build-work-20261201/out/local-full-bd96f970-46859268583/verified-local-full-summary.json) · [供件绑定回读](F:/qaplet-m3-build-work-20261201/out/r53-strict-endurance-bd96f970/verified.json)

第 43 票和第 47 票继续进行，第 48 票仍等待正式全范围证据。上述成绩沿用本页固定产品身份，正式 M3 为 `incomplete`。
