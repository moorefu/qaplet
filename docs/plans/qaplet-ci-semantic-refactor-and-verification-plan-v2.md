# Qaplet CI 语义化重构、跨平台验证与自动发布方案 v2

## 0. 本版新增目标

上一版方案主要回答测试和 CI 如何分级。本版进一步处理更根本的问题。当前代码把产品能力、历史里程碑、验证阶段、发布等级、平台目标和测试负载混在字符串、布尔值、目录名和 workflow 条件中。继续在现有结构上添加更多 `m4`、`m5`、`qualification`、`legacy` 和特殊 if，会让每次优化都增加新的历史分支。

本版的目标是建立一个语义模型，让代码表达以下事实。

- 测试验证的是哪个能力合同
- 合同需要什么输入和生产物
- 合同适用于哪些 OS、架构、页大小和执行方式
- 合同属于反馈、集成、资格还是发布目的
- 合同需要什么 workload 和证据
- 当前结果是 pass、fail、not_applicable、not_run 还是 blocked
- 这个合同是否是历史兼容证据，是否仍然属于当前产品承诺

`M0`、`M1`、`M2`、`M3`、`Fast`、`Cross`、`Full`、`Qualification`、`legacy` 和 `C9` 可以继续作为历史记录中的别名，但不应继续作为新代码的核心业务判断。

## 0.1 当前历史硬编码负债

对当前代码搜索后，阶段和历史概念集中在以下位置。

| 位置 | 当前负债 | 语义化方向 |
|---|---|---|
| `scripts/ci_tiers.py` | `tier`、`validation_profile`、`m3_mode`、`run_fast`、`run_cross`、`run_full`、`run_cli` 多组互相推导的字段 | 统一为 `delivery_intent`、`verification_level`、`execution_mode`、`required_contracts`、`targets`、`workloads` |
| `scripts/ci_profiles.py` | `fast`、`integration`、`full`、`qualification` 直接绑定 3/3、5/6、10/12、1000/100 | 使用命名 workload，例如 `feedback_short`、`integration_standard`、`qualification_standard`、`release_endurance` |
| `scripts/m3_groups.py` | `LANES`、`DARWIN`、`ARM_LINUX` 和每组重复的 `oracle` | 使用统一 contract catalog，每个 contract 声明能力、平台、输入、证据和负载 |
| `scripts/m3_ci.py` | 以字符串 lane 名分派大量逻辑，重复校验 supply、host 和 lineage | 使用 `ContractSpec` 驱动的通用 runner，按 contract ID 调用执行器 |
| `scripts/sdk.py` | `HOST_CASES`、`QUALIFICATION_LOOPS`、`m2-*` 和 `m3-*` 用例名直接表达历史阶段 | 将用例定义为资源生命周期、进程、模块、CLI、异常等语义合同，历史 ID 作为 alias |
| `.github/workflows/m0.yml` | `out/m0`、`m1-sdk-build`、`m2-probes`、`run_fast` 等名称 | 使用 `out/verification/<run-id>/<artifact-kind>` 和 plan JSON 生成矩阵 |
| `.github/workflows/m3-acceptance.yml` | 53 个手写 lane step、大量 `m3_mode` 和 profile 条件 | workflow 只负责调用 `plan`、`produce`、`consume`、`gate`，lane 由计划文件生成 |
| `scripts/evidence_m3_*` | 以 M3 阶段命名的证据读取器和历史连续性读取器 | 当前产品证据与历史兼容证据分目录，reader 以 contract ID 工作 |
| `tests/contracts/test_workflow_m3.py` | 直接断言某些 lane 必须在所有 native target 上运行 | 断言 catalog 的 applicability 和 required target，不再断言历史 workflow 形状 |
| `Makefile`、`GNUmakefile` | `test-foundation`、`check-m0-ci`、`m2` 输出路径混合 | 使用 `verification check`、`verification build`、`verification run` 的语义入口，旧 target 仅保留兼容别名 |
| 文档和 release 目录 | 阶段名称成为产品能力和发布范围的隐含依据 | 阶段只描述历史，产品承诺改由 support matrix 和 release manifest 表达 |

这些负债的共同特征是同一个词同时表示多个含义。例如 `Full` 既可能是变更风险级别，也可能是 workload profile，也可能代表完整平台矩阵。`M3` 既可能表示 Node 兼容性能力，也可能表示某次证据读取器和某条 workflow。语义化重构必须拆开这些维度。

## 0.2 目标领域模型

### 验证对象

```text
Capability
  └── Contract
        ├── Inputs
        ├── Producer requirements
        ├── Applicable targets
        ├── Workloads
        ├── Evidence requirements
        └── Executor
```

示例能力不再叫“ M3 files ”，而叫 `filesystem.path_resolution`、`filesystem.async_io`、`process.child_lifecycle`、`sdk.public_abi`、`runtime.startup`。

### 交付目的

交付目的和测试内容分开表达。

| 语义字段 | 示例值 | 说明 |
|---|---|---|
| `delivery_intent` | `developer_feedback`、`integration`、`qualification`、`release_candidate`、`publish` | 当前工作为什么运行 |
| `verification_level` | `smoke`、`targeted`、`standard`、`qualification`、`release` | 需要多深的证据 |
| `execution_mode` | `build`、`consume`、`replay`、`endurance`、`assemble` | 运行方式 |
| `change_scope` | `docs`、`runtime`、`platform`、`toolchain`、`packaging`、`release`、`unknown` | 变更影响范围 |
| `evidence_policy` | `feedback`、`integration_gate`、`qualification_gate`、`release_gate` | 结果能授予什么结论 |

### 目标描述

目标不能只用 `linux-x64` 字符串表示。应使用结构化 target。

```json
{
  "id": "linux-x64",
  "os_family": "linux",
  "architecture": "x86_64",
  "abi": "gnu",
  "page_sizes": [4096],
  "execution_modes": ["native", "ape-loader"],
  "release_supported": true
}
```

ARM64 64 KiB、Darwin Rosetta、Windows PE、Linux APE loader 都是 target capability 或 execution mode，不应继续散落在 workflow if 中。

### 合同描述

建议使用仓库内的 JSON catalog。项目已经使用 JSON fixture 和标准 Python，先不增加 YAML 依赖。

```json
{
  "id": "filesystem.path_resolution",
  "kind": "product_behavior",
  "capabilities": ["filesystem", "path_url"],
  "executor": "scripts/verification_runner.py:path_url",
  "inputs": ["sealed_sdk", "node_oracle_optional"],
  "targets": {
    "linux-x64": "canonical",
    "win-x64": "differential",
    "darwin-x64": "differential",
    "darwin-arm64": "differential",
    "linux-arm64": "smoke"
  },
  "workloads": {
    "developer_feedback": "feedback_short",
    "integration": "integration_standard",
    "qualification": "qualification_standard",
    "release_candidate": "release_smoke"
  },
  "evidence": ["case_receipt", "host_facts", "artifact_identity"],
  "historical_aliases": ["path-url-c", "M3-files"]
}
```

每个 contract 只声明一次适用目标。Linux x64、Windows x64 和 Darwin 的差异由 catalog 表达，workflow 不再复制 lane 命令。

## 0.3 统一计划和证据结构

### 新计划对象

`ci_tiers.py` 不应继续直接生成一组互相耦合的布尔字段。建议由 `scripts/verification_plan.py` 生成如下结构。

```json
{
  "schema_version": 2,
  "plan_id": "<sha256>",
  "source": {"commit": "<sha>", "tree": "<tree-sha>"},
  "change_scope": ["runtime", "platform"],
  "delivery_intent": "integration",
  "verification_level": "standard",
  "execution_mode": "consume",
  "contracts": [
    {"id": "runtime.startup", "required": true, "selection_reason": "shared native runtime"},
    {"id": "filesystem.path_resolution", "required": true, "selection_reason": "changed node_file"}
  ],
  "targets": ["linux-x64", "win-x64"],
  "workloads": ["integration_standard"],
  "artifacts": ["portable_supply", "native_consumers"],
  "pending_requirements": ["qualification_gate"],
  "execution_status": "planned",
  "release_ready": false
}
```

旧字段在迁移期由 adapter 派生。

```text
run_fast  <- delivery_intent == developer_feedback
run_cross <- verification_level in {targeted, standard} and target scope includes native pair
run_full  <- verification_level == qualification
m3_mode   <- compatibility mapping only
validation_profile <- workload profile compatibility alias
```

