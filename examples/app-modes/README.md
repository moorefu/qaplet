# Orbit 与 Tide

这是面向 Windows x64 和 Ubuntu x64 的开发试用包。包含可独立运行的桌面应用、同一程序的终端版本，以及独立的前台服务 Pulse。Orbit 提供二十分钟专注计时，Tide 提供一分钟计时。应用内点 Start，暂停后可点 Reset，退出请点 Close app。两个程序各自包含页面及 JS，使用现有系统浏览器，无需安装 Node、npm、Python 或编译器。

## 直接运行

Windows 解压到受信任的可写目录，打开 `Orbit/Orbit.exe` 或 `Tide/Tide.exe`。GUI 使用 Windows 图形子系统，标准输入、输出、错误流均忽略。浏览器不可用时程序返回 1，并尝试在工作目录写入带时间戳的应用日志。未捕获异常或加载失败时，GUI 宿主只尝试新建一份 qaplet-gui-进程号.log，内含排查提示，异常原文请用 CLI 查看。非零退出还会尝试显示约 8 秒的错误对话框，可提前关闭。早于宿主的启动失败、没有交互会话或系统不支持提示且日志不可写时可能只留下退出码。请使用已安装的 Edge 或 Chrome。使用以下 PowerShell 命令可在两个应用目录各生成一个可选快捷方式，不会安装到系统桌面。

```powershell
.\shortcuts.ps1 -Kit .
.\Orbit\Orbit-cli.com --check
.\qaplet-one.com inspect .\Orbit\Orbit.qjb --json
.\qaplet-one.com verify .\Orbit\Orbit.qjb --portable
```

Linux 请在图形会话下运行，需有 Chrome 或 Chromium。支持用 `--browser=/绝对路径` 指定浏览器。X11 已用独立虚拟显示验证。Wayland 原生窗口、XWayland 和桌面图标缓存仍需在对应环境验收。WSL 必须明确交给 Linux 加载，避免由 Windows 的可执行文件关联接管。

```sh
bash ./Orbit/Orbit.exe
bash ./Tide/Tide-cli.com --check
bash ./qaplet-one.com verify Tide/Tide.qjb --portable
```

可选桌面条目在各自的 .desktop.in 中。仅在受信任的安装路径使用，先将 @DIR@ 换成应用子目录的绝对路径。示例假设简单路径，建议仅用字母、数字、连字符与斜杠。请自行审查命令和桌面策略。程序不自动修改桌面。mac-template 是静态说明用素材，未在 Finder、Apple Silicon 或签名环境验收。

## 修改与重新编译

修改 `Orbit/app/` 内的 HTML、CSS 或 JavaScript，保留 main.mjs 与文件布局。在解压目录执行下面的命令，每个产物写到新路径。Linux 将每行开头的 `.\qaplet-one.com` 换成 `bash ./qaplet-one.com`。

```powershell
.\qaplet-one.com pack Orbit/app -o focus.qjb
.\qaplet-one.com verify focus.qjb --portable
.\qaplet-one.com run focus.qjb -- --check
.\qaplet-one.com compile focus.qjb --mode cli -o focus.com
.\qaplet-one.com compile focus.qjb --mode gui -o focus.exe
```

CLI 与 GUI 使用相同 QJB。编译模式选择 Windows 的启动方式，`--mode gui` 自身不嵌入图标。Orbit 和 Tide 的文件图标及版本资源由独立的 Ubuntu 示例构建器生成。Orbit 版本 1.0.0.0，Tide 版本 1.1.0.0。两者的 Windows 快捷方式使用各自 EXE 的图标与独立的 AppUserModelID。网页使用各自的本地图标。宿主只为本次启动的浏览器尝试匹配一个可见的 Chromium 主窗口并写入对应的 ID。没有匹配、尚未显示或同时有多个候选时保留浏览器默认值。任务栏最终归组由 Windows 和浏览器控制。

## 生产端复现

在 Ubuntu 仓库根目录执行。已有可信的单文件模式编译器时，把 `qaplet-one.com` 放在 `out/app-modes/` 并跳过第一条构建命令。也可以直接把该目录参数替换为已核验的开发包目录。脚本从编译器读取内嵌宿主，无需另行提供 `app-host.com`。如果同目录存在此文件，必须与内嵌模板逐字节一致。自行构建编译器时需要仓库文档约定的 Ubuntu 缓存。已发行的普通 CLI 未启用实验模式。输出路径必须尚未存在，且父目录应由当前用户独占。在 Ubuntu 原生文件系统中工作，避免使用不支持原子无覆盖重命名的 WSL 挂载盘。独立源码仓库的应用目录含占位符，由构建器按应用填入并写出图标，试用包中为已填入的版本。

