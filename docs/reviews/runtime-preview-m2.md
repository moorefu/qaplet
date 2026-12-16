# R1-03 · Runtime Preview 的 M2 原件与补验

## 发行冲刺增量核对

以下为历史审计之后的本机验证。按各自供件身份保留，未授予提交间等价、托管验收或预览资格。

- 在 `88d8deab4a6a89b83f33560fc29563e6d9e57aea` 的 Ubuntu 供件上执行 CLI，实测 Linux x86-64 71 项、Windows x64 78 项。首次回读分别按 70、75 项严格拒绝。对照执行器发现还包括受控读背压及 Windows 线程释放、保留两种结果。预览通道现核对这些额外原件。历史 #23 的 67/72 项仍独立保留，版本与帮助输出按批准的预览判据逐字核对，另强制三项 Node 用例。缺件或命令错配仍拒绝。
- `d396bd0b17eb5d7defa9fb0b2985f91773798b72` 的内部试用包 SHA-256 为 `f96e15da806610f6613fe697a70831c4e340c6a54855889f3e5380305cb8631f`，SDK ZIP 为 `65a3d47f4bf2df6e594abaca9a28048d59e8ee465c46975251edf39f979fae06`。两端从回环地址下载同一归档，各核对 42 个文件，运行版本、矩阵、文件模式、Commander 正负例、Clack 确认与取消、回滚和恢复。Ubuntu WSL2 使用只有本机回环的独立网络命名空间。禁用回环时已复现 `CONTROL_FAILURE`。Windows 未建立断网证据。Ubuntu 在仓库外消费密封 SDK 的两个 C 示例共 14 项通过。这些不代替独立平台及正式离线构建。
- 使用 `m2_native_matrix.py evaluate` 时，预览必须同时指定 `--preview-source-commit`、`--preview-supply-report`、`--preview-supply-sha256`，并提供现有 selection 及只写入新位置的 report。未指定预览参数时仍按原入口回读。原生探针须与选定供应一致，后续的提供方原件、#24–27 联合判定、原生许可对应及公开下载均未闭合。

## 初次历史审计

