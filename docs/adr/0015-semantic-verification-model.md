# 语义化验证模型与兼容迁移

2026-12-22。CI 计划、合同和证据使用语义字段表达交付目的、验证深度、执行方式、变更范围、目标、负载和结果状态。当前实现位于 `scripts/verification_model.py`、`scripts/verification_catalog.py`、`scripts/verification_plan.py` 和 `scripts/verification_evidence.py`。

## 决策

- 合同、目标和负载只在 `scripts/catalog/` 注册一次。
- 普通开发反馈默认只选择 Linux x64，跨平台验证由目标适用性生成 Linux/Windows 目标，资格验证才展开完整 native 目标集合。
- 新计划和 receipt 使用 schema version 2。旧阶段字段、report kind 和 artifact 名称只在 `scripts/compatibility/` 及历史读取路径出现。
- `ci_tiers.py` 暂时保留为兼容适配器，并把旧输出附带的语义计划交给新入口。新 workflow 直接调用 `verification_plan.py`。
- required contract 的 `fail`、`blocked` 和 `not_run` 使 evidence gate 失败。smoke 和 targeted 预览可以记录 `not_selected`，qualification 不接受该状态。

## 迁移边界

本决策建立计划、目录、供件 manifest 和 evidence gate 的接口，不删除历史 workflow 或 executor。删除阶段资产需要连续版本的完整新证据、离线读取证明和 release 对照，按仓库中的语义化重构计划执行。
