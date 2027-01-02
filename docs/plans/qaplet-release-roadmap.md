# Qaplet 发行路线图

## 当前目标与验收

面向 Windows x64 和 Ubuntu x64 的应用作者，目标是让可信 JavaScript 应用从源码打成 QJB，再编译为可离线运行的独立程序。按[主包指南](../guides/portable-applications.md)核对版本、启动、输出和退出。桌面应用还要验证会话与关闭，外置资源要连同配套文件一起验证和回退。

| 要判断什么 | 依据与边界 |
| --- | --- |
| 用户拿到哪一版 | [公开预览及未发布改动](../../CHANGELOG.md)分列。用 [VERSION](../../VERSION) 确定源码版本，另核对提交、配方与制品摘要。[ADR 0027](../adr/0027-product-version.md) 区分产品、ABI 和格式身份 |
| 近期改进 | 按 §11.2 收敛兼容性和可靠性。复测[安装器](../development/installer.md)的预算边界、取消及恢复和[桌面资源](../../examples/desktop-shared/README.md)的正确读取与关闭。以获批任务规格和[适用合同](../../scripts/catalog/contracts.json)为准 |
| 可以声明什么 | 只声明已验证的[能力子集](../../compat/matrix.json)。不承诺完整 Node.js、任意 npm 包或原生插件。真实业务要用相应输入另验，示例通过只覆盖示例 |
| 何时能交付 | [预览最低合同](#45-预览版最低准入合同)与[共同硬门槛](#121-每个公开版本的共同硬门槛)同时适用。按[现行 CI](../development/ci.md)区分三端产品资格、五端完整资格、冻结包试用和发布授权。长测按合同记录，不能用短测代签 |
| 尚未决定什么 | 下一版本号、日期和扩展平台承诺待确认。§4 的 M2 历史补验、不可变镜像以及 [M8/M9](qaplet-release-history.md#8-v100-rc1-与-v100) 的正式判定须各自核证，预览发布不关闭这些责任 |

<a id="s0"></a>

**查历史**　[S0 原始证据与回退](qaplet-release-history.md#s0) · [旧版工作包与估算](qaplet-release-history.md) · [依赖晋级记录](../reviews/)。
下文保留原章节编号以便引用。§4 记录首个 Runtime Preview。§11–12 保留版本与验收政策，§13 记录原计划风险。§11.1 的 SDK 随包说明和 §12.2 的外置包排期属于早期规划。按 [ADR 0027](../adr/0027-product-version.md#升级和验证)，v0.3.0-beta.1 的独立 SDK 仅内部核验，产品与完整平台资格都要求各原生目标读取外置 STORE 样本。§12.3 的旧档位按 [ADR 0015](../adr/0015-ci-verification-scope.md) 和目标提交的实际计划解释。

## 4. v0.1.0 — Runtime Preview

[v0.1.0-alpha.1 Runtime Preview](https://github.com/moorefu/qaplet/releases/tag/v0.1.0-alpha.1) 与 `v0.2.0-alpha.1` 均已发布。2026-12-18 的 `preview_ready=true`、`release_ready=false` 仅记录当时的预览和正式发行判定。

### 4.1 用户价值与范围

让应用作者获得一个可独立运行文件 JS 和精选 npm CLI 的小型 Runtime，同时让原生应用可以用公开 C SDK 嵌入 JavaScript。

声明支持：现有 M3 验收范围内的 ESM/CJS/JSON、package resolver、Buffer/Events/Streams/FS/Path/URL、process/timers/nextTick、直接子进程、TTY/readline、Commander/Clack、静态 C SDK。

不承诺：完整 Node.js API、任意 npm 包、网络产品 API、QJB、应用编译器、任意 native addon、网络 TLS、完整 pi-tui、浏览器 GUI、Windows 遗留版本。

在 Linux x86-64 上先按[首版说明](../releases/v0.1.0-alpha.1/RELEASE-NOTES.md#verify-and-extract-the-download)校验、解压，再按[文件应用示例](../releases/v0.1.0-alpha.1/RELEASE-NOTES.md#try-a-file-application)设置执行权限，从发行目录运行文件应用。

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

[首版能力矩阵](https://github.com/moorefu/qaplet/blob/v0.1.0-alpha.1/compat/matrix.json)与 CLI 输出 `qaplet 0.1.0-alpha.1 (Embed SDK ABI 1)` 对应。后续版本继续从同一来源校验 CLI、SDK、制品清单、SBOM 和发行说明。已公开制品不可覆盖，修复使用新版本号。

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
- 公开声明的 OS/CPU 及功能均有实际正负测试和同字节证据。依据[存档 §2.2](qaplet-release-history.md#s0) 核对五原生及实际 ARM64 64 KiB 的身份，发行供件变化时刷新受影响合同。未验证的平台不得宣传为支持。
- 已声明的 M3 CLI/SDK/Node 能力及真实 npm 应用通过当前供件的适用合同，登记差异逐项说明。
- 适用资源限额、取消、终止、异常、生命周期、文件与终端恢复、离线构建等高风险验证无未处理的有效阻断。
- 依赖安全修复与已知风险已审查；原件可重新取得，校验、许可及预览版必需供应链证据完整。长期不可变镜像未完成时不得宣称正式发布门禁通过；公开预览仍需可靠、受控的输入/制品留存，并经实际预览准入批准。
- 发行物、文档、能力矩阵和版本号一致；有明确回滚/撤回方式；对外标记为 Preview/Pre-release。

`preview_ready` 是建议的判定维度，不要求新增同名代码字段。可由现有 evaluator、报告或版本记录表达；它与正式 `release_ready` 分开。M8 的 24h soak、正式镜像、全部发布 profile 等未完成时应继续保持真实的正式发布状态。

后续预览仍按实际供件单独判定，公开发行须另行批准。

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
| 工具链或 QuickJS 补丁回归 | v0.1 延迟、后续基线不稳 | 保留 A/B，按[存档 §2.2](qaplet-release-history.md#s0) 复核与回退 | 重大安全/ABI 或不可控引擎差异阻断受影响发行 |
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