新逻辑只能读取语义字段。旧字段不能再参与新的条件分支。

### 新证据对象

证据 receipt 也应脱离阶段命名。

```json
{
  "schema_version": 2,
  "contract_id": "process.child_lifecycle",
  "delivery_intent": "qualification",
  "target": "win-x64",
  "source_commit": "<sha>",
  "producer_manifest": "<sha256>",
  "executor": "scripts/verification_runner.py",
  "cases": {"spawn-reap": "pass", "cancel-close": "pass"},
  "host": {"os": "Windows", "arch": "x86_64"},
  "status": "pass",
  "conclusion": "qualification_evidence"
}
```

`m3-ci-lane.v1` 等旧 schema 继续只读。新执行不得再生成 `m3` 专属 schema。

## 0.4 语义化重构后的代码布局

建议采用逐步迁移的目录结构。

```text
scripts/
  verification_model.py       # enums, dataclasses, schema validation
  verification_catalog.py     # contracts, targets, workloads loading
  verification_plan.py        # change scope to semantic plan
  verification_producer.py    # locked inputs and portable supply
  verification_runner.py      # generic contract executor
  verification_evidence.py    # receipts, aggregation and gate
  verification_release.py     # candidate assembly and publish checks
  compatibility/
    ci_tiers_v1.py            # old CLI and fields adapter
    m3_ci_v1.py               # old lane command adapter
    artifact_names_v1.py      # old output and artifact names
  catalog/
    contracts.json
    targets.json
    workloads.json
    policies.json
```

旧的 `m3_ci.py`、`ci_tiers.py`、`sdk.py`、`m2_*.py` 和 `evidence_m3_*.py` 不需要一次性删除。先让它们变成兼容入口或专用 executor，再把新语义模型放到唯一的 plan 和 gate 入口。

## 0.5 历史阶段的迁移规则

### 阶段名只保留在历史边界

以下内容可以继续出现。

- 历史 release notes
- 已发布 artifact 的原始名称
- 旧 receipt 的 schema 和读取器
- migration map 中的 alias
- 历史验收报告和 changelog

以下内容不应再出现。

- 新 workflow 的 job 名称使用 `m0`、`m3` 表示业务职责
- 新测试选择通过 `m3_mode` 或 `tier == full` 判断
- 新 artifact 目录使用 `out/m0`、`out/m3-ci` 表达当前验证目的
- 新 contract 通过阶段名字推导平台适用性
- 新代码通过 `legacy`、`C9` 判断是否属于当前产品承诺

### 兼容别名表

```json
{
  "fast": {"delivery_intent": "developer_feedback", "verification_level": "smoke"},
  "integration": {"delivery_intent": "integration", "verification_level": "standard"},
  "cross": {"delivery_intent": "integration", "verification_level": "targeted"},
  "full": {"delivery_intent": "qualification", "verification_level": "qualification"},
  "functional-full": {"delivery_intent": "qualification", "verification_level": "qualification", "execution_mode": "replay"},
  "qualification": {"delivery_intent": "qualification", "verification_level": "qualification"},
  "legacy": {"compatibility_class": "historical"},
  "C9": {"compatibility_class": "historical_m2"}
}
```

这些别名只在 CLI 输入、旧 artifact、旧 report 读取时有效。内部对象不保存别名作为主字段。

## 0.6 Workflow 语义化改造

### 旧流程问题

`m3-acceptance.yml` 目前把大量业务语义写成 workflow step。一个 lane 的执行、供件检查、host facts、报告路径和 artifact 上传分散在多个 step 中。这样会产生三个问题。

- 业务选择逻辑无法在本地复用
- workflow contract tests 只能检查字符串和步骤位置
- 新增能力会复制一整组阶段条件和 artifact 名称

### 新流程

workflow 只做调度，所有选择由 Python 计划器产生。

```yaml
- name: Create semantic verification plan
  run: python scripts/verification_plan.py plan --event-json "$GITHUB_EVENT_PATH" --report out/verification/plan.json

- name: Build one portable supply
  if: steps.plan.outputs.needs_producer == 'true'
  run: python scripts/verification_producer.py build --plan out/verification/plan.json --output out/verification/producer

- name: Export target contract matrix
  run: python scripts/verification_plan.py matrix --plan out/verification/plan.json --github-output "$GITHUB_OUTPUT"

- name: Run target contracts
  run: python scripts/verification_runner.py run --plan out/verification/plan.json --target "${{ matrix.target }}" --contracts "${{ matrix.contracts }}"

- name: Evaluate semantic gate
  run: python scripts/verification_evidence.py gate --plan out/verification/plan.json --results out/verification/results --report out/verification/gate.json
```

对 workflow 的静态测试应检查计划器、matrix、gate 和失败传播。它不应要求某条旧 lane 位于第 37 个 step。

### 构建 consumer 的语义化

当前 supply job 的 36 个 `build-*` 命令仍需保留实际 consumer 编译，但不应继续在 YAML 中逐个维护。增加以下入口。

```text
verification_producer.py build-supply
verification_runner.py build-consumers --contracts <contract ids>
```

每个 contract 仍单独产生 build receipt、命令日志和 artifact。合并的是调度和共享初始化，不是把多个合同压成一个无法区分的二进制。

## 0.7 测试合同的语义化改造

### 按测试族而不是按历史阶段组织

建议把 1,481 个 contract case 归入以下测试族。物理文件可以暂时不移动，先由 catalog 记录归属。

| 测试族 | 主要内容 | 默认层级 |
|---|---|---|
| `planner_contracts` | change scope、plan、matrix、gate、失败传播 | L1 以上 |
| `input_contracts` | toolchain、QuickJS、recipe、helper、缓存身份 | L1 以上 |
| `runtime_contracts` | startup、engine、Promise、GC、events、exit | 受影响能力 |
| `host_contracts` | process、stdio、TTY、native I/O、文件系统 | L2/L3 |
| `sdk_contracts` | public ABI、package external、typed capabilities、relocation | L2/L4 |
| `compatibility_contracts` | Node Oracle、legacy continuity、C9 | L4 或兼容声明变更 |
| `guest_contracts` | QEMU、4 KiB/64 KiB、Guest transport | L4 |
| `packaging_contracts` | QJB、installer、archive、large assets | packaging/RC |
| `network_contracts` | DNS、TCP、TLS、HTTP、SSE、WebSocket | network/RC |
| `release_contracts` | version、checksum、SBOM、trial、publish | RC/L5 |
| `service_contracts` | Windows Job、SCM | service 变更 |

### 不再以历史阶段推导适用性

测试用例适用性由 `contract_id`、`target_selector` 和 `input_requirements` 决定。例如 `filesystem.path_resolution` 的 Windows case 不是因为它属于 M3，而是因为 contract catalog 声明 Windows path semantics 为 required target。

### 处理 skip

`skip` 不能继续被当作“测试已经被发现”。结果必须区分。

- `pass` 已执行并通过
- `fail` 已执行并失败
- `not_applicable` 对当前 target 不适用
- `not_selected` 当前 delivery intent 不要求
- `blocked` 需要的 producer、Guest 或输入缺失
- `not_run` 应运行但没有执行

L1/L2 可以有 `not_selected`。L4/L5 对 required contract 的 `blocked` 和 `not_run` 必须失败。

## 0.8 去除历史负债的实施顺序

### 阶段 A，先建立语义模型，不改变行为

1. 新增 `verification_model.py` 和四个 catalog 文件。
2. 把当前 `ci_tiers.py` 输出转换成新 plan，同时保留旧字段。
3. 为当前 Push、PR、RC、manual tier 建立 golden plan fixtures。
4. 证明新旧 planner 在现有事件上的 required contracts、targets、workloads 等价。
5. 为旧 `m3_ci` lane、artifact 名称和 schema 建立 alias reader。

这一阶段的验收重点是计划等价和证据不丢失，不改变产品测试数量。

### 阶段 B，把选择逻辑从 workflow 移到 planner

1. 生成 contract matrix 和 target matrix。
2. 把 M3 native 的 53 个手写 lane step 改成通用 runner。
3. 把 `m3_groups.py` 的目标差异迁移到 catalog。
4. 把 Oracle suite 合并为 target-level supervisor，保留每个 suite 的 case receipt。
5. 让 workflow contract tests 检查 catalog 与 gate，不再绑定旧 step 文本。

### 阶段 C，统一 producer 和 artifact