2026-12-16，按[发行路线 §4.4](../plans/qaplet-release-roadmap.md#44-v01-发行前任务)和 [M2 父规格 T02–T04](../../.scratch/qaplet-m2/spec.md#testing-decisions)核对。基线为 `001d2a39aa6d96687b1011d151b2bef1cd3e794d`，检查时 R1 工作树为其直接子提交 `0ae3aa5111f6e15c0e8dc6bbce157fd58ef02a3f`。只读历史回放和定向合同测试，未构建或运行新产品，未改票、重签、调度平台或派发审查。

**结论为阻断。** SDK4 本地成绩可复核，#24 尚缺三原生，#25、#26 缺正式验收，#27 的五项均未完成。C 的独立回归仅用于定位已有覆盖。Alpha 改动了能力矩阵、生成头、SDK 版本处理和 C 示例，不能继承原成绩。CLI 版本判据、终端及信号、取消及资源回收均涉及声明范围，未给出预览准入，`release_ready=false`。

## 供件和回读边界

下文 `主仓` 指 `D:/Workspace/dairn/qaplet`，审计输出相对本工作树 `out/r1-m2/`，仅保存在本地。三票分别选主仓 `out/qaplet-m2/merge-24-native-matrix/`、`merge-25-64k-matrix/`、`merge-26-full-soak/` 的 `handoff.json` 及其绑定的 `verification-post-*` 和 `strict-post-*`。以历史接收提交导出读取器输入，用原选择只读消费。产品、运行器和接收者身份分开。

| SDK4 身份 | Git 提交或 SHA-256 |
| --- | --- |
| 产品，115 项配方文件与 Git blob 逐字一致 | `8a0badb36c03baed79f74b88f651e7e095ea0dc4` |
| 配方 | `4a59fdcf6cc545e87fd11033dcafafe4afb064537652ef6d8cce435d26996136` |
| `build-4.json` | `b14bcdccb854d9a4004ea181b584189b29b514c05e49e08eea03483a20aa13e9` |
| SDK 集合 | `324192be6af08779e8ce60eff4aac2a74d222bd376456bb54a6115846b726c38` |
| `qaplet-sdk.zip` | `ef7a4790e8f49d290ca58505f9275a039b13ed0a42351b3d66d7f4563423d36e` |
| CLI APE | `20fdd5ab0ef0e5c6573b21b375ea91521fa483ea7aff21aace847311a4a21da2` |
| C9 APE | `261baef841dbb4bda7686328978660a870fedfff00f4e4983c6f432b27706b19` |
| ARM64 Loader | `255583cb792109859388afc600366c8e048a07c68cb81a23e97846cd0837a74d` |

`history-{24,25,26}.json` 中按路径、长度、摘要去重，接收清单的主仓 out/cache 分别匹配 7458、4193、1020 项。#25 的外部 QEMU 由 Ubuntu 读取器另核。#26 两个构建临时路径已缺失，详见下文。清单中旧主仓源码路径用对应 Git 提交另核，分别 154、209、119 项完全相同，另各有同一组 103 份历史 Markdown 仅按 CRLF 派生后吻合，不算找回当时工作区原字节。未取得 SDK4 完整正式 provider 原 ZIP 集，SDK 分发包不能代替它。

## 逐票结果和下一次执行

### [#24 五原生](../../.scratch/qaplet-m2/issues/24-native-cross-contract-matrix.md) · claimed，0/5

`dd9e700b` 的 `m2_native_matrix.py evaluate` 读取 `selection-sku4-current.json`，退出 2，`local_status=pass`，总判定 `blocked`。两端各 18 组及 2694 条证据索引与接收报告相同。各组有交叉，不能相加。

| 目标 | SDK4 普通 / 包外 C | CLI / 信号 | fault / TTY / mixed | 四 backend | M2 生命周期 / 混合 |
| --- | --- | --- | --- | --- | --- |
| Linux x64 | 229 / 14 | 67 / 16 | 25 / 13 / 12 | 70 | 1000 / 100 |
| Windows x64 | 228 通过、1 可选阻断 / 14 | 72 / 9 | 26 / 20 / 12 | 77 | 1000 / 100 |
| Linux ARM64、macOS x64、macOS ARM64 | 各 18 组均为 `not_run` | 缺 | 缺 | 缺 | 缺 |

保留 Windows `module-symlinks` 可选阻断、受控负例清理为 false、strong 信号组全 SDK 清理为 null。queue 由公开 C relay 验证。详见[历史分组和首次失败](../../.scratch/qaplet-m2/24-native-matrix-validation.md)。

**Alpha 的已复现问题。** [CLI 执行器](../../scripts/sdk_cli.py)按 `sdk.CLI_CASES` 生成版本预期。[读取器](../../scripts/m2_native_matrix.py)的 `validate_cli` 对照 #23 全量旧预期。将两份报告的内存副本仅改为 Alpha 的版本预期并先检查该行，均拒绝为 `CLI public expectation differs from accepted contract oracle`。旧版输出为 31 字节，Alpha 为 39 字节，详见 `version-expectation.json`。这是判据冲突，未实跑 Alpha。先为新供件将版本行绑定到冻结的版本事实源、ABI 和实际 stdout，保留其余精确断言及旧报告读取路径。测新版本正例、错版本、错 ABI、篡改输出和旧成绩替代拒绝，再投入整轮执行。

**补验。** 若继续 SDK4 历史验收，至少补三原生全组并核实另外两槽正式来源。预览应从同一 Ubuntu 供应取新 SDK、公开头、双架构库、包外 C、CLI、辅助夹具及匹配 Loader，五原生逐组刷新。按[矩阵入口](../development/m2-native-matrix.md)先生成 inventory，再逐目标实测 kernel、CPU、页大小与 translation，先选 normal，再绑定其余组。用 `sdk_m2_cycles.py run` 分别传 `--mode lifecycle --requested 1000` 和 `--mode mixed --requested 100`，留存进度和清理后执行 `m2_native_matrix.py evaluate --selection FILE --report NEW`。重点补两台 Mac 的独立循环，现有 [M3 CYCLE_TARGETS](../../scripts/m3_ci.py) 仅三端，不能只重跑原 M3 工作流。

### [#25 真实 64 KiB](../../.scratch/qaplet-m2/issues/25-arm64-64k-contract-matrix.md) · claimed，本地 5/5

`149985e3` 的 `m2_guest_matrix.py` 在 Ubuntu 读取原 matrix002 所选六份报告，退出 0。ARM64、65536 字节页、完整系统 TCG，319 条传输命令、394 条语义记录。ordinary、special、CLI、backend、ABI、cycles 依次为 229、50、30、82、1、2，backend 由 7 条命令承载。两个循环实测 1000/100，各 3 次预热另计。2795 条证据索引与接收时一致，含 QEMU、内核、配置、rootfs、传输和原日志。此次复核六组索引和传输，未重新启动来宾。保留[早期工具及原件限制](../../.scratch/qaplet-m2/25-actual64k-validation.md)。

**补验。** 正式 CI/Cross/Full 按冻结供件重做六组，使用实际 64 KiB 内核，保存签名输入、machine/CPU、payload 前后摘要、journal/seal 和终端、child、stdio 清理。先核新目录与读取器固定 229 项、319 命令的差异，显式选择对应子集并另验新增必需项。将六份严格报告传入 `m2_guest_matrix.py --sdk-build … --distribution … --ordinary … --special … --cli … --backend … --abi … --cycles … --report NEW`。独立审查，来宾不补原生槽。

### [#26 双端 Full](../../.scratch/qaplet-m2/issues/26-full-soak-lifecycle.md) · claimed，本地 5/5

`d4dca9d2` 的 `sdk_m2_soak.py verify` 逐份读取 Linux/Windows mixed-1、Linux soak-3、Windows soak-2，退出 0，四份 cases 与接收时一致。各 10000 次真实混合。单 Runtime 的 Linux、Windows 分别 3603.417、3604.870 秒，总轮次 466624、109641，均含 3 次预热。各 1200 次 idle 等待，原生清理完成，quiescent helpers/workers/tokens 均为零。保留[两端 soak-1 中断清理未知、Linux soak-2 缺 15 条 live 样本](../../.scratch/qaplet-m2/26-full-soak-validation.md)。

**补验。** `history-26.json` 列出原 `.cache/build/m2-24-cycles/` 下 C9 和 ARM Loader 两条失效路径。接收清单另列的 `cycles-9-artifacts/` 和 `supply-4-artifacts/` 中对应字节仍吻合，未回填路径。正式 Full 需独立封存供应闭包。在 Linux/Windows x64 各用 `sdk_m2_soak.py run --purpose full` 做 `--mode mixed --requested 10000` 和 `--mode soak --requested 3600`，单实例交替 idle/load/cancel。保留逐段时长、CPU/RSS、系统等待、句柄/线程、子进程回收、join 和终端恢复。以四个 `--run-report` 交 `verify`，外层超时、中断、缺测均不通过。M8 的 24 小时另验。

### [#27 严格判定](../../.scratch/qaplet-m2/issues/27-strict-m2-evidence-gate.md) · ready-for-agent / not_started，0/5

按[主要责任表](../../.scratch/qaplet-m2/ticket-proposal.md)展开 Q1–53、US1–110、AC01–28，逐项与 27 票交叉核对，191 项均有主责且出现在对应票中。`owners.json` 保存规格行、主责、关联票、示例分组，`coverage.json` 保存各票勾选、逐平台 ID 比对和接收字段比较。责任映射不计作逐条行为通过。AC01–26 要把实现票的正负、竞态、受控故障与 #24/#25 原始 case 对齐，AC27 对应 #24–26 实际计数，AC28 由 #27 核实 M1/M0 和完整来源。

1. 等 #24–26 正式齐全，再只读选定同源的产品、配方、原 ZIP、SDK/APE/Loader、包外 C、评估器版本、provider 的提交/run/attempt 与命令日志。按必需与可选分列预检、构建、探针、产品成绩。
2. 将上述 191 项逐条落实到适用槽位、原始 case、次数、清理和判据，逐条说明未覆盖或不适用依据。M1 公开 ABI、旧头、包外 C 及 M0 Full Core、断网回归须独立回读。
3. 本轮 `negative.json` 的 9 项测试全部通过，无跳过。覆盖 #24 缺槽、必需 skip、错误 SDK、重复/缺项、清理和原始输出变异，#26 四件缺失、重复、失败、错范围、timeout、禁止覆盖，M3 legacy 错提交/run/attempt、缺来源、摘要不符。仅分读取器验证。
4. 最终联合入口仍须用完整正例和隔离副本验证坏摘要及清单、混源、重复或矛盾、旧输入、缺日志、fail/skip/not_run、中断和超时都不能聚合为通过。不得改动原件。
5. 按[两轴审查要求](../agents/review.md)分别生成、验证 Standards 与 Spec 材料后交独立审查。Q 线负责补验与交接。任何无关历史项延期须单列影响、限制、责任、节点并获维护者明确批准。

## C 的交叉核对与复查定位

按主仓 `out/m32/remote/catalog-<run>-full.json` 复核 `.cache/downloads/ci/` 中选定的 32 份 ZIP 的 run、提交、长度和 SHA-256。31 份见 `c-originals.json`，另 1 份 64K 为 `coverage.json` 的 `page_gap_zip`。以下仅限 `4ec3f1e3d2c1b960b7f539b6ac79c3665d369d5d`，配方 `809562a958a94ba946f283a09ffe0e2d9cd154c6fe6d6158e72bd0c70388895c`。

- M3 `49497992466`，18 份。用[历史 C1 回读约定](../development/input-lock.md)在独立 Ubuntu 子进程调用当时的 `evidence_m3_legacy_continuity.verify_target`。五端结果与 `out/m32/host1/replay-2/native-evidence.json` 的 legacy 逐项相同。各 229 项含包外示例 14 项。仅 Linux 双架构和 Windows x64 有 C9 1000/100。未重放完整 M3。P0 `formal12-replay-a2` 的 `3023b2b4` 报告也只列这三端 C9，`historical_m2=incomplete/not_evaluated`。
- M0 `49497992601`，14 份。核对 SDK 和 backend 原报告、case ID 及日志，Windows 240/77，其余四端各 241/70。与 SDK4 普通必需、示例及四 backend 的 ID 均相交齐全，不能推定专项 CLI/信号、fault、TTY、mixed 或清理等价。原件 `16861647305` 报告 64 KiB SDK 241、四探针 70。矩阵 `16862295204`、Full Core `16860653554` 的内层报告为 pass，历史 Core 235 项，本轮未重跑完整 Core。该目录下未找到 `16858313754` 探针构建和 `16859049466` Windows CLI 原 ZIP，不能据此闭合来源。
- 两次 Ubuntu 供应各重算 959 个 distribution 文件。CLI 同字节，Host 不同。M3 SDK ZIP 为 `b57927c877c41d81c6407f0703d204640c420e1491646ea2c76eccafb7f0e8a7`，M0 为 `9694e68d6cf28df75eb27985afbfd495145b4a728cfdb7be82eb58b98b15619e`。禁止互换供应或把后续长测计作 SDK4 成绩。

复核时按下表选择输出。对应 `command-*.json` 保存原参数及退出码，复跑另选全新输出。早期副本缺锁引用、Makefile、测试或消费者文件以及 Windows 对 C1 的拒绝保留为诊断。最终使用同提交补全的读取器输入，未对 R1 传候选授权。

| 输出 | SHA-256 |
| --- | --- |
| `replay-24-d.json` | `94b6cf59d70c825ff652444e9ce89620bd33b16d2f6a5337b10b88d61f6957cb` |
| `replay-25-c.json` | `cf18ecdb449dd016c909c2ac99bc4be8d4413b84e151e0e87c2228bade7496a0` |
| `replay-26.json` | `26079bf6e64abd9c4990a9979d1a989ed6503556b2ce29d8684681244abb2c07` |
| `c-replay.json` | `18d0fbd3964e919bd8e08ef3a3e14dcd938f64ef7d3571da05578d84e67772c0` |
| `owners.json` | `e45117a61362423b5aacd6f1fbf91c15ebedb406089f1f8722b8960b45b0df30` |
