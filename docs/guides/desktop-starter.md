# Qaplet Desktop Starter · v0.3.0-beta.1

**Windows x64 / Ubuntu x64** · Check the ZIP against a trusted SHA-256 before opening it. Extract into a fresh private writable directory and start there. Keep the included notices. Run trusted code only. Applications can access your files and processes. `SHA256SUMS` checks contents and provides no publisher authentication.

先用可信 SHA-256 检查 ZIP，再解压到新的私有可写目录。以下命令从解压根目录执行，遇到错误请停止。保留许可与声明。只运行可信应用，程序可以访问本机文件和进程。包内 `SHA256SUMS` 供核对内容，不能证明发布者身份。

Use an installed Edge or Chrome on Windows, or Chrome or Chromium in a graphical Linux session. Allow IPv4 loopback. A browser session uses a temporary profile. Keep any local launch URL private.

Windows 需要已安装的 Edge 或 Chrome，图形 Linux 需要 Chrome 或 Chromium。请允许 IPv4 回环通信。应用使用临时浏览器配置目录，请勿分享本机启动地址。

## Run the timer / 运行计时器

On Windows open `starter/starter.exe`. On Linux run `bash ./starter/starter.exe`. Select **5 min**, **Start**, **Pause**, **Reset**, then **Close app**. The timer stores your preset in `focus-minutes.txt` in the working directory. Use a separate directory per instance.

Windows 双击 `starter/starter.exe`，Linux 用 Bash 启动。选择五分钟，依次开始、暂停、重置并关闭应用。时长保存在工作目录的 `focus-minutes.txt`，每个目录只运行一个实例。

## Rebuild / 重建

```powershell
.\qaplet.com pack starter/source -o focus.qjb
.\qaplet.com verify focus.qjb --portable
.\qaplet.com run focus.qjb -- --mode=cli
.\qaplet.com compile focus.qjb --mode gui -o focus.exe
.\qaplet.com compile focus.qjb --mode cli -o timer.com
.\timer.com --mode=cli
```

```bash
bash ./qaplet.com pack starter/source -o focus.qjb
bash ./qaplet.com verify focus.qjb --portable
bash ./qaplet.com run focus.qjb -- --mode=cli
bash ./qaplet.com compile focus.qjb --mode gui -o focus.exe
bash ./qaplet.com compile focus.qjb --mode cli -o timer.com
bash ./timer.com --mode=cli
```

The two JSON snapshots should agree. The compiler's `--mode gui` chooses the Windows graphical subsystem and ignores standard streams. For diagnostics, start `starter/starter-cli.com` from a terminal with `--required`. The app's own `--mode=cli` requests a JSON snapshot without opening a window.

两次 JSON 快照应一致。编译时的 `--mode gui` 选择 Windows 图形子系统，忽略标准流。诊断窗口启动问题可从终端运行 `starter/starter-cli.com` 并加 `--required`。应用自己的 `--mode=cli` 只读取 JSON 快照。

To upgrade from v0.3.0-alpha.3, save your files, merge changes into a fresh copy of `starter/source`, keep the updated `http.mjs` and rebuild both launchers. Retain the previous kit for rollback.

从 v0.3.0-alpha.3 升级时，备份旧程序和数据，把修改合入新版源码副本，保留新版适配器并重建两个启动程序。保留整套旧包以便回退。