1. 定义 `portable_supply`、`native_consumer`、`guest_payload`、`evidence_bundle`、`release_candidate` artifact kind。
2. M0 integrated route 共享一次 producer。standalone M3 仅作为兼容 fallback。
3. 输出路径统一为 `out/verification/<run>/<kind>/`。
4. 旧名称只在上传和读取兼容层出现。
5. 证明 source、recipe、toolchain、SDK、Loader 和 public C archive 的 identity 后再删除第二次开发 producer。

### 阶段 D，迁移执行器

1. `m3_ci.py` 变为 `verification_runner.py` 的兼容入口。
2. `sdk.py` 的 `HOST_CASES` 迁移到 workload catalog。
3. `QUALIFICATION_LOOPS` 迁移为 `workload_cases` 的固定计数属性。
4. `m2_*` 入口迁移为 capability executor，保留旧 CLI alias。
5. `evidence_m3_*` 读取器迁移为 contract receipt reader。

### 阶段 E，删除历史负债

以下条件全部满足后才删除旧层。

- 连续两个版本的新 schema 产生完整 evidence
- 新旧 gate 对同一输入结果一致
- 旧 artifact 可以离线被新 reader 读取
- workflow contract 已不再依赖旧 step 文本
- release candidate 已使用新 manifest
- 旧 CLI 使用情况已经记录并发出弃用提示

删除顺序应是旧 workflow 分支、旧布尔字段、旧输出路径、旧 artifact alias、旧脚本文件名。历史 evidence reader 最后删除，并保留归档读取工具。

## 0.9 需要同步更新的负向测试

语义化重构会改变很多现有测试的断言方式，不能只改生产代码。

- `test_ci_tiers.py` 改为验证 old event 到 semantic plan 的映射和保守升级。
- `test_workflow_m3.py` 改为验证 catalog 中 required targets 和 workflow 生成的 matrix。
- `test_ci_profile.py` 改为验证 workload 名称、计数、warmup、长期样本和不可替代属性。
- `test_m3_groups.py` 改为验证 contract applicability、目标差异和同一 target 的 suite 去重。
- `test_m3_native_matrix.py` 改为验证 target contract matrix，不再要求公共 lane 全部覆盖五端。
- `test_core_gate.py`、`test_evidence_*` 增加 schema v2、状态枚举、缺件、错 alias、错误 source 和错误 target 的拒绝样本。
- `test_release_*` 增加 candidate manifest 到最终 release kit 的一致性检查。
- 增加 `test_semantic_catalog.py`，检查每个 contract 有 executor、targets、workloads、evidence 和历史 alias 的完整性。
- 增加 `test_legacy_boundary.py`，确保新代码不能直接 import 或读取旧阶段字段。

## 0.10 重构完成标准

只有满足以下条件，才可以称为“阶段硬编码已清理”。

1. 新增能力不需要复制 `m3_*` workflow step。
2. 新增平台只需增加 target descriptor 和适用 contract，不需要修改十多个 if。
3. 新增 workload 只需增加 workload catalog，不需要修改 `sdk.py`、`m3_ci.py` 和 workflow 各处的计数判断。
4. 新计划不再依赖 `run_fast`、`run_cross`、`run_full`、`m3_mode` 作为内部决策字段。
5. 新 artifact 路径不再使用 `out/m0`、`out/m1`、`out/m2`、`out/m3-ci` 表达验证含义。
6. `legacy` 和 `C9` 只存在于 compatibility catalog 和历史 reader，不参与当前产品能力选择。
7. 纯 Python contract、真实 host contract、Guest contract、release contract 都能从 catalog 反向列出其运行层级和平台范围。
8. 任意 required contract 缺失、blocked、not_run、错误 source 或错误 artifact 都能被统一 gate 拒绝。
9. 同一份 semantic plan 可在本地、GitHub Actions 和候选发布流程中执行。
10. 历史证据仍可读取，当前新结果不再产生新的阶段专属 schema。

## 0.11 特定历史负债的处理方案

### `sdk_legacy.py` 和 229 条旧 M2 case

`scripts/sdk_legacy.py` 维护固定旧产品提交和 229 条 M2 ordinary catalog。它证明旧 SDK 的兼容性，不能继续被当成当前 runtime 的默认合同。

迁移方案如下。

1. 将它登记为 `compatibility.legacy_sdk` contract，字段包含旧 source commit、case set digest、适用版本和 release cadence。
2. 从普通 native execution 移到 Candidate、Release 或 SDK ABI 变更路径。
3. 由新的 compatibility runner 读取旧 catalog，并生成统一的 `contract_id` receipt。
4. 用当前 runtime contract 与旧 catalog 生成一次对照报告，确认哪些 case 已被新合同覆盖。
5. 连续一个正式 release cycle 保留旧对照和新合同双证据，之后删除 `qaplet-sdk-legacy` report kind 和旧 producer 分支。

### C9 历史连续性链路

C9 由 `sdk_m2_cycles.py`、`m2_native_matrix.py`、`evidence_m3_legacy_continuity.py` 和 `m3_ci.py::run_legacy_cycles` 共同组成，固定旧协议、1,000 lifecycle 和 100 mixed。它包含额外 OS observer、ConPTY 和旧资源回收证据。

它应被标记为 `compatibility.historical_m2`，保留在发布候选和兼容性 cadence。当前 `lifecycle`、`mixed` 和新的 resource ownership 合同如果已经覆盖相同资源闭环，需要先生成 case-level coverage map，再决定删除 C9。不能只因为新 workload 计数相同就直接删除旧证据。

### M1 evidence 和旧 report kind

`m1_gate.py`、`evidence_selection.py`、`check_evidence.py` 中的 `m1-evidence` 分支，以及 `m1-sdk-*`、`m0-full-core-*` 前缀属于旧证据选择器。主流程已经不再以 M1 gate 作为新 producer 的入口。

处理方式是将它们放进 `compatibility/archive_reader`。新 producer 不再生成这些 profile 和 report kind。待历史 archive 全部通过统一 manifest 建立索引后，删除新执行路径，只保留离线归档读取工具。

### `legacy-m1`、`legacy-m2` case

`scripts/m3_execution_c.py` 中仍有 `legacy-m1`、`legacy-m2` case。若这些 case 只验证旧 deadline 或旧入口，应改成明确的 `compatibility.deadline` 和 `compatibility.entrypoint` contract。它们不应继续混入默认 native group。

### M4 网络能力

网络代码和 `m4_*` 脚本目前部分由 M3 qualification 条件承载，而 `ci_tiers.py` 又把 `network-tls-security` 记录为 M4、`not_implemented`、非 required。这说明产品能力和验证门禁的边界已经失真。

网络必须成为独立 capability。

- 当前版本不发布网络能力时，网络测试进入手动 preview 或 network 变更专项，不由 qualification 自动带入。
- 当前版本发布网络能力时，catalog 登记 `network.http`、`network.tls`、`network.sse`、`network.websocket`，为它们设置独立输入、平台和 `release_required`，并生成独立 gate。
- 新代码不能通过 `validation_profile == qualification` 推断网络是否运行。
- M4 不能继续作为 M3 的隐含子阶段。

## 0.12 语义化重构的边界

这次重构的目标是清理表示和调度负债，同时保持产品行为合同。以下内容属于允许的结构变化。

- 旧阶段名称改为历史 alias
- workflow step 改为动态 matrix
- artifact 路径和 report kind 改为语义名称
- 多个执行器共享初始化和 host context
- 公共 producer 合并，前提是 recipe、字节和 lineage 已经证明一致
- 历史兼容测试从默认路径移到 compatibility profile
- 静态 contract 按测试族和变更范围选择

以下内容不能被“重构”名义掩盖。

- 删除仍在产品支持矩阵中的平台行为
- 以短 workload 替换 Qualification 的固定长 workload
- 以 `not_selected` 代替 required contract 的 `not_run` 或 `blocked`
- 将历史 evidence 改签成新 source commit
- 用统一 artifact 名称掩盖不同 producer 的字节差异
- 在新 schema 中继续塞入 `m3_mode`、`M0-A` 等阶段字段

## 0.12.1 `formal_m3` 字段的语义修正

当前 `m3_ci.py` 的每个 lane receipt 固定写入 `formal_m3: false`，大量 reader 和 contract test 反复断言这个值。真正的 qualification 结论只在 provider、replay 和 gate 聚合层产生。这个字段已经变成“当前 lane 不是最终正式结论”的哨兵，名称容易误导。

新 receipt 应使用以下字段。