```sh
python3 -B scripts/qjb_preview.py build --app-modes --m4-provider --installer -o out/app-modes
python3 -B scripts/app_mode_examples.py out/app-modes out/mode-examples
python3 -B tests/contracts/test_app_modes.py
python3 -B tests/fixtures/app-modes/service.py out/mode-examples
bash out/app-modes/qaplet-one.com run --compat=node tests/fixtures/app-modes/private.mjs
# 将 LICENSE_ARCHIVE 指向已有的原版 qaplet-0.3.0-alpha.3.zip。
python3 -B scripts/app_mode_kit.py out/app-modes out/mode-examples "$LICENSE_ARCHIVE" out/kit.zip
python3 -B scripts/app_mode_kit.py out/app-modes out/mode-examples "$LICENSE_ARCHIVE" out/repeat.zip
cmp out/kit.zip out/repeat.zip
mkdir out/fresh && unzip -q out/kit.zip -d out/fresh
(cd out/fresh && sha256sum -c SHA256SUMS && bash ./Orbit/Orbit.exe --check)
```

组装脚本验证已有参考包 SHA-256 为 `ddce58892d62165143fbac391a315ae4e3b9b3d75d0a348f007e323f75d6aaa0`，仅读取其非 npm 许可目录。脚本将本轮的 qaplet-one.com、应用、源码、元数据、说明、快捷方式工具和监督模板按显式清单组装，核对工具与制品身份、逐项回读后无覆盖发布。任何阶段失败都请先检查输入和输出目录，旧路径不会复用。快捷方式会核对 EXE 的产品名、版本和摘要，写入后回读目标、工作目录、图标和应用标识。脚本先预检两个目的地，后一个失败时回滚本次创建且内容未改变的前一个链接。

Windows 请在已解锁的交互桌面、仓库根目录打开新的 PowerShell 进程，用本轮 ZIP 的全新解压目录运行重定向、异常、日志、快捷方式冲突与回滚合同。测试输出目录必须尚未存在。快捷方式正常使用请另开进程。

```powershell
python -B tests/fixtures/app-modes/service.py .\out\fresh
powershell.exe -NoProfile -File tests/fixtures/app-modes/windows.ps1 -Kit .\out\fresh -Output .\out\windows-contract
```

可在上述任一平台的 `service.py` 命令后加 `--heartbeat`，额外等待首次 30 秒健康日志，再发送停止指令。默认快速检查包括拆开发送 CR 和 LF 的停止请求、非法参数、失败启动和退出码。

build.json 记录试用工具、宿主、原始 GUI、CLI、带图标 GUI、QJB 的独立摘要与偏移。每个示例还记录所有 app/ 源文件的 SHA-256。组装时逐项核对构建摘要、QJB 内的成员清单和实际字节。CLI 和 Pulse 必须带有相同的宿主前缀。组装器用核验后的 CLI 重新生成 GUI 和图标资源，与目标文件逐字节对照，并单独验证 Linux 和 macOS 模板。包内的 SHA256SUMS 供本地文件核对。仅供本地开发，未签名，未通过发布资格。参考包仅提供非 npm 许可文本。试用包未增加外部库，不代表发行准入。

## 旧版兼容参数

Orbit 和 Tide 的 `--supervised` 仅保留给第十轮 Linux CLI 的 SIGTERM 回归。它会跳过桌面，持续每 30 秒输出一条纯文本心跳，直到收到 SIGTERM。`--check` 优先。两个 GUI 与 CLI 共用同一入口，不要向 GUI、Windows 或服务管理器传这个参数，否则可能出现无窗口且持续运行的进程。快捷方式和监督模板均不使用它。新服务请使用独立的 Pulse 和下述控制协议。

## 前台服务 Pulse

在解压目录运行。有控制台时可以用 Ctrl+C 请求优雅停止。Linux 还可以由管理器发送 SIGTERM。下面的自检会自行退出，不驻留。

~~~powershell
.\service\pulse.com --check
'stop' | .\service\pulse.com --control
.\qaplet-one.com compile .\service\pulse.qjb --mode service -o .\worker.com
~~~

~~~sh
bash ./service/pulse.com --check
printf 'stop\n' | bash ./service/pulse.com --control
bash ./qaplet-one.com compile service/pulse.qjb --mode service -o worker.com
~~~

不带参数的 Pulse 一直在前台运行，向标准输出写入 JSON 行。启动写 ready，每隔 30 秒写 healthy，收到停止请求后清除定时器并写 stopping、stopped，返回 0。使用 --control 时，监督者通过私有标准输入管道发送一行 stop（LF 或 CRLF 结尾）。空管道直接关闭也正常停止。首行决定退出码，后续命令即使与首行合并送达也会忽略。首行非法、截断或缺少行尾返回 2，停止原因为 invalid_control。--fail 模拟启动失败并向标准错误写 startup_failed，返回 1。Windows 日志中的 pid 为运行时编号，系统监督者应保留实际启动的进程句柄。

--mode service 与 CLI 使用相同前台宿主，保持标准流与退出码。请为服务选择合适的入口，编译选项不会改变应用的 JS 逻辑。supervisors 目录提供 systemd 和 launchd 模板。@DIR@ 应指向 service 子目录，须按目标系统配置权限、工作路径、日志、停止超时与重启策略。没有安装或注册任何系统服务。Windows SCM 的 ServiceMain、状态上报和 STOP/SHUTDOWN 分发需要单独的原生适配器，本包不直接充当 SCM 服务。不要从服务会话启动 GUI。
