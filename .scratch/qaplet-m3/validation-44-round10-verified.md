# 第 44 票第十轮固定供应验收

第 44 票的适用旧阶段回归在固定源码 `0536911b22db640e94475d98190ad045aa94a32a` 上通过。第 42 票的原始移交、第八轮、九轮与本轮分别保留各自的运行身份。[第 42 票移交](validation-42-merge.md) · [第八轮](validation-44-round8-verified.md) · [第九轮](validation-44-round9-verified.md)

| Ubuntu 供应 | 配方 SHA-256 | SDK 组件集合 SHA-256 | SDK 发布 ZIP SHA-256 |
| --- | --- | --- | --- |
| [M0 原件](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15453182795) | `25548d9b66799830edfaf2b77b630a767680d87e6d4246c87c0684dcfef2e865` | `43f1297175942661f946b3b8e4d5b0a5d488c3e551dedcf0ef5ac968df4008b5` | `df9f1a7367b22b23cc49b5e278b3546a5e4d9b2cd8bfe698735482522f0bc1c9` |
| [M3 原件](https://github.com/moorefu/qaplet/actions/runs/46576717492/artifacts/15451339702) | 同上 | `c96f1c80079a2b4cc727c115015a3be2853a043ed5253a080f0b2cfc3fc9b812` | `e15054efa5accc9e556589ab426e1d642d0bcdfb166e7e2c9916a02eaa6de1d9` |

两套供应均固定 QuickJS 上游 `2833510432045f72915919cef680ba59e5153b16`、Git tree `b2763aa1a9395672adc131322f17d7fad7383053` 和引擎身份 `1b477383aa059dd9356fa3f8fa362011f3aa9bf8a5bb93ee05160d72de91af77`。输入锁 SHA-256 为 `8aeae3c89f7c314b7149da4af5d538739cd887af4f53974033156123cc43bec0`，保留具名的 `0014-module-export-atoms.patch`（SHA-256 `2004b0be83b836a629a2097f79b3232c3069a63ed7ec9e5f306f491ac8cab52d`）及其完整含 NUL 导出键的反例。[第十轮 QuickJS 输入锁](https://github.com/moorefu/qaplet/blob/0536911b22db640e94475d98190ad045aa94a32a/third_party/quickjs/source.lock.json)

两套 SDK 组件中只有 `sdk/manifest.json` 摘要不同，公开头、双架构静态库、声明、CLI 和两个示例 APE 的摘要各自匹配。四个 APE 中的公开合同消费者 `qaplet-host` 有两个独立构建字节身份。M0 为 `ba639f4bdc2f0c79bc571cf6ccb7dac3a6b166cad8d4fcc2fdfe51e1621a2dca`，M3 为 `43f40eaed6dc4306b8de9cca8cdfb46b461a65c0e3fe5c66579542aac3752c3d`。五原生分别验证两者。实际 64 KiB 运行绑定 M0 供应及其 APE。

| 实际宿主 | M0 SDK 必需项 | 独立 M2 waker / stdio / 进程 / TTY | M3 旧模式必需项 |
| --- | --- | --- | --- |
| Linux x64 | [241/241](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15454126168) | [19/19、19/19、13/13、19/19](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15452953708) | [229/229 和 C9](https://github.com/moorefu/qaplet/actions/runs/46576717492/artifacts/15452998422) |
| Windows x64 | [239/239](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15454285292) | [19/19、19/19、18/18、21/21](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15452873360) | [228/228 和 C9](https://github.com/moorefu/qaplet/actions/runs/46576717492/artifacts/15453487103) |
| macOS x64 | [241/241](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15453967666) | [19/19、19/19、13/13、19/19](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15453743136) | [229/229](https://github.com/moorefu/qaplet/actions/runs/46576717492/artifacts/15454310816) |
| macOS ARM64 | [241/241](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15453732714) | [19/19、19/19、13/13、19/19](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15452974350) | [229/229](https://github.com/moorefu/qaplet/actions/runs/46576717492/artifacts/15453737578) |
| Linux ARM64 | [241/241](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15454111198) | [19/19、19/19、13/13、19/19](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15453332919) | [229/229 和 C9](https://github.com/moorefu/qaplet/actions/runs/46576717492/artifacts/15452793001) |
| 实际 Linux ARM64 64 KiB | [241/241](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15454488878) | [19/19、19/19、13/13、19/19](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15454488878) | 第 45 票独立记录 M3 来宾和原件范围 |

十份原生 SDK 报告各有 1,000 次实跑生命周期，Windows 两套供应均另有一项可选 symlink 通过。第八轮清单点名的 26 项公开旧测试在十份原件均通过，覆盖冻结头和 ESM、ABI 短结构和数值、重复求值、累计等待期限、owner/重入、stop 首因、预算、可靠完成与异步关闭。[点名用例清单](validation-44-round8-verified.md#公开-sdk-与系统后端)

包外 C 分别验证了已物理完成和仍保留执行者的结果。五原生两套报告的 `mixed-stop`、`mixed-races` 为 `native_cleanup_complete=true`，`mixed-nonreturning`、`cleanup-pending` 为 `false`。M0 原生的十五份混合等待原始轨迹均为 `[0,5,5]` 毫秒。M3 的三个适用原生 C9 各通过 1,000 次生命周期和 100 次混合，最终观察均为真实清理完成。实际 64 KiB 的串口证明进程回收、终端复原及有限 quiesce，保留例分别观察到 CLOSE 后执行者仍在和 CLI 退出 1、`retained_until_process_exit=true`。

M0 Full Core 原报告及独立回读均为 235/235 和六目标，回读逐一核验 13 份内嵌 GitHub 原始 ZIP 的摘要、大小与解包字节。启动矩阵六目标通过、SDK Cross 五原生通过、聚合门禁七个选定作业全部成功。Fast SDK 241/241、包外包消费 112/112、受控故障 25/25，独立断网 16/16，保留两次构建与 14 个拒绝。[Full Core](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15454497832) · [启动矩阵](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15454259149) · [SDK Cross](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15454119529) · [聚合门禁](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15454239368) · [断网](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15453337802)

实际 ARM64 QEMU 完整系统使用 `6.8.0-147-generic-64k`，两种页大小 API 均为 65,536 字节，`smaps` 为 64 KiB。原件内独立启动 17/17、I/O 20/20、深页 12/12、SDK 241/241 和 M2 四个后端全部实跑成功。两次来宾均自然退出。修复后的 Windows 验证器和 Ubuntu 验证器分别回读同一份原始证据，各得到 241/241、`evidence_verified=true`。[实际 64 KiB 原件](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15454488878)

Windows 独立旧 CLI 为 78/78，真实故障控制记录 relay 释放的 `native_cleanup_complete=true`，挂起 relay 和未知 overlapped 完成的清理为 `false`。诊断组为 6/6，其中五个 relay 退役负向场景均保留 `false`。固定 Oracle 的旧语言对照按原 `e559ef4` 供应记录。SDK 特有的公开行为、实际系统、受控故障与引擎探针各有自己的原件。[旧 CLI](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15452723790) · [Windows 诊断](https://github.com/moorefu/qaplet/actions/runs/46576717562/artifacts/15452743711) · [旧语言与历史范围](validation-44-continuity.md)

## 回读收据与更新范围

| 回读收据 | SHA-256 |
| --- | --- |
| `native-matrix-replay.json` | `ac0355937d880cc49da9d088ae3e1f1a25fc28c92d0ffa799a9827f41051bbd7` |
| `core-wsl-replay.json` | `f1f24fc85de63765614c021e073e7d3e874cdc7f59b28b8817104617712f258c` |
| `sdk-guest-wsl-replay.json` | `a72685793be35698f16a3bdd9ece8290040f52e15f67e65af155e11bc2d22a78` |
| `sdk-guest-windows-replay.json` | `ec042779078cb2feeb5101754599b133943a26dc38ae58b723e7181adb7b3584` |
| 集成工作区单独回读的 `sdk-guest-windows-replay.json` | `a157d8a997ccb342d18cda736a36322dd96e753f3297450c1f5b72742eabb36f` |

GitHub 原件保存在 `E:/qaplet-m3-build-work-20261129/actions-46576717562` 与 `E:/qaplet-m3-build-work-20261129/actions-46576717492`，归档按 GitHub 发布的大小与 SHA-256 校验。Cross 和集成工作区 Windows 回读位于 `E:/qaplet-m3-build-work-20261129/m0-native-replay-46576717562`，其他独立回读位于 `E:/qaplet-m3-build-work-20261129/m3-r10-regression-44-worktree/out/round10-regression-replay`。

本轮第 44 票按 GX-12、T03、T06 的适用旧阶段范围验收。两套供件中的运行时库相同，消费者差异按各自报告绑定。旧 M2 正式 Cross、Full、严格判定与最终审查的历史欠项仍归旧 M2。第十轮 Intel macOS 的 `12-long-query` 活跃期限失败由第 43 票跟踪。若下一轮修改 URL 解析、引擎、SDK 组件或配方，需按新来源重新冻结供应，刷新受影响的加载、模块与其他适用 M0/M1/M2 回归原件。第 47 票汇总最终供应，按原始运行范围判断发布证据。[Intel macOS 原件](https://github.com/moorefu/qaplet/actions/runs/46576717492/artifacts/15454310816) · [第 43 票](issues/43-native-platform-matrix.md) · [第 47 票](issues/47-strict-evidence-reader.md)