```json
{
  "evidence_class": "development",
  "qualification_status": "not_claimed",
  "gate_scope": "targeted_feedback"
}
```

`formal_m3` 只在兼容 reader 中读取，不能再作为新 contract 的行为条件。

## 0.13 未使用历史 Guest 脚本的清理

当前仓库中 `m2_guest_abi.py`、`m2_guest_backend.py`、`m2_guest_cycles.py`、`m2_guest_matrix.py`、`m2_guest_mixed_diagnostic.py` 和 `m2_guest_probe_supply.py` 没有被现行 workflow 调用，部分也没有被当前测试导入。它们与现在的 M0 page-gap 和 M3 Guest replay 路径存在历史重叠。

这些脚本不应继续作为可选 CI 入口保留。处理顺序如下。

1. 先用 repository-wide import 和 workflow reference 检查确认没有隐藏调用。
2. 为仍需保留的旧 evidence 建立 archive reader 或迁移说明。
3. 将这些文件移到 `compatibility/archive/m2_guest/`，标记只读历史工具。
4. 连续一个版本没有历史读取需求后删除。
5. `m2_guest_cli_matrix.py` 和 `m2_native_matrix.py` 需要单独判断。前者仍被 Guest CLI contract 使用，后者仍被 M3 native matrix 使用，不能随未引用脚本一起删除。

## 1. 结论摘要

本报告基于当前工作区的 Qaplet `main`，提交为 `3a43510`，标签为 `v0.3.0-alpha.1`。分析对象包括 `.github/workflows/`、`Makefile`、`GNUmakefile`、`scripts/`、`tests/contracts/`、`tests/native/`、`tests/fixtures/` 以及现有 CI 设计文档。

当前 CI 的测试资产覆盖很广，主要问题出在执行边界和供件复用。

1. M0 与 M3 各自重新获取 Cosmopolitan、QuickJS、APE helper、Loader，并重新构建 APE、SDK。公共 Ubuntu 生产链可以合并为一次。
2. `m3-acceptance.yml` 的 `native` job 硬编码了约 53 个 lane，并固定放到五个平台执行。现有 `scripts/m3_groups.py` 已经定义了 Linux、Windows、Darwin 和 ARM64 的差异矩阵，却没有被这个 job 采用。
3. `make check` 会发现 154 个 contract 测试文件，约 1,481 个测试用例。它是静态合同、输入锁、证据读取器和负向验证的集合，不等同于真实跨平台产品执行。M3 supply 还单独执行 `test_workflow_m3.py`，造成合同测试重复。
4. M0 的 `portable-build`、M0 的 `native-startup`、64 KiB Guest 和 M3 的历史连续性路径分别运行相近的 SDK、M2 生命周期、进程、stdio 和终端检查。它们有一部分是有意的独立证据，也有一部分可以合并为同一份供件上的一次执行。
5. `portable-preview.yml` 是手动 Windows 离线候选验证，不是自动发布流程。当前没有自动组装最终 release kit、没有自动创建 GitHub Release，也没有把 Linux x64 纳入同一冻结候选包的真实发布 smoke。
6. `acquire-nightly.yml` 是维护工具，不能进入产品 required gate。

建议保留全部高价值产品测试和失败证据，调整测试触发阶段、平台作用域和供件生产方式。精简目标应来自减少重复执行，而不是删除测试资产。

## 2. 当前 CI 结构

### 2.1 工作流和职责

| 工作流 | 当前职责 | 结论 |
|---|---|---|
| `m0.yml` | 统一入口。根据 diff 和事件选择 Fast、Cross、Full、Integration、Qualification。负责 Ubuntu 生产、M0 探针、SDK、五平台消费、64 KiB Guest、离线重建、证据聚合 | 保留为主入口，拆开生产、消费和发布阶段 |
| `m3-acceptance.yml` | M3 供件、Oracle/npm/TypeScript 输入、公共 C consumer、Node/CLI 应用、五平台 native、Guest replay、extended endurance、M3 gate | 保留能力测试和资格门禁，复用 M0 供件，改为 manifest 驱动的平台 lane |
| `foundation.yml` | ARM64 host contracts 和非 portable `make check` | 只在 foundation 或 workflow-tools 变更时调用，避免和主流程重复 |
| `portable-preview.yml` | Windows 上下载并验证冻结 Actions artifact，禁网运行 qaplet、Commander 和应用 | 变成 Release Candidate 的 required trial，增加 Linux x64 consumer |
| `svc-job.yml` | Windows Job Object、进程成员关系、deadline 和清理 | 只在 svc-job 相关文件变更或手动专项时运行 |
| `svc-scm.yml` | Windows SCM 注册、ABI、事件和清理 | 只在 svc-scm 相关文件变更或手动专项时运行 |
| `acquire-nightly.yml` | 手动下载 cosmocc Nightly 原始归档和获取收据 | 继续保留为维护入口，不进入产品门禁 |

### 2.2 `m0.yml` 的执行图

当前主流程大致如下。

```mermaid
flowchart TD
    A["tier-plan"] --> B["portable-build"]
    B --> C["native-startup 五平台"]
    C --> D["page-plan 与 64K Guest"]
    D --> E["startup-matrix 与 full-core"]
    B --> F["offline-rebuild"]
    A --> G["fast"]
    A --> H["m3 reusable workflow"]
    E --> I["required build gate"]
    F --> I
    G --> I
    H --> I
```

各 job 的价值如下。

- `tier-plan` 必须保留。它绑定事件、提交、diff、风险、平台矩阵和计划身份。计划本身不能作为产品通过证据。
- `portable-build` 必须保留为唯一 Ubuntu producer。它获取锁定输入，构建 APE、Loader、SDK、M2 probe 和专用 native probe，并在 Ubuntu 做基础执行。
- `native-startup` 必须保留平台消费，但应缩小为 startup、native I/O、平台最小 SDK smoke、必要的 M2 OS 差异测试。它不应在每个平台重复完整 SDK catalog。
- `page-plan` 和 `arm64-page-gaps` 必须保留在 Full、Qualification 或声明支持 64 KiB 的版本中。它们可以根据真实 ARM64 host 页大小只执行缺失配置。
- `startup-matrix` 必须保留作为统一证据聚合。它可以和 `full-core` 合并成一个只读 gate job，前提是仍保留两个独立报告和失败原件。
- `offline-rebuild` 必须保留在 Full、RC 和 Qualification。普通 Push 不需要执行。
- `fast` 必须保留普通 Push，但应从 `local_check.py --profile all` 改为 planner 选择的能力组。公共依赖、工具链、CI 规则和未知变更才运行 all。
- `m3` reusable workflow 必须保留，但其 supply job 不应默认重新生产和 M0 相同的公共供件。
- `foundation`、`svc-job`、`svc-scm` 应由路径作用域选择。当前它们已经有选择条件，继续保持即可。
- `ci-efficiency` 只做观测，不能被误认为产品测试或资格门禁。

### 2.3 `m3-acceptance.yml` 的执行图

```mermaid
flowchart TD
    A["m3-plan"] --> B["supply"]
    A --> C["oracle-inputs"]
    B --> D["targeted 或 native"]
    C --> D
    B --> E["extended-endurance"]
    D --> F["early-guest 或 pr-replay"]
    E --> F
    F --> G["m3-gate"]
```

当前最大的结构问题是 `supply` 和 M0 `portable-build` 生产相同类别的公共输入。第二个问题是 `native` job 的 lane 选择没有采用 `m3_groups.target_lanes()`。

## 3. 测试资产逐层盘点

### 3.1 Contract 测试

当前 `tests/contracts` 有 154 个 `test_*.py` 文件。按 AST 和 unittest discovery 对照，约有 1,481 个测试用例被收集。约 200 个用例依赖实际 Guest、native artifact、平台或历史 evidence，在普通 Ubuntu 工作区会标记为 skip 或等待外部原件。其余用例主要是本地静态合同、负向输入、读取器和纯 Python 逻辑。

主要类别如下。

