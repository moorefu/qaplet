# Qaplet v0.2.0-alpha.3 · Offline Installer Preview

**Local candidate · Windows x64 and Linux x64 only.** Pending maintainer approval. The commands below assume you already have the candidate files. Keep the [Alpha.2 developer kit](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.2) separate for rollback.

**本地候选版，仅面向 Windows x64 和 Linux x64。** 待维护者核定。下列命令供已持有候选文件的用户试用。请单独保留 [Alpha.2 开发包](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.2)，以便回退。

The standalone developer CLI `qaplet.com` is the opt-in Installer build of `qaplet-one.com`. It embeds its matching application host. You can pack, inspect, verify, run and compile locally without Node.js, npm, Python, a compiler or a separate host. The default Embed SDK remains at ABI 1 with Installer disabled.

独立开发工具 `qaplet.com` 来自启用了 Installer 的 `qaplet-one.com`，内嵌配套的应用宿主。本地打包、查看包信息、校验、运行和编译均无需 Node.js、npm、Python、编译器或单独的宿主。默认 Embed SDK 保持 ABI 1，未启用 Installer。

## Before running / 运行前

**Use trusted inputs only.** Compare supplied checksums with trusted values before use. CRC and SHA-256 detect changes but cannot establish origin. Packages are unsigned and there is no signed build attestation. Apps have access to host files and processes without a sandbox. Back up data first.

**只使用可信输入。** 请先按可信来源的摘要校验文件。CRC 和 SHA-256 能检测变化，无法证明来源。包未签名，也没有签名构建证明。应用可以直接访问宿主机文件和进程，没有沙箱隔离。请先备份数据。

