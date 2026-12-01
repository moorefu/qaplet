# 第十一轮 M0 固定供应回归复核

源码 `25f5b2846e8192103d02ad3c8ba7f92d0b610ae0`、recipe `27f63a29cb37374392d07cfacba7be028c1e201a004a38c8504afc18082e9e80`。Ubuntu 生产 SDK 的组件集合 SHA-256 为 `8788435a89c70f6b61181d6d23c4a6a876b6daf82ad961a57e564c6d3882167a`，实际发布 ZIP 为 31,483,065 字节、SHA-256 `a88a3b68159673b4155b643eb66e9692c93ad733646deb7d4605c57b7d9596e5`。SDK 合同消费者 `qaplet-host` APE SHA-256 为 `5082e29c678d2abb4b4230882b028d178a563ef27dfe0d668ba6f13dda11430c`。[第十一轮 M0](https://github.com/moorefu/qaplet/actions/runs/46584717924) · [Ubuntu 生产原件](https://github.com/moorefu/qaplet/actions/runs/46584717924/artifacts/15456184927)

| GitHub 原始 ZIP | 字节数 | SHA-256 | 原始结果 |
| --- | ---: | --- | --- |
| [Full Core 15459636364](https://github.com/moorefu/qaplet/actions/runs/46584717924/artifacts/15459636364) | 68,727,449 | `909e069d3cac947f7c5d0322236012f1bf97442fd0dab93beebef5886fe0600a` | 235/235、六目标 |
| [实际 64 KiB 15459227477](https://github.com/moorefu/qaplet/actions/runs/46584717924/artifacts/15459227477) | 777,981 | `7176e16dc8f0f199f0e4067e55393075d07ff11c1dc265ffb5180f2ef3a79d98` | SDK 241/241、独立 M2 19/19、19/19、13/13、19/19 |
| [启动矩阵 15458718558](https://github.com/moorefu/qaplet/actions/runs/46584717924/artifacts/15458718558) | 10,243 | `bf1ad0c255ccb3d92aaf20151c65c1c7da8380770bb607ba6b9983181882eb9a` | 六目标通过 |
| [聚合门禁 15458609595](https://github.com/moorefu/qaplet/actions/runs/46584717924/artifacts/15458609595) | 785 | `a60e42f1eb30f94829da637447cf8e1cc44c11e7e498422c7169cf7484f112d9` | 七个选定作业通过 |
| [SDK Cross 15458553910](https://github.com/moorefu/qaplet/actions/runs/46584717924/artifacts/15458553910) | 610,036 | `5e707ac4ac0cbb2d1be273f8c82a62390283c0439ccdcf645466fb8697444085` | 五原生通过 |

Ubuntu 以同一源码重放 Full Core，验证 13 份内嵌 GitHub ZIP 的原始摘要、大小及解包字节，结果为 235/235、六目标。精确版本的 `ci_tiers.py gate` 以原报告的 GitHub 作业结果复算，输出与官方判定逐字节一致。

实际 ARM64 QEMU 来宾运行 `6.8.0-147-generic-64k`，两个页大小 API 均为 65,536 字节，`smaps` 为 64 KiB。原始启动、原生 I/O 和深页检查分别为 17/17、20/20、12/12。Ubuntu 和 Windows 以同一原始串口、SDK 与有效命令目录独立回读，均为 241/241、`evidence_verified=true`。另用原始 M2 生产 ZIP 解包并运行四个独立只读导入器，验证 waker、stdio、进程、TTY 分别为 19/19、19/19、13/13、19/19。SDK 和 M2 来宾均自然退出。保留的公开 C 用例与 CLI 报告显示 close 后执行者仍持有资源，cleanup-pending 实际退出 1。[M2 生产原件](https://github.com/moorefu/qaplet/actions/runs/46584717924/artifacts/15456723511)

五个原生 SDK 原件按 Linux x64、Windows x64、macOS x64、macOS ARM64、Linux ARM64 顺序分别为 241/241、239/239、241/241、241/241、241/241。Windows 另通过一项可选 symlink。各实跑 1,000 次公开生命周期，均通过原有 26 个点名旧用例和四个物理清理控制。十五份混合等待原始轨迹均为 `[0,5,5]`。同轮独立 M2 后端分别保留 POSIX 19/19/13/19 和 Windows 19/19/18/21。原生产 Fast SDK 241/241、包外包消费 112/112、受控故障 25/25。真正断网 16/16，Windows 原始 CLI 78/78、relay 诊断 6/6。[断网原件](https://github.com/moorefu/qaplet/actions/runs/46584717924/artifacts/15456398303) · [Windows 旧 CLI](https://github.com/moorefu/qaplet/actions/runs/46584717924/artifacts/15456414508) · [Windows relay 诊断](https://github.com/moorefu/qaplet/actions/runs/46584717924/artifacts/15457027991)

| 独立回读结果 | SHA-256 |
| --- | --- |
| `core-wsl-replay.json` | `34312918fe2ce09ae48b4ecf331a3cb340353122ed10d313100b61c7a0a24364` |
| `required-gate-wsl-replay.json` | `b8e25dd035a800e7af0283c156ad0c0ed698f265bc48a8889888af4d2c2aed80` |
| `sdk-guest-wsl-replay.json` | `40c7a72e3e21f50c49f63ca6907d212cb789a5cf5210587c1bb0caee1d832598` |
| `sdk-guest-windows-replay.json` | `a0b7a3ee8e94c306d68590379cbb9ab9b0cf5d0cf34fbc119516387ef077a867` |
| `native-matrix-replay.json` | `0308bfcaeb0f036451509dc7bd18ac83f7b7fbb583b9483c1732a8c34517c9d7` |
| `m2-waker-wsl-replay.json` | `1308b4aed0fbf03288017b7fb5aef1b3d8b303a4282a2e5ef68990b970424eaa` |
| `m2-stdio-wsl-replay.json` | `ba3229bbdb4566412368566e04a7c623adae969faad5d011963f87bf2c2aaff0` |
| `m2-process-wsl-replay.json` | `8633a43a053800c2bc94dbcc960698f18b815ab71e23a602db2fc524a9256a8c` |
| `m2-tty-wsl-replay.json` | `123080b4f79aa3dfcd8e741152742ba11aa65e4c8c042ff0efa80eb50cc83de6` |

原件位于 `E:/qaplet-m3-build-work-20261129/actions-46584717924`。Windows 与原生 Cross 回读在同一归档根的 `m0-native-replay-46584717924` 目录，独立 Ubuntu 回读在 `m3-r10-regression-44-worktree/out/round11-regression-replay`。第 44 票的既有完成记录仍绑定第十轮 `0536911`。本记录是对第十一轮来源与配方独立获得的适用旧阶段证据，供第 47 票按最终供应身份选用。第十二轮、M3 Node 正式验收和历史 M2 门禁各有自己的证据范围。