| 类别 | 规模级别 | 代表文件 | 运行性质 |
|---|---:|---|---|
| CI planner、workflow、efficiency | 约 200 | `test_ci_tiers.py`、`test_ci_v3.py`、`test_workflow_m3.py`、`test_ci_efficiency.py` | 纯 Python。验证选择、门禁和失败传播 |
| 输入锁、构建、Foundation | 约 50 | `test_input_lock.py`、`test_build_ape.py`、`test_foundation.py` | 主要是合同和命令形状 |
| M0、M1、M2 | 约 110 | `test_m0a_host.py`、`test_startup.py`、`test_m2_*.py` | 部分依赖实际 artifact |
| M3 公共 C 和 Node | 约 450 | `test_m3_*_c.py`、`test_m3_native_matrix.py` | 既有 lane 读取器，也有真实 consumer 结果读取 |
| SDK 和 endurance | 约 90 | `test_sdk_*.py` | 验证 SDK 选择、生命周期和长期负载合同 |
| QJB | 约 66 | `test_qjb*.py` | 纯 Python 负向和包格式合同，当前缺少独立真实 package consumer 门禁 |
| Node Oracle、PTY、TTY | 约 57 | `test_node_oracle.py`、`test_node_pty_supervision.py` | 需要固定 Node 或平台环境的差异验证 |
| Guest 和 64 KiB | 约 45 | `test_guest_*.py`、`test_arm64_guest.py` | 依赖 Guest transport 和页大小证据 |
| Native I/O | 约 19 | `test_native_io.py` | 读取真实 OS 资源、句柄和清理观察 |
| Network | 约 24 | `test_network_*.py`、`test_m41_ws.py` | 当前主要通过 `make check` 发现，普通运行不一定执行真实网络闭环 |
| Release | 约 48 | `test_release_*.py`、`test_ape_publication.py` | 主要是 mock API、合成 ZIP 和发布元数据合同 |
| service 专项 | 约 14 | `test_svc_job.py`、`test_svc_scm.py` | 只应在对应专项进入门禁 |

`make check` 的实际语义是以下三部分的组合。

```text
check-ci
  input_lock.py audit
  foundation.py check-ci
  build_ape.py check-ci

unittest discover -s tests/contracts -v

foundation.py test-foundation --profile bootstrap
```

因此 `make check` 不能替代 Linux、Windows、Darwin 或 ARM64 的真实消费。它验证了大量编排和读取器合同，也验证了 Ubuntu bootstrap。

### 3.2 M3 能力组和具体 lane

现有 `scripts/m3_groups.py` 已经是合理的能力分组来源。每个能力组对应以下行为集合。

| 能力组 | 主要 lane | 典型 fixture / 断言 | 跨平台必要性 |
|---|---|---|---|
| engine | `startup`、`checkpoint-c`、`abort-engine-c`、`oracle` | Promise、GC、first-cause、checkpoint、执行中断、异常传播 | 主要语义可由 Linux x64 canonical 覆盖。startup、loader 和页大小需跨平台 |
| modules | `format-c`、`cjs-interop-c`、`json-c`、`package-c`、`package-cache-files`、`oracle` | ESM/CJS、JSON、package resolver、缓存、格式和权限 | 通用语义跑 Linux x64。路径、权限、junction 和 root metadata 按 OS 补测 |
| files | `sync-files-c`、`async-files-c`、`files-c`、`path-url-c`、`path-url-intrinsics`、`oracle` | 同步/异步文件、Path/URL、权限、错误、目录、链接、预算 | Windows、Darwin、Linux 的 FS 和错误码差异必须保留 |
| buffer-stream | `buffer-c`、`numeric-nan-profile`、`stream-c`、`stream-budget-c`、`oracle` | Buffer、NaN 表示、Readable/Writable、Duplex、背压、预算 | 通用语义 Linux x64。stdio、socket、pipe 的 OS 边界按平台保留 |
| process | `process-view-c`、`child-sdk-c`、`stdio-c`、`signals-c`、`signals-cli`、`oracle` | 子进程、stdio、signal、取消、退出、资源回收 | Windows CreateProcess、Job Object，Darwin process group，POSIX wait 需要保留 |
| terminal | `tty-c`、`readline-c`、`readline-terminal`、`util-console-c`、`oracle` | TTY、PTY、Readline、Console、Unicode、终端恢复 | Windows Console、Darwin PTY 和 Linux PTY 需要保留最小差异套件 |
| sdk | `builtin-capabilities`、`typed-capabilities`、`relocated` | ABI、类型声明、能力登记、移动后运行、包外入口 | Linux x64 canonical，加 Windows ABI/入口，ARM64 只做加载和 ABI smoke |
| applications | `commander`、`commander-host`、`clack` | 真实 npm 应用、CLI、terminal 交互、文件错误字段 | Linux x64 和 Windows x64 适合做发布 smoke。Darwin 只在声明支持时执行 |
| endurance | `lifecycle`、`mixed`、`full-mixed`、`soak` | 生命周期、取消/错误混合、资源退休、长时间持有 | 1,000/100 是资格样本。10,000 和 Soak 属于 RC 或专项 |

当前 native job 中约 53 个 lane run step 被固定到五个 target，最多形成 250 次以上 lane invocation。只有少数 lane 有显式 platform if。该行为与 `m3_groups.py` 已定义的差异矩阵不一致。

代码中已经存在更合理的目标映射。

- Linux x64、Windows x64 执行完整能力组
- Darwin x64、Darwin ARM64 执行 engine、files、process、terminal、sdk、endurance 的差异子集
- Linux ARM64 执行 engine、buffer-stream、sdk、endurance 的差异子集

开发文档也记录了约 40、16、8 的目标 lane 规模。应将这份映射从 targeted job 扩展到 native qualification，而不是继续维护一份硬编码的 53 步副本。

### 3.3 M0、M2、M3 的重复执行

#### SDK run

M0 `portable-build` 在 Ubuntu 执行一次 `scripts/sdk.py run`。M0 `native-startup` 又在每个 native target 执行一次相同 SDK catalog。M3 native 再执行公共 C、Node Oracle、历史 legacy 和应用 lane。当前 portable-build 的 step 名称写着“1000 lifecycle cycles”，但开发 profile 实际使用 3/3、5/6 或 10/12 等短样本。只有 Qualification profile 才执行固定的 1,000 lifecycle 和 100 mixed。这个名称应先修正，避免把短样本误报成长测。

建议保留以下职责。

- Ubuntu producer 只做一次 SDK build 和一次最小 smoke
- 每个平台保留一次 startup、ABI/loader 和最小 SDK consumer
- Linux x64 作为 canonical consumer 执行完整公共语义和 Oracle
- Windows x64 执行 OS 相关 SDK、CLI 和 release smoke
- Darwin、ARM64 执行差异 consumer，不重复所有纯 JS/C 语义 lane

#### M2 四类 probe

M0 producer 构建 `m2_waker`、`m2_stdio`、`m2_process`、`m2_tty`。Ubuntu 运行一次，native-startup 在五个平台各运行一次，64 KiB Guest 对缺失页配置再次运行。这里存在两个合法层次。

- 同一宿主 OS 的重复执行应合并为一个 manifest-driven M2 suite
- 64 KiB Guest 的执行必须保留，因为它验证不同页大小和 Guest transport
- Windows、Darwin、ARM64 的 OS 观察必须保留，但每个平台只运行一次对应 suite

#### Startup

M0 `startup.py run` 和 M3 `startup` 都验证启动、Loader 和 APE 身份。当前两条路径来自两套 producer，因此具有独立供应保险价值。公共 producer 合并以后，可以只保留一次真实平台启动，再由 M3 gate 读取同一 startup receipt。若继续要求两套独立构建，则应明确它是供应独立性合同，不能称作普通功能测试。

#### Oracle

`oracle` 被多个能力组引用。目标是按组选择 suite，而不是为每个组重复启动 Node Oracle。应按 target 生成一个 Oracle manifest，一次启动固定 Node，执行该 target 的全部选中 suite，再按能力组分发结果。

#### M3 legacy 和 C9

`legacy`、`m2-c9`、`m2-darwin-c9` 是历史连续性和旧 SDK 证据。它们不应进入普通 PR。保留在 Qualification、RC 和独立回读。Darwin 的 C9 只在 Darwin target，Linux/Windows/ARM64 的 C9 只在适用目标。

## 4. 对同事分析的吸收与修正

同事分析中“阶段错位”这个判断成立。当前 CI 把 qualification 级别的跨平台、历史连续性和发布前验证，部分放进了容易由普通 PR 触发的路径。把跨平台测试按宿主依赖度划分，把发布试用保留在候选阶段，也与本报告的结论一致。

对照当前完整工作流和脚本后，需要做以下修正。

