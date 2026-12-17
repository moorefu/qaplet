# v0.1.0-alpha.1 Runtime Preview

[发行路线 §4 和 §12](../../docs/plans/qaplet-release-roadmap.md)为准。以 main 的 001d2a39 为基础，单独冻结 Runtime Preview。仅交付文件模式 CLI、Embed SDK ABI 1、现有矩阵内能力、Commander 与 Clack 文件示例及包外 C 示例。无 S2 产品能力，生产依赖保持 C 的 pinned 锁。

- [R1-04](issues/01-preview.md) 从能力矩阵生成版本和能力声明，CLI、SDK、包内矩阵、发行说明及 SBOM 须一致。历史供件只按原配方重放，禁止重贴版本。
- R1-03 必须判断 M2 #24–27 原件及当前供件的适用补验，禁止以跨候选结果拼接认证。
- 发行前按路线核对五原生、真实 ARM64 64 KiB、离线构建、真实 npm 应用、SDK、终端和生命周期，留存原件及独立审查。按摘要验证下载、解包、运行、回滚，核对全部分发文件的许可和来源。内部三件 SHA256SUMS 只用于核对上游供件，公开清单必须覆盖最终分发。
- 审查、测试和供件校验本身不授予预览资格。合并、标签、公开发布单独批准。未完成正式资格时保持 release_ready=false。
