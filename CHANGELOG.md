# Changelog / 更新日志

[Published previews and checksums / 预发行版与校验清单](https://github.com/moorefu/qaplet/releases) · [Roadmap / 发行路线图](docs/plans/qaplet-release-roadmap.md)

## Unreleased / 尚未发布

Since `v0.3.0-beta.1`, source changes cover loopback bursts, Onedir cancellation and recovery, archive limits and Desktop STORE shutdown. Rebuild apps to pick up changes.

`v0.3.0-beta.1` 之后的源码改动涉及[回环突发连接](https://github.com/moorefu/qaplet/pull/55)、[Onedir 取消与恢复](https://github.com/moorefu/qaplet/pull/56)、[归档解压边界](https://github.com/moorefu/qaplet/pull/57)和[桌面 STORE 关闭](https://github.com/moorefu/qaplet/pull/58)。已有独立应用须重新构建。

## Published previews / 已发布预览版

| Date (UTC) | Version | Scope / 范围 |
| --- | --- | --- |
| 2026-12-31 | `v0.3.0-beta.1` | [Portable Application Runtime](docs/guides/portable-applications.md) · 主包、Desktop Starter 和 Data Explorer，无独立 SDK 或 Toolbox / three kits, no standalone SDK or Toolbox |
| 2026-12-27 | `v0.3.0-alpha.3` | Desktop Application Preview · 桌面应用 |
| 2026-12-27 | `v0.3.0-alpha.2` | Ecosystem Compatibility Preview · 生态兼容性 |
| 2026-12-20 | `v0.3.0-alpha.1` | [Connected Application Preview](docs/releases/v0.3.0-alpha.1.md) · 联网应用 |
| 2026-12-19 | `v0.2.0-alpha.3` | [Offline Installer Preview](docs/releases/v0.2.0-alpha.3/RELEASE-NOTES.md) · [离线安装器](docs/development/installer.md)与 [Onedir Bootstrap](examples/onedir-bootstrap/README.md) |

## [v0.2.0-alpha.2](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.2) · Developer Experience Preview · 2026-12-18

The single-file developer CLI packs, inspects, verifies and compiles offline. The kit includes Commander (`commander.qjb`, `my-app.com`), the Clack wizard (`wizard.qjb`, `wizard.com`) and Install Bootstrap (`install.qjb`, `install.com`) with read-only package resources.

单文件开发工具支持离线打包、查看包信息、校验和编译。开发包提供 Commander 文件转换器、Clack 配置向导，以及演示读取包内只读资源的 Install Bootstrap。每个示例都有 QJB 和独立应用两种形式。

## [v0.2.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.1) · 2026-12-17 UTC

- [Portable Application Preview](docs/releases/v0.2.0-alpha.1/RELEASE-NOTES.md) adds offline packing, inspection and verification, external QJB execution and standalone APE generation. Windows and Linux x64 run the same Commander app. Embed SDK ABI 1 remains unchanged.
- The Windows Node CLI accommodates pending console work during `execFile` ([#16](https://github.com/moorefu/qaplet/issues/16)). Readable synchronous NUL stdin supplies EOF. Write-only NUL stdin is rejected ([#17](https://github.com/moorefu/qaplet/issues/17)).

可移植应用预览支持离线打包、检查、校验、运行外部 QJB 和生成独立 APE。Windows 与 Linux x64 可运行同一份 Commander 应用。Embed SDK 保持 ABI 1。Windows Node CLI 改进了 `execFile` 执行期间的控制台处理。同步读取可读的 NUL 标准输入时返回 EOF，只写的 NUL 标准输入会被拒绝。

## [v0.1.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.1.0-alpha.1) · Runtime Preview · 2026-12-17

- Run JavaScript files with the portable CLI. Use `run --compat=node` for the Node.js subset and `capabilities --json` to inspect the installed runtime. Try Commander or Clack with bundled dependencies.
- The [release ZIP](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/qaplet-0.1.0-alpha.1.zip) includes the CLI, two Linux loaders, Embed SDK ABI 1, C headers, static libraries, sample hosts, examples, checksums, licenses and a software bill of materials. Networking, native Node add-ons and standalone packaging are outside this first preview.

首个运行时预览提供可移植 CLI、两个 Linux 加载器、Embed SDK ABI 1、C 头文件、静态库、宿主和应用示例、校验清单、许可及软件物料清单。可用 `run --compat=node` 运行依赖 Node.js 子集的脚本，用 `capabilities --json` 查看能力。Commander 和 Clack 示例自带依赖。此版不提供网络 API、Node 原生扩展或独立应用打包。

[Archived CLI and C instructions / 历史 CLI 与 C 嵌入指南](https://github.com/moorefu/qaplet/blob/v0.2.0-alpha.2/README.md) · [中文](https://github.com/moorefu/qaplet/blob/v0.2.0-alpha.2/README.zh-CN.md) · [Toolchain identity / 工具链身份](toolchains/cosmocc.acquisition.json)
