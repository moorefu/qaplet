# Qaplet — Portable Application Runtime

**Windows x64 / Ubuntu x64** · Check the ZIP against a trusted SHA-256 before opening it. Extract into a fresh private writable directory and start there. Keep the included notices. Run trusted code only. Applications can access your files and processes. `SHA256SUMS` checks contents and provides no publisher authentication.

先用可信 SHA-256 检查 ZIP，再解压到新的私有可写目录。以下命令从解压根目录执行，遇到错误请停止。保留许可与声明。只运行可信应用，程序可以访问本机文件和进程。包内 `SHA256SUMS` 供核对内容，不能证明发布者身份。

## Five-minute quick start / 五分钟快速开始

The CLI includes a runtime and a matching application host. These examples work offline without Node.js, npm or a compiler. Choose one block. Use new names for every output. The Linux commands also select the Linux loader under WSL.

CLI 自带运行时和配套应用宿主。以下示例可离线运行，无需 Node.js、npm 或编译器。按系统选择一组命令，每次重建都使用新的输出名称。WSL 下用 Bash 明确选择 Linux 加载器。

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

Check that the banner matches the ZIP version and shows `Embed SDK ABI 1`. The calculation returns `42`. The source module, QJB and standalone app each report `ready`, `stopping` and `stopped`. `--` passes the remaining arguments to Pulse. Inspect and verify check the package without executing it. To change the example, edit a copy of `pulse/main.mjs` and pack the copy.

先检查版本和计算结果，再看三次输出是否都按顺序出现 `ready`、`stopping` 和 `stopped`。`--` 后的参数交给应用。`inspect` 和 `verify` 不会执行应用。可复制 `pulse`，修改副本里的 `main.mjs` 再打包。打包会包含隐藏文件，请将密钥和无关文件移出源码目录。

## Service and network / 前台服务与本地网络

```powershell
.\qaplet.com compile quick.qjb --mode service -o worker.com
'stop' | .\worker.com --control
.\qaplet.com run --compat=node http/main.mjs -- 0
.\qaplet.com run --compat=node websocket.mjs
```

```bash
bash ./qaplet.com compile quick.qjb --mode service -o worker.com
printf 'stop\n' | bash ./worker.com --control
bash ./qaplet.com run --compat=node http/main.mjs -- 0
bash ./qaplet.com run --compat=node websocket.mjs
```

Pulse runs in the foreground. The pipe requests a clean stop. Without arguments, `pulse.com` reports `healthy` every 30 seconds until interrupted. `--mode service` keeps the console and exit status. It does not register a system service. The network examples start and close their own loopback servers.

Pulse 以前台方式运行，上面通过管道正常停止。直接运行 `pulse.com` 每 30 秒输出一次心跳，可用 Ctrl+C 停止。服务模式保留标准流和退出码，不注册系统服务。两个网络示例会自行启动并关闭本机回环服务。

## Desktop Console / 桌面控制台

Use an installed Edge or Chrome on Windows, or Chrome or Chromium in a graphical Linux session. Allow IPv4 loopback. A browser session uses a temporary profile. Keep any local launch URL private.

Windows 需要已安装的 Edge 或 Chrome，图形 Linux 需要 Chrome 或 Chromium。请允许 IPv4 回环通信。应用使用临时浏览器配置目录，请勿分享本机启动地址。

```powershell
.\console\desktop.com --mode=cli
.\console\desktop.com --required
```

```bash
bash ./console/desktop.com --mode=cli
bash ./console/desktop.com --required
```

The first command prints JSON. In the window opened by the second, edit **Display name**, choose **Save settings**, then **Start task**. Watch the steps advance. Choose **Stop task** and **Close app**. The Console saves `qaplet-console-data/settings.json` in your working directory. Keep one instance per directory.

第一条命令输出 JSON。第二条命令打开窗口。修改显示名并保存，启动任务观察步数，再停止任务并关闭应用。配置保存在工作目录的 `qaplet-console-data/settings.json`。每个目录只运行一个实例。

## Installer and STORE / 离线安装与外部资源

```powershell
Set-Location large
..\qaplet.com verify setup.qjb --assets
.\setup.com --check
.\setup.com first-install
Get-Content first-install/message.txt
Set-Location ..
```

```bash
cd large
bash ../qaplet.com verify setup.qjb --assets
bash ./setup.com --check
bash ./setup.com first-install
cat first-install/message.txt
cd ..
```

The sample reads `large/assets.qap`, checks the embedded ZIP against the SHA-256 pinned by the app and extracts `Offline sample` to a new directory. Keep the matching sidecar in the working directory. Reusing `first-install` must fail. This small example demonstrates the M7 resource path. The separate Data Explorer kit shows how to generate and page through larger files.

示例从外置资源包读取 ZIP，按应用固定的 SHA-256 核对后解压。输出应为 `Offline sample`。同名目标目录已存在时应失败。保持 `assets.qap` 与应用配套，并从其所在目录启动。独立的 Data Explorer 包可生成较大文件并分页读取。

## Upgrade from v0.3.0-alpha.3 / 升级与回退

1. Stop running apps and back up data, settings and the previous kit. Extract this version separately. Confirm `--version` and inspect `capabilities --json`. Node compatibility remains partial.
2. Repack your trusted source and dependencies. For Desktop, review `console/source/http.mjs` and carry forward both `handle` and `onClose`. Recompile standalone apps to update their embedded host. Choose `--mode gui` for a Windows graphical launcher, or retain `--mode cli` for diagnostics.
3. Check startup, saved state and shutdown before switching users. Replace or roll back the executable, QJB and matching `assets.qap` together. Never modify a mapped file in place. Recover user files from backup if necessary.

停掉旧应用并备份数据、配置和整套旧包，另解压新包并确认版本及能力。CLI 更新不会改写旧 QJB 或独立程序。桌面应用请检查新版适配器与关闭回调，重新打包并编译。验证启动、保存和退出后再切换。升级和回退均需成套更换程序、QJB 与外部资源，不能就地修改映射中的文件。必要时从备份恢复用户数据。