1. `foundation.yml` 不是当前 Push/PR 的唯一主力门禁。`m0.yml` 是 Push、PR、RC tag 和手动 tier 的统一入口，`foundation.yml` 通过 reusable workflow 按 `workflow_scope` 条件调用。Cross/Full 中 `portable-build` 已运行 `make check`，ARM foundation job 只在作用域选择时追加 ARM host contracts。
2. `check-ci`、`preflight` 和完整 contract discovery 确实有重复，但不应简单理解为 ARM job 和 x64 job 每次无条件各跑一遍。应把静态合同统一成一个 x64 `contracts` job，ARM job 保留真实 bootstrap、compiler、loader 和 host-specific cases。
3. `test_m3_builtin_capabilities`、`test_m3_cjs_root_metadata`、`test_m3_readline_c`、`test_m3_relocated` 不应仅凭文件名合并成一个新模块。它们对应不同的输入、平台和 evidence reader。优先用同一 unittest invocation、共享测试输入缓存和 manifest 分组。只有实测 fixture 初始化占据明显时间，才考虑物理合并文件。
4. `test_release_alpha`、`test_sdk_temp`、QJB 和 release metadata contract 不需要在每个普通 runtime PR 的 ARM job 中重复运行，但也不应全部推迟到发布时才发现。它们应在相关 build、SDK、packaging、release 文件变更时进入 L1/L2，并在 RC 进入完整 L4/L5。
5. 平台触发不宜只依赖 GitHub `paths` filter。删除、重命名、未知差异、共享 native 资源和 planner 规则变化都需要保守升级。现有 `ci_tiers.py` 已经能计算这些风险，应由 planner 产生平台和 lane 选择，再由 workflow 执行。
6. `test_m3_relocated` 的实际作用域不能直接认定为 ARM64 专属。现有 M3 SDK lane 把 `relocated` 放入多个目标的 SDK 差异集合。是否需要某个平台，应以 lane 的实际 OS 分支和 artifact receipt 判定。
7. `unshare -n` 离线冒烟可以作为 L1 的候选增强，但必须先验证托管 runner 的权限、网络 namespace 能力和失败可诊断性。它不能替代当前 Windows candidate trial，也不能在未验证环境前成为 required gate。
8. 当前 `portable-build` 的 step 名称把开发 profile 描述成“1000 lifecycle cycles”，实际 Fast、Integration 和 Development Full 使用短样本，只有 Qualification 才执行固定 1,000 lifecycle 与 100 mixed。该名称需要修正，避免把开发反馈误报成资格证据。

因此，本方案采用同事分析提出的三类边界，但将执行实现收敛到现有 `ci_tiers.py`、`m3_groups.py`、`m3_ci.py` 和 evidence manifest，不另造一套仅靠路径过滤的调度系统。

## 4. 需要合并、保留和延后的内容

| 当前内容 | 处理建议 | 依据 |
|---|---|---|
| M0 portable-build 与 M3 supply 的输入获取 | 合并为一个 locked producer。M3 standalone dispatch 保留 fallback producer | 两边都 fetch Cosmopolitan、QuickJS、APE helper、Loader，并 build APE/SDK |
| M0 `make check` 与 M3 `test_workflow_m3.py` | 普通主流程只执行一次。M3 standalone 才单独执行 workflow contract | `test_workflow_m3.py` 已包含在全量 discovery |
| foundation 指定 contract 子集 | 仅在非 portable 或 ARM64 host 专项运行。Cross/Full 中从 producer 结果复用 | `make check` 已覆盖同一测试文件 |
| svc-job / svc-scm contract | 只在专项路径或对应文件变更运行 | 不属于普通 runtime 变更 |
| M3 native 53 个硬编码 lane | 改为 `m3_groups.target_lanes()` 产生动态 lane matrix | 现有平台映射已经存在 |
| 纯语义公共 C lane 在五平台重复执行 | Linux x64 canonical 完整执行，其他平台执行差异 lane | C consumer 字节相同，很多 lane 没有 OS branch |
| OS 相关 FS、Process、TTY、Loader lane | 保留对应平台执行 | 这些结果依赖真实 OS 行为 |
| M2 四 probe 在同一 target 重复启动 | 合并成一个 target suite 和一份 manifest | 结果可以保持逐 case 记录 |
| `sdk.py matrix` | 保留为读取和聚合，不再被计为额外执行 | 它主要验证已有 `run.json` 和结果完整性 |
| 10,000 mixed 和 1h soak | 从普通 Push、普通 PR、开发 Full 移出 | 运行成本高，历史样本显示扩展 endurance 约占 M3 runner 分钟的一半 |
| 64 KiB Guest | Full、Qualification、RC 或实际页大小缺口时运行 | 不能用 4 KiB 结果替代 |
| offline-rebuild | Full、Qualification、RC 运行 | 它验证供应拒绝和离线可重建 |
| `acquire-nightly` | 手动维护，不设 required | 它获取 Nightly，不验证产品 |
| QJB contract | QJB/packaging 变更、RC 和定时 sweep 运行 | 普通 Node capability 变更不需要每次跑全部 QJB 负向合同 |
| Network contract | 网络代码变更、Network integration、RC 运行 | 当前网络 contract 主要被 discovery 发现，真实 M4 闭环应有独立入口 |
| Release contract | Release metadata 变更和 RC 运行 | mock contract 不能替代真实冻结包 trial |
| macOS 发布测试 | 仅在发布物声明支持 macOS 时进入 Release gate | 当前候选流程只验证 Windows，产品支持范围需要显式声明 |

## 5. 精简后的分级方案

建议使用六级模型。等级表示交付目的和证据深度，测试文件本身不删除。

### L0 本地快速检查

适用 Agent、开发者和小范围改动。

- `python scripts/dev.py preflight --report out/preflight.json`
- 受影响的 `tests/contracts` 模块
- 受影响能力组的 `scripts/dev.py check-fast --profile engine|loop|work|process|tty`
- 必要时执行一个最小 C consumer 或 CLI smoke
- 生命周期和 mixed 使用 3/3 或更小开发样本

L0 不产生资格结论，也不要求跨平台。

### L1 Development Fast

触发普通 Push 和低风险 PR。

- Runner 只用 Ubuntu x64
- 只有产品、构建、CI 或输入锁变更才构建
- 锁定输入，构建一次 APE、Loader、SDK
- 运行 planner 选中的能力组，不再默认 `profile all`
- 运行 Linux canonical smoke、3 次 lifecycle、3 次 mixed
- 运行纯 contract 子集和输入锁检查
- 不运行五平台、64 KiB Guest、offline-rebuild、legacy、10,000 mixed、1h soak、release trial

L1 required check 的含义是“本次快速反馈通过”，不代表完整资格。

### L2 Targeted Cross

触发平台适配、资源所有权、Windows 文件、TTY、Process、工具链或未知影响的 PR。

- Ubuntu x64 生产一次
- Linux x64 和 Windows x64 消费同一 APE/SDK/Loader 字节
- 只运行被 planner 选中的能力组
- Windows FS、Process、Console、Job Object、SCM 和 path-specific cases 使用真实 Windows
- Linux 运行对应 canonical suite
- 生命周期 5 次，mixed 6 次或 planner 规定的短样本
- 公共 C/Node 语义不在两端重复完整运行，平台差异 fixture 仍分别保留

### L3 Integration

触发功能 PR 合入前、跨模块变化和显式 Integration。

- Ubuntu x64 生产一次
- Linux x64、Windows x64 使用同一 sealed supply
- 运行完整受影响能力组
- 运行完整公共 C/Node semantic suite 一次，平台差异 suite 在对应目标执行
- 运行 1,000 lifecycle 和 100 mixed，适用于资源所有权或 runtime core 变更
- 运行必要的 package、QJB、network 或 service 专项
- 不默认运行 1h soak 和 10,000 mixed

### L4 Candidate Qualification

触发 RC tag、手动 `qualification`、依赖锁升级、ABI、公共 header、构建配方、验证器或未知高风险变更。

- `make check` 只执行一次，保留完整 contract evidence
- Ubuntu producer 只执行一次，输出不可变 supply manifest
- 五个 native target 消费同一供件
- Linux x64 和 Windows x64 执行完整公共能力组
- Darwin x64、Darwin ARM64 使用差异矩阵
- Linux ARM64 执行 ARM64 差异矩阵
- 实际页大小决定 4 KiB/64 KiB Guest 缺口。声明 64 KiB 支持时强制执行
- 执行 offline-rebuild 和 supplier refusal
- 执行严格原件回读、artifact identity、recipe identity 和失败传播验证
- 运行 1,000 lifecycle、100 mixed
- `legacy`、C9、M3 strict replay 仅在此等级出现

