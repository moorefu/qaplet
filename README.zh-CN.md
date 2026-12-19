# Qaplet

[English](README.md) · 简体中文

## [开发者体验预览 · v0.2.0-alpha.2](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.2)

[下载开发包](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.2/qaplet-0.2.0-alpha.2.zip) · [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.2/SHA256SUMS)

单文件工具支持从本地源码和锁定输入离线生成应用。解压后执行 `./qaplet.com verify commander.qjb`。Linux 需启用 IPv4 回环并先运行 `chmod +x *.com`。

[Alpha.3 开发构建](docs/development/embedded-builtins.md) 可选启用 Node 模式的增量 SHA-256。覆盖 UTF-8 字符串、Buffer、Uint8Array 输入和十六进制或 Buffer 输出。已发行开发包与默认 SDK 未启用此能力。

## Portable Application Preview · [v0.2.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.1)

[qaplet-0.2.0-alpha.1.zip](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.1/qaplet-0.2.0-alpha.1.zip) · [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.1/SHA256SUMS) · [离线构建与部署](docs/releases/v0.2.0-alpha.1/RELEASE-NOTES.md)

解压后，在含有 `input.txt` 的目录中运行 `./my-app.com -s input.txt -o upper.txt`。原版 Commander 15.0.0 示例会输出 `converted` 并将大写文本写入 `upper.txt`。也可执行 `./qaplet.com run commander.qjb -- -s input.txt -o upper.txt`。

同一应用可在 Windows x64 和 Linux x64 离线运行，无需 Node.js 或 npm。Linux 使用 Bash，先运行 `chmod +x my-app.com qaplet.com` 并启用 IPv4 回环。只运行可信包。该预览提供 Ubuntu Python 打包工具，静态 SDK 见下方历史版本。

## 历史版本 · Runtime Preview 与静态 SDK

Qaplet 结合 Bellard QuickJS 和 Cosmopolitan Libc，既能从命令行运行 JavaScript 文件，也能把 JavaScript 嵌入 C 应用。发行包自带 Commander 文件转换器和 Clack 交互式配置向导，无需安装 Node.js 或 npm。

