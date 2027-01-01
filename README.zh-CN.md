# Qaplet — Portable Application Runtime

[English](README.md) · 简体中文

Qaplet 用 Bellard QuickJS 和 Cosmopolitan Libc 离线运行 JavaScript。可把源码与本地依赖打成 QJB、编译独立应用或[嵌入 C](examples/SDK-README.md)。示例无需 Node.js、npm 或编译器。

## 选择应用包

Windows x64 和 Ubuntu x64 请用 [v0.3.0-beta.1](https://github.com/moorefu/qaplet/releases/tag/v0.3.0-beta.1)，将 `<version>` 替换为 `0.3.0-beta.1`。旧版套件不同，请按[对应发行说明](https://github.com/moorefu/qaplet/releases)操作。[VERSION](VERSION) 标识当前源码。

| 包名 | 入门指南 |
| --- | --- |
| `qaplet-<version>.zip` | [主包 · CLI、桌面控制台、Pulse 和安装器](docs/guides/portable-applications.md) |
| `desktop-starter-<version>.zip` | [重建专注计时器](docs/guides/desktop-starter.md) |
| `data-explorer-<version>.zip` | [浏览内嵌与外置数据](docs/guides/data-explorer.md) |

用独立可信摘要核对 `SHA256SUMS`，再用 `Get-FileHash` 或 `sha256sum` 对照清单核验 ZIP 的 SHA-256。不符就停止。各包分别解压到私有可写的新目录，保留许可声明。

**只运行可信代码。** 包未签名，校验和不能证明发布者身份。应用可访问文件和进程。打包包含隐藏文件，密钥与链接须放在源码目录外。

## 五分钟快速开始

在**主包根目录**选一组命令。用新输出名，遇错停止。Linux 需 IPv4 回环和可写、可执行的加载器缓存。WSL 用 Bash 选 Linux 加载器。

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

前两行应输出 `qaplet <version> (Embed SDK ABI 1)` 和 `42`。每次运行 Pulse 都会依次输出 `ready`、`stopping`、`stopped` 三个 JSON 事件。`--` 后的参数交给应用。可以单独复制 `quick.com` 到其他目录运行。

## 能力与升级

Node 兼容性有限，用 `capabilities --json` 查看实际构建。`process.version` 在产品版本前加 `v`，`process.versions.qaplet` 返回裸版本号。普通可移植 [QJB v1](docs/specifications/qjb-v1.md) 限用 STORE 条目和 ASCII 路径，上限 16 MiB。

[升级前](docs/guides/portable-applications.md#upgrade-from-v030-alpha3--升级与回退)先停止应用、备份数据。重新打包和编译才能更新内嵌宿主。回退时一起恢复程序、QJB 和配套资源。

[指南与架构](docs/INDEX.md) · [开发](docs/development.md) · [更新日志与历史下载](CHANGELOG.md) · [MIT](LICENSE)