### L5 Release Candidate 和发布

Release 分为候选验证和发布两个受保护阶段。

候选验证包括以下步骤。

1. RC gate 选择已通过 L4 的精确 source commit、run ID 和 producer artifact。
2. Ubuntu 只做 deterministic assembly，不重新编译产品。
3. 运行 `release_version.py`、版本一致性、ABI、SOURCES、SBOM、LICENSE/NOTICE 和 release notes 检查。
4. 生成最终 candidate kit、`manifest.json`、`SHA256SUMS`、SBOM 和原始 evidence index。
5. Linux x64 和 Windows x64 下载同一 candidate kit，执行离线 release smoke。
6. Windows 继续执行现有 `release_trial.py` 和 `release_trial.ps1` 的禁网流程。trial 应验证最终 candidate kit，而不是只验证上游三文件 Actions ZIP。
7. Candidate artifact 使用至少 30 天的 retention，或者复制到长期不可变存储。当前七天 retention 不足以支撑人工审查。

发布阶段包括以下步骤。

1. 受保护的 manual approval 或 `workflow_run` 只接受已通过 candidate gate 的 manifest。
2. 重新核对 tag、source commit、L4 run、artifact digest、candidate manifest 和两端 smoke receipt。
3. 使用 `gh release create --verify-tag` 发布已有 candidate kit，不重新构建。
4. 上传 release ZIP、`SHA256SUMS`、SBOM、SOURCES、NOTICE、Release Notes 和 evidence summary。
5. 发布后下载 GitHub Release 资产，再执行一次 checksum、版本、CLI `--version` 和离线最小 smoke。

当前 `m0.yml` 只响应 `v*rc*` 和 `v*RC*`，稳定 tag 不触发 Full。稳定发布应复用已通过 RC 的 candidate manifest，不能直接依赖稳定 tag 重新开始一套未绑定的构建。

## 6. 建议的 CI 流程

```mermaid
flowchart TD
    A["事件与变更分类"] --> B["Static contracts 一次"]
    B --> C["Ubuntu locked producer 一次"]
    C --> D["Linux canonical consumer"]
    C --> E["Windows consumer"]
    C --> F["Darwin 与 ARM64 differential consumers"]
    C --> G["按实际页大小的 Guest"]
    D --> H["Evidence gate"]
    E --> H
    F --> H
    G --> H
    H --> I["Candidate assembly"]
    I --> J["Linux release smoke"]
    I --> K["Windows offline trial"]
    J --> L["Protected publish gate"]
    K --> L
    L --> M["Publish without rebuild"]
    M --> N["Post-publish download verification"]
```

### 6.1 推荐 job 划分

| Job | 默认触发 | 核心动作 | 是否生产字节 |
|---|---|---|---|
| `plan` | Push、PR、RC、manual | 计算 scope、tier、groups、targets、required contracts | 否 |
| `contracts` | L1 以上 | 运行静态合同和输入锁。只执行一次 | 否 |
| `producer` | L1 以上 | 获取锁、QuickJS、Cosmopolitan、helpers、Loader，构建 APE/SDK/M2，并生成 manifest | 是 |
| `linux-canonical` | L1 以上 | Linux startup、SDK canonical、公共语义、必要 Oracle | 否 |
| `windows-differential` | L2 以上 | Windows startup、PE、FS、Process、Console、CLI 和必要应用 | 否 |
| `darwin-differential` | L4 或 macOS 变更 | Darwin loader、process group、TTY、FS、native exit | 否 |
| `arm64-differential` | L4 或 ARM64 变更 | ARM64 startup、ABI、buffer、loader 和页面差异 | 否 |
| `guest-64k` | L4 或实际缺口 | QEMU 4 KiB/64 KiB 真实 Guest | 否 |
| `offline` | L4/L5 | 断网重建和供应拒绝 | 只生成验证证据 |
| `evidence-gate` | L1 以上 | 绑定提交、tree、recipe、artifact、runner、case 和 receipt | 否 |
| `candidate-assemble` | RC | 组装最终 kit、checksum、SBOM、SOURCES | 是最终发行包 |
| `release-smoke` | RC | Linux 和 Windows 消费同一 candidate kit | 否 |
| `publish` | 受保护手动或 workflow_run | 发布已有 candidate kit | 否 |
| `post-publish-verify` | 发布后 | 下载并验证发布资产 | 否 |

### 6.2 供件 manifest

M0 producer 和 M3 consumer 应以一个 manifest 绑定公共生产结果。至少包含以下字段。

```json
{
  "schema_version": 1,
  "source_commit": "<40-hex>",
  "source_tree": "<tree-sha>",
  "workflow_run_id": 0,
  "workflow_run_attempt": 1,
  "toolchain_lock_sha256": "<sha256>",
  "recipe_sha256": "<sha256>",
  "producer": [
    {"name": "qaplet-host.com", "sha256": "<sha256>", "size_bytes": 0},
    {"name": "qaplet-sdk.zip", "sha256": "<sha256>", "size_bytes": 0},
    {"name": "ape-aarch64.elf", "sha256": "<sha256>", "size_bytes": 0}
  ],
  "selected_groups": ["engine", "modules"],
  "selected_targets": ["linux-x64", "win-x64"],
  "validation_profile": "integration"
}
```

M3 supply 在被 M0 调用时直接下载并验证这个 manifest。只有 `workflow_dispatch` 的 standalone M3 才允许自己的 producer fallback。错误提交、错误 attempt、旧 recipe、缺失 artifact、摘要不一致和错误平台必须阻断。

## 7. 现有测试到新层级的映射

| 测试入口 | L0/L1 | L2/L3 | L4 | L5 |
|---|---|---|---|---|
| `test_ci_tiers.py`、`test_ci_v3.py` | 受影响时 | 每次 planner 变化 | 必须 | 必须 |
| `test_workflow_m3.py`、`test_workflow_tools.py` | 受影响时 | 一次 contracts | 必须 | 必须 |
| `make check` 全量 | 不默认 | 一次，可按变更缩减 | 一次完整 | 一次完整结果复用 |
| `scripts/dev.py check-fast` | 受影响组 | 受影响组 | 可作为前置，不代替完整 | 不作为独立发布证据 |
| `sdk.py run` | Linux smoke | Linux/Windows 按需 | Linux canonical + 每个 native 最小 consumer | 读取 L4 evidence |
| `m2_waker/stdio/process/tty` | Linux smoke | Linux/Windows OS 适用项 | 五端差异矩阵 + Guest | 只读取 candidate smoke |
| M3 public C lanes | 受影响 lane | 完整受影响组 | 完整 x64 + differential target lanes | 读取 L4 receipt |
| Node Oracle | 受影响 suite | x64 双端适用 suite | 完整目标矩阵中的适用 suite | release smoke 子集 |
| `test_qjb*` | QJB 变更时 | packaging 变更时 | RC 必须 | RC 必须 |
| `test_network_*`、M4 lanes | network 变更时 | Network integration | RC 必须 | 发布物声明网络能力时必须 |
| `test_release_*` | release metadata 变更时 | Candidate 组装时 | RC 必须 | 发布前必须 |
| `release_trial.py` | 不运行真实 trial | 可手动诊断 | RC 必须 | 发布前和发布后 smoke |
| `svc-job`、`svc-scm` | 对应路径 | 对应路径 | 若发布包含服务能力 | 若发布包含服务能力 |

## 8. 具体实施顺序

### P0，先修正执行选择

1. 将 `m3-acceptance.yml` 的 `native` lane 选择改为读取 `m3_groups.target_lanes()`。
2. 为每个 lane 声明 `required_targets` 或由能力组推导目标。
3. 让普通 Push 的 `fast` 使用 planner 选中的 profile，不默认 `all`。
4. 把 `extended-endurance` 从普通事件移到 manual `native-and-soak` 和 RC。
5. 对缺失、skip、cancel、wrong artifact、wrong commit 和 wrong attempt 增加负向 gate 测试。

### P1，合并公共 producer

1. 比较 M0 portable-build 和 M3 supply 的输入锁、recipe、编译参数、SDK ZIP、Loader 和 APE 字节。
2. 将已证明相同的公共输出抽取成 `portable-supply` artifact。
3. M3 supply 下载并验证 M0 的公共供件，再构建自己独有的 C consumer 和 evidence。
4. standalone M3 保留独立 producer fallback，避免手动入口失效。
5. 记录 producer 数量从两次变为一次，以及每次真实耗时和 runner 分钟。

