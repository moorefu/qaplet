# Qaplet 产品发行路线图与分阶段交付计划

> 第二轮执行分级见 [CI V2 §7](qaplet-ci-execution-profile-v2.md)。普通 PR 的 Integration 可用于合入。完整资格缺项在开发和 Alpha/Beta 期间记为 deferred。未覆盖的系统或架构不得据此宣称已通过发行验证。

> 2026-12-17 快速迭代期按 [CI V2](qaplet-ci-execution-profile-v2.md) 执行。开发、Alpha 与 Beta 的 Full 为功能回归。保留适用平台、资源边界、短周期生命周期、错误处理、安全和分发验收。长测及完整基准独立手动执行，未执行逐项记为 deferred 或 not-run。预览不据此取得正式资格。RC 与稳定版的完整验收要求、历史失败和补验承诺不变。

| 文档属性 | 内容 |
| --- | --- |
| 文档路径 | `docs/plans/qaplet-release-roadmap.md` |
| 文档版本 | v1.6（Portable Application Preview 发布后更新，2026-12-18） |
| CI 进度 | [P0 实测](../reviews/qaplet-ci-p0-hosted.md)完成，C 与 P0 已通过 #12 合入 main。 |
| 编制日期 | 2026-12-15 |
| 发行基线 | [v0.2.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.1) · `1c9cf91be762e4ca880ab2ee9327e5acdfd8fd07` |
| 适用范围 | Qaplet M3 后续实施、v0.1.0 至 v1.0.0 发行规划 |
| 上位文档 | [Qaplet v1.5 总体实施计划](qaplet-v1-implementation-plan-v1.5.md) |
| 配套文档 | [联合实施提示词](qaplet-ci-and-release-pstack-agent-prompt.md)、[CI 执行分级 v2](qaplet-ci-execution-profile-v2.md)、[v1.5 执行优化](qaplet-v1.5-execution-optimization.md)、[npm 兼容路线](qaplet-npm-compatibility-roadmap.md) |
| 状态 | Portable Application Preview 已发布，`preview_ready=true`，`release_ready=false`。下一预览目标为 `v0.2.0-alpha.2`。 |

## 0. 执行摘要

2026 年 12 月 17 日发布了首个公开预览版 [v0.1.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.1.0-alpha.1)。用户可以运行文件脚本、试用 Commander 和 Clack，或通过 ABI 1 将 JavaScript 嵌入 C 应用。见[安装指南](../../README.zh-CN.md)和[更新日志](../../CHANGELOG.md)。

2026 年 12 月 18 日发布了 `v0.2.0-alpha.1`。Commander 可在 Windows 和 Linux x64 从外部 QJB 或独立 APE 离线运行。`v0.2.0-alpha.2` 优先交付只读资源、原生开发者命令和跨平台生成。`v0.1.0` 稳定版的 M2 历史验收、反馈修复和正式判定继续独立推进。

本路线采用两套相互关联但不等价的编号：

- **工程里程碑 M0–M9**：用于管理架构、实施依赖、技术风险和正式验收责任。
- **产品版本 v0.x–v1.0**：用于管理用户实际可获得的功能、制品、支持范围和发布证据。

核心决策建议如下：

1. CI P0 和 Runtime Preview 已交付。后续 CI 优化按实测选择，稳定版继续执行适用门禁。
2. M4 网络能力与 M5/M6 应用发行能力并行开发；优先将 QJB 和独立应用 APE 作为 v0.2.0 的产品价值兑现点。
3. v0.3.0 在 v0.2 上增加已验网络子集，v0.4.0 增加大资源。M8 持续积累质量证据，最终收口 RC。
4. 早期版本采用明确的预览发行合同；正式 v1.0.0 仍需 M9 发布判定及适用的 M8 门禁。不得用 Alpha、Beta 命名掩盖安全缺陷或替代必要验证。
5. 继续采用现有 C/JavaScript + Bellard QuickJS + Cosmopolitan 架构。Rust、动态原生扩展、完整 Node 兼容、复杂 GUI 等不进入当前关键路径。

| 产品版本 | 产品定位 | 对应工程范围 | 状态或原计划累计窗口 |
| --- | --- | --- | --- |
| `v0.1.0-alpha.1` | Runtime Preview | 文件 CLI、Embed SDK ABI 1、Commander 和 Clack | 2026-12-17 已发布 |
| `v0.1.0` | 0.1 系列稳定版 | M2 历史验收、反馈修复与发布判定 | 并行收尾 |
| `v0.2.0-alpha.1` | Portable Application Preview | Commander → QJB → 独立 APE | 已发布 |
| `v0.2.0-alpha.2` | Developer Experience Preview | 资源 VFS、统一 CLI、跨平台确定性生成、Clack 独立应用 | 开发中 |
| `v0.2.0` | Portable Application | M5/M6 已声明产品合同 | 3–5 周 |
| `v0.3.0` | Connected Application | M4 已声明网络能力 + v0.2 能力 | 4–6 周 |
| `v0.4.0` | Large Asset Application | M7 已声明大资源能力 | 5–7 周 |
| `v1.0.0-rc.1` | Release Candidate | M8 完整适用门禁 | 5–8 周 |
| `v1.0.0` | Portable Application Platform | M9 正式发布判定 | RC 审查及必要修复后 |

§9 和 §10 保留首发前的预算和排期基准，已完成的 P0 和预览发行准备不再计入待办。后续版本尚未承诺发行日期。

---

## 1. 产品定位与路线边界

Qaplet 是一个可移植 JavaScript 应用运行时与应用交付平台（Portable JavaScript Application Runtime & Distribution Platform）。

产品核心不是追求完整 Node.js 兼容，而是使经过声明和验证的 JavaScript/npm 应用能够：

- 在小体积、可嵌入的 Runtime 上运行；
- 使用精选 Node/Web API、文件、终端及后续网络能力；
- 以 QJB 或独立 Fat APE 形式交付；
- 在实际声明支持的操作系统和 CPU 上消费同一原始 APE 字节；
- 通过公开 C SDK 嵌入其他原生应用；
- 具有可观测、可追溯、可复现且受资源约束的运行行为。

三个价值层次应保持清晰：

| 层次 | 用户获得的价值 | 对应版本 |
| --- | --- | --- |
| Runtime | 执行文件 JS 与精选 npm 应用，使用 CLI 或嵌入 SDK | v0.1 |
| Application Distribution | 将应用及依赖打包成 QJB 或独立 APE | v0.2 |
| Application Platform | 进一步提供安全网络、低内存资源、正式发行与维护合同 | v0.3–v1.0 |

单文件交付不等于所有第三方 native addon 都可运行；跨平台能力也不等于任何版本的 Windows、Linux、macOS 或 BSD 都受到支持。所有公开声明应来源于实际能力矩阵和当前制品验证结果。

## 2. 当前基线及尚未完成的事项

### 2.1 已完成的 M3 成果

