# M3 当前供应平台验收

2026-11-29，Ubuntu 封存供应 `48b9423453335ac6f687aa8d0cb4355dc42f77ce`。SDK recipe 为 `0200bf380ec7864948fef9cd08d49735adbcc6c63ba782b28225487847222034`，SDK 集合为 `d38699c68653f45225f76893c393f8bfa84c40eeb2f2c9219022bfadeee6fef3`。CLI APE 为 `20a71b0c6e2ed08a50f528053bfdf028555edd6db01838cc6215479308f6d68c`，SDK ZIP 为 `86e33a935f66a7fc7b8a57d1d2cd30858046515953502e1fe87c149aa8829a06`。完整 [#42 搬迁交接](../../out/qaplet-m3/warning-relocated-48b9423/handoff.json) 与用于原始耐久采集的 [供应身份收据](../../out/qaplet-m3/warning-replay-48b9423/sdk-lineage.json) 绑定上述同一份字节。各原件沿用采集时的收据摘要。[修复和供应重验](validation-warning-repair.md)

独立 Standards／Spec 核对后，验证候选 `19ae8e2954ccbedfbe6c57e89744c37b9f327a45` 以 `4550e7d0fe3b83699e3dd558c8946371a0727e8c` 合入。Git 变更未触及冻结 SDK recipe 和消费者合同输入。最终读取器核对捕获文件的实际路径和物理身份、独立 Oracle 输入、进程标识、资源退役与同一单调时钟上的嵌套批次、相邻周期及采样，拒绝缺失的回收时间戳。Oracle 显式搬迁覆盖五个实际原版库文件。Nightly provider ZIP 的搬迁合同验证解析及摘要拒绝，当前实跑原件的复核使用供应记录原路径。报告同时记录 ZIP 原路径和解析路径。Ubuntu 合同完成 576 项，其中 327 项通过、249 项跳过，零失败。相关合同及保留原件见[主要审查材料与复核收据](../../out/qaplet-m3/reviews/continuation-20261129/43-45-46-1b95137/)及[供应 ZIP 定向复审](../../out/qaplet-m3/reviews/continuation-20261129/43-45-46-19ae8e2-provider/)。

## 第 43 票五原生矩阵

| 实际目标 | 通过 | 已记录非通过 | 必需项待计分 |
| --- | ---: | ---: | ---: |
| Ubuntu x64（WSL2） | 85 | 2 | 346 |
| Windows x64 | 84 | 2 | 348 |
| macOS x64 | 0 | 0 | 425 |
| macOS ARM64 | 0 | 0 | 425 |
| Linux ARM64 | 0 | 0 | 428 |

两端各独立完成 1,000 次生命周期和 100 次混合资源，均正常退出并通过物理退休验证。[Ubuntu 生命周期](../../out/qaplet-m3/48b9423-linux-matrix-lifecycle-1000/report.json) · [Ubuntu 混合](../../out/qaplet-m3/48b9423-linux-matrix-mixed-100/report.json) · [Windows 生命周期](../../out/qaplet-m3/48b9423-windows-matrix-lifecycle-1000/report.json) · [Windows 混合](../../out/qaplet-m3/48b9423-windows-matrix-mixed-100/report.json)

两端 warning 移除默认监听器的差异已修复。保留两端 CJS NUL 导出差异、Linux Promise constructor／文件关闭差异和 Windows 慢管道 Console 顺序差异。包外 C、真实终端／信号、child process 与原版应用另有实跑原件，部分专用报告仍需接入矩阵。三个原生目标没有实跑，Darwin 的宿主识别、加载与进程退休采样也待供件验证。第 43 票保持 `in_progress`。[当前 Oracle 矩阵复核](../../out/qaplet-m3/reviews/continuation-20261129/43-45-46-1b95137/native-current-oracle-1b95137.json) · [先前执行和适配范围](validation-43-native-platform-matrix.md)

## 第 44 票历史回归连续性

当前供应的历史普通 SDK／CLI 目录在 Ubuntu 和实际 ARM64 64 KiB 各通过 229 项。Windows 通过 228 项，另有一项可选 symlink 受权限阻断。Windows 的冻结模块身份在 C 盘 fixture 失败，按 SDK ZIP 的相同 151 项模块文件复制到 D 盘后定向复验通过。与历史目录同时执行的若干新增 M3 用例仍让普通总报告为 `fail`。其中 `--m3-execfile-*` 参数路由失败未计作功能已执行，首次 active-budget 结果及独立空闲复跑保留各自原件。[Ubuntu](../../out/qaplet-m3/44-legacy-native-48b9423/linux/report.json) · [Windows](../../out/qaplet-m3/44-legacy-native-48b9423/windows/report.json) · [Windows 模块身份定向重放](../../out/qaplet-m3/44-legacy-native-48b9423/windows-relocated-recheck/report.json) · [Windows runtime 定向重放](../../out/qaplet-m3/44-legacy-native-48b9423/windows-runtime-idle-recheck/report.json) · [实际 64 KiB](../../out/qaplet-m3/44-legacy-64k-48b9423/verified-legacy.json)

三端各通过 12 项包外 C 常规／受控混合用例，并各完成独立旧 C9 的 1,000 次生命周期和 100 次混合。M0 的 11 份 recipe 文件和 QuickJS 输入与既有 17 项探针供应逐字一致，沿用原件身份。当前 CLI 在实际 64 KiB 另通过十项真实旧模式信号用例，覆盖 SIGINT 和 SIGTERM 的 wait、execute、output、help 和 strong。两个 strong 路由复核已辨识的直接子进程退出及回收，整体内部清理字段保持 `null`。独立故障、TTY、受控 CLI 信号及 backend／ABI 的其余组和三个原生目标仍待验。第 44 票保持 `in_progress`。[M0 相同输入检查](../../out/qaplet-m3/44-legacy-special-48b9423/m0-identical-inputs.json) · [64 KiB 包外混合](../../out/qaplet-m3/44-legacy-64k-48b9423/verified-special-mixed.json) · [64 KiB C9](../../out/qaplet-m3/44-legacy-64k-48b9423/c9/verified.json) · [64 KiB 旧 CLI 信号](../../out/qaplet-m3/44-legacy-64k-48b9423/cli-signals/verified.json) · [旧供件和历史欠项](validation-44-continuity.md)

## 第 45 票实际 ARM64 64 KiB

Ubuntu 完整系统 QEMU 来宾为 `aarch64`、`6.8.0-147-generic-64k`。两个 API 各读出 65,536 字节，`smaps` 为 64 KiB。固定 SDK 的包外 C Host 在同一进程完成 1,000 次生命周期，耗时 1,317.469 秒。另一个进程完成 100 次混合资源，耗时 140.363 秒，实测 load、cancel、error 分布为 34／33／33。两组各有三个独立 warmup，固定基线为 6 FD、1 线程，每次验证应用完成及物理退休。[生命周期](../../out/qaplet-m3/reviews/continuation-20261129/43-45-46-19ae8e2-provider/final-48b9423-guest-single-lifecycle-19ae8e2.json) · [混合](../../out/qaplet-m3/reviews/continuation-20261129/43-45-46-19ae8e2-provider/final-48b9423-guest-mixed-19ae8e2.json)

同一供应通过 21 项原始 Node fixture 的同页 Oracle 差分和 SDK 通用公开接入，另有 29 项原版应用和 POSIX 后端用例，其中 28 项为产品／Oracle 配对、一项核对产品终端所有权、19 项 checkpoint 合同、八项包外混合合同及两项真实 SDK PTY 路由。范围涵盖模块、额度、强退出、活跃账本、迟到完成、资源复用、权限、终端恢复及 Commander／Clack。Oracle 以同页 ARM64 的独立来宾验证，独立 Python 观察器正文从签名 Ubuntu 包重新核对。第 45 票的实际 64 KiB 门槛已验收，第 43 票仍保有单独的 Linux ARM64 原生行。[公开差分](../../out/qaplet-m3/reviews/continuation-20261129/43-45-46-19ae8e2-provider/final-48b9423-differential-19ae8e2.json) · [POSIX／应用](../../out/qaplet-m3/48b9423-arm64-platform-product/verified-paired-1b95137.json) · [Checkpoint](../../out/qaplet-m3/48b9423-arm64-checkpoint-host/verified.json) · [混合](../../out/qaplet-m3/48b9423-arm64-mixed-host/verified.json) · [PTY](../../out/qaplet-m3/48b9423-arm64-tty-host/verified.json)

## 第 46 票 Linux／Windows 本地 Full 工作负载

| 工作负载 | Ubuntu x64（WSL2） | Windows x64 |
| --- | ---: | ---: |
| 10,000 次 Node 混合生命周期 | 1,273.745 秒 | 2,377.822 秒 |
| 同一 OPEN 应用的 120 轮 idle／load／cancel | 3,601.149 秒 | 3,600.391 秒 |

各端实测 2,400 个 OPEN 批次，另有六个 warmup 批次。原生等待样本覆盖全部 120 个 idle 窗口。同一未完成应用在 driver 之间保持一个有效保活令牌，最终自然完成、正常退出，并核对逐屏障资源及 native 回收。独立停止／失败／退出验证每端八项包外 C、三项 Oracle；清理验证 Ubuntu 四项、Windows 五项。受控五秒清理耗尽保留一个 native 操作及退出码 1，两端外部监督均未超时。Windows 解除同步管道后观察到完整退休和应用退出 17。[Ubuntu 读取器](../../out/qaplet-m3/reviews/continuation-20261129/43-45-46-1b95137/linux-reader.json) · [Windows 读取器](../../out/qaplet-m3/reviews/continuation-20261129/43-45-46-1b95137/windows-reader.json) · [独立终止和清理](../../out/qaplet-m3/warning-boundaries-46-48b9423/selection.json)

第 46 票的本地工作负载已验收，Cross／Full CI 没有执行。累计接收第 01–42、45、46 共 44 票的声明范围。第 47 票仍依赖 43 和 44，第 48 票仍依赖 47，正式 M3 和发布门槛仍待验。
