# 第 44 票第八轮原件复核

第八轮 M0 从源码 `26c6c6363bca0181d6ac2cf963f0d1a9647da0ac` 重新构建 SDK 和 APE，随后用同一供应执行旧合同。以下运行和回读均绑定该源码。第九轮 `1f92e84040bb6d33922c26282894b0f5586874c3` 使用新配方。第 44 票保留 `in_progress`，待当前适用原件齐全后再确认剩余两条验收。[第八轮 M0](https://github.com/moorefu/qaplet/actions/runs/46462506517) · [第九轮 M0](https://github.com/moorefu/qaplet/actions/runs/46572151893)

## 供应与加载

| 输入或检查 | 原件事实 |
| --- | --- |
| Ubuntu 生产 SDK | SDK 组件集合 `/sdk/sha256` 为 `a4f498ae3e56927000cdc69bc99c722d02eea877e81d3a80d03f481559818f95`，发布包 ZIP `/package/sha256` 为 `053489cd5dbcbc24eccc169e5198d3adee2b9bacb5547c621b1a469eae021edd`，recipe SHA-256 `bf714ef3d47964c12db733a9a71e5cc82b98b07b3600b8c908c67c6fd59b0eed`。[生产原件](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15398978057) |
| QuickJS 固定输入 | 上游 `2833510432045f72915919cef680ba59e5153b16`，补丁 `0014-module-export-atoms.patch` SHA-256 `2004b0be83b836a629a2097f79b3232c3069a63ed7ec9e5f306f491ac8cab52d`。补丁保留包括 NUL 在内的完整导出键。[当轮输入锁](https://github.com/moorefu/qaplet/blob/26c6c6363bca0181d6ac2cf963f0d1a9647da0ac/third_party/quickjs/source.lock.json) |
| M0 Core Full | `core.json` 记录 `m0_core_status=pass`、`scope=full`、235/235 用例及六目标覆盖。断网验证共 16 项，包括两次构建和 14 个拒绝例。[Full 原件](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15402368382) · [启动矩阵原件](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15402669122) |
| Ubuntu 消费者 | 包消费 112/112，受控故障 25/25，CLI 71/71。[生产原件](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15398978057) |

## 公开 SDK 与系统后端

使用原始生产 SDK、加载器和五份原生消费者 ZIP 独立运行 `sdk.py matrix --profile cross`。五个原生行均通过严格回读，每行都实际执行了 1,000 次公开 SDK 生命周期。Windows 共有 240 个通过项目，其中包括实跑通过的可选 symlink。独立 M2 系统后端原件保留 waker、stdio、进程、TTY 各组的执行报告和原始输出。[当轮 Cross 原件](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15402528065)

| 实际宿主 | 公开 SDK 必需项 | 独立 M2 waker / stdio / 进程 / TTY |
| --- | --- | --- |
| Linux x64 | [241/241](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15400970056) | [19/19、19/19、13/13、19/19](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15399998820) |
| Windows x64 | [239/239](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15399303998) | [19/19、19/19、18/18、21/21](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15398449729) |
| macOS x64 | [241/241](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15398909518) | [19/19、19/19、13/13、19/19](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15401545255) |
| macOS ARM64 | [241/241](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15401601572) | [19/19、19/19、13/13、19/19](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15401801257) |
| Linux ARM64 | [241/241](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15400980159) | [19/19、19/19、13/13、19/19](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15400236379) |
| 实际 Linux ARM64 64 KiB | [241/241](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15402283197) | [19/19、19/19、13/13、19/19](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15402283197) |

实际 64 KiB 原件用同一源码在 Ubuntu 独立回读，得到 `status=pass` 和 `evidence_verified=true`。完整系统 QEMU 来宾记录为 ARM64 Linux `6.8.0-147-generic-64k`，两种取页 API 实测 65,536 字节，`smaps` 为 64 KiB。原件包含 17 项启动探针、20 项原生 I/O、12 项页尺寸测量和 QEMU 退出清理。公开 SDK 原始输出包含混合 stop、竞争、资源保留的 C 用例和 cleanup-pending CLI 退出 1。[64 KiB 原件](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15402283197)

| 验收行为 | 当轮公开用例 |
| --- | --- |
| 加载、旧 ABI、结构与数值 | `qaplet-host.abi`、`m1-frozen-header`、`runtime`、`integers`、`strings`、`bytes` |
| 冻结 ESM 与异步模块 | `qaplet-host.module-identity`、`module-cache`、`module-async`、`module-nul`、`module-budgets` |
| owner、重入、期限和首因 | `qaplet-host.owner`、`m2-owner`、`events-threads`、`stop-causes`、`close-competition`、`close-states`、`budgets`、`m2-wait-deadline` |
| 可靠完成与资源额度 | `qaplet-host.m2-drive`、`m2-work-js-stop`、`m2-work-close`、`m2-process-inherit`、`m2-process-js-cycles`、`m2-process-pipe-shared-limits`、`m2-close` |

五份原生 C 报告均记录 `qaplet-host.m2-mixed-stop` 和 `qaplet-host.m2-mixed-races` 的 `native_cleanup_complete=true`，`qaplet-host.m2-mixed-nonreturning` 和 `qaplet-m2-example.cleanup-pending` 的同一字段为 `false`。四项均按其公开合同通过。混合用例的原始等待记录为 `[0, 5, 5]` 毫秒，物理保留用例在关闭后仍观察到执行者或清理责任。实际 64 KiB 以自己的原始输出和 CLI 结果核对相同行为。

Windows 独立 CLI 78/78。原始结构化行记录 `overlapped-unknown-completion` 为 `false`，`relay-retirement-released` 为 `true`，`relay-retirement-held` 为 `false` 且退出为 1。独立 Windows M3 诊断 6/6，其中五个 relay egress 原件的 `native_cleanup_complete` 都是预期的 `false`。这些用例覆盖分离和别名输出、截止后释放、多块输出和 writer 返回时仍保留。[旧 CLI 原件](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15399548555) · [Windows M3 诊断原件](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15400447358)

本轮旧阶段回归沿用[原 M2 各正式验收的范围和欠项](validation-44-continuity.md#历史验收及独立欠项)。

## 原件与回读收据

GitHub ZIP 原件保存在 `E:/qaplet-m3-build-work-20261129/actions-46462506517`，文件名以制品 ID 开始。下载大小和 SHA-256 与 GitHub 目录逐项匹配。独立回读位于 `E:/qaplet-m3-build-work-20261129/m3-r10-regression-44-worktree/out/round8-native-replay`。

| 独立回读 | SHA-256 |
| --- | --- |
| `native-matrix-replay.json` | `2ee7abc12f60564b49c0bfabe941be52e0689ea843af34d0c75555f7977a9ae8` |
| `sdk-guest-wsl-replay.json` | `d32e59776143e7cf6aae6c9c28c5f055b95e0b683f41f5b2e1497b06f18b0b57` |
| `guest-selection-wsl.json` | `27aa8b06c5f384ffb60f21719c54da60da3d72bc8b2f396e5cf3e4b8dafffed3` |

Windows 第一次回读第八轮 64 KiB 原件时，冻结验证器生成的 Linux 来宾 `qaplet-m2-example.file-error` 命令使用了 Windows 路径分隔符，报错原样保存在 `sdk-guest-replay.json`。候选修复用 `PurePosixPath` 生成来宾路径。Windows 上 4,096 和 65,536 两种页面的路径断言均由失败转为成功，修复后生成的 65,536 目录与原件的 241 条命令完整一致。Windows 和 Ubuntu 上两套定向合同测试各有 17 通过和 22 个未启用项。第八轮原件的完整独立回读使用其冻结源码在 Ubuntu 执行。
