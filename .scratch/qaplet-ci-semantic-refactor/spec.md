# Qaplet CI 语义化重构第一批

Status: in-progress

执行依据是 `docs/plans/qaplet-ci-semantic-refactor-and-verification-plan-v2.md`。

本批建立语义模型、目录、单一 portable supply 接口、证据 gate、目标适用性矩阵和测试族入口。旧 `ci_tiers.py`、M0/M3 workflow 与历史 report reader 暂时保留为兼容边界。下一批需要把现有 M0/M3 consumer executor 接入 `verification_runner.py`，完成供件字节等价证明，再删除旧执行层。

## 已完成

- 保存附件计划原文。
- 新增 `ContractSpec`、`TargetSpec`、`WorkloadSpec`、`VerificationPlan` 和 `EvidenceReceipt`。
- 新增 contracts、targets、workloads、policies catalog。
- 普通 Push 语义计划只选择 Linux x64，Qualification 由 catalog 选择五个 native target。
- 新增 stage-free producer manifest 和 fail-closed evidence gate。
- 新增 `ci.yml` 语义调度与 planner contract 测试。
- 增加 planner、runtime、host、Guest、package、network、release 测试族入口。

## 未完成

- M0 与 M3 现有真实 producer 的字节和 lineage 对照。
- 现有 M3 executor 到通用 runner 的实际接入。
- Candidate assembly、Windows release trial 和 protected publish 的真实闭环。
- 连续两个版本的新 schema evidence 后删除历史执行层。