以下历史记录按 2026-12-14 的调查口径保留，后续提交见 [S0](#s0)。

- `main`：`998e8a41c17e286e1b8e30e299a053a33f608087`。
- M3 最终候选：`b02733b3d149bde215d8c9ae1f08e1abbb863ea6`。
- 2026-12-04，PR #5 合入 `main`，PR 记录表明 M3 的严格回读与最终 Standards/Spec 审查已通过。
- 五原生目标合计 2,132 项用例通过、2 条登记差异；各平台 1,000 次生命周期与 100 次混合资源测试；另有 Linux/Windows 长测及实际 ARM64 64 KiB 证据。
- 2026-12-13 的主分支 Full 工作流显示成功。
- 仓库当时尚无正式 GitHub Release；生成的 Runtime 版本标识为 `0.1.0`。现有版本字符串并不构成发布记录。

来源：

- [PR #5：M3 集成与验收](https://github.com/moorefu/qaplet/pull/5)
- [M3 候选原生验收](https://github.com/moorefu/qaplet/actions/runs/47351987421)
- [main Full CI](https://github.com/moorefu/qaplet/actions/runs/49142650495)
- [A 的版本生成头文件](https://github.com/moorefu/qaplet/blob/998e8a41c17e286e1b8e30e299a053a33f608087/src/version_generated.h)

既有 README、任务索引及部分历史任务状态可能滞后，应以当前结案记录、已验收原件和实际 Git 身份为准；历史文件不得被回写为当时尚未取得的通过成绩。M3 的通过也不自动关闭 M2 第 27 票等历史正式欠项。

<a id="s0"></a>

### 2.2 S0 基线、证据与集成（2026-12-15）

#### 受验提交与本地晋级

| 节点 | 提交 | 结论 |
| --- | --- | --- |
| A / 远端 `main` | `998e8a41c17e286e1b8e30e299a053a33f608087` | M3 已合入。Nightly Run `41169443573` / Artifact `13031425078`，QuickJS `2833510432045f72915919cef680ba59e5153b16`，15 项补丁 |
| [B / U04](../reviews/qaplet-m31-full-validation.md) | 受验 `e71e35c2b17811d06c520f3fa100a7ea5baa3d28`，固定 `ebf883f3255ecf8250b0f4615e5a60019f50fb21` | 使用重发的 5.1.0，沿用 A 的引擎。M0 [49428564887 尝试 2](https://github.com/moorefu/qaplet/actions/runs/49428564887/attempts/2) 和 M3 [49428564883](https://github.com/moorefu/qaplet/actions/runs/49428564883) |
| [C / U08](../reviews/qaplet-m32-full-validation.md) | 远端 `codex/m3.1-cosmocc-5.1.0` 受验 `4ec3f1e3d2c1b960b7f539b6ac79c3665d369d5d` | 沿用 B 工具链。QuickJS `1cbb32a0b5d235b04cfffb55889958b4ea147fed`，[76 个上游提交与补丁复核](../reviews/qaplet-quickjs-upgrade-1cbb32a0.md)，11 项原样保留、4 项移植 |
| C 本地晋级 | `f49e17786d66bb0e3e96f312cdf079107428f2ef` | [统一 v3 锁](../../toolchains/qaplet.lock.json) 为 `pinned`，Embed SDK ABI 1，公开头不变，x86_64 和 AArch64 各 404 个 `qaplet_` 公开符号 |
| 本地开发分支与隔离分支起点 | `b4a4f44e6f5fae5ed213fc86176cdc094b47e11e` | 在晋级提交上只增加 `AGENTS.md` 的工程范围说明，保留该修改 |

S0 采用本轮 `git ls-remote` 核对的两条远端引用，和本地跟踪引用相符。按开发分支 head 搜索 GitHub PR 无匹配。主工作树 `D:/Workspace/dairn/qaplet` 的开发分支比远端同名分支多上述两笔本地提交。相对 main，`git rev-list --left-right --count 998e8a41...b4a4f44e` 为 `0 38`，`git diff --shortstat 998e8a41 b4a4f44e` 为 144 文件、+53,778/−1,933。**本地晋级未推送，C 未合入 main。**

#### 锁与原件

[固定来源](../development/input-lock.md)按原 ZIP 区分同名 `cosmocc-5.1.0.zip`。两份记录的 tag 均为 `5.1.0`，Release ID 均为 `481086811`。禁止按移动标签或缓存名替换原件。

| 身份 | 历史 B2 | B、C 核准重发包 |
| --- | --- | --- |
| Tag commit | `5b3bdaa2f56e1d9e12ad4790ce4fd987173369d3` | `3b5cef4ad7a0c6b5e7517491d97eaeae9565278c` |
| Asset ID | [877709509](../../toolchains/history/m31-877709509-cosmocc.lock.json) | [880037446](../../toolchains/cosmocc.acquisition.json) |
| 字节数 | 443,714,885 | 443,880,999 |
| SHA-256 | `cae69b5f44f1252082c8a7800c7b525dc9770ce53be2759e05b24f9c88338f17` | `5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69` |

S0 对主仓 `.cache/downloads/m31-5.1.0/asset-880037446.zip` 重算长度与摘要，匹配重发锁。复核 B 的 `out/m31-full/b13/replay-full/native-evidence.json`（SHA-256 `44178686316282228d8c522474d62a29d7445169404f16542946de48c7f7856c`），受验提交、M0/M3 运行号及五原生合计 2,132 项与 U04 记录相符。

[历史 B2](../reviews/qaplet-cosmopolitan-5.1.0-upgrade.md) 用 `013b6438` 供应，2026-12-14 的 `4deeeb1b` 记录当时的 `selected_pending_validation`。原 Linux Fast 241 项，Windows SDK 239 项和一项环境受限，实际 64 KiB SDK 241 项，另有包外 C、Commander/Clack、循环、一小时与断网记录。保留当时未验的三原生平台、拒绝和条件跳过记录，原资产与 `out/m31-full/b2-preserved.sha256` 索引的 1,219 项不改签。

[Win32 对照](../reviews/qaplet-m31-full-validation.md#windows-console-判定)确认脱离会话后写继承控制台句柄的假设在测试环境不成立。保留原探针失败，公开 API 继续拒绝 detached，普通进程与 TTY 合同不变。

#### 晋级差异与补验判断

`git diff --stat 4ec3f1e3 f49e1778` 涉及 19 个文件、+157/−38。逐项核对后，产品源码、公开头、测试、能力矩阵、构建脚本和评估器均无改动。存在两类实际运行配置变化。

| 范围 | 核对结果与后续责任 |
| --- | --- |
| 锁与授权 | [受验锁](../../toolchains/m32-1cbb32a0-c1.lock.json) SHA-256 `6d6e12c4f782ead33a40891b783b3da8f0e2e5f82967f0392ae10aa6be4e822b` 仅将 `lock_state` 从 `selected_pending_validation` 改为 `pinned`，新摘要 `d5a03e5fd7f716d68c83ce3ac3ad2a02fe6117fd30ff2c81c5bd3f584932ac16`。普通入口须无授权，缓存键按新锁隔离。 |
| 工作流 | `foundation`、`m0`、`m3-acceptance`、`svc-job`、`svc-scm`、`workflow-tools` 仅撤销 `QAPLET_VALIDATION_REF` 和 `QAPLET_VALIDATION_LOCK_SHA256`，事件和作业选择未变。工作流摘要已变，远端新 head 的触发、授权拒绝、必需检查和实际结果待验证。 |
| 构建 | `input_id` 仍为 `d4527221d29c0be4ba3fd44e5be12dc21b4a1fc25b3694e6cd64db467be948ac`。S0 用 `git cat-file --batch` 比较受验提交与隔离起点的 1,232 项 `scripts/sdk.py` 配方输入，逐字节一致。`recipe_identity` 重算为 `809562a958a94ba946f283a09ffe0e2d9cd154c6fe6d6158e72bd0c70388895c`，匹配原报告。 |
| 评估器与资料 | 两端 `scripts` Git tree 均为 `c13fbfbf13e0c3cc9bf11e1e64cce4a39bc6b6bd`。M3 读取器 SHA-256 `348661544b8e7d9e29302af7cb4caa404feb982dc15ff24e5932fac6c697a019` 及 M0 严格报告的 4 份回归源码摘要均匹配。另 12 个文件为文档。后续 `git diff --stat f49e1778 b4a4f44e` 仅 `AGENTS.md` +21 行。 |

晋级后已有 Ubuntu 普通入口记录。主仓 `out/m32/host1/` 下 `pinned-audit.json`、`pinned-quickjs.json`、`pinned-toolchain.json` 通过，`pinned-rejection.json` 如期拒绝旧授权。`out/m32/check-pinned.json` 记录本地检查成功，按验收报告为 849 项通过、271 项条件跳过。S0 只读复核既有记录，不重复 B/C 升级专项。脚本与配方相同不能转移源码提交、原锁、供应、工作流或 run 身份。新候选若修改评估器须重读适用原件，修改产品或配方须重新供应和实测。

#### C 证据边界

以下结果均绑定 `4ec3f1e3`，文件相对主仓 `out/m32/host1/`。S0 重算两份报告的 SHA-256，并核对范围与来源。按 `out/m32/remote/` 中两次运行的 `catalog-<run>-full.json` 核对 `.cache/downloads/ci/` 中的 18 份 M3 原 ZIP 和一份 M0 Full Core 原 ZIP，共 4,203,609,491 字节，长度和 SHA-256 均匹配。此次未重新执行产品或完整语义回放。

| 范围 | 文件与 SHA-256 | 判定 |
| --- | --- | --- |
| [M0 Full 49497992601](https://github.com/moorefu/qaplet/actions/runs/49497992601) 的独立证据回归 | `ci/full-strict-5.json` · `d8dd048c860890676b0a9bdd56bdc85778c90ddc02029256b5dab4de9ab92009` | 34/34，无跳过。该报告自身 `m0_core_status=not_run`，Full Core 由下行 `m0_full_continuity.core` 核对，原件 ID `16860653554`，六目标 235 项通过 |
| [M3 49497992466](https://github.com/moorefu/qaplet/actions/runs/49497992466) 的严格回读 | `replay-2/native-evidence.json` · `9f5b928a1afd0e7c2a59250e3d3797176adfc7a083d77de0649dae2e55a486c5` | provider 已核实，九个适用范围通过。历史字段 `formal_m3` 和 `historical_m2` 均保留 `incomplete`，后者 `evidence=not_evaluated` |

- 五原生 SDK/M2 回归见 `ci/m1-m2-originals.json`。Windows x64 为 240/77，Linux 和 macOS 两种架构各 241/70。M3 共 2,132 项通过，Linux x64 与 Windows 各一条 `20-node-process-unsettled-custom-diagnostic` 登记差异，无 `not_run` 或 `nonpassing`。每台 1,000 次生命周期。另有实际 ARM64 65,536 字节页的完整系统来宾、Commander/Clack、Linux/Windows x64 各 10,000 次混合和一小时持续运行。[实测表](../reviews/qaplet-m32-full-validation.md#c-实测)按平台列出结果。
- `conditional-43-readback.json` 的 43 项在 C 迁移中全部按必需项执行通过，和普通检查的条件跳过分开计数。`local-offline/offline/offline-integrity.json` 的断网双构建仅证明六个受检二进制一致。
- `ci/sdk-member-hashes.json` 显示 M0/M3 的 SDK ZIP 各 958 项，942 项相同。差异为 8 份 map、4 份构建日志、3 个 qaplet-host 文件及清单。CLI、公开头和两架构静态库同字节。完整 ZIP 的[两份摘要与路径差异](../reviews/qaplet-m32-full-validation.md#身份和复核)仍保留，禁止跨供应替换 Host 或宣称整包可复现。CI06 先核验共享范围，R1-04 绑定确切发行 ZIP 及消费证据。

#### 集成与回退

- 本地 S0 文档在 `codex/ci-s0`（`C:/Users/moorefu/.codex/worktrees/ci-s0/qaplet`）。独立改造候选 `codex/ci-p0` 与定向分支 `codex/ci-routing`、`codex/ci-groups` 均从上述 `b4a4f44e` 起步。分别固定审查 head，保留原有 B/C、失败与授权记录。
- C 和 P0 已依次完成独立审查与[托管验证](../reviews/qaplet-ci-p0-hosted.md)。新候选仍须核对引用、实际差异、保护规则与适用门禁，按准确 head 和测试合并提交验收。基线漂移时重新判定影响。
- CI 回退使用改造前 `b4a4f44e` 的工作流和对应脚本，保留 C。引擎回退使用完整 B，双依赖回退使用完整 A。按[回滚合同](../reviews/qaplet-m32-full-validation.md#严格判定与回滚)核验对应锁、原件、配方并重建，禁止混用引擎对象、字节码或 SDK。

### 2.3 当前真实能力与缺口

| 功能域 | M3 已验能力 | 后续工作 |
| --- | --- | --- |
| Engine/SDK | QuickJS、ESM/TLA、公开 C SDK、Host Module、生命周期 | 发行 SDK 的制品身份、ABI 连续性与安装回归 |
| Host Kernel | Loop、WorkPool、Process、stdio、TTY、取消与关闭 | 网络资源接入及历史正式欠项 |
| Node 核心 | CJS/ESM/JSON、package resolver、Buffer、Stream、Events、FS、Path、URL、Process、Timer、readline 等声明子集 | 继续维护兼容矩阵；不扩展为完整 Node |
| 真实应用 | 原版 Commander、Clack | 将真实应用转化为 QJB 与独立 APE |
| Network | 已有相关底层 ABI 与 I/O 探针 | TCP/DNS/TLS/HTTP/Fetch/SSE/WebSocket 产品 API 尚需实现 |
| Packaging | 已有 Fat APE Runtime、静态 SDK 与构建基础 | QJB、VFS、App Compiler、Native Host 应用交付 |
| Large Assets | 已有 ARM64 页大小与底层映射研究 | ZIP64、STORE、窗口化原文件映射、外置资源包 |
| Assurance | 已有固定输入、Oracle、Fast/Cross/Full、断网重建、生命周期与回读工具 | 正式发行包、安全 fuzz、24h soak、长期镜像、最终判定 |

[当前能力矩阵](../../compat/matrix.json) 尚未注册 `node:dns`、`node:net`、`node:tls`、`node:http`、`node:https`、`node:crypto`、`node:zlib` 等。Runtime 预览版不能宣传这些能力已经可用。

## 3. 产品版本与工程里程碑的映射

```mermaid
flowchart TD
    A[已验 M3 / 基线 A] --> B[已验 Cosmopolitan 5.1.0 / 基线 B]
    B --> C[已验 QuickJS / 开发基线 C]
    C --> CI[CI P0 已完成]
    CI --> R1[v0.1.0-alpha.1 已发布]
    R1 --> Q[Q 线 稳定版收尾、P1、持续质量]
    Q --> S1[v0.1.0 稳定版]
    CI --> P5[M5 QJB / VFS]
    CI --> N4[M4 Network]
    P5 --> P6[M6 App Compiler]
    P6 --> R2[v0.2 Portable Application]
    N4 --> R3[v0.3 Connected Application]
    R2 --> R3
    P5 --> L7[M7 Large Assets]
    L7 --> R4[v0.4 Large Asset Application]
    R3 --> R4
    Q --> Q8[M8 持续质量准备]
    Q8 --> RC[M8 最终验收 / v1.0 RC]
    R4 --> RC
    RC --> R9[M9 正式发布 v1.0]
```

图中版本顺序表示默认发行组合，不要求所有研发严格串行。M4 可独立验证其网络合同；M7 的原始文件映射 PoC 可提前开展，但应以稳定的 QJB 索引和资源接口为前置。若某版本需要改变交付顺序或缩减既定范围，须在产品版本合同中明确决策及实际支持范围，不通过重新编号掩盖缺项。

---

## 4. v0.1.0 — Runtime Preview

### 4.1 用户价值与范围

让应用作者获得一个可独立运行文件 JS 和精选 npm CLI 的小型 Runtime，同时让原生应用可以用公开 C SDK 嵌入 JavaScript。

声明支持：现有 M3 验收范围内的 ESM/CJS/JSON、package resolver、Buffer/Events/Streams/FS/Path/URL、process/timers/nextTick、直接子进程、TTY/readline、Commander/Clack、静态 C SDK。

不承诺：完整 Node.js API、任意 npm 包、网络产品 API、QJB、应用编译器、任意 native addon、网络 TLS、完整 pi-tui、浏览器 GUI、Windows 遗留版本。

在已校验的发行目录中运行文件应用（Linux x86-64，先按[安装指南](../../README.zh-CN.md)设置执行权限）：

```sh
./ape-x86_64.elf ./qaplet.com run --compat=node app.mjs -- --help
```

npm 依赖由用户或构建侧准备；不要求目标宿主存在 Node/npm 运行时，不提供自动在线安装依赖的隐式行为。

### 4.2 版本状态

| 版本 | 范围 | 状态 |
| --- | --- | --- |
| M3 内部预览包（基线 A） | 保留已验收原始 A 输入、制品及测试身份；明确旧引擎尚缺后续修复 | 仅作历史基线 |
| `v0.1.0-alpha.1`（基线 C） | R1-03 预览适用范围和 R1-04 预览发行 | 首个公开开发者预览版已发布 |
| `v0.1.0` | 解决 0.1 已声明合同的阻断问题，完成本系列发布判定 | 根据实际反馈及验收决定；不以日期或标签强行晋级 |

[发行版能力矩阵](../../compat/matrix.json)与 CLI 输出 `qaplet 0.1.0-alpha.1 (Embed SDK ABI 1)` 对应。后续版本继续从同一来源校验 CLI、SDK、制品清单、SBOM 和发行说明。已公开制品不可覆盖，修复使用新版本号。

### 4.3 已发布的发行物

发布页提供 [qaplet-0.1.0-alpha.1.zip](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/qaplet-0.1.0-alpha.1.zip)（34,198,632 字节）和[外部校验文件](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/SHA256SUMS)。下列内容均在 ZIP 内。

| 发行物 | 内容 |
| --- | --- |
| `qaplet.com` | 可移植 JavaScript 命令行运行时 |
| `qaplet-sdk-0.1.0-alpha.1.zip` | 公开头文件、双架构静态库、类型及 C 宿主示例 |
| `qaplet-examples-0.1.0-alpha.1.zip` | Commander、Clack 和所需依赖 |
| `README.txt` / `CHANGELOG.md` / `RELEASE-NOTES.md` | 安装/运行方法、支持矩阵、已知差异、限制、升级与回滚 |
| `SHA256SUMS`、`SBOM.json`、第三方许可、`SOURCES.json` | 实际制品校验及可审计身份 |
| `ape-x86_64.elf`、`ape-aarch64.elf` | Linux 加载器。包内无 macOS 加载器 |

安装验证覆盖 Windows x64 和 WSL2 下的 Ubuntu x86-64，均已核对包内 43 项校验、版本、能力矩阵和 Commander 转换结果。

<a id="44-v01-发行前任务"></a>

### 4.4 v0.1 预览交付与稳定版收尾

| 工作包 | 状态与责任 | 原估算（等效工程人时） |
| --- | --- | ---: |
| R1-01 | **已完成**（U04）。[B 验收](../reviews/qaplet-m31-full-validation.md)覆盖重发包、候选授权、Console 判定和平台矩阵 | 0 |
| R1-02 | **已完成**（U08）。[C 验收](../reviews/qaplet-m32-full-validation.md)和[独立审查](../reviews/qaplet-m32-independent-review.md)覆盖引擎移植、行为、安全及平台回归 | 0 |
| R1-03 | **稳定版收尾中**。预览版仅覆盖当次声明范围。[原件回读](../reviews/runtime-preview-m2.md)区分 SDK4、C 与预览供件。#24–26 历史补签和 #27 联合结案仍是稳定版前置条件 | 20–50 |
| R1-04 | **预览版已发布**。[实际发行包](https://github.com/moorefu/qaplet/releases/tag/v0.1.0-alpha.1)包含数学许可声明、校验清单、示例及回滚说明 | 15–30 |

#### R1-03 须补齐的 M2 验收

[旧模式连续性记录](../../.scratch/qaplet-m3/validation-44-continuity.md)中 SDK4 的产品是 `8a0badb36c03baed79f74b88f651e7e095ea0dc4`，配方为 `4a59fdcf6cc545e87fd11033dcafafe4afb064537652ef6d8cce435d26996136`。下表按本地票据及 C 读取器的 `historical_m2.outstanding` 核对。C 的 M2 回归没有重签历史认证。

| 票据 | 已有记录 | 仍须核验 |
| --- | --- | --- |
| [#24](../../.scratch/qaplet-m2/issues/24-native-cross-contract-matrix.md) | claimed，Linux/Windows x64 本地完成 | 正式五原生 Cross，旧供件 Linux ARM64、macOS x64/ARM64 为 `not_run`，每目标须覆盖适用合同和 1,000/100 循环 |
| [#25](../../.scratch/qaplet-m2/issues/25-arm64-64k-contract-matrix.md) | claimed，实际 ARM64 64 KiB 全系统来宾本地完成，含 1,000/100 循环 | 正式 CI/Cross/Full 与独立审查，来宾不占原生槽位 |
| [#26](../../.scratch/qaplet-m2/issues/26-full-soak-lifecycle.md) | claimed，Linux/Windows 本地各完成万轮混合和一小时持续运行 | 正式 Full、资源原件与最终验收 |
| [#27](../../.scratch/qaplet-m2/issues/27-strict-m2-evidence-gate.md) | **Status 为 `ready-for-agent`，Execution state 为 `not_started`**，五条验收条件均未勾选 | 依赖 #24–26 正式全范围。严格只读判定和最终独立审查尚未完成 |

R1-03 按[父规格](../../.scratch/qaplet-m2/spec.md)逐项映射 53 项决策、110 条故事、28 组验收和 M0/M1 回归。先核对同一可接受身份的源码、配方、SDK/APE/Loader、provider 原 ZIP、包外 C、命令、日志、计数与清理，缺失或不相容时补验。#27 另测坏摘要、混源、矛盾、缺件与中断拒绝，按[两轴审查](../agents/review.md)独立结案。不能用通过总数或后续长测替代。

涉及声明功能、安全或资源生命周期的必需失败阻断预览。与预览无关的历史欠项仅在列明影响、限制、责任和补验节点且获维护者明确批准后才可延期，届时仍须保留 M2 未完成状态。

**2026-12-16 维护者裁定**。Q 线仅将 #24–26 历史 SDK4 正式补签和 #27 全量历史联合结案延至 v0.1.0 稳定版前。M2 保持未结案，Alpha 不宣称历史认证。Q 线须按上表逐项关闭，未关闭不得晋级稳定版。

Alpha 仍按当前供件核对五原生、ARM64 64 KiB 来宾、1,000/100 短循环、信号与终端、取消与清理、真实 CLI 和包外 SDK、适用安全及耐久、发行材料与独立审查。相关失败、缺件或无法明确归类的缺口均阻断。PR #13 首次计划选中 Full 与 M3 extended，Linux 和 Windows 的万轮混合及 1h Soak 按该合同完成。C 的历史成绩、M2 与 M3 的不同夹具均各自保留。24h 为 M8 和 v1.0 正式资格要求，不自动加入 Alpha。

#### R1-04 与正式发布的边界

R1-04 的预览版已交付。工具链原 ZIP 的 长期不可变远程镜像仍缺，R8-05 继续负责输入与制品归档、恢复验证和来源证明。本地副本不足以满足该门禁。锁中 libc 源码映射仍为 `unproven`，`signed_attestation=false`。M8 真实 24 小时长测和 M9 正式判定仍待完成。

### 4.5 预览版最低准入合同

每个预览版按冻结的版本范围和实际发行包核验下列条件。

- B/C 真实产品输入已按升级合同完成必要验证；C 组版本、锁、源码、组件、构建及制品身份固定。
- 公开声明的 OS/CPU 及功能均有实际正负测试和同字节证据。依据 §2.2 核对五原生及实际 ARM64 64 KiB 的身份，发行供件变化时刷新受影响合同。未验证的平台不得宣传为支持。
- 已声明的 M3 CLI/SDK/Node 能力及真实 npm 应用通过当前供件的适用合同，登记差异逐项说明。
- 适用资源限额、取消、终止、异常、生命周期、文件与终端恢复、离线构建等高风险验证无未处理的有效阻断。
- 依赖安全修复与已知风险已审查；原件可重新取得，校验、许可及预览版必需供应链证据完整。长期不可变镜像未完成时不得宣称正式发布门禁通过；公开预览仍需可靠、受控的输入/制品留存，并经实际预览准入批准。
- 发行物、文档、能力矩阵和版本号一致；有明确回滚/撤回方式；对外标记为 Preview/Pre-release。

`preview_ready` 是建议的判定维度，不要求新增同名代码字段。可由现有 evaluator、报告或版本记录表达；它与正式 `release_ready` 分开。M8 的 24h soak、正式镜像、全部发布 profile 等未完成时应继续保持真实的正式发布状态。

后续预览仍按实际供件单独判定，公开发行须另行批准。

## 5. v0.2.0 — Portable Application

### 5.1 用户价值与目标命令

v0.2 在 v0.1 的 Runtime 能力之上，解决应用和依赖需要以目录形式分发的问题。应用作者应能在开发机器生成 QJB，进一步生成单独 APE，在受支持的目标宿主上运行而不安装 Node/npm/Qaplet Runtime。

以下是目标交互，确切 CLI 参数由 M5/M6 规格冻结，尚不是当前已实现的命令：

```sh
qaplet run --compat=node app.mjs
qaplet pack ./my-app -o my-app.qjb
qaplet inspect my-app.qjb --json
qaplet verify my-app.qjb
qaplet run my-app.qjb
qaplet compile ./my-app -o my-app.com
```

目标 APE 结构：

```text
my-app.com
├── APE loader / native code slices (x86_64 + ARM64)
│   ├── QuickJS
│   ├── Qaplet Host Kernel / Node subset
│   └── optional statically linked Native Host modules
└── APE ZIP
    ├── .qaplet/application.json
    ├── app/main.mjs
    ├── app/package.json
    ├── app/node_modules/...
    └── app/assets/...
```

外部 QJB 格式与 APE ZIP 共享 VFS/资源访问合同，但不要求将 QJB 作为整个嵌套 ZIP 在启动时复制到内存。QJB manifest、应用 ZIP 的实际固定路径和 scheme 以正式格式规格为准，不提前冻结多个冲突方案。

### 5.2 M5：QJB / VFS（140–240 人时）

| 工作包 | 范围 | 人时 |
| --- | --- | ---: |
| P5-01 | QJB 格式、manifest、版本、依赖/能力/资源合同 | 15–25 |
| P5-02 | 严格 ZIP Reader、中央目录/本地头、边界、CRC、成员索引 | 30–50 |
| P5-03 | Host FS / QJB / APE ZIP Provider、只读 mount、路径及身份 | 25–45 |
| P5-04 | 复用 ESM/CJS/JSON/package resolver，统一模块缓存与 URL 身份 | 30–50 |
| P5-05 | 按需读取、有限解压缓存、资源预算及 view 生命周期 | 20–35 |
| P5-06 | pack/inspect/verify、确定性输出、格式负测及 fuzz | 20–35 |
| **小计** | | **140–240** |

关键设计为抽象现有模块与资源访问，而非实现第二套解析器：

```text
ESM / CJS / JSON / Package Resolver
                  |
        Resource Provider / VFS
         /          |          \
     Host FS     QJB Reader   APE ZIP Reader
```

必须保持文件模式的 M3 兼容合同，包内路径不得逃逸或静默回落到真实 cwd；只读资源写入明确失败。CRC 不是认证签名，应用要求的 capabilities 也不是自动授予的沙箱权限。ZIP bomb、重复及重叠记录、非法路径/NUL、越界、坏摘要和超限均需拒绝。字节码缓存如引入，应绑定实际引擎及构建身份并拒绝跨版本复用。

### 5.3 M6：App Compiler / Native Host（100–180 人时）

| 工作包 | 范围 | 人时 |
| --- | --- | ---: |
| P6-01 | 真实 npm 依赖、入口、资源收集与分析 | 20–35 |
| P6-02 | 能力检查、动态路径/require、native addon 清晰诊断 | 15–25 |
| P6-03 | APE ZIP 资源嵌入、应用默认入口、重定位及产物验证 | 25–40 |
| P6-04 | 通用 C Host Template、静态 SDK/模块链接合同 | 20–35 |
| P6-05 | 三个真实 CLI/TUI、包外 C Host、同字节跨平台验证 | 20–45 |
| **小计** | | **100–180** |

保留原有通用静态 SDK 及公开接口。先证明 Make + Cosmocc 的 Native Host 路径，再按必要性增加 `compile --host` 等便利接口。不得为某个应用硬编码专用链接器或建立第二套 Runtime。禁止以目标端系统 Node、运行期偷偷解压 `node_modules`、下载 native addon 或外部编译器替代独立交付。

### 5.4 子版本与完成门槛

| 版本 | 交付范围 | 关键证明 |
| --- | --- | --- |
| `v0.2.0-alpha.1` | 最小安全 QJB/pack/run、首个真实 npm 文件 CLI 独立 APE | Commander 原包、Linux/Windows 同字节、离线运行、包拒绝负测及明确限制 |
| `v0.2.0` | 完整声明 VFS、App Compiler、SDK QJB Loader、Native Host | 至少三个真实 CLI/TUI 多 OS 同字节，以及一个通用 C Host + SDK + JS/QJB 实例；完整适用门禁 |

应用样板建议：Commander 文件转换、Clack 配置向导、第三个有真实用途的离线运维/文件诊断工具。pi-tui 可作为候选，但不成为首个 APE 发行的强制依赖。Native Host 是通用能力证明，qaplet-svc 仍为独立应用。

M5/M6 合计 **240–420 等效工程人时**。建议 10–18 个有效推进日（同一共享接口和集成工作的日历跨度，可并行），按 §10 场景，Alpha 约 2–3 周，完整 v0.2 约 3–5 周。若包内模块身份与文件模式耦合引发重构，应优先收敛 Provider 接缝而非放松模块安全规则。

## 6. v0.3.0 — Connected Application

### 6.1 用户价值

在 v0.2 的独立应用交付基础上，支持可联网的 CLI、自动化客户端、轻量 HTTP 服务、长连接/SSE/WebSocket 应用。M4 是剩余阶段最大的独立技术工作域，建议与 M5/M6 同步推进。

不重新设计 Loop、WorkPool、Buffer、Stream、取消、预算、owner-thread 或公开 SDK；以新增网络资源和协议状态机接入已有机制。

```text
Node / Web APIs: net, dns, http, https, fetch, SSE, WebSocket
                      |
       HTTP/1.1 / WebSocket / verified TLS codec
                      |
     TCP / DNS / Transport / Backpressure / Cancellation
                      |
 M2/M3 Host Kernel + Buffer / Streams / Events / Abort / Timer
                      |
               Cosmopolitan 5.1.0
```

DNS 可先采用既有 WorkPool + `getaddrinfo`，而不是直接引入第二个事件循环。TLS codec 通过 transport readiness 推进握手、读写和关闭；HTTP parser 不自行阻塞等待 OS I/O。不得让每个连接获得独占长期 polling 线程。

**开发状态（2026-12-19）**　Alpha.3 已在 `426ec0f2` 发行。N4-01/02/03/04/06 的客户端子集已在独立的 Network 开发构建接通。N4-08 已开展双端回环、独立应用、流式下载及离线安装回归。N4-05、N4-07 已进入回环 HTTP Server、单会话 SSE 和有界 WebSocket 子集试验。完整平台资格及生产信任根策略待验。详见[客户端运行方式与限制](../m4-client-evaluation.md)。不据此宣告 Alpha 或 Beta 准入。

### 6.2 工作包（240–420 人时）

| 工作包 | 内容 | 人时 |
| --- | --- | ---: |
| N4-01 | 非阻塞 TCP connect/listen/accept、Socket 生命周期、半关闭 | 40–65 |
| N4-02 | DNS、IPv4/IPv6、错误、WorkPool、超时及取消 | 15–25 |
| N4-03 | 唯一安全 TLS 后端评估与接入、CA/SNI/hostname/时间校验 | 45–80 |
| N4-04 | HTTP/1.1 client、Agent/keepalive、chunked、重定向 | 30–50 |
| N4-05 | HTTP/1.1 server、请求/响应流、连接预算 | 25–45 |
| N4-06 | Fetch、Headers、Request、Response、Abort | 25–45 |
| N4-07 | SSE、WebSocket client 与已声明 server 子集 | 25–45 |
| N4-08 | 精选 Crypto/压缩、Oracle 差分、协议 fuzz/负测与平台验收 | 35–65 |
| **合计** | | **240–420** |

### 6.3 子版本与安全边界

| 版本 | 增量 | 最低条件 |
| --- | --- | --- |
| `v0.3.0-alpha.1` | TCP、DNS、基础 HTTP/1.1 | 真实连接/关闭、错误、超时、取消、背压；仅声明已验协议和平台 |
| `v0.3.0-beta.1` | 经验收的安全 TLS、HTTPS、Fetch | 可信根、hostname、SNI、过期证书、私有 CA、拒绝不可信链；无隐式降级 |
| `v0.3.0` | HTTP client/server、SSE、WebSocket 与声明的 Crypto/压缩子集 | 所有声明能力有真实互操作、资源及安全正负验收 |

当前可选后端为 Mbed TLS 4.1.2 及随附 TF-PSA-Crypto 1.1.2。Cosmopolitan 5.1.0 更新了根证书，不等于网络 TLS 安全验收已经完成；其线程 TLS ABI 也不是 TLS 网络协议。旧版 TLS 代码不得未经维护状态和安全审查直接投入发行。根据真实评估选择一个受控后端，核对库版本、补丁、符号闭包、许可证、漏洞处置和 SBOM。

TLS 1.3 和 HTTP/2 不自动成为 v0.3/v1.0 强制新增范围，但安全的网络通信是 HTTPS/Fetch 发行的硬条件。若 TLS 后端未达门槛，只能保持相应功能未发布或缩减已批准的网络范围；不得默认关闭证书校验、自动回退明文或以实验标记掩盖不安全实现。

M4 预计 9–16 个有效推进日，从当前开始完整 v0.3 约 4–6 周。若需要较大规模移植现代 TLS 库，另行评估关键路径，不能将后端风险假定为已经解决。

## 7. v0.4.0 — Large Asset Application

### 7.1 用户价值

支持携带较大模型、索引、离线数据库、安装资源或数据集的应用，避免启动时将整包或大型未压缩资源复制到匿名内存。

| 发行形态 | 使用边界 |
| --- | --- |
| `my-app.com` | 普通应用及适合内嵌的大资源；实际体积限制按平台验证 |
| `my-app.com` + `assets.qap` | 接近或超过 Windows 单个可执行文件限制、独立升级的大型数据资源 |

原始文件虚拟映射大小不等于 RSS。低内存声明必须绑定实际访问模式、工作集、解压和缓存策略。Immutable ArrayBuffer 不自动等于 OS 只读映射或零拷贝。

### 7.2 M7 工作包（80–160 人时）

| 工作包 | 内容 | 人时 |
| --- | --- | ---: |
| L7-01 | ZIP64、64 位 offset、索引、溢出及范围拒绝 | 15–30 |
| L7-02 | STORE 数据真实偏移、原始 APE 文件及 64 KiB 对齐 | 15–30 |
| L7-03 | 窗口化 mmap/pread fallback、引用生命周期和映射配额 | 20–40 |
| L7-04 | 外置 `assets.qap`、版本/身份及缺失诊断 | 10–20 |
| L7-05 | 大文件、平台和内存占用验收 | 20–40 |
| **合计** | | **80–160** |

M7 依赖 M5 的严格 Reader、资源索引和 mount 接缝；可提前使用独立夹具调查 ZIP64 与实际文件偏移。映射底层必须使用经校验的原始文件 FD 与真实 payload offset，不能将 `/zip/...` 的普通虚拟文件 `mmap` 行为当作必然零拷贝。原生 view 的释放要等所有借用引用退役；不满足条件时使用安全的范围拷贝接口。

完成门槛继承原计划：1GB、近 4GB、外置超过 4GB；STORE/DEFLATE、ZIP32/ZIP64、畸形/截断/重叠/越界、错误对齐、Windows granularity 与真实 ARM64 64 KiB 内核验证；记录映射、RSS、页错误及资源释放。Windows 单个 >4GB 可执行文件不作默认承诺。

预计 4–7 个有效推进日，完整 v0.4 从当前起算约 5–7 周。若 M7 未成熟，依据上位计划可明确将部分能力作为 experimental 并经批准调整 v1 范围；不能将未完成的 M7 记为通过，也不能把大型资源作为未验证的正式卖点。

## 8. v1.0.0-rc.1 与 v1.0.0

### 8.1 M8 持续质量与正式 RC（110–210 人时）

M8 从 v0.1 发行准备开始逐步积累，每个版本都提交当前范围内的来源、行为、平台与安全证据。最终 M8 以复用与组合为主，不重复建设已经可用的验收系统。

| 工作包 | 内容 | 人时 |
| --- | --- | ---: |
| R8-01 | base/full/sdk/tests Profile 与版本化发行包 | 15–30 |
| R8-02 | 网络、ZIP、模块、SDK、内存安全及 fuzz | 25–50 |
| R8-03 | 启动、RSS、CPU、Loop lag、吞吐、并发资源预算与观测 | 20–35 |
| R8-04 | 真实 24h soak、混合资源、故障与资源稳定性 | 15–30 |
| R8-05 | SBOM、License、Provenance、签名策略、原件长期不可变镜像 | 15–30 |
| R8-06 | 完整跨平台、严格证据、独立安全/发行审查与回滚 | 20–35 |
| **合计** | **其中 15–30 人时提前用于 v0.1 发行准备，后续复用** | **110–210** |

正式 Profile 采用上位计划，明确 minimal 的开发用途、base 的默认能力、full 的可选经准入能力、sdk/tests 的独立发行。不得为填充 full 额外引入未经批准的新组件。

最终 RC 应具备当前冻结组合的完整适用 M0–M8 证据、五原生与实际 ARM64 64 KiB、真实应用、故障/资源/安全回归、24h 长测，以及从已验原始输入清除编译/物化缓存后真实断网 clean rebuild。原件需可长期恢复，输出 APE SHA-256 与差异解释，不得将平台签名/同化后的不同字节与原始 APE 混为同一身份。

24h soak 有真实时长下限。此前一小时长测不替代正式发布长测；修复影响长测合同的缺陷需要重新验证受影响的当前供件。若 TLS、ZIP、SDK、资源安全等存在未处理的必需失败，不签发 `release_ready=true`。

预计 M8 最终工作 6–12 个有效推进日，持续质量工作与其他阶段重叠，不能机械相加。

### 8.2 M9 正式发布判定

M9 是独立发布决定，不是自动随 M8 状态变化：

- 审核产品公开承诺与实际能力矩阵一致，声明平台和功能不存在必需未执行项。
- 冻结实际候选源、依赖、配方、原始 APE、SDK、分发物和完整验收身份。
- 核对适用 M0–M8 合同、安全风险、已登记差异、发行物校验和回滚策略。
- 若 M4 仅交付经过验证的网络子集或 M7 仍有 experimental 范围，必须符合上位计划并明确审批和公开限制，不把全阶段自动算作完成。
- 按现有保护及授权规则批准 tag、release 和制品发布。不得未经授权合并、打标签或公开发布。

`v1.0.0-rc.1` 之后的 RC 修复量取决于真实审查反馈；不在本次 M8 开发预算之外虚构固定人时或承诺一个发布日期。

---

## 9. 工作量基准与剩余工程量

以下为首发前估算，保留原分摊口径。R1-04 的预览交付已经完成，R1-03 仍需完成稳定版验收。表中合计不代表发布后的剩余人时。

### 9.1 估算口径

本文使用“等效工程人时”比较工作域的规模，包括设计、产品实现、适配、测试、审查和相关工程支持，不等同实际 AI Agent 执行时长、自然时长、模型使用量或人员工资。仓库没有足够完整的活跃工时统计，不能从提交数、票据数、文件字节数推导准确生产率。

v1.5 原计划 M0–M3 共 590–1,170 人时，M4–M8 共 680–1,370 人时。本次按可复用的 Runtime/SDK、Node Resolver、Buffer/Streams 和验收工具估算，保留 M2 正式欠项。已完成的 R1-01 和 R1-02 不再计入剩余工作。

### 9.2 剩余预算（到 M8 完成）

| 工作域 | 乐观 | 基准 | 保守 | 占基准 | 主要影响版本 |
| --- | ---: | ---: | ---: | ---: | --- |
| M2 历史正式验收欠项 | 20 | 35 | 50 | 3.6% | v0.1 / v1.0 RC |
| M4 网络 | 240 | 330 | 420 | 33.8% | v0.3 |
| M5 QJB / VFS | 140 | 190 | 240 | 19.5% | v0.2 |
| M6 App Compiler | 100 | 140 | 180 | 14.4% | v0.2 |
| M7 大资源 | 80 | 120 | 160 | 12.3% | v0.4 |
| M8 质量与发行 | 110 | 160 | 210 | 16.4% | 全部版本 / RC |
| **合计** | **690** | **975** | **1,260** | **100%** | |

从原估算扣除 B/C 的 60/93/125 人时。M8 内 15–30 人时的发行准备分摊给 R1-04，只计一次。若 #24–27 的原件无法复用或需大范围补验，须重新估算。

### 9.3 CI 改造单列

[CI 任务预算](qaplet-ci-execution-profile-v2.md#16-任务拆分与预算)另计 P0 和 P1 各 18–36 人时。若七包全做且与产品工作无重叠，合计 **726–1,332 人时**，基准 1,029。按实际范围去除重复的验证与文档工作。原计划人时没有实耗依据，不据此推算完成百分比。

### 9.4 按产品版本分摊（避免重复计算）

| 版本工作域 | 增量等效人时 | 说明 |
| --- | ---: | --- |
| v0.1 的 M2 收口与早期发行准备 | 35–80 | 基准 57.5，包含 M8 前置 15–30 人时 |
| v0.2：M5/M6 | 240–420 | 基准 330；独立应用闭环 |
| v0.3：M4 | 240–420 | 基准 330；网络与安全 |
| v0.4：M7 | 80–160 | 基准 120；大资源 |
| v1.0 RC：M8 剩余 | 95–180 | 基准约 137.5；扣除 v0.1 已提前分摊工作 |
| **合计** | **690–1,260** | 基准 **975** |

这里按工作责任归属分摊，不代表每个版本只有该行工作。M8 的持续安全、性能、来源和质量验证贯穿各版本；已有前序功能需要适用回归。Alpha/Beta/RC 并非额外重复实现的阶段，相关工作计在所属域内。

## 10. 实施顺序、并行资源与时间窗口

### 10.1 P0 后的三条开发线

CI01–CI04 已完成独立验收。P1 依据测量逐项选择，产品开发无需等待其全部完成。

| 开发线 | 工作重点 | 前置与交接 |
| --- | --- | --- |
| Q 质量与集成 | R1-03 稳定版验收、CI05–CI07、M8 持续质量与最终 RC | 复核历史欠项和用户反馈，按各自版本验收 |
| P 独立应用 | M5 QJB/Provider/Resolver → M6 App Compiler | 先打通 Commander → QJB → 独立 APE，M7 集成依赖稳定资源索引与读取接口 |
| N 网络 | M4 Transport、DNS、TCP、TLS、HTTP、Fetch、SSE、WebSocket | 与 P 并行，复用 M2/M3，TLS 后端单独评估和准入 |

如果有效开发线只有两条，质量工作作为各功能线的持续责任，并为集成阶段预留明确时间。不得为了增加并发同时修改相同核心模块而引入重复的资源治理、模块解析或证据机制。共享 ABI、VFS、资源预算/生命周期与能力事实源的变更由统一集成负责人协调；不以共享文件名称虚构所有任务的串行依赖。

### 10.2 基准排期（首发前估算）

`W1` 从实际启动 CI P0 计算。下表假设首周内 P0 取得必要验收，同周余下时间可启动 Q/P/N 三线。若审批、runner 或真实测试延后，相关窗口顺延。W 表示日历周，不能把多条线的有效推进日直接相加。

| 工作 | W1 | W2 | W3 | W4 | W5 | W6 | W7 | W8 |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| CI P0 | ● | | | | | | | |
| Q 线 P1（按实测选择） | ○ | ● | | | | | | |
| M2 必要补验与 v0.1 准备 | ● | ● | | | | | | |
| M4 前置调查/网络 | ○ | ● | ● | ● | ● | ● | | |
| M5 QJB/VFS | ○ | ● | ● | ● | | | | |
| M6 Compiler | | ○ | ● | ● | ● | | | |
| M7 大资源 | | ○ | ○ | ● | ● | ● | ● | |
| M8 持续质量 | ● | ● | ● | ● | ● | ● | ● | |
| M8 最终验收与 RC | | | | | | ○ | ● | ● |

`○` = 调研、规格、独立 PoC 或准备；`●` = 主要实现/集成/验收窗口。正式产品开发须使用已准入的基线；最终 RC 须等待适用的功能、版本与制品冻结。此表表示工程窗口，不代表每周所有工作都能全量并行，也不要求两个相邻版本之间人为等待。

| 版本交付 | 基准累计窗口 | 主要关键路径 |
| --- | --- | --- |
| v0.1.0-alpha.1 | 2026-12-17 已发布 | P0 → R1-03 必要补验、R1-04 供件和预览判定 |
| v0.2.0-alpha.1 | 已发布 | 最小 QJB → Commander 独立 APE |
| v0.2.0 | 3–5 周 | M5/M6 完整声明合同 |
| v0.3.0 | 4–6 周 | 网络 Transport/TLS/HTTP + 累积发行能力 |
| v0.4.0 | 5–7 周 | M7 大资源 + 前序合同 |
| v1.0.0-rc.1 | 5–8 周 | 冻结组合、24h soak、全平台安全及发行验收 |

### 10.3 场景估算

| 场景 | 到 M8 的剩余日历窗口 | 假设 |
| --- | --- | --- |
| 乐观 | 4–5 周 | P0 顺利验收，协议/格式库复用充分，runner 和长期原件可用，持续集成稳定 |
| 基准 | 5–8 周 | 两至三条有效开发线，包含平台差异、修复、审查、阶段发行和长测 |
| 保守 | 9–12 周以上 | TLS 后端重大移植、VFS 重构、ABI/64K/Loader 回归、平台或镜像资源阻塞 |

RC 基准窗口为 5–8 周，保留了实际 24 小时长测、审查及修复时间。没有足够的吞吐样本把已结案人时等比例折成日历缩短量。此处未承诺 RC 或 v1.0 的发布日期。

建议在 v0.1、v0.2-alpha、TLS 后端准入、v0.3 与 M7 PoC 完成后，根据真实剩余合同、返工、CI 等待和人员决策重新估算。只记录有数据支持的实际时间，不把全部 GitHub Actions runner 分钟当作工程人时，也不按票据数量机械外推。

## 11. 版本及制品身份管理

### 11.1 独立身份

| 对象 | 版本/身份策略 |
| --- | --- |
| Qaplet Runtime / CLI | SemVer：`0.1.0-alpha.1` 等；同一版本事实源生成所有声明 |
| C Embed SDK | 独立 ABI 版本（当前 ABI 1），随 Runtime 发行但不机械联动 ABI 号 |
| Bellard QuickJS | 精确 commit、Git tree、补丁清单、物化源码摘要及实际编译选项 |
| Cosmopolitan | 明确批准的 Release/Asset 或固定候选 Artifact，原始 ZIP 摘要及组件清单 |
| Node 兼容目标 | 固定 Node Oracle（当前 v24.21.0）与逐项能力合同；不是伪装 Node 版本 |
| QJB | 独立格式 schema/major；不假定历史 quickjs-cosmo 包格式兼容 |
| 应用 APE | 应用入口、模块与资源、构建配方、SDK/引擎/工具链、原始字节摘要 |
| 外置资源包 | 资源格式版本、内容/清单摘要和依赖身份 |
| 发布证据 | 绑定源码/配方/消费者/实际测试/评估器身份、平台、环境及原始日志 |

0.x 允许受控的兼容性调整，但必须在发行说明中明确并提供升级路径。已声明 SDK ABI 和 QJB 格式合同不能在同一标识下静默破坏。已有锁机制与 capability matrix 是事实源，文档不应成为另一套可独立修改的版本数据库。

### 11.2 版本推进策略

- Alpha：有限、真实可用的纵向闭环，明确范围和未支持事项；安全/来源/声明合同仍必须通过。
- Beta：目标功能集基本冻结，重点修复兼容性、可靠性、性能及交付问题。
- 0.x 非预发布版：该版本声明合同已收口，可以获得持续使用反馈；不等同 v1.0 的长期兼容承诺或 M8 正式发布通过。
- RC：正式发布候选，冻结版本功能与依赖，按适用 M8/M9 验收；必要缺陷修复使用下一 RC。
- v1.0：经批准的正式支持范围、版本化合同、发行证据与长期维护边界。

Alpha/Beta 数量根据真实需求决定，避免每个任务或 CI 成功就打一个产品版本。补丁发行 `0.x.y` 应用于当前版本范围内修复及安全更新；能力范围显著扩展采用新的 minor。所有公开版本均保留原有制品与变更记录，不以覆盖同名 ZIP 进行静默更新。

### 11.3 最小发布记录（建议字段，不强制新增 schema）

优先复用项目既有报告、能力矩阵与严格证据读取器。每个产品版本仅需有一份可审查的发行记录或等价 manifest：

```yaml
# 示意，字段映射至现有工具，非实际发布数据。
version: 0.1.0-alpha.1
channel: preview
source_commit: null
input_lock_digest: null
recipe_digest: null
sdk_abi: 1
capability_matrix_digest: null
supported_platforms: []
artifacts: []
applicable_gate_results: []
known_differences: []
unsupported_features: []
retained_inputs: []
preview_ready: false
release_ready: false
approval: pending
```

不将上述示例中的空值或待验状态当作真实验收记录。只有实际数据、独立回读和相应批准齐备后才签发结论；不需要为实现此记录再开发一套复杂的发行治理系统。

## 12. 分版本验收与持续质量

### 12.1 每个公开版本的共同硬门槛

| 门禁 | 核心要求 |
| --- | --- |
| 输入身份 | 固定源码、依赖、补丁、工具链、配方及必要原件，无隐式网络获取或滚动 fallback |
| 制品身份 | 公开文件、manifest、SHA-256、SDK/CLI/能力声明一致；目标端实际消费所声明字节 |
| 功能合同 | 新增及受影响的既有能力真实验证，unsupported/known difference 精确披露 |
| 安全与资源 | 适用预算、取消、错误、清理、内存安全、输入拒绝和供应链负向检查通过 |
| 平台范围 | 声明 OS/CPU/页大小/Loader/运行方式，原生与完整系统 QEMU 分开，不能以静态 ELF 或 qemu-user 替代真实页内核合同 |
| 真实应用 | 使用固定原包/夹具、真实 CLI 或包外 SDK，不用占位导出或假包证明兼容 |
| 证据 | 既有严格回读、source/recipe/raw 绑定，必需 fail/skip/not_run/timeout 阻断 |
| 可用性 | 文档、运行说明、限制、已知差异、校验和与回滚说明齐备 |
| 发布授权 | 按保护规则明确批准 tag、上传制品、公开 Release；候选验证不自动授权发布 |

### 12.2 发行门禁的增量矩阵

| 门禁 | v0.1 | v0.2 | v0.3 | v0.4 | v1.0 RC |
| --- | --- | --- | --- | --- | --- |
| 固定依赖、基础 Runtime/SDK、适用平台合同 | 必需 | 回归 | 回归 | 回归 | 全量适用 |
| 真实 npm CLI、TTY、终止、资源回收 | 必需 | 回归 | 回归 | 回归 | 全量适用 |
| QJB 严格格式、VFS、独立 APE | 不声明 | 必需 | 回归 | 回归 | 全量适用 |
| 三个真实 App APE + 通用 C Host | 不声明 | 完整 v0.2 必需 | 回归 | 回归 | 全量适用 |
| TCP/DNS/TLS/HTTP/Fetch/SSE/WS | 不声明 | 不新增 | 按子版本及声明必需 | 回归 | 全量适用 |
| ZIP64/大资源/外置包 | 不声明 | 不新增 | 不新增 | 按声明必需 | 按正式批准范围 |
| SBOM、许可、摘要与版本说明 | 预览范围必需 | 更新 | 更新 | 更新 | 完整正式 |
| 长期输入/制品留存 | 预览可靠留存 | 持续完善 | 持续完善 | 持续完善 | 正式不可变归档必需 |
| 真实 24h 发布 soak | 不声称通过 | 按风险提前开展 | 按风险提前开展 | 按风险提前开展 | 必需 |
| 最终 M8/M9 发布判定 | 不适用 | 不适用 | 不适用 | 不适用 | M8/RC；M9 批准正式发布 |

“不声明”不表示允许隐藏已有安全问题；“回归”指当前版本适用的真实回归，不是复制旧通过成绩。早期发行不撤销原有 M0–M3、B/C 或 M8 强制合同。所有历史欠项保留真实状态及责任归属。

### 12.3 CI 和证据复用

沿用[现行 CI](../development/ci.md)。[CI 执行分级 v2](qaplet-ci-execution-profile-v2.md) 的 P0 已合入，P1-2 的增量回读与独立 Quality Lab 须另行验收。

1. Local/Fast 验证开发中的受影响功能和公共 SDK/CLI 接缝，使用已核验的热缓存，不在构建时联网修复输入。
2. Targeted Cross 优先否定实际平台风险（Windows I/O、Darwin Loader/TTY、ARM64 页大小等）。共享 native/ABI/输入变更按既有风险规则提高门禁。
3. 稳定候选执行 Full 或阶段所需完整矩阵，统一 Ubuntu producer、其他目标消费相同制品。严禁把候选状态提前修改为 pinned 以绕过验证。
4. Release 使用已冻结供件的适用证据，缺失、矛盾、错误摘要、未完成或不相关原件不能签发正式通过。

同身份证据复用须实际核验输入/配方/合同/平台一致性；产品、工具链、编译器、评估器或公开合同变化须据影响刷新证据。评估器变化不必机械重编译完全相同的产品，但需要明确原件身份和重新回读结论。避免为每个工单生成新 CI 工作流、大量重复材料或进行与风险无关的全平台运行。

## 13. 风险登记与回退决策

| 风险 | 影响 | 应对 | 触发决策 |
| --- | --- | --- | --- |
| 工具链或 QuickJS 补丁回归 | v0.1 延迟、后续基线不稳 | 保留 A/B，按 §2.2 复核与回退 | 重大安全/ABI 或不可控引擎差异阻断受影响发行 |
| Windows Console、Darwin Loader/线程、ARM64 64K | 跨平台声明受影响 | 真实系统验证、同步 SYSLIB 11 Loader、保留必要对齐补丁 | 必需平台失败不得冒称通过；平台范围调整须审批 |
| M3 Resolver 与真实 FS 高耦合 | M5/M6 返工 | 先建立 Provider 接缝的最小纵向测试，保持模块身份 | 不新增重复模块系统；重大接口变化独立评审 |
| TLS 后端不满足安全与可移植性 | v0.3 关键路径 | 早期唯一后端评估、固定依赖、负向和互操作验证 | 安全不足时不发行 HTTPS/Fetch，明确调整范围 |
| 动态 require、native addon 兼容长尾 | v0.2 无边界延期 | 选定真实应用与声明 API，显式 include/deny 和诊断 | 不为单一不支持包重做 Runtime |
| ZIP/mmap 生命周期、4GB/64K 约束 | M7 安全或稳定性问题 | 实际文件偏移、严格整数/索引检查、有限 view、读拷贝回退 | 未成熟能力明确 experimental，是否影响 v1 由用户决定 |
| runner/权限、归档过期或丢失 | 无法执行正式验证或复现 | 原始 ZIP 与源码长期保留、独立镜像、缓存核验 | 缺必需证据时保持 blocked，不承诺发布时间 |
| 性能退化 | 大资源/网络应用体验下降 | 同环境基准、冷/热区分、长期资源观测 | 明显且可复现的合同退化阻断相应版本；不按单次微基准拍板 |
| 工程治理膨胀 | CI、材料、流程耗费产品开发时间 | 复用现有机制、按版本责任分配证据、集中独立审查 | 新工具只有确有不可替代收益才建设 |
| 发行范围不断扩张 | v1 长期无法收口 | 产品范围/支持矩阵明确，新增能力进入后续版本 | 改变正式合同、依赖或强制门禁需明确确认 |

回滚应优先回到最近已验收的完整源/输入/配方组合，而不是只回退某个版本号。已发布制品存在安全问题时，应更新发布说明、停止推荐受影响版本，必要时撤回并提供经验证的修复版本；不覆盖原件或篡改旧证据。具体撤回/发布操作需要仓库授权。

## 14. 非当前版本关键路径的能力

| 功能 | 规划归属 | 边界 |
| --- | --- | --- |
| pi-tui 更完整兼容 | v0.x 后续增量或 v1.x | 复用标准 Node TTY/Streams；不另建专用 Terminal Host |
| Browser UI Bridge | v1.x 可选扩展 | 可提前预研，默认 headless 不依赖浏览器宿主 |
| qaplet-svc | 独立应用 | 使用公开 Runtime/SDK 能力，不内嵌为 Core 特例 |
| TLS 1.3 完整适配 | 安全后端专项 | 不自动阻断首个经过安全验收的网络子集 |
| HTTP/2、HTTP/3/QUIC | v1.x 或后续 | 不提前公开支持 |
| Rust 静态模块 | 独立 PoC | 保留现有 C Core 和 APE，按真实收益准入 |
| `cosmo_dlopen()` 动态扩展 | v1.x experimental | 不能自动推导 `.node`/N-API 兼容或目标机无编译器依赖 |
| 内嵌原生程序 `fexecve` | M6 后续增强/独立专题 | 不成为纯 JS 应用发行的必需前置 |
| SQLite/WASM/其他扩展 | 可选 profile | 仅声明已验收组件及实际体积/安全合同 |
| 完整 Node.js 与任意 native `.node` | 长期研究，非 v1 目标 | 不伪造能力、版本或动态链接支持 |
| 旧 Windows Server/BSD/额外 CPU | 独立分级准入 | Cosmopolitan 5.1.0 的公开最低 Windows 版本为 Windows 10；遗留 OS 需要独立证据 |

如优先级变化，可另评这些项目的目标版本与增量投入，不计入 §9 的当前预算或扩大 v1 强制范围。

## 15. 近期执行与维护约定

### 15.1 首批行动（不新增重型流程）

- [x] R1-01 / U04 已验收，B 原件和 Console 诊断按原结论保留。
- [x] R1-02 / U08 已验收，C 已在本地晋级，远端集成见 [S0](#s0)。
- [x] CI P0 的路由、定向执行、门禁正负例与实测已完成。C 和 P0 已通过 #12 合入。
- [x] 发布 `v0.1.0-alpha.1` Runtime Preview。
- [ ] Q 线推进 `v0.1.0` 稳定版的 R1-03 历史补验和反馈修复，同时推进 M8 持续质量和实测支持的 CI P1。
- [ ] 同期由 N 线推进 M4 Transport/DNS/TCP 和 TLS 后端评估，P 线推进 M5 Provider/Resolver 与最小 QJB 闭环。
- [ ] 先取得 Commander QJB→独立 APE 的真实闭环，再完成 M5/M6 声明范围；网络开发线同步推进，M7 以实际资源索引和映射接缝为前置。
- [ ] 每个版本发布后整理可复现用户反馈，更新风险、真实工作量和下一版范围，优先复用已有测试夹具而不是增加重复验证体系。

### 15.2 文档维护

[文档索引](../INDEX.md)列出当前计划与历史材料。更新版本映射时同步相关计划，保留原始成绩及适用范围。

每次更新本路线只需要维护：

1. 当前已发布版本、冻结候选和未完成的阻塞。
2. 下一版用户价值、范围、验收合同和依赖。
3. 实际剩余工作量、关键路径、资源限制和已确认的版本调整。
4. 对应版本的发布记录与证据链接。

不要建立与现有 capability matrix、工具链锁、阶段任务、CI/evidence 判定相竞争的状态事实源。计划文档中的状态不能替代真实执行结果。

## 16. 最终建议与完成定义

Qaplet 接下来的优先目标应是：

- **下一预览版 `v0.2.0-alpha.2`** 使用已发布的应用供件对照验证。通用解压式 Install Bootstrap 作为第三个应用场景，记录解压、路径、权限、回滚和错误处理缺口。Windows Legacy 与 Native ELF 单独预研。
- **并行收尾 `v0.1.0` 稳定版**，完成 M2 #24–27、反馈修复和单独的稳定版发布判定。
- **网络与应用发行并行推进**：v0.3 提供经安全验证的网络通信和相应应用交付。
- **补齐大资源与正式质量**：v0.4 扩展大资源场景，M8 完成实际发布证据，M9 进行 v1.0 独立判定。

B/C 依赖验收已完成。本路线不签发 CI 改造、预览或正式发行结论，原有 M0–M9 的完成条件保持不变。重大范围调整、门禁变更及发布行为均须另行获得明确授权。

**长期目标不变：以已经建设的 Runtime 和可信工程基础，持续交付真正能运行、能打包、能联网、能跨平台发行的 JavaScript 应用，而不是不断扩大底层兼容和工程治理系统本身。**
