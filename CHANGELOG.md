# Changelog / 更新日志

## Unreleased / 尚未发布

### [v0.2.0-alpha.3 · Offline Installer Preview](docs/releases/v0.2.0-alpha.3/RELEASE-NOTES.md) / 离线安装器预览

**Local candidate for Windows x64 and Linux x64.** Pending maintainer approval. See the [English](README.md) and [Chinese](README.zh-CN.md) walkthroughs.

- The opt-in Installer build supplies a standalone developer CLI, `qaplet.com`, with its matching application host embedded. The default Embed SDK remains at ABI 1 with Installer disabled.
- Node-mode ES modules can use [bounded filesystem, compression and archive operations](docs/development/installer.md) through `qaplet:fs`, `qaplet:compression` and `qaplet:archive`. The candidate also enables incremental SHA-256 through a subset of `node:crypto`.
- [Onedir Bootstrap](examples/onedir-bootstrap/README.md) runs as `bootstrap.qjb` or `bootstrap.com`. It checks separately supplied Salt 3006.23 and 3008.6 archives, selects a local version and supports upgrade, switch, rollback and recovery after process interruption. It checks files without running Salt. Windows lacks directory sync. Recovery cannot guarantee durability after power loss.
- Keep the [Installer notices](docs/third-party/installer/README.md) with the base notices. Exact source correspondence for prebuilt libc and zlib remains unproven.

**本地候选版，仅面向 Windows x64 和 Linux x64。** 待维护者核定。试用步骤见[中文指南](README.zh-CN.md)。

- 选用 Installer 构建配置的独立开发工具 `qaplet.com` 内嵌配套的应用宿主。默认 Embed SDK 保持 ABI 1，未启用 Installer。
- Node 模式下的 ES 模块可通过 `qaplet:fs`、`qaplet:compression` 和 `qaplet:archive` 使用[受限的文件系统、压缩和归档操作](docs/development/installer.md)。候选版还通过 `node:crypto` 子集提供增量 SHA-256。
- [Onedir Bootstrap](examples/onedir-bootstrap/README.md) 可作为 `bootstrap.qjb` 或 `bootstrap.com` 运行。它校验用户另备的 Salt 3006.23 和 3008.6 原件，记录本地版本选择，支持升级、切换、回滚和进程中断后的恢复。它只检查文件，不运行 Salt。Windows 不支持目录同步，恢复机制无法保证断电后数据完整。
- 请一并保留[安装器声明](docs/third-party/installer/README.md)和基础声明。预编译 libc 和 zlib 的确切源码对应关系尚未证实。

Work on stable `v0.1.0` continues separately. 稳定版 `v0.1.0` 另行推进。See the [release roadmap / 发行路线图](docs/plans/qaplet-release-roadmap.md).

## [v0.2.0-alpha.2](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.2) · Developer Experience Preview · 2026-12-18

The single-file developer CLI packs, inspects, verifies and compiles offline. The kit includes Commander (`commander.qjb`, `my-app.com`), the Clack wizard (`wizard.qjb`, `wizard.com`) and Install Bootstrap (`install.qjb`, `install.com`) with read-only package resources.

单文件开发工具支持离线打包、查看包信息、校验和编译。开发包提供 Commander 文件转换器、Clack 配置向导，以及演示读取包内只读资源的 Install Bootstrap。每个示例都有 QJB 和独立应用两种形式。

## [v0.2.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.1) · 2026-12-18

- [Portable Application Preview](docs/releases/v0.2.0-alpha.1/RELEASE-NOTES.md) adds offline packing, inspection and verification, external QJB execution and standalone APE generation. Windows and Linux x64 run the same Commander app. Embed SDK ABI 1 remains unchanged.
- The Windows Node CLI accommodates pending console work during `execFile` ([#16](https://github.com/moorefu/qaplet/issues/16)). Readable synchronous NUL stdin supplies EOF. Write-only NUL stdin is rejected ([#17](https://github.com/moorefu/qaplet/issues/17)).

可移植应用预览支持离线打包、检查、校验、运行外部 QJB 和生成独立 APE。Windows 与 Linux x64 可运行同一份 Commander 应用。Embed SDK 保持 ABI 1。Windows Node CLI 改进了 `execFile` 执行期间的控制台处理。同步读取可读的 NUL 标准输入时返回 EOF，只写的 NUL 标准输入会被拒绝。

## [v0.1.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.1.0-alpha.1) · Runtime Preview · 2026-12-17

- Run JavaScript files with the portable CLI. Use `run --compat=node` for the Node.js subset and `capabilities --json` to inspect the installed runtime. Try Commander or Clack with bundled dependencies.
- The [release ZIP](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/qaplet-0.1.0-alpha.1.zip) includes the CLI, two Linux loaders, Embed SDK ABI 1, C headers, static libraries, sample hosts, examples, checksums, licenses and a software bill of materials. Networking, native Node add-ons and standalone packaging are outside this first preview.

首个运行时预览提供可移植 CLI、两个 Linux 加载器、Embed SDK ABI 1、C 头文件、静态库、宿主和应用示例、校验清单、许可及软件物料清单。可用 `run --compat=node` 运行依赖 Node.js 子集的脚本，用 `capabilities --json` 查看能力。Commander 和 Clack 示例自带依赖。此版不提供网络 API、Node 原生扩展或独立应用打包。
