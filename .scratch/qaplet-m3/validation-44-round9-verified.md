# 第 44 票第九轮原件复核

第九轮适用 M0/M1/M2 原件已按相应 Ubuntu 供应回读。第十轮 `0536911` 正在用当轮供应刷新，第 44 票仍为 `in_progress`。[第十轮 M0](https://github.com/moorefu/qaplet/actions/runs/46576717562)

## 固定供件

| 范围 | 源码 | 配方 SHA-256 | SDK 组件集合 SHA-256 | 发布包 SHA-256 |
| --- | --- | --- | --- | --- |
| [第八轮 M0](https://github.com/moorefu/qaplet/actions/runs/46462506517/artifacts/15398978057) | `26c6c6363bca0181d6ac2cf963f0d1a9647da0ac` | `bf714ef3d47964c12db733a9a71e5cc82b98b07b3600b8c908c67c6fd59b0eed` | `a4f498ae3e56927000cdc69bc99c722d02eea877e81d3a80d03f481559818f95` | `053489cd5dbcbc24eccc169e5198d3adee2b9bacb5547c621b1a469eae021edd` |
| [第九轮 M0](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15451610573) | `1f92e84040bb6d33922c26282894b0f5586874c3` | `dfa77ded77a0872714efae530a4c704731a8adf5c68ad154352ce4685673409d` | `1bd7d846fbf50ac68f117538c8a0628ad5ca0a61940437415223bc8c2459c53f` | `1ce56e07414e1ba2607a62ade8a26715157def23a05a4ffe3ec79ba7421a3d72` |
| [第九轮 M3](https://github.com/moorefu/qaplet/actions/runs/46572151942/artifacts/15450294757) | `1f92e84040bb6d33922c26282894b0f5586874c3` | `dfa77ded77a0872714efae530a4c704731a8adf5c68ad154352ce4685673409d` | `a6d90ac0b7a6b0fde73a73ac2d86be8322afa617ed4eb0a1adcd1b03db6cc8f5` | `0ec33c70f152f0cef402e8a3c127770fcd9617420c73b9ecc73a6e76a2775e80` |

复核分别计算了三份 SDK 发布 ZIP 的真实摘要。第九轮两份上游报告列出的 SDK 成员同名，唯一不同成员是 `sdk/manifest.json`，其中只有 `qaplet-host` APE 不同，M0 为 `ba639f4bdc2f0c79bc571cf6ccb7dac3a6b166cad8d4fcc2fdfe51e1621a2dca`、9,374,294 字节，M3 为 `43f40eaed6dc4306b8de9cca8cdfb46b461a65c0e3fe5c66579542aac3752c3d`、9,374,282 字节。CLI、`qaplet-example` 和 `qaplet-m2-example` 三个 APE 的字节摘要均相同。每条消费者结果使用原报告自己的 SDK、发布包和 APE。第十轮 `0536911` 需要自己的供应与适用验收。

第八轮完整 M0 Core 235/235、独立断网 16/16、五原生 SDK 与实际 ARM64 64 KiB 241/241 已按第八轮锁定输入复核。第八轮实际来宾的四组独立后端为 19/19、19/19、13/13、19/19。[第八轮复核](validation-44-round8-verified.md)

## 第九轮已核对原件

| 宿主 | M0 SDK 必需用例 | M2 waker / stdio / 进程 / TTY | M3 供应旧模式 |
| --- | --- | --- | --- |
| Linux x64 | [241/241](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15451925823) | [19/19、19/19、13/13、19/19](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15451426462) | [229/229 与 C9](https://github.com/moorefu/qaplet/actions/runs/46572151942/artifacts/15450709655) |
| Windows x64 | [239/239，另有一项可选 symlink 通过](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15451640767) | [19/19、19/19、18/18、21/21](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15451761362) | [228/228，另有一项可选 symlink 通过，C9 通过](https://github.com/moorefu/qaplet/actions/runs/46572151942/artifacts/15452050571) |
| macOS x64 | [241/241](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15451877197) | [19/19、19/19、13/13、19/19](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15452256721) | [229/229](https://github.com/moorefu/qaplet/actions/runs/46572151942/artifacts/15451228332) |
| macOS ARM64 | [241/241](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15451159756) | [19/19、19/19、13/13、19/19](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15452495093) | [229/229](https://github.com/moorefu/qaplet/actions/runs/46572151942/artifacts/15451556881) |
| Linux ARM64 | [241/241](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15451890762) | [19/19、19/19、13/13、19/19](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15451950694) | [229/229 与 C9](https://github.com/moorefu/qaplet/actions/runs/46572151942/artifacts/15451203457) |

两套原生 SDK 均在每个目标执行实际 1,000 次公开生命周期。M3 的旧模式保留全套旧用例，M0 目录额外含 12 个 Node 模式相关用例。C9 三个适用原生目标另各通过 1,000 次生命周期与 100 次混合，结束观测的 `native_cleanup_complete=true`。第九轮 M3 原生作业的独立 Node 项失败仍留在对应完整作业结果。[第九轮 M3](https://github.com/moorefu/qaplet/actions/runs/46572151942)

M0 Fast 241/241、包外包消费 112/112、受控故障 25/25。独立断网 16/16，包含两次构建与 14 个拒绝。Windows 旧 CLI 78/78，M3 Windows 诊断 6/6，Windows 原件明确记录 relay 已释放为 true、relay 挂起与 overlapped 未知完成均为 false。[M0 生产](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15451610573) · [断网](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15451536397) · [旧 CLI](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15451970952) · [Windows 诊断](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15451846163)

独立 Cross 回读使用 `1f92e84` 检出、M0 生产报告、实际 APE 和同轮 M0 原加载器。输出 `native-matrix-replay.json` SHA-256 `179a9ad339c299b6a7c4f6ca16680c1ca0e0365b20bddf57fadcddf3ccbaefea`。原件位于 `E:/qaplet-m3-build-work-20261129/actions-46572151893`，初次回读目录位于 `E:/qaplet-m3-build-work-20261129/m3-r10-regression-44-worktree/out/round9-native-replay`。[M0 供应加载器](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15452045258)

## 第九轮实际 64 KiB 与总门禁

实际 ARM64 QEMU 完整系统的内核为 `6.8.0-147-generic-64k`，两种页 API 均实测 65,536 字节，`smaps` 为 64 KiB。启动 17/17、原生 I/O 20/20、深页检查 12/12。SDK 实际执行及原 CI 导入均 241/241，在 Ubuntu 使用原源码、原串口和同轮生产报告独立回读后也为 241/241、`evidence_verified=true`。原始 mixed-stop、mixed-races 与 mixed-nonreturning 输出记录公开屏障，cleanup-pending CLI 实际退出 1。四组独立 M2 后端 waker/stdio/进程/TTY 为 19/19、19/19、13/13、19/19。SDK 与 M2 两次来宾均自然退出，`qemu_exited=true` 且 `timed_out=false`。[实际 64 KiB 原件](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15453815225)

原始 M0 Full 为 235/235 和六目标，独立回读核对 13 份内嵌 GitHub ZIP 及其解包字节。SDK Cross 和启动矩阵原报告均通过。聚合门禁 `result.json` 记录七个必需作业成功，原始报告承载实际行为及清理证据。[M0 Full](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15451644761) · [SDK Cross](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15452334081) · [启动矩阵](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15451904646) · [聚合门禁](https://github.com/moorefu/qaplet/actions/runs/46572151893/artifacts/15453460950)

| 独立回读收据 | SHA-256 |
| --- | --- |
| `core-wsl-replay.json` | `3ea72ad433982d86b57252fe0b06213beaa5480972b918f6e5cf3b02454e0d03` |
| `sdk-guest-wsl-replay.json` | `31e804a8673937b2d7445f3e71c4d689f849ff76d2136f1d7c211fc25718454f` |
| `guest-selection-wsl.json` | `34f3055a9d20945f0f2f1e8c70eea0ac38e64756554275a9d57ab6de319fabb3` |

## 八项验收的证据与缺口

| 第 44 票条目 | 第九轮可确认的范围 | 当前缺口 |
| --- | --- | --- |
| 1．#42 供应与影响范围 | #42 本地交接固定 `e559ef4`，随后各轮各自记录 source、SDK recipe、组件、包和 APE。第八、九轮 QuickJS 输入树无差异，均固定上游 `2833510432045f72915919cef680ba59e5153b16` 和 `0014-module-export-atoms.patch` 摘要 `2004b0be83b836a629a2097f79b3232c3069a63ed7ec9e5f306f491ac8cab52d`。第九轮改变生成版本、能力声明和 CLI 验收入口，取得适用的新产品原件。[QuickJS 输入锁](https://github.com/moorefu/qaplet/blob/1f92e84040bb6d33922c26282894b0f5586874c3/third_party/quickjs/source.lock.json) | 第十轮按自己的供件刷新。 |
| 2．固定补丁和新字节加载、ABI、模块、stop、预算、异步清理 | 五原生 M0 与 M3 原件均通过 26 个点名公开旧用例，包括 `abi`、`m1-frozen-header`、`module-identity`、`module-cache`、`module-async`、`module-nul`、`stop-causes`、`budgets`、`m2-work-close` 和 `m2-close`。五原生 M0 启动作业与各后端报告通过。 | 第九轮 M0 原件补齐实际 64 KiB、来宾 M2、Full Core 和所需聚合。第十轮按当轮新供应和实际结果核对。 |
| 3．旧语言与 M2 可靠完成、物理保留 | `runtime`、`module-identity`、`m2-wait-deadline`、`integers`、`strings`、`bytes`、`owner`、`m2-owner`、`events-threads`、`close-competition`、`m2-drive` 和进程额度用例均在两套五原生原件通过。四个公开清理控制的实际状态依次为 mixed-stop true、mixed-races true、mixed-nonreturning false、example cleanup-pending false。M0 五原生各三个原始混合等待轨迹均为 `[0,5,5]`，原生后端和 C9 已按上表核对。 | 第九轮实际 64 KiB 的 SDK 与独立后端通过。独立 C9 的第九轮原件覆盖三个适用原生目标，历史实际 64 KiB C9 保持自己的产品身份。第十轮适用旧模式原件待验。 |
| 4．历史范围与缺目标标记 | 第八轮完整通过保留原 source、recipe、归档与真实目标。第九轮两套供应按各自组件摘要和 APE 绑定。 | 未取得当前原件的适用行保留待验。 |
| 5．旧 M2 正式欠项独立 | SDK4 既有原生、实际 64 KiB、长测、严格 M2 判定和最终两轴状态都保留原范围。[历史程度与欠项](validation-44-continuity.md#历史验收及独立欠项) | 历史 M2 全门禁有自己的验收范围，第 44 票按新输入的适用旧合同收集原件。 |
| 6．故障、探针、SDK、CLI、系统分别绑定 | M0 原加载器／启动原件、受控故障 25、五原生公开 SDK 和独立后端、Windows CLI 与诊断、断网原件分别保存。第八轮 Windows 来宾路径错误与此前失败均有独立原件。 | 第九轮保留独立 64 KiB 串口、来宾 M2 后端与 Full Core 报告，均连回原供应。第十轮包含 Windows 路径回读修复，按该轮供件刷新。 |
| 7．公开接缝与适用 Oracle | 公开 C 头、包外 Host、CLI、实际 TTY/进程与受控故障分别验证。旧语言 T04 差分的早期 `e559ef4` 正反例按该供件保存，包括已知 legacy console 差异。当前旧语言以及 Qaplet 特有 owner/预算/物理责任由点名公开用例证明。[旧 Oracle 范围](validation-44-continuity.md) | 各原版 Node/npm 差分及整体严格读取仍由对应 M3 票核验。 |
| 8．新接缝预算、错误、能力、stop 与退役 | 第 44 票复验现有公开接缝，新增的路径修复只涉及宿主证据读取。现有 B20/B21/B22 与 stop/close/真实物理保留由公开 SDK、包外 C 和独立系统后端的各自原件支持。 | 第十轮相关行为随条目 2、3 刷新。 |

第九轮五原生和实际 64 KiB 旧回归按原供件通过。第 44 票两个未选条目保留，待第十轮当前供应的适用真实原件。#47 严格判定和 #48 独立审查各有自己的完成条件。
