# 第 52 轮回归连续性与 ARM64 64 KiB 验收

2026-12-02，固定产品提交 `e0791fc69dedf1f173ed6804a6756c9c09a79b09`，SDK 配方 `893fe21061ac391ca065dffa4c1fb0c8ebdf158acb6b7862c5f05c8d3f3458b8`。M0 与 M3 的 Ubuntu 供应各自保留独立包与消费者身份。[M0 原始作业](https://github.com/moorefu/qaplet/actions/runs/46827333778) · [M3 原始作业](https://github.com/moorefu/qaplet/actions/runs/46827333798)

M0 Full、五目标原生 SDK 和最终门槛均通过。Windows 原生 SDK 的 240 项全部通过，上一轮失败的子进程回收用例退出 0，空 stderr 与实际资源退休标记已逐字节核对。实际 ARM64 64 KiB SDK 的 241 项和 Full Core 的六个目标、235 项及 13 份内层归档也通过了独立回放。[Windows 回读](F:/qaplet-m3-build-work-20261201/actions-46827333778/verified-windows-child-admission.json) · [实际 64 KiB SDK](F:/qaplet-m3-build-work-20261201/m0-native-replay-46827333778/verified.json) · [Full Core](F:/qaplet-m3-build-work-20261201/m0-native-replay-46827333778/full-core-independently-replayed.json)

M3 使用第 52 轮相同的 Ubuntu 供件。SDK ZIP 的 SHA-256 为 `c8b125b17aefd969c317d93ba11e2ec1d52471936c7bdf00d6b2bd92448a3fae`。回读核对 1,232 个 Git 配方文件、包内 958 个成员，以及原签名 Node、npm 和 TypeScript 档案。[供应校验](F:/qaplet-m3-build-work-20261201/archive-replay-46827333798/verified-provider-supply.json)

来自这份 M3 供应的五目标旧 SDK 各通过 229 项，全部读回原始 stdout、stderr 和退出状态。Linux x64、Windows x64、Linux ARM64 的原 C9 各通过 1,000 次生命周期和 100 次混合，Windows 的原始 Console 记录也通过既有物理回收断言。旧宿主混合测试的原始等待请求均为 `[0,5,5]` 毫秒，保留未退休执行者的负向场景。[M3 旧 SDK 和 C9 回读](F:/qaplet-m3-build-work-20261201/archive-replay-46827333798/m3-legacy-continuity-verified.json)

M3 的完整系统 QEMU 来宾使用锁定的 ARM64 内核 `6.8.0-147-generic-64k`。两个页大小 API 均为 65,536，`smaps` 核对为 64 KiB。单进程实际完成 1,000 次生命周期，用时 1,242.401 秒。独立混合进程完成 100 次，用时 150.982 秒。两组独立热身后均固定为 6 个文件描述符和 1 个线程，最终退出及资源退休已回读。[生命周期](F:/qaplet-m3-build-work-20261201/m3-r52-actual64k-e0791fc/single-lifecycle/verified.json) · [混合资源](F:/qaplet-m3-build-work-20261201/m3-r52-actual64k-e0791fc/mixed/verified.json)

同份 SDK 的公开 CLI 和包外 C、19 项检查点、8 项混合资源、两种真实终端及 21 项原版 Node 同夹具均通过。实际后端通过 12 项原版 Commander、9 项 Clack、6 项 PTY／信号和 2 项权限合同。两份早期应用运行在导入宿主模块时失败，原始报告已保留。仅修订来宾观察器的输入后，以原 SDK、原 Node 和原 npm 制品重跑通过。丢失或改写日志、超时、外部强杀四种反例均被拒绝。[验证索引](F:/qaplet-m3-build-work-20261201/m3-r52-actual64k-e0791fc/validation-index.json) · [观察器补丁](F:/qaplet-m3-build-work-20261201/m3-r52-actual64k-e0791fc/platform-reader-fix.patch)

本轮结论分别覆盖 #44 回归连续性和 #45 实际 64 KiB 补充验收。#43 五原生、#46 长测和正式结案继续使用各自的验收范围。