### P2，合并重复执行

1. 将 M2 四类 probe 变成单一 manifest suite，每个 target 运行一次。
2. 将 Oracle suites 合并为按 target 的单次 invocation。
3. Ubuntu `sdk.py run` 保留 canonical full run，其他 native target 改为最小 SDK consumer 加 OS-specific suite。
4. M0 startup 和 M3 startup 使用同一 producer receipt。若保留两套 producer，必须在文档中定义其独立性价值。
5. 开发 Full 移除 legacy/C9，Qualification 和 RC 保留。

### P3，建立候选和发布闭环

1. 增加 `release-candidate.yml`，输入 `source_commit`、`qualification_run_id` 和版本。
2. 精确选取 L4 required gate 与 producer artifact，核对 run、attempt、head SHA、repo ID、provider digest、size 和 expiry。
3. 增加 deterministic package assembly、`SHA256SUMS`、SBOM、SOURCES、NOTICE 和 manifest。
4. 将 Windows trial 改为消费最终 candidate kit，同时新增 Linux x64 release smoke。
5. 增加 `release-publish.yml`，使用 protected environment。发布 job 只上传已验证的 candidate，不重新构建。
6. 发布后下载回验，并保存 post-publish receipt。

## 9. 验收指标

改造不能只通过 job 数量判断收益。至少记录以下指标。

- Ubuntu public producer 次数，目标从 M0 与 M3 两次降为一次
- 同一 target 的重复 lane invocation 数量
- Linux x64、Windows x64、Darwin、ARM64 各自的有效差异 lane 数量
- 每个 level 的墙钟时间和 runner 分钟
- 每个测试 case 的执行身份、平台、artifact 和 receipt
- 失败时是否保留原始日志、输入摘要和首次失败
- 从 RC tag 到 candidate kit 的耗时
- candidate artifact 的 retention 和不可变镜像状态
- 发布后下载包与 candidate manifest 的 SHA-256 是否一致

目标是使普通 Push 保持分钟级反馈，普通 Integration 保持双端真实消费，Qualification 保持完整平台和证据合同，RC 和发布保持同一冻结字节的端到端验证。

## 10. 当前分析的边界和需要确认的产品决策

1. 当前分析按仓库现有候选支持范围，将 Linux x64 和 Windows x64 视为主要发行平台。若 Qaplet 继续正式声明 macOS 或 Linux ARM64 发行支持，应将对应 release smoke 纳入 L5。
2. M0 与 M3 供应是否必须保持两套独立重建，取决于是否把“独立供应复现”作为正式合同。若该合同必须保留，不能把两次生产简单删掉，只能把第二次移动到 Qualification 或 RC。
3. 现有 `release_trial.py` 的测试主要是 mock API 和合成 ZIP 合同。它不能单独证明真实最终 release kit 已在 Windows 禁网环境中运行，因此需要 candidate kit consumer 和发布后回验。
4. 当前工作区没有自动 GitHub Release workflow。任何“已自动发布”的说法都不成立，新增的 publish job 需要单独实施并设置保护条件。


## 11. 当前决策：立即进入验证资产削减阶段

当前 Qaplet 已不适合继续增加新的阶段脚本、专项 workflow、历史 alias 和重复 contract。CI 与测试资产已经成为影响开发速度、维护正确性和发布判断的产品债务。后续工作应以削减活动中的验证面为主线。

### 11.1 立即冻结的内容

从现在开始，以下内容不再直接合入主线。

- 新增 `m4`、`m5`、`m6` 等阶段专属 workflow
- 新增 `mN_*` 的独立执行器和 report kind
- 新增 `run_xxx`、`xxx_mode`、`validation_profile` 之类的阶段布尔字段
- 新增只服务单次验收的 artifact 前缀和固定输出目录
- 新增与现有 lifecycle、mixed、Oracle、C consumer 重叠的测试套件
- 只为历史阶段保留的重复平台矩阵

新能力必须先登记到 semantic catalog，再决定是否需要新的 executor。没有 catalog 合同的测试不能进入 required gate。

### 11.2 第一批必须削减的活动面

第一批目标是减少每次开发都会付出的成本。

1. 普通 Push 只执行 planner contract、输入锁、一次 Ubuntu producer、Linux canonical smoke 和受影响 contract。
2. M0 与 M3 集成路径只生产一次公共供件。独立 M3 手动入口保留 fallback。
3. M3 native 改为由 target applicability 生成矩阵。Darwin 和 ARM64 不再执行所有通用公共 C lane。
4. `legacy`、C9、10,000 mixed、1h soak、benchmark 从普通 PR 和普通 Full 中移出。
5. `make check` 不再承担所有执行责任。纯合同、真实宿主、Guest、package、network 和 release contract 按测试族进入对应层级。
6. M0 `startup-matrix`、`sdk.py matrix`、`full-core`、M3 `m3-gate` 统一归为 evidence aggregation，不再产生重复产品执行。

### 11.3 建议收敛后的工作流数量

在语义计划器落地后，工作流可以收敛为四类。

| 工作流 | 职责 |
|---|---|
| `ci.yml` | Push、PR、手动 Integration、Qualification。包含 plan、contracts、producer、platform consumers、evidence gate |
| `release.yml` | RC candidate assembly、Linux/Windows candidate smoke、protected publish、post-publish verify |
| `service.yml` | Job Object、SCM 等服务专项，按路径或手动触发 |
| `maintenance.yml` | Nightly toolchain acquisition、benchmark、long soak 和 archive maintenance |

这不是马上合并 YAML 文件的理由。先通过 semantic plan 让职责收敛，再删除 `m0.yml`、`m3-acceptance.yml` 和重复 reusable workflow，避免把旧条件原样搬进一个更大的文件。

### 11.4 五个实施变更

#### Change 1，限制主线执行面

- 移出普通事件的 extended endurance
- 采用 `m3_groups.py` 的目标适用性
- 删除 native job 中无法证明平台需要的重复公共 lane
- 将错误的“1000 lifecycle”步骤名称改成真实 profile
- 保留 required gate 对缺失、blocked、not_run 和错误 artifact 的拒绝

#### Change 2，建立语义计划器

- 新增 `verification_model.py`、`verification_catalog.py`、`verification_plan.py`
- 为当前 Push、PR、RC 和手动事件建立 golden plan
- 由新 plan 派生旧字段，旧字段不再参与新分支判断
- 将 `ci_tiers.py` 降为兼容入口

#### Change 3，合并公共 producer

- 比较 M0 与 M3 的 toolchain、recipe、SDK、Loader、APE 和 lineage
- 证明字节和身份一致后共享 `portable_supply`
- M3 只构建自身的 consumer 和 evidence
- 如果独立重建是正式复现合同，将其移动到 Qualification 或 RC

#### Change 4，隔离兼容资产

- 将 `sdk_legacy.py`、C9、M1 evidence、旧 Guest 工具移入 compatibility/archive
- 为它们定义明确 cadence、版本范围和删除条件
- 新主线 contract 不再 import 历史 executor
- 保留一轮完整 release 对照，确认新合同覆盖范围

#### Change 5，删除旧执行层

- 删除旧 report kind、旧 artifact 前缀和旧输出路径
- 删除 workflow 中的阶段布尔字段
- 删除无引用历史 Guest 脚本
- 删除已经被新 contract 完整覆盖的 C9 和 legacy runner
- 保留只读 archive reader，不保留旧执行入口

### 11.5 简化完成的硬指标

只有达到以下指标，才算完成第一轮简化。

- 主线公共 producer 从两次降为一次
- 普通 Push 不启动五平台矩阵
- M3 native 不再固定执行约 53 个 lane 到所有目标
- 主线 workflow 不再直接读取 `m3_mode`、`run_full`、`run_cross`
- 新 artifact 路径不再含 `m0`、`m1`、`m2`、`m3-ci` 阶段名
- required contract 的 `not_run`、`blocked`、`fail` 仍然阻断对应 gate
- 历史 evidence 可以离线读取
- 新增一个能力或平台时只修改 catalog、executor 和必要 fixture，不复制整套 workflow
- 普通开发反馈回到分钟级，Qualification 和 Release 保留完整证据深度

这轮工作优先减少正在运行的验证资产，随后才删除仓库中的历史文件。先收回活动面，再清理文件面，最后删除兼容边界，可以同时降低开发成本和误删验证能力的风险。
