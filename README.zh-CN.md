# Qaplet

[English](README.md) · 简体中文

Qaplet 基于 Bellard QuickJS 和 Cosmopolitan Libc。你可以将 JavaScript 应用打包为由 CLI 运行的 QJB 文件，也可以把它编译成独立可执行文件，或在 C 程序中嵌入运行时。

## 离线安装器预览 · v0.2.0-alpha.3

**本地候选版，仅面向 Windows x64 和 Linux x64。** 待维护者核定。已发布版本见[历史下载](#历史下载)。

候选版选用了 Installer 构建配置。独立开发工具 `qaplet.com` 内嵌配套的应用宿主，使用本地源码和备好的依赖即可离线构建应用，无需另备宿主、Node.js、npm、Python 或编译器。默认 Embed SDK 保持 ABI 1，未启用 Installer。

**只使用可信代码和归档。** 应用可以访问宿主机文件和进程，没有沙箱隔离。使用前请根据可信来源的摘要校验文件。摘要无法证明发布者身份。请先备份数据，在支持硬链接的本地文件系统上新建私有目录，避免其他程序同时写入。

### 不用 Salt 也能试用

在开发包的解压目录中操作，输出文件名不要与现有文件重名。PowerShell 下使用 `.\qaplet.com` 和 `.\my-app.com`。Linux 需启用 IPv4 回环，为加载器准备可写且允许执行的私有缓存目录，并先运行 `chmod +x *.com`。若 WSL 启用了 Windows 互操作，请在每条 `.com` 命令前加 `bash` 以使用 Linux 环境。

~~~sh
./qaplet.com --version
./qaplet.com verify commander.qjb
./qaplet.com run commander.qjb -- -s examples/onedir-bootstrap/README.md -o upper.txt
./my-app.com --version
./qaplet.com verify bootstrap.qjb
./qaplet.com pack examples/onedir-bootstrap -o local.qjb
./qaplet.com compile local.qjb -o local.com
~~~

CLI 预期显示 `qaplet 0.2.0-alpha.3 (Embed SDK ABI 1)`。Commander 会输出 `converted`，并将转换成大写的文本写入 `upper.txt`。独立应用显示的是自身版本 `1.0.0`。最后两条命令用新文件名重新构建 Onedir 示例。

| 示例 | 用 `qaplet.com run 文件名 -- …` 运行 | 独立运行 |
| --- | --- | --- |
| 选择 Salt Onedir 版本 | `bootstrap.qjb` | `bootstrap.com` |
| Commander 文件转换 | `commander.qjb` | `my-app.com` |
| Clack 配置向导 | `wizard.qjb` | `wizard.com new-config.json` |
| 复制两个包内文件 | `install.qjb` | `install.com first-copy` |

请在交互式终端使用向导，另选新文件名，保存时可能覆盖文件。Install Bootstrap 需要新的目录名，失败后只能尽力清理。

### 选择本地 Salt Onedir 版本

**Salt 原件需自行准备。** 将对应系统的两份原始归档放在应用旁边。Windows 下建议使用短路径。确认 `box` 目录尚不存在，按系统选择一组命令，任一步失败就停止。

**Windows x64 · PowerShell**

~~~powershell
.\qaplet.com run bootstrap.qjb -- install box 3006.23 salt-3006.23-onedir-windows-amd64.zip
.\bootstrap.com status box
.\bootstrap.com upgrade box 3008.6 salt-3008.6-onedir-windows-amd64.zip
.\bootstrap.com health box
.\bootstrap.com rollback box
.\bootstrap.com switch box 3008.6
~~~

**Linux x64 · Bash**

~~~sh
./qaplet.com run bootstrap.qjb -- install box 3006.23 salt-3006.23-onedir-linux-x86_64.tar.xz
./bootstrap.com status box
./bootstrap.com upgrade box 3008.6 salt-3008.6-onedir-linux-x86_64.tar.xz
./bootstrap.com health box
./bootstrap.com rollback box
./bootstrap.com switch box 3008.6
~~~

查看 JSON 中的 `current` 和 `path`。升级后选中 3008.6，回滚后回到 3006.23，再次切换到 3008.6 时无需重新解包。示例按预设的 SHA-256 校验归档，并在切换前检查关键文件。它不会启动 Salt、注册服务或修改系统设置。`health` 只检查文件布局和版本。

若操作中断，请先运行 `status box`。仅当 `current` 非空时运行 `health box`。用 `recover box` 处理未完成的操作。首次安装未提交时，恢复后用原始归档重试。遇到 `MANUAL_REPAIR_REQUIRED` 时请停止并人工检查。中断后可能遗留未使用的目录。Windows 不支持目录同步，恢复机制无法保证断电后数据完整。状态记录和配置管理详见 [Onedir 指南](examples/onedir-bootstrap/README.md)。

### 适用范围与限制

- 在 Node 模式下，ES 模块可以通过 [Installer 模块](docs/development/installer.md)执行部分文件系统、压缩和归档操作。Node.js 兼容性有限，运行 `./qaplet.com capabilities --json` 可查看当前构建的能力。
- 可移植 QJB 上限为 16 MiB，只支持 ASCII 路径和 STORE 条目。安装归档须放在包外。打包会包含隐藏文件，请将密钥等敏感信息和链接移出源码目录。
- 包未签名，也没有签名构建证明。预编译 libc 和随附 zlib 的确切源码对应关系尚未证实。Unicode 历史许可条款仍待核实。请一并保留[安装器声明](docs/third-party/installer/README.md)和基础许可及声明。
- 回退 CLI 时请换回完整的上一版开发包和配套应用，并从备份恢复用户文件。Salt 回滚只改变 `box` 下选中的版本。

## 历史下载

请使用各版对应的校验清单核对 ZIP，并将不同版本解压到各自的目录。

| 已发布的预览版 | ZIP | SHA-256 |
| --- | --- | --- |
| [v0.2.0-alpha.2](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.2) · Developer Experience Preview | [qaplet-0.2.0-alpha.2.zip](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.2/qaplet-0.2.0-alpha.2.zip) | [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.2/SHA256SUMS) |
| [v0.2.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.1) · Portable Application Preview | [qaplet-0.2.0-alpha.1.zip](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.1/qaplet-0.2.0-alpha.1.zip) | [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.1/SHA256SUMS) |
| [v0.1.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.1.0-alpha.1) · Runtime Preview + Embed SDK | [qaplet-0.1.0-alpha.1.zip](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/qaplet-0.1.0-alpha.1.zip) | [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/SHA256SUMS) |

参阅[可移植应用指南](docs/releases/v0.2.0-alpha.1/RELEASE-NOTES.md)或[历史版运行时与 C 嵌入指南](https://github.com/moorefu/qaplet/blob/v0.2.0-alpha.2/README.zh-CN.md)。SDK 示例需另备 [Cosmopolitan 5.1.0 工具链](https://github.com/jart/cosmopolitan/releases/download/5.1.0/cosmocc-5.1.0.zip)，使用前请[核对资产身份](toolchains/cosmocc.acquisition.json)。

[更新日志](CHANGELOG.md) · [发行路线图](docs/plans/qaplet-release-roadmap.md) · [开发指南](docs/development.md) · [MIT](LICENSE)
