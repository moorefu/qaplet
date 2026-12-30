# Qaplet — Portable Application Runtime

[English](README.md) · 简体中文

Qaplet 基于 Bellard QuickJS 和 Cosmopolitan Libc。可以把 JavaScript 源码和本地依赖打成 QJB，编译为独立应用，或将运行时嵌入 C 程序。CLI 内置配套宿主，示例可离线运行，无需 Node.js、npm 或编译器。

## 选择应用包

Windows x64 和 Ubuntu x64 共用以下应用包。请将 `<version>` 替换为对应源码版本 [VERSION](VERSION) 中的值。使用前请确认对应版本可用，并用独立取得的可信摘要核对 ZIP。每个包都解压到单独的新目录，目录应私有且可写。

| 包名 | 入门指南 |
| --- | --- |
| `qaplet-<version>.zip` | [CLI、桌面控制台、Pulse 前台服务和安装器](docs/guides/portable-applications.md) |
| `desktop-starter-<version>.zip` | [运行并重建专注计时器](docs/guides/desktop-starter.md) |
| `data-explorer-<version>.zip` | [浏览本地记录，构建 64 MiB 的 STORE 示例](docs/guides/data-explorer.md) |

**只运行可信代码。** 应用可访问本机文件和进程。包未签名，包内校验清单可发现内容变化，不能证明发布者身份。保留第三方许可及声明。打包会包含隐藏文件，请将密钥和链接移出源码目录。

## 五分钟快速开始

从解压后的**主包根目录**开始，按平台选择一组命令。遇到错误请停止，每次使用新的输出名称。Linux 需要启用 IPv4 回环，并提供可写、可执行的加载器缓存目录。WSL 下用 Bash 明确选择 Linux 加载器。

**Windows x64 · PowerShell**

```powershell
.\qaplet.com --version
.\qaplet.com eval --source '6 * 7'
.\qaplet.com run --compat=node pulse/main.mjs -- --check
.\qaplet.com pack pulse -o quick.qjb
.\qaplet.com inspect quick.qjb --json
.\qaplet.com verify quick.qjb --portable
.\qaplet.com run quick.qjb -- --check
.\qaplet.com compile quick.qjb --mode cli -o quick.com
.\quick.com --check
```

**Ubuntu x64 · Bash**

```bash
bash ./qaplet.com --version
bash ./qaplet.com eval --source '6 * 7'
bash ./qaplet.com run --compat=node pulse/main.mjs -- --check
bash ./qaplet.com pack pulse -o quick.qjb
bash ./qaplet.com inspect quick.qjb --json
bash ./qaplet.com verify quick.qjb --portable
bash ./qaplet.com run quick.qjb -- --check
bash ./qaplet.com compile quick.qjb --mode cli -o quick.com
bash ./quick.com --check
```

前两行应分别输出 `qaplet <version> (Embed SDK ABI 1)` 和 `42`。三次运行 Pulse 都应按顺序输出 `ready`、`stopping`、`stopped` 三个 JSON 事件。`--` 后的参数交给应用。CLI 可直接运行 QJB。也可以把 `quick.com` 单独复制到其他目录运行。

## 继续试用

- **桌面应用** — 在主包打开 `console/desktop.com`，或在计时器包打开 `starter/starter.exe`。Windows 需要 Edge 或 Chrome，图形 Linux 需要 Chrome 或 Chromium。不要分享本机启动地址，使用页面按钮关闭应用。
- **前台服务** — `pulse.com` 每 30 秒输出一次心跳。用 Ctrl+C 停止，或在 `--control` 模式下写入一行 `stop`。编译选项 `--mode service` 不会注册系统服务。
- **离线安装** — 进入 `large` 目录，运行本目录的 `setup.com --check`。示例解压前会用固定的 SHA-256 检查 ZIP。支持的格式和限制见[安装器指南](docs/development/installer.md)。
- **大资源** — Data Explorer 可以分页读取 CSV 和 JSON Lines。外置版需要工作目录里的配套 `assets.qap`，内嵌版带有自己的数据。参阅 [M7 示例](examples/data-explorer/README.md)。
- **兼容范围** — 用 `qaplet.com capabilities --json` 查询实际构建。Node.js 兼容性有限。普通可移植 QJB 仅支持 STORE 条目和 ASCII 路径，上限 16 MiB。[QJB v1](docs/specifications/qjb-v1.md) 与 [Embed SDK ABI 1](examples/SDK-README.md) 各自独立版本化。

## 从 v0.3.0-alpha.3 升级

先停止应用，备份用户数据，保留整套旧包。检查新 CLI 版本，重新打包源码与依赖并重新编译独立程序，更新内嵌宿主。桌面应用请检查[共享 HTTP 适配器](examples/desktop-shared/http.mjs)，保留关闭回调。确认配置、数据读取和退出行为后再切换。回退时请一起恢复程序、QJB 和配套资源。详见[升级步骤](docs/guides/portable-applications.md)。

仓库根目录的 [VERSION](VERSION) 标识源码版本。在 Node 兼容模式下，`process.version` 带前缀 `v`，`process.versions.qaplet` 为裸版本号。应用可以提供自己的版本。独立的 Salt 安装流程见 [Onedir 指南](examples/onedir-bootstrap/README.md)。

## 历史下载

请使用各版对应的校验清单核对 ZIP，并将不同版本解压到各自的目录。

| 已发布的预览版 | ZIP | SHA-256 |
| --- | --- | --- |
| [v0.2.0-alpha.2](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.2) · Developer Experience Preview | [qaplet-0.2.0-alpha.2.zip](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.2/qaplet-0.2.0-alpha.2.zip) | [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.2/SHA256SUMS) |
| [v0.2.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.1) · Portable Application Preview | [qaplet-0.2.0-alpha.1.zip](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.1/qaplet-0.2.0-alpha.1.zip) | [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.1/SHA256SUMS) |
| [v0.1.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.1.0-alpha.1) · Runtime Preview + Embed SDK | [qaplet-0.1.0-alpha.1.zip](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/qaplet-0.1.0-alpha.1.zip) | [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/SHA256SUMS) |

参阅[可移植应用指南](docs/releases/v0.2.0-alpha.1/RELEASE-NOTES.md)或[历史版运行时与 C 嵌入指南](https://github.com/moorefu/qaplet/blob/v0.2.0-alpha.2/README.zh-CN.md)。SDK 示例需另备 [Cosmopolitan 5.1.0 工具链](https://github.com/jart/cosmopolitan/releases/download/5.1.0/cosmocc-5.1.0.zip)，使用前请[核对资产身份](toolchains/cosmocc.acquisition.json)。

[更新日志](CHANGELOG.md) · [发行路线图](docs/plans/qaplet-release-roadmap.md) · [开发指南](docs/development.md) · [MIT](LICENSE)
