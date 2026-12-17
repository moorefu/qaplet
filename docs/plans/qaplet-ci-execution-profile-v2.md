# Qaplet CI Execution Profile v2

## 开发、集成、候选晋级与发布分级实施任务书

> 2026-12-17 快速迭代决策优先于下文旧调度要求，适用于开发、main、Nightly、Alpha 与 Beta，至 RC 或新决策为止。Full 只执行功能回归。长期资源验证、万轮混合、1h/24h Soak、Extended Endurance 与完整 Benchmark 均须独立手动选择，不在 CI 或本地自动补跑。未执行记为 deferred 或 not-run，已有失败保留。RC 与稳定版仍需另行完成全部适用资格。
>
> 第二轮轻量化以第 7 节为准，覆盖旧的 L1–L5 默认调度。Development 的 Push 目标 3–5 分钟，Integration 的普通 PR 目标 10–15 分钟，Docs 目标 2 分钟。时间是观测目标，超时不签发成功。Qualification 为完整功能资格，Release 另含正式发行与长期稳定性资格。

- 2026-12-16 [S0 基线](qaplet-release-roadmap.md#s0)保持 C。[CI01–CI04 托管验收](../reviews/qaplet-ci-p0-hosted.md)已完成，C 与 P0 经 #12 合入 main。保护配置未确认，P1 另行验收。当前入口见[现行 CI](../development/ci.md)。
- 适用仓库为 <https://github.com/moorefu/qaplet>。#12 合入后的 main 基线为 `001d2a39`。受验 C 为 `4ec3f1e3`，本地 `f49e1778` 晋级 C，`b4a4f44e` 仅追加 `AGENTS.md`。
- [联合实施提示词](qaplet-ci-and-release-pstack-agent-prompt.md)规定工作顺序。[发行路线](qaplet-release-roadmap.md)、[v1.5 实施计划](qaplet-v1-implementation-plan-v1.5.md)、[现行执行优化](qaplet-v1.5-execution-optimization.md)、[输入锁](../development/input-lock.md)和[证据合同](../development/evidence.md)界定验证责任。
- 优先减少重复执行和反馈等待。稳定候选仍须完成适用产品合同。

## 0. 给开发 Agent 的执行指令

请在真实 Qaplet 仓库中实施 CI 执行效率优化，不要只提交新的设计文档。

先核对当前分支、未合并工作、实际 CI、Fast/Cross/Full 入口、required checks 与构建和评估器身份。保留已验 B/C 的完整资格证据及首次失败。复用并验证已有等价改造。

本任务优先完成 P0：普通开发不自动运行扩展长测；M3 能力纳入风险分类；开发反馈与正式晋级分离；提供可执行的定向测试入口和必需门禁的负向验证。P1 再解决重复供应、同身份失败重验和关键路径。每阶段均交付真实代码、测试和性能观察。

本轮独立候选 `codex/ci-p0` 从 `b4a4f44e6f5fae5ed213fc86176cdc094b47e11e` 起步。分开审查 C 晋级和 CI 改造。新策略须核验选择、构建、评估器、实际执行和准入结果，不能将旧成绩改签给新提交。

遇到确需决定的合同降级、发布范围变化、权限和安全风险才报告用户决策；其他工作持续执行。按仓库规则申请必要的 CI 运行、push、PR 和合并授权；不擅自修改保护规则、合并 main、打标签、发布版本或删除证据。

## 1. 背景和问题

M0–M3 已积累统一输入锁、C SDK、双架构 APE、五原生平台、真实 ARM64 64 KiB 内核、固定 Node Oracle、真实 Commander/Clack、生命周期、离线构建和严格证据回读等资产。

现有设计已经有 Local/Fast/Targeted Cross/Full/Release 的概念，但实际执行存在偏离：M3 新增文件没有完整纳入原来的风险分类；M3 工作流独立按分支运行；依赖升级分支每次 push 强制扩展耐久；同一提交因个别失败重复执行成功的平台和长测。M4–M8 将继续扩大测试面，如果不调整执行策略，CI 成本会随能力集合增长而快速上升。

优化目标不是减少测试资产，而是使每个测试有合适的触发阶段、作用域和可验证的结果。

## 2. 调研事实与实际耗时基准

以下是 2026-12-15 调研时保留的 GitHub Actions Job/Step 样本，代码对照固定在 `1027869be543cd6d136423caa0767a65d62f55af`。墙钟包含排队、供应及调度。累计 Job 执行分钟按各作业时长求和，单列跳过、未结束和异常时间。实施时保留原始 API 数据并按同一口径复测。

### C 的改造前状态

- [U04 和 U08](qaplet-m3-dependency-upgrade-plan.md) 均已完成。C 固定 Cosmopolitan 5.1.0 重发资产 `880037446`、QuickJS `1cbb32a0` 和 Embed SDK ABI 1。回退点为 B `ebf883f3`、A `998e8a41`。新旧资产、锁、SDK 配方和评估器的完整摘要见 [S0](qaplet-release-roadmap.md#s0)。
- [M0 Full 49497992601](https://github.com/moorefu/qaplet/actions/runs/49497992601) 和 [M3 49497992466](https://github.com/moorefu/qaplet/actions/runs/49497992466) 证明受验 C 的依赖迁移范围。[严格回读](../reviews/qaplet-m32-full-validation.md)保留五原生、实际 64 KiB、断网、原版应用、万轮及一小时结果。S0 没有改造后样本，远端新执行为 `not_run`，无提速结论。
- 六个工作流在本地晋级时仅撤销临时授权。M3 对依赖升级分支的 push 仍触发扩展耐久。受验 M3 工作流 SHA-256 为 `1d30de950d8461d1e7374ec51d1714748589fa128140c7ff74e115e43b44b6f6`，隔离起点为 `df6924917a66e61b6de11a3b6ecbcaebc7b16e02271c1d8f375a690d288d87e5`。两者的原件须按各自 workflow、ref、授权与锁验证。

### 2.1 M0 Full

| 提交 / Run | 结果 | 墙钟时间 |
|---|---|---:|
| `998e8a41` / [49142650495](https://github.com/moorefu/qaplet/actions/runs/49142650495) | success | 39.3 min |
| `10816d46` / [49347707426](https://github.com/moorefu/qaplet/actions/runs/49347707426) | success | 58.1 min |
| `983ddbd0` / [49374016737](https://github.com/moorefu/qaplet/actions/runs/49374016737) | success | 102.9 min |
| `1027869b` / [49411860268](https://github.com/moorefu/qaplet/actions/runs/49411860268) | success | 45.4 min |

以历史样本 `49411860268` 拆分各 Job 的执行时间。

| Job | 实测耗时 |
|---|---:|
| tier-plan | 0.3 min |
| portable-build | 11.5 min |
| disconnected rebuild / supplier refusals | 3.0 min |
| Linux x64 native-startup | 2.1 min |
| Linux ARM64 native-startup | 2.1 min |
| Windows x64 native-startup | 3.8 min |
| macOS ARM64 native-startup | 5.4 min |
| macOS Intel native-startup | 14.8 min |
| ARM64 64 KiB full-system guest | 16.8 min |
| startup-matrix / full-core / build | 合计约 1.4 min |

该次累计已完成 Job 时间约 61.6 分钟。主要关键路径是 Ubuntu 供应、macOS Intel、实际 64 KiB 来宾以及调度等待，而不是最终证据聚合。

### 2.2 M3 完整验收与扩展耐久

样本 [49394159569](https://github.com/moorefu/qaplet/actions/runs/49394159569)，固定提交 `983ddbd0`，墙钟约 101.9 分钟，累计 Job 时间约 341.0 分钟。该次整体失败，不能作为正式通过证据。

| Job | 耗时 | 结果 |
|---|---:|---|
| supply | 8.7 min | success |
| oracle-inputs | 0.3 min | success |
| native Linux x64 | 17.6 min | success |
| native Linux ARM64 | 17.8 min | success |
| native Windows x64 | 22.4 min | success |
| native macOS ARM64 | 31.5 min | success |
| native macOS Intel | 69.3 min | failure |
| extended-endurance Linux x64 | 80.3 min | success |
| extended-endurance Windows x64 | 93.1 min | success |

两个扩展耐久 Job 合计 173.4 runner 分钟，占总量约 50.9%。其中 10,000 次混合循环分别约 18.7 / 32.3 分钟；一小时 Soak 分别约 60.1 / 60.1 分钟。**约一半的节省对应移出整个扩展耐久（万轮 + 一小时），不是仅移出一小时 Soak。**

Intel macOS 样本包含 Legacy 9.9 分钟、Oracle 15.6 分钟、独立 CJS root 5.4 分钟、生命周期 4.9 分钟、包外 CJS 4.7 分钟；不能据单次样本推断所有失败的真实原因。

### 2.3 同提交反复全量执行

`983ddbd0` 的三个 M3 Run：

| Run | 累计 Job 分钟 | 整体结果 |
|---|---:|---|
| [49374016389](https://github.com/moorefu/qaplet/actions/runs/49374016389) | 314.2 | failure（含取消作业） |
| [49382143251](https://github.com/moorefu/qaplet/actions/runs/49382143251) | 295.2 | failure |
| [49394159569](https://github.com/moorefu/qaplet/actions/runs/49394159569) | 341.0 | failure |
| 合计 | 950.4 | 约 15.8 runner 小时 |

三轮的 Linux/Windows 扩展耐久 Job 都成功，但不同平台、制品传输或其他测试的失败导致重复运行。每轮独立供应产物仍必须验证身份相同，不能只凭同一 Commit 或 Job 成功就拼接证据。

### 2.4 S0 起点的主要缺口

1. `scripts/ci_tiers.py` 的风险分类覆盖 M0–M2 较多，新增的 `src/node_*`、部分 `scripts/m3_*`、M3 fixtures 和能力矩阵更新容易被归为未知或全部验证工具变更，从而触发 Full。
2. `m3-acceptance.yml` 在 M3.1 升级分支 push 自动运行五原生和 `extended-endurance`，没有使用相同的能力组和阶段选择机制。
3. `m0.yml` 的 portable-build 与 M3 的 supply 分别获取工具链并构建公共 SDK、APE 和 Loader。需核对配方及封存差异，公共部分有去重潜力。
4. M0 的 64 KiB 来宾选择等待原生矩阵，Intel macOS 等不影响 ARM64 页选择的作业可能延长关键路径。
5. `ci_tiers.py` 中 Node compatibility、runtime soak 的历史 `not_implemented` 记录需要同步真实已实现范围；不能将历史标签直接当作当前能力证据。
6. 已有 Fast 原件复用、输入缓存、严格读取、CI 效率观察等机制未充分用于 M3 路径。优先复用，不再实现第二套。

以下链接保留历史调研提交。实施时另对照隔离起点的 [Planner](../../scripts/ci_tiers.py)、[M0](../../.github/workflows/m0.yml) 和 [M3](../../.github/workflows/m3-acceptance.yml)。

- [ci_tiers.py](https://github.com/moorefu/qaplet/blob/1027869be543cd6d136423caa0767a65d62f55af/scripts/ci_tiers.py)
- [m0.yml](https://github.com/moorefu/qaplet/blob/1027869be543cd6d136423caa0767a65d62f55af/.github/workflows/m0.yml)
- [m3-acceptance.yml](https://github.com/moorefu/qaplet/blob/1027869be543cd6d136423caa0767a65d62f55af/.github/workflows/m3-acceptance.yml)
- [CI 说明](https://github.com/moorefu/qaplet/blob/1027869be543cd6d136423caa0767a65d62f55af/docs/development/ci.md)
- [既有执行优化](https://github.com/moorefu/qaplet/blob/1027869be543cd6d136423caa0767a65d62f55af/docs/plans/qaplet-v1.5-execution-optimization.md)

## 3. 目标、非目标与不变量

### 3.1 目标

- 普通日常开发推送不再等待完整 M0/M3 平台矩阵和扩展长测。
- 高风险修改先得到尽早的真实编译和定向反馈，在合入或晋级前满足其必需门禁。
- 所有 M3–M8 新能力使用同一测试选择和阶段模型，避免新增里程碑永久新增一套全量 push workflow。
- 一次固定供件尽量只构建一次；同身份的有效结果优先复用；失败优先定向重验。
- 维持原有平台、资源、安全、SDK、Node 行为、离线构建和供应链门禁。
- 用改造前后实际耗时和验证样本衡量收益，而不是以生成脚本数量或 CI 绿色数量为目标。

### 3.2 非目标

- 不引入新 CI 平台、工作流 DSL、数据库、通用治理框架或外部编排服务。
- 不重写现有 M0–M3 测试、严格证据系统、工具链锁和构建器。
- 不修改 QuickJS/Cosmopolitan 目标版本，不扩大 M4–M8 产品功能。
- 不通过删除测试、放宽 deadline、资源预算或失败阈值、隐藏原件来换取提速。
- 不因某阶段未运行全矩阵就宣称已经通过全矩阵。
- 不将 `selected_pending_validation` 提前改成 `pinned`，不自行改变 `release_ready`。

### 3.3 不变量

- 同一 APE 字节跨声明目标执行；原生与全系统 QEMU 证据分开。
- 固定输入、独立摘要、依赖及配方闭包、SDK 与消费者真实身份、原始日志可回读。
- 失败、取消、超时、缺件、必需 skip/not_run 都不聚合为通过。
- B/C 晋级按各自已验范围保留。M2 历史独立判定、M8 24h 与不可变镜像仍待完成。
- 一小时 Soak、万轮混合和 24h 是不同门禁，不能用缩短样本替代正式要求。

## 4. 双维度调度：验证范围与交付门禁

保持现有 `scripts/ci_tiers.py` 作为统一计划入口，演进现有输出字段或最小扩展，不另造同义配置。

### 4.1 Change Scope：测什么

根据实际 diff、组件依赖闭包、影响的平台、公共接口、资源所有权、构建和测试配方、风险情况决定能力组及必要测试。

### 4.2 Gate Level：何时必须测完

根据开发、集成、里程碑验收、依赖晋级、预览版和正式发行的目的确定必需验证深度。必须区分：

- **反馈计划**：此次 push 要快速发现什么问题。
- **准入计划**：该提交在合入、晋级或发布前必须完成的所有合同。

高风险变更可以先执行开发 Fast，但不能以 Fast 通过代替 Full 准入。未知路径/无法取得真实 diff/不确定依赖影响时，保守要求完整适用准入范围；若提供快速初筛，仍须明确保留未完成门禁。

计划只表示选中范围，不是测试成绩。任何开发者传入的 `--group`、`--platform` 或低等级请求不能降低必需准入风险。手工诊断结果可记录为局部证据，不得变成全范围通过。

### 4.3 建议六级

| 级别 | 用途 | 默认工作负载 | 优化目标（墙钟） |
|---|---|---|---|
| L0 Local | 本地编码/Agent 每个小改动 | 热缓存、受影响合同、最小 C/CLI、少量循环 | 30–90 s（热反馈） |
| L1 Development Fast | 普通开发 push | Ubuntu 真实编译、Linux 公开合同、受影响 Node/SDK、短循环 | 3–8 min |
| L2 Targeted Cross | 平台或资源边界改动、功能票关闭 | 单一供件、受影响平台和能力组、必要负测 | 5–20 min（常见定向） |
| L3 Integration | 集成 PR / 功能分支合入 | 完整受影响组及组合合同、适用原生平台、1,000 生命周期/100 混合 | 15–40 min（普通集成） |
| L4 Candidate Qualification | 里程碑关闭、依赖晋级、固定发布候选 | 完整适用 M0–M3/新增组、五原生、真实 64K、离线、万轮、一小时、严格回读 | 80–110 min；结构优化后再争取 70–90 min |
| L5 Release | 发行准入 | 按版本合同完整验收、供应链及安全；M8/正式 v1 的 24h 长测 | 24h 以上（含 M8 长测的范围） |

这些是目标预算，不是承诺或 timeout 值。首次下载/物化、Intel macOS、64K QEMU、runner 排队或高风险变更可能超出预算。预览发行必须有明确范围的发行准入合同；不得自动认定所有 0.x 都需要 M8 24h，也不得把预览版当作绕过已明确安全/平台/耐久门禁的途径。

现有 `fast/cross/full` 的 CLI 与 required check 名称尽可能保留：Fast 对应 L1，Cross 覆盖 L2/L3 的适用范围，Full 对应 L4 的完整基础合同并按当前阶段补齐 Node/耐久等能力组。新增 stage 表达的是准入目的，不应让旧 Full 历史证据的含义悄悄改变。

## 5. 验证矩阵

`定向` 只代表按影响范围选中；`完整` 指当前阶段已实现且承诺的合同集合，而非所有规划中未实现功能。

| 验证 | L0 | L1 | L2 | L3 | L4 | L5 |
|---|---|---|---|---|---|---|
| 静态/构建/输入检查 | 定向 | 是 | 是 | 是 | 是 | 是 |
| 产品真实构建与公开行为 | 增量/已验供件 | 是 | 是 | 是 | 是 | 是 |
| Node Oracle | 定向 | Linux 定向 | 受影响组/平台 | 适用完整 | 完整 | 完整 |
| 包外 C SDK | 冒烟 | 冒烟/定向 | 定向 | 适用完整 | 完整 | 完整 |
| 五原生平台 | 不默认 | 不默认 | 按风险 | 按准入风险 | 是 | 已声明目标 |
| 实际 ARM64 64K | 不默认 | 不默认 | 高风险定向 | 高风险必需 | 是 | 已声明目标 |
| 生命周期 | 短样本 | 短样本 | 定向 | 1,000 | 1,000 或正式合同 | 正式合同 |
| 混合循环 | 短样本 | 短样本 | 定向 | 100 | 10,000 及适用合同 | 正式合同 |
| 一小时 Soak | 否 | 否 | 诊断可选 | 非默认 | 正式适用 | 正式适用 |
| 24h Soak | 否 | 否 | 否 | 否 | 非默认 | M8/正式 v1 必需 |
| 断网双构建与拒绝 | 否 | 否 | 构建相关 | 按风险 | 完整 | 完整 |
| Fuzz/安全/故障 | 定向 | 快速 | 定向 | 适用回归 | 适用完整 | 发行合同 |
| SBOM/License/归档留存 | 否 | 否 | 定向 | 检查 | 检查与记录 | 发行合同 |
| Evidence | 本地 | 严格身份 | 严格身份 | 准入汇总 | 完整严格回读 | 独立发布判定 |

开发短循环需使用真实产品行为且明确注明实际次数，具体数量通过测量确定。不能用 10 或 100 轮代替历史 1,000/10,000 的正式通过声明。

## 6. 能力组、依赖闭包和选择规则

建议以现有测试脚本与合同目录建立最小可维护的组映射，不复制 fixtures 或重新发明测试框架。先检查是否已有等价入口；扩展原有入口即可。

| 能力组 | 测试/行为范围 | 主要依赖或扩散 |
|---|---|---|
| engine | QuickJS、GC、Promise、执行中断、OOM | SDK、modules、所有 JS 能力 |
| modules | ESM/CJS/JSON、package resolver、身份/缓存 | FS/path、engine、packaging |
| files | FS、Path/URL、权限、链接、错误语义 | modules、streams、packaging |
| buffer-stream | Buffer、TypedArray、Streams、背压 | engine、I/O、network、large-assets |
| process | spawn/execFile、stdio、信号、取消 | loop/work、TTY、resource lifecycle |
| terminal | TTY、readline、PTY、Console | process、streams、真实交互应用 |
| sdk | 公共 API/ABI、包外 C、Native Host | 公共接口和实际实现闭包 |
| applications | Commander、Clack、后续声明真实应用 | Node、FS、TTY、模块解析 |
| endurance | 生命周期、混合资源、物理退役、Soak | 所有影响资源责任的能力组 |
| toolchain-build | 输入锁、cosmocc、QuickJS 源码、Loader、APE 配方 | 完整平台、离线和产品资格 |
| evidence | 原件传输、选择、回读、门禁、负向身份 | 对应评估器及其产品准入 |
| network（M4） | DNS/TCP/TLS/HTTP/Fetch/SSE/WS、协议安全 | loop、buffer-stream、crypto、取消 |
| packaging（M5/M6） | QJB/VFS/ZIP、pack/compile、原生 Host | modules、FS、资源预算、ABI |
| large-assets（M7） | ZIP64/mmap/pread、64K 对齐、外置包 | packaging、engine buffer、OS ABI |

可按实际结构合并或细分，但避免为每个 test 文件都建立新的能力组。新增能力在实际实施前登记 `planned/unsupported`，已有实现按真实合同声明，不能自动扩展 `verified`。

### 6.1 最小路径案例（必须有正负测试）

- 普通 README/说明文档：文档检查，无产品重建；若编辑实际验收合同、生成输入、发布政策或构建被引用文档，必须按依赖闭包提升验证。
- `src/node_path_prelude.js` 及相关路径模块须做 Linux Path/URL 快测，按 Windows 路径影响补充真实 Windows 对照，集成时覆盖完整受影响语义。
- `src/node_files_windows.inc`：Windows FS、权限、错误码、async file/close/资源账本，必要时共享 FS/模块合同。
- `src/node_stream*`：Buffer/Streams、背压、取消，检查 process/network 依赖。
- `src/process.c`、`src/loop.c`、`src/work.c`：原生资源高风险，按实际共享边界选择多平台，正式准入完整适用生命周期/耐久。
- `include/qaplet.h` 等公共头：编译/ABI 初筛 + 必需 Full 准入，不能用手工 Fast 降级。
- QuickJS patch/source lock、Cosmocc lock、Loader、构建配方：所有受影响消费者完整晋级合同。
- 仅评估器、CI 编排变更：验证真实计划、选择、执行、原件和负例；若影响 Full 证明规则，候选必须重验新规则。
- 新文件或未知风险、删除/重命名路径、缺少 base/head：不能静默忽略或默认低风险。
- M4–M7 新能力：建立相应组后才选择，避免新增历史路径一律 Full 的问题。

仅路径名不是可靠依赖证明。以明确的实现/测试/配方依赖、组关联与保守默认组成有限规则，禁止未经验证的智能猜测式选择。

## 7. 触发策略和准入控制

| 事件 | 默认执行 | 额外要求 |
|---|---|---|
| 开发分支及 main push | Development | 只做 Linux Fast 或精确范围检查，PR 可接管同头反馈 |
| 文档/无关改动 | 适用轻量检查 | required check 必须有明确不适用收据 |
| 普通 PR | Integration | 一份 M3 供件，Linux x64 和 Windows x64，按影响选择功能和短循环 |
| 提升级别或手动 Full | Qualification | 高风险及手动完整功能验证保留五原生、64 KiB 和离线合同 |
| 显式 candidate qualification | L4 | 精确提交、锁、范围、批准身份，执行完整适用合同 |
| RC/tag/Release | L5 或该版本明确的发行门禁 | 固定发布组合，签发独立发布结论 |
| 单一失败诊断 | L1/L2 定向或同 Run failed jobs rerun | 不覆盖原失败，不误称全量通过 |

暂停每日自动 Full。RC tag 保留 M0 Full 与 M3 五原生。RC 缺少另行手动取得的适用长测原件时不得晋级。

移除 `codex/m3.1-cosmocc-5.1.0` 的普通 push 无条件 `extended-endurance` 触发，应有明确 replacement（手工 qualification/发布候选/既定耐久计划）。检查 workflow_dispatch 在默认分支可用的条件、分支准确授权、固定候选摘要和 `GITHUB_REF`/`GITHUB_EVENT_NAME` 核对。不能通过伪造授权、伪装事件或改成 pinned 使候选通过。

### 7.1 required checks

保留现有始终执行的 M0 `build` 最终门禁及受保护的 check 名称。对 M3 和后续组确保准入同样可审查：

- 计划阶段失败、已选必需 Job 缺失/失败/取消/超时/跳过，必须阻断相应门禁。
- `not_selected` 只用于已证明不适用或本次非准入范围；区分 `pending_required`、`not_run`、`blocked`、`failed`、`cancelled`、`pass`。
- 未执行所有高风险准入项时，开发检查可以表明局部成功，但不得让合入或晋级检查显示完整成功。
- 不使用 workflow 路径过滤导致 required status 永远 pending 或因条件 skip 被误判成功；具体语义结合现有 GitHub 保护配置验证。
- 只有有效候选完整满足必需集合后才可执行原有晋级/封存步骤。不得自动合并或发布。

## 8. P0：快速减负（优先交付）

### P0-1. 移除日常 push 的扩展长测

修改现有 M3 工作流触发逻辑，将 10,000 mixed 与 1h Soak 移到独立手动路径。保留现有 `native-and-soak` 或等价入口，并确保必需门禁读取到真实选择和结果。

模拟与实际普通 push 均不得启动 `extended-endurance`。显式 L4 candidate 仍选择 Linux/Windows 两端完整耐久。手工轻量调度不能签发 L4，已选固定候选不得因普通 push 被取消或降级。

### P0-2. 更新统一 Planner

扩展 `scripts/ci_tiers.py` 的已知路径、能力组、依赖闭包和阶段准入。M3 使用同一计划而非硬编码分支即全量；核查历史 not_implemented 标签并同步实际合同状态。尽量保持现有 plan/gate schema、入口和 tests 兼容。

第 6 节路径表须有可执行的调度测试。未知路径和缺失 diff 保守阻断或要求 Full，高风险 Fast 结果不能降低合入要求。普通说明文档无需触发无关产品构建，涉及配方或验收合同的文档按影响选择。

### P0-3. 提供定向 M3 能力测试

复用 `scripts/m3_ci.py` 及现有 C/Oracle/SDK 脚本，提供明确的选择和执行方式。先做 engine/modules/files/buffer-stream/process/terminal/sdk/applications/endurance 现有组，M4–M7 留接入点即可。

至少实测一次 Linux Fast、一次 Windows FS 定向和一次普通集成，稳定候选另取完整适用门禁证据。记录实际执行组、未选组和未完成的资格门禁。必须使用真实构建或已核验供件，计划与语法检查只证明自身范围。

### P0-4. 门禁负向测试和时延测量

更新原有测试（如 `test_ci_tiers.py`、`test_workflow_m3.py` 等现场实际文件）和 CI 文档。证明被选必需作业的失败、取消、skip、缺件不能变成成功；文档轻量、正常 push、PR、candidate、RC 均有正负测试。

至少取得有缓存普通开发和定向 Cross 的真实样本。若暂不可运行远端，分别报告本地实测和远端 not_run，不能用构造的事件 JSON 宣称 Actions 已提速。

P0 可以独立交付；不以 P1 的 producer 合并或复杂证据复用作为 P0 的前置。

## 9. P1：供应去重、重验及关键路径（基于实测逐项实施）

### P1 增量调度与 PR #14 回归

#14 的 Push [49962430589](https://github.com/moorefu/qaplet/actions/runs/49962430589) 首次建分支时把 2,348 项当作新增，选择 Fast 和 M3 定向。PR [49962472885](https://github.com/moorefu/qaplet/actions/runs/49962472885) 在五份 Markdown 中把中文 README、CHANGELOG 和路线图归为未知，选择 Full 和双端 extended。保留原事件及首次结果，用原版本回读历史 plan_id。新版先区分执行范围与资格。

| 范围 | 调度和证据 |
| --- | --- |
| Docs | 真实差异仅含普通文档。保留 scope、tier-plan、M3 gate、build 和效率记录。在 tier-plan 离线校验链接、锚点、格式、版本、摘要和命令示例，上传 docs.json。示例仅做静态核对，未运行产品 |
| Fast / Targeted | 普通分支反馈和适用平台定向。仅在已找到同仓、同工作流、同分支和同头、指向默认分支且包含全部相关差异的 PR 运行时，Push 才把重复产品反馈交给该运行。build 再核对该运行与跳过状态，资格仍待验 |
| Integration | PR 测试合并提交独立选择，M3 严格回读。Push 头的成绩不转签给 PR |
| CI Policy | 仅对本次审查固定的调度、对应测试和说明差异执行双架构 Foundation、全套合同和 workflow-tools。权限、构建配方、产品、未知或混合改动不得使用此范围 |
| Full | 日常 schedule、匹配的 RC 标签、手选 `full` 或 `functional-full` 做完整基础回归及 M3 native。高风险 PR 的 functional 模式还要求同次 16 件原件、五原生、四组实际 64 KiB 回读，保留 1,000 生命周期与 100 混合。full-qualification 单独待验 |
| Endurance | 仅手动 M3 `native-and-soak` 选择 Linux 和 Windows extended。保留同次运行、尝试和原件约束。历史 extended 回读不变 |

本次调度迁移锁定 `POLICY_DELTA`，由已审查起点和终点的 Git 原始差异计算，逐项绑定路径、模式、状态及前后对象。为避免自引用，仅将新 Planner 的该摘要行规范化后再取 SHA-256。审查包必须核对完整差异和锁值。任何额外改动均回到常规风险分类。该锁不授权下一次更新。

新分支取完整历史中与默认分支的唯一 merge-base。已有分支同步默认分支时，仅排除普通文件路径、模式、状态、前后 Git 对象完全相同的上游增改，保留 imported_paths。双语预览说明随中文 README 落地启用，之前仍检查文档结构和链接。查重复算累计 PR 的敏感路径及产品范围，另存 feedback.json。缺少基线、未知输入、删除、重命名和模式变化保守处理。SDK、许可证、发行材料、机器合同及路线图的 M2 验收和 §11–12 变更保留完整准入。默认分支、手工、定时、标签和 PR 不委托。查不到对应 PR 时照常反馈，已启动的作业不取消。先 Push 后开 PR 可能仍有两次供件，需据实记录。效率观察保留每次两次元数据请求，普通产品分支查重另用一次，命中再复核一次，Docs 不查重。统计 Runner 时间按非跳过作业的实际区间求和，与账单分钟分开。

固定环境的基准、万轮混合、1h 和 24h 使用已有独立 Harness 实验线。固定源码、锁、配方、供件、环境、负载与回执，保留原始资源记录。实验结果不补签正式资格，24h 仍按 M8 与发行合同执行。替代现有资格运行需另审。

### P1-1. One Producer, Many Consumers

[C 的 SDK 对照](../reviews/qaplet-m32-full-validation.md#身份和复核)显示两份供应的 CLI、公开头与双架构静态库一致，整包各 958 项中有 16 项不同，涉及 map、日志、测试 Host 与清单。CI06 先比较 `m0.yml` portable-build 和 `m3-acceptance.yml` supply 的输入、配方、编译参数、SDK 布局和字节身份。未证明等价前不得交换 Host 或整包，也不能用断网双构建的六项相同结果推断完整 ZIP 可复现。

建议公共 Ubuntu 供应一次获取与验证 QuickJS/Cosmocc/Zig/Helper，一次构建可共享的 APE/SDK/Loader，形成不可变供件 Manifest。M0/M3 及 M4–M7 后续消费者分别下载/核验所需文件；测试 Host、故障探针、页检查等专用制品独立构建并绑定公共供应。

优先复用现有 CI 工作流、可复用 job 或供件接口；不要求引入新的跨仓服务。若公共配方不等价，保留独立构建并记录理由。保留真实离线双构建/供应拒绝验证；不能把有意独立重建当成重复任务删除。

验收：实际供应计数、组件 SHA、平台消费、构建前后锁、包外 C、原件和负例通过；所有消费者都指向真实唯一生产者；错误/旧 SDK、替换 Loader、缺组件被拒绝。报告两条工作流改造前后的公共构建次数和耗时。

### P1-2. 精确重验和有限证据复用

CI05 先验证同一 Run 的失败作业重跑，核实工作流依赖和严格读取器的 attempt 约束。参考 [B 的 M0 第 2 次尝试](../reviews/qaplet-m31-full-validation.md#arm64-64-kib-重试记录)，不能由此推断 M3 支持跨尝试拼接。必要时只做显式、受控的定向重验。

只有证据身份和验收合同允许时，才消费有效历史记录。默认不允许跨提交混用。候选源代码、产品字节、构建/测试/评估器配方、平台、锁或合同变化，重新执行受影响项。已有 Fast 复用及 `ci_evidence.py` 入口优先复用。

至少核验：

- Git repo、完整 source commit/tree、候选授权、事件和 ref。
- 精确输入锁及实际归档、引擎和补丁身份。
- 生产者 commit、recipe、SDK/APE/Loader/专用测试 Host SHA、供件 Manifest。
- 测试夹具、能力组/合同版本、命令、Oracle/npm 和评估器身份。
- OS、CPU、runner/image/kernel/page size、执行方式及必要环境事实。
- run ID、run attempt、job ID、artifact ID、原归档 SHA/size、有效期、完整原始日志与回读结果。

同名归档、相同版本字符串、同一提交、相同 Job 名称或 `success` 状态都不是足够身份。禁止把原来需要同次执行的跨资源/耐久合同强行拼接。不同 attempt 或 run 的证据组合只有在明确合同允许、严格读取器支持且已完成负向测试后才可用于资格验收；无法证明则执行完整候选。

必须保留首次失败的原件和重验记录，不能覆盖失败、选择性抹除失败历史或不断重试直到绿。对不稳定用例分别调查产品错误、测试假设、供应/环境、基础设施等根因；限制自动基础设施重试，不将未知失败归为环境。

验收：同一稳定供件的 Intel macOS 失败重验不会自动重新运行已验证且可合法复用的 Linux/Windows 长测；缺失/过期/变异原件、错误 attempt、recipe/commit/平台不匹配、重复或矛盾报告都拒绝。若目前严格读取器不允许这种复用，先交付同 Run 定向诊断，不声称已支持最终聚合。

#### 增量回读与独立 Quality Lab

2026-12-16 维护者授权对无影响变更实现独立审查的增量路径。通过正负验证和独立审查前，保留现有 Planner、同次运行与尝试限制和 CI05 拒绝结果。首次计划、失败原件和重验分别保存。采集接口出错先重取原件，已开始的资格验证继续完成。

| 变更或用途 | 适用验证 |
| --- | --- |
| 文档、版本元数据、发行清单 | 先比对上列身份和实际产物。无影响时优先回读原件，验证声明、版本、摘要、安装和回滚等受影响项，不默认重做完整 Soak。生成头、CLI 输出或打包字节变化须追踪至实际消费者 |
| 仅读取器或评估器变化 | 以新读取器重新核验原 ZIP、原始日志和拒绝样本，记录新判定与历史执行身份。缺少新断言所需观测时补测 |
| 运行时、工具链、夹具、执行环境或合同变化 | 按受影响供件、负载和平台补验。无法证明等价或原件冲突时拒绝复用，按原合同补齐。Darwin C9 修复涉及原生夹具，不享受元数据例外 |
| 长期质量 | 日常 CI 保留功能、兼容、边界和短周期回归。逐步用既有 Benchmark & Endurance Harness 在固定环境执行基准、万轮混合、1h 及适用的 24h。先验证固定供件、环境、原始采样、资源账本与严格回读，再迁移执行位置 |

每次回读保留旧执行和新候选各自的源码、输入锁、配方、供件及负载摘要、平台、评估器、验收身份和影响判定。不得把历史成绩改签为新运行。Quality Lab 沿用现有 evidence 入口和各自合同，短样本仅供诊断。迁移不改变准入责任、持续时间、计数或版本要求。

### P1-3. ARM64 64 KiB 关键路径

调查 `page-plan` 为什么等待全部五原生。若页大小选择只依赖原生 Linux ARM64 真实测量及固定供件，可仅等待该必要数据，并与 Intel macOS 等并行；对于明确要求且缺少真实覆盖的 64K 来宾，也可在供件确定后直接安排受控完整系统 QEMU。

保留原生/完整系统 QEMU 的身份、实际页测量、独立 Loader、补丁和消费者验证。不使用 qemu-user 替代真实 64K 内核，不把页选择计划当作已执行结果。不要为了并行而重复运行可证明不需要的来宾。

### P1-4. Intel macOS、Oracle 与耐久分片

先定位实际耗时（runner queue、工具获取、legacy、Oracle、CJS root、生命周期、包外 C、artifact）。对真正独立且不共享状态的重组进行有限分片；推荐最多几组，而不是把每个 test 变成独立 Job。独立根、终端、资源观察及环境隔离合同不能丢失。不能缩小超时、减少次数或删除诊断以获取表面速度。

万轮 mixed 和一小时 soak 若合同不要求同一 Runtime 或连续状态，可分别消费同一个精确供件并行运行。必须证明独立性、资源隔离、原始报告完整和最终门禁同时等待。将 90 分钟级长测关键路径向 60 分钟级推进是实验目标，不是已实测结果。若新增 runner 竞争使整体更慢或破坏证据，则保持原串行设计。

### P1-5. 缓存及取消策略

- 保留现有内容寻址输入、精确锁、独立 SHA/size/组件校验、原子物化和坏缓存拒绝。
- 优先分析统一锁包含 recipe 变化导致的输入缓存失配。可分离稳定原始输入缓存与产品构建缓存，但实际身份必须完整核验；不得宽松匹配旧工具链或自动 fallback。
- 只允许受信任上下文写入可信缓存；PR cache 和非可信 artifact 仍按现有安全边界处理。
- 旧 Fast/Targeted 可以由同分支、同作用域的新开发提交取消。显式固定候选、RC、Release、需要保全的失败诊断不被无关 push 自动取消。
- 避免同一候选同一能力/平台重复排队；完整候选保留独立身份，不用普通分支 concurrency group 将其误取消。
- 记录冷/热缓存、下载/物化、真实编译、测试、传输和队列。不得用伪造或隐藏的 cache hit 证明执行。

## 10. 现有文件与实施边界

先审计真实文件路径；以下是调研时已存在或计划中的主要改造点，不要求机械新增所有文件。

| 文件 | 主要工作 |
|---|---|
| `scripts/ci_tiers.py` | 统一 scope、risk、stage、group、准入集合与门禁 |
| `.github/actions/ci-scope/` | 复用共享作用域入口，核对传递依赖 |
| `.github/workflows/m0.yml` | 保留 Fast/Cross/Full、required build，优化公共供件与 64K |
| `.github/workflows/m3-acceptance.yml` | stage/group/platform/workload 选择，移除普通 push 强制长测 |
| `scripts/m3_ci.py` | 复用现有 lane，提供明确选择、报告与验证 |
| `scripts/ci_evidence.py`、现有严格 Core/M3 reader | 有界查找、原件复用、attempt/定向重验、必需覆盖判定 |
| `scripts/sdk.py`、`scripts/startup_loaders.py`、`scripts/build_ape.py` 等 | 仅必要的供件和配方适配 |
| `tests/contracts/`、现有 native/Oracle fixtures | 调度、身份、失败传播、风险选择和真实运行回归 |
| `GNUmakefile`、`scripts/dev.py` | 复用现有 `check-fast`、`test-*` 入口，原 `Makefile` 受输入锁约束 |
| `docs/development/ci.md` | 生效策略、使用方式、选择及准入语义 |
| `docs/plans/qaplet-v1.5-execution-optimization.md` | 同步新策略，保留历史基准 |
| `docs/plans/qaplet-release-roadmap.md` | 对齐产品版本发行合同 |
| `docs/INDEX.md` | 文档入口 |

注意现有 CI 合同测试可能明确约束 triggers、Fast/Cross/Full、失败传播、concurrency 等。先阅读其保护目的；有意改变触发策略时，应同步规范与测试且增加等效/更严格负例，而不是为通过 CI 删除旧断言。检查现有保护配置，无法读取时记录，不猜测或擅自修改。

## 11. 开发者使用方式（拟议接口）

以下仅为目标用法，不表示现有命令已经实现。优先通过现有 `make check-fast`、`dev.py`、`ci_tiers.py`、`m3_ci.py` 暴露同等功能，不必逐条创建新命令。

```sh
# 日常热路径
make check-fast

# 定向能力合同（拟议）
make test GROUP=files

# 计划、执行、准入应清晰分离（拟议）
make ci-plan STAGE=development
make ci-plan STAGE=integration GROUP=files
make ci-plan STAGE=candidate
make ci-plan STAGE=release VERSION=0.1.0-alpha.1
```

任何 `plan` 只能输出执行计划，不能产生产品通过证明；实际执行入口必须真的构建或消费经核验供件并运行选中合同。明确说明远端手工调度方式、固定 commit/ref、选定候选锁、如何定向重验与收口。

## 12. 与版本发行路线的关系

| 版本 | 发行范围 | 适用验证 |
|---|---|---|
| v0.1.0-alpha.1 / v0.1.0 | Runtime Preview，C 上的 M3 能力 | Runtime、Node 子集、SDK、声明平台、R1-03 必要补验与 R1-04 安全、来源和发行合同 |
| v0.2.0-alpha.1 / v0.2.0 | QJB/VFS/App Compiler/Portable Application | 现有 Runtime + M5/M6 安全格式、资源、真实 App APE、Native Host |
| v0.3.0 | Connected Application | 增加 M4 网络、TLS/证书、协议、背压和网络资源负测 |
| v0.4.0 | Large Asset Application | 增加 M7 ZIP64/mmap/实际大文件/Windows 与 64K 合同 |
| v1.0.0-rc / v1.0.0 | M8/M9 综合资格与正式发布 | 完整适用平台、24h Soak、Fuzz/安全、供应链、离线、发行证据 |

每个版本维护明确能力及平台清单、实际支持等级、发行 Profile、验收集合和未完成项。工程 M0–M9 与产品版本分开；发布后续预览不能补签未实现或未验收的 M4/M5/M7，新增能力也不能迫使所有日常开发 push 运行其全部正式验收。

[M2 #27](../../.scratch/qaplet-m2/issues/27-strict-m2-evidence-gate.md) 为 `ready-for-agent` / `not_started`，等待 #24–26 正式全范围验收。[v0.1 责任](qaplet-release-roadmap.md#44-v01-发行前任务)由 Q 线跟进。历史 M2、长期不可变镜像、安全、签名与 24h 等合同独立判定。预览需明确范围和批准，`release_ready=false`。

## 13. 证据与准入结果模型（最小演进）

复用现有 plan、receipts、provider manifest、strict reader 和 capability matrix。无需新增数据库或新的证据框架。必要字段按当前 schema 兼容扩展：

```text
ExecutionPlan
  source / ref / event / actual diff
  requested_stage / risk / scope
  selected_groups / selected_platforms / workloads
  feedback_requirements / admission_requirements
  required_pending / reason
  input_lock / build_recipe / evaluator_identity

ExecutionResult
  plan_identity / producer_identity / artifact_identity
  platform / actual_commands / raw_evidence
  actual_group_cases / actual_workload_counts
  pass / failure / blocked / cancelled / not_run / not_selected
  run_id / attempt / job_id / artifact_id
  original_failures / verified_reuses

GateDecision
  exact_candidate / gate_kind / required_contracts
  covered / missing / contradictory / rejected_reuse
  result / remaining_blockers / release_ready_scope
```

字段名称仅为示意，应以既有实现的最小改动为准。对于跨平台、跨组、多 attempt 等聚合，不得用通过数量替代完整必需合同覆盖。保持 fail-closed；所有门禁结论必须能复验，不自动覆盖历史失败。

## 14. 必需验收清单

### 14.1 P0 功能验收

- [x] 对文档、JS 模块、Windows FS、共享 native、公共 ABI、toolchain、未知路径、删除/重命名、无 diff、CI 脚本建立真实计划与正负回归。
- [x] 普通 push 不触发 full-mixed/soak；L4/正式适用 Release 明确选择两端完整耐久。
- [x] 真实 Linux Fast、Windows FS 定向、普通集成和稳定候选各有实际执行证据，分别列出本地和远端未验项。
- [x] M3 使用统一选择且记录实际未执行范围；M4–M7 后续组可按规则接入。
- [x] 手工低等级、缺失/失败/取消/skip 必需项、伪造计划及证据均不能获得更高级别通过。
- [x] 静态检查确认既有 required check 名称保留，工作流无路径过滤，build 始终执行。托管 #9 缺少 macOS ARM64 作业结果和 R12 Fast 被取消时，build 均阻断。删除必需归档 ID 等字段的负例采用离线门禁回放。
- [ ] 合入前另核对仓库实际生效的强制保护。公开接口曾报告 main 未受保护，详细配置查询受限。工作流通过不保证仓库会阻止合入。
- [x] 更新说明与复验方式，确认 B/C 旧结论可追溯、新候选资格集合完整，完成独立审查。

### 14.2 P1 功能验收

- [ ] 共享供件仅在身份及配方等价时复用；专用探针、离线 pair 保持独立。
- [ ] 至少验证一次同身份失败精确重验；未获准的跨 attempt 拼接不通过。
- [ ] 旧/错/缺/坏/过期 archive、recipe/contract/platform 不一致被拒绝，历史失败保留。
- [ ] 原生/64K 正确分类，任何并行化仍保留实际页和完整 SDK 证据。
- [ ] 耐久分片如启用，证明真实独立性、次数/时长、资源账本和联合门禁。
- [ ] 普通开发可取消过时作业，固定 candidate/RC 不因无关 push 被取消。
- [ ] 真实完整候选仍能按原合同结束，不存在计划或快速反馈冒充验收的路径。

### 14.3 工程验收

保持已有 `make check`、现有单元/合同测试、必要真实构建与定向平台验收。影响 CI 调度或证据合同的变更应重新验证其规则和实际执行，按已有 Standards/Spec 审查规范提供最小必要材料。不要因修改 CI 自身而陷入每个小提交反复跑完整产品矩阵；在稳定改造候选取得必要完整证明。

## 15. 效率测量、目标和收益判断

### 15.1 分开度量

- 单次 workflow 墙钟（created 到 terminal completion）、排队和实际执行。
- 各 Job 累计执行分钟（不含跳过、无效时间字段），按 OS/runner 分组；不冒充实际账单。
- 冷输入、热输入、编译、下载、缓存物化、归档上传下载、测试、严格回读。
- 同一 source+recipe 的公共 producer 构建次数、重复成功组/长测次数、失败重跑范围。
- 计划选中与实际运行的组、平台、合同、循环次数，必需欠项和误选/漏选。
- 首个有效开发反馈耗时、集成准入耗时、完整候选耗时、release 时间分别报告。

### 15.2 对照样本

优先使用原项目已有 `CI efficiency observation`、`ci_evidence.py` 和保存的 API JSON。与第 2 节真实历史样本同口径比较，冷/热分开。每个常用 profile 尽量收集 3–5 个可比较成功样本并保留失败和排队样本；样本不足只报告观察值/中位数，不声称稳定 p95 或精确提速率。环境无法获得则标记 blocked/not_run。

| 场景 | 改造前观察 | 改造目标 |
|---|---|---|
| 普通开发重型路径 | §2 中 M0 四次为 39.3–102.9 min，M3 失败样本为 101.9 min | 常用 Fast 3–8 min |
| 单平台修复 | 可能全矩阵和耐久 | 常用 Targeted Cross 5–20 min |
| 集成 | 可能完整重型路径 | 普通 15–40 min |
| 固定完整候选 | §2 的 M3 失败样本仅供定位耗时，成功基准另采 | 先保证正确性，争取 70–90 min |
| 同提交失败重验 | 三轮累计 950.4 runner min | 尽量只重复实际缺失/失败组；身份不符则完整重验 |
| 正式发行 | M8 尚待完成 | 不以缩短必需长测换取速度 |

示例预算：假设每日 12 次开发推送，若都执行约 102 分钟的完整工作流，累计工作流运行时长为 1,224 分钟；若其中 8 次 Fast（6 分钟）、3 次 Cross（18 分钟）、1 次候选（102 分钟），则为 204 分钟，理论减少约 83.3%。这不是实际墙钟、runner 用量或账单，且候选工作可能并发。

日常反馈等待减少 70%–90% 是合理优化目标，但必须以实际对照证据证明；不能为了满足时间指标跳过测试。

## 16. 任务拆分与预算

只设少量工作包，P0 可以独立结束，P1 按风险和实测收益选择。以下为等效工程人时（非 Agent 活跃时长或承诺日期）。

| 编号 | 工作包 | 预算 | 优先级 | 前置 |
|---|---|---:|---|---|
| CI01 | 现状审计、普通 push 与耐久触发分离 | 2–4 h | P0 | 当前基线确认 |
| CI02 | Planner 风险分类、scope/stage、M3 状态同步 | 4–8 h | P0 | CI01 |
| CI03 | M3 能力组、定向真实执行 | 6–12 h | P0 | CI02 |
| CI04 | 必需门禁、负例、测量、文档及独立验收 | 6–12 h | P0 | 贯穿 CI01–CI03，首批收口 |
| CI05 | 失败作业重验、严格同身份复用 | 6–12 h | P1 | P0 验收、读取器约束 |
| CI06 | 公共 Producer、实际组件身份 | 8–16 h | P1 | P0 验收、配方与字节对照 |
| CI07 | 缓存/并发/64K/Intel/耐久关键路径 | 4–8 h | P1 | P0 验收、真实耗时调查 |
| 合计 | | 36–72 h | | |

P0（CI01–CI04）估计 18–36 人时，约 1–2 个有效推进日。P1（CI05–CI07）全部实施另计 18–36 人时，约 2–3 个有效推进日。P1 沿用 CI04 的回归与测量，新增验证计入对应工作包。审批、实际长测与排队会影响日历窗口。

## 17. 从 C 开始的实施顺序

1. S0 保留 [C 基线与证据](qaplet-release-roadmap.md#s0)。集成前重核分支、保护规则、实际差异与审批，避免改写旧授权或把旧候选成绩转给新 head。
2. S1 优先 CI01–CI04。按 §8 和 §14 在独立候选上实测并审查。已授权 P0 专用分支和验证草稿 PR 的必要运行，保护变动、合入与发布仍需另行批准，缺少实际证据时记录 `blocked` 或 `not_run`。若需撤回 CI 改造，用 `b4a4f44e` 的配套入口和工作流复验，继续使用 C。
3. S2 在 P0 后并行推进 Q、P、N。Q 按实测收益选择 P1，同时准备 v0.1 和 M8 持续质量。P 优先 M5 → M6，N 推进 M4。M4–M7 新合同接入统一 Planner。
4. S3 在 M5 索引与资源接口稳定后集成 M7，完成 M8 适用资格与真实发布长测，再按 M9 独立判定正式发行。

## 18. 最终交付与报告格式

必须提交实际代码、必要工作流/配置、测试、文档与证据，而非只有建议报告。

交付物：

- 本实施任务书及实际改造记录（可放在现有 docs/plans 或 docs/reviews）；同步 `docs/INDEX.md`、CI 使用文档、执行优化和发行路线。
- Planner 的真实选择和 required gate 变化、调用入口和对应测试。
- P0/P1 已完成项的真实运行证据、原件身份、失败及未执行项。
- 一份简明的改造前后数据对照报告，建议 `docs/reviews/qaplet-ci-execution-profile-v2-validation.md`。
- 保留原有资格验收方式的迁移/回滚说明；必要时恢复原工作流，不删除旧原件。

最终回复维护者时使用如下内容：

| 项目 | 实际结论 |
|---|---|
| base/head/branch 与工作区 | 精确身份、是否已 push/PR/合并 |
| P0 / P1 | completed / partial / blocked / not_run，附证据 |
| CI 触发及门禁 | 开发/集成/候选/发布各自实际选择 |
| 原有完整验收 | 是否仍能执行、真实验证结果 |
| 开发 Fast/Cross/集成 | 冷热、队列、实际 wall/Job min、样本数 |
| 重复 Producer/耐久 | 改造前后实际次数 |
| 失败精确重验 | 是否支持，身份与负例结果 |
| 未解决问题 | 原因、影响、后续工作、是否阻断 |
| 发布状态 | 实际 scope；未满足不报 release_ready |

结束标准：普通开发能得到分钟级真实反馈；需要高风险准入的工作不会因快速通过而被误合入；固定候选仍能完成全部适用资格测试；CI 实际耗时与重复运行次数能够测量和改进；后续 M4–M8 可沿用相同机制。

**S1 已完成。接续时优先推进 S2 的 CI05 和产品线，沿用原工作流及证据系统。每个稳定改造候选采用必要的定向验证及最终完整验收。**