**[v0.1.0-alpha.1 · Runtime Preview](https://github.com/moorefu/qaplet/releases/tag/v0.1.0-alpha.1)** · 2026 年 12 月 17 日已发布 · 预览版

[下载 qaplet-0.1.0-alpha.1.zip](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/qaplet-0.1.0-alpha.1.zip)（34,198,632 字节） · [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/SHA256SUMS)

**只运行可信代码。** 脚本可以访问宿主机资源。请先备份数据，保留旧版安装目录。

## 校验与安装

将这两个文件下载到空目录。GitHub 自动生成的源码包不含可执行文件。单独下载的 `SHA256SUMS` 用来校验 ZIP，解压后的同名清单用来校验包内 43 个文件。

| 文件 | SHA-256 |
| --- | --- |
| qaplet-0.1.0-alpha.1.zip | `839e5085aa759c2180ac82df451e304d6037c0cd640468b8a1e5405a451b7268` |
| 单独下载的 `SHA256SUMS` | `068a04058ef561a564871b519aefdb0e00a7a2dfe643f73020985f0c610c82a8` |
| `SHA256SUMS` （包内） | `a979f0795af8f7ad1589ab8cfbf99dcce8ceaa02a6dec70fa2ec1910b63e3432` |

在下载目录中按系统选择一组命令。任一步失败就停止，成功后会进入 `preview` 目录。校验和能检测文件变化，无法验证发布者身份。本预览版没有签名构建证明，libc 的确切源码来源尚未确认。

**Windows x64 · PowerShell**

```powershell
$ErrorActionPreference = 'Stop'
$file = 'qaplet-0.1.0-alpha.1.zip'
if ((Get-FileHash .\SHA256SUMS -Algorithm SHA256).Hash -ne '068a04058ef561a564871b519aefdb0e00a7a2dfe643f73020985f0c610c82a8') { throw 'Download manifest mismatch' }
if ((Get-FileHash $file -Algorithm SHA256).Hash -ne '839e5085aa759c2180ac82df451e304d6037c0cd640468b8a1e5405a451b7268') { throw 'ZIP mismatch' }
New-Item -ItemType Directory -Path .\preview | Out-Null
Expand-Archive -LiteralPath $file -DestinationPath .\preview
Set-Location .\preview
if ((Get-FileHash .\SHA256SUMS -Algorithm SHA256).Hash -ne 'a979f0795af8f7ad1589ab8cfbf99dcce8ceaa02a6dec70fa2ec1910b63e3432') { throw 'Manifest mismatch' }
foreach ($line in Get-Content .\SHA256SUMS) {
    $hash, $path = $line -split '  ', 2
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $hash) { throw $path }
}
```

**Linux · Bash, GNU coreutils, unzip**

```bash
printf '%s  SHA256SUMS\n' '068a04058ef561a564871b519aefdb0e00a7a2dfe643f73020985f0c610c82a8' | sha256sum -c - &&
sha256sum --strict -c SHA256SUMS &&
mkdir preview &&
unzip -q qaplet-0.1.0-alpha.1.zip -d preview &&
cd preview &&
printf '%s  SHA256SUMS\n' 'a979f0795af8f7ad1589ab8cfbf99dcce8ceaa02a6dec70fa2ec1910b63e3432' | sha256sum -c - &&
sha256sum --strict -c SHA256SUMS
```

## 快速上手：转换文件

安装流程已在 Windows x64 和 WSL2 下的 Ubuntu x86-64 验证。Linux 需要启用回环接口来传递事件通知。在 Linux ARM64 上运行 CLI 时，请将下文的 `ape-x86_64.elf` 换成 `ape-aarch64.elf`。ZIP 不含 macOS 加载器。

在校验通过的目录中执行以下命令。再次运行时请换一个新的输出文件名。

**Windows x64**

```powershell
Expand-Archive .\qaplet-examples-0.1.0-alpha.1.zip .
.\qaplet.com --version
.\qaplet.com run --compat=node examples/commander-transform.mjs -- --source examples/input.txt --output upper.txt
Get-Content .\upper.txt
```

**Linux x86-64**

```sh
unzip -q qaplet-examples-0.1.0-alpha.1.zip
chmod +x ape-x86_64.elf qaplet.com
./ape-x86_64.elf ./qaplet.com --version
./ape-x86_64.elf ./qaplet.com run --compat=node examples/commander-transform.mjs -- --source examples/input.txt --output upper.txt
cat upper.txt
```

预期依次看到 `qaplet 0.1.0-alpha.1 (Embed SDK ABI 1)`、`converted` 和 `HELLO QAPLET`。要试用 Clack，请在交互式终端将 `run --compat=node` 之后的内容替换为 `examples/cli.mjs -- config.json`，使用新的文件名保存结果。

## Node.js 兼容范围

运行自己的脚本时，将依赖预先放在本地，使用 `run --compat=node app.mjs`。默认文件模式没有全局 `console`。Node 模式支持 ES 模块、CommonJS、包解析、文件读写、路径、URL、缓冲区、流、定时器、子进程和终端相关 API 的部分功能。JSON 模块处于实验阶段。此版不提供网络 API、Node 原生扩展、QJB 打包或应用编译器。

[发行版能力矩阵](compat/matrix.json)列出的 72 个内置模块中有 21 个已注册。先看模块的 `registered`，再看具体操作的 `status` 和 `difference`。602 项能力中，572 项部分支持，28 项不支持，2 项为实验性功能。`execution` 单独记录与 Node 的对照结果，其中 10 项通过，590 项未运行，2 项在文件句柄关闭行为和入口未完成时的诊断上存在差异。

**Windows x64**

```powershell
.\qaplet.com capabilities --json
```

**Linux x86-64**

```sh
./ape-x86_64.elf ./qaplet.com capabilities --json
```

## 在 C 中嵌入 JavaScript

[C 宿主示例](examples/application-node.c)注册宿主模块，启动 JavaScript 文件并发送事件。下面的代码在入口等待事件时发送一个字节数组。编译运行完整示例可以看到宿主如何推进待处理任务、关闭运行时、等待原生任务结束并销毁实例。

```c
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_code code = qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL);
  fprintf(state->trace, "{\"stage\":\"entry\",\"code\":%u,\"phase\":%u}\n",
          (unsigned)code, (unsigned)progress.phase);
  if (code || progress.phase != QAPLET_PHASE_PENDING) return 0;

  unsigned char payload[sizeof(event_bytes)];
  memcpy(payload, event_bytes, sizeof(payload));
  if (qaplet_post_event(runtime, 7, UINT64_MAX, payload, sizeof(payload), NULL)) return 0;
  memset(payload, '?', sizeof(payload));
```

在 Ubuntu x86-64 上另行下载 [Cosmopolitan 5.1.0](https://github.com/jart/cosmopolitan/releases/download/5.1.0/cosmocc-5.1.0.zip) 工具链。该版本曾有两份同名压缩包。请在下载目录核对[资产 880037446](toolchains/cosmocc.acquisition.json)。如果长度不符或 SHA-256 校验未显示 `OK`，请停止安装。

```sh
test "$(wc -c < cosmocc-5.1.0.zip)" = 443880999 &&
  printf '%s  %s\n' 5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69 cosmocc-5.1.0.zip |
  sha256sum --strict -c -
```

解压核验通过的工具链，将 `TOOLCHAIN` 设为其根目录的绝对路径。在 `preview` 中把 SDK 解压到独立目录，避免覆盖 CLI。保留两份静态库，包括隐藏目录中的 `sdk/lib/.aarch64/libqaplet.a`。

```sh
unzip -q qaplet-sdk-0.1.0-alpha.1.zip -d embed
cd embed
SDK="$PWD/sdk"
"$TOOLCHAIN/bin/cosmocc" -Os -D_GNU_SOURCE -I "$SDK/include" \
  "$SDK/application-node.c" "$SDK/lib/libqaplet.a" -lm -lpthread -o application-node.com
HOST="$PWD/application-node.com"
mkdir 'application data'
cd 'application data'
printf 'input\000\377\n' > input.bin
"$TOOLCHAIN/bin/ape-x86_64.elf" "$HOST" "$SDK/modules/application-node.mjs" stdout \
  < input.bin > output.bin 2> errors.bin
```

在 `host.jsonl` 中查找 `host-survived`。JavaScript 应用设置的退出码为 17，C 宿主成功时返回 0。更多场景见 [SDK README](examples/SDK-README.md)。

请随程序保留 `THIRD-PARTY-NOTICES.md` 和 `licenses/`。回滚时先停止预览版，恢复原启动路径及配套 SDK，再核对版本并重跑应用。详见 ZIP 内的 `RELEASE-NOTES.md`。

[更新日志](CHANGELOG.md) · [发行路线图](docs/plans/qaplet-release-roadmap.md) · [开发指南](docs/development.md) · [MIT](LICENSE)
