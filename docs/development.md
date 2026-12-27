# 开发与验证入口

M3 已通过 [PR #5](https://github.com/moorefu/qaplet/pull/5) 合入 `998e8a41`，保留为 A。2026-12-15 的 M3.1 开发基线 B 使用 Cosmopolitan 5.1.0 资产 880037446 与 QuickJS 28335104。[统一 v3 锁](development/input-lock.md) 在 `ebf883f3` 晋级。详见[验收与回滚](reviews/qaplet-m31-full-validation.md)。

M3.2 已完成[开发基线 C 的验收](reviews/qaplet-m32-full-validation.md)。开发基线 C 使用 QuickJS `1cbb32a0`。本检出[晋级 QuickJS](reviews/quickjs-c2-promotion.md) 至 `05ea3cca`，Cosmopolitan 输入沿用 B。普通构建和 `make check` 不传候选授权。[候选校验](development/input-lock.md#c1-候选校验) 只用于历史检出。

历史入口保留在[文档索引](INDEX.md)、[M1 最终集成](../.scratch/qaplet-m1/final-review-validation.md)、[M1 严格回读](development/evidence.md#正式-m1-严格入口)和 [M2 父规格](../.scratch/qaplet-m2/spec.md)。旧成绩仅限各自配方。M2 欠项、原件不可变镜像与 M8 发布长测独立跟踪，`release_ready=false`。

构建制品和SDK发行物统一在Ubuntu执行；其他平台消费同一字节制品和SDK。可复用输入和构建缓存使用主工作区物理 `.cache/`，报告与最终制品使用 `out/`；`toolchains/evidence/` 保持Git忽略。

## 当前构建与缓存约定

`python3 scripts/dev.py context --report out/context.json` 记录实际checkout、Git主工作区、缓存和宿主身份。linked worktree 的 `check`、`build-ape`、`offline` 入口自动传入主工作区缓存参数；构建入口要求Ubuntu。`--plan` 只生成命令计划，不能作为执行成绩。一次性POSIX权限fixture使用适合该行为的临时文件系统，默认临时目录与可复用缓存分开。

## 新功能从这里开始

1. 在 Ubuntu 的仓库根目录执行 `python3 scripts/dev.py context --report out/context.json`，确认检出和缓存位置。用 `python3 scripts/dev.py build-ape` 构建 Hello/eval。需要 SDK 时按下表从固定提交构建。其他平台验证同一批制品。
2. 先跑受影响的测试。例如引擎运行 `make test-engine`，子进程运行 `make test-process`，终端运行 `make test-tty`。改选择规则用 `make check-planner`，改打包或发行脚本用 `make check-package` 或 `make check-release`。工程测试可用 `python3 -m unittest discover -s tests/contracts -p 'test_verification_semantics.py'` 精确选择。提交前运行 `python3 scripts/dev.py check`。
3. 按下表把行为放入已有测试族，增加夹具、预期输出或副作用和至少一个能区分错误实现的断言。已有合同沿用其执行器与回读。只有出现新的独立验证职责时，才在 [合同目录](../scripts/catalog/contracts.json) 定义输入、目标和执行器，按需更新 [选择策略](../scripts/catalog/policies.json)，并检查选中和未选中两种计划。普通功能无需改 workflow。

| 新增行为 | 测试放在哪里 |
| --- | --- |
| 纯 JS 语义 | Linux x64 的 canonical 用例。复用已有语义测试族，避免把整套测试扩到所有平台 |
| 系统调用、路径、信号或终端 | 共享夹具，在有差异的 OS 增加对应断言。进程启动、退出和清理仍须独立验证 |
| 指令集、ABI 或页大小 | 选择受影响的原生架构。页大小另用 Guest，保留原生 ARM64，见 [ADR 0020](adr/0020-arm64-page-variant.md) |
| 真实应用或 npm 集成 | Application，独立记录应用结果 |
| 发行装配和冻结制品 | Release，验证来源、完整性和拒绝错误输入的行为 |

日常入口是 `ci.yml`。不要给新功能增加 M0、M3、历史回放或一次性迁移入口。旧入口只处理已有的手工、专项或发行职责。

## 选择入口

| 任务 | 入口与含义 |
| --- | --- |
| 日常检查 | `python3 scripts/dev.py check`，先预检，再复用现有 `make check` |
| DrvFS 权限相关检查 | `python3 scripts/dev.py check --native-fs --temp-root /tmp --output-dir out/check-NAME`；一次性原生文件系统快照，仅开发检查 |
| 固定输入 SDK 构建 | `python3 scripts/dev.py build-sdk --source-ref FULL_SHA --output-dir out/sdk-NAME`；Ubuntu 独立提交快照与主仓库缓存 |
| 相关功能快速检查 | `make check-fast` 或 `python3 scripts/dev.py check-fast --profile engine`；支持 loop/work/process/tty/ci，TTY profile 可复用供应SDK执行公开边界检查；[当前分层](plans/qaplet-v1.5-execution-optimization.md) |
| 快速仓库预检 | `python3 scripts/dev.py preflight --report out/preflight.json` |
| 完整证据回归 | `python3 scripts/check_evidence.py --config FILE --report out/evidence.json`，所需输入和测试均必须执行 |
| 构建Hello/eval | `python3 scripts/dev.py build-ape`，复用已锁定构建脚本 |
| 断网重构 | `sudo python3 scripts/dev.py offline`，先实际权限/namespace预检再运行双构建 |
| 审查材料 | [按轴生成、验证和派发](agents/review.md) |
| CI证据 | `python3 scripts/ci_evidence.py --help`，显式fetch、离线verify、typed summary |
| 证据保存与迁移 | `scripts/evidence_store.py`、`scripts/evidence_selection.py`；[容量、归档与路径派生](development/evidence.md#证据保存与路径派生) |

### 语义验证入口

新的 CI 计划使用 `scripts/verification_plan.py`，合同、目标和负载来自
`scripts/catalog/`。普通开发反馈只选择 Linux x64，跨平台和资格目标由目录适用性生成。
公共供件由 `scripts/verification_producer.py` 生成 `portable_supply` manifest，结果由
`scripts/verification_evidence.py` 聚合。`scripts/ci_tiers.py` 继续提供旧 CLI 字段的兼容适配，
新代码不应读取 `run_full`、`run_cross` 或阶段布尔字段。

`make check` 仍为原入口：CI合同、普通回归和真实系统C bootstrap；完整Core判定由显式consumer证据入口签发。CLI `--help` 是参数的权威列表。

## 按任务查阅

| 当前工作 | 先读 |
| --- | --- |
| 环境诊断、compiler/cache选择、WSL/DrvFS权限 | [Ubuntu与缓存](development/environment.md) |
| CI调整、查询或制品收集 | [CI与证据工具](development/ci.md) |
| 报告路径、身份、严格回归或长验证 | [证据合同](development/evidence.md) |
| 输入锁、APE、启动/I/O、ARM64 guest | [输入与产品探针](development/probes.md) |
| v3 字段、迁移、状态、入口覆盖与兼容路径 | [统一构建输入锁](development/input-lock.md) |
| 实施历史与已测限制 | [M0验收索引](../.scratch/qaplet-m0/README.md) |

## ENV-01 环境验收与目录

详细命令、执行上下文和历史测量见[环境验收](development/environment.md#env-01-环境验收与目录)。

## BOOT-09 · 完整 Core evidence consumer

完整manifest、路径映射、只读消费与scope边界见[Core evidence合同](development/evidence.md#boot-09--完整-core-evidence-consumer)。

## 内嵌标准库开发

Minimal Native Core · JavaScript First · Composable Primitives · Single File by Default

遵守 [根规范](../AGENTS.md) 与 [ADR 0014](adr/0014-embedded-builtins.md)。先用现有 JS 和私有原语描述最小行为。单独提交生成、加载和行为变更。优先验证真实 QuickJS、单文件脱离源码运行及独立 SDK 消费。默认配置和可选配置分别查询能力，保持 ABI 1。
