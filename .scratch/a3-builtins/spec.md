# Alpha.3 嵌入标准库与 CI

保留 32e0a7c1 的公开行为、默认 SDK 和现有依赖锁。只迁一个存量工厂。原生服务须最小、可计量、可在失败时回收。普通双端验证与高风险资格分开，不按 PR 编号放宽。M4 只读对照。停止于 B3。

- [B0-baseline](issues/01-B0-baseline.md)
- [B1-embed](issues/02-B1-embed.md)
- [B2-registry](issues/03-B2-registry.md)
- [B3-crypto](issues/04-B3-crypto.md)
- [CI-dedup](issues/05-CI-dedup.md)

Ubuntu 只读提交快照。原件保存在主工作区 out/a3-b03，CI 时间样本在独立 CI 树 out/ci-history。

## 本地验收索引

2026-12-18，产品代码 b62d67a9，支持工具分支 ba165752。原件以主工作区 out/a3-b03 为根。

- 产品行为、构建、ABI、计量和限制见 product-results.md 和 architecture-audit.md。实际试用制品由 faa8f63d 生成。之后只改生成器检查和反例。
- CI 见 ci-results.md。独立原件见两个工作树 out/reviews 和主工作区 independent-reviews.json。Standards 与 Spec 分开审查，后续复核针对修复。
- 联合测试将 598bf4f9 至产品代码头的差异施加到 CI 头的 Ubuntu 副本。保留主线发行工作流。树 29ad0ed6 的预检、生成一致性和 142 项合同通过。2 项跳过，见 joint6-tests.log。完整平台资格由 joint6-plan.json 选中，未执行。
- 执行方法见 docs/development/embedded-builtins.md 及 CI 分支 docs/development/ci.md。工作包本地开发完成。远端分支和 PR 需要另行授权，不能据此合入或发布。
