# Qaplet 文档入口

## 使用 Qaplet

- [v0.1.0-alpha.1 Runtime Preview](https://github.com/moorefu/qaplet/releases/tag/v0.1.0-alpha.1) 已于 2026 年 12 月 17 日发布。[中文指南](../README.zh-CN.md)和[英文指南](../README.md)提供下载、校验、安装、CLI 和 C 嵌入示例。
- [能力矩阵](../compat/matrix.json)列出 Node 模式的可用模块、部分支持的操作和已知差异。用 `capabilities --json` 查看本机版本。[更新日志](../CHANGELOG.md)按版本记录变化。

## 当前路线

- [v0.2.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.1) 已完成 Commander 外部 QJB 与独立 APE 交付。[v0.2.0-alpha.2](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.2) 已发布资源读取、原生 CLI 与跨平台应用生成能力。当前准备 [v0.2.0-alpha.3 离线安装器候选](releases/v0.2.0-alpha.3/RELEASE-NOTES.md)。同步收尾 `v0.1.0` 稳定版。
- [CI 执行分级 v2](plans/qaplet-ci-execution-profile-v2.md) 的 [P0 托管结果](reviews/qaplet-ci-p0-hosted.md)和[本地实测、历史失败](reviews/qaplet-ci-execution-profile-v2-validation.md)分别记录开发、集成和完整候选。入口见 [CI 与证据工具](development/ci.md)。
- [发行路线图](plans/qaplet-release-roadmap.md)列出已发布版本、后续范围和验收条件。[S0 基线与集成记录](plans/qaplet-release-roadmap.md#s0)保留早期基线，C 与 P0 已合入 main。[联合实施提示词](plans/qaplet-ci-and-release-pstack-agent-prompt.md)记录原分工。
- [M3.1 / M3.2 依赖升级](plans/qaplet-m3-dependency-upgrade-plan.md) 的 [B 验收](reviews/qaplet-m31-full-validation.md) 和 [C 验收](reviews/qaplet-m32-full-validation.md) 已完成。C 使用 Cosmopolitan 5.1.0 重发资产 `880037446` 和 QuickJS `1cbb32a0`，Embed SDK ABI 1。
- [QuickJS 上游与 15 项补丁核对](reviews/qaplet-quickjs-upgrade-1cbb32a0.md) 保留静态调查、最终移植和行为验证。以下 M0–M3 分票进度按各自记录日期阅读。

- [v1.5 执行计划](plans/qaplet-v1-implementation-plan-v1.5.md)：通用 Runtime、SDK、工具链、包格式与发行；包含 2026-11-01 用户确认的实施修订。
- [v1.5 执行优化](plans/qaplet-v1.5-execution-optimization.md) 记录本地 Linux/Windows 开发顺序和原有风险分层。现阶段排期假设见发行路线图 §10。
- [历史工程与效率审计](reviews/qaplet-development-efficiency-review.md) 保留调查时的分支、能力、平台状态和计时。
- [真实 npm 兼容路线](plans/qaplet-npm-compatibility-roadmap.md)：固定发布包调查、Clack 优先、pi-tui 后续和未实现 API 矩阵。
- [v1.5 对齐规格与证据映射](../.scratch/qaplet-v15-alignment/spec.md)：既有成果、新增缺口及 M1 入口。
- [对齐任务与依赖](../.scratch/qaplet-v15-alignment/README.md) 保留统一 v3 锁、目标 QuickJS 和 M0-A 增量进入 M1 的历史。
- [基线与验收连续性 ADR](adr/0004-v15-platform-baseline.md)：QEMU 补缺、镜像发布门禁和 M1/M2 SDK 边界。
- [正式 M1 实施规格](../.scratch/qaplet-m1/spec.md)：resolved，Q1–Q32 的接口、所有权、默认预算与拒绝合同已实现，最终独立审查与集成验收完成。
- [正式 M1 任务与依赖](../.scratch/qaplet-m1/README.md) 的 01–16 与父规格已解决，Full 成绩按当时输入留存。
- [正式 M1 最终集成与审查](../.scratch/qaplet-m1/final-review-validation.md)：两轴最终零发现、完整原件保存审计和清理后主工作区 98/98 严格回归。
- [正式 M1 已确认设计](../.scratch/qaplet-m1/design.md)：2026-11-02 完成 Q1–Q32；确定生命周期、模块缓存、默认预算、SDK 数据/错误/关闭与事件队列合同，C 原型和逐票实现由后续规格承接。
- [正式 M2 实施规格](../.scratch/qaplet-m2/spec.md)：实施中；Q1–Q53 的接口、安全和正式验收合同保持不变。
- [正式 M2 任务与依赖](../.scratch/qaplet-m2/README.md) 保留当时的领取记录。[24–26 的本地成果与正式欠项](../.scratch/qaplet-m3/validation-44-continuity.md) 尚未满足 [#27 严格判定](../.scratch/qaplet-m2/issues/27-strict-m2-evidence-gate.md) 的全部前置。#27 为 `ready-for-agent` / `not_started`，由 R1-03 跟进。
- [正式 M3 实施规格](../.scratch/qaplet-m3/spec.md) 和[覆盖表](../.scratch/qaplet-m3/coverage.md) 保留公开合同与预算。M3 经 [PR #5](https://github.com/moorefu/qaplet/pull/5) 合入 `998e8a41`。
- [M3 任务与依赖](../.scratch/qaplet-m3/README.md) 和[实施记录](../.scratch/qaplet-m3/implementation.md) 按记录日期查阅。后续依赖验收的范围见 [C 严格判定](reviews/qaplet-m32-full-validation.md#严格判定与回滚)。
- [正式 M3 已确认设计](../.scratch/qaplet-m3/design.md)：2026-11-07 完成 Q1–Q53 及整体共同理解确认，作为已发布规格的设计依据。

当前构建使用[统一 v3 锁](development/input-lock.md)的 `pinned` 输入。[SDK 开发入口](development/sdk.md)和[严格证据入口](development/evidence.md#正式-m1-严格入口)记录用法。M2 历史认证、两份 SDK ZIP 的字节差异、06 长期不可变镜像和 M8 发布长测仍待处理，`release_ready=false`。

## 开发与术语

- [开发入口](development.md)：Ubuntu 构建、其他宿主消费制品、仓库根 `.cache/`、证据及 CI 查询。
- [术语](../GLOSSARY.md)、[ADR](adr/)、[本地任务约定](agents/issue-tracker.md)、[独立审查材料](agents/review.md)。

## 历史与参考

- [v1.4 总体计划](plans/qaplet-v1-implementation-plan.md)和[已完成 M0](../.scratch/qaplet-m0/README.md)保留原基线、任务与验收结论。旧成果不自动证明新输入或新增合同。
- M1 Full `41542426189` 绑定产品 `43193d6e9163aaccece5e3c30d96bcbabd3cd260` 和当次评估器。[对齐 04](../.scratch/qaplet-v15-alignment/cross-host-revalidation.md) 和 [05](../.scratch/qaplet-v15-alignment/tiered-ci-validation.md) 只证明各自配方与范围。[选型样例](plans/qaplet-toolchain-lock-selected.json)不作为构建输入。
- 服务相关探针、脚本、测试和独立 workflow 继续留在仓库，作为未来应用及系统行为参考；具体业务应用不进入当前 v1.5 交付主线。
- [工程流程复盘](../.scratch/qaplet-retro/validation.md)保留已建立的检查和已知执行限制。
