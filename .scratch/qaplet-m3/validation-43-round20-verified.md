# 第 43 票 · 第二十轮五原生验收原件复核

2026-12-01，源码 `c2c8543fece898ccc2a66110ab65df0c2c655b39` 的五个 GitHub 原生目标全部通过当前接入的验收，各完成 1,000 次生命周期和 100 次混合资源。八份原始 ZIP 的 SHA-256 和长度均与 GitHub 登记一致。独立回读使用精确源快照和锁定的 Node、npm 原件。[GitHub 运行](https://github.com/moorefu/qaplet/actions/runs/46656610220)

| 原生目标 | 已通过 | 失败或差异 | 必需项待跑 | 原生制品 ID |
| --- | ---: | ---: | ---: | ---: |
| Linux x64 | 294 | 0 | 139 | 15494191540 |
| Linux ARM64 | 291 | 0 | 137 | 15493501567 |
| Windows x64 | 291 | 0 | 143 | 15492707853 |
| macOS Intel | 289 | 0 | 136 | 15494327383 |
| macOS ARM64 | 289 | 0 | 136 | 15495310682 |

本轮新增的模块格式包外 C 五项全部在各宿主通过，包括候选关闭、入口 URL、警告字节、警告抛错和警告排空。全部宿主通过现有的 `13-c-arguments` 参数及恢复用例。Intel Mac 对相同的 32 KiB 参数夹具实际返回 0，耗时 2.208333 秒，stderr 为空。第十六轮 Intel 两次实际失败和各自原件继续留存。[Intel Mac 作业](https://github.com/moorefu/qaplet/actions/runs/46656610220/job/142676580862)

Ubuntu 供应制品 ID `15492474657`。配方 SHA-256 `46af470acb668ec4ac2bbe3316e34905187ccee810a4839e278cc2f9197c16c4`，SDK `382ca9b1406c950d71ae608fc9b59cd2bdbb0d29347af54bccf2c5244c2ab126`，ZIP `22aa6274fe8d6532034521daaf50ad9be9639d0a3e3fe39a43a24660ec62c470`，CLI `123f3074808bf1f902ea46b540bfeba8cccfcbdc18167b56562c1c1790451825`。Node 输入制品 ID `15491554889`，npm 输入制品 ID `15491564940`。

原件目录 `E:/qaplet-m3-build-work-20261129/actions-46656610220`。独立回读目录 `E:/qaplet-m3-build-work-20261129/archive-replay-46656610220`。绑定八份 ZIP 和各宿主收据的 `archive-provider-summary.json` 的 SHA-256 为 `4397fa4559bf8ed397b19588b6e43c867356cb2e200dc919ba7a383a9b13da68`。第 43 票继续为 `in_progress`，第 47、48 票依赖完整矩阵。

同提交的 M0 Full 已通过。Windows 上独立读取 Full、required gate、SDK 和 ARM64 来宾原件，重新导入实测页大小为 65,536 字节的来宾输出，241 项必需用例全部通过。M0 Core 官方报告覆盖 235 项用例、6 个目标。回读摘要 `E:/qaplet-m3-build-work-20261129/m0-native-replay-46656610050/verified.json` 的 SHA-256 为 `669d85d79a1e7b2c7a24114bdc4eab05b1e563535e55e97a27c5fc6300dccf65`。[GitHub M0 Full](https://github.com/moorefu/qaplet/actions/runs/46656610050)