- Use a fresh, stable, private local directory on a filesystem with hard links. Avoid concurrent writers, links and junctions. Choose unused outputs outside sources and caches. Run commands from the extracted kit directory and stop on errors.
- On Windows use a short path. In PowerShell replace `./` on executables with `.\`. Use relative QJB paths or native absolute paths with backslashes. Drive letters followed by forward slashes can fail with code 14.
- On Linux use Bash, enable IPv4 loopback and provide a writable, executable private loader cache. Shell startup uses standard tools including `gzip`, `dd`, `mkdir`, `mv`, `chmod` and `uname`. Run `chmod +x *.com` after extraction. With WSL interop prefix each executable invocation with `bash` to select Linux.

- 在支持硬链接的本地文件系统上新建稳定的私有目录，避免并发写入、链接和目录联接。输出路径应位于源码和缓存目录之外，且尚不存在。请从开发包解压目录执行命令，失败即停止。
- Windows 建议使用短路径。在 PowerShell 中把可执行文件前的 `./` 换成 `.\`。外部 QJB 使用相对路径或带反斜杠的原生绝对路径。盘符后使用正斜杠可能返回错误码 14。
- Linux 使用 Bash，启用 IPv4 回环，并准备可写且允许执行的私有加载器缓存。启动依赖 `gzip`、`dd`、`mkdir`、`mv`、`chmod` 和 `uname` 等标准工具。解压后先执行 `chmod +x *.com`。若 WSL 启用了 Windows 互操作，请在每条可执行文件命令前加 `bash` 以选择 Linux。

## Try the four examples / 试用四个示例

Each QJB runs with the candidate CLI. Its paired executable runs on its own. The first steps need no Salt archives. 每个 QJB 都可由候选版 CLI 运行，对应的可执行文件可独立运行。以下步骤无需 Salt 原件。

| Example / 示例 | QJB | Standalone / 独立应用 |
| --- | --- | --- |
| Onedir Bootstrap / 本地版本管理 | `bootstrap.qjb` | `bootstrap.com` |
| Commander / 文本转大写 | `commander.qjb` | `my-app.com` |
| Clack / 配置向导 | `wizard.qjb` | `wizard.com` |
| Install Bootstrap / 复制包内资源 | `install.qjb` | `install.com` |

~~~sh
./qaplet.com --version
./qaplet.com verify commander.qjb
./qaplet.com run commander.qjb -- -s examples/onedir-bootstrap/README.md -o upper.txt
./my-app.com --version
./qaplet.com verify bootstrap.qjb
./qaplet.com pack examples/onedir-bootstrap -o local.qjb
./qaplet.com compile local.qjb -o local.com
~~~

Expect `qaplet 0.2.0-alpha.3 (Embed SDK ABI 1)`, then `converted` and uppercase text in `upper.txt`. The standalone Commander demo reports its own version `1.0.0`. The last commands rebuild Onedir as `local.qjb` and `local.com`.

预期 CLI 显示 `qaplet 0.2.0-alpha.3 (Embed SDK ABI 1)`。转换器输出 `converted`，将大写文本写入 `upper.txt`。Commander 独立示例显示自身版本 `1.0.0`。最后两条命令重新生成 Onedir 示例，分别命名为 `local.qjb` 和 `local.com`。

~~~sh
./qaplet.com inspect bootstrap.qjb --json
./qaplet.com capabilities --json
./qaplet.com run install.qjb -- first-copy
./install.com second-copy
./wizard.com new-config.json
~~~

Install Bootstrap copies `welcome.txt` and `config/default.json` to each new directory. Use one ASCII name of up to 63 characters beginning with a letter or digit. Dots, underscores and hyphens are also allowed after the first character. Avoid trailing dots and device names. Wrong argument count returns 2, other failures return 1. Check host permissions and partial files after failure. Cleanup is best effort, with no upgrade, rollback or elevation. Run Clack in an interactive terminal. Saving may replace an existing file.

Install Bootstrap 将 `welcome.txt` 和 `config/default.json` 复制到每个新目录中。目录名最多 63 个 ASCII 字符，以字母或数字开头，后续还可使用点、下划线和连字符。禁止设备名和结尾的点。参数数量错误返回 2，其他失败返回 1。出错后请检查宿主权限和残留文件。示例只尽力清理，不支持升级、回滚或提权。Clack 需要交互式终端，保存配置时可能覆盖已有文件。

### Rebuild with local inputs / 使用本地输入重新构建

With the Alpha.2 source layout and locked archives in `inputs`, use the following commands. Native `inspect` and `verify` examine external packages without launching them. Inspecting an embedded package still requires the repository's Python tools.

沿用 Alpha.2 的源码目录布局，将锁定的依赖归档放入 `inputs` 后，可执行以下命令。原生 `inspect` 和 `verify` 可以在不运行应用的情况下检查外部包。检查内嵌包仍需仓库中的 Python 工具。

~~~sh
./qaplet.com pack example --entry commander-transform.mjs --npm commander --npm-cache inputs -o rebuilt.qjb
./qaplet.com verify rebuilt.qjb
./qaplet.com compile rebuilt.qjb -o convert.com
./qaplet.com compile wizard --entry cli.mjs --npm '@clack/prompts' --npm-cache inputs -o configure.com
./qaplet.com compile install-bootstrap -o copy-assets.com
~~~

## Select a Salt Onedir version / 选择 Salt Onedir 版本

**Salt is separate.** Place both original archives for your platform next to the apps. The bootstrap never downloads them. Choose one block and start with no `box` directory. The example checks each archive against the host and version pins in `examples/onedir-bootstrap/salt.mjs`, extracts into a fresh directory and checks the layout before publishing a JSON selection.

**开发包不含 Salt。** 请将对应平台的两份原始归档放在应用旁边，示例不会下载文件。确认 `box` 目录不存在后，按平台选择一组命令。示例根据 `examples/onedir-bootstrap/salt.mjs` 中按平台和版本固定的摘要校验归档，解包到新目录，检查布局后再写入记录当前选择的 JSON 文件。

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

Read `current`, `previous` and the relative `path` from each JSON result. After upgrade, `health` should show 3008.6. Rollback selects 3006.23 and switch reselects 3008.6. Both recheck installed files without needing the archives. Use either launcher for any action.

查看各次 JSON 输出的 `current`、`previous` 和相对路径 `path`。升级后 `health` 应显示 3008.6。回滚选中 3006.23，切换后再次选中 3008.6。这两步都会复查已安装的文件，无需原始归档。所有操作均可使用任一启动方式。

- `health` checks key launchers, Python layout and the version marker. It does not rehash every installed byte or test daemon readiness. The example never starts Salt, installs services, changes system paths or migrates `box/config`.
- After interruption or ambiguous I/O, run `./bootstrap.com status box` first. Run `./bootstrap.com health box` only if `current` is set. These leave pending intent intact. If a first install never committed, there is no selection to check. Run `./bootstrap.com recover box` to clear pending intent. It checks the committed selection only when resolving a pending operation. Use `health` to check an existing selection independently. Retry an uncommitted first install with the original archive. Stop on `MANUAL_REPAIR_REQUIRED` or invalid state. Preserve the journal, lock and managed files for inspection.
- Recovery covers process interruption. Power loss can still lose data. Windows reports `DIRECTORY_SYNC_ENOTSUP`. Unreferenced directories may consume disk space and are never pruned automatically.

- `health` 检查关键启动文件、Python 布局和版本标记，不会重新计算所有已安装文件的摘要，也不能说明服务已就绪。示例不会启动 Salt、安装服务、修改系统路径或迁移 `box/config`。
- 进程中断或 I/O 结果不明时，先运行 `./bootstrap.com status box`。仅当 `current` 非空时才运行 `./bootstrap.com health box`。这两条命令会保留待处理记录。若首次安装尚未提交，则没有可检查的当前版本。运行 `./bootstrap.com recover box` 清除待处理记录。它仅在处理待办操作时检查已提交的版本。要单独检查当前版本，请使用 `health`。首次安装未提交时，可用原始归档重试。遇到 `MANUAL_REPAIR_REQUIRED` 或无效状态时，请停止并保留日志、锁和受管文件以便检查。
- 恢复机制针对进程中断，断电仍可能导致数据丢失。Windows 会报告 `DIRECTORY_SYNC_ENOTSUP`。不再引用的目录可能占用磁盘空间，示例不会自动清理。

## Limits / 限制

| Area / 范围 | Candidate limits / 候选版限制 |
| --- | --- |
| Portable QJB / 可移植包 | 16 MiB, ASCII STORE paths, default metadata, empty requirements, `.mjs` or `.cjs` entry. Keep archives external. / 上限 16 MiB，仅支持 ASCII 路径、STORE 条目、默认元数据、空需求列表及 `.mjs` 或 `.cjs` 入口。安装归档放在包外。 |
| `qaplet:archive` | TAR, tar.gz, tar.xz and single-volume ZIP STORE/Deflate subsets. Up to 128 MiB input, 256 MiB decoded, 64 MiB per file, 12,000 path nodes, depth 32. / 支持上述格式的子集，ZIP 限单卷。输入 128 MiB，解码总量 256 MiB，单文件 64 MiB，最多 12,000 个路径节点，深度上限 32。 |
| `qaplet:compression` | gzip encode/decode and XZ decode. Input and output each capped at 256 MiB, XZ decoder memory at 16 MiB. / 支持 gzip 编解码和 XZ 解码，输入和输出各限 256 MiB，XZ 解码器内存上限 16 MiB。 |
| `qaplet:fs` | Selected locking, copying, replacement and sync operations. Replacement requires one filesystem. / 支持部分锁定、复制、替换和同步操作。文件替换限同一文件系统。 |
| `node:crypto` | Incremental SHA-256 only. UTF-8 strings, Buffer or Uint8Array in, hex or Buffer out. / 仅支持增量 SHA-256。输入为 UTF-8 字符串、Buffer 或 Uint8Array，输出为十六进制字符串或 Buffer。 |

The three `qaplet:` modules above require the Installer profile and Node-mode ES modules. Synchronous calls block the calling thread. Extraction requires a trusted SHA-256. No ZIP64, encrypted ZIP, ZIP descriptors or archive comments. Archive symlinks are disabled by default. The Linux example opts into restricted same-directory links. Windows cannot extract links. Ownership, timestamps, ACLs and special permissions are not restored.

以上三个 `qaplet:` 模块需启用 Installer，并在 Node 模式的 ES 模块中使用。同步调用会阻塞调用线程。解包需要可信的 SHA-256。不支持 ZIP64、加密 ZIP、ZIP 数据描述符和归档注释。默认拒绝符号链接。Linux 示例显式允许受限的同目录链接，Windows 禁止解包链接。不会还原属主、时间戳、ACL 或特殊权限。

Packing includes hidden files. Exclude secrets, links and native add-ons. Use prepared dependencies or one locked npm root with its offline dependency closure. No general registry resolution or lifecycle scripts. Package resources are read-only with single-level directory listing. Ordinary paths access the host. Memory, file size and descriptor limits still apply.

打包包含隐藏文件。请排除敏感文件、链接和原生扩展。使用备好的依赖，或一个锁定的 npm 根包和全部离线依赖。不提供通用注册表解析，也不执行生命周期脚本。包内资源只读，仅支持单层目录列举。普通路径访问宿主文件系统，内存、文件大小和描述符限制仍然适用。

Node compatibility is partial. After removing a default-export ES module from `require.cache`, Qaplet reuses the wrapper and Node 24.21.0 recreates it. Both keep the default export and evaluate the module once. Windows Legacy, native ELF, ARM64 and macOS are outside this preview. Extended endurance, soak, full benchmarks and stable qualification remain outstanding.

Node 兼容性有限。从 `require.cache` 删除带默认导出的 ES 模块后，Qaplet 复用包装对象，Node 24.21.0 会重新创建。两者都保留默认导出，模块只求值一次。本预览不覆盖 Windows Legacy、原生 ELF、ARM64 或 macOS。扩展耐久测试、长时间持续运行测试、完整基准测试和稳定版验收仍待完成。

## Origin and rollback / 来源与回退

Keep base licenses, third-party notices and the Installer supplement together with any redistributed CLI, host or compiled app. The Installer inventory covers only the additional archive and compression dependencies. Cosmocc 5.1.0 asset 880037446 identifies the provider. Exact prebuilt libc and zlib source correspondence remains unproven. The zlib header says 1.2.11 and the embedded credit says 1.2.13. Retain both references and the Chromium and Unicode notices. These materials do not establish distribution clearance.

请随再分发的 CLI、宿主或编译应用一并保留基础许可、第三方声明和 Installer 补充声明。Installer 清单仅覆盖新增的归档和压缩依赖。Cosmocc 5.1.0 资产 880037446 可标识供应包，预编译 libc 和 zlib 的确切源码对应关系仍未证实。zlib 头文件标注 1.2.11，内嵌署名标注 1.2.13。请保留两种记录及 Chromium 和 Unicode 声明。这些材料本身不能证明已完成发行审核。

To revert Qaplet, stop the candidate apps, restore the entire previous kit and its apps, verify the CLI version and restore user data from backup. Salt rollback affects only the local selection.

回退 Qaplet 时，请停止候选版应用，换回上一版完整开发包及其应用，核对 CLI 版本并从备份还原用户数据。Salt 回滚只改变本地选中的版本。
