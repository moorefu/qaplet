# 发行规划存档 · 2026-12-18

这里保留[旧版规划](https://github.com/moorefu/qaplet/blob/27642777e4790bd70c7b01868700cfc0401ef625/docs/plans/qaplet-release-roadmap.md)的原始基线、工作包、估算、风险和首批行动。下文的“当前”、待办、版本映射和执行分级均按当时的日期理解。计划时间仅用于复盘。现行范围和验收见[发行路线图](qaplet-release-roadmap.md)，其中保留 §4 和 §11–13。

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

TLS 后端是 M4 的主要不确定性。Cosmopolitan 5.1.0 更新了根证书，不等于网络 TLS 安全验收已经完成；其线程 TLS ABI 也不是 TLS 网络协议。旧版 TLS 代码不得未经维护状态和安全审查直接投入发行。根据真实评估选择一个受控后端，核对库版本、补丁、符号闭包、许可证、漏洞处置和 SBOM。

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
